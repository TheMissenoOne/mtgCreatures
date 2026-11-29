"""Check the engine's DMG audit (stats_calculator.audit_cr) against published stat blocks.

    git clone --depth 1 https://github.com/Dr-Eigenvalue/bestiary /path/to/bestiary
    python tests/benchmark_bestiary.py /path/to/bestiary

Numbers only are read (CR, HP, AC, attacks); nothing from the bestiary is copied into the site.
"""
import collections
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from stats_calculator import CR_KEYS, audit_cr  # noqa: E402


def load(root):
    for f in sorted(Path(root, "_creatures").glob("*.md")):
        text = f.read_text(encoding="utf-8", errors="ignore")
        parts = text.split("---", 2)
        if len(parts) < 3:
            continue
        front, body = parts[1], parts[2]
        field = lambda k: (re.search(r"^%s:\s*\"?([^\"\n]*)" % k, front, re.M) or [None, ""])[1].strip()
        cr = field("challenge").split(" ")[0]
        tags = field("tags")
        if cr not in CR_KEYS or not field("hit_points")[:1].isdigit() or not field("armor_class")[:1].isdigit():
            continue
        actions = body.split("### Actions", 1)[1].split("###", 1)[0] if "### Actions" in body else ""
        blocks = re.split(r"\n\s*\n", actions)
        html = "".join("<property-block><h4>%s</h4><p>%s</p></property-block>" % (
            (re.match(r"\*\*\*(.*?)\*\*\*", b.strip()) or [None, ""])[1], re.sub(r"\s+", " ", b))
            for b in blocks if b.strip())
        html = re.sub(r"(\d+d\d+)\s*\+\s*(\d+)", r"\1 + \2", html)
        num = lambda k: re.match(r"\d+", field(k)).group()
        yield {"name": f.stem, "cr": cr, "tags": tags, "Hit Points": num("hit_points"), "Armor Class": num("armor_class"),
               "Actions": html, "Damage Immunities": field("damage_immunities"),
               "Damage Resistances": field("damage_resistances")}


def main(root):
    diff, by_src = collections.Counter(), collections.defaultdict(collections.Counter)
    for m in load(root):
        d = CR_KEYS.index(audit_cr(m)) - CR_KEYS.index(m["cr"])
        d = max(-4, min(4, d))
        diff[d] += 1
        src = "official" if re.search(r"monster-manual|volos|mordenkainen", m["tags"]) else "other"
        by_src[src][abs(d) <= 1] += 1
    n = sum(diff.values())
    print("n", n, dict(sorted(diff.items())), "within 1: %.1f%%" % (100 * sum(diff[k] for k in (-1, 0, 1)) / n))
    for src, c in by_src.items():
        print(" ", src, "within 1: %.1f%% of %d" % (100 * c[True] / (c[True] + c[False]), c[True] + c[False]))




def compare(root, shards="site/data/shards"):
    """Per CR: published median HP / AC / damage per round vs ours, and share of ours inside the published 25-75% band."""
    import glob
    import json
    import statistics
    from stats_calculator import attack_damage, save_damage, parse_hit_points, parse_armor_class

    def stats(r):
        return (parse_hit_points(r["Hit Points"]), parse_armor_class(r["Armor Class"]),
                max(attack_damage(r["Actions"])[0], save_damage(r["Actions"])))

    pub = collections.defaultdict(list)
    for m in load(root):
        pub[m["cr"]].append(stats(m))
    ours = collections.defaultdict(list)
    for f in glob.glob(shards + "/*.json"):
        d = json.load(open(f))
        for r in (d.values() if isinstance(d, dict) else d):
            ours[r["Challenge"].split()[0]].append(stats(r))
    inside = [0, 0, 0]
    total = 0
    print("CR    n_pub n_ours | HP pub/ours | AC pub/ours | DPR pub/ours")
    for cr in CR_KEYS:
        if len(pub[cr]) < 5 or not ours[cr]:
            continue
        cols = []
        for i in range(3):
            p = sorted(x[i] for x in pub[cr])
            lo, hi = p[len(p) // 4], p[3 * len(p) // 4]
            inside[i] += sum(lo <= x[i] <= hi for x in ours[cr])
            cols.append("%5.0f/%-5.0f" % (statistics.median(p), statistics.median(x[i] for x in ours[cr])))
        total += len(ours[cr])
        print("%-5s %5d %6d | %s" % (cr, len(pub[cr]), len(ours[cr]), " | ".join(cols)))
    print("ours inside published 25-75%% band: HP %.0f%%, AC %.0f%%, DPR %.0f%%" % tuple(100 * x / total for x in inside))


if __name__ == "__main__":
    compare(sys.argv[1]) if "--compare" in sys.argv else main(sys.argv[1])
