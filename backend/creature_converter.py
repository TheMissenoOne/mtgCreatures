"""Creature processing and conversion logic."""

import json
import logging
import re
from pathlib import Path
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
import affinity
import color_identity
import compose
import spellbook
import spellcraft
import translate
import zlib
import wiki_identity
import pricing
import primitives
from creature_matcher import resolve_aliases
from type_map import BASE_BY_COLOR, BODIES, RACE_DEFAULT, ROLES
from mechanic_variants import PATTERN_REGEX, VARIANTS
from embeddings import base_text, card_text, embed
from stats_calculator import (
    StatBlockCalculator,
    apply_trait_adjustments,
    defensive_stats,
    DAMAGE_PER_ROUND,
    cap_attack_damage,
    fit_attack_damage,
    is_multiattack,
    dice_expression,
    get_cr_from_challenge,
    parse_armor_class,
    parse_hit_points,
    scale_rolls,
    snap_cr,
    trim_spells,
    extra_cost_mana,
    weapon_riders,
    WEAPON_DICE,
    WEAPON_TYPE,
    RANGED,
    max_spell_level,
    _ordinal,
    CR_KEYS,
)

_FULL_BLOCK_RE = re.compile(r"<property-block>.*?</property-block>", re.S)
PUBLISHED_OGL = ("Tome of Beasts",)  # OGL books whose Section 15 notice is in site/OGL.txt


def _num(value: Any) -> int:
    m = re.match(r"-?\d+", str(value or ""))
    return int(m.group()) if m else 0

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
    "Efreeti": ["djinni"],  # the SRD Efreeti's Elemental Demise says "the djinni"
    # SRD 5.2 names a creature by its first word ("the goblin" in Goblin Boss)
    "Goblin Boss": ["goblin"], "Guard Captain": ["guard"], "Hobgoblin Captain": ["hobgoblin"],
    "Bugbear Stalker": ["bugbear"], "Pirate Captain": ["pirate"], "Tough Boss": ["tough"], "Warrior Veteran": ["warrior"],
    "Sphinx of Lore": ["sphinx"], "Sphinx of Valor": ["sphinx"], "Sphinx of Wonder": ["sphinx"], "Troll Limb": ["troll", "limb"],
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
    """Union of language lists: named languages first, then "plus any two languages", then the rest.

    "Common, Goblin" + "Druidic plus any two languages" + "Draconic"
    -> "Common, Draconic, Druidic, Goblin plus any two languages".
    """
    named: Dict[str, str] = {}
    plus: Dict[str, str] = {}
    other: Dict[str, str] = {}
    for value in values:
        for part in re.split(r"[,;]", value or ""):
            part = " ".join(part.split()).strip("-\u2013\u2014 ")
            if not part:
                continue
            m = re.match(r"(.*?)\s*\bplus\b\s+(.*)", part)
            if m:
                part, extra = m.group(1), m.group(2)
                plus.setdefault(extra.lower(), extra)
                if not part:
                    continue
            if re.match(r"(?:any|one|two|three|understands|telepathy|can't|but|all|the languages)\b", part, re.I):
                if part.lower().startswith("any"):
                    plus.setdefault(part.lower(), part)
                else:
                    other.setdefault(part.lower(), part)
            else:
                named.setdefault(part.lower(), part)
    langs = sorted(named.values(), key=lambda n: (n != "Common", n))
    out = ", ".join(langs)
    if plus:
        out = (out + " plus " if out else "") + " and ".join(plus.values())
    out = ", ".join(x for x in [out] + list(other.values()) if x)
    return out or "\u2014"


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
        self.sources: Dict[str, Dict[str, str]] = {}  # card name -> block title -> where it came from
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
        self.identity: Dict[str, tuple] = {}  # card key -> (role, body, clause) from the MTG Wiki intro
        self.tokens: Dict[tuple, tuple] = {}  # (token name lower, power, toughness) -> (oracle_id, CR key, name)
        path = Path(__file__).resolve().parent.parent / "data" / "wiki" / "planes.json"
        planes = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.planes = {k: (v or {}).get("name") for k, v in planes.items()}  # set code -> plane

    @staticmethod
    def _key(card: Dict[str, Any]) -> str:
        return card.get("oracle_id") or card.get("name")

    _counterparts = None

    def colour_identity(self, card: Dict[str, Any]) -> Dict[str, Any]:
        ident = color_identity.identity(self.planes.get(card.get("set")), card.get("colors") or [])
        art = self.art(card)
        if art.get("element"):  # a blue creature wreathed in flame deals fire (Scryfall art tag)
            ident = dict(ident, damage=art["element"])
        if art.get("caster"):  # a book, orb or glowing hands in the art: magic themes
            ident = dict(ident, words=ident["words"] | {"rune", "mind", "thought"})
        return ident
    PIN_COUNTERPARTS = True  # tests/calibration turn it off to measure the general rules against the official CRs

    def _counterpart(self, card: Dict[str, Any]) -> tuple:
        """(SRD monster key or None, official CR or None, label) when the card *is* a published D&D creature.

        A card named exactly like an SRD monster (Owlbear, The Tarrasque) takes that monster as its first base,
        its CR and its size. Non-SRD ones (Tiamat, Mind Flayer) are listed in data/source/dnd_counterparts.json
        with their official CR only; their book text is not open content.
        """
        if CardConverter._counterparts is None:
            path = Path(__file__).resolve().parent.parent / "data" / "source" / "dnd_counterparts.json"
            CardConverter._counterparts = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        name = card.get("name", "").split(" // ")[0]
        bare = re.sub(r"^The ", "", name)
        if bare in self.base_creatures:
            m = self.base_creatures[bare]
            return bare, str(m.get("Challenge", "")).split()[0] or None, "%s (SRD 5.1)" % bare
        cp = CardConverter._counterparts.get(name)
        return (None, cp["cr"], "%s (%s)" % (cp["dnd"], cp["book"])) if cp else (None, None, "")

    _DRAGON_COLOURS = (("R", "Red"), ("U", "Blue"), ("B", "Black"), ("G", "Green"), ("W", "White"))  # first match wins

    def _dragon_base(self, card: Dict[str, Any]) -> Optional[str]:
        """Dragons and drakes borrow the SRD chromatic dragon of their colour (breath weapon, frightful presence);
        age by target CR: <3 wyrmling, <10 young, <17 adult, else ancient. Numbers are rescaled to the CR later."""
        line = card.get("type_line", "")
        words = line.split(" — ")[1].split() if " — " in line else []
        if "Dragon" not in words and "Drake" not in words:
            return None
        cp = self._counterpart(card)[0]
        if cp and "Dragon" in cp:
            return cp
        colour = next((name for c, name in self._DRAGON_COLOURS if c in (card.get("colors") or [])), "Red")
        official = self._counterpart(card)[1]  # Tiamat's published CR 30 makes an ancient, not an adult
        cr = CR_KEYS.index(official if official in CR_KEYS else snap_cr(self._calculate_creature_cr(card)))  # age follows power
        age = "Wyrmling" if "Drake" in words and "Dragon" not in words or cr < CR_KEYS.index("3") else \
            "Young" if cr < CR_KEYS.index("10") else "Adult" if cr < CR_KEYS.index("17") else "Ancient"
        name = "%s Dragon Wyrmling" % colour if age == "Wyrmling" else "%s %s Dragon" % (age, colour)
        return name if name in self.base_creatures else None

    def _subtypes(self, card: Dict[str, Any]) -> List[str]:
        """Type-line subtypes, corrected by what the MTG Wiki intro says the card is (wiki_identity.py).

        The printed type line is the authority. A wiki class joins only a classless humanoid
        (Jasmine Boreal, Human, "a druid"); it replaces a type-line class only when the wiki names a
        specialist caster (Gisa, Human Wizard, "a necromancer" -> Warlock). Gods, demons and angels
        keep their monster kit. A wiki body joins only a type line with no mapped body.
        """
        line = card.get("type_line", "")
        words = line.split(" — ")[1].split() if " — " in line else []
        role, body, clause = self.identity.get(self._key(card), (None, None, ""))
        if role in ROLES and role not in words:
            have = [w for w in words if w in ROLES]
            humanoid = all(BODIES[w].get("kind", "humanoid") == "humanoid" for w in words if w in BODIES)
            if not have and humanoid:
                words = words + [role]
            elif have and wiki_identity.specialist(clause) and all(ROLES[w].get("caster") for w in have):
                words = [w for w in words if w not in have] + [role]
        if body in BODIES and body not in words and not any(w in BODIES for w in words):
            words = words + [body]
        return words

    def _split_types(self, card: Dict[str, Any]) -> tuple:
        """(exact or alias subtypes, name matches, unknown subtypes), before any retrieval."""
        words = self._subtypes(card)
        known: List[str] = []
        unknown: List[str] = []
        cp = self._counterpart(card)[0]
        if cp:
            known.append(cp)
        dragon = self._dragon_base(card)
        if dragon:
            known.append(dragon)
        colours = [c for c in "RUGWB" if c in (card.get("colors") or [])] or ["C"]  # C: colourless
        for t in words:
            if t in BODIES or t in ROLES:  # curated map: never guessed by retrieval
                known += [m["base"] for m in (BODIES.get(t), ROLES.get(t))
                          if m and m.get("base") in self.base_creatures]
                by_colour = BASE_BY_COLOR.get(t, {})
                if BODIES.get(t, {}).get("outranks") is not None and any(
                        w != t and w in BODIES and BODIES[w].get("kind") != "humanoid" and w not in BODIES[t]["outranks"]
                        for w in words):
                    by_colour = {}  # a Dragon Avatar is a dragon: no colour base for the avatar side
                pick = next((by_colour[c] for c in colours if c in by_colour), None) if by_colour else None
                if pick in self.base_creatures:
                    known.append(pick)
                continue
            base = t if t in self.base_creatures else self.aliases.get(t.lower())
            if base:
                known.append(base)
            else:
                unknown.append(t)
        if not any(t in ROLES for t in words):  # a classless humanoid race borrows a plain SRD humanoid
            race = next((RACE_DEFAULT[t] for t in words if t in RACE_DEFAULT), None)
            if race in self.base_creatures:
                known.append(race)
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
        self.identity = wiki_identity.identities(cards, self.character)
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
        # Colour traits were generic filler (every black card "fed on deaths"); colour now only steers variants.
        traits = apply_trait_adjustments(score, keywords, [])
        cr_key = snap_cr(traits["cr"])
        _, official, counterpart = self._counterpart(card)
        if not self.PIN_COUNTERPARTS:
            official = None
        if official in CHALLENGE_RATINGS:  # a published D&D creature keeps its published CR
            cr_key = official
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
        self._apply_body_role(creature, card, row, cr_key, inherited)
        self._color_skew(creature, card)
        self._apply_affinity(creature, card)

        if "flavor_text" in card:
            creature["description"] = card["flavor_text"]

        # Mechanics become borrowed monster abilities (mechanic_variants.VARIANTS) picked by card context.
        # Each ability line of the card, translated by its shape (translate.py). These blocks are the card's own
        # abilities and outrank borrowed ones; pattern variants only look at the lines left untranslated.
        tr = translate.translate(card, translate.Ctx(DAMAGE_PER_ROUND[cr_key], creature["DC"], row["attack"],
                                                     self.colour_identity(card)["damage"]))
        for field, html, line in tr["blocks"]:
            before = {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}
            self._append_blocks(creature, field, html, "card text, translated: \u201c%s\u201d" % line[:90])
            for t in {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])} - before:
                creature.setdefault("_prio", {})[t] = 2.6
        creature["_pattern_text"] = "\n".join(tr["pattern"])
        creature["coverage"] = {"lines": tr["lines"], "translated": tr["done"], "missing": tr["missing"]}
        budget = self._apply_variants(creature, card, row, cr_key, traits["keywords"], traits["budget_left"])
        creature.pop("_pattern_text", None)
        armor = self.art(card).get("armor") or []
        if "shield" in armor or "plate-armor" in armor:  # the art shows a shield or plate: +1 AC
            creature["Armor Class"] = int(creature["Armor Class"]) + 1
        ac = int(creature["Armor Class"])  # stat variants nudge AC, never past the CR's +-2
        creature["Armor Class"] = max(row["Armor Class"] - 2, min(row["Armor Class"] + 2, ac))
        self._add_signature(creature, card, row, cr_key)
        self._scale_innate(creature, card, row, cr_key)
        if "Legendary" in card.get("type_line", ""):  # Vraska casts Vraska's Contempt (spellcraft.signature_action)
            sig = spellcraft.signature_action(self.character(card), DAMAGE_PER_ROUND[cr_key] * 0.75, creature["DC"],
                                              row["attack"], self.planes.get(card.get("set")),
                                              zlib.crc32(card.get("name", "").encode()), max_spell_level(cr_key))
            if sig:
                before = {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}
                self._append_blocks(creature, "Actions", sig[1], "signature spell: the card %s, on its SRD template" % sig[0])
                for t in {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])} - before:
                    creature.setdefault("_prio", {})[t] = 2.5
        self._add_retrieved_abilities(creature, card, row, budget)
        self._add_summons(creature, card, cr_key)
        clause = self.identity.get(self._key(card), (None, None, ""))[2]
        if wiki_identity._word(clause, ("necromancer", "lich")) and "Call " not in creature["Actions"]:
            # The wiki says necromancer/lich: it raises its own dead, sized like a token summon.
            self._add_summons(creature, dict(card, card_faces=None, oracle_text="Create two 2/2 black Zombie creature tokens."), cr_key,
                              "MTG Wiki intro: a necromancer raises the dead (SRD Zombie)")
        wiki = wiki_identity.trait(clause)
        got = self._donor(list(wiki[1]), row, cr_key) if wiki else None
        if got:  # "Krenko ... a goblin crime lord", "an elf assassin": the intro's calling earns its block
            before = {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}
            self._append_blocks(creature, "Actions" if got[0] != "Traits" else "Traits", got[1],
                                "MTG Wiki intro: a %s (%s's %s)" % (wiki[0], wiki[1][0], wiki[1][1].rstrip(".")))
            for t in {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])} - before:
                creature.setdefault("_prio", {})[t] = 1.5
        if "Legendary" in card.get("type_line", "") and CR_KEYS.index(cr_key) >= CR_KEYS.index("15"):
            # Published legends at this level resist with Legendary Resistance (borrowed from the SRD dragon).
            got = self._donor(["Adult Red Dragon", "Legendary Resistance (3/Day)."], row, cr_key)
            if got:
                self._append_blocks(creature, "Traits", got[1], "legendary: Adult Red Dragon's Legendary Resistance")
                creature.setdefault("_hint", {})["legendary resistance (3/day)."] = "legendary"
        self._add_back_face(creature, card, cr_key)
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

        self._attach_riders(creature)
        creature["Actions"] = fit_attack_damage(creature["Actions"], cr_key, creature["Traits"])
        # To-hit stays within 2 of the CR's attack bonus, whatever the base creature had.
        lo, hi = row["attack"] - 2, row["attack"] + 2
        creature["Actions"] = re.sub(
            r"\+(\d+) to hit(?! with spell)", lambda m: "+%d to hit" % max(lo, min(hi, int(m.group(1)))),
            creature["Actions"])
        for field in ("Traits", "Actions"):
            creature[field] = trim_spells(creature[field], cr_key)

        self._art_weapon(creature, card)
        self._art_anatomy(creature, card)
        self._price_check(creature, cr_key)
        self._merge_keen(creature, row, cr_key)
        self._fix_multiattack(creature)
        creature["Actions"] = weapon_riders(creature["Actions"], (creature.get("meta") or "Medium").split()[0], card.get("colors"),
                                            self.colour_identity(card)["damage"], creature.get("STR_mod", 0),
                                            creature.get("DEX_mod", 0))
        # Multiattack fixes and new blocks after fit_attack_damage can push the round past the table again.
        creature["Actions"] = cap_attack_damage(creature["Actions"], cr_key)

        # Provenance, one entry per block in display order (flavor renames titles, never reorders).
        origin, hint = creature.pop("_origin", {}), creature.pop("_hint", {})
        creature["sources"] = {
            f: [origin.get(t.lower()) or hint.get(t.lower()) or (
                "engine: Multiattack sized to the CR" if t.lower() == "multiattack." else
                "engine: default attack" if t.lower() == "strike." else "engine")
                for t in _BLOCK_RE.findall(creature[f])]
            for f in ("Traits", "Actions")}
        creature.pop("_prio", None)
        creature.pop("_spare", None)
        if creature.get("_package"):
            creature["sources"]["cr_package"] = creature.pop("_package")
        if creature.get("_priced_out"):
            creature["sources"]["priced_out"] = creature.pop("_priced_out")
        creature["sources"]["basis"] = (
            "CR %s from mana value %s and %s/%s (DMG-style tiering, published-monster baselines); types: %s"
            % (cr_key, card.get("cmc"), card.get("power"), card.get("toughness"),
               ", ".join(types) or "none matched"))
        if official in CHALLENGE_RATINGS:
            creature["sources"]["basis"] = creature["sources"]["basis"].replace(
                "CR %s from mana value %s and %s/%s (DMG-style tiering, published-monster baselines)"
                % (cr_key, card.get("cmc"), card.get("power"), card.get("toughness")),
                "CR %s: official CR of the D&D counterpart %s" % (cr_key, counterpart))
        if card.get("colors"):
            creature["sources"]["basis"] += "; colour identity: %s" % self.colour_identity(card)["name"]
        if creature.get("_affinity"):
            creature["sources"]["basis"] += "; affinity (cost reduction): %s" % creature.pop("_affinity")
        role, body, _ = self.identity.get(self._key(card), (None, None, ""))
        if role or body:  # the wiki wording itself is never published (CC BY-NC-SA)
            creature["sources"]["basis"] += "; MTG Wiki intro reads as: %s" % ", ".join(x for x in (role, body) if x)

        # 3. Every absolute DC in the text is the creature's own DC.
        for field in ("Traits", "Actions"):
            text = re.sub(r"\(DC\s*=[^)]*\)|\(DC based on CR\)", f"(DC {creature['DC']})", creature[field])
            # "DC 10 + damage taken" is relative and stays.
            creature[field] = re.sub(r"\bDC \d+\b(?!\s*\+)", f"DC {creature['DC']}", text)

        return creature

    @staticmethod
    def _append_blocks(creature: Dict[str, Any], field: str, html: str, origin: Optional[str] = None) -> None:
        """Append property-blocks to a field, skipping titles the record already has.

        *origin* (where the block came from) is kept per title for the site's provenance list.
        """
        seen = {
            title.lower()
            for f in ("Traits", "Actions")
            for title in _BLOCK_RE.findall(creature[f])
        }
        for block in _BLOCK_RE.finditer(html):
            if block.group(1).lower() not in seen:
                seen.add(block.group(1).lower())
                creature[field] += block.group(0)
                if origin:
                    creature.setdefault("_origin", {}).setdefault(block.group(1).lower(), origin)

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
        semantic = strong[:1] if unknown else []  # one base: a second near match added foreign anatomy (oyster tentacles)
        line = card.get("type_line", "")
        mapped = any(t in BODIES or t in ROLES for t in self._subtypes(card))
        if not (known or name_types or mapped) and not semantic:
            # A class word in the flavor or name ("a proud warrior") names the role; else nearest base.
            words = set(re.findall(r"[a-z]+", ("%s %s" % (card.get("name", ""), card.get("flavor_text") or "")).lower()))
            role = next((r for t, r in ROLES.items() if t.lower() in words and r.get("base") in self.base_creatures), None)
            # ...and a body word ("a winged dragon") names the body; dragons borrow their colour's SRD dragon.
            # No close match and no such word means no borrowed body (the nearest base gave a mongoose tentacles).
            body = next((t for t in BODIES if t.lower() in words), None)
            body_base = (self._dragon_base(dict(card, type_line="Creature — Dragon")) if body in ("Dragon", "Drake")
                         else (BODIES[body].get("base") if body else None))
            semantic = ([(role["base"], 1.0)] if role else []) + ([(body_base, 1.0)] if body_base in self.base_creatures else [])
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
            if entry["source"] != "base":  # authored dictionaries are out: only real monster blocks
                continue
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
                self._append_blocks(creature, entry["field"], html,
                                    "%s, matched to the card line \u201c%s\u201d" % (entry.get("monster", "monster"), line[:80]))
            lines.append((line, entry["title"], score, status))
            self.ability_stats[status] += 1
        self.ability_stats["cards"] += 1
        self.audit[card.get("name", "")] = {"lines": lines, "nudges": self._nudges}

    # ------------------------------------------------------------------
    # CR calculation
    # ------------------------------------------------------------------

    # Iconic legends: repeated legendary rare/mythic characters scale above the ordinary card curve.
    # The linear repeated-card signal remains tuned to official Niv-Mizzet (CR 26). Repeated mythics
    # also get a boss-tier floor calibrated against official Aurelia (CR 23), so a character with only
    # a few printings is not treated as dramatically less important than one with many variants.
    BASE_OFFSET, BASE_SLOPE = -1.5, 1.5
    NOTABLE_GOLD, NOTABLE_RARITY, NOTABLE_CAP = 0.0, 0.05, 6.0
    NOTABLE_LEGEND = 1.0
    # BASE_*, NOTABLE_* and TYPE_FACTOR minimise the total CR-step error against the official CRs in
    # tests/official_benchmarks.json (coordinate descent, Aurelia/Rakdos/Niv-Mizzet held exact, no CR 30 ceiling, the
    # 5-colour Niv-Mizzets above the 2-colour Parun).
    # The near-vanilla SRD-named cards keep small creatures honest, the 7+ mana Krakens (CR 23) the top end.
    # A type earns a factor only with TYPE_SUPPORT benchmark cards: Assassin x2.5 from three vanilla assassins
    # made Thraximundar CR 46. A factor multiplies the score (the gap grows with size); the largest wins.
    TYPE_SUPPORT = 5
    TYPE_FACTOR = {"Dragon": 1.3, "Zombie": 1.3, "Beholder": 1.15, "Elf": 1.3, "Kraken": 1.15,
                   "Avatar": 1.2}  # Avatar: set by hand on request (no avatar benchmark), exempt from TYPE_SUPPORT
    ICONIC = 0.223
    ICONIC_MYTHIC_FLOOR = 2.38
    ICONIC_GATED_FLOOR = 3.1
    _characters = None

    @staticmethod
    def character(card: Dict[str, Any]) -> str:
        """The character a legendary card depicts: 'Niv-Mizzet, Parun' and 'Niv-Mizzet Reborn' -> Niv-Mizzet,
        'Isperia the Inscrutable' -> Isperia, 'Borborygmos Enraged' -> Borborygmos. A one-word name before
        ' the ' is a character; titles like 'Patron of the Orochi' stay whole."""
        name = card.get("name", "").split(" // ")[0].split(",")[0].strip()
        m = re.match(r"([A-Z][\w'-]+) the ", name)
        if m:
            return m.group(1)
        return re.sub(r" (Reborn|Ascendant|Unbound|Enraged|Reawakened|Resurgent)$", "", name).strip()

    @classmethod
    def character_cards(cls, card: Dict[str, Any]) -> int:
        """How many legendary creature cards share this character (whole staged card set, Universes Beyond out)."""
        if cls._characters is None:
            import json
            from collections import Counter
            from pathlib import Path
            root = Path(__file__).resolve().parent.parent
            staged, ub_file = root / "data" / "build" / "creatures.jsonl", root / "data" / "cache" / "ub_oracle_ids_all.json"
            ub = set(json.loads(ub_file.read_text())) if ub_file.exists() else set()
            cls._characters = Counter()
            if staged.exists():
                for line in staged.open(encoding="utf-8"):
                    c = json.loads(line)
                    if "Legendary" in c.get("type_line", "") and c.get("oracle_id") not in ub:
                        cls._characters[cls.character(c)] += 1
        return cls._characters.get(cls.character(card), 1)

    def _calculate_creature_cr(self, card: Dict[str, Any]) -> float:
        """Target CR score for the bare card (see StatBlockCalculator.calculate_card_cr), iconic legends scaled."""
        score = StatBlockCalculator.calculate_card_cr(
            float(card.get("cmc", 1)), float(card.get("power", 0)),
            float(card.get("toughness", 0)), card.get("rarity", "common"),
            card.get("mana_cost") or "", len(card.get("colors") or []), int(card.get("edhrec_rank") or 0),
            extra_cost_mana(" ".join(f.get("oracle_text") or "" for f in (card.get("card_faces") or [card])[:1]), card.get("name", "")),
        )
        legendary = "Legendary" in card.get("type_line", "")
        rarity = card.get("rarity")
        cmc = float(card.get("cmc") or 0)
        cards = self.character_cards(card) if legendary else 1
        oracle = " ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card]).lower()
        # A cheap card behind an explicit cast gate ("can't cast ... unless") is under-costed on purpose.
        gated = cmc < 5 and bool(re.search(r"can(?:not|'t) cast .* unless", oracle))
        if legendary and rarity in ("rare", "mythic") and (cmc >= 5 or gated):
            factor = 1 + self.ICONIC * (cards - 1)
            if rarity == "mythic" and cards >= 3:
                # Boss-tier floor for full-power mythic depictions of recurring characters (official Aurelia, CR 23).
                factor = max(factor, self.ICONIC_MYTHIC_FLOOR)
                if gated:  # official Rakdos, CR 24, from the 4-mana gated Lord of Riots
                    factor = max(factor, self.ICONIC_GATED_FLOOR)
            score *= factor
            if factor > 1:
                return score if score <= 30 else 30 + (score - 30) / 2  # half steps past the DMG table
        # Non-iconic cards: an affine map of the mana-curve score plus capped legend/rarity lifts, all fitted to
        # tests/official_benchmarks.json (see TYPE_FACTOR); iconic legends keep their own calibrated factor.
        score = self.BASE_OFFSET + self.BASE_SLOPE * score
        rank = {"uncommon": 1, "rare": 2, "mythic": 3}.get(card.get("rarity"), 0)
        gold = len(card.get("colors") or []) >= 2 or "/" in (card.get("mana_cost") or "")
        score += min(self.NOTABLE_CAP, score * (self.NOTABLE_GOLD * gold + self.NOTABLE_RARITY * rank
                                                 + self.NOTABLE_LEGEND * legendary))
        words = card.get("type_line", "").split(" — ")[-1].split()
        score *= max([self.TYPE_FACTOR[w] for w in words if w in self.TYPE_FACTOR] + [1.0])
        return score if score <= 30 else 30 + (score - 30) / 2  # past the DMG table, half steps: titans, not gods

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

    # Colour identity leans the scores a little after the body and role set them:
    # white faith and order, blue intellect, black ambition and endurance, red impulse, green body and instinct.
    @staticmethod
    def _affinity(card: Dict[str, Any]) -> Dict[str, Any]:
        return affinity.affinity(" ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card]))

    def _apply_affinity(self, creature: Dict[str, Any], card: Dict[str, Any]) -> None:
        """What lowers the card's cost is what the creature knows: skills and languages (affinity.py)."""
        a = self._affinity(card)
        if not a["things"]:
            return
        bonus = int(creature.get("bonus") or 2)
        totals = [(s, creature.get("%s_mod" % affinity.SKILL_ABILITY[s], 0) + bonus) for s in a["skills"][:3]]
        creature["Skills"] = ", ".join("%s %+d" % st for st in totals if st[1] > 0)  # a +0 proficiency says nothing
        if a["languages"] and "can't speak" not in creature.get("Languages", ""):
            creature["Languages"] = _merge_languages([creature.get("Languages", "").replace("\u2014", "")] + a["languages"])
        creature["_affinity"] = ", ".join(a["things"])

    def _color_skew(self, creature: Dict[str, Any], card: Dict[str, Any]) -> None:
        """Ability nudges from what the card's colours mean on its plane (color_identity.py), +-2 at most."""
        for attr, step in self.colour_identity(card)["skew"].items():
            creature[attr] = min(30, max(1, int(creature.get(attr, 10)) + max(-2, min(2, step))))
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
        # The role's kit (Shaman, Rogue) fills the stat block before the race's (Elf, Human).
        role_bases = {r["base"] for r in ROLES.values() if r.get("base")}
        for base in sorted(bases, key=lambda b: b.get("name") not in role_bases):
            base_row = CHALLENGE_RATINGS[get_cr_from_challenge(base["Challenge"])]
            base_cr = get_cr_from_challenge(base["Challenge"])
            factor = DAMAGE_PER_ROUND[cr_key] / DAMAGE_PER_ROUND[base_cr]
            for field in inherited:
                inherited[field] += scale_rolls(
                    base.get(field, ""), factor, row["attack"] - base_row["attack"], row["attack"]
                )
                for title in _BLOCK_RE.findall(base.get(field, "")):
                    creature.setdefault("_hint", {}).setdefault(title.lower(), "base monster: %s" % base.get("name", "?"))

        creature["Languages"] = _merge_languages(b.get("Languages", "") for b in bases)
        creature["Senses"] = _merge_senses((b.get("Senses", "") for b in bases), creature["WIS_mod"])
        creature["Speed"] = self._merge_speeds([b.get("Speed", "") for b in bases])
        return inherited

    def _donor(self, donor: List[str], row: Dict[str, Any], cr_key: str) -> Optional[tuple]:
        """(field, html) of a real monster's block, rescaled from its CR to *cr_key*."""
        name, title = donor
        base = self.base_creatures.get(name) or self.ogl_donors().get(name)
        if not base:
            return None
        bare = lambda t: re.sub(r"\s*\((?:Recharge|\d+/Day|Recharges)[^)]*\)", "", t).rstrip(".")
        for field in ("Traits", "Actions", "Reactions"):
            for b in _FULL_BLOCK_RE.finditer(base.get(field) or ""):
                # Usage tags ("(3/Day)", "(Recharge 5–6)") are not part of a donor's identity.
                if bare(_BLOCK_RE.match(b.group(0)).group(1)) == bare(title):
                    base_cr = get_cr_from_challenge(base["Challenge"])
                    factor = DAMAGE_PER_ROUND[cr_key] / DAMAGE_PER_ROUND[base_cr]
                    f = primitives.decompose_block(b.group(0), name)
                    if f["resolution"]["type"] in ("attack", "save"):
                        # Rebuilt from parts: the numbers come from this creature's CR, the wording from render().
                        f = primitives.scaled(f, factor)
                        res = dict(f["resolution"])
                        if res["type"] == "attack":
                            res["bonus"] = row["attack"]
                        else:
                            res["dc"] = row["DC"]
                        if res.get("rider"):
                            res["rider"] = dict(res["rider"], dc=row["DC"], damage=primitives.scaled(
                                {"effects": res["rider"]["damage"]}, factor)["effects"])
                        f = dict(f, resolution=res)
                        plain = re.sub(r"\s*\((?:Recharge|\d+/Day)[^)]*\)", "", title).rstrip(".")
                        self._last_formula = f
                        return field, _depersonalise(primitives.render(f, plain), name)
                    html = scale_rolls(b.group(0), factor, row["attack"] - CHALLENGE_RATINGS[base_cr]["attack"], row["attack"])
                    self._last_formula = None
                    return field, _depersonalise(html, name)
        return None

    _last_formula = None

    def _attach_riders(self, creature: Dict[str, Any]) -> None:
        """Put borrowed riders (nested saves) on the creature's first attack, rebuilt from its parts."""
        riders = creature.pop("_riders", [])
        if not riders:
            return
        m = next((b for b in _FULL_BLOCK_RE.finditer(creature["Actions"]) if "Hit:" in b.group(0)), None)
        if not m:
            return
        f = primitives.decompose_block(m.group(0))
        if (f["resolution"]["type"] != "attack" or f["resolution"].get("rider") or f.get("residual")
                or not any(e["kind"] == "damage" for e in f["effects"])):
            return  # only rebuild attacks the decomposer fully understood
        rider, origin = riders[0]
        title = _BLOCK_RE.match(m.group(0)).group(1).rstrip(".")
        f = dict(f, resolution=dict(f["resolution"], rider=dict(rider, dc=creature["DC"])))
        creature["Actions"] = creature["Actions"].replace(m.group(0), primitives.render(f, title), 1)
        creature.setdefault("_origin", {})[title.lower() + "."] = (
            creature.get("_origin", {}).get(title.lower() + ".") or creature.get("_hint", {}).get(title.lower() + ".", "attack")
        ) + " + " + origin

    _COUNT_WORDS = ("two", "three", "four", "five", "six")

    def _fix_multiattack(self, creature: Dict[str, Any]) -> None:
        """A Multiattack must only name attacks the creature still has; otherwise it says 'makes N attacks'."""
        actions = creature["Actions"]
        m = next((b for b in _FULL_BLOCK_RE.finditer(actions) if _BLOCK_RE.match(b.group(0)).group(1).lower().startswith("multiattack")), None)
        if not m:
            return
        titles = [re.sub(r"\s*\(.*?\)", "", t).rstrip(".").lower() for t in _BLOCK_RE.findall(actions)]
        attacks = [t for t, b in zip(titles, _FULL_BLOCK_RE.findall(actions)) if "Hit:" in b]
        body = re.sub(r"<[^>]+>", " ", m.group(0).split("</h4>", 1)[1])
        named = re.findall(r"(?:with its|makes \w+) (\w+?)s? attacks?", body) + re.findall(r"with its (\w+?)s?\b", body)
        missing = [w for w in named if w not in ("melee", "ranged", "weapon", "natural", "spell")
                   and not any(w in t for t in attacks)]
        if not missing and attacks:
            return
        if not attacks:
            creature["Actions"] = actions.replace(m.group(0), "", 1)
            return
        n = max([self._COUNT_WORDS.index(w) + 2 for w in re.findall(r"\b(two|three|four|five|six)\b", body)] or [2])
        fixed = "<property-block><h4>Multiattack.</h4><p>This creature makes %s attacks.</p></property-block>" % \
            self._COUNT_WORDS[min(n, 6) - 2]
        creature["Actions"] = actions.replace(m.group(0), fixed, 1)

    _price_model = None

    def _price_check(self, creature: Dict[str, Any], cr_key: str) -> None:
        """Price the finished block with the fitted CR model (backend/pricing.py); while it reads more than one
        CR step above the target, drop optional borrowed blocks (base-monster extras first, then variants)."""
        if CardConverter._price_model is None:
            import json
            from pathlib import Path
            path = Path(__file__).resolve().parent.parent / "data" / "source" / "pricing.json"
            CardConverter._price_model = json.loads(path.read_text())["creature_cr_steps"] if path.exists() else {}
        model = CardConverter._price_model
        if not model:
            return
        target = CR_KEYS.index(cr_key)
        origin, hint, prio = creature.get("_origin", {}), creature.get("_hint", {}), creature.get("_prio", {})
        i = target
        tier = 0 if i < CR_KEYS.index("1") else 1 if i < CR_KEYS.index("5") else 2 if i < CR_KEYS.index("11") else 3
        cap = (5, 7, 8, 10)[tier]  # traits + actions a readable stat block of this CR carries

        def rank(t: str):
            """Lower goes first: base-monster extras, oracle-line matches, then card meanings by fit."""
            if "breath" in t:  # a dragon's breath is its signature, not filler
                return 3
            if hint.get(t, "").startswith("base monster"):
                return 0
            if "matched to the card line" in origin.get(t, ""):
                return 1
            return prio.get(t)

        dropped = []
        for _ in range(12):
            blocks = [(f, b.group(0), _BLOCK_RE.match(b.group(0)).group(1).lower()) for f in ("Traits", "Actions")
                      for b in _FULL_BLOCK_RE.finditer(creature[f])]
            over = pricing.predict(model, pricing.creature_features(creature)) > target + 1.5
            if not over and len(blocks) <= cap:
                break
            hits = sum(1 for _, b, _ in blocks if "Hit:" in b)
            optional = [(rank(t), f, b, t) for f, b, t in blocks if rank(t) is not None and t != "multiattack."
                        and not ("Hit:" in b and hits <= 1)]
            if not optional:
                break
            _, f, b, t = min(optional, key=lambda x: x[0])
            creature[f] = creature[f].replace(b, "", 1)
            dropped.append("%s (%s)" % (t.rstrip(".").title(), origin.get(t) or hint.get(t) or "engine"))
        if dropped:
            creature["_priced_out"] = dropped
            return
        # CR package: a creature that reads more than a step below its CR gets back its own body/role abilities
        # that were left out for room, best first, while the block stays readable.
        added = []
        for field, block in creature.pop("_spare", []):
            blocks = [b.group(0) for f in ("Traits", "Actions") for b in _FULL_BLOCK_RE.finditer(creature[f])]
            if pricing.predict(model, pricing.creature_features(creature)) >= target - 1.5 or len(blocks) >= cap:
                break
            title = _BLOCK_RE.match(block).group(1)
            before = creature[field]
            self._append_blocks(creature, field, block)
            if creature[field] != before:
                added.append(title.rstrip("."))
        if added:
            creature["_package"] = added

    _ogl = None

    @classmethod
    def ogl_donors(cls) -> Dict[str, Any]:
        """Open Game License monsters (data/source/monsters_ogl.json): ability donors only, never type bases."""
        if cls._ogl is None:
            import json
            from pathlib import Path
            path = Path(__file__).resolve().parent.parent / "data" / "source" / "monsters_ogl.json"
            raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
            # ponytail: Tome of Horrors stays out until its exact Section 15 notice is in site/OGL.txt.
            raw = [r for r in raw if r.get("source", "").startswith(PUBLISHED_OGL)]
            # The project's own write-ups of published mechanics (Aura of Strife for Goad): donors only, too.
            own = path.parent / "monsters_original.json"
            raw += json.loads(own.read_text(encoding="utf-8")) if own.exists() else []
            cls._ogl = MonsterProcessor().process_monsters(raw) if raw else {}
        return cls._ogl

    def _apply_variants(self, creature: Dict[str, Any], card: Dict[str, Any], row: Dict[str, Any], cr_key: str,
                        budgeted: List[str], budget: float) -> float:
        """Keywords and oracle patterns -> the best-fitting variant, applied while the trait budget lasts.

        Keywords chosen by apply_trait_adjustments are already paid for; other
        mechanics (set keywords, oracle patterns) spend what is left. Returns the
        budget left for retrieved base-monster abilities.
        """
        ident = self.colour_identity(card)
        ctx = compose.context(card, ident["words"] | self._affinity(card)["words"])
        oracle = creature.get("_pattern_text")
        if oracle is None:
            oracle = " ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card])
        # Keyword names differ in case between the cost table ("First Strike") and Scryfall ("First strike").
        vkey = {k.lower(): k for k in VARIANTS}
        todo = [(vkey.get(k.lower(), k), True) for k in budgeted]
        todo += [(vkey[k.lower()], False) for k in card.get("keywords") or []
                 if k.lower() in vkey and k.lower() not in {b.lower() for b in budgeted}]
        todo += [(k, False) for k in VARIANTS if k.startswith("pattern:") and k != "pattern:token_creation"
                 and re.search(PATTERN_REGEX.get(k) or VARIANTS[k][0].get("regex", "$^"), oracle, re.I)]
        if any(k == "pattern:tutor" for k, _ in todo):  # a tutor already is the card advantage
            todo = [(k, paid) for k, paid in todo if k != "pattern:card_draw"]
        cr_i = CR_KEYS.index(cr_key)

        def fits_cr(v: Dict[str, Any]) -> bool:
            # Dice rescale, immunities and save-or-suck effects do not: no trait/action
            # from a monster more than 4 CR steps above this creature.
            name = (v.get("donor") or [None])[0]
            donor = self.base_creatures.get(name) or self.ogl_donors().get(name)
            if name and not donor:  # donor not in the published pools
                return False
            if not donor or v.get("form") == "attack":
                return True
            return CR_KEYS.index(get_cr_from_challenge(donor["Challenge"])) <= cr_i + 4

        for key, paid in todo:
            v = compose.pick([x for x in VARIANTS.get(key, []) if fits_cr(x)], ctx)
            if not v:  # no fitting donor block: the keyword adds nothing (no hand-written text)
                continue
            # No budget gate: every card ability with a meaning is added; _price_check trims by fit and price.
            fit = compose.score(v.get("when", {}), ctx)
            before = {t.lower() for f_ in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f_])}
            if v.get("donor"):
                got = self._donor(v["donor"], row, cr_key)
                rider = (self._last_formula or {}).get("resolution", {}).get("rider") if got else None
                if got and v["form"] == "attack" and rider:
                    # The donor's venom/grab/knock-down rides on this creature's own main attack.
                    creature.setdefault("_riders", []).append((rider, "%s: %s's %s rider" % (
                        key.replace("pattern:", "card text: ").replace("_", " "), v["donor"][0], v["donor"][1].rstrip("."))))
                    continue
                if got:
                    field = "Actions" if v["form"] in ("attack", "action", "reaction") else got[0]
                    html = got[1]
                    if v["form"] == "reaction" or got[0] == "Reactions":  # the page has no Reactions section
                        field = "Actions"
                        html = re.sub(r"<h4>(.*?)\.</h4>", r"<h4>\1 (Reaction).</h4>", html, count=1)
                    self._append_blocks(creature, field, html, "%s: %s's %s" % (
                        key.replace("pattern:", "card text: ").replace("_", " "), v["donor"][0], v["donor"][1].rstrip(".")))
                    self.sources.setdefault(card.get("name", ""), {})[v["donor"][1].lower()] = \
                        "%s -> %s (%s)" % (key, v["donor"][0], v["id"])
            else:
                compose.apply_now(creature, v, row, self._append_blocks)
            for t in {t.lower() for f_ in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f_])} - before:
                creature.setdefault("_prio", {})[t] = 2 + fit  # generic defaults (fit 0) go before matched meanings
        return 99  # retrieved base-monster abilities are trimmed by price too

    _INNATE_RE = re.compile(r"<property-block><h4>Innate Spellcasting\.</h4>.*?</property-block>", re.S)

    def _scale_innate(self, creature: Dict[str, Any], card: Dict[str, Any], row: Dict[str, Any], cr_key: str) -> None:
        """The innate list the card's mechanics gave (often two spells) grows with the CR (spellbook.innate)."""
        m = self._INNATE_RE.search(creature["Traits"])
        if not m or "level spellcaster" in creature["Traits"]:
            return  # a class caster folds its innate spells into its spell list (tidy_spellcasting)
        known = [x.strip() for x in re.findall(r"<i>([^<]*)</i>", m.group(0).split("components:")[-1])
                 for x in x.split(",") if x.strip()]
        ident = self.colour_identity(card)
        oracle = " ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card])
        tiers = spellbook.innate(known, oracle, card.get("colors") or [], ident["damage"],
                                 ident["words"] | self._affinity(card)["words"], max_spell_level(cr_key),
                                 card.get("name", ""), float(Fraction(cr_key)))
        ability = re.search(r"ability is (\w+)", m.group(0))
        html = compose.block("Innate Spellcasting", (
            "The creature's innate spellcasting ability is %s (spell save DC %d, +%d to hit with spell attacks). It can "
            "innately cast the following spells, requiring no material components:<br>%s"
            % (ability.group(1) if ability else "Charisma", creature["DC"], row["attack"],
               "<br>".join("%s: <i>%s</i>" % (k, ", ".join(v)) for k, v in tiers.items()))))
        creature["Traits"] = creature["Traits"].replace(m.group(0), html, 1)

    _art = None

    @classmethod
    def art(cls, card: Dict[str, Any]) -> Dict[str, Any]:
        """Scryfall Tagger tags of the card (backend/art_tags.py): weapon, anatomy, element, armor, caster, function."""
        if cls._art is None:
            cache = Path(__file__).resolve().parent.parent / "data" / "cache"
            tags, weapons = cache / "art_tags.json", cache / "art_weapons.json"
            cls._art = (json.loads(tags.read_text(encoding="utf-8")) if tags.exists() else
                        {k: {"weapon": v} for k, v in json.loads(weapons.read_text(encoding="utf-8")).items()}
                        if weapons.exists() else {})
        return cls._art.get(card.get("oracle_id")) or {}

    _ANATOMY = {"wing": ("wings", ("Bird", "Angel", "Dragon", "Drake", "Bat", "Griffin", "Pegasus", "Phoenix", "Faerie",
                                   "Demon", "Devil", "Gargoyle", "Imp", "Sphinx", "Harpy", "Archon", "Insect", "Wyvern")),
                "tentacle": ("tentacles", ("Octopus", "Kraken", "Squid", "Horror", "Eldrazi", "Jellyfish", "Leviathan")),
                "horn": ("horns", ("Minotaur", "Goat", "Ox", "Rhino", "Demon", "Devil", "Unicorn", "Dinosaur", "Elk")),
                "tail": ("tail", ("Dragon", "Drake", "Lizard", "Cat", "Dog", "Wolf", "Rat", "Crocodile", "Serpent",
                                  "Snake", "Wurm", "Dinosaur", "Scorpion", "Manticore", "Hydra", "Devil")),
                "beak": ("beak", ("Bird", "Griffin", "Owl", "Turtle", "Phoenix"))}

    def _art_anatomy(self, creature: Dict[str, Any], card: Dict[str, Any]) -> None:
        """A borrowed block that uses wings, tentacles, horns, a tail or a beak leaves when neither the type line
        nor the art (Scryfall art tags) shows that part. Judged only for cards whose art was tagged for anatomy."""
        shown = self.art(card).get("anatomy")
        if shown is None:
            return
        words = set(self._subtypes(card))
        for field in ("Traits", "Actions"):
            for b in [m.group(0) for m in _FULL_BLOCK_RE.finditer(creature[field])]:
                for part, (tag, owners) in self._ANATOMY.items():
                    if re.search(r"\bits %ss?\b|<h4>%ss?\b" % (part, part), b, re.I) and tag not in shown \
                            and not words & set(owners) and "Multiattack" not in b:
                        creature[field] = creature[field].replace(b, "", 1)
                        break

    def _art_weapon(self, creature: Dict[str, Any], card: Dict[str, Any]) -> None:
        """The weapon in the card's art (Scryfall art tags, backend/art_weapons.py) replaces a borrowed one:
        Fencing Ace's art holds a rapier, so its longsword becomes a Rapier. Natural attacks stay."""
        weapon = self.art(card).get("weapon")
        if not weapon:
            return
        ranged = weapon in RANGED
        blocks = [b.group(0) for b in _FULL_BLOCK_RE.finditer(creature["Actions"])]
        def named(b):
            t = _BLOCK_RE.match(b).group(1).lower()
            return next((w for w in sorted(WEAPON_DICE, key=len, reverse=True) if re.search(r"\b%ss?\b" % w, t)), None)
        same_kind = [b for b in blocks if named(b) and (named(b) in RANGED) == ranged and "Hit:" in b]
        if not same_kind:
            return
        first, *rest = same_kind
        new = re.sub(r"<h4>.*?</h4>", "<h4>%s.</h4>" % weapon.title(), first, count=1)
        new = re.sub(r"(\) )(piercing|slashing|bludgeoning)( damage)", lambda m: m.group(1) + WEAPON_TYPE[weapon] + m.group(3),
                     new, count=1)
        creature["Actions"] = creature["Actions"].replace(first, new, 1)
        for b in rest:  # one weapon of each kind: the art's
            creature["Actions"] = creature["Actions"].replace(b, "", 1)
        creature.setdefault("_hint", {})[weapon + "."] = "art: the card's illustration shows a %s (Scryfall art tag)" % weapon

    def _merge_keen(self, creature: Dict[str, Any], row: Dict[str, Any], cr_key: str) -> None:
        """Keen Sight + Keen Smell + Keen Sight and Smell are one sense: the SRD Pseudodragon's Keen Senses."""
        keen = [b.group(0) for b in _FULL_BLOCK_RE.finditer(creature["Traits"]) if re.match(r"<property-block><h4>Keen ", b.group(0))]
        if len(keen) < 2:
            return
        for b in keen:
            creature["Traits"] = creature["Traits"].replace(b, "", 1)
        got = self._donor(["Pseudodragon", "Keen Senses."], row, cr_key)
        if got:
            self._append_blocks(creature, "Traits", got[1], "merged keen senses: Pseudodragon's Keen Senses")

    def _add_signature(self, creature: Dict[str, Any], card: Dict[str, Any], row: Dict[str, Any], cr_key: str) -> None:
        """The faction trait of the card's colours on its plane (Golgari regrowth, Jund fire): borrowed from an
        SRD monster, and the first optional block the price check drops."""
        ident = self.colour_identity(card)
        got = self._donor(list(ident["signature"]), row, cr_key) if ident["signature"] else None
        if not got:
            return
        title = _BLOCK_RE.match(got[1]).group(1).lower()
        if title in {t.lower() for f in ("Traits", "Actions") for t in _BLOCK_RE.findall(creature[f])}:
            return
        field = "Actions" if got[0] != "Traits" else "Traits"
        self._append_blocks(creature, field, got[1], "colour identity (%s): %s's %s" % (
            ident["name"], ident["signature"][0], ident["signature"][1].rstrip(".")))
        creature.setdefault("_prio", {})[title] = 1.5

    _TOKEN_RE = re.compile(
        r"create (a|an|one|two|three|four|five|x|that many|\w+) (?:tapped )?(?:(\d+|x)/(\d+|x) )?"
        r"((?:(?:white|blue|black|red|green|colorless|and|legendary|snow)[ ,]+)*)"
        r"((?:[A-Z][a-z]+ )+?)(?:artifact |enchantment )*creature tokens?(?: with ([^.\"]+))?", re.I)
    _COUNTS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

    def _add_summons(self, creature: Dict[str, Any], card: Dict[str, Any], cr_key: str, origin: str = "") -> None:
        """Token creation becomes a summon action that calls tokens of the card's own type.

        Token CR comes from the token's P/T like a card's; the group's XP stays
        within half the creature's XP so the summon never doubles the fight.
        """
        text = " ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card])
        m = self._TOKEN_RE.search(text)
        if not m:
            return
        kind = m.group(5).strip()
        p = int(m.group(2)) if (m.group(2) or "").isdigit() else 1
        t = int(m.group(3)) if (m.group(3) or "").isdigit() else 1
        # The token is a stat block of its own (main.py converts Scryfall's token cards): same name and P/T,
        # else the same name at the nearest P/T.
        key = re.sub(r" land$", "", kind.lower())  # "Forest Dryad land" -> forest dryad
        names = {kn for kn, _, _ in self.tokens}
        if key not in names:
            key = next((k for k in (key[:-1], key[:-2], re.sub(r"ies$", "y", key)) if k in names), key)  # plurals
        same = [(abs(kp - p) + abs(kt - t), v) for (kn, kp, kt), v in self.tokens.items() if kn == key]
        token = min(same, key=lambda x: x[0])[1] if same else None
        token_cr = token[1] if token else snap_cr(StatBlockCalculator.calculate_card_cr(max(1.0, (p + t) / 2), p, t))
        xp = lambda k: int(re.search(r"\(([\d,]+) XP\)", CHALLENGE_RATINGS[k]["Challenge"]).group(1).replace(",", ""))
        while not token and CR_KEYS.index(token_cr) > 0 and xp(token_cr) * 2 > xp(cr_key) // 2:
            token_cr = CR_KEYS[CR_KEYS.index(token_cr) - 1]
        count = self._COUNTS.get(m.group(1).lower(), 0) or 2
        count = max(1, min(count, xp(cr_key) // 2 // max(1, xp(token_cr))))
        plural = kind if count == 1 else (kind[:-1] + "ies" if kind.endswith("y") else kind + "s")
        extra = " They have %s." % m.group(6).strip().lower() if m.group(6) else ""
        recharge = "1/Day" if CR_KEYS.index(cr_key) < CR_KEYS.index("1") else "Recharge 5–6"
        sheet = ("; stat block: <a href=\"?card=%s\">%s token</a>" % (token[0], token[2])) if token else ""
        html = ("<property-block><h4>Call %s (%s).</h4><p>The creature calls %s %s (CR %s%s) into unoccupied "
                "spaces within 30 feet of it. They act right after it in initiative, obey its commands, and "
                "disappear after 1 minute or when it dies.%s</p></property-block>"
                % (plural.strip(), recharge, "one" if count == 1 else ("up to %d" % count), plural.strip().lower(),
                   token_cr, sheet, "" if token else extra))
        self._append_blocks(creature, "Actions", html, origin or "card text: creates %s tokens" % kind)

    _TRANSFORM_TRIGGERS = (
        (r"gained .*life", "at the end of a turn in which it regained hit points"),
        (r"no spells were cast|daybound|nightbound|werewolf", "when night falls, or at the end of a round in which no one cast a spell"),
        (r"\bdies\b|graveyard", "the first time it drops to 0 hit points, instead of dying, with half its hit points"),
        (r"attacks|deals combat damage", "after it hits a creature with an attack"),
        (r"\{\d*\w*\}.*transform", "as an action"),
    )

    def _add_back_face(self, creature: Dict[str, Any], card: Dict[str, Any], cr_key: str) -> None:
        """A transforming card's back face becomes a second form inside the same stat block."""
        faces = card.get("card_faces") or []
        if card.get("layout") not in ("transform", "modal_dfc") or len(faces) < 2:
            return
        front = next((f for f in faces if f.get("type_line") == card.get("type_line")), faces[0])
        back = next((f for f in faces if f is not front and "Creature" in f.get("type_line", "")), None)
        if not back:
            return
        ftext = front.get("oracle_text") or ""
        trigger = next((t for pat, t in self._TRANSFORM_TRIGGERS if re.search(pat, ftext, re.I)),
                       "the first time it is reduced to half its hit points or fewer")
        if card.get("layout") == "modal_dfc":
            trigger = "as an action"
        back_words = back["type_line"].split(" — ")[-1].split() if " — " in back["type_line"] else []
        shape = next((BODIES[w] for w in back_words if w in BODIES and BODIES[w].get("kind") != "humanoid"), None)
        race = next((w for w in back_words if w in BODIES and BODIES[w].get("kind") == "humanoid"), None)
        kind = shape["kind"] if shape else "humanoid (%s)" % race.lower() if race else "humanoid"  # 5e type, not MTG's
        fp, bp = _num(front.get("power")), _num(back.get("power"))
        bonus = ""
        if bp > fp:
            extra = dice_expression(DAMAGE_PER_ROUND[cr_key] * (bp - fp) / max(bp, 1) / 2, 8)
            bonus = " its attacks deal an extra %s damage," % extra
        front_kw = {k.lower() for k in re.findall(r"[A-Za-z ]+", (ftext.split("\n")[0]))}
        gained = [k for k in KEYWORDS if k.lower() in (back.get("oracle_text") or "").lower()
                  and k.lower() not in " ".join(front_kw)]
        vkey = {k.lower(): k for k in VARIANTS}
        ctx = compose.context(back)
        titles = []
        for k in gained:  # the back face's keywords borrow donor blocks like the front's (no hand-written text)
            v = compose.pick([x for x in VARIANTS.get(vkey.get(k.lower()), []) if x.get("donor")], ctx)
            got = self._donor(v["donor"], CHALLENGE_RATINGS[cr_key], cr_key) if v else None
            if got:
                title = _BLOCK_RE.match(got[1]).group(1).rstrip(".")
                titles.append(title)
                self._append_blocks(creature, "Traits", origin="back face keyword: %s (%s's %s)" % (
                    k, v["donor"][0], v["donor"][1].rstrip(".")), html=re.sub(
                    r"<h4>(.*?)\.</h4>", r"<h4>\1 (Transformed Only).</h4>", got[1], count=1))
        rule = ("<property-block><h4>Transformation.</h4><p>%s, the creature transforms into %s, a%s %s.%s "
                "It keeps its hit points%s and keeps the form until it finishes a long rest.</p></property-block>"
                % (trigger[0].upper() + trigger[1:], back["name"], "n" if kind[0] in "aeiou" else "", kind,
                   " In that form it gains %s (below)." % ", ".join(titles) if titles else "",
                   "," + bonus.rstrip(",") if bonus else ""))
        self._append_blocks(creature, "Traits", rule, "back face: %s" % back["name"])

    _SIZES = ("Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan")
    _SLOTS = {1: 4, 2: 3, 3: 3, 4: 3, 5: 2, 6: 1, 7: 1, 8: 1, 9: 1}

    def _apply_body_role(self, creature: Dict[str, Any], card: Dict[str, Any], row: Dict[str, Any],
                         cr_key: str, inherited: Dict[str, str]) -> None:
        """Size, kind and natural weapons from the body (type_map.BODIES); kit from the role (ROLES).

        Base monsters still supply blocks when the map names one; a body or role
        without a fitting base gets a plain natural attack / weapon / spell list.
        """
        words = self._subtypes(card)
        bodies = [(t, BODIES[t]) for t in words if t in BODIES]
        roles = [ROLES[t] for t in words if t in ROLES]
        if not bodies:
            return
        # A non-humanoid body (Eldrazi, Elephant) defines the shape over a humanoid one.
        outranked = {t for _, b in bodies for t in b.get("outranks", ())}  # Spirit Avatar: the avatar's shape
        bodies.sort(key=lambda tb: tb[0] in outranked)
        name, body = next(((t, b) for t, b in bodies if b.get("kind") != "humanoid"), bodies[0])
        if body.get("folk") and roles:
            body = dict(body, humanoid=True, kind="humanoid", scales=False)
        toughness = _num(card.get("toughness"))
        by_toughness = ("Small" if toughness <= 1 else "Medium" if toughness <= 3 else "Large" if toughness <= 6
                        else "Huge" if toughness <= 9 else "Gargantuan")
        # The biggest body wins: a Zombie Giant is a giant-sized undead.
        size = max((by_toughness if b.get("scales") or not b.get("size") else b["size"]
                    for _, b in bodies if not (b.get("kind") == "humanoid" and len(bodies) > 1)),
                   key=self._SIZES.index, default="Medium")
        race = next((b for _, b in bodies if b.get("kind") == "humanoid" and b.get("size") and not b.get("folk")), None)
        if race and self._SIZES.index(size) < self._SIZES.index(race["size"]):
            size = race["size"]  # a Human Horror is at least human-sized, whatever its toughness
        cr_n = float(Fraction(cr_key))
        floor = "Gargantuan" if cr_n >= 25 else "Huge" if cr_n >= 17 else None  # titans are titan-sized
        if floor and body.get("kind") != "humanoid" and self._SIZES.index(size) < self._SIZES.index(floor):
            size = floor
        dragon = self._dragon_base(card)
        cp = self._counterpart(card)[0]
        if cp:  # a D&D counterpart is its published size
            size = self.base_creatures[cp]["meta"].split()[0]
        elif dragon:  # a dragon is the size of its SRD age (ancient = Gargantuan), not of its card's toughness
            size = self.base_creatures[dragon]["meta"].split()[0]
        alignment = creature.get("meta", "").split(", ", 1)[1] if ", " in creature.get("meta", "") else (
            "any alignment" if body.get("humanoid") else "unaligned")
        alignment = next((body["alignment_by_color"][c] for c, _ in self._DRAGON_COLOURS
                          if c in (card.get("colors") or []) and c in body.get("alignment_by_color", {})), alignment)
        colour_kind = next((body.get("kind_by_color", {})[c] for c, _ in self._DRAGON_COLOURS
                            if c in (card.get("colors") or []) and c in body.get("kind_by_color", {})), None)
        classes = [t.lower() for t in words if t in ROLES]  # 5e writes the class in the tag: (human, warlock)
        kind = colour_kind or (body.get("kind", "monstrosity") + (" (%s)" % ", ".join([name.lower()] + classes)
                                                                  if body.get("kind") == "humanoid" else ""))
        creature["meta"] = "%s %s, %s" % (size, kind, alignment)
        if cp:  # size, type and alignment as published
            creature["meta"] = self.base_creatures[cp]["meta"]
        if body.get("senses") and body["senses"].split()[0] not in creature.get("Senses", ""):
            creature["Senses"] = ", ".join(filter(None, [body["senses"], creature.get("Senses", "")]))
        if body.get("speed") and not creature.get("Speed"):
            creature["Speed"] = body["speed"]

        colors = card.get("colors") or []
        order = [c for c, _ in self._DRAGON_COLOURS]  # R, U, B, G, W: the same pick as the dragon base
        dtype = next((body.get("by_color", {})[c] for c in sorted(colors, key=lambda c: order.index(c) if c in order else 9)
                      if c in body.get("by_color", {})), None)
        reach = 10 if self._SIZES.index(size) >= 3 else 5
        if not body.get("base") and not body.get("humanoid") and not self._dragon_base(card):
            for attack, physical in body.get("natural", [])[:2]:
                extra = " plus %s %s damage" % (dice_expression(DAMAGE_PER_ROUND[cr_key] / 4, 6), dtype or body["damage"]) \
                    if (dtype or body.get("damage")) else ""
                creature.setdefault("_hint", {})[attack.lower() + "."] = "body: %s natural weapon" % name
                inherited["Actions"] = compose.block(attack, (
                    "<i>Melee Weapon Attack:</i> +%d to hit, reach %d ft., one target. <i>Hit:</i> %s %s damage%s."
                    % (row["attack"], reach, dice_expression(DAMAGE_PER_ROUND[cr_key] / 2, 8), physical, extra))) + inherited["Actions"]
        # Type traits (type_map.TRAIT_DONORS): a real SRD / Tome of Beasts block per type, rescaled to the CR;
        # optional, so the price check drops them before the card's own meanings.
        for t in words:
            entry = BODIES.get(t) or ROLES.get(t) or {}
            got = self._donor(list(entry["trait"]), row, cr_key) if entry.get("trait") else None
            if got:
                before = {x.lower() for f in ("Traits", "Actions") for x in _BLOCK_RE.findall(creature[f])}
                self._append_blocks(creature, "Traits" if got[0] == "Traits" else "Actions", got[1],
                                    "type %s: %s's %s" % (t, entry["trait"][0], entry["trait"][1].rstrip(".")))
                for x in {x.lower() for f in ("Traits", "Actions") for x in _BLOCK_RE.findall(creature[f])} - before:
                    creature.setdefault("_prio", {})[x] = 1.5
        caster_done = False
        for role in roles:
            if role.get("weapon") and role.get("base") not in self.base_creatures:  # a base brings its own weapons
                w, wt = role["weapon"][0], role["weapon"][1]
                creature.setdefault("_hint", {})[w.lower() + "."] = "role: weapon"
                inherited["Actions"] = compose.block(w, (
                    "<i>Melee Weapon Attack:</i> +%d to hit, reach 5 ft., one target. <i>Hit:</i> %s %s damage."
                    % (row["attack"], dice_expression(DAMAGE_PER_ROUND[cr_key] / 2, 6), wt))) + inherited["Actions"]
            if role.get("caster") and not caster_done and "level spellcaster" not in creature["Traits"]:
                # The role prepares its own spells (spellbook.py), replacing a base monster's fixed list:
                # a Cleric is no copy of the SRD Priest, an Advisor no Noble with a rapier.
                inherited["Traits"] = "".join(b.group(0) for b in _FULL_BLOCK_RE.finditer(inherited["Traits"])
                                              if "level spellcaster" not in b.group(0))
                caster_done = True
                top = max_spell_level(cr_key)
                if body.get("kind") != "humanoid":  # a Dragon Wizard is a dragon first: it casts like the SRD Mage
                    top = min(top, 5)
                ability = {"INT": "Intelligence", "WIS": "Wisdom", "CHA": "Charisma"}.get(role.get("ability"), "Charisma")
                ident = self.colour_identity(card)
                oracle = " ".join(f.get("oracle_text") or "" for f in card.get("card_faces") or [card])
                book = spellbook.select(role["caster"], role.get("spells", {}), role.get("cantrips", []), oracle,
                                        card.get("colors") or [], ident["damage"],
                                        ident["words"] | self._affinity(card)["words"], top, card.get("name", ""))
                lines = ["Cantrips (at will): <i>%s</i>" % ", ".join(book[0])] if book.get(0) else []
                lines += ["%s level (%d slots): <i>%s</i>" % (_ordinal(lvl), self._SLOTS[lvl], ", ".join(book[lvl]))
                          for lvl in sorted(book) if lvl > 0]
                own = spellbook.card_spells(oracle, card.get("colors") or [], top)
                creature.setdefault("_hint", {})["spellcasting."] = "role: %s spells (SRD) chosen for this card%s" % (
                    role["caster"], ": card text -> %s" % ", ".join(own) if own else "")
                inherited["Traits"] = compose.block("Spellcasting", (
                    "The creature is a %s-level spellcaster. Its spellcasting ability is %s (spell save DC %d, +%d to "
                    "hit with spell attacks). It has the following %s spells prepared:<br>%s"
                    % (_ordinal(max(1, 2 * top - 1)), ability, creature["DC"], row["attack"], role["caster"],
                       "<br>".join(lines)))) + inherited["Traits"]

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
        spare = creature.setdefault("_spare", [])  # left out for room only: the price check may bring them back
        for block in blocks:
            if count("Traits") < limits["Traits"]:
                self._append_blocks(creature, "Traits", block)
            else:
                spare.append(("Traits", block))

        actions = [b.group(0) for b in _FULL_BLOCK_RE.finditer(inherited["Actions"])]
        if "humanoid" not in creature.get("meta", ""):
            # A dragon wizard keeps the mage's spells, not its dagger: humanoid weapon attacks need hands.
            hint = creature.get("_hint", {})
            human = {n for n, b in self.base_creatures.items() if "humanoid" in b.get("meta", "")}
            actions = [b for b in actions if not ("Weapon Attack" in b and hint.get(
                _BLOCK_RE.match(b).group(1).lower(), "").replace("base monster: ", "") in human)]
        # Some base records glued the next attack into their Multiattack paragraph; keep its first sentence.
        actions = [re.sub(r"(<h4>Multiattack\.</h4><p>[^.]*\.).*?</p>", r"\1</p>", b, flags=re.S)
                   if "<h4>Multiattack" in b and "Hit:" in b else b for b in actions]
        if re.search(r"level spellcaster", creature["Traits"] + inherited["Traits"]):
            # A wizard efreet casts; the efreeti's scimitar is the body donor's gear, not the character's.
            # Kept only when it would leave the creature without any attack.
            hint = creature.get("_hint", {})
            gear = [b for b in actions if "Weapon Attack" in b and hint.get(_BLOCK_RE.match(b).group(1).lower(), "").startswith("base monster")
                    and any(re.search(r"\b%ss?\b" % w, _BLOCK_RE.match(b).group(1).lower()) for w in WEAPON_DICE)]
            if gear and any("Hit:" in b for b in actions if b not in gear) or "Hit:" in creature["Actions"]:
                actions = [b for b in actions if b not in gear]
        multi = [b for b in actions if _BLOCK_RE.match(b).group(1).lower() == "multiattack."]
        # Two attacks, then a damaging save (breath), then other attacks, then the rest.
        pool = [b for b in actions if b not in multi]
        first = [b for b in pool if "Hit:" in b][:2]
        rank = lambda b: (0 if b in first else 1 if "saving throw" in b and "damage" in b else
                          2 if "Hit:" in b else 3)
        for block in sorted(pool, key=rank):
            if count("Actions") < limits["Actions"]:
                self._append_blocks(creature, "Actions", block)
            else:
                spare.append(("Actions", block))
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
