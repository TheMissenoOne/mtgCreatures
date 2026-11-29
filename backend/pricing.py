"""Price ability primitives from published data (see docs/pricing.md).

    python backend/pricing.py      # fit, cross-validate, write data/source/pricing.json, print the price lists

Two ridge regressions over the primitive formulas of backend/primitives.py:

- spell level   ~ features of the spell's formula            (319 SRD spells)
- creature CR   ~ HP, AC, to-hit/DC + features of all blocks  (SRD 5.1 + Tome of Beasts monsters)

Each fitted weight is the price of that primitive: spell levels for spells, CR steps (positions on the
CR ladder 0, 1/8, 1/4, 1/2, 1, 2, ...) for creatures. Nothing is hand-priced; quality is reported as the
share of held-out spells/monsters predicted within one level / one CR step (5-fold cross-validation).
"""

import json
import math
import re
from pathlib import Path

import numpy as np

import primitives as P

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "source" / "pricing.json"
CR_KEYS = ["0", "1/8", "1/4", "1/2"] + [str(i) for i in range(1, 31)]
HARD = {"paralyzed", "stunned", "petrified", "unconscious", "incapacitated"}
MEDIUM = {"restrained", "blinded", "frightened", "charmed", "grappled"}
SOFT = {"prone", "poisoned", "deafened", "exhausted", "invisible"}
UTILITY = ("heal", "summon", "teleport", "transform", "detect", "protect", "counter", "control", "create",
           "illusion", "communicate", "buff", "debuff", "move", "push", "pull")


PARTY = 4  # an area never hits more creatures than a typical party (cross-validation agrees: cap 4 beats none)


def targets(form: dict) -> float:
    """Expected creatures in an area (DMG 'Targets in Areas of Effect'), capped at a party."""
    return min(PARTY, _area_targets(form))


def _area_targets(form: dict) -> float:
    shape, size = form.get("shape"), form.get("size") or 0
    if shape == "cone":
        return max(1.0, size / 10)
    if shape in ("sphere", "cylinder", "aura"):
        return max(1.0, size / 5)
    if shape == "cube":
        return max(1.0, size / 5)
    if shape == "line":
        return max(1.0, size / 30)
    return 1.0


def damage(f: dict) -> float:
    """Average damage per use against everything it reaches (rider damage counts at half: it can be saved)."""
    hit = sum(P._dice_avg(e["dice"]) for e in f["effects"] if e["kind"] == "damage")
    rider = f["resolution"].get("rider") or {}
    hit += 0.5 * sum(P._dice_avg(e["dice"]) for e in rider.get("damage", []))
    if f["operators"].get("split"):
        hit *= f["operators"]["split"]
    return hit * targets(f["form"])


def conditions(f: dict) -> set:
    rider = f["resolution"].get("rider") or {}
    return {e["condition"] for e in f["effects"] if e["kind"] == "condition"} | set(rider.get("conditions", []))


# ---------------------------------------------------------------- spell features

def _duration(d: str) -> str:
    d = (d or "").lower()
    if "instant" in d:
        return "instant"
    if "round" in d or d.startswith("up to 1 minute") or d == "1 minute":
        return "rounds"
    if "minute" in d or "hour" in d:
        return "hours"
    return "long"  # days, until dispelled, permanent


def spell_features(f: dict, s: dict = None) -> dict:
    """*s* is the SRD spell record when available: casting time, materials and range wording add signal."""
    s = s or {}
    conds = conditions(f)
    kinds = {e["kind"] for e in f["effects"]}
    ops = f["operators"]
    x = {
        "log damage x targets": math.log1p(damage(f)),
        "area": float(f["form"].get("shape") in ("cone", "line", "cube", "sphere", "cylinder")),
        "save, half on success": float(f["resolution"].get("on_success") == "half"),
        "attack roll": float(f["resolution"]["type"] == "attack"),
        "hard condition (paralyzed, stunned...)": float(bool(conds & HARD)),
        "medium condition (restrained, frightened...)": float(bool(conds & MEDIUM)),
        "soft condition (prone, poisoned...)": float(bool(conds & SOFT)),
        "concentration": float(bool(ops.get("concentration"))),
        "lasts hours": float(_duration(ops.get("duration")) == "hours"),
        "lasts days or more": float(_duration(ops.get("duration")) == "long"),
        "touch or self range": float(f["form"].get("shape") in ("touch", "self")),
        "log range (ft)": math.log1p(f["form"].get("range") or 0),
    }
    for k in UTILITY:
        x["effect: " + k] = float(k in kinds)
    desc = " ".join(s.get("desc") or [])
    gp = [int(v.replace(",", "")) for v in re.findall(r"([\d,]+) gp", s.get("material") or "")]
    x.update({
        "number of effects": float(len(f["effects"])),
        "number of conditions": float(len(conds)),
        "biggest single damage (log)": math.log1p(max([P._dice_avg(e["dice"]) for e in f["effects"] if e["kind"] == "damage"] or [0])),
        "costly material (log gp)": math.log1p(max(gp or [0])),
        "material consumed": float("consume" in (s.get("material") or "").lower()),
        "casting time minutes or more": float(bool(re.search(r"minute|hour", s.get("casting_time", "")))),
        "ritual": float(bool(s.get("ritual"))),
        "range miles, sight or unlimited": float(bool(re.search(r"mile|Sight|Unlimited", s.get("range", "")))),
        "creatures of your choice / any number": float(bool(re.search(r"creatures? of your choice|up to (?:six|eight|ten|twelve)|any number", desc))),
        "other planes": float("plane" in desc.lower()),
        "description length (complexity, log)": math.log1p(len(desc)),
    })
    return x


# ---------------------------------------------------------------- creature features

def _int(v) -> int:
    m = re.match(r"\d+", str(v or ""))
    return int(m.group()) if m else 0


def creature_features(rec: dict) -> dict:
    blocks = [(fld, b) for fld in ("Traits", "Actions") for b in re.findall(r"<property-block>.*?</property-block>", rec.get(fld) or "", re.S)]
    fs = [(fld, P.decompose_block(b, rec.get("name", ""))) for fld, b in blocks]
    hp = _int(rec.get("Hit Points"))
    if rec.get("Damage Immunities"):
        hp *= 1.5
    elif rec.get("Damage Resistances"):
        hp *= 1.25
    multi = max([e["count"] for _, f in fs for e in f["effects"] if e["kind"] == "multiattack"] or [1])
    attacks = [damage(f) for fld, f in fs if f["resolution"]["type"] == "attack"]
    weapon = (multi * sum(attacks) / len(attacks)) if attacks and multi > 1 else max(attacks or [0])
    area = 0.0
    for fld, f in fs:
        if f["resolution"]["type"] == "save" and fld == "Actions":
            r = f["operators"].get("recharge")
            uptime = 1.0 if not r and not f["operators"].get("uses_per_day") else (7 - r) / 6 if r else 1 / 3
            area = max(area, damage(f) * uptime)
    hits = [f["resolution"]["bonus"] for _, f in fs if f["resolution"].get("bonus")]
    dcs = [f["resolution"]["dc"] for _, f in fs if f["resolution"].get("dc")]
    conds = set().union(*[conditions(f) for _, f in fs]) if fs else set()
    traits = " ".join(b for fld, b in blocks if fld == "Traits")
    spell_lv = [int(x) for x in re.findall(r"(\d)(?:st|nd|rd|th) level \(", traits)]
    speed = rec.get("Speed") or ""
    dpr = max(weapon, area)
    return {
        "effective HP": float(hp),
        "damage per round": float(dpr),
        "log effective HP": math.log1p(hp),
        "AC": float(_int(rec.get("Armor Class"))),
        "log damage per round": math.log1p(dpr),
        "best to-hit": float(max(hits or [0])),
        "best save DC": float(max(dcs or [0])),
        "hard condition": float(bool(conds & HARD)),
        "medium condition": float(bool(conds & MEDIUM)),
        "soft condition": float(bool(conds & SOFT)),
        "legendary resistance": float("Legendary Resistance" in traits),
        "magic resistance": float("Magic Resistance" in traits),
        "regeneration": float("Regeneration" in traits),
        "flies": float("fly" in speed),
        "highest spell level": float(max(spell_lv or [0])),
        "innate spellcasting": float("Innate Spellcasting" in traits),
    }


# ---------------------------------------------------------------- fitting

def ridge(X, y, lam=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Z = (X - mu) / sd
    A = Z.T @ Z + lam * np.eye(Z.shape[1])
    w = np.linalg.solve(A, Z.T @ (y - y.mean()))
    return w / sd, y.mean() - (w / sd) @ mu  # weights in raw feature units, intercept


def cross_val(X, y, lam, lo, hi, k=5):
    idx = np.arange(len(y))
    rng = np.random.default_rng(7)
    rng.shuffle(idx)
    ok = 0
    for fold in range(k):
        test = idx[fold::k]
        train = np.setdiff1d(idx, test)
        w, b = ridge(X[train], y[train], lam)
        pred = np.clip(np.rint(X[test] @ w + b), lo, hi)
        ok += int((np.abs(pred - y[test]) <= 1).sum())
    return ok / len(y)


def fit(rows, ys, lo, hi):
    names = list(rows[0])
    X = np.array([[r[n] for n in names] for r in rows], float)
    y = np.array(ys, float)
    best = max((cross_val(X, y, lam, lo, hi), lam) for lam in (0.3, 1, 3, 10, 30))
    w, b = ridge(X, y, best[1])
    return {"weights": dict(zip(names, map(float, w))), "intercept": float(b), "cv_within_1": best[0],
            "lambda": best[1], "n": len(y)}


def predict(model, feats: dict) -> float:
    return model["intercept"] + sum(model["weights"][k] * v for k, v in feats.items() if k in model["weights"])


def main():
    spells = json.loads((ROOT / "data" / "source" / "spells_srd_raw.json").read_text(encoding="utf-8"))
    srows = [spell_features(P.decompose_spell(s), s) for s in spells]
    spell_model = fit(srows, [int(s["level"]) for s in spells], 0, 9)

    mons = json.loads((ROOT / "data" / "source" / "monsters_srd.json").read_text(encoding="utf-8"))
    mons += [m for m in json.loads((ROOT / "data" / "source" / "monsters_ogl.json").read_text(encoding="utf-8"))
             if m.get("source", "").startswith("Tome of Beasts")]
    mons = [m for m in mons if m.get("Challenge", "").split(" ")[0] in CR_KEYS]
    mrows = [creature_features(m) for m in mons]
    cr_model = fit(mrows, [CR_KEYS.index(m["Challenge"].split(" ")[0]) for m in mons], 0, len(CR_KEYS) - 1)

    OUT.write_text(json.dumps({"spell_level": spell_model, "creature_cr_steps": cr_model}, indent=1), encoding="utf-8")
    for title, model, unit in (("Spell level", spell_model, "levels"), ("Creature CR", cr_model, "CR steps")):
        print("%s: n=%d, held-out within 1: %.0f%%" % (title, model["n"], 100 * model["cv_within_1"]))
        for k, v in sorted(model["weights"].items(), key=lambda kv: -abs(kv[1])):
            print("   %+6.2f %s  %s" % (v, unit, k))
    return spell_model, cr_model


if __name__ == "__main__":
    main()
