"""Import the creatures SRD 5.2 (CC-BY-4.0) adds over SRD 5.1, from the Open5e v2 API.

    python backend/import_srd52.py PAGES_DIR   # Open5e /v2/creatures/?document__key=srd-2024 pages (p*.json)
                                               # -> data/source/monsters_srd52.json

SRD 5.2 writes attacks the 2024 way ("Melee Attack Roll: +6, reach 5 ft. 13 (2d8 + 4) Piercing damage");
they are rewritten in the 2014 form the engine parses. Creatures that only renamed a 5.1 one
(Goblin Warrior = Goblin, Tough = Thug) are left out: 5.1 keeps those.
"""
import glob
import json
import re
import sys
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "source" / "monsters_srd52.json"
NEW = {"Allosaurus", "Ankylosaurus", "Archelon", "Bugbear Stalker", "Giant Fly", "Goblin Boss", "Guard Captain",
       "Half-Dragon", "Hippopotamus", "Hobgoblin Captain", "Piranha", "Pirate", "Pirate Captain", "Pteranodon",
       "Sphinx of Lore", "Sphinx of Valor", "Sphinx of Wonder", "Swarm of Crawling Claws", "Swarm of Piranhas",
       "Tough Boss", "Troll Limb", "Warrior Veteran"}  # Vampire Familiar left out: its traits serve a vampire master
SOURCE = "System Reference Document 5.2 (Wizards of the Coast, CC-BY-4.0)"


def to_2014(text: str) -> str:
    t = re.sub(r"\b(Melee or Ranged|Melee|Ranged) Attack Roll: ([+-]\d+)(?: \([^)]*\))?, ([^.]*?ft\.(?: or range [\d/]+ ft\.)?)",
               lambda m: "%s Weapon Attack: %s to hit, %s, one target." % (m.group(1), m.group(2), m.group(3)), text)
    t = re.sub(r"\bHit: ", "<i>Hit:</i> ", t)
    # a save in mid-text ("- Second Roar: Wisdom Saving Throw: DC 20, each enemy ...")
    t = re.sub(r"(?<!^)\b(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma) Saving Throw: DC (\d+), ",
               r"DC \2 \1 saving throw, ", t)
    t = re.sub(r"(one target\.) (?!<i>Hit)(\d+ \()", r"\1 <i>Hit:</i> \2", t)  # Open5e drops the "Hit:" label
    t = re.sub(r"_([^_]+?):_", r"<i>\1:</i>", t)
    t = re.sub(r"(\d+d\d+)\s*([+-])\s*(\d+)", r"\1 \2 \3", t)
    t = re.sub(r"\b(Acid|Bludgeoning|Cold|Fire|Force|Lightning|Necrotic|Piercing|Poison|Psychic|Radiant|Slashing|Thunder) damage",
               lambda m: m.group(1).lower() + " damage", t)
    # "Dexterity Saving Throw: DC 14, each creature in ... Failure: 21 (6d6) fire damage. Success: Half damage."
    m = re.match(r"(Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma) Saving Throw: DC (\d+), (.*?)\. "
                 r"Failure: (.*?)(?:\. Success: Half damage\.?|\.)(.*)$", t)
    if m:
        ability, dc, who, fail, rest = m.groups()
        half = "Success: Half damage" in t
        dmg = re.match(r"(\d+ \(\d+d\d+(?: [+-] \d+)?\) \w+ damage)(.*)", fail)
        if dmg:
            t = "%s must make a DC %s %s saving throw, taking %s on a failed save%s.%s%s" % (
                who[0].upper() + who[1:], dc, ability, dmg.group(1),
                ", or half as much damage on a successful one" if half else "", dmg.group(2), rest)
        else:
            t = "%s must succeed on a DC %s %s saving throw. On a failure: %s.%s" % (
                who[0].upper() + who[1:], dc, ability, fail, rest)
    return t.strip()


def block(a: dict) -> str:
    title = a["name"]
    u = a.get("usage_limits") or {}
    if u.get("type") == "RECHARGE_ON_ROLL" and "Recharge" not in title:
        title += " (Recharge %d–6)" % u["param"]
    elif u.get("type") == "PER_DAY" and "/Day" not in title:
        title += " (%d/Day)" % u["param"]
    if a.get("action_type") == "BONUS_ACTION":
        title += " (Bonus Action)"
    return "<property-block><h4>%s.</h4><p>%s</p></property-block>" % (title.rstrip("."), to_2014(a["desc"]))


def cr_label(cr: float) -> str:
    return str(Fraction(cr).limit_denominator(8))


def convert(r: dict) -> dict:
    s = r["ability_scores"]
    speed = r.get("speed") or {}
    senses = ["%s %d ft." % (k, r[k + "_range"]) for k in ("darkvision", "blindsight", "tremorsense", "truesight")
              if r.get(k + "_range")]
    ri = r.get("resistances_and_immunities") or {}
    acts = sorted(r.get("actions") or [], key=lambda a: a.get("order_in_statblock") or 0)
    return {
        # SRD 5.2 humanoid NPCs are "Medium or Small"; Open5e keeps only Small. Medium is the usual reading.
        "name": r["name"], "meta": "%s %s, %s" % ("Medium" if r["type"]["key"] == "humanoid" and r["size"]["key"] == "small"
                                                  else r["size"]["name"], r["type"]["name"].lower(), r.get("alignment") or "unaligned"),
        "Armor Class": str(r["armor_class"]), "Hit Points": "%d (%s)" % (r["hit_points"], r.get("hit_dice") or ""),
        "Speed": ", ".join(("%d ft." % v) if k == "walk" else "%s %d ft." % (k, v)
                           for k, v in speed.items() if isinstance(v, (int, float)) and v and k != "unit"),
        "STR": str(s["strength"]), "DEX": str(s["dexterity"]), "CON": str(s["constitution"]),
        "INT": str(s["intelligence"]), "WIS": str(s["wisdom"]), "CHA": str(s["charisma"]),
        "Senses": ", ".join(senses + ["passive Perception %d" % r.get("passive_perception", 10)]),
        "Languages": (r.get("languages") or {}).get("as_string") or "—",
        "Challenge": "%s (%d XP)" % (cr_label(r["challenge_rating"]), r.get("experience_points") or 0),
        "Damage Immunities": ri.get("damage_immunities_display", ""), "Damage Resistances": ri.get("damage_resistances_display", ""),
        "Condition Immunities": ri.get("condition_immunities_display", ""),
        "Traits": "".join(block(t) for t in r.get("traits") or []),
        "Actions": "".join(block(a) for a in acts if a.get("action_type") in ("ACTION", "BONUS_ACTION")),
        "Reactions": "".join(block(a) for a in acts if a.get("action_type") == "REACTION"),
        "source": SOURCE,
    }


if __name__ == "__main__":
    assert to_2014("Melee Attack Roll: +6, reach 5 ft. Hit: 13 (2d8+4) Piercing damage.") == \
        "Melee Weapon Attack: +6 to hit, reach 5 ft., one target. <i>Hit:</i> 13 (2d8 + 4) piercing damage."
    assert "reach 10 ft. or range 30/120 ft., one target. <i>Hit:</i> 13" in to_2014(
        "Melee or Ranged Attack Roll: +5, reach 10 ft. or range 30/120 ft. 13 (3d6 + 3) Piercing damage.")
    assert "<i>Hit:</i> 15" in to_2014("Melee Attack Roll: +6, reach 5 ft. 15 (2d10 + 4) Piercing damage.")
    rows = [r for f in sorted(glob.glob(str(Path(sys.argv[1]) / "p*.json"))) for r in json.load(open(f))["results"]]
    recs = [convert(r) for r in rows if r["name"] in NEW]
    assert len(recs) == len(NEW), sorted(NEW - {r["name"] for r in recs})
    OUT.write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(recs), "SRD 5.2 creatures ->", OUT)
