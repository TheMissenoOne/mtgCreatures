"""Golden set for spells and equipment: cards whose MTG effect matches an SRD spell/item of the same name.

    python tests/golden_items.py

The card name is hidden, so the effect classifier alone must land on the SRD spell (or one of the same
level +-1) / on the same item kind or property. Pairs come from docs/spells.md and docs/equipment.md.
"""
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import items  # noqa: E402

SPELLS = ["Lightning Bolt", "Fireball", "Magic Missile", "Meteor Swarm", "Chain Lightning", "Disintegrate",
          "Earthquake", "Burning Hands", "Thunderwave", "Delayed Blast Fireball", "Vampiric Touch", "Counterspell",
          "Power Word Kill", "Ray of Enfeeblement", "Raise Dead", "Resurrection", "Revivify", "Sleep", "Cloudkill",
          "Polymorph", "True Polymorph", "Time Stop", "Silence", "Wish", "Gust of Wind", "Hellish Rebuke"]
# card -> what the name-blind item must contain (base item or property donor)
ITEMS = {"Greatsword": "Greatsword", "Greataxe": "Greataxe", "+2 Mace": "+2", "Leather Armor": "Leather",
         "Plate Armor": "Plate", "Winged Boots": "Winged Boots", "Cloak of the Bat": "Winged Boots",
         "Boots of Speed": "Boots of Speed", "Vorpal Sword": "Dagger of Venom", "Belt of Giant Strength": "belt",
         "Dancing Sword": "Longsword"}


def main():
    spells, gear, magic = items.load_srd()
    cards = {}
    with gzip.open(items.BULK, "rt", encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            if c["name"] in SPELLS or c["name"] in ITEMS:
                if ("Equipment" in c["type_line"]) == (c["name"] in ITEMS):
                    cards[c["name"]] = c
    ok = 0
    for name in SPELLS:
        c = dict(cards[name], name="Hidden")
        got = items.spell_for(c, spells)
        want = spells[items.norm(name)]
        good = bool(got) and (got[0]["name"] == want["name"] or abs(int(got[0]["level"]) - int(want["level"])) <= 1)
        ok += good
        print("%-4s %-24s -> %s" % ("ok" if good else "MISS", name, got[1] if got else "unclassified"))
    for name, want in ITEMS.items():
        rec = items.item_record(dict(cards[name], name="Hidden " + (items.base_noun(name) and name.split()[-1] or "")),
                                gear, magic)
        text = json.dumps(rec) if rec else ""
        good = want.lower() in text.lower()
        ok += good
        print("%-4s %-24s -> %s" % ("ok" if good else "MISS", name, "; ".join(rec["source"]) if rec else "nothing"))
    total = len(SPELLS) + len(ITEMS)
    print("%d/%d golden spell/item cases pass" % (ok, total))
    return ok, total


if __name__ == "__main__":
    ok, total = main()
    sys.exit(0 if ok >= 0.75 * total else 1)
