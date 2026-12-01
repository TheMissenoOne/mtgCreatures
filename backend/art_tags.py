"""Scryfall Tagger tags for creature cards: what the art shows and what the card does.

    python backend/art_tags.py     # -> data/cache/art_tags.json; slow and resumable (Scryfall rate limit)

art: tags (the illustration): weapon held, anatomy (wings, tentacles...), element (fire, ice...),
armour, caster props. otag: tags (oracle function: removal, lifegain, lord...) feed the ability translator.
Output: {oracle_id: {"weapon": str, "anatomy": [...], "element": str, "armor": [...], "caster": bool,
"function": [...]}}. One search per tag, creatures only; for weapon and element the first tag listed wins.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parent.parent / "data" / "cache"
OUT = CACHE / "art_tags.json"
PART = CACHE / "art_tags.part.json"
UA = {"User-Agent": "mtgCreatures/1.0", "Accept": "application/json"}

# (query prefix, tag, field, value), most specific first within a field.
TAGS = [("art", t, "weapon", w) for t, w in [
    ("rapier", "rapier"), ("katana", "longsword"), ("scimitar", "scimitar"), ("greatsword", "greatsword"), ("dagger", "dagger"),
    ("warhammer", "warhammer"), ("halberd", "halberd"), ("glaive", "glaive"), ("scythe", "glaive"), ("lance", "lance"),
    ("trident", "trident"), ("javelin", "javelin"), ("spear", "spear"), ("polearm", "halberd"), ("whip", "whip"),
    ("flail", "flail"), ("mace", "mace"), ("club", "club"), ("hammer", "warhammer"), ("axe", "battleaxe"),
    ("crossbow", "light crossbow"), ("bow-weapon", "longbow"), ("arrow", "longbow"),
    ("sling", "sling"), ("sword", "longsword"),
    ("staff", "quarterstaff")]]  # last: a staff is often a caster's prop beside a real weapon
TAGS += [("art", t, "anatomy", t) for t in ("wings", "tentacles", "horns", "tail", "claws", "beak", "fangs")]
TAGS += [("art", t, "element", e) for t, e in [("lightning", "lightning"), ("ice", "cold"), ("fire", "fire"),
                                               ("acid", "acid"), ("poison", "poison"), ("venom", "poison"),
                                               ("shadow", "necrotic")]]
TAGS += [("art", t, "armor", t) for t in ("shield", "plate-armor", "armor", "helmet")]
TAGS += [("art", t, "caster", True) for t in ("book", "orb", "glowing-hands", "wand", "spellcasting")]
TAGS += [("otag", t, "function", t) for t in (
    "removal", "burn", "lifegain", "card-advantage", "draw", "ramp", "tutor", "anthem", "lord", "pump", "mill",
    "counterspell", "flicker", "reanimate", "token-generator", "sacrifice-outlet", "evasion", "protection", "discard",
    "tapper", "bounce", "gain-control", "cost-reducer", "recursion", "graveyard-hate", "fight", "lifelink-granter",
    "untapper", "copy", "extra-combat", "blink", "pinger", "board-wipe", "life-drain")]


def fetch(prefix: str, tag: str):
    url = "https://api.scryfall.com/cards/search?" + urllib.parse.urlencode(
        {"q": "%s:%s t:creature" % (prefix, tag), "unique": "prints"})
    while url:
        for attempt in range(8):
            time.sleep(1.0 if attempt == 0 else 60 * attempt)  # well under Scryfall's limit; long back-off on 429
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                    page = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:  # no card with that tag
                    return
                if e.code != 429 or attempt == 7:
                    raise
        for c in page.get("data", []):
            if c.get("oracle_id"):
                yield c["oracle_id"]
        url = page.get("next_page") if page.get("has_more") else None


def main():
    state = json.loads(PART.read_text()) if PART.exists() else {"done": [], "tags": {}}
    old = CACHE / "art_weapons.part.json"  # the weapons-only first run: reuse what it fetched
    if old.exists():
        prev = json.loads(old.read_text())
        for t in prev["done"]:
            key = "art:" + t
            if key not in state["done"]:
                state["tags"][key], state["done"] = prev["tags"][t], state["done"] + [key]
    for prefix, tag, _, _ in TAGS:
        key = "%s:%s" % (prefix, tag)
        if key in state["done"]:
            continue
        state["tags"][key] = sorted(set(fetch(prefix, tag)))
        state["done"].append(key)
        PART.write_text(json.dumps(state), encoding="utf-8")
        print("%-24s %5d creatures" % (key, len(state["tags"][key])), flush=True)
    out = {}
    for prefix, tag, field, value in TAGS:
        for oid in state["tags"].get("%s:%s" % (prefix, tag), []):
            rec = out.setdefault(oid, {})
            if field in ("weapon", "element", "caster"):
                rec.setdefault(field, value)
            elif value not in rec.setdefault(field, []):
                rec[field].append(value)
    OUT.write_text(json.dumps(out, sort_keys=True), encoding="utf-8")
    print(len(out), "creatures tagged ->", OUT)


if __name__ == "__main__":
    main()
