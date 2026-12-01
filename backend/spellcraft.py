"""MTG instants and sorceries as their own 5e spells, built on an SRD template, not reskins of it.

items.spell_for picks the SRD spell that does what the card does; that spell is only the template.
primitives.decompose_spell takes it apart, then the card sets the parts:
  level        mana value (1 -> 1st ... 10+ -> 9th; X spells keep the template's level)
  damage       the DMG spell-damage curve for that level (one target / several), in the template's die
  damage type  the card's own words (lightning, frost, acid...) or its colour identity on its plane
  area         "each creature" / "all creatures" turns a single-target template into a 20-foot sphere
  conditions   tap -> restrained, can't block/attack -> frightened, gain control -> charmed
  casting time instant answer (counter, prevent, protect) -> reaction, other instant -> bonus action,
               sorcery -> action
The prose is written from those parts (render_spell). Templates with nothing to write from (Counterspell,
Detect Thoughts) keep the SRD wording under the card's name. pricing's spell model checks the level.
"""
import json
import re
from pathlib import Path
from typing import Dict, Optional

import color_identity
from items import CLASSES
import pricing
import primitives as P

ROOT = Path(__file__).resolve().parent.parent
# DMG "Spell Damage" by level: (dice for one target, dice for several targets).
DAMAGE = {0: (1, 1), 1: (2, 2), 2: (3, 4), 3: (5, 6), 4: (6, 7), 5: (8, 8), 6: (10, 11), 7: (11, 12), 8: (12, 13), 9: (15, 14)}
DIE = {"one": 10, "several": 6}
WORD_DAMAGE = (("lightning|shock|storm", "lightning"), ("frost|ice|cold|freez", "cold"), ("fire|flame|burn|blaze|inferno", "fire"),
               ("acid|corro", "acid"), ("poison|venom|toxic", "poison"), ("thunder|quake|tremor", "thunder"),
               ("mind|psychic|madness", "psychic"), ("holy|divine|sun|dawn|light", "radiant"),
               ("death|soul|decay|rot|drain", "necrotic"))
CONDITIONS = ((r"\btap (?:target|up to)|doesn't untap|don't untap", "restrained"),
              (r"can't block|can't attack", "frightened"), (r"gain control", "charmed"))
ANSWERS = ("counter", "prevent", "protection", "rebuke")
# Only damage, healing and plain debuffs move down with mana value; removal (destroy, exile, control) is a
# high-level effect in 5e and keeps at least the template's level (Doom Blade stays Blight's 4th).
SCALABLE = ("damage single", "damage each", "damage divided", "drain", "heal", "weaken", "pump", "team pump", "")
# Templates whose whole effect the parts capture; others (Banishment, Polymorph) keep the SRD wording.
PURE_CONDITION = {"Hold Person", "Hold Monster", "Charm Person", "Dominate Person", "Dominate Monster", "Sleep"}
_model = None


def _level(card: dict, template: dict, scalable: bool, magnitude: int = 0) -> int:
    """Mana value sets the level; X spells and effects with no damage to scale (Hold Person's paralysis)
    never go below the template, since only damage dice move with the level."""
    t = int(template["level"])
    if "{X}" in (card.get("mana_cost") or ""):
        return t
    mv = int(card.get("cmc") or 0)
    if t == 0 and mv <= 1 and magnitude == 0:
        return 0  # a weak one-mana effect stays a cantrip
    lvl = max(1, min(9, mv - 1 if mv > 1 else 1))
    return lvl if scalable else max(lvl, t)


def _damage_type(card: dict, plane: Optional[str]) -> Optional[str]:
    words = ("%s %s" % (card.get("name", ""), card.get("oracle_text") or "")).lower()
    hit = next((t for pat, t in WORD_DAMAGE if re.search(r"\b(?:%s)" % pat, words)), None)
    return hit or color_identity.identity(plane, card.get("colors") or [])["damage"]


def customise(card: dict, template: dict, family: str = "", plane: Optional[str] = None, magnitude: int = 0) -> dict:
    """The card's own spell formula, from the SRD template's formula."""
    f = P.decompose_spell(template)
    text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "").lower()
    lvl = _level(card, template, family in SCALABLE and any(e["kind"] in ("damage", "heal") for e in f["effects"]),
                 magnitude)
    many = bool(re.search(r"\beach (?:creature|opponent|other creature)|\ball creatures", text))
    if many and f["target"]["kind"] != "area" and any(e["kind"] == "damage" for e in f["effects"]):
        f = {**P.with_form(f, "sphere", 20), "target": {"kind": "area"}}
        f["form"]["range"] = f["form"].get("range") or 150
        if f["resolution"]["type"] != "save":
            f["resolution"] = {"type": "save", "ability": "dex", "on_success": "half"}
    several = f["target"]["kind"] == "area"
    dtype = _damage_type(card, plane)
    effects = []
    for e in f["effects"]:
        if e["kind"] == "damage":
            m = re.match(r"\d+d(\d+)", e.get("dice", ""))
            die = int(m.group(1)) if m else DIE["several" if several else "one"]
            want = DAMAGE[lvl][1 if several else 0] * ((DIE["several" if several else "one"] + 1) / 2)
            n = max(1, round(want / ((die + 1) / 2)))
            e = dict(e, dice="%dd%d" % (n, die), type=dtype if dtype and dtype not in ("piercing", "slashing", "bludgeoning") else e["type"])
        elif e["kind"] == "heal":
            e = dict(e, dice="%dd8" % max(1, lvl))
        effects.append(e)
    f = {**f, "effects": effects}
    for pat, cond in CONDITIONS:
        if re.search(pat, text) and not any(e["kind"] == "condition" for e in f["effects"]) \
                and f["resolution"]["type"] in ("save", "auto") and not any(e["kind"] in ("counter",) for e in f["effects"]):
            f = P.with_condition(f, cond)
            if f["resolution"]["type"] == "auto":
                f["resolution"] = {"type": "save", "ability": "wis", "on_success": "none"}
            f["operators"] = {**f["operators"], "duration": "Up to 1 minute", "concentration": True, "save_ends": True}
            break
    if any(e["kind"] == "condition" for e in f["effects"]) and "minute" in f["operators"].get("duration", ""):
        f["operators"] = {**f["operators"], "save_ends": True}  # held for a minute, the target fights it each turn
    f["source"] = {**f["source"], "card": card.get("name", ""), "level": lvl}
    return f


def _range(f: dict) -> str:
    form = f["form"]
    if form.get("shape") == "touch":
        return "Touch"
    if form.get("shape") in ("cone", "line") and not form.get("range"):
        return "Self (%d-foot %s)" % (form.get("size", 15), form["shape"])
    return "%d feet" % form["range"] if form.get("range") else "Self"


def render_spell(f: dict) -> Optional[list]:
    """Spell prose for a formula with damage, healing or a condition; None when there is nothing to write."""
    dmg = [e for e in f["effects"] if e["kind"] == "damage" and e.get("dice")]
    heal = [e for e in f["effects"] if e["kind"] == "heal" and e.get("dice")]
    conds = [e["condition"] for e in f["effects"] if e["kind"] == "condition"]
    res, form, ops = f["resolution"], f["form"], f["operators"]
    hurt = " plus ".join("%s %s damage" % (e["dice"], e["type"]) for e in dmg)
    out = []
    if heal and not dmg:
        out.append("A creature you %s regains %s hit points plus your spellcasting ability modifier. This spell has no "
                   "effect on undead or constructs." % ("touch" if form.get("shape") == "touch" else "can see within range",
                                                        heal[0]["dice"]))
    elif res["type"] == "attack" and dmg:
        out.append("Make a %s spell attack against a creature %s. On a hit, the target takes %s." % (
            res.get("mode", "ranged"), "you touch" if form.get("shape") == "touch" else "within range", hurt))
        if conds:
            out.append("The target is also %s until the end of your next turn." % " and ".join(conds))
    elif res["type"] == "save" and (dmg or conds):
        ability = P.ABILITIES[res["ability"]]
        if f["target"]["kind"] == "area" and form.get("shape") in ("sphere", "cube", "cylinder", "cone", "line"):
            where = ("Each creature in a %d-foot-radius sphere centered on a point you choose within range" % form["size"]
                     if form["shape"] == "sphere" else "Each creature in a %d-foot %s" % (form.get("size", 15), form["shape"]))
        else:
            where = "One creature you can see within range"
        line = "%s must make a %s saving throw." % (where, ability)
        if dmg:
            line += " A target takes %s on a failed save%s." % (
                hurt, ", or half as much damage on a successful one" if res.get("on_success") == "half" else "")
        if conds:
            line += " On a failed save, the target is %s for the duration." % " and ".join(conds)
            if ops.get("save_ends"):
                line += " At the end of each of its turns, the target can make another %s saving throw, ending the effect on itself on a success." % ability
        out.append(line)
    else:
        return None
    return out


def build(card: dict, template: dict, how: str, family: str = "", plane: Optional[str] = None, magnitude: int = 0) -> dict:
    """The site's spell record for *card*: its own spell where the parts can be written, else the template's text."""
    global _model
    f = customise(card, template, family, plane, magnitude)
    lvl = f["source"]["level"]
    whole = any(e["kind"] in ("damage", "heal") for e in P.decompose_spell(template)["effects"]) \
        or template["name"] in PURE_CONDITION
    desc = render_spell(f) if whole else None
    instant = "Instant" in (card.get("type_line") or "")
    casting = ("1 reaction, which you take in response to the effect it answers" if instant and family.startswith(ANSWERS)
               else "1 bonus action" if instant else "1 action")
    if desc is None:  # the card's own effects, in the ability translator's rules, in a caster's voice
        desc = card_prose(card, lvl, plane)
    if desc is None:  # nothing the parts can write: the SRD wording, under the card's name
        name = template["name"]
        desc = [re.sub(r"\b%s\b" % re.escape(name), card.get("name", ""), p, flags=re.I) for p in template.get("desc") or []]
        casting = template.get("casting_time") or casting
        custom = False
    else:
        custom = True
    dmg = [e for e in f["effects"] if e["kind"] in ("damage", "heal") and e.get("dice")]
    higher = []
    if custom and dmg and lvl:
        die = re.match(r"\d+d(\d+)", dmg[0]["dice"]).group(1)
        higher = ["When you cast this spell using a spell slot of %s level or higher, the %s increases by 1d%s for each "
                  "slot level above %s." % (_ord(lvl + 1), "healing" if dmg[0]["kind"] == "heal" else "damage", die, _ord(lvl))]
    if _model is None:
        path = ROOT / "data" / "source" / "pricing.json"
        _model = json.loads(path.read_text())["spell_level"] if path.exists() else {}
    rated = max(0, min(9, round(pricing.predict(_model, pricing.spell_features(f, template))))) if _model and custom else None
    return {
        "name": card.get("name", ""), "based_on": template["name"], "custom": custom, "level": lvl,
        "school": template["school"]["name"], "casting_time": casting,
        "range": _range(f) if custom else template.get("range", ""),
        "components": "V, S" if custom else ", ".join(template.get("components") or []),
        "duration": ("Up to 1 minute" if f["operators"].get("concentration") else "Instantaneous") if custom else template.get("duration", ""),
        "concentration": bool(f["operators"].get("concentration")) if custom else bool(template.get("concentration")),
        "ritual": False if custom else bool(template.get("ritual")),
        "desc": desc, "higher_level": higher if custom else template.get("higher_level") or [],
        "cast_at": 0, "cast_damage": "",
        "classes": sorted({c for col in card.get("colors") or [] for c in CLASSES.get(col, [])})
        or [c["name"] for c in template.get("classes") or []],
        "source": how + ("; level %d from mana value%s" % (lvl, ", the spell-level model rates it %d" % rated
                                                            if rated is not None else "") if custom else ""),
    }


_TOKENS = re.compile(r"(?i:create) (a|an|one|two|three|four|five|x|that many|\w+) (?:tapped )?(\d+)/(\d+) [^.]*?((?:[A-Z][a-z]+ )+)"
                     r"(?:artifact |enchantment )*creature tokens?")


def _voice(clause: str) -> str:
    """A creature's ability clause in a caster's words."""
    out = (clause.replace("the creature it can see", "a creature you can see").replace("it can see", "you can see")
           .replace("within 30 feet of it", "within 30 feet of you").replace("within 20 feet of it", "within 20 feet of you")
           .replace("the creature has advantage", "you have advantage").replace("the creature regains", "you regain")
           .replace("the creature's weapon attacks", "your weapon attacks").replace("the creature gains", "you gain")
           .replace("the creature can see", "you can see").replace("under its control", "under your control")
           .replace("it makes before the end of its next turn", "you make before the end of your next turn"))
    out = re.sub(r"a DC 0 (\w+) saving throw", r"a \1 saving throw against your spell save DC", out)
    return re.sub(r"\ba (?=[AEIOU])", "an ", out)


def card_prose(card: dict, lvl: int, plane: Optional[str] = None) -> Optional[list]:
    """Paragraphs for a spell whose effects the ability translator has rules for, or None.

    Damage follows the DMG spell curve for *lvl*; summoned tokens are priced like a card of their P/T."""
    import translate
    from stats_calculator import StatBlockCalculator, snap_cr
    text = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "")
    avg = DAMAGE[max(0, lvl)][0] * 5.5
    ctx = translate.Ctx(avg / 0.6, 0, 0, _damage_type(card, plane))
    out, keys = [], set()
    m = _TOKENS.search(text)
    if m:
        n = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}.get(m.group(1).lower(), 2)
        p, t = int(m.group(2)), int(m.group(3))
        cr = snap_cr(StatBlockCalculator.calculate_card_cr(max(1.0, (p + t) / 2), p, t))
        kind = m.group(4).strip()
        one = n == 1
        out.append("You call %s %s (CR %s; see the %s token stat block) into %s you can see within 60 feet. %s right "
                   "after you in initiative and %s your commands until %s to 0 hit points or 1 hour passes." % (
                       "one" if one else "up to %d" % n, kind.lower() + ("" if one else "s"), cr, kind,
                       "an unoccupied space" if one else "unoccupied spaces", "It acts" if one else "They act",
                       "obeys" if one else "obey", "it drops" if one else "they drop"))
        keys.add("tokens")
    for sentence in re.split(r"(?<=\.)\s+", text.replace("\n", " ")):
        low = sentence.lower()
        for rx, key, fn in translate.EFFECTS:
            if key in keys or key in ("anthem", "lord", "elusive", "dread"):
                continue
            mm = rx.search(low)
            if mm:
                clause = _voice(fn(ctx, mm, 0.15 if key in ("heal", "grow", "empower") else 0.6))  # life: a rider
                out.append(clause[0].upper() + clause[1:] + ".")
                keys.add(key)
                break
    if keys <= {"insight"}:  # pure card draw: the SRD divination (Augury, Legend Lore) says more
        return None
    if re.search(r"choose (?:one|two)", text, re.I) and len(out) > 1:  # modes are options, not a sequence
        return ["Choose one of the following effects when you cast the spell:"] + ["\u2022 " + o for o in out]
    return out or None


_SIGNATURES = None


def signatures() -> Dict[str, list]:
    """{character (lower case): [instant/sorcery cards named "<Character>'s ..."]} from the Scryfall bulk file."""
    global _SIGNATURES
    if _SIGNATURES is None:
        import gzip
        _SIGNATURES = {}
        bulk = ROOT / "data" / "cache" / "oracle-cards.jsonl.gz"
        if bulk.exists():
            with gzip.open(bulk, "rt", encoding="utf-8") as fh:
                for line in fh:
                    c = json.loads(line)
                    m = re.match(r"([A-Z][\w'-]+)'s ", c.get("name", ""))
                    if m and re.search(r"\b(Instant|Sorcery)\b", c.get("type_line", "")) and "Creature" not in c.get("type_line", "") \
                            and "paper" in c.get("games", ()):
                        _SIGNATURES.setdefault(m.group(1).lower(), []).append(c)
            for v in _SIGNATURES.values():
                v.sort(key=lambda c: c["name"])
    return _SIGNATURES


def signature_action(character: str, cr_dmg: float, dc: int, attack: int, plane: Optional[str] = None,
                     pick: int = 0, max_level: int = 9) -> Optional[tuple]:
    """(spell card name, action html) for a character's own spell ("Vraska's Contempt" for Vraska), 1/Day,
    its damage sized to *cr_dmg* (the CR's damage per round); None without one."""
    import items
    cards = signatures().get((character or "").lower())
    if not cards:
        return None
    srd = items.load_srd()[0]
    for i in range(len(cards)):  # the card's pick first; a spell above the CR's spell level is passed over
        spell_card = cards[(pick + i) % len(cards)]
        got = items.spell_for(spell_card, srd)
        if got and int(got[0]["level"]) <= max_level:
            break
    else:
        return None
    template, how = got
    fam = re.search(r"effect: ([a-z ]+?) \(", how)
    whole = any(e["kind"] in ("damage", "heal") for e in P.decompose_spell(template)["effects"]) or template["name"] in PURE_CONDITION
    title = spell_card["name"]
    if not whole:  # an effect the parts can't write: the creature casts the SRD spell itself
        return title, ("<property-block><h4>%s (1/Day).</h4><p>The creature casts <i>%s</i> (spell save DC %d), "
                       "requiring no material components.</p></property-block>" % (title, template["name"].lower(), dc))
    f = customise(spell_card, template, fam.group(1) if fam else "", plane)
    dmg = sum(P._dice_avg(e["dice"]) for e in f["effects"] if e["kind"] == "damage" and e.get("dice"))
    if dmg:
        f = P.scaled(f, cr_dmg / dmg)
    heal = [e for e in f["effects"] if e["kind"] == "heal" and e.get("dice")]
    if heal and not dmg:
        n = max(1, round(cr_dmg / 4.5))  # healing on the damage scale, in d8s
        return title, ("<property-block><h4>%s (1/Day).</h4><p>The creature or one creature it can see within 30 feet "
                       "regains %d (%dd8) hit points.</p></property-block>" % (title, int(n * 4.5), n))
    res = dict(f["resolution"], dc=dc, bonus=attack)
    f = {**f, "resolution": res, "operators": {**f["operators"], "uses_per_day": 1}}
    html = P.render(f, title)
    if "&nbsp;" in html:  # nothing written: cast the template instead
        html = ("<property-block><h4>%s (1/Day).</h4><p>The creature casts <i>%s</i> (spell save DC %d), "
                "requiring no material components.</p></property-block>" % (title, template["name"].lower(), dc))
    return title, html


def _ord(n: int) -> str:
    return "%d%s" % (n, {1: "st", 2: "nd", 3: "rd"}.get(n if n < 20 else n % 10, "th"))


if __name__ == "__main__":
    srd = {s["name"]: s for s in json.loads((ROOT / "data" / "source" / "spells_srd_raw.json").read_text())}
    bolt = build({"name": "Frost Lance", "cmc": 3, "mana_cost": "{2}{U}", "colors": ["U"], "type_line": "Instant",
                  "oracle_text": "Frost Lance deals 3 damage to target creature. Tap that creature."},
                 srd["Ray of Frost"], "test", "damage single")
    assert bolt["custom"] and bolt["level"] == 2 and "cold damage" in bolt["desc"][0], bolt
    quake = build({"name": "Tremor", "cmc": 3, "mana_cost": "{2}{R}", "colors": ["R"], "type_line": "Sorcery",
                   "oracle_text": "Tremor deals 1 damage to each creature without flying."}, srd["Fire Bolt"], "test", "damage each")
    assert "sphere" in quake["desc"][0] and "thunder" in quake["desc"][0] and quake["casting_time"] == "1 action", quake
    counter = build({"name": "Cancel", "cmc": 3, "mana_cost": "{1}{U}{U}", "colors": ["U"], "type_line": "Instant",
                     "oracle_text": "Counter target spell."}, srd["Counterspell"], "test", "counter")
    assert counter["custom"] and "spell fails" in counter["desc"][0] and counter["casting_time"].startswith("1 reaction"), counter
    print("spellcraft ok")
