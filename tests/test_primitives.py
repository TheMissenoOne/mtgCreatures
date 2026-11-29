"""Primitives: SRD blocks decompose and render back without losing numbers.  python tests/test_primitives.py"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
import primitives as P  # noqa: E402

monsters = json.loads((ROOT / "data" / "source" / "monsters_srd.json").read_text(encoding="utf-8"))
combat = trip = 0
for m in monsters:
    for b in re.findall(r"<property-block>.*?</property-block>", m.get("Actions") or "", re.S):
        f = P.decompose_block(b, m["name"])
        if f["resolution"]["type"] in ("attack", "save"):
            combat += 1
            trip += P._numbers(P.decompose_block(P.render(f), m["name"])) == P._numbers(f)
assert trip >= 0.95 * combat, f"round trip {trip}/{combat}"

spider = next(m for m in monsters if m["name"] == "Giant Spider")
bite = next(b for b in re.findall(r"<property-block>.*?</property-block>", spider["Actions"], re.S) if "<h4>Bite" in b)
f = P.decompose_block(bite, "Giant Spider")
assert f["resolution"]["rider"]["ability"] == "con" and f["resolution"]["rider"]["damage"][0]["type"] == "poison", f
cold = P.with_condition(P.with_damage_type(f, "cold"), "prone")
text = P.render(cold)
assert "cold damage" in text and "piercing" not in text and "prone" in text, text
print(f"OK: {trip}/{combat} attack/save blocks round-trip; recombination renders")
