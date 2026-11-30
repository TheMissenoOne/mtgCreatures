"""Cost reduction as affinity: what makes a card cheaper is what the creature is drawn to.

"Affinity for artifacts", "improvise", "costs {1} less for each Dragon you control", "delve" ->
the thing (artifacts, dragons, the graveyard). Each thing grants
  skills     5e skill proficiencies (bonus = ability modifier + proficiency bonus)
  languages  spoken languages
  words      themes that steer which mechanic variant is picked (like color_identity words)
"""
import re
from typing import Dict, List

_COST = re.compile(
    r"affinity for (\w+(?: \w+)?)"
    r"|costs? \{\d+\} less to cast for each ([^.,]+?)(?: you control| in your graveyard| among| on the battlefield|[.,])"
    r"|(\w+(?: and \w+)?) spells you cast cost \{\d\} less"
    r"|costs? \{x\} less to cast, where x is (?:the number of |the greatest |the total |)([^.]+)"
    r"|\b(improvise|delve|convoke|emerge)\b", re.I)

# (pattern on the thing, skills, languages, words); every matching row applies.
THINGS = (
    (r"artifact|equipment|improvise|vehicle", ["Arcana", "Investigation"], [], ["metal", "iron", "rust"]),
    (r"instant|sorcery|noncreature|spell|wizard", ["Arcana", "History"], [], ["mind", "rune", "thought"]),
    (r"enchantment|aura", ["Arcana", "Religion"], [], ["rune", "ward", "holy"]),
    (r"convoke|creatures?$|party|citizen|soldier|warrior|human|hero|ally", ["Insight", "Persuasion"], [], ["legion", "warleader"]),
    (r"delve|graveyard|creature card|land card|card exiled|permanent card", ["Religion", "Medicine"], [], ["grave", "decay"]),
    (r"emerge|sacrificed|life you lost", ["Intimidation", "Survival"], [], ["blood", "pact"]),
    (r"dragon", ["History", "Intimidation"], ["Draconic"], ["wing", "fang"]),
    (r"dinosaur|beast|bird|hydra|cat|wolf", ["Animal Handling", "Nature"], [], ["fang", "grow"]),
    (r"land|plains|swamp|island|mountain|forest|snow|cave|gate", ["Nature", "Survival"], [], ["rock", "stone"]),
    (r"forest", [], ["Sylvan"], ["thorn"]),
    (r"island", [], ["Aquan"], ["drift"]),
    (r"mountain|cave", [], ["Terran"], []),
    (r"life you gained", ["Medicine", "Religion"], [], ["holy", "light"]),
    (r"legendary|planeswalker", ["History", "Persuasion"], [], ["law"]),
    (r"opponent", ["Insight", "Deception"], [], ["spy"]),
    (r"giant", [], ["Giant"], ["rock"]),
    (r"sphinx", ["History"], ["Sphinx"], ["mind"]),
    (r"goblin", [], ["Goblin"], []), (r"elf|elves", [], ["Elvish"], []), (r"merfolk", [], ["Aquan"], []),
    (r"demon", [], ["Abyssal"], []), (r"devil", [], ["Infernal"], []), (r"angel", [], ["Celestial"], []),
)
SKILL_ABILITY = {"Acrobatics": "DEX", "Animal Handling": "WIS", "Arcana": "INT", "Athletics": "STR", "Deception": "CHA",
                 "History": "INT", "Insight": "WIS", "Intimidation": "CHA", "Investigation": "INT", "Medicine": "WIS",
                 "Nature": "INT", "Perception": "WIS", "Performance": "CHA", "Persuasion": "CHA", "Religion": "INT",
                 "Sleight of Hand": "DEX", "Stealth": "DEX", "Survival": "WIS"}


def things(oracle: str) -> List[str]:
    """What the card's cost reductions count, lower-case, in text order."""
    out = [next(g for g in m.groups() if g).lower().strip() for m in _COST.finditer(oracle or "")]
    return list(dict.fromkeys(out))


def affinity(oracle: str) -> Dict:
    found = things(oracle)
    out = {"things": found, "skills": [], "languages": [], "words": set()}
    for thing in found:
        for pattern, skills, languages, words in THINGS:
            if re.search(pattern, thing):
                out["skills"] += [s for s in skills if s not in out["skills"]]
                out["languages"] += [lang for lang in languages if lang not in out["languages"]]
                out["words"].update(words)
    return out


if __name__ == "__main__":
    a = affinity("Affinity for artifacts (This spell costs {1} less to cast for each artifact you control.)")
    assert a["skills"] == ["Arcana", "Investigation"] and "metal" in a["words"], a
    d = affinity("Dragon spells you cast cost {1} less to cast.")
    assert d["languages"] == ["Draconic"] and "History" in d["skills"], d
    assert affinity("Delve")["skills"] == ["Religion", "Medicine"]
    assert affinity("This spell costs {1} less to cast for each Forest you control.")["languages"] == ["Sylvan"]
    assert affinity("Flying")["things"] == []
    print("affinity ok")
