"""D&D statistics calculation utilities."""

import math
import re
from fractions import Fraction
from typing import Any, Dict, List, Sequence, Tuple

from config import (
    ATTRIBUTES,
    CHALLENGE_RATINGS,
    COLOR_TRAIT_BALANCE,
    KEYWORD_BALANCE,
    get_trait_budget,
)

# Most a stack of keywords may add to the CR's baseline save DC.
SAVE_DC_BONUS_CAP = 2


def parse_armor_class(ac_value: Any) -> int:
    """Parse armor class, handling string format."""
    if isinstance(ac_value, str):
        return int(ac_value.split()[0])
    return int(ac_value)


def parse_hit_points(hp_value: Any) -> int:
    """Parse hit points, handling string format."""
    if isinstance(hp_value, str):
        return int(hp_value.split()[0])
    return int(hp_value)


def calculate_ability_modifier(ability_score: int) -> int:
    """Calculate D&D ability modifier from ability score."""
    return (ability_score - 10) // 2


def get_cr_from_challenge(challenge_str: str) -> str:
    """Extract CR value from challenge string like '3 (700 XP)'."""
    return challenge_str.split()[0]


def snap_cr(score: float) -> str:
    """Snap a float CR score (a position on the CHALLENGE_RATINGS ladder) to its key."""
    keys = list(CHALLENGE_RATINGS)
    return keys[max(0, min(len(keys) - 1, math.floor(score + 0.5)))]


def defensive_stats(
    row: Dict[str, Any],
    power: float,
    toughness: float,
    hp_multiplier: float = 1.0,
    hp_delta: int = 0,
    ac_deltas: Sequence[int] = (),
) -> Tuple[int, int]:
    """Return (AC, HP) derived from the baseline *row* of the final CR.

    HP leans on the card's toughness share and stays within +-25% of the
    baseline; AC shifts by the average AC delta of the matched base creatures
    (baseline - actual, as stored by MonsterProcessor) and stays within +-2.
    """
    base_hp = row["Hit Points"]
    pt_total = power + toughness
    share = toughness / pt_total if pt_total > 0 else 0.5
    hp = base_hp * (0.75 + 0.5 * share) * hp_multiplier + hp_delta
    lo, hi = math.ceil(base_hp * 0.75), math.floor(base_hp * 1.25)
    hp = max(1, lo, min(hi, round(hp)))

    base_ac = row["Armor Class"]
    shift = round(sum(ac_deltas) / len(ac_deltas)) if ac_deltas else 0
    ac = max(base_ac - 2, min(base_ac + 2, base_ac - shift))
    return int(ac), int(hp)


class StatBlockCalculator:
    """Calculates D&D stat block values for creatures."""

    @staticmethod
    def merge_stats_from_types(
        base_creature: Dict[str, Any],
        type_creatures: list[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Merge ability scores from matched D&D type creatures.

        Base creatures store ability scores as ``10 + delta`` where delta is the
        deviation from the expected value for their own CR
        (see MonsterProcessor.process_monsters). We average those deltas and add
        the result to the card's already-CR-scaled base score, so the card keeps
        CR-appropriate scaling while inheriting the archetype's relative
        strengths and weaknesses. AC and HP are not merged here; see
        defensive_stats.
        """
        result = base_creature.copy()

        if not type_creatures:
            return result

        for attr in ATTRIBUTES:
            base_score = int(base_creature.get(attr, 10))
            deltas = [int(t.get(attr, 10)) - 10 for t in type_creatures]
            avg_delta = sum(deltas) // len(deltas)
            final_score = min(30, max(1, base_score + avg_delta))
            result[attr] = final_score
            result[f"{attr}_mod"] = calculate_ability_modifier(final_score)

        return result

    @staticmethod
    def calculate_card_cr(cmc: float, power: float, toughness: float, rarity: str = "common",
                          mana_cost: str = "", colors: int = 0, edhrec_rank: int = 0, extra_mana: float = 0.0) -> float:
        """Target CR score (ladder position, see snap_cr) for a card before traits.

        Mana value sets the tier (coloured pips count 1.15 mana, each colour past the first adds 1/4
        step): 1 -> 1/8, 2 -> 1/2, 3 -> 1, 4 -> 3, 5 -> 4,
        6 -> 6, 7 -> 7, 8 -> 9, +1.5 ladder steps per mana after that. Power +
        toughness against the vanilla curve (2 per mana) moves it one step per
        doubling (max 2); rarity adds at most 3/4 of a step. Creature type and
        rarity no longer inflate the tier: a mythic 2-drop is still a 2-drop.
        *extra_mana* (see extra_cost_mana) is what additional costs and upkeep drawbacks are worth in mana.
        """
        mv = max(1.0, cmc + extra_mana)
        pt = power + toughness
        if pt <= 0:
            return 0.0
        # Coloured mana is harder to pay than generic: each coloured pip (hybrid and Phyrexian too) counts 1.15.
        pips = len(re.findall(r"\{[^}]*[WUBRG][^}]*\}", mana_cost or ""))
        score = 1.5 * (mv + PIP_WEIGHT * pips) - 0.25
        score += COLOR_STEP * max(0, colors - 1)  # each colour past the first: a quarter step
        score += power_nudge(edhrec_rank)
        score += max(-2.0, min(2.0, math.log2(pt / (2 * mv))))
        score += RARITY_STEP.get(rarity, 0.0)
        return max(0.0, score)


# What extra casting costs and staying-in-play drawbacks are worth in mana: the card's stats were paid
# for partly with them, so they count like mana value. ponytail: hand-set heuristics, capped at 3 mana.
ADDITIONAL_COST = ((r"\bsacrifice", 2.0), (r"\bdiscard", 1.0), (r"pay \d+ life|exile [^.]*graveyard|\btap ", 0.5))
EXTRA_COSTS = (
    (r"when [^.]* enters[^.]*, sacrifice (?:a|an|two|another) ", 2.0),
    (r"sacrifice (?:this creature|~) at the beginning of the next end step|at the beginning of the end step, sacrifice (?:this creature|~)", 2.0),
    (r"cumulative upkeep|\becho\b|vanishing \d|fading \d", 1.0),
    (r"at the beginning of your upkeep, [^.]*(?:sacrifice|unless you pay|you lose \d+ life|discard)", 1.0),
    (r"doesn't untap during your untap step", 1.0),
    (r"can't block|can't attack", 0.5),
)


def extra_cost_mana(oracle: str, name: str = "") -> float:
    text = re.sub(r"\([^)]*\)", "", (oracle or "").lower()).replace((name or "").lower().split(" // ")[0] or "\0", "~")
    # An activated ability's cost or effect is optional, not a drawback ("{2}: +1/+1 ... sacrifice it at end step").
    text = "\n".join(line for line in text.split("\n") if not re.match(r"[^:]*\}[^:]*:", line))
    text = re.sub(r"[^.\n]*\byou may\b[^.\n]*\.?", "", text)  # "you may sacrifice ..." is a choice, not a cost
    total = 0.0
    for sentence in re.findall(r"as an additional cost to cast[^.]*", text):
        options = [v for pattern, v in ADDITIONAL_COST if re.search(pattern, sentence)]
        if options:  # "sacrifice a creature, discard a card, or pay 4 life": the caster pays the cheapest
            total += min(options) if " or " in sentence else sum(options)
    total += sum(v for pattern, v in EXTRA_COSTS if re.search(pattern, text, re.M))
    return min(3.0, total)


RARITY_STEP = {"common": 0.0, "uncommon": 0.25, "rare": 0.5, "mythic": 0.75}
# EDHREC rank (Scryfall `edhrec_rank`, lower = played more): how strong players judge the card, as a small
# nudge only. It measures Commander popularity, not combat (Llanowar Elves ranks 54th), so it never moves a
# creature more than 3/8 of a step (halved: iconic legends multiply it, so Niv-Mizzet, Parun's popularity
# put it above the 5-colour Niv-Mizzets). Cut-offs are the 2/5/15/60% points of the creature ranks (Nov 2026).
RANK_NUDGE = ((1272, 0.375), (2480, 0.25), (6036, 0.125), (20998, 0.0))


def power_nudge(rank: int) -> float:
    if not rank:
        return 0.0  # unranked: new or unplayed, no signal
    return next((step for limit, step in RANK_NUDGE if rank <= limit), -0.25)


PIP_WEIGHT = 0.15  # extra mana value per coloured pip ("a bit" more than generic)
COLOR_STEP = 0.6  # extra CR steps per colour beyond the first: a 5-colour Niv-Mizzet outranks the 2-colour one


# ----------------------------------------------------------------------
# Damage / attack scaling
# ----------------------------------------------------------------------

_DIE_SIZES = (4, 6, 8, 10, 12, 20)
_BONUS = r"(?:\s*(?P<{0}>[+\-−–])\s*(?P<{1}>\d+))?"
# One pattern for every damage roll: "7 (1d8 + 3)", a bare "2d6" that is
# followed by damage / hit points, or a flat "Hit: 1 piercing damage".
# ponytail: bare dice that are not damage or healing (durations, counts) are
# left untouched on purpose; flat damage outside "Hit:" is not scaled.
_DICE_RE = re.compile(
    r"\b(?:(?P<avg>\d+) \((?P<n>\d+)d(?P<s>\d+)" + _BONUS.format("sign", "b") + r"\)"
    r"|(?P<n2>\d+)d(?P<s2>\d+)" + _BONUS.format("sign2", "b2")
    + r"(?=\s+(?:\w+ ){0,2}(?:damage|hit points))"
    r"|(?:(?<=Hit: )|(?<=Hit:</i> )|(?<=Hit:</em> ))(?P<flat>\d+)(?= \w+ damage))"
)
_TO_HIT_RE = re.compile(r"\+(\d+) to hit( with spell attacks)?")


def dice_expression(target: float, sides: int = 6, bonus: int = 0) -> str:
    """Return 'avg (NdS + B)' whose average is close to *target* ('1' if tiny)."""
    if target < 1.5:
        return "1"
    if bonus > 0:
        bonus = max(0, min(bonus, int(target - 2.5)))  # leave room for one d4
    while sides > 4 and (sides + 1) / 2 + bonus > target:
        sides = max((d for d in _DIE_SIZES if d < sides), default=4)
    while sides < 12 and (target - bonus) / ((sides + 1) / 2) > 4:  # 3d10 over 5d6
        sides = min(d for d in _DIE_SIZES if d > sides)
    count = max(1, round((target - bonus) / ((sides + 1) / 2)))
    avg = max(1, math.floor(count * (sides + 1) / 2 + bonus))
    tail = f" + {bonus}" if bonus > 0 else f" - {-bonus}" if bonus < 0 else ""
    return f"{avg} ({count}d{sides}{tail})"


def scale_rolls(html: str, factor: float, attack_delta: int = 0, spell_attack: Any = 0) -> str:
    """Scale every damage roll in *html* by *factor* and shift attack bonuses.

    Printed averages are always recomputed from the emitted dice. Weapon
    attacks move by *attack_delta*; spell attacks are set to *spell_attack*.
    """

    def _roll(m: re.Match) -> str:
        if m.group("flat"):
            return dice_expression(int(m.group("flat")) * factor)
        n = int(m.group("n") or m.group("n2"))
        sides = int(m.group("s") or m.group("s2"))
        bonus = int(m.group("b") or m.group("b2") or 0)
        if (m.group("sign") or m.group("sign2") or "+") != "+":
            bonus = -bonus
        target = (n * (sides + 1) / 2 + bonus) * factor
        # The flat bonus stands for an ability modifier: it shrinks with the
        # roll but never grows, extra damage comes from more or bigger dice.
        return dice_expression(target, sides, bonus if factor >= 1 else round(bonus * factor))

    def _to_hit(m: re.Match) -> str:
        if m.group(2):
            return m.group(0) if spell_attack is None else f"+{spell_attack} to hit with spell attacks"
        return f"+{max(0, int(m.group(1)) + attack_delta)} to hit"

    return _TO_HIT_RE.sub(_to_hit, _DICE_RE.sub(_roll, html))


# Damage per round: published-monster medians to CR 12, the DMG curve scaled to meet them above.
# ponytail: lives here, not in CHALLENGE_RATINGS, to keep config.py untouched.
DAMAGE_PER_ROUND = dict(zip(CHALLENGE_RATINGS, (
    2, 5, 6, 8, 11, 13, 17, 22, 26, 28, 36, 40, 43, 46, 50, 52, 56, 60, 64, 68, 72, 75, 79, 83, 91, 98, 104, 110, 117, 124, 130, 136, 143, 150,
) + tuple(150 + 7 * d for d in range(1, 31))))  # past CR 30: +7 a step, like the table's last steps
# Per-round damage may exceed the table by this much (and a few points of slack).
DPR_SLACK = 1.15
_NUMBER_WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6}
_BLOCK_RE = re.compile(r"<property-block>.*?</property-block>", re.S)


def _block_damage(block: str) -> float:
    return sum(int(m.group("avg") or m.group("flat") or 0) for m in _DICE_RE.finditer(block))


def attack_damage(actions: str) -> Tuple[float, float]:
    """Return (damage per round, biggest single attack) for an Actions block.

    Attacks are the blocks with "Hit:"; Multiattack repeats the average attack.
    """
    hits = [_block_damage(b) for b in _BLOCK_RE.findall(actions) if "Hit:" in b and not is_multiattack(b)]
    if not hits:
        return 0.0, 0.0
    n = 1
    for b in _BLOCK_RE.findall(actions):
        if is_multiattack(b):
            words = re.findall(r"\b(two|three|four|five|six|\d)\b", b.lower())
            n = max([_NUMBER_WORDS.get(w) or int(w) for w in words] or [1])
    return n * sum(hits) / len(hits) if n > 1 else max(hits), max(hits)


def is_multiattack(block: str) -> bool:
    """Multiattack block, also after flavor renamed it ("Fang and Claw.")."""
    if "<h4>Multiattack" in block or "<h4>Multiattack" in block.replace("multiattack", "Multiattack"):
        return True
    return "Hit:" not in block and "saving throw" not in block and bool(
        re.search(r"\b(?:makes?|lashes out with|presses in with)\b[^.]*\b(?:two|three|four|five)\b[^.]*\battacks?\b", block))


def fit_attack_damage(actions: str, cr_key: str, traits: str = "") -> str:
    """Bring the round's damage onto the DMG table: add a Multiattack and raise weak hits, then cap.

    From CR 3 a creature with one attack option attacks twice (three times
    from CR 11), and a round worth less than 3/4 of the table is scaled up
    (at most x3).
    """
    target = DAMAGE_PER_ROUND[cr_key]
    blocks = _BLOCK_RE.findall(actions)
    hits = [b for b in blocks if "Hit:" in b]
    i = list(CHALLENGE_RATINGS).index(cr_key)
    if hits and i >= list(CHALLENGE_RATINGS).index("3") and not any(is_multiattack(b) for b in blocks + _BLOCK_RE.findall(traits)):
        title = re.search(r"<h4>(.*?)\.?</h4>", hits[0]).group(1)
        title = re.sub(r"\s*\(.*?\)", "", title)
        count = "three" if i >= list(CHALLENGE_RATINGS).index("11") else "two"
        actions = ("<property-block><h4>Multiattack.</h4><p>This creature makes %s %s attacks.</p></property-block>"
                   % (count, title.lower())) + actions
    per_round, _ = attack_damage(actions)
    if 0 < per_round < 0.75 * target:
        factor = min(3.0, 0.9 * target / per_round)
        actions = _BLOCK_RE.sub(
            lambda m: scale_rolls(m.group(0), factor, 0, None) if "Hit:" in m.group(0) else m.group(0), actions
        )
    return cap_attack_damage(actions, cr_key)


def cap_attack_damage(actions: str, cr_key: str) -> str:
    """Scale every attack's damage down so the round stays near the DMG table."""
    target = DAMAGE_PER_ROUND[cr_key]
    for i in range(5):  # dice rounding can overshoot a little; shave again
        per_round, single = attack_damage(actions)
        per_round = max(per_round, single)  # no lone hit above the round budget either
        if per_round <= target:
            break
        factor = target / per_round * 0.9 ** i
        actions = _BLOCK_RE.sub(
            lambda m: scale_rolls(m.group(0), factor, 0, None) if "Hit:" in m.group(0) else m.group(0), actions
        )
    # Breath weapons and bursts: one target's share stays within the round budget too.
    def _save(m: re.Match) -> str:
        block, worst = m.group(0), save_damage(m.group(0))
        return scale_rolls(block, target / worst, 0, None) if "Hit:" not in block and worst > target else block
    return _BLOCK_RE.sub(_save, actions)


# ----------------------------------------------------------------------
# Trait budget
# ----------------------------------------------------------------------

def apply_trait_adjustments(
    cr: float,
    keywords: List[str],
    color_traits: List[str],
) -> Dict[str, Any]:
    """Pick the keyword / colour traits that fit the trait budget.

    Args:
        cr: Raw CR score of the card (before traits).
        keywords: MTG keywords found on the card.
        color_traits: Colour trait keys for the card.

    Returns:
        {"cr": adjusted score, "keywords": applied keywords,
         "color_traits": applied colour traits, "hp_multiplier", "hp_delta",
         "save_dc_bonus", "budget_left" (points the retrieved abilities may still spend)}.
    """
    # Budget follows the CR the bare card would get, so sub-CR-1 creatures
    # carry at most one simple trait.
    trait_budget = get_trait_budget(float(Fraction(snap_cr(cr))))
    spent = 0
    applied: Dict[str, List[str]] = {"keywords": [], "color_traits": []}
    cr_shift = 0.0
    hp_delta = 0
    hp_multiplier = 1.0
    save_dc_bonus = 0

    # Keywords first, then colour traits; cheapest first within each group.
    for group, names, table in (
        ("keywords", keywords, KEYWORD_BALANCE),
        ("color_traits", color_traits, COLOR_TRAIT_BALANCE),
    ):
        candidates = [n for n in names if "cost" in table.get(n, {})]
        for name in sorted(candidates, key=lambda n: table[n]["cost"]):
            balance = table[name]
            if spent + balance["cost"] > trait_budget:
                continue
            spent += balance["cost"]
            applied[group].append(name)
            cr_shift += (balance.get("cr_offense", 0.0) + balance.get("cr_defense", 0.0)) / 2.0
            hp_delta += balance.get("hp_delta", 0)
            hp_multiplier *= balance.get("hp_multiplier", 1.0)
            save_dc_bonus += balance.get("save_dc_delta", 0)

    return {
        "cr": cr + cr_shift,
        "keywords": applied["keywords"],
        "color_traits": applied["color_traits"],
        "hp_multiplier": hp_multiplier,
        "hp_delta": hp_delta,
        "save_dc_bonus": min(SAVE_DC_BONUS_CAP, save_dc_bonus),
        "budget_left": trait_budget - spent,
    }


# ----------------------------------------------------------------------
# DMG audit: the CR the finished stat block actually earns
# ----------------------------------------------------------------------

CR_KEYS = list(CHALLENGE_RATINGS)
_SAVE_DMG_RE = re.compile(r"saving throw.{0,120}?taking (\d+) \(", re.S)


def save_damage(actions: str) -> float:
    """Biggest damage a single save-based action (breath, burst) deals to one target."""
    return max((int(m) for m in _SAVE_DMG_RE.findall(actions)), default=0)


def audit_cr(rec: Dict[str, Any]) -> str:
    """DMG method: average of defensive CR (HP, AC) and offensive CR (damage, to-hit/DC).

    ponytail: ignores spells, legendary actions and condition riders; good
    enough to catch blocks whose numbers disagree with their printed CR.
    """
    hp = parse_hit_points(rec["Hit Points"])
    if rec.get("Damage Immunities"):
        hp *= 1.5
    elif rec.get("Damage Resistances"):
        hp *= 1.25
    d = min(range(len(CR_KEYS)), key=lambda i: abs(CHALLENGE_RATINGS[CR_KEYS[i]]["Hit Points"] - hp))
    d += (parse_armor_class(rec["Armor Class"]) - CHALLENGE_RATINGS[CR_KEYS[d]]["Armor Class"]) // 2

    actions = rec.get("Actions") or ""
    per_round, _ = attack_damage(actions)
    dpr = max(per_round, save_damage(actions))
    o = next((i for i, k in enumerate(CR_KEYS) if DAMAGE_PER_ROUND[k] >= dpr), len(CR_KEYS) - 1)
    hits = [int(x) for x in re.findall(r"\+(\d+) to hit(?! with spell)", actions)]
    if hits:
        o += (max(hits) - CHALLENGE_RATINGS[CR_KEYS[o]]["attack"]) // 2
    clamp = lambda i: max(0, min(len(CR_KEYS) - 1, i))
    return CR_KEYS[clamp(round((clamp(d) + clamp(o)) / 2))]


# ----------------------------------------------------------------------
# Spellcasting scaled to CR
# ----------------------------------------------------------------------

# SRD spell levels 2-9; anything unlisted counts as a cantrip or 1st level.
_SPELL_LEVELS = {lvl: set(names.split(", ")) for lvl, names in {
    2: "acid arrow, aid, alter self, animal messenger, arcane lock, augury, barkskin, blindness/deafness, blur, "
       "branding smite, calm emotions, continual flame, darkness, darkvision, detect thoughts, enhance ability, "
       "enlarge/reduce, find traps, flaming sphere, gentle repose, gust of wind, heat metal, hold person, "
       "invisibility, knock, lesser restoration, levitate, locate object, magic mouth, magic weapon, mirror image, "
       "misty step, moonbeam, pass without trace, prayer of healing, protection from poison, ray of enfeeblement, "
       "scorching ray, see invisibility, shatter, silence, spider climb, spike growth, spiritual weapon, suggestion, "
       "warding bond, web, zone of truth",
    3: "animate dead, beacon of hope, bestow curse, blink, call lightning, clairvoyance, counterspell, "
       "create food and water, daylight, dispel magic, fear, fireball, fly, gaseous form, glyph of warding, haste, "
       "hypnotic pattern, lightning bolt, magic circle, major image, meld into stone, nondetection, plant growth, "
       "protection from energy, remove curse, revivify, sending, sleet storm, slow, speak with dead, "
       "spirit guardians, stinking cloud, tongues, vampiric touch, water breathing, water walk, wind wall",
    4: "arcane eye, banishment, blight, confusion, conjure minor elementals, control water, death ward, "
       "dimension door, divination, dominate beast, fire shield, freedom of movement, giant insect, "
       "grasping vine, greater invisibility, guardian of faith, hallucinatory terrain, ice storm, locate creature, "
       "phantasmal killer, polymorph, stoneskin, wall of fire",
    5: "animate objects, antilife shell, awaken, cloudkill, commune, commune with nature, cone of cold, "
       "conjure elemental, contact other plane, contagion, creation, dispel evil and good, dominate person, dream, "
       "flame strike, geas, greater restoration, hallow, hold monster, insect plague, legend lore, "
       "mass cure wounds, mislead, modify memory, passwall, planar binding, raise dead, reincarnate, scrying, "
       "seeming, telekinesis, teleportation circle, tree stride, wall of force, wall of stone",
    6: "blade barrier, chain lightning, circle of death, contingency, create undead, disintegrate, eyebite, "
       "find the path, flesh to stone, forbiddance, globe of invulnerability, guards and wards, harm, heal, "
       "heroes' feast, magic jar, mass suggestion, move earth, planar ally, programmed illusion, sunbeam, "
       "transport via plants, true seeing, wall of ice, wall of thorns, wind walk, word of recall",
    7: "conjure celestial, delayed blast fireball, divine word, etherealness, finger of death, fire storm, "
       "forcecage, mirage arcane, plane shift, prismatic spray, project image, regenerate, resurrection, "
       "reverse gravity, sequester, simulacrum, symbol, teleport",
    8: "animal shapes, antimagic field, antipathy/sympathy, clone, control weather, demiplane, dominate monster, "
       "earthquake, feeblemind, glibness, holy aura, incendiary cloud, maze, mind blank, power word stun, sunburst",
    9: "astral projection, foresight, gate, imprisonment, mass heal, meteor swarm, power word kill, "
       "prismatic wall, shapechange, storm of vengeance, time stop, true polymorph, true resurrection, weird, wish",
}.items()}
SPELL_LEVEL = {name: lvl for lvl, names in _SPELL_LEVELS.items() for name in names}
_SLOT_LINE_RE = re.compile(
    r"<p>\s*(\d)(?:st|nd|rd|th) level \(\d+ slots?\):([^<]*(?:<(?!/p>)[^<]*)*)</p>"
    r"|(?:<br>|\s-)\s*(\d)(?:st|nd|rd|th) level \(\d+ slots?\):(.*?)(?=<br>|\s-\s|</p>)", re.S)
_DAILY_RE = re.compile(r"(\d/day(?: each)?|At will):\s*(.*?)(?=<br>|</p>)", re.S | re.I)
_CASTER_RE = re.compile(r"(\d+)(?:st|nd|rd|th)-level spellcaster")


def max_spell_level(cr_key: str) -> int:
    """Highest spell level a creature of this CR may cast (Mage CR 6: 5th, Archmage CR 12: 8th-9th)."""
    cr = float(Fraction(cr_key))
    if cr < 1:
        return 1 if cr >= 1 / 4 else 0  # Acolyte (CR 1/4) is the smallest caster with slots
    return min(9, int(cr) // 2 + 2)


def _spell_name(raw: str) -> str:
    return re.sub(r"\s*\(.*?\)|<[^>]+>|\*", "", raw).strip().lower()


def trim_spells(html: str, cr_key: str) -> str:
    """Drop spells above the CR's spell level and lower the caster level to match."""
    top = max_spell_level(cr_key)
    if "spell" not in html:
        return html
    dropped = set()

    def _slots(m: re.Match) -> str:
        if int(m.group(1) or m.group(3)) <= top:
            return m.group(0)
        dropped.update(_spell_name(s) for s in (m.group(2) or m.group(4)).split(","))
        return ""

    def _daily(m: re.Match) -> str:
        keep = []
        for raw in m.group(2).split(","):
            if SPELL_LEVEL.get(_spell_name(raw), 1) > top:
                dropped.add(_spell_name(raw))
            else:
                keep.append(re.sub(r"<[^>]+>", "", raw).strip())
        joined = ", ".join(keep)
        if "<i>" in m.group(2):
            joined = "<i>%s</i>" % joined
        return f"{m.group(1)}: {joined}" if keep else ""

    html = _SLOT_LINE_RE.sub(_slots, html)
    html = _DAILY_RE.sub(_daily, html)
    html = _CASTER_RE.sub(lambda m: "%s-level spellcaster" % _ordinal(min(int(m.group(1)), max(1, 2 * top - 1))), html)
    html = re.sub(r"\ban (?=\d+(?:st|nd|rd|th)-level)", lambda m: "an " if re.match(r"(8|11|18)\D", m.string[m.end():]) else "a ", html)
    dropped |= {n for n, lvl in SPELL_LEVEL.items() if lvl > top and re.search(r"\b%s\b" % re.escape(n), html)}

    def _sentence(m: re.Match) -> str:  # "Before combat it casts mind blank..." and similar
        text = m.group(0)
        if re.search(r"\bspells?\b|\bcasts?\b", text) and any(re.search(r"\b%s\b" % re.escape(n), text) for n in dropped):
            return ""
        return text

    html = re.sub(r"[^.<>:]+\.\s*", _sentence, html)
    html = re.sub(r"<p>\s*</p>|(<br>\s*){2,}", lambda m: "<br>" if m.group(1) else "", html)
    html = html.replace("<br></p>", "</p>").replace("<p><br>", "<p>")
    # An innate spellcasting block whose every spell was above this CR is dropped, not left as a bare header.
    return re.sub(r"<property-block><h4>Innate Spellcasting[^<]*</h4>(?:(?!</property-block>).)*?</property-block>",
                  lambda m: m.group(0) if re.search(r"(?:at will|/day(?: each)?):\s*(?:<i>)?\s*[A-Za-z]", m.group(0), re.I) else "",
                  html, flags=re.S)


def _ordinal(n: int) -> str:
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


_LIST_LABEL = r"(?:Cantrips \(at will\)|\d(?:st|nd|rd|th) level \(\d+ slots?\)|\d/day(?: each)?|At will)"
_SC_BLOCK = r"<property-block><h4>%s\.?</h4><p>(.*?)</p></property-block>"


def tidy_spellcasting(traits: str) -> str:
    """One spellcasting block per creature, one spell list per line, spell names in italics.

    SRD lists arrive as "\\n- 1st level (4 slots): ..." (or flattened to " - ") and HTML collapses them.
    An Innate Spellcasting block next to a Spellcasting block is folded into it as an extra
    "1/day each:" line (spells it already prepares are dropped), so the creature has a single block.
    """
    def lines(p: str) -> str:
        p = re.sub(r"\s*(?:\n\s*)*(?:^|\s|:)-\s+(?=%s)" % _LIST_LABEL, lambda m: (":" if m.group(0).lstrip().startswith(":") else "") + "<br>", p)
        p = re.sub(r"(?:<br>\s*)+", "<br>", re.sub(r"\n+", "<br>", p))
        return re.sub(r"(?<=<br>)(%s):\s*([^<\s][^<]*)" % _LIST_LABEL, lambda m: "%s: <i>%s</i>" % (m.group(1), m.group(2).strip()), p)

    # Flavor may rename the block ("Scholar Craft."), so blocks are found by their text, not their title.
    traits = re.sub(_SC_BLOCK % r"([^<]*?)", lambda m: m.group(0).replace(m.group(2), lines(m.group(2)))
                    if re.search(_LIST_LABEL, m.group(2)) else m.group(0), traits, flags=re.S)
    full = re.findall(r"<property-block>.*?</property-block>", traits, re.S)
    main = next((b for b in full if re.search(r"level spellcaster", b)), None)
    innate = next((b for b in full if b != main and re.search(r"innate|innately", b, re.I)
                   and re.search(r"/day|At will", b, re.I)), None)
    if not (main and innate):
        return traits
    main_p, innate_p = re.search(r"<p>(.*)</p>", main, re.S).group(1), re.search(r"<p>(.*)</p>", innate, re.S).group(1)
    known = {_spell_name(s) for s in re.findall(r"<i>(.*?)</i>", main_p) for s in s.split(",")}
    extra = []
    for label, names in re.findall(r"(\d/day(?: each)?|At will):\s*(?:<i>)?([^<]*)", innate_p, re.I):
        keep = [n.strip().lower() for n in names.split(",") if n.strip() and _spell_name(n) not in known]
        if keep:
            extra.append("%s: <i>%s</i>" % ("1/day each" if label[0].isdigit() and len(keep) > 1 and "each" not in label
                                          else label, ", ".join(keep)))
    new_main = main.replace(main_p, main_p + "".join("<br>" + e for e in extra))
    return traits.replace(innate, "").replace(main, new_main)


if __name__ == "__main__":
    assert extra_cost_mana("As an additional cost to cast this spell, sacrifice a creature.") == 2.0
    assert extra_cost_mana("Echo {3}{R}\nTrample") == 1.0
    assert extra_cost_mana("At the beginning of your upkeep, sacrifice Foo unless you pay {1}.", "Foo") == 1.0
    assert extra_cost_mana("Flying") == 0
    assert extra_cost_mana("As an additional cost to cast this spell, sacrifice a creature, discard a card, or pay 4 life.") == 0.5
    assert extra_cost_mana("Create a token copy. Sacrifice it at the beginning of the next end step.") == 0
    assert extra_cost_mana("As an additional cost to cast this spell, you may sacrifice any number of creatures.") == 0
    assert extra_cost_mana("Echo {2}{R} (At the beginning of your upkeep, ... sacrifice it unless you pay its echo cost.)") == 1.0
    assert extra_cost_mana("{2}: It gets +1/+1. Sacrifice it at the beginning of the next end step.") == 0
    srd = ("<property-block><h4>Innate Spellcasting.</h4><p>Innately:<br>1/day each: <i>Shield, Fire Bolt, Sleep</i></p></property-block>"
           "<property-block><h4>Scholar Craft.</h4><p>A 5th-level spellcaster. It has the following wizard spells prepared: - Cantrips (at will): fire bolt, light"
           " - 1st level (4 slots): shield, magic missile</p></property-block>")
    out = tidy_spellcasting(srd)
    assert "Innate" not in out, out
    assert "prepared:<br>Cantrips (at will): <i>fire bolt, light</i><br>1st level (4 slots): <i>shield, magic missile</i><br>1/day each: <i>sleep</i>" in out, out
    nl = "<property-block><h4>Spellcasting.</h4><p>Spells:\n\n- Cantrips (at will): light\n- 1st level (3 slots): bless</p></property-block>"
    assert "Spells:<br>Cantrips (at will): <i>light</i><br>1st level (3 slots): <i>bless</i>" in tidy_spellcasting(nl), tidy_spellcasting(nl)
    print("tidy_spellcasting ok")


# PHB weapon dice (count, sides). A named weapon hits for its own die; the rest becomes a rider.
WEAPON_DICE = {
    "dagger": (1, 4), "club": (1, 4), "sickle": (1, 4), "light hammer": (1, 4), "whip": (1, 4), "dart": (1, 4),
    "sling": (1, 4), "shortsword": (1, 6), "scimitar": (1, 6), "mace": (1, 6), "handaxe": (1, 6), "javelin": (1, 6),
    "spear": (1, 6), "quarterstaff": (1, 6), "trident": (1, 6), "shortbow": (1, 6), "hand crossbow": (1, 6),
    "rapier": (1, 8), "longsword": (1, 8), "battleaxe": (1, 8), "warhammer": (1, 8), "morningstar": (1, 8),
    "flail": (1, 8), "war pick": (1, 8), "light crossbow": (1, 8), "longbow": (1, 8), "heavy crossbow": (1, 10),
    "glaive": (1, 10), "halberd": (1, 10), "pike": (1, 10), "greataxe": (1, 12), "lance": (1, 12),
    "greatsword": (2, 6), "maul": (2, 6),
}
RIDER_BY_COLOR = {"W": "radiant", "U": "cold", "B": "poison", "R": "fire", "G": "poison"}
_SIZE_DICE = {"Large": 2, "Huge": 3, "Gargantuan": 4}  # SRD giants and ogres roll weapon dice per size step
_WEAPON_HIT_RE = re.compile(r"(<i>Hit:</i>|Hit:)\s*\d+ \((\d+)d(\d+)(?: ([+-]) (\d+))?\) (\w+) damage")


FINESSE = {"dagger", "rapier", "scimitar", "shortsword", "whip"}
WEAPON_TYPE = {w: "piercing" for w in ("dagger", "dart", "shortsword", "rapier", "morningstar", "war pick", "spear",
                                       "javelin", "trident", "pike", "lance", "shortbow", "longbow", "hand crossbow",
                                       "light crossbow", "heavy crossbow")}
WEAPON_TYPE.update({w: "bludgeoning" for w in ("club", "light hammer", "mace", "quarterstaff", "warhammer", "maul", "flail", "sling")})
WEAPON_TYPE.update({w: "slashing" for w in ("sickle", "whip", "scimitar", "handaxe", "longsword", "battleaxe", "glaive",
                                            "halberd", "greataxe", "greatsword")})
RANGED = {"dart", "sling", "shortbow", "hand crossbow", "light crossbow", "longbow", "heavy crossbow"}


def weapon_riders(actions: str, size: str = "Medium", colors: List[str] = (), damage: str = None,
                  str_mod: int = None, dex_mod: int = None) -> str:
    """A named weapon hits for its own die plus the wielder's modifier (DEX for ranged, the better of STR/DEX for
    finesse); a dagger that hit for 4d4 + 1 becomes 1d4 + mod piercing plus 3d4 poison (DMG 'extra damage' style).
    *damage* is the colour identity's type on the creature's plane (color_identity.py); physical ones fall back."""
    rider_type = damage if damage and damage not in ("piercing", "slashing", "bludgeoning") else \
        next((RIDER_BY_COLOR[c] for c in "BGRUW" if c in (colors or [])), "poison")
    mult = _SIZE_DICE.get(size, 1)

    def _block(b: str) -> str:
        title = re.search(r"<h4>(.*?)\.?</h4>", b)
        weapon = next((w for w in sorted(WEAPON_DICE, key=len, reverse=True)
                       if title and re.search(r"\b%ss?\b" % w, title.group(1).lower())), None)
        m = _WEAPON_HIT_RE.search(b)
        if not weapon or not m:
            return b
        ridden = b[m.end():m.end() + 6].startswith(" plus")  # a rider is already there: only add the modifier
        n, sides, bonus = int(m.group(2)), int(m.group(3)), int(m.group(5) or 0) * (-1 if m.group(4) == "-" else 1)
        total = n * (sides + 1) / 2 + bonus
        if str_mod is not None:
            bonus = dex_mod if weapon in RANGED else max(str_mod, dex_mod) if weapon in FINESSE else str_mod
        wn, ws = WEAPON_DICE[weapon]
        wn *= mult
        extra = total - wn * (ws + 1) / 2 - bonus
        k = max(1, round(extra / ((ws + 1) / 2))) if extra >= (ws + 1) / 2 and not ridden else 0  # within one die: none
        tail = " + %d" % bonus if bonus > 0 else " - %d" % -bonus if bonus < 0 else ""
        hit = "%s %d (%dd%d%s) %s damage" % (m.group(1), max(1, math.floor(wn * (ws + 1) / 2 + bonus)), wn, ws, tail, m.group(6))
        if k:
            hit += " plus %d (%dd%d) %s damage" % (math.floor(k * (ws + 1) / 2), k, ws, rider_type)
        return b[:m.start()] + hit + b[m.end():]

    return _BLOCK_RE.sub(lambda m: _block(m.group(0)) if "Hit:" in m.group(0) else m.group(0), actions)


if __name__ == "__main__":
    d = ("<property-block><h4>Dagger.</h4><p><i>Melee or Ranged Weapon Attack:</i> +4 to hit, reach 5 ft. or range 20/60 ft., "
         "one target. <i>Hit:</i> 11 (4d4 + 1) piercing damage.</p></property-block>")
    out = weapon_riders(d, "Medium", ["U"])
    assert "<i>Hit:</i> 3 (1d4 + 1) piercing damage plus 7 (3d4) cold damage." in out, out
    assert weapon_riders(d.replace("4d4", "1d4"), "Medium", []) == d.replace("4d4", "1d4")
    assert "4 (2d4) poison" not in weapon_riders(d, "Large", []) and "(2d4 + 1) piercing damage plus 5 (2d4) poison" in weapon_riders(d, "Large", [])
    print("weapon_riders ok")
