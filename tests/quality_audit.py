"""Scan every published creature for objective defects.  python tests/quality_audit.py [--examples N]

Counts each defect class over site/data/shards and prints examples; exits non-zero when a class that should be
empty is not. Mechanical classes come first, then wording (flavor) classes.
"""
import collections
import glob
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STRICT = {"bad average", "multiattack names a missing attack", "orphan transformed-only block", "empty block",
          "leftover donor name", "doubled subject", "repeated word", "borrowed anatomy"}
SIZES = ("Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan")
DONOR_WORDS = r"\bthe (?:dragon|knight|veteran|mage|archmage|priest|druid|spy|bandit|guard|thug|giant|troll|ogre|goblin|orc|wolf|bear|zombie|skeleton|vampire|deva|imp|minotaur|basilisk|gorgon|medusa|doppelganger|lich|hag|wyvern|griffon|spider|snake|scorpion|elemental|golem|homunculus|sphinx|ooze|pudding|wraith|shadow|specter|ghost|wight|ghoul|mummy|unicorn|pegasus|phoenix|roc|kraken|hydra|treant|dryad|satyr|sprite|pixie|centaur|merfolk|sahuagin|kobold|gnoll|hobgoblin|bugbear|lizardfolk|commoner|noble|acolyte|cultist|berserker|gladiator|scout|assassin)\b"


ANATOMY = {
    "horn": ("chimera", "unicorn", "rhino", "minotaur", "goat", "ox", "beast", "demon", "devil", "dragon", "elk", "antelope", "bull", "triceratops"),
    "tentacle": ("octopus", "kraken", "squid", "horror", "eldrazi", "aberration", "jellyfish", "cephalid", "leviathan", "ooze"),
    "beak": ("bird", "griffin", "griffon", "roc", "hippogriff", "owl", "eagle", "hawk", "phoenix", "axe beak", "turtle", "chimera"),
    "wings": ("bird", "angel", "dragon", "drake", "bat", "griffin", "pegasus", "phoenix", "insect", "faerie", "sprite", "demon", "devil",
              "gargoyle", "imp", "sphinx", "wyvern", "harpy", "archon", "specter", "spirit", "fey", "fiend", "celestial"),
    "tail": ("dragon", "drake", "lizard", "cat", "dog", "wolf", "rat", "monkey", "ape", "crocodile", "serpent", "snake", "wurm",
             "dinosaur", "salamander", "viashino", "beast", "fox", "manticore", "chimera", "wyvern", "hydra", "scorpion", "devil", "kavu"),
}


def blocks(html):
    return re.findall(r"<property-block><h4>(.*?)</h4>(.*?)</property-block>", html or "", re.S)


def audit(r):
    out = []
    t, a = r.get("Traits") or "", r.get("Actions") or ""
    text = re.sub(r"<[^>]+>", " ", t + " " + a)
    for m in re.finditer(r"\b(\d+) \((\d+)d(\d+)(?:\s*([+-])\s*(\d+))?\)", text):
        n, d, b = int(m.group(2)), int(m.group(3)), int(m.group(5) or 0) * (-1 if m.group(4) == "-" else 1)
        if int(m.group(1)) != max(1, int(n * (d + 1) / 2 + b)):
            out.append(("bad average", m.group(0)))
    titles = [re.sub(r"\s*\(.*?\)", "", x[0]).rstrip(".").lower() for x in blocks(a)]
    for title, body in blocks(a):
        if title.lower().startswith("multiattack") or re.search(r"makes? (?:two|three|four)\b[^.]*attacks", body):
            for w in re.findall(r"(?:with its|one with its|two with its|three with its|makes \w+) (\w+)(?:s)? attacks?", body):
                if w not in ("melee", "ranged", "weapon", "natural", "spell") and not any(w.rstrip("s") in x for x in titles):
                    out.append(("multiattack names a missing attack", "%s: %s" % (title, w)))
    if "(Transformed Only)" in t + a and "Transformation" not in t:
        out.append(("orphan transformed-only block", r["name"]))
    for title, body in blocks(t) + blocks(a):
        if not re.sub(r"<[^>]+>|&nbsp;|\s", "", body):
            out.append(("empty block", title))
    # A donor's own name left in the prose. Legitimate: a creature the block summons or describes ("Create
    # Specter ... the specter", a chimera's "dragon head"), or the creature's own type/name.
    own = (r.get("meta", "") + " " + r.get("type_line", "") + " " + r["name"] + " " +
           " ".join(x[0] for x in blocks(t) + blocks(a))).lower()
    for m in re.finditer(DONOR_WORDS + r"(?! head)", text, re.I):
        word = m.group(0).split()[-1].lower()
        if word not in own:
            out.append(("leftover donor name", m.group(0)))
            break
    if re.search(r"\b(?:the creature|this creature) (?:the creature|this creature)\b|\bthis creature's this creature", text, re.I):
        out.append(("doubled subject", r["name"]))
    # Borrowed anatomy the creature does not have ("the tip of its horn" on a tiger).
    body = (r.get("type_line", "") + " " + r.get("meta", "") + " " + r["name"]).lower()
    for part, owners in ANATOMY.items():
        if re.search(r"\bits %s" % part, text, re.I) and not any(o in body for o in owners):
            out.append(("borrowed anatomy", "its " + part))
            break
    if r.get("tactics"):
        names = {x[0].rstrip(".").lower() for x in blocks(t) + blocks(a)}
        for q in re.findall(r"\b([A-Z][a-z]+(?: [A-Z][a-z]+)+)\b", r["tactics"]):
            if q.lower() not in names and len(q.split()) >= 2 and not q.startswith(r["name"].split()[0]):
                out.append(("tactics names an absent ability", q))
    size = r.get("meta", "").split(" ")[0]
    if "dragon" in r.get("meta", "") and size in ("Tiny", "Small") and float(Fractionish(r["Challenge"])) >= 5:
        out.append(("size vs type", r["meta"]))
    if len(blocks(t)) == 0 and len([b for b in blocks(a) if "Hit:" in b[1]]) <= 1 and len(blocks(a)) <= 1:
        out.append(("thin stat block", r["name"]))
    if re.search(r"\b(\w+) \1\b", re.sub(r"\d+", "", text), re.I):
        w = re.search(r"\b(\w+) \1\b", re.sub(r"\d+", "", text), re.I).group(0)
        if w.lower() not in ("that that", "had had"):
            out.append(("repeated word", w))
    return out


def Fractionish(ch):
    from fractions import Fraction
    return Fraction(ch.split()[0])


def main():
    examples = int(sys.argv[sys.argv.index("--examples") + 1]) if "--examples" in sys.argv else 3
    counts, ex, n = collections.Counter(), collections.defaultdict(list), 0
    for f in sorted(glob.glob(str(ROOT / "site" / "data" / "shards" / "*.json"))):
        for r in json.load(open(f, encoding="utf-8")).values():
            n += 1
            for kind, detail in set(audit(r)):
                counts[kind] += 1
                if len(ex[kind]) < examples:
                    ex[kind].append("%s: %s" % (r["name"], detail))
    print("creatures audited: %d" % n)
    for kind, c in counts.most_common():
        print("%-36s %6d  %s" % (kind, c, " | ".join(ex[kind])))
    bad = [k for k in STRICT if counts[k]]
    print("strict classes failing:", bad or "none")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
