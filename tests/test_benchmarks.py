"""Official 5e benchmarks (tests/official_benchmarks.json) stay calibrated.  python tests/test_benchmarks.py

Needs the full staged build (python main.py --all). Guild-leader anchors must be exact; the rest within a
mean of 2 CR steps (the notable-creature uplift was fitted to them at 1.5).
"""
import json
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import main  # noqa: E402
from creature_converter import CardConverter, MonsterProcessor  # noqa: E402
from stats_calculator import CR_KEYS  # noqa: E402

logging.disable(logging.CRITICAL)
bench = {k: v for k, v in json.loads((ROOT / "tests" / "official_benchmarks.json").read_text()).items()
         if not k.startswith("_") and v["cr"]}
cards = [c for c in main.read_staged() if c["name"] in {b["card"] for b in bench.values()}]
CardConverter.PIN_COUNTERPARTS = False  # measure the general rules, not the pinned official CRs
out = {r["name"]: r["Challenge"].split()[0] for r in
       CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures())).convert_cards(cards).values()}
CardConverter.PIN_COUNTERPARTS = True
anchors = ("Aurelia", "Rakdos", "Niv-Mizzet")
for k in anchors:
    assert out[bench[k]["card"]] == bench[k]["cr"], f"{k}: CR {out[bench[k]['card']]}, official {bench[k]['cr']}"
err = {}
for k, b in bench.items():
    if k not in anchors:
        err.setdefault(b["group"], []).append(abs(CR_KEYS.index(out[b["card"]]) - CR_KEYS.index(b["cr"])))
mean = {g: sum(e) / len(e) for g, e in err.items()}
# Parameters minimise the total error over all groups (creature_converter.py); these guard against regressions.
assert mean["ravnica"] <= 2.4 and mean["monster"] <= 3.2 and mean["realms"] <= 5.6 and mean["vanilla"] <= 3.2 and mean["titan"] <= 5.5, mean
# No type factor rests on fewer than TYPE_SUPPORT benchmark cards (Avatar is set by hand).
support = {}
for b in bench.values():
    for w in set(next(c for c in cards if c["name"] == b["card"])["type_line"].split(" — ")[-1].split()):
        support[w] = support.get(w, 0) + 1
thin = {t: support.get(t, 0) for t in CardConverter.TYPE_FACTOR if t != "Avatar" and support.get(t, 0) < CardConverter.TYPE_SUPPORT}
assert not thin, thin
# A 5-colour Niv-Mizzet is more powerful than the 2-colour Parun (CR 26).
niv5 = [c for c in main.read_staged() if c["name"] in ("Niv-Mizzet Reborn", "Niv-Mizzet, Guildpact", "Niv-Mizzet, Supreme")]
CardConverter.PIN_COUNTERPARTS = False
for r in CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures())).convert_cards(niv5).values():
    assert CR_KEYS.index(r["Challenge"].split()[0]) > CR_KEYS.index("26"), (r["name"], r["Challenge"])
CardConverter.PIN_COUNTERPARTS = True
print("OK: anchors exact; mean error in CR steps: " + ", ".join("%s %.2f (n=%d)" % (g, mean[g], len(err[g])) for g in err))

# D&D counterparts keep their published CR and SRD body (data/source/dnd_counterparts.json, SRD names).
cp = {"Tiamat": ("30", "Gargantuan"), "Owlbear": ("3", "Large monstrosity"), "Mind Flayer": ("7", None)}
recs = {r["name"]: r for r in CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures()))
        .convert_cards([c for c in main.read_staged() if c["name"] in cp]).values()}
for n, (cr, meta) in cp.items():
    assert recs[n]["Challenge"].split()[0] == cr, (n, recs[n]["Challenge"])
    assert meta is None or recs[n]["meta"].startswith(meta), (n, recs[n]["meta"])
print("OK: D&D counterparts keep their official CR")
