"""Fit the iconic-legend parameters to official 5e CRs (tests/official_benchmarks.json).

    python backend/calibrate.py          # grid search; prints error per benchmark and how many legendaries move

Only benchmarks with a confirmed CR count. The search minimises total CR-step error, then the number of
legendaries whose CR changes (so ties prefer the smallest footprint on ordinary legends).
"""
import itertools
import json
import logging
from pathlib import Path

import main
from creature_converter import CardConverter, MonsterProcessor
from stats_calculator import CR_KEYS, snap_cr

ROOT = Path(__file__).resolve().parent.parent
GRID = {"ICONIC": [0.223], "ICONIC_MYTHIC_FLOOR": [2.38],
        "ICONIC_GATED_FLOOR": [3.1], "BASE_OFFSET": [1.5, 2.0, 2.5], "BASE_SLOPE": [1.0],
        "NOTABLE_GOLD": [0.2, 0.35, 0.5], "NOTABLE_RARITY": [0.05, 0.15]}


def main_():
    logging.disable(logging.CRITICAL)
    bench = {k: v for k, v in json.loads((ROOT / "tests" / "official_benchmarks.json").read_text()).items() if not k.startswith("_")}
    staged = list(main.read_staged())
    cards = [c for c in staged if c["name"] in {b["card"] for b in bench.values()}]
    legends = [c for c in staged if "Legendary" in c.get("type_line", "")]
    conv = CardConverter(MonsterProcessor().process_monsters(main.load_base_creatures()))
    current = {k: getattr(CardConverter, k) for k in GRID}
    base_cr = {c["oracle_id"]: snap_cr(conv._calculate_creature_cr(c)) for c in legends}

    def evaluate(params):
        for k, v in params.items():
            setattr(CardConverter, k, v)
        out = {r["name"]: r["Challenge"].split()[0] for r in conv.convert_cards(cards).values()}
        err = sum(abs(CR_KEYS.index(out[b["card"]]) - CR_KEYS.index(b["cr"])) for b in bench.values() if b["cr"])
        moved = sum(snap_cr(conv._calculate_creature_cr(c)) != base_cr[c["oracle_id"]] for c in legends)
        return err, moved, out

    best = min(((evaluate(dict(zip(GRID, vals)))[:2], dict(zip(GRID, vals))) for vals in itertools.product(*GRID.values())),
               key=lambda x: x[0])
    (err, moved), params = best
    _, _, out = evaluate(params)
    print("best parameters:", params, "| total error %d CR steps | legendaries moved vs current: %d" % (err, moved))
    print("current parameters:", current)
    for name, b in bench.items():
        got = out.get(b["card"], "?")
        print("  %-22s %-28s engine CR %-3s official %s" % (name, b["card"], got, b["cr"] or "(unknown)"))
    for k, v in current.items():
        setattr(CardConverter, k, v)
    return params


if __name__ == "__main__":
    main_()
