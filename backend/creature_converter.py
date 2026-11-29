"""Creature processing and conversion logic."""

import logging
import re
import numpy as np
from collections import Counter
from fractions import Fraction
from typing import Any, Dict, Iterable, List, Optional

from config import (
    ATTRIBUTES,
    CHALLENGE_RATINGS,
    COLOR_TRAITS,
    KEYWORDS,
)
from abilities import BLOCK_RE as _BLOCK_RE, AbilityIndex
from creature_matcher import resolve_aliases
from embeddings import base_text, card_text, embed
from stats_calculator import (
    StatBlockCalculator,
    apply_trait_adjustments,
    defensive_stats,
    DAMAGE_PER_ROUND,
    fit_attack_damage,
    is_multiattack,
    dice_expression,
    get_cr_from_challenge,
    parse_armor_class,
    parse_hit_points,
    scale_rolls,
    snap_cr,
    trim_spells,
    CR_KEYS,
)

_FULL_BLOCK_RE = re.compile(r"<property-block>.*?</property-block>", re.S)

logger = logging.getLogger(__name__)

# Single-color trait map
_MONO_COLOR_MAP = {
    ("W",): "white",
    ("U",): "blue",
    ("B",): "black",
    ("R",): "red",
    ("G",): "green",
}

# Dual-color trait map. Keys are sorted because lookups use tuple(sorted(colors)).
_GUILD_COLOR_MAP = {
    tuple(sorted(pair)): key
    for pair, key in {
        ("W", "U"): "azorius",
        ("U", "B"): "dimir",
        ("B", "R"): "rakdos",
        ("B", "G"): "golgari",
        ("G", "W"): "selesnya",
        ("W", "B"): "orzhov",
        ("U", "R"): "izzet",
        ("R", "G"): "gruul",
        ("R", "W"): "boros",
        ("U", "G"): "simic",
    }.items()
}

# Shards/wedges (3 colours); 0/4/5 colours fall back to a generic trait by count.
_MULTI_COLOR_MAP = {
    tuple(sorted(c)): key
    for c, key in {
        "GWU": "bant", "WUB": "esper", "UBR": "grixis", "BRG": "jund", "RGW": "naya",
        "WBG": "abzan", "URW": "jeskai", "BGU": "sultai", "RWB": "mardu", "GUR": "temur",
    }.items()
}
_COUNT_COLOR_MAP = {0: "colorless", 4: "fourcolor", 5: "fivecolor"}

# ----------------------------------------------------------------------
# Stat-block HTML helpers
# ----------------------------------------------------------------------

_TITLE_FIXES = [
    # "<p><em><strong>Title.</strong></em> text" and the broken "<i><strong>Title.</h4><p>"
    (re.compile(r"(?:<p>\s*)?<(?:em|i)>\s*<strong>([^<]*)(?:</strong>\s*</(?:em|i)>|</h4>\s*<p>)"),
     r"<h4>\1</h4><p>"),
    # "<p><strong>Title</strong>: text"
    (re.compile(r"<p>\s*<strong>([^<]*)</strong>\s*:"), r"<h4>\1</h4><p>"),
]
_INLINE_TAG_RE = re.compile(r"<(/?)(i|em|strong|b|br)\s*/?>")

# Base prose that names a different creature than the entry it lives in.
_SELF_ALIASES = {
    "Advisor": ["priest"],
    "Androsphinx": ["sphinx"],
    "Angel": ["deva"],
    "Berserker": ["barbarian"],
    "Berserker Barbarian": ["berserker"],
    "Cleric": ["fanatic"],
    "Demon": ["devil"],
    "Djinn": ["djinni"],
    "Druid Shaman": ["druid"],
    "Elf": ["scout"],
    "Fungus": ["violet fungus"],
    "Gynosphinx": ["sphinx"],
    "Insect": ["kraul"],
    "Mummy Lord": ["mummy"],
    "Rhino": ["rhinoceros"],
    "Rogue": ["assassin"],
    "Spirit": ["ghost"],
    "Succubus/Incubus": ["fiend"],
    "Tyrannosaurus Rex": ["tyrannosaurus"],
    "Vampire Spawn": ["vampire"],
    "Warhorse": ["horse"],
    "Wizard": ["mage"],
}


def _fix_inline(text: str) -> str:
    """Keep only balanced, non-nested <i>/<em>/<strong>/<b> and <br> in a paragraph."""
    out: List[str] = []
    stack: List[str] = []
    for token in re.split(r"(<[^>]*>)", " ".join(text.split())):
        if not token.startswith("<"):
            out.append(token)
            continue
        m = _INLINE_TAG_RE.fullmatch(token)
        if not m:
            continue
        closing, tag = m.groups()
        if tag == "br":
            out.append("<br>")
        elif not closing and tag not in stack:
            stack.append(tag)
            out.append(f"<{tag}>")
        elif closing and stack and stack[-1] == tag:
            stack.pop()
            out.append(f"</{tag}>")
    out.extend(f"</{tag}>" for tag in reversed(stack))
    return "".join(out).strip().lstrip(":").strip()


def _normalise_blocks(html: str) -> str:
    """Rebuild trait/action HTML as clean <property-block> blocks.

    Stray paragraphs and list items after a block are folded into it, legacy
    "<p><em><strong>Title.</strong></em>" headings become blocks, malformed
    inline nesting is repaired and repeated titles are dropped.
    """
    for pattern, replacement in _TITLE_FIXES:
        html = pattern.sub(replacement, html)
    html = re.sub(r"</?(?:ul|div|span|property-block)[^>]*>", "", html)
    html = re.sub(r"</?li[^>]*>", "<p>", html)
    parts = re.split(r"<h4>(.*?)</h4>", html, flags=re.S)
    out: List[str] = []
    seen = set()
    # parts[0] is untitled text before the first heading; nothing to attach it to.
    for title, body in zip(parts[1::2], parts[2::2]):
        title = re.sub(r"<[^>]*>", "", title).strip().rstrip(".:").strip() + "."
        paragraphs = [p for p in map(_fix_inline, re.split(r"</?p[^>]*>", body)) if p]
        if not paragraphs or title == "." or title.lower() in seen:
            continue
        seen.add(title.lower())
        out.append(
            f"<property-block><h4>{title}</h4>"
            + "".join(f"<p>{p}</p>" for p in paragraphs)
            + "</property-block>"
        )
    return "".join(out)


def _depersonalise(html: str, name: str) -> str:
    """Replace "the <monster name>" self-references with "this creature"."""
    # "Vampire, Bat Form" -> Vampire; "Deep Gnome (Svirfneblin)" -> Deep Gnome
    words = re.sub(r"\(.*?\)", "", name.split(",")[0]).split()
    # Full name and its trailing words ("giant sea horse", "sea horse", "horse"),
    # never a leading word alone, so "the sea" in Sea Hag prose survives.
    refs = {" ".join(words[i:]).lower() for i in range(len(words))}
    if "of" in words[1:]:  # "Swarm of Bats" -> swarm, "Rug of Smothering" -> rug
        refs.add(" ".join(words[: words.index("of")]).lower())
    for part in name.split("/"):  # "Succubus/Incubus"
        refs.add(part.strip().lower())
    if "Dragon" in words:  # "Black Dragon Wyrmling" prose says "the dragon"
        refs.add("dragon")
    refs.update(_SELF_ALIASES.get(name, ()))
    refs.discard("")
    pattern = re.compile(
        r"\b([Tt])he (?:%s)\b"
        % "|".join(re.escape(r) for r in sorted(refs, key=lambda r: (-len(r), r)))
    )
    return pattern.sub(lambda m: ("This" if m.group(1) == "T" else "this") + " creature", html)


def _merge_senses(values: Iterable[str], wis_mod: int) -> str:
    """Keep the longest range per sense and exactly one passive Perception."""
    best: Dict[str, tuple] = {}
    for value in values:
        for part in value.split(","):
            m = re.match(r"([a-z]+) (\d+) ft\.?(.*)", " ".join(part.split()), re.I)
            if m and int(m.group(2)) > best.get(m.group(1).lower(), (0, ""))[0]:
                sense = m.group(1).lower()
                best[sense] = (int(m.group(2)), f"{sense} {m.group(2)} ft.{m.group(3)}")
    parts = [best[sense][1] for sense in sorted(best)]
    parts.append(f"passive Perception {10 + wis_mod}")
    return ", ".join(parts)


def _merge_languages(values: Iterable[str]) -> str:
    """Union of language lists, first spelling wins, comma-separated."""
    seen: Dict[str, str] = {}
    # ponytail: splits on every comma, so "understands A, B but can't speak"
    # is kept as fragments in original order; parse clauses if that ever reads badly.
    for value in values:
        for part in re.split(r"[,;]", value):
            part = " ".join(part.split())
            if part.strip("-\u2013\u2014") and part.lower() not in seen:
                seen[part.lower()] = part
    return ", ".join(seen.values()) or "\u2014"


class MonsterProcessor:
    """Processes base monster data from D&D sources."""

    def __init__(self, new_types_file: Optional[str] = None):
        # Argument kept so existing positional callers keep working; nothing is written.
        pass

    def process_monsters(
        self, creatures: List[Dict[str, Any]]
    ) -> Dict[str, Dict[str, Any]]:
        """Process monster list and calculate relative modifiers."""
        processed = {}

        for creature in creatures:
            try:
                cr = get_cr_from_challenge(creature.get("Challenge", "0"))

                if cr not in CHALLENGE_RATINGS:
                    logger.warning(
                        "Unknown CR %s for creature %s", cr, creature.get("name")
                    )
                    continue

                creature_copy = creature.copy()
                creature_copy["Armor Class"] = parse_armor_class(
                    creature_copy["Armor Class"]
                )
                creature_copy["Hit Points"] = parse_hit_points(
                    creature_copy["Hit Points"]
                )

                for attr in ATTRIBUTES:
                    base_score = int(float(creature_copy.get(attr, 10)))
                    expected_base = 10 + Fraction(cr) * Fraction(3, 4)
                    modifier = int(base_score - expected_base)
                    creature_copy[f"{attr}_mod"] = modifier
                    creature_copy[attr] = 10 + modifier

                baseline = CHALLENGE_RATINGS[cr]
                creature_copy["Armor Class"] = (
                    baseline["Armor Class"] - creature_copy["Armor Class"]
                )
                creature_copy["Hit Points"] = int(creature_copy["Hit Points"])

                # ponytail: only Traits and Actions are cleaned; Reactions and
                # Legendary Actions are not inherited by converted cards.
                for field in ("Traits", "Actions"):
                    if creature_copy.get(field):
                        creature_copy[field] = _depersonalise(
                            _normalise_blocks(creature_copy[field]), creature_copy["name"]
                        )

                processed[creature_copy["name"]] = creature_copy

            except Exception as exc:
                logger.error(
                    "Error processing creature %s: %s", creature.get("name"), exc
                )
                continue

        logger.info("Processed %d monsters", len(processed))
        return processed


# Cosine a retrieved base needs to be inherited beyond the guaranteed top-1, used only for
# subtypes neither an exact match nor creature_matcher's alias map could place. Card text is
# "name. type line. flavor" against "name. D&D type". On the tests/test_output.py probe set,
# top-1 answers at >= 0.70 were right 9 of 12 times, below it 7 of 22.
RETRIEVAL_THRESHOLD = 0.70
RETRIEVAL_K = 3


class CardConverter:
    """Converts Magic: The Gathering creature cards (any set) to D&D 5e creatures."""

    def __init__(self, base_creatures: Dict[str, Any]):
        self.base_creatures = base_creatures
        self.new_types: set = set()  # subtypes with no exact base creature
        # Subtypes with no base creature at all (not even a fuzzy match) -> card count.
        self.unmatched_types: Counter = Counter()
        self.base_names = list(base_creatures)
        self.aliases = resolve_aliases(self.base_names)
        self._base_vecs = None  # embedded on first retrieval; a run without unknown types never loads the model
        self.abilities = AbilityIndex(base_creatures)
        self._hits: Dict[str, List[tuple]] = {}  # card key -> [(base name, cosine)], best first
        self.retrieved: List[tuple] = []  # (card name, [(base, score)]) for --report-matches
        # card name -> {"lines": [(line, title, score, status)], "nudges": {...}} for --report-matches
        self.audit: Dict[str, Dict[str, Any]] = {}
        self.ability_stats: Counter = Counter()
        self._nudges: Dict[str, int] = {}

    @staticmethod
    def _key(card: Dict[str, Any]) -> str:
        return card.get("oracle_id") or card.get("name")

    def _split_types(self, card: Dict[str, Any]) -> tuple:
        """(exact or alias subtypes, name matches, unknown subtypes), before any retrieval."""
        type_line = card.get("type_line", "")
        words = type_line.split(" — ")[1].split() if " — " in type_line else []
        known: List[str] = []
        unknown: List[str] = []
        for t in words:
            base = t if t in self.base_creatures else self.aliases.get(t.lower())
            if base:
                known.append(base)
            else:
                unknown.append(t)
        known = list(dict.fromkeys(known))
        name_types = [p for p in dict.fromkeys(card.get("name", "").split())
                      if p in self.base_creatures and p not in known]
        return known, name_types, unknown

    def _retrieve(self, cards: List[Dict[str, Any]]) -> None:
        """Nearest base monsters for the cards that need them, from one batched embedding call."""
        cards = [c for c in {self._key(c): c for c in cards}.values()
                 if self._key(c) not in self._hits and self._needs_retrieval(c)]
        if not cards:
            return
        if self._base_vecs is None:
            self._base_vecs = embed([base_text(dict(b, name=n)) for n, b in self.base_creatures.items()])
        sims = embed([card_text(c) for c in cards]) @ self._base_vecs.T
        for card, row in zip(cards, sims):
            top = np.argsort(-row, kind="stable")[:RETRIEVAL_K]
            self._hits[self._key(card)] = [(self.base_names[i], float(row[i])) for i in top]

    def _needs_retrieval(self, card: Dict[str, Any]) -> bool:
        known, name_types, unknown = self._split_types(card)
        return bool(unknown) or not (known or name_types)

    def convert_cards(self, cards: Iterable[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Convert normalised Scryfall cards to D&D creatures keyed by oracle_id.

        Reprints sharing an oracle_id collapse; the first one wins.
        """
        converted: Dict[str, Dict[str, Any]] = {}
        cards = [c for c in cards if self._convertible(c)]
        self._retrieve(cards)
        self.abilities.prepare(cards)

        for card in cards:
            key = card.get("oracle_id") or card.get("name")
            if key in converted:
                continue
            try:
                converted[key] = self._convert_single_card(card)
            except Exception as exc:
                logger.error("Error converting card %s: %s", card.get("name"), exc)

        logger.info("Converted %d creatures", len(converted))
        return converted

    @staticmethod
    def _convertible(card: Dict[str, Any]) -> bool:
        power, toughness = str(card.get("power", "")), str(card.get("toughness", ""))
        # ponytail: cards with */X power or toughness are skipped, not estimated.
        return power.isnumeric() and toughness.isnumeric() and int(power) + int(toughness) > 0

    def _convert_single_card(self, card: Dict[str, Any]) -> Dict[str, Any]:
        """Convert a single MTG card to a D&D creature stat block."""
        creature = card.copy()
        creature.update(
            {
                "Traits": "",
                "Actions": "",
                "Languages": "",
                "Skills": "",
                "Senses": "",
                "Speed": "",
                "meta": "",
                "Damage Immunities": "",
                "Condition Immunities": "",
                "Damage Resistances": "",
            }
        )

        primary_types, name_types = self._extract_creature_types(card)
        types = list(dict.fromkeys(primary_types + name_types))
        type_creatures = [self.base_creatures[t] for t in types]
        keywords = self._extract_keywords_from_card(card)

        # 1. One final CR; everything below derives from its baseline row.
        score = self._calculate_creature_cr(card)
        traits = apply_trait_adjustments(score, keywords, self._extract_color_traits(card))
        cr_key = snap_cr(traits["cr"])
        row = CHALLENGE_RATINGS[cr_key]
        creature["Challenge"] = row["Challenge"]
        creature["bonus"] = row["bonus"]
        creature["DC"] = row["DC"] + traits["save_dc_bonus"]

        # 2. Defences from the baseline row.
        creature["Armor Class"], creature["Hit Points"] = defensive_stats(
            row,
            float(card.get("power", 0)),
            float(card.get("toughness", 0)),
            traits["hp_multiplier"],
            traits["hp_delta"],
            [t["Armor Class"] for t in type_creatures],
        )

        self._calculate_abilities(creature, float(Fraction(cr_key)), types, card)
        inherited = self._merge_type_attributes(creature, primary_types, name_types, row, cr_key)

        if "flavor_text" in card:
            creature["description"] = card["flavor_text"]

        for html in [KEYWORDS[k] for k in traits["keywords"]] + [
            COLOR_TRAITS[c] for c in traits["color_traits"]
        ]:
            self._append_blocks(creature, "Traits", html)

        self._add_retrieved_abilities(creature, card, row, traits["budget_left"])
        # Base-creature features only fill the room the card's own abilities left.
        self._add_inherited(creature, inherited, cr_key)

        # Attacks filed under Traits by some base monsters belong in Actions.
        moved = [b.group(0) for b in _FULL_BLOCK_RE.finditer(creature["Traits"])
                 if "Hit:" in b.group(0) or _BLOCK_RE.match(b.group(0)).group(1).lower() == "multiattack."]
        for block in moved:
            creature["Traits"] = creature["Traits"].replace(block, "")
        for block in moved:
            if "<h4>Multiattack" not in block:
                self._append_blocks(creature, "Actions", block)
            elif not any(is_multiattack(b.group(0)) for b in _FULL_BLOCK_RE.finditer(creature["Actions"])):
                creature["Actions"] = block + creature["Actions"]

        if "Hit:" not in creature["Actions"]:
            damage = dice_expression(DAMAGE_PER_ROUND[cr_key], 6, max(0, creature["STR_mod"]))
            creature["Actions"] += (
                "<property-block><h4>Strike.</h4><p><i>Melee Weapon Attack:</i> "
                f"+{row['attack']} to hit, reach 5 ft., one target. "
                f"<i>Hit:</i> {damage} bludgeoning damage.</p></property-block>"
            )

        creature["Actions"] = fit_attack_damage(creature["Actions"], cr_key, creature["Traits"])
        # To-hit stays within 2 of the CR's attack bonus, whatever the base creature had.
        lo, hi = row["attack"] - 2, row["attack"] + 2
        creature["Actions"] = re.sub(
            r"\+(\d+) to hit(?! with spell)", lambda m: "+%d to hit" % max(lo, min(hi, int(m.group(1)))),
            creature["Actions"])
        for field in ("Traits", "Actions"):
            creature[field] = trim_spells(creature[field], cr_key)

        # 3. Every absolute DC in the text is the creature's own DC.
        for field in ("Traits", "Actions"):
            text = re.sub(r"\(DC\s*=[^)]*\)|\(DC based on CR\)", f"(DC {creature['DC']})", creature[field])
            # "DC 10 + damage taken" is relative and stays.
            creature[field] = re.sub(r"\bDC \d+\b(?!\s*\+)", f"DC {creature['DC']}", text)

        return creature

    @staticmethod
    def _append_blocks(creature: Dict[str, Any], field: str, html: str) -> None:
        """Append property-blocks to a field, skipping titles the record already has."""
        seen = {
            title.lower()
            for f in ("Traits", "Actions")
            for title in _BLOCK_RE.findall(creature[f])
        }
        for block in _BLOCK_RE.finditer(html):
            if block.group(1).lower() not in seen:
                seen.add(block.group(1).lower())
                creature[field] += block.group(0)

    # ------------------------------------------------------------------
    # Type extraction
    # ------------------------------------------------------------------

    def _extract_creature_types(
        self, card: Dict[str, Any]
    ) -> tuple:
        """Extract D&D-valid creature type keys from card type line and name.

        Returns (primary_types, name_types):
          primary_types: subtypes by exact match, then the alias map, then vector retrieval
                         (only for subtypes the first two could not place)
          name_types:    additional exact matches found in the card name

        Keeping them separate lets callers prioritize name_types for meta/size
        (e.g. 'Steeple Roc' should be Gargantuan like a Roc, not Tiny like a Bird)
        while still using primary_types first for trait/action inheritance.

        Name words are never fed to the semantic matcher; that avoids noise words
        like 'Charger' or 'Steeple' pulling in unrelated base creatures.
        """
        known, name_types, unknown = self._split_types(card)
        self.new_types.update(t for t in unknown)

        self._retrieve([card])
        hits = [h for h in self._hits.get(self._key(card), []) if h[0] not in known + name_types]
        strong = [h for h in hits if h[1] >= RETRIEVAL_THRESHOLD]
        semantic = strong[:2] if unknown else []
        if not (known or name_types) and not semantic:
            semantic = hits[:1]  # a card nothing else placed still inherits its nearest base
        if unknown and not strong:
            self.unmatched_types.update(unknown)
        if semantic:
            self.retrieved.append((card.get("name", ""), semantic))

        return list(dict.fromkeys(known + [n for n, _ in semantic])), name_types

    def _add_retrieved_abilities(
        self, creature: Dict[str, Any], card: Dict[str, Any], row: Dict[str, Any], budget: float
    ) -> None:
        """Spend what is left of the trait budget on the card's retrieved ability blocks.

        Best similarity first; a block that does not fit is dropped, never a CR increase.
        Blocks from base monsters are rescaled to the card's CR like inherited ones.
        """
        index = self.abilities
        present = {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}
        lines = []
        for line, i, score in index.retrieve(card):
            entry = index.lib[i]
            title = entry["title"].lower() + "."
            if title in present:
                status = "present"
            elif entry["cost"] > budget:
                status = "dropped"
            else:
                status = "kept"
                budget -= entry["cost"]
                present.add(title)
                html = entry["html"]
                if entry["source"] == "mech":  # curated template: fill the CR row's numbers
                    hp = row["Hit Points"]
                    fill = {"{dmg}": dice_expression(hp / 6, 6), "{dmgs}": dice_expression(hp / 12, 6),
                            "{big}": dice_expression(hp / 3, 8), "{heal}": dice_expression(hp / 8, 6),
                            "{atk}": str(row["attack"])}
                    for k, v in fill.items():
                        html = html.replace(k, v)
                if entry["base_cr"]:
                    base_row = CHALLENGE_RATINGS[entry["base_cr"]]
                    html = scale_rolls(html, DAMAGE_PER_ROUND[get_cr_from_challenge(creature["Challenge"])]
                                       / DAMAGE_PER_ROUND[entry["base_cr"]],
                                       row["attack"] - base_row["attack"], row["attack"])
                self._append_blocks(creature, entry["field"], html)
            lines.append((line, entry["title"], score, status))
            self.ability_stats[status] += 1
        self.ability_stats["cards"] += 1
        self.audit[card.get("name", "")] = {"lines": lines, "nudges": self._nudges}

    # ------------------------------------------------------------------
    # CR calculation
    # ------------------------------------------------------------------

    def _calculate_creature_cr(self, card: Dict[str, Any]) -> float:
        """Target CR score for the bare card (see StatBlockCalculator.calculate_card_cr)."""
        return StatBlockCalculator.calculate_card_cr(
            float(card.get("cmc", 1)), float(card.get("power", 0)),
            float(card.get("toughness", 0)), card.get("rarity", "common"),
        )

    # ------------------------------------------------------------------
    # Ability score calculation (improved)
    # ------------------------------------------------------------------

    def _calculate_abilities(
        self,
        creature: Dict[str, Any],
        cr: float,
        types: List[str],
        card: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Calculate differentiated ability scores from card characteristics.

        Uses P/T ratio, CMC, colors, and oracle-line similarity to push scores
        toward offensive (STR/DEX) or defensive (CON) profiles.
        """
        base = round(10 + Fraction(str(cr)) * Fraction(3, 4))
        scores = {attr: base for attr in ATTRIBUTES}

        if card is not None:
            power = float(card.get("power", 0))
            toughness = float(card.get("toughness", 0))
            cmc = float(card.get("cmc", 0))
            colors = card.get("colors", [])
            pt_total = power + toughness

            # P/T ratio → STR vs CON split
            if pt_total > 0 and cr > 0:
                off_ratio = power / pt_total  # 0.0 = all toughness, 1.0 = all power
                delta = round((off_ratio - 0.5) * cr * 0.5)
                scores["STR"] = max(3, base + delta)
                scores["CON"] = max(3, base - delta)
                # Highly offensive cards get a slight DEX boost
                if off_ratio > 0.65:
                    scores["DEX"] = max(3, base + max(1, delta - 1))

            # High CMC → INT (complex spells/abilities)
            if cmc >= 4:
                scores["INT"] = base + min(4, round((cmc - 3) * 0.6))

            # Color-based adjustments
            if "W" in colors:
                scores["WIS"] = max(scores["WIS"], base + 2)
            if "U" in colors:
                scores["INT"] = max(scores["INT"], base + 3)
            if "B" in colors:
                scores["CHA"] = max(scores["CHA"], base + 2)
            if "G" in colors:
                scores["CON"] = max(scores["CON"], base + 1)
                scores["WIS"] = max(scores["WIS"], base + 1)
            # Red adds fury; slight STR/DEX
            if "R" in colors:
                scores["STR"] = max(scores["STR"], base + 1)

            # Oracle-line hints: nearest attribute descriptors nudge each score (abilities.py)
            self._nudges = self.abilities.nudges(card)
            for attr, step in self._nudges.items():
                scores[attr] += step

        # Write clamped pre-merge scores
        for attr in ATTRIBUTES:
            creature[attr] = min(30, max(1, scores[attr]))

        # Merge with type-based scores (average across matched D&D templates)
        type_creatures = [
            self.base_creatures[t] for t in types if t in self.base_creatures
        ]
        if type_creatures:
            merged = StatBlockCalculator.merge_stats_from_types(creature, type_creatures)
            creature.update(merged)

        # Apply P/T adjustment POST-merge so the signal isn't diluted away
        if card is not None and pt_total > 0:
            off_ratio = power / pt_total
            # Boost STR for offensive cards, CON for defensive ones
            if off_ratio >= 0.70:
                creature["STR"] = min(30, creature.get("STR", base) + 3)
                creature["CON"] = max(3, creature.get("CON", base) - 1)
                if off_ratio >= 0.80:
                    creature["DEX"] = min(30, creature.get("DEX", base) + 2)
            elif off_ratio <= 0.30:
                creature["CON"] = min(30, creature.get("CON", base) + 3)
                creature["STR"] = max(3, creature.get("STR", base) - 1)

        # Recalculate modifiers
        for attr in ATTRIBUTES:
            creature[f"{attr}_mod"] = (creature[attr] - 10) // 2

    # ------------------------------------------------------------------
    # Type attribute merging
    # ------------------------------------------------------------------

    @staticmethod
    def _merge_speeds(speed_strings: List[str]) -> str:
        """Merge multiple speed strings, keeping the maximum value per movement mode."""
        modes: Dict[str, int] = {}
        hover = False
        for s in speed_strings:
            if not s:
                continue
            if "(hover)" in s.lower():
                hover = True
            for segment in s.split(","):
                segment = segment.strip().lower().replace("(hover)", "").strip()
                if not segment:
                    continue
                parts = segment.split()
                # Patterns: "30 ft." or "fly 120 ft." or "burrow 30 ft."
                if len(parts) >= 2 and parts[-1].startswith("ft"):
                    try:
                        val = int(parts[-2])
                        mode = parts[0] if not parts[0].isdigit() else "walk"
                        if val > modes.get(mode, 0):
                            modes[mode] = val
                    except (ValueError, IndexError):
                        pass

        if not modes:
            return "30 ft."

        result: List[str] = []
        if "walk" in modes:
            result.append(f"{modes['walk']} ft.")
        for mode in ("burrow", "climb", "fly", "swim"):
            if modes.get(mode, 0) > 0:
                h = " (hover)" if mode == "fly" and hover else ""
                result.append(f"{mode} {modes[mode]} ft.{h}")
        return ", ".join(result) if result else "30 ft."

    def _merge_type_attributes(
        self,
        creature: Dict[str, Any],
        primary_types: List[str],
        name_types: List[str],
        row: Dict[str, Any],
        cr_key: str,
    ) -> None:
        """Merge Traits/Actions/Languages/Senses/Speed from matched base creatures.

        meta/size is set from name_types first (they identify what the creature
        actually IS, e.g. 'Roc' > 'Bird'), then falls back to primary_types.
        Traits/Actions are applied primary-first so type_line drives the core
        stat block and name matches augment it. Inherited damage rolls and
        attack bonuses are rescaled from the base creature's CR to *row*.
        """
        bases = [self.base_creatures[t] for t in dict.fromkeys(primary_types + name_types)]

        # meta priority: name-matched creature first (more specific), then type-line
        for creature_type in name_types + primary_types:
            if self.base_creatures[creature_type].get("meta"):
                creature["meta"] = self.base_creatures[creature_type]["meta"]
                break

        inherited = {"Traits": "", "Actions": ""}
        for base in bases:
            base_row = CHALLENGE_RATINGS[get_cr_from_challenge(base["Challenge"])]
            base_cr = get_cr_from_challenge(base["Challenge"])
            factor = DAMAGE_PER_ROUND[cr_key] / DAMAGE_PER_ROUND[base_cr]
            for field in inherited:
                inherited[field] += scale_rolls(
                    base.get(field, ""), factor, row["attack"] - base_row["attack"], row["attack"]
                )

        creature["Languages"] = _merge_languages(b.get("Languages", "") for b in bases)
        creature["Senses"] = _merge_senses((b.get("Senses", "") for b in bases), creature["WIS_mod"])
        creature["Speed"] = self._merge_speeds([b.get("Speed", "") for b in bases])
        return inherited

    def _add_inherited(self, creature: Dict[str, Any], inherited: Dict[str, str], cr_key: str) -> None:
        """Append base-creature blocks up to a CR-sized stat block (DMG monsters run 1-5 of each).

        Card-derived blocks were added first and always stay. Attacks beat
        other actions; Multiattack is skipped below CR 1 and when fewer than
        two attacks survive.
        """
        i = CR_KEYS.index(cr_key)
        tier = 0 if i < CR_KEYS.index("1") else 1 if i < CR_KEYS.index("5") else 2 if i < CR_KEYS.index("11") else 3
        limits = {"Traits": (2, 3, 4, 5)[tier], "Actions": (2, 3, 4, 4)[tier]}

        def count(field: str) -> int:
            return sum(1 for t in _BLOCK_RE.findall(creature[field]) if t.lower() != "multiattack.")

        blocks = [b.group(0) for b in _FULL_BLOCK_RE.finditer(inherited["Traits"])]
        for block in blocks:
            if count("Traits") < limits["Traits"]:
                self._append_blocks(creature, "Traits", block)

        actions = [b.group(0) for b in _FULL_BLOCK_RE.finditer(inherited["Actions"])]
        multi = [b for b in actions if _BLOCK_RE.match(b).group(1).lower() == "multiattack."]
        rank = lambda b: 0 if "Hit:" in b else 1 if "saving throw" in b else 2
        for block in sorted((b for b in actions if b not in multi), key=rank):
            if count("Actions") < limits["Actions"]:
                self._append_blocks(creature, "Actions", block)
        attacks = sum(1 for b in _FULL_BLOCK_RE.finditer(creature["Actions"]) if "Hit:" in b.group(0))
        present = {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}
        if multi and tier and attacks >= 2 and "multiattack." not in present:
            creature["Actions"] = multi[0] + creature["Actions"]

    # ------------------------------------------------------------------
    # Keyword extraction
    # ------------------------------------------------------------------

    def _extract_keywords_from_card(self, card: Dict[str, Any]) -> List[str]:
        """Map Scryfall's explicit *keywords* field (exact, high precision) to KEYWORDS.

        Everything else the oracle text says is retrieved line by line
        (_add_retrieved_abilities) and has to fit the trait budget.
        """
        found = set()
        for kw in card.get("keywords", []):
            if kw in KEYWORDS:
                found.add(kw)
            elif kw.title() in KEYWORDS:
                found.add(kw.title())
        return sorted(found)

    # ------------------------------------------------------------------
    # Color trait extraction (mono + dual)
    # ------------------------------------------------------------------

    def _extract_color_traits(self, card: Dict[str, Any]) -> List[str]:
        """Map card colors to a mono, pair, shard/wedge or generic multicolor/colorless trait key."""
        colors = tuple(sorted(card.get("colors", [])))

        if colors in _GUILD_COLOR_MAP:
            return [_GUILD_COLOR_MAP[colors]]
        if colors in _MONO_COLOR_MAP:
            return [_MONO_COLOR_MAP[colors]]
        return [_MULTI_COLOR_MAP.get(colors) or _COUNT_COLOR_MAP.get(len(colors))]
