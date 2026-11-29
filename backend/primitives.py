"""Break D&D spells and monster abilities into recombinable primitives, and render them back to 5e text.

    python backend/primitives.py          # coverage + round-trip report over SRD spells and monster blocks

A formula (see docs/primitives.md) is a dict:

    effects    what changes: damage, heal, condition, push, pull, move, teleport, summon, create, detect,
               illusion, transform, protect, counter, control, communicate, buff, debuff
    form       geometry: self, touch, melee, ranged, line, cone, sphere, cube, cylinder, wall, aura (+ size/range/reach)
    target     creature | object | point | self | area, with a count
    resolution attack (melee/ranged, bonus) | save (ability, dc, on_success) | auto
    filters    who is eligible: creature types, "not undead", size, "that can see it"...
    triggers   when it fires: on hit, start/end of turn, enters area, reaction, when damaged...
    operators  how it behaves: duration, concentration, repeat each turn, split into N, chain, recharge,
               uses per day, upcast scaling, escape DC
    source     where it came from (SRD spell / monster + block title)

The engine knows these parts and how to write each one, not every spell: render() is the only place
that produces prose, so a recombined formula (fire -> cold, cone -> line, + a prone rider) is written
the same way an original is.
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONDITIONS = ("blinded", "charmed", "deafened", "frightened", "grappled", "incapacitated", "invisible", "paralyzed",
              "petrified", "poisoned", "prone", "restrained", "stunned", "unconscious", "exhausted")
DAMAGE_TYPES = ("acid", "bludgeoning", "cold", "fire", "force", "lightning", "necrotic", "piercing", "poison",
                "psychic", "radiant", "slashing", "thunder")
ABILITIES = {"str": "Strength", "dex": "Dexterity", "con": "Constitution", "int": "Intelligence",
             "wis": "Wisdom", "cha": "Charisma"}
ABIL_RE = "|".join(ABILITIES.values())
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6}

# Prose cues for effects the structured SRD data does not carry (spell text and monster blocks alike).
EFFECT_CUES = [
    ("heal", r"regains? (?:a number of )?(?:\d+ \()?(?:\d+d\d+|\d+)?[^.]{0,30}hit points"),
    ("push", r"pushed (?:up to )?(\d+) feet|push(?:es)? [^.]{0,40}?(\d+) feet"),
    ("pull", r"pulled (?:up to )?(\d+) feet|pulls? [^.]{0,40}?(\d+) feet"),
    ("teleport", r"teleports?"),
    ("summon", r"summons?|conjures?|calls forth|appears? in an unoccupied space"),
    ("create", r"creates?|a wall of|an? (?:illusory|spectral|magical) (?:object|hand|sword|servant)"),
    ("detect", r"\bsenses?\b|\bdetects?\b|\blearn\b|\bknow(?:s)? (?:the|if|whether)|see (?:invisible|into)"),
    ("illusion", r"illusion|illusory|image of"),
    ("transform", r"transforms?|turns? into|polymorph|shape(?:s|changes)?"),
    ("protect", r"bonus to AC|resistance to|immune to|advantage on saving throws|can't be (?:targeted|charmed)"),
    ("counter", r"spell fails|interrupt|ends? (?:one|any) spell|dispel"),
    ("control", r"must (?:use its|move|obey)|commands?|obeys?|under your control"),
    ("communicate", r"telepathic|speak with|understands? (?:any|the) language|message"),
    ("move", r"speed (?:is|becomes|increases)|(?:fly|flying|swim|climb)ing speed|moves? up to|jump distance"),
    ("buff", r"(?:add|roll) a d(?:4|6|8)|gains? (?:a )?\+\d|advantage on (?:attack|ability)"),
    ("debuff", r"disadvantage on|subtract a d(?:4|6)|speed (?:is )?(?:halved|reduced)|can't (?:take reactions|regain)"),
]
TRIGGER_CUES = [
    ("start of turn", r"at the start of (?:each of )?(?:its|their|your|the target's|each) turns?"),
    ("end of turn", r"at the end of (?:each of )?(?:its|their|your|the target's) turns?"),
    ("enters area", r"(?:enters?|ends? its turn in|starts? its turn in) (?:the|that) (?:area|sphere|cube|cylinder|line|wall|space)"),
    ("when damaged", r"(?:when|whenever) [^.]{0,30}(?:takes|is dealt) damage"),
    ("when hit", r"(?:when|whenever|if) [^.]{0,30}hits? (?:it|the [a-z ]+) with a melee attack|a creature that (?:touches|hits) "),
    ("reaction", r"\breaction\b"),
    ("when it dies", r"(?:when|if) (?:it|the [a-z ]+) (?:dies|drops to 0 hit points)"),
]
FILTER_CUES = [
    (r"\b(undead|fiends?|celestials?|constructs?|beasts?|humanoids?|elementals?|fey|plants?|dragons?|giants?|oozes?|aberrations?|monstrosit(?:y|ies))\b", None),
    (r"that (?:can see|can hear) (?:it|you|the [a-z]+)", "can perceive the source"),
    (r"(?:Large|Medium|Small|Huge|Tiny) or smaller", None),
    (r"isn't (?:an? )?(?:undead|construct)", None),
]


def _dice_avg(dice: str) -> float:
    m = re.match(r"(\d+)d(\d+)(?:\s*([+-])\s*(\d+))?", dice.replace(" ", ""))
    if not m:
        return float(dice) if dice.isdigit() else 0.0
    bonus = int(m.group(4) or 0) * (-1 if m.group(3) == "-" else 1)
    return int(m.group(1)) * (int(m.group(2)) + 1) / 2 + bonus


def _cues(text: str):
    effects = []
    for kind, pat in EFFECT_CUES:
        m = re.search(pat, text, re.I)
        if m:
            e = {"kind": kind}
            dist = next((g for g in (m.groups() or ()) if g), None)
            if dist:
                e["feet"] = int(dist)
            effects.append(e)
    conds = sorted({c for c in CONDITIONS if re.search(r"\b%s\b" % c, text, re.I)})
    for c in conds:
        effects.append({"kind": "condition", "condition": c})
    triggers = [t for t, pat in TRIGGER_CUES if re.search(pat, text, re.I)]
    filters = sorted({(label or m.group(0)).lower() for pat, label in FILTER_CUES for m in re.finditer(pat, text)})
    return effects, triggers, filters


def _operators(text: str, title: str = "") -> dict:
    ops = {}
    if m := re.search(r"Recharge (\d)(?:[–-](\d))?", title + " " + text):
        ops["recharge"] = int(m.group(1))
    if m := re.search(r"(\d+)/Day", title + " " + text):
        ops["uses_per_day"] = int(m.group(1))
    if m := re.search(r"escape DC (\d+)", text):
        ops["escape_dc"] = int(m.group(1))
    if re.search(r"(?:repeat the saving throw|save again) at the end of each of its turns", text):
        ops["save_ends"] = True
    if m := re.search(r"for (1 minute|1 hour|(\d+) (?:minutes|hours|rounds|days)|1 round)", text):
        ops["duration"] = m.group(1)
    return ops


# ---------------------------------------------------------------- decompose: SRD spells

def decompose_spell(s: dict) -> dict:
    text = " ".join(s.get("desc") or [])
    aoe = s.get("area_of_effect") or {}
    rng = s.get("range", "")
    feet = int(m.group(1)) if (m := re.match(r"(\d+) feet", rng)) else 0
    shape = aoe.get("type") or ("self" if rng.startswith("Self") else "touch" if rng == "Touch" else "ranged")
    form = {"shape": shape}
    if aoe.get("size"):
        form["size"] = aoe["size"]
    if feet:
        form["range"] = feet
    effects, triggers, filters = _cues(text)
    for d in s.get("damage") or []:
        slot = d.get("damage_at_slot_level") or d.get("damage_at_character_level") or {}
        dice = slot.get(str(s.get("level"))) or (next(iter(slot.values())) if slot else "")
        if d.get("damage_type") and dice:
            effects.insert(0, {"kind": "damage", "type": d["damage_type"]["index"], "dice": dice})
    if s.get("heal_at_slot_level") and not any(e["kind"] == "heal" for e in effects):
        effects.insert(0, {"kind": "heal", "dice": s["heal_at_slot_level"].get(str(s["level"]), "")})
    if s.get("attack_type"):
        resolution = {"type": "attack", "mode": s["attack_type"], "spell": True}
    elif s.get("dc"):
        resolution = {"type": "save", "ability": s["dc"]["dc_type"]["index"], "on_success": s["dc"].get("dc_success", "none")}
    else:
        resolution = {"type": "auto"}
    ops = _operators(text)
    ops["duration"] = s.get("duration", "")
    if s.get("concentration"):
        ops["concentration"] = True
    if s.get("higher_level"):
        ops["upcast"] = True
    if m := re.search(r"\b(three|four|two)\b (?:glowing )?(?:darts|rays|beams|bolts)", text):
        ops["split"] = WORDS[m.group(1)]
    if "leap" in text and "other targets" in text:
        ops["chain"] = True
    return {"effects": effects, "form": form, "target": {"kind": "area" if aoe else "creature"},
            "resolution": resolution, "filters": filters, "triggers": triggers, "operators": ops,
            "source": {"spell": s["name"], "level": int(s.get("level", 0)), "school": s["school"]["name"]}}


# ---------------------------------------------------------------- decompose: monster blocks

_ATTACK_RE = re.compile(r"(Melee|Ranged|Melee or Ranged) (Weapon|Spell) Attack:\s*(?:</?i>\s*)*\+(\d+) to hit")
_REACH_RE = re.compile(r"reach (\d+) ft\.|range (\d+)(?:/(\d+))? ft\.")
_HIT_DMG_RE = re.compile(r"(\d+) \((\d+d\d+(?:\s*[+-]\s*\d+)?)\) (\w+) damage")
_SAVE_RE = re.compile(r"DC (\d+) (%s) saving throw" % ABIL_RE)
_AREA_RE = re.compile(r"(\d+)-foot(?:-radius)? (cone|line|cube|sphere|cylinder)|within (\d+) feet of (?:it|the [a-z ]+)")


def decompose_block(html: str, monster: str = "") -> dict:
    title = (re.search(r"<h4>(.*?)</h4>", html) or [None, ""])[1]
    text = re.sub(r"<[^>]+>", " ", html.split("</h4>", 1)[-1])
    text = re.sub(r"\s+", " ", text).strip()
    explained = (_ATTACK_RE, re.compile(r"\bHit:"), _SAVE_RE, re.compile(r"repeat the saving throw|escape DC|is grappled|"
                 r"is knocked prone|half as much damage|On a (?:failed save|failure)"), _AREA_RE)
    sentences = [x.strip() for x in re.split(r"(?<=\.)\s+(?=[A-Z])", text) if x.strip()]
    residual = [x for x in sentences if not any(p.search(x) for p in explained)]
    core = " ".join(x for x in sentences if x not in residual) or text
    effects, _, _ = _cues(core)  # primitives only from the sentences they explain
    _, triggers, filters = _cues(text)
    for m in _HIT_DMG_RE.finditer(core):
        if m.group(3) in DAMAGE_TYPES:
            effects.insert(len([e for e in effects if e["kind"] == "damage"]),
                           {"kind": "damage", "type": m.group(3), "dice": m.group(2).replace(" ", ""), "avg": int(m.group(1))})
    form, resolution = {"shape": "self"}, {"type": "auto"}
    if a := _ATTACK_RE.search(text):
        rm = _REACH_RE.search(text)
        mode = "melee" if a.group(1) == "Melee" else "ranged" if a.group(1) == "Ranged" else "melee or ranged"
        form = {"shape": "melee" if mode.startswith("melee") else "ranged"}
        if rm and rm.group(1):
            form["reach"] = int(rm.group(1))
        if rm and rm.group(2):
            form["range"] = int(rm.group(2))
            if rm.group(3):
                form["long_range"] = int(rm.group(3))
        resolution = {"type": "attack", "mode": mode, "bonus": int(a.group(3)), "spell": a.group(2) == "Spell"}
        if sv := _SAVE_RE.search(text):  # a save inside the hit (venom, grab, knock prone) is its own nested formula
            tail = text[sv.start():]
            end = re.search(r"(?<=\.)\s+(?=[A-Z])", tail)
            # the rider is the save's own sentence plus a following "repeat the saving throw" sentence
            nxt = tail[end.end():] if end else ""
            tail = tail[:end.start()] if end else tail
            if re.match(r"(?:The target|It) can repeat the saving throw", nxt):
                tail += " " + nxt.split(". ")[0]
            rider = {"ability": next(k for k, v in ABILITIES.items() if v == sv.group(2)), "dc": int(sv.group(1)),
                     "on_success": "half" if "half as much" in tail else "none",
                     "damage": [{"kind": "damage", "type": m.group(3), "dice": m.group(2).replace(" ", ""), "avg": int(m.group(1))}
                                for m in _HIT_DMG_RE.finditer(tail) if m.group(3) in DAMAGE_TYPES],
                     "conditions": sorted({c for c in CONDITIONS if re.search(r"\b%s\b" % c, tail, re.I)})}
            if fm := re.search(r"If the target is (a creature other than [^,]+|an? [a-z ]+ creature|[^,]{3,40}),", text):
                rider["filter"] = fm.group(1)
            if dm := re.search(r"for (1 minute|1 hour|\d+ (?:minutes|hours|rounds))", tail):
                rider["duration"] = dm.group(1)
            if re.search(r"repeat the saving throw at the end of each of its turns", tail):
                rider["save_ends"] = True
            effects = [e for e in effects if not (e["kind"] == "damage" and core.find("(%s)" % e["dice"]) > core.find(sv.group(0)))
                       and not (e["kind"] == "condition" and e["condition"] in rider["conditions"])]
            resolution["rider"] = rider
    elif s := _SAVE_RE.search(text):
        on_success = "half" if "half as much" in text else "none"
        resolution = {"type": "save", "ability": next(k for k, v in ABILITIES.items() if v == s.group(2)),
                      "dc": int(s.group(1)), "on_success": on_success}
        if ar := _AREA_RE.search(text):
            form = {"shape": ar.group(2), "size": int(ar.group(1))} if ar.group(2) else {"shape": "aura", "size": int(ar.group(3))}
    ops = _operators(text, title)
    if re.match(r"Multiattack", title):
        effects = [{"kind": "multiattack", "count": max([WORDS.get(w, 0) for w in re.findall(r"\b(two|three|four|five|six)\b", text)] or [2])}]
    if re.match(r"Multiattack", title):
        residual = []
    return {"effects": effects, "form": form, "target": {"kind": "creature"}, "resolution": resolution,
            "filters": filters, "triggers": triggers, "operators": ops, "residual": residual,
            "source": {"monster": monster, "block": title.rstrip(".")}}


# ---------------------------------------------------------------- render

def _dmg(e: dict) -> str:
    avg = e.get("avg") or int(_dice_avg(e["dice"]))
    return "%d (%s) %s damage" % (avg, re.sub(r"([+-])", r" \1 ", e["dice"]).replace("  ", " "), e["type"])


def render(f: dict, title: str = None) -> str:
    """5e prose for a formula. Damage, saves, attacks, areas, conditions and key operators are written."""
    title = title or f["source"].get("block") or f["source"].get("spell") or "Ability"
    ops, res, form = f["operators"], f["resolution"], f["form"]
    tags = []
    if ops.get("recharge"):
        tags.append("Recharge %d–6" % ops["recharge"] if ops["recharge"] < 6 else "Recharge 6")
    if ops.get("uses_per_day"):
        tags.append("%d/Day" % ops["uses_per_day"])
    head = "%s%s." % (title, " (%s)" % ", ".join(tags) if tags else "")
    dmg = [e for e in f["effects"] if e["kind"] == "damage"]
    conds = [e["condition"] for e in f["effects"] if e["kind"] == "condition"]
    parts = []
    if any(e["kind"] == "multiattack" for e in f["effects"]):
        n = next(e["count"] for e in f["effects"] if e["kind"] == "multiattack")
        return "<property-block><h4>%s</h4><p>The creature makes %s attacks.</p></property-block>" % (
            head, {2: "two", 3: "three", 4: "four"}.get(n, str(n)))
    if res["type"] == "attack":
        kind = "Spell" if res.get("spell") else "Weapon"
        mode = res["mode"].title().replace(" Or ", " or ")
        where = []
        if form.get("reach"):
            where.append("reach %d ft." % form["reach"])
        if form.get("range"):
            where.append("range %d%s ft." % (form["range"], "/%d" % form["long_range"] if form.get("long_range") else ""))
        parts.append("<i>%s %s Attack:</i> +%d to hit, %s, one target." % (mode, kind, res.get("bonus", 0), " or ".join(where) or "reach 5 ft."))
        if dmg:
            parts.append("<i>Hit:</i> %s." % " plus ".join(_dmg(e) for e in dmg))
        if conds:
            esc = " (escape DC %d)" % ops["escape_dc"] if ops.get("escape_dc") else ""
            parts.append("The target is %s%s." % (" and ".join(conds), esc))
        if r := res.get("rider"):
            line = "The target must succeed on a DC %d %s saving throw" % (r["dc"], ABILITIES[r["ability"]])
            if r["damage"]:
                line = "The target must make a DC %d %s saving throw, taking %s on a failed save%s" % (
                    r["dc"], ABILITIES[r["ability"]], " plus ".join(_dmg(e) for e in r["damage"]),
                    ", or half as much damage on a successful one" if r["on_success"] == "half" else "")
                if r["conditions"]:
                    line += ", and is %s on a failed save" % " and ".join(r["conditions"])
            elif r["conditions"]:
                line += " or be %s" % " and ".join(r["conditions"])
            if r.get("duration"):
                line += " for %s" % r["duration"]
            if r.get("filter"):
                line = "If the target is %s, it %s" % (r["filter"], line[len("The target "):])
            parts.append(line + ".")
            if r.get("save_ends"):
                parts.append("The target can repeat the saving throw at the end of each of its turns, ending the effect on itself on a success.")
    elif res["type"] == "save":
        shape = form.get("shape")
        area = ("Each creature in a %d-foot %s" % (form["size"], shape) if shape in ("cone", "line", "cube", "sphere", "cylinder")
                else "Each creature within %d feet of the creature" % form["size"] if shape == "aura" and form.get("size")
                else "One creature the creature can see within %d feet" % form.get("range", 30))
        save = "must make a DC %s %s saving throw" % (res.get("dc", "{dc}"), ABILITIES[res["ability"]])
        if dmg:
            tail = ", or half as much damage on a successful one" if res.get("on_success") == "half" else ""
            parts.append("%s %s, taking %s on a failed save%s." % (area, save, " plus ".join(_dmg(e) for e in dmg), tail))
        else:
            parts.append("%s %s." % (area, save))
        if conds:
            parts.append("On a failed save, the target is %s%s." % (" and ".join(conds),
                         " for %s" % ops["duration"] if ops.get("duration") and ops["duration"] != "Instantaneous" else ""))
            if ops.get("save_ends"):
                parts.append("It can repeat the saving throw at the end of each of its turns, ending the effect on a success.")
    else:
        if dmg:
            parts.append("The creature deals %s." % " plus ".join(_dmg(e) for e in dmg))
        for e in f["effects"]:
            if e["kind"] in ("push", "pull") and e.get("feet"):
                parts.append("The target is %s up to %d feet." % ("pushed" if e["kind"] == "push" else "pulled", e["feet"]))
    if res["type"] in ("attack", "save"):
        parts += f.get("residual") or []  # what no primitive explains is carried verbatim, never dropped
    elif f.get("residual"):
        parts = f["residual"]
    return "<property-block><h4>%s</h4><p>%s</p></property-block>" % (head, " ".join(parts) or "&nbsp;")


# ---------------------------------------------------------------- recombine

def with_damage_type(f: dict, new: str) -> dict:
    """Swap every damage type (fire bolt -> cold bolt)."""
    return {**f, "effects": [dict(e, type=new) if e["kind"] == "damage" else e for e in f["effects"]]}


def with_form(f: dict, shape: str, size: int) -> dict:
    """Reshape an area (cone -> line). Areas of the same DMG 'targets affected' class keep the damage."""
    return {**f, "form": {**f["form"], "shape": shape, "size": size}}


def with_condition(f: dict, condition: str, **ops) -> dict:
    """Add a condition rider (e.g. prone; grappled with escape_dc=13)."""
    return {**f, "effects": f["effects"] + [{"kind": "condition", "condition": condition}],
            "operators": {**f["operators"], **ops}}


def scaled(f: dict, factor: float) -> dict:
    """Multiply damage, keeping dice sizes (used to move a formula between CRs or spell levels)."""
    out = []
    for e in f["effects"]:
        if e["kind"] == "damage":
            m = re.match(r"(\d+)d(\d+)(.*)", e["dice"])
            n = max(1, round(int(m.group(1)) * factor)) if m else 1
            dice = "%dd%s%s" % (n, m.group(2), m.group(3)) if m else e["dice"]
            out.append({k: v for k, v in dict(e, dice=dice).items() if k != "avg"})
        else:
            out.append(e)
    return {**f, "effects": out}


# ---------------------------------------------------------------- report

def _numbers(f: dict):
    """The mechanical fingerprint a round trip must keep."""
    return (sorted((e["type"], e["dice"].replace(" ", "")) for e in f["effects"] if e["kind"] == "damage"),
            f["resolution"].get("type"), f["resolution"].get("ability"), f["resolution"].get("dc"),
            f["resolution"].get("bonus"), sorted(e["condition"] for e in f["effects"] if e["kind"] == "condition"),
            f["form"].get("shape"), f["form"].get("size"), f["operators"].get("recharge"),
            json.dumps(f["resolution"].get("rider"), sort_keys=True))


def report():
    import collections
    spells = json.loads((ROOT / "data" / "source" / "spells_srd_raw.json").read_text(encoding="utf-8"))
    sp = [decompose_spell(s) for s in spells]
    kinds = collections.Counter(e["kind"] for f in sp for e in f["effects"])
    with_effect = sum(bool(f["effects"]) for f in sp)
    print("SRD spells: %d, with at least one effect primitive: %d (%.0f%%)" % (len(sp), with_effect, 100 * with_effect / len(sp)))
    print("  effect primitives:", dict(kinds.most_common()))
    print("  forms:", dict(collections.Counter(f["form"]["shape"] for f in sp).most_common()))

    monsters = json.loads((ROOT / "data" / "source" / "monsters_srd.json").read_text(encoding="utf-8"))
    blocks = [(m["name"], b) for m in monsters for field in ("Traits", "Actions")
              for b in re.findall(r"<property-block>.*?</property-block>", m.get(field) or "", re.S)]
    fs = [decompose_block(b, n) for n, b in blocks]
    parsed = [(f, b) for f, (n, b) in zip(fs, blocks) if f["resolution"]["type"] != "auto" or f["effects"]]
    trip = sum(_numbers(decompose_block(render(f), f["source"]["monster"])) == _numbers(f)
               for f, b in parsed if f["resolution"]["type"] in ("attack", "save"))
    combat = sum(1 for f, b in parsed if f["resolution"]["type"] in ("attack", "save"))
    print("SRD monster blocks: %d, decomposed into primitives: %d (%.0f%%)" % (len(blocks), len(parsed), 100 * len(parsed) / len(blocks)))
    print("  attack/save blocks: %d, round trip keeps every number: %d (%.0f%%)" % (combat, trip, 100 * trip / max(1, combat)))
    full = sum(1 for f, b in parsed if f["resolution"]["type"] in ("attack", "save") and not f["residual"])
    print("  attack/save blocks fully explained by primitives (no residual text): %d (%.0f%%)" % (full, 100 * full / max(1, combat)))
    print("  triggers:", dict(collections.Counter(t for f in fs for t in f["triggers"]).most_common()))

    fb = decompose_spell(next(s for s in spells if s["name"] == "Burning Hands"))
    fb = dict(fb, resolution=dict(fb["resolution"], dc=13), source={"block": "Searing Breath"})
    print("\nrecombination demo (Burning Hands primitives):")
    print(" ", render(fb))
    print(" ", render(with_condition(with_form(with_damage_type(fb, "cold"), "line", 30), "prone"), "Frost Lash"))


if __name__ == "__main__":
    report()
