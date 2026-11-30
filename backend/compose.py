"""Pick and apply the meaning of an MTG mechanic for one card (see mechanic_variants.VARIANTS).

A variant is chosen by how well its `when` fits the card: creature types (3 each),
guild (2), words in name/flavor/oracle (2 each); colours (1 each) only break ties. The last
variant of each list has an empty `when` and wins when nothing fits.
"""

import re
import zlib
from typing import Any, Dict, Iterable, List, Optional

from stats_calculator import dice_expression

GUILDS = {
    frozenset("WU"): "Azorius", frozenset("UB"): "Dimir", frozenset("BR"): "Rakdos",
    frozenset("BG"): "Golgari", frozenset("GW"): "Selesnya", frozenset("WB"): "Orzhov",
    frozenset("UR"): "Izzet", frozenset("RG"): "Gruul", frozenset("RW"): "Boros", frozenset("GU"): "Simic",
}
_HIT_RE = re.compile(r"(<i>Hit:</i>|Hit:)(\s*\d+ \([^)]*\)\s*\w+ damage|\s*\d+\s*\w+ damage)")


def context(card: Dict[str, Any], theme: Iterable[str] = ()) -> Dict[str, Any]:
    """*theme*: the colour identity's words on the card's plane (color_identity.py), weaker than the card's own."""
    faces = card.get("card_faces") or [card]
    types = set()
    for f in faces + [card]:
        line = f.get("type_line", "")
        if " — " in line:
            types.update(line.split(" — ")[1].split())
    colors = set(card.get("colors") or card.get("color_identity") or [])
    text = " ".join([card.get("name", ""), card.get("flavor_text") or ""]
                    + [f.get("oracle_text") or "" for f in faces]).lower()
    return {"types": types, "colors": colors, "guild": GUILDS.get(frozenset(colors)),
            "seed": zlib.crc32(card.get("name", "").encode()),
            "words": set(re.findall(r"[a-z]+", text)), "theme": set(theme)}


def score(when: Dict[str, List[str]], ctx: Dict[str, Any]) -> int:
    """Types, guild and words decide; colours only break ties (a black witch is no Black Pudding)."""
    colours = len(ctx["colors"] & set(when.get("colors", ())))
    if set(when) == {"colors"}:
        return colours  # a meaning defined only by colour (tutors: black pact, blue research) is decided by it
    fit = (3 * len(ctx["types"] & set(when.get("types", ())))
           + 2 * (ctx["guild"] in when.get("guilds", ()))
           + 2 * len(ctx["words"] & {w.lower() for w in when.get("words", ())})
           + len(ctx.get("theme", set()) - ctx["words"] & {w.lower() for w in when.get("words", ())}))
    return fit + colours if fit else 0


def pick(variants: List[Dict[str, Any]], ctx: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Best-fitting variant; the default (empty when) wins at zero. Equal fits are split by the card name
    (deterministic), so two cards with the same context don't always borrow the same block."""
    if not variants:
        return None
    scores = [score(v.get("when", {}), ctx) for v in variants]
    top = max(scores)
    if top == 0:
        return next((v for v in variants if not v.get("when")), variants[-1])
    tied = [v for v, s in zip(variants, scores) if s == top]
    if all(set(v.get("when", {})) == {"colors"} for v in tied):
        return tied[0]  # colour-only meanings keep their listed priority (blue research before black pact)
    return tied[ctx.get("seed", 0) % len(tied)]


def fill(text: str, row: Dict[str, Any], dc: int) -> str:
    hp = row["Hit Points"]
    values = {"{dmg}": dice_expression(hp / 6, 6), "{dmgs}": dice_expression(hp / 12, 6),
              "{big}": dice_expression(hp / 3, 8), "{heal}": dice_expression(hp / 8, 6),
              "{atk}": str(row["attack"]), "{dc}": str(dc)}
    for k, v in values.items():
        text = text.replace(k, v)
    return text


def block(title: str, text: str) -> str:
    return "<property-block><h4>%s.</h4><p>%s</p></property-block>" % (title.rstrip("."), text)


def apply_now(creature: Dict[str, Any], v: Dict[str, Any], row: Dict[str, Any], append) -> bool:
    """Apply trait / action / spell / stat forms now. Riders and weapons need the attacks: see apply_late."""
    form = v.get("form")
    if form in ("trait", "action"):
        append(creature, "Traits" if form == "trait" else "Actions",
               block(v["title"], fill(v["text"], row, creature["DC"])))
    elif form == "spell":
        add_spells(creature, v.get("spells", []))
    elif form == "stat":
        for k, d in (v.get("stats") or {}).items():
            if k in ("STR", "DEX", "CON", "INT", "WIS", "CHA"):
                creature[k] = max(1, min(30, int(creature[k]) + int(d)))
                creature[k + "_mod"] = (creature[k] - 10) // 2
            elif k == "AC":
                creature["Armor Class"] = int(creature["Armor Class"]) + int(d)
            elif k == "speed" and d.split()[0] not in creature.get("Speed", ""):
                creature["Speed"] = ", ".join(filter(None, [creature.get("Speed", ""), d]))
    else:
        return False
    return True


def apply_late(creature: Dict[str, Any], v: Dict[str, Any], row: Dict[str, Any]) -> None:
    """Rider: extra clause after the main attack's damage. Weapon: rename the main attack and its damage type."""
    actions = creature["Actions"]
    m = next((b for b in re.finditer(r"<property-block>.*?</property-block>", actions, re.S) if "Hit:" in b.group(0)), None)
    if not m:
        return
    old = m.group(0)
    new = old
    if v["form"] == "rider":
        rider = fill(v["text"], row, creature["DC"]).rstrip(".")
        new = _HIT_RE.sub(lambda h: h.group(0) + " " + rider, old, count=1)
    elif v["form"] == "weapon":
        name, dtype = v["weapon"][0], v["weapon"][1]
        new = re.sub(r"<h4>.*?</h4>", "<h4>%s.</h4>" % name.rstrip("."), old, count=1)
        new = re.sub(r"(\)\s*|\d\s)(\w+)( damage)", lambda d: d.group(1) + dtype + d.group(3), new, count=1)
    creature["Actions"] = actions.replace(old, new, 1)


def add_spells(creature: Dict[str, Any], spells: List[Any]) -> None:
    """Add spells to the innate spellcasting block (1/day each), creating it when absent."""
    names = [s[0] if isinstance(s, (list, tuple)) else s for s in spells]
    if not names:
        return
    traits = creature["Traits"]
    m = re.search(r"(1/day each:\s*)(<i>)?([^<]*)(</i>)?", traits)
    if m and "Innate Spellcasting" in traits:
        have = [x.strip() for x in m.group(3).split(",") if x.strip()]
        merged = ", ".join(dict.fromkeys(have + names))
        creature["Traits"] = traits[:m.start()] + m.group(1) + "<i>%s</i>" % merged + traits[m.end():]
        return
    ability = max(("INT", "WIS", "CHA"), key=lambda a: int(creature.get(a, 10)))
    full = {"INT": "Intelligence", "WIS": "Wisdom", "CHA": "Charisma"}[ability]
    creature["Traits"] += block("Innate Spellcasting", (
        "The creature's innate spellcasting ability is %s (spell save DC %d). It can innately cast the "
        "following spells, requiring no material components:<br>1/day each: <i>%s</i>"
        % (full, creature["DC"], ", ".join(names))))
