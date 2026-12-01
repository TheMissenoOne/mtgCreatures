"""Golden set: hand-reviewed cards whose stat blocks must keep the corrections reviewers asked for.

    python tests/golden.py          # converts only these cards from the staged build (data/build/creatures.jsonl)

The ordinary fixture build does not contain every official benchmark character. Cases in FULL_BUILD_CASES
are therefore exercised after `python backend/main.py --all --force` and reported as skipped on the small fixture.
Each case lists what the stat block must and must not contain. Add a case for every reviewed miss.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
import main  # noqa: E402
from creature_converter import CardConverter, MonsterProcessor  # noqa: E402

# name: (meta must match, text must contain, text must not contain[, exact CR])
FULL_BUILD_CASES = {"Aurelia, the Warleader", "Rakdos, Lord of Riots"}

CASES = {
    "Ulamog, the Ceaseless Hunger": (r"^Gargantuan aberration", [], [r"Scimitar", r"Shortbow", r"Nimble Escape"]),
    "Gonti, Night Minister": (r"humanoid \(aetherborn(, \w+)*\)", [], [r"Gore", r"Hooves", r"Petrifying", r"Death Hunger"]),
    "Sedgemoor Witch": (r"humanoid", [r"warlock spells|eldritch blast", r"Call Pest"], [r"Divine Eminence", r"Priest"]),
    "Lone Rider // It That Rides as One": (r"humanoid \(human(, \w+)*\)", [r"It That Rides as One"], []),
    "Extricator of Sin // Extricator of Flesh": (r"humanoid", [r"Call Eldrazi Horror"], []),
    "Gisa, Glorious Resurrector": (r"humanoid", [r"(?i)animate dead|zombie|undead"], []),
    "Lotleth Giant": (r"^(Huge|Large) undead", [], []),
    "Shivan Dragon": (r"^(Large|Huge) dragon", [r"(?i)fire"], []),
    "Llanowar Elves": (r"humanoid \(elf(, \w+)*\)", [], [r"[3-9](rd|th) level \("]),  # CR 1 at most: 2nd-level slots
    # Ravnica: shape and identity checks
    "Skarrgan Hellkite": (r"^(Large|Huge) dragon", [r"(?i)fire"], []),
    "Isperia, Supreme Judge": (r"^Large monstrosity", [], [r"Corrosive"]),
    # Official Aurelia (Guildmasters' Guide to Ravnica p. 230): celestial commander, CR 23.
    # Keep the generated prose SRD/OGL-derived; this regression only locks tier and command identity.
    "Aurelia, the Warleader": (r"celestial", [r"Leadership", r"Legendary Resistance"], [r"Corrosive"], "23"),
    # Official Rakdos (Guildmasters' Guide to Ravnica p. 247): Huge demon, CR 24.
    # Lord of Riots is the closest MTG mechanical expression of the same character: a gated, oversized mythic.
    "Rakdos, Lord of Riots": (r"fiend", [r"Legendary Resistance"], [], "24"),
    "Rakdos Cackler": (r"fiend", [], []),
    "Nightveil Sprite": (r"^(Tiny|Small) fey", [], []),
    "Blistercoil Weird": (r"elemental", [], [r"Unarmed Strike"]),
    "Gruul Spellbreaker": (r"^Large giant", [], []),
    "Loxodon Smiter": (r"humanoid", [], []),
    "Niv-Mizzet Reborn": (r"^(Large|Huge|Gargantuan) dragon", [r"Breath \(Recharge", r"Multiattack", r"Legend Lore"], [r"acid damage"]),
    # Official Niv-Mizzet (Guildmasters' Guide to Ravnica p. 241): Gargantuan dragon, CR 26.
    "Niv-Mizzet, Parun": (r"^Gargantuan dragon", [r"Breath \(Recharge", r"Legendary Resistance"], [r"Dagger"], "26"),
    "Deathrite Shaman": (r"humanoid \(elf(, \w+)*\)", [], [r"[4-9]th level \("]),  # CR 2: 3rd-level slots at most (SRD Priest)
}


def run():
    want = set(CASES)
    cards = [c for c in main.read_staged() if c["name"] in want]
    conv = CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures()))
    out = {r["name"]: r for r in conv.convert_cards(cards).values()}
    staged_names = {c["name"] for c in cards}
    fails = 0
    skipped = 0
    for name, (meta, must, must_not, *cr) in CASES.items():
        if name in FULL_BUILD_CASES and name not in staged_names:
            skipped += 1
            print("%-4s %s %s" % ("SKIP", name, "requires staged --all build"))
            continue
        r = out.get(name)
        problems = []
        if not r:
            problems.append("not converted")
        else:
            text = r["Traits"] + r["Actions"]
            if not re.search(meta, r["meta"]):
                problems.append("meta %r !~ %r" % (r["meta"], meta))
            problems += ["missing %r" % p for p in must if not re.search(p, text)]
            problems += ["has %r" % p for p in must_not if re.search(p, text)]
            if cr and r["Challenge"].split()[0] != cr[0]:
                problems.append("CR %s, expected %s" % (r["Challenge"].split()[0], cr[0]))
        fails += bool(problems)
        print("%-4s %s %s" % ("ok" if not problems else "FAIL", name, "; ".join(problems)))
    exercised = len(CASES) - skipped
    print("%d/%d exercised golden cases pass%s" % (
        exercised - fails, exercised, " (%d full-build cases skipped)" % skipped if skipped else ""))
    return fails


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
