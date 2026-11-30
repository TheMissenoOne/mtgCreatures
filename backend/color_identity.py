"""What a creature's colours mean on its own plane, as stat-block levers.

The colour pie shifts by plane: black is vampires and curses on Innistrad, compleation on New Phyrexia,
the underworld on Theros. identity(plane, colours) returns
  damage    damage type of elemental riders and coloured natural weapons
  words     themes that steer which mechanic variant (mechanic_variants.when.words) a card gets
  skew      ability-score nudges (summed per colour, clamped to +-2 by the converter)
  signature (SRD monster, block) a trait the faction is known for; optional, priced out first
  name      label for the provenance line ("Innistrad black", "Ravnica: Golgari")
Mono-colour meanings come from DEFAULT, overridden per plane; an exact colour set listed for the
plane (guild, shard, clan, family, college) adds its own words, damage and signature on top.
"""
from typing import Dict, Iterable, Optional

C = "WUBRG"
NAMES = {"W": "white", "U": "blue", "B": "black", "R": "red", "G": "green"}


def E(damage=None, words=(), skew=None, signature=None):
    return {"damage": damage, "words": list(words), "skew": skew or {}, "signature": signature}


DEFAULT = {
    "W": E("radiant", ["law", "light", "holy", "ward", "legion", "watch"], {"WIS": 1, "CHA": 1, "DEX": -1}),
    "U": E("cold", ["mind", "thought", "dream", "drift", "time", "rune"], {"INT": 2, "STR": -1}),
    "B": E("necrotic", ["grave", "decay", "blood", "pact", "debt", "wither"], {"CHA": 1, "CON": 1, "WIS": -1}),
    "R": E("fire", ["storm", "charge", "fast", "leap", "spike"], {"STR": 1, "CHA": 1, "WIS": -1}),
    "G": E("poison", ["thorn", "grow", "fang", "venom", "rock", "adapt"], {"STR": 1, "CON": 1, "INT": -1}),
}

PLANES: Dict[str, Dict] = {
    "Innistrad": {
        "W": E("radiant", ["holy", "ward", "light", "watch"], {"WIS": 2, "DEX": -1}),
        "U": E("cold", ["ghost", "haunt", "mind", "drift"], {"INT": 2, "STR": -1}),
        "B": E("necrotic", ["blood", "bite", "grave", "seduce"], {"CHA": 2, "WIS": -1}),
        "R": E("fire", ["fang", "leap", "fast", "charge"], {"STR": 1, "DEX": 1, "INT": -1}),
        "G": E("piercing", ["fang", "bite", "grow", "leap"], {"STR": 1, "CON": 1, "INT": -1}),
        "BR": E("necrotic", ["blood", "bite"], signature=("Vampire Spawn", "Spider Climb.")),
        "RG": E("piercing", ["fang", "leap"], signature=("Werewolf, Hybrid Form", "Shapechanger.")),
    },
    "New Phyrexia": {
        "W": E("poison", ["oil", "phyrexian", "law", "metal"], {"CON": 1, "WIS": 1, "DEX": -1}),
        "U": E("poison", ["oil", "phyrexian", "mind", "metal"], {"INT": 2, "CHA": -1}),
        "B": E("poison", ["oil", "phyrexian", "rot", "decay"], {"CON": 2, "WIS": -1}),
        "R": E("fire", ["oil", "phyrexian", "metal", "spike"], {"STR": 1, "CON": 1, "WIS": -1}),
        "G": E("poison", ["oil", "phyrexian", "adapt", "grow"], {"STR": 1, "CON": 1, "CHA": -1}),
    },
    "Mirrodin": {
        "W": E("radiant", ["metal", "iron", "legion"]), "U": E("lightning", ["metal", "mind", "rune"]),
        "B": E("necrotic", ["metal", "rust", "decay"]), "R": E("fire", ["metal", "iron", "spike"]),
        "G": E("acid", ["metal", "rust", "grow"]),
    },
    "Theros": {
        "W": E("radiant", ["light", "holy", "law"], {"WIS": 1, "CHA": 1, "DEX": -1}),
        "U": E("cold", ["dream", "drift", "mind"], {"INT": 1, "WIS": 1, "STR": -1}),
        "B": E("necrotic", ["grave", "nightmare", "wither"], {"CHA": 1, "CON": 1, "WIS": -1}),
        "R": E("fire", ["iron", "charge", "storm"], {"STR": 2, "WIS": -1}),
        "G": E("piercing", ["fang", "grow", "venom"], {"DEX": 1, "WIS": 1, "INT": -1}),
    },
    "Kamigawa": {
        "W": E("radiant", ["holy", "ward", "law"], {"WIS": 1, "DEX": 1, "CON": -1}),
        "U": E("psychic", ["dream", "mind", "metal"], {"INT": 2, "STR": -1}),
        "B": E("necrotic", ["haunt", "ghost", "ritual"], {"CHA": 1, "CON": 1, "WIS": -1}),
        "R": E("fire", ["blade", "fast", "spike"], {"DEX": 1, "STR": 1, "WIS": -1}),
        "G": E("poison", ["venom", "fang", "thorn"], {"WIS": 1, "STR": 1, "INT": -1}),
    },
    "Zendikar": {
        "W": E("radiant", ["sky", "soar", "legion"], {"DEX": 1, "WIS": 1, "INT": -1}),
        "U": E("cold", ["map", "drift", "mind"], {"INT": 1, "DEX": 1, "STR": -1}),
        "B": E("necrotic", ["blood", "bite", "grave"], {"CHA": 1, "DEX": 1, "WIS": -1}),
        "R": E("thunder", ["rock", "storm", "leap"], {"STR": 1, "DEX": 1, "WIS": -1}),
        "G": E("bludgeoning", ["rock", "grow", "stone"], {"STR": 1, "CON": 1, "INT": -1}),
    },
    "Kaldheim": {
        "W": E("radiant", ["wing", "soar", "holy"], {"WIS": 1, "STR": 1, "DEX": -1}),
        "U": E("cold", ["storm", "drift", "rune"], {"INT": 1, "CON": 1, "CHA": -1}),
        "B": E("necrotic", ["grave", "wither", "rune"], {"CON": 2, "WIS": -1}),
        "R": E("fire", ["charge", "storm", "iron"], {"STR": 2, "WIS": -1}),
        "G": E("cold", ["fang", "grow", "rock"], {"STR": 1, "CON": 1, "INT": -1}),
    },
    "Amonkhet": {
        "W": E("radiant", ["law", "light", "legion"], {"DEX": 1, "WIS": 1, "INT": -1}),
        "U": E("cold", ["mind", "time", "drift"], {"INT": 2, "STR": -1}),
        "B": E("necrotic", ["grave", "decay", "wither"], {"CON": 2, "CHA": -1}),
        "R": E("fire", ["charge", "fast", "storm"], {"STR": 1, "DEX": 1, "WIS": -1}),
        "G": E("poison", ["venom", "grow", "fang"], {"STR": 1, "CON": 1, "INT": -1}),
    },
    "Eldraine": {
        "W": E("radiant", ["law", "holy", "lance"], {"CHA": 1, "WIS": 1, "DEX": -1}),
        "U": E("psychic", ["dream", "mind", "drift"], {"INT": 1, "CHA": 1, "STR": -1}),
        "B": E("necrotic", ["seduce", "allure", "nightmare"], {"CHA": 2, "WIS": -1}),
        "R": E("fire", ["charge", "fast", "leap"], {"STR": 1, "CHA": 1, "WIS": -1}),
        "G": E("poison", ["thorn", "grow", "fang"], {"STR": 1, "WIS": 1, "INT": -1}),
    },
    "Duskmourn": {
        "W": E("radiant", ["light", "ward", "watch"]), "U": E("psychic", ["nightmare", "mind", "haunt"]),
        "B": E("necrotic", ["nightmare", "haunt", "blood"]), "R": E("fire", ["spike", "fast", "chain"]),
        "G": E("poison", ["thorn", "grow", "fang"]),
    },
    "Ravnica": {
        "WU": E("radiant", ["law", "ward", "watch"], signature=("Couatl", "Shielded Mind.")),
        "UB": E("psychic", ["spy", "mind", "agent"], signature=("Doppelganger", "Read Thoughts.")),
        "BR": E("fire", ["spike", "chain", "blood"], signature=("Barbed Devil", "Barbed Hide.")),
        "BG": E("poison", ["rot", "decay", "grave"], signature=("Troll", "Regeneration.")),
        "RG": E("bludgeoning", ["charge", "rock", "fang"], signature=("Gnoll", "Rampage.")),
        "GW": E("radiant", ["grow", "thorn", "legion"], signature=("Dryad", "Tree Stride.")),
        "WB": E("necrotic", ["debt", "coin", "contract"], signature=("Ghost", "Etherealness.")),
        "UR": E("lightning", ["storm", "mind", "metal"], signature=("Azer", "Heated Body.")),
        "RW": E("radiant", ["legion", "charge", "warleader"], signature=("Hobgoblin", "Martial Advantage.")),
        "GU": E("acid", ["adapt", "grow", "drift"], signature=("Chuul", "Amphibious.")),
    },
    "Alara": {
        "GWU": E("radiant", ["holy", "law", "ward"], signature=("Unicorn", "Magic Resistance.")),
        "WUB": E("psychic", ["metal", "mind", "rune"], signature=("Iron Golem", "Immutable Form.")),
        "UBR": E("necrotic", ["grave", "decay", "rot"], signature=("Ghoul", "Claws.")),
        "BRG": E("fire", ["fang", "bite", "storm"], signature=("Chimera", "Fire Breath (Recharge 5–6).")),
        "RGW": E("bludgeoning", ["charge", "grow", "rock"], signature=("Elephant", "Trampling Charge.")),
    },
    "Tarkir": {
        "WBG": E("poison", ["ward", "legion", "grow"], signature=("Zombie", "Undead Fortitude.")),
        "URW": E("lightning", ["fast", "mind", "storm"], signature=("Spy", "Cunning Action.")),
        "BGU": E("poison", ["venom", "decay", "drift"], signature=("Guardian Naga", "Rejuvenation.")),
        "RWB": E("fire", ["charge", "fast", "blade"], signature=("Orc", "Aggressive.")),
        "GUR": E("cold", ["fang", "storm", "rock"], signature=("Saber-Toothed Tiger", "Pounce.")),
    },
    "Capenna": {
        "WUG": E("radiant", ["contract", "law", "debt"], signature=("Rakshasa", "Limited Magic Immunity.")),
        "WUB": E("psychic", ["spy", "mind", "allure"], signature=("Shadow", "Shadow Stealth.")),
        "UBR": E("necrotic", ["blood", "seduce", "allure"], signature=("Lamia", "Intoxicating Touch.")),
        "BRG": E("bludgeoning", ["rock", "metal", "iron"], signature=("Bugbear", "Brute.")),
        "RGW": E("fire", ["gold", "treasure", "charge"], signature=("Gladiator", "Brave.")),
    },
    "Arcavios": {
        "WB": E("psychic", ["page", "rune", "debt"], signature=("Couatl", "Magic Weapons.")),
        "UR": E("fire", ["storm", "mind", "fast"], signature=("Fire Elemental", "Fire Form.")),
        "BG": E("poison", ["rot", "venom", "wither"], signature=("Green Hag", "Mimicry.")),
        "RW": E("radiant", ["ghost", "rock", "time"], signature=("Specter", "Incorporeal Movement.")),
        "GU": E("force", ["grow", "adapt", "time"], signature=("Hydra", "Multiple Heads.")),
    },
}
FACTIONS = {
    "Ravnica": {"WU": "Azorius", "UB": "Dimir", "BR": "Rakdos", "BG": "Golgari", "RG": "Gruul", "GW": "Selesnya",
                "WB": "Orzhov", "UR": "Izzet", "RW": "Boros", "GU": "Simic"},
    "Alara": {"GWU": "Bant", "WUB": "Esper", "UBR": "Grixis", "BRG": "Jund", "RGW": "Naya"},
    "Tarkir": {"WBG": "Abzan", "URW": "Jeskai", "BGU": "Sultai", "RWB": "Mardu", "GUR": "Temur"},
    "Capenna": {"WUG": "Brokers", "WUB": "Obscura", "UBR": "Maestros", "BRG": "Riveteers", "RGW": "Cabaretti"},
    "Arcavios": {"WB": "Silverquill", "UR": "Prismari", "BG": "Witherbloom", "RW": "Lorehold", "GU": "Quandrix"},
    "Innistrad": {"BR": "vampire", "RG": "werewolf"},
}
PLANES["Shadowmoor"] = PLANES["Lorwyn-Shadowmoor"] = {
    "B": E("necrotic", ["wither", "rot", "nightmare"]), "G": E("poison", ["thorn", "grow", "wither"]),
}


def _key(colours: Iterable[str]) -> str:
    return "".join(c for c in C if c in set(colours))


def _find(table: Dict, colours: str) -> Optional[Dict]:
    """An exact colour set, in any order of the letters (WUG == GWU)."""
    return next((v for k, v in table.items() if len(k) > 1 and sorted(k) == sorted(colours)), None)


def identity(plane: str, colours: Iterable[str]) -> Dict:
    colours = _key(colours)
    table = PLANES.get(plane or "", {})
    out = {"damage": None, "words": set(), "skew": {}, "signature": None, "name": ""}
    for c in colours:  # mono meanings, plane first
        e = table.get(c) or DEFAULT[c]
        out["damage"] = out["damage"] or e["damage"]
        out["words"].update(e["words"])
        for a, v in e["skew"].items():
            out["skew"][a] = out["skew"].get(a, 0) + v
    faction = _find(table, colours) if len(colours) > 1 else None
    if faction:
        out["damage"] = faction["damage"] or out["damage"]
        out["words"].update(faction["words"])
        out["signature"] = faction["signature"]
    label = " ".join(NAMES[c] for c in colours) or "colourless"
    faction_name = _find(FACTIONS.get(plane or "", {}), colours) if len(colours) > 1 else None
    out["name"] = ("%s: %s" % (plane, faction_name) if faction_name else
                   "%s %s" % (plane, label) if plane in PLANES else label)
    return out


if __name__ == "__main__":
    golgari = identity("Ravnica", "GB")
    assert golgari["signature"] == ("Troll", "Regeneration.") and golgari["damage"] == "poison"
    assert identity("Innistrad", "B")["damage"] == "necrotic" and "bite" in identity("Innistrad", "B")["words"]
    assert identity("New Phyrexia", "W")["damage"] == "poison"
    assert identity(None, "R") == identity("Dominaria", "R") and identity(None, "R")["damage"] == "fire"
    assert identity("Capenna", "GWU")["signature"][0] == "Rakshasa"
    assert identity("Ravnica", "")["damage"] is None
    assert identity("Ravnica", "GB")["name"] == "Ravnica: Golgari"
    print("color_identity ok")
