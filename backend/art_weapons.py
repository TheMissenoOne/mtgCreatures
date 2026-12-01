"""The weapon a creature holds in its art, from Scryfall's art tags (Tagger): art:rapier -> Rapier.

    python backend/art_weapons.py      # -> data/cache/art_weapons.json {oracle_id: weapon}

One search per tag (creatures only); the most specific tag wins (rapier before sword).
"""
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "cache" / "art_weapons.json"
# (Scryfall art tag, weapon name in stats_calculator.WEAPON_DICE), most specific first.
TAGS = [("rapier", "rapier"), ("katana", "longsword"), ("scimitar", "scimitar"), ("greatsword", "greatsword"),
        ("dagger", "dagger"), ("warhammer", "warhammer"),
        ("halberd", "halberd"), ("glaive", "glaive"), ("scythe", "glaive"), ("lance", "lance"),
        ("trident", "trident"), ("javelin", "javelin"), ("spear", "spear"), ("polearm", "halberd"), ("whip", "whip"),
        ("flail", "flail"), ("mace", "mace"), ("club", "club"), ("hammer", "warhammer"), ("axe", "battleaxe"),
        ("staff", "quarterstaff"), ("crossbow", "light crossbow"), ("bow-weapon", "longbow"), ("arrow", "longbow"), ("sling", "sling"),
        ("sword", "longsword")]
UA = {"User-Agent": "mtgCreatures/1.0", "Accept": "application/json"}


def fetch(tag: str):
    url = "https://api.scryfall.com/cards/search?" + urllib.parse.urlencode({"q": "art:%s t:creature" % tag, "unique": "prints"})
    while url:
        for attempt in range(6):
            time.sleep(0.3 if attempt == 0 else 30 * attempt)  # Scryfall asks for 50-100 ms between requests; back off on 429
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                    page = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:  # no card with that tag
                    return
                if e.code != 429 or attempt == 5:
                    raise
        for c in page.get("data", []):
            if c.get("oracle_id"):
                yield c["oracle_id"]
        url = page.get("next_page") if page.get("has_more") else None


def main():
    part = OUT.with_suffix(".part.json")  # resumable: {"done": [tags], "tags": {tag: [oracle ids]}}
    state = json.loads(part.read_text()) if part.exists() else {"done": [], "tags": {}}
    for tag, weapon in TAGS:
        if tag in state["done"]:
            continue
        state["tags"][tag] = sorted(set(fetch(tag)))
        state["done"].append(tag)
        part.write_text(json.dumps(state), encoding="utf-8")
        print("%-10s %5d creatures" % (tag, len(state["tags"][tag])), flush=True)
    out = {}
    for tag, weapon in TAGS:
        for oid in state["tags"].get(tag, []):
            out.setdefault(oid, weapon)  # first (most specific) tag wins
    OUT.write_text(json.dumps(out, indent=0, sort_keys=True), encoding="utf-8")
    part.unlink()
    print(len(out), "creatures with an art weapon ->", OUT)


if __name__ == "__main__":
    main()
