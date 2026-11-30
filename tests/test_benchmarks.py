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
out = {r["name"]: r["Challenge"].split()[0] for r in
       CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures())).convert_cards(cards).values()}
anchors = ("Aurelia", "Rakdos", "Niv-Mizzet")
for k in anchors:
    assert out[bench[k]["card"]] == bench[k]["cr"], f"{k}: CR {out[bench[k]['card']]}, official {bench[k]['cr']}"
rest = [abs(CR_KEYS.index(out[b["card"]]) - CR_KEYS.index(b["cr"])) for k, b in bench.items() if k not in anchors]
assert sum(rest) / len(rest) <= 2.0, f"mean error {sum(rest) / len(rest):.2f} CR steps"
print("OK: anchors exact; %d other official benchmarks, mean error %.2f CR steps" % (len(rest), sum(rest) / len(rest)))

# D&D counterparts keep their published CR and SRD body (data/source/dnd_counterparts.json, SRD names).
cp = {"Tiamat": ("30", "Gargantuan"), "Owlbear": ("3", "Large monstrosity"), "Mind Flayer": ("7", None)}
recs = {r["name"]: r for r in CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures()))
        .convert_cards([c for c in main.read_staged() if c["name"] in cp]).values()}
for n, (cr, meta) in cp.items():
    assert recs[n]["Challenge"].split()[0] == cr, (n, recs[n]["Challenge"])
    assert meta is None or recs[n]["meta"].startswith(meta), (n, recs[n]["meta"])
print("OK: D&D counterparts keep their official CR")
