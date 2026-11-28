"""D&D statistics calculation utilities."""

import math
import re
from fractions import Fraction
from typing import Any, Dict, List, Sequence, Tuple

from config import (
    ATTRIBUTES,
    CHALLENGE_RATINGS,
    COLOR_TRAIT_BALANCE,
    CR_LADDER,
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
    """Snap a float CR score to a CHALLENGE_RATINGS key through CR_LADDER."""
    for upper, key in CR_LADDER:
        if score < upper:
            return key
    return str(min(30, round(score)))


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
    def calculate_card_cr(
        rarity_multiplier: float,
        cmc: float,
        power_toughness: float,
        keyword_count: int = 0,
    ) -> float:
        """Calculate the raw CR score for a card (snapped later by snap_cr).

        Formula: log(rarity * PT / CMC) + CMC, with a keyword bonus (max +2).
        """
        if power_toughness <= 0:
            return 0.0

        effective_cmc = max(1.0, cmc)  # guard against CMC=0

        try:
            base_cr = math.log(rarity_multiplier / (effective_cmc / power_toughness)) + effective_cmc
            # Each keyword implies added mechanical complexity (~0.3 CR), capped at +2
            kw_bonus = min(2.0, keyword_count * 0.3)
            return max(0.0, base_cr + kw_bonus)
        except (ValueError, ZeroDivisionError):
            return 0.0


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


# DMG "Monster Statistics by Challenge Rating": damage per round.
# ponytail: lives here, not in CHALLENGE_RATINGS, to keep config.py untouched.
DAMAGE_PER_ROUND = dict(zip(CHALLENGE_RATINGS, (
    1, 3, 5, 8, 14, 20, 26, 32, 38, 44, 50, 56, 62, 68, 74, 80, 86, 92, 98,
    104, 110, 116, 122, 128, 140, 150, 160, 170, 180, 190, 200, 210, 220, 230,
)[:len(CHALLENGE_RATINGS)]))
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
    hits = [_block_damage(b) for b in _BLOCK_RE.findall(actions) if "Hit:" in b]
    if not hits:
        return 0.0, 0.0
    n = 1
    for b in _BLOCK_RE.findall(actions):
        if "<h4>Multiattack" in b:
            words = re.findall(r"\b(two|three|four|five|six|\d)\b", b.lower())
            n = max([_NUMBER_WORDS.get(w) or int(w) for w in words] or [1])
    return n * sum(hits) / len(hits) if n > 1 else max(hits), max(hits)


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
    return actions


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
