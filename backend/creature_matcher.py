"""MTG creature type -> D&D base creature, by hand-written alias.

Restored from git (HEAD:backend/creature_matcher.py, category map only; the difflib /
TF-IDF steps went away because vector retrieval in creature_converter covers them).
Order of use: exact subtype/name match, then this map, then retrieval.
"""

from typing import Dict, Iterable, List

# MTG type -> candidate D&D creature names (lowercase fragments, first that resolves wins)
TYPE_ALIASES: Dict[str, List[str]] = {
    # Humanoids
    "human": ["bandit", "guard", "soldier", "knight"],
    "elf": ["elf", "drow"], "dwarf": ["dwarf"], "goblin": ["goblin"], "orc": ["orc"],
    "gnome": ["gnome"], "kobold": ["kobold"],
    # Undead
    "zombie": ["zombie"], "skeleton": ["skeleton"], "ghost": ["ghost", "specter"],
    "vampire": ["vampire"], "lich": ["lich"], "shade": ["shadow", "specter", "wraith"],
    "specter": ["specter"], "wraith": ["wraith"],
    # Beasts
    "wolf": ["wolf", "worg"], "bear": ["brown bear"], "snake": ["constrictor snake"],
    "bird": ["giant eagle", "hawk"], "spider": ["spider"], "rat": ["rat"],
    "cat": ["lion", "panther"], "horse": ["warhorse"], "boar": ["boar"], "crocodile": ["crocodile"],
    # Dragons & scaled
    "dragon": ["dragon"], "drake": ["wyvern", "dragon"], "wyrm": ["dragon"],
    "serpent": ["giant constrictor snake"], "basilisk": ["basilisk"], "cockatrice": ["cockatrice"],
    "hydra": ["hydra"], "wyvern": ["wyvern"],
    # Giants
    "giant": ["giant"], "troll": ["troll"], "ogre": ["ogre"], "cyclops": ["hill giant"], "titan": ["titan"],
    # Magical / celestials
    "angel": ["angel", "deva", "planetar"], "demon": ["demon"], "devil": ["devil"],
    "elemental": ["elemental"], "sphinx": ["sphinx"], "faerie": ["sprite", "pixie"],
    "archon": ["deva", "planetar", "solar"], "praetor": ["pit fiend", "balor"],
    "hellion": ["balor", "pit fiend"],
    # Aquatic
    "merfolk": ["merrow"], "leviathan": ["kraken"], "fish": ["quipper"], "crab": ["giant crab"],
    "octopus": ["giant octopus"],
    # Constructs
    "golem": ["golem"], "homunculus": ["homunculus"],
    # Plants & fungi
    "plant": ["awakened shrub"], "fungus": ["violet fungus"], "treefolk": ["treant"],
    # Plane-specific and misc types
    "viashino": ["lizardfolk"], "vedalken": ["archmage"], "nephilim": ["tarrasque"],
    "thrull": ["ghoul"], "jellyfish": ["sea spawn"], "wurm": ["purple worm"], "griffin": ["griffon"],
    "mutant": ["gibbering mouther"], "shapeshifter": ["doppelganger"],
    "dinosaur": ["tyrannosaurus rex", "triceratops"], "phoenix": ["roc"], "shaman": ["druid"],
    "wizard": ["mage", "archmage"], "cleric": ["priest"], "warrior": ["veteran", "gladiator"],
    "soldier": ["veteran"], "assassin": ["assassin"], "scout": ["scout"], "berserker": ["berserker"],
    "monk": ["monk"], "ranger": ["ranger"], "rogue": ["spy", "assassin"],
}


def resolve_aliases(base_names: Iterable[str]) -> Dict[str, str]:
    """Lowercase MTG type -> base creature name present in *base_names* (unresolvable keys dropped)."""
    names = sorted(base_names)
    out = {}
    for mtg, fragments in TYPE_ALIASES.items():
        for frag in fragments:
            exact = [n for n in names if n.lower() == frag]
            partial = sorted((n for n in names if frag in n.lower()), key=len)
            if exact or partial:
                out[mtg] = (exact or partial)[0]
                break
    return out
