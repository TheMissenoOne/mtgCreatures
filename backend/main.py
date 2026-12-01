"""Build pipeline: Scryfall creature cards -> D&D 5e stat blocks -> site/data.

    python main.py [--fixture | --all] [--force] [--report-types] [--report-matches N]
    python main.py --wiki        (opt-in: refresh data/wiki/pages.json)
    python main.py --selfcheck
"""

import argparse
import gzip
import json
import logging
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

from file_utils import load_json, write_json
from abilities import ABILITY_THRESHOLD, MECH_THRESHOLD
from creature_converter import MonsterProcessor, CardConverter, RETRIEVAL_THRESHOLD

from stats_calculator import tidy_spellcasting

try:
    from flavor import apply as flavor_apply
except ImportError:  # flavor.py is optional; build works without it
    flavor_apply = None
try:
    from card_flavor import apply_card as card_apply
except ImportError:
    card_apply = None

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "source"
FIXTURE = SOURCE / "ravnicaCreatures.json"
CACHE = ROOT / "data" / "cache"
BUILD = ROOT / "data" / "build"
JSONL = BUILD / "creatures.jsonl"
JSONL_SRC = BUILD / "creatures.source"  # which source file the JSONL was built from
WIKI_CACHE = ROOT / "data" / "wiki" / "pages.json"
PLANES = ROOT / "data" / "wiki" / "planes.json"
SITE_DATA = ROOT / "site" / "data"
SHARDS = SITE_DATA / "shards"
INDEX = SITE_DATA / "index.json"

UA = "mtgCreatures-build/1.0"
SCRYFALL_BULK = "https://api.scryfall.com/bulk-data"
BULK_MAX_AGE = 7 * 86400
# Universes Beyond originals (first printing in a UB product); classic cards reprinted in UB sets stay.
UB_QUERY = "https://api.scryfall.com/cards/search?q=is%3Aub+not%3Areprint&unique=cards"  # every card type
UB_CACHE = ROOT / "data" / "cache" / "ub_oracle_ids_all.json"
WIKI_API = "https://mtg.wiki/api.php"
WIKI_PAGE = "https://mtg.fandom.com/wiki/"  # the link the site shows; mtg.wiki (same page titles, it forked from it) is only queried

BAD_LAYOUTS = {"token", "double_faced_token", "emblem", "art_series"}
BAD_SET_TYPES = {"token", "memorabilia", "funny", "minigame"}
FACE_KEYS = ("power", "toughness", "oracle_text", "mana_cost", "colors",
             "image_uris", "artist", "flavor_text")
# Bulky Scryfall fields nothing downstream reads; dropped to keep the JSONL and RAM small.
DROP_KEYS = ("legalities", "prices", "purchase_uris", "related_uris")

ABILITIES = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
TEXT_KEYS = ("meta", "Challenge", "Speed", "Senses", "Languages", "Skills",
             "Damage Immunities", "Damage Resistances", "Condition Immunities",
             "Traits", "Actions")
RECORD_KEYS = {"id", "name", "type_line", "mana_cost", "cmc", "colors", "rarity",
               "power", "toughness", "keywords", "set", "cn", "artist", "art", "wiki", "tactics", "plane", "sources", "token", "coverage",
               "Armor Class", "Hit Points", "DC", "bonus", *ABILITIES, *TEXT_KEYS}
INDEX_COLS = ["id", "name", "type", "colors", "cr", "rarity", "cmc", "set", "kw", "plane"]


# ---------------------------------------------------------------- source

def _open_url(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    return urllib.request.urlopen(req, timeout=60)


def fetch_bulk() -> Path:
    """Return the cached Scryfall Oracle Cards bulk file, downloading if older than 7 days."""
    CACHE.mkdir(parents=True, exist_ok=True)
    cached = [p for p in CACHE.glob("oracle-cards.*") if p.suffix != ".part"]
    for p in cached:
        if time.time() - p.stat().st_mtime < BULK_MAX_AGE:
            logger.info("Using cached bulk file %s", p)
            return p
    with _open_url(SCRYFALL_BULK) as r:
        entry = next(e for e in json.load(r)["data"] if e["type"] == "oracle_cards")
    uri = entry.get("jsonl_download_uri") or entry["download_uri"]  # field renamed by Scryfall
    ext = "".join(Path(urllib.parse.urlparse(uri).path).suffixes) or ".json"
    dest = CACHE / f"oracle-cards{ext}"
    part = dest.with_name(dest.name + ".part")
    for p in cached:  # stale copies; free the disk before downloading
        p.unlink()
    logger.info("Downloading %s", uri)
    with _open_url(uri) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    os.replace(part, dest)
    return dest


def iter_bulk(path):
    """Yield cards one at a time from a bulk file: gzipped or plain, JSON Lines or
    a JSON array with one card per line. Never loads the whole file."""
    with open(path, "rb") as f:
        gz = f.read(2) == b"\x1f\x8b"
    with (gzip.open if gz else open)(path, "rt", encoding="utf-8") as f:
        for line in f:
            line = line.strip().rstrip(",")
            if line and line not in ("[", "]"):
                yield json.loads(line)


def is_creature_card(card) -> bool:
    lines = [card.get("type_line", "")] + [f.get("type_line", "") for f in card.get("card_faces") or []]
    return (any("Creature" in t for t in lines)
            and card.get("layout") not in BAD_LAYOUTS
            and card.get("set_type") not in BAD_SET_TYPES
            and "paper" in card.get("games", ()))


def normalize_card(card: dict) -> dict:
    """Flatten multi-faced cards onto the creature face and make power/toughness numeric strings."""
    card = dict(card)
    face = next((f for f in card.get("card_faces") or [] if "Creature" in f.get("type_line", "")), None)
    if face:
        for k in FACE_KEYS:
            if card.get(k) is None and face.get(k) is not None:
                card[k] = face[k]
        card["type_line"] = face["type_line"]
        card["oracle_id"] = card.get("oracle_id") or face.get("oracle_id")

    cmc = int(card.get("cmc") or 0)

    def pt(value):
        # ponytail: "*", "1+*", "X" become their leading integer or the cmc; the
        # converter only understands fixed numbers.
        m = re.match(r"-?\d+", str(value or ""))
        return max(0, int(m.group())) if m else cmc

    power, toughness = pt(card.get("power")), pt(card.get("toughness"))
    if power == 0 and toughness == 0:
        power = toughness = max(1, cmc)
    card["power"], card["toughness"] = str(power), str(toughness)
    return card


def stage_cards(src: Path, force: bool) -> None:
    """Stream filtered + normalised creature cards (one per oracle_id) to JSONL. Resumable."""
    if (not force and JSONL.exists() and JSONL_SRC.exists()
            and JSONL_SRC.read_text() == str(src)
            and JSONL.stat().st_mtime > src.stat().st_mtime):
        logger.info("Reusing %s (newer than source; --force to rebuild)", JSONL)
        return
    BUILD.mkdir(parents=True, exist_ok=True)
    # ponytail: the committed fixture is a 6 MB pretty-printed array, so json.load is fine there.
    cards = load_json(src) if src == FIXTURE else iter_bulk(src)
    seen, part = set(), JSONL.with_name(JSONL.name + ".part")
    with open(part, "w", encoding="utf-8") as out:
        for card in cards:
            if not is_creature_card(card):
                continue
            card = normalize_card(card)
            oid = card.get("oracle_id")
            if not oid or oid in seen:  # fixture holds several printings per card
                continue
            seen.add(oid)
            for k in DROP_KEYS:
                card.pop(k, None)
            out.write(json.dumps(card, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(part, JSONL)
    JSONL_SRC.write_text(str(src))
    logger.info("Staged %d creature cards to %s", len(seen), JSONL)


def read_staged():
    with open(JSONL, encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


# ---------------------------------------------------------------- wiki

def wiki_titles(card) -> tuple:
    """(card page title, first creature subtype) to look up, in that order."""
    # ponytail: multi-faced cards are looked up by front-face name only.
    name = card["name"].split(" // ")[0]
    subtypes = card.get("type_line", "").partition(" — ")[2].split()
    return name, (subtypes[0] if subtypes else None)


def wiki_url(card, pages):
    name, subtype = wiki_titles(card)
    title = pages.get(name)
    if not title and "Legendary" in card.get("type_line", ""):
        title = name.split(",")[0]  # the character's own page: "Veyran, Voice of Duality" -> Veyran
    title = title or pages.get(subtype)
    return WIKI_PAGE + urllib.parse.quote(title.replace(" ", "_"), safe="/#") if title else None


def wiki_query(titles) -> dict:
    """Ask the MediaWiki API which of up to 50 titles exist: {title: canonical title | None}."""
    body = urllib.parse.urlencode({"action": "query", "titles": "|".join(titles),
                                   "redirects": 1, "format": "json"}).encode()
    req = urllib.request.Request(WIKI_API, data=body, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        query = json.load(r)["query"]  # KeyError on an API error: caller stops
    norm = {n["from"]: n["to"] for n in query.get("normalized", [])}
    redir = {n["from"]: n for n in query.get("redirects", [])}
    exists = {p["title"] for p in query.get("pages", {}).values()
              if "missing" not in p and "invalid" not in p}
    out = {}
    for t in titles:
        canon, fragment = norm.get(t, t), ""
        if canon in redir:  # section redirects keep their anchor: "Vampire#Moroii"
            fragment = redir[canon].get("tofragment", "")
            canon = redir[canon]["to"]
        out[t] = (f"{canon}#{fragment}" if fragment else canon) if canon in exists else None
    return out


def run_wiki() -> int:
    """Resumable: resolve card names (then subtypes of unresolved cards) into WIKI_CACHE."""
    if not JSONL.exists():
        logger.error("%s missing; run a build first", JSONL)
        return 1
    pages = load_json(WIKI_CACHE) if WIKI_CACHE.exists() else {}
    titles = [wiki_titles(c) for c in read_staged()]
    requests = 0

    def resolve(wanted) -> bool:
        nonlocal requests
        todo = sorted({t for t in wanted if t and t not in pages and "|" not in t})
        for i in range(0, len(todo), 50):
            if requests:
                time.sleep(1.1)
            requests += 1
            try:
                pages.update(wiki_query(todo[i:i + 50]))
            except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
                logger.error("Wiki lookup stopped after %d requests: %s", requests, exc)
                return False
            write_json(pages, WIKI_CACHE, indent=0)
        return True

    ok = resolve(n for n, _ in titles) and resolve(s for n, s in titles if not pages.get(n))
    linked = sum(1 for n, s in titles if pages.get(n) or pages.get(s))
    print(f"wiki: {requests} requests, {len(pages)} titles cached, "
          f"{sum(1 for n, _ in titles if pages.get(n))} cards with own page, "
          f"{linked}/{len(titles)} cards linked")
    return 0 if ok else 1


# ---------------------------------------------------------------- convert + output

def load_base_creatures() -> list:
    """SRD 5.1 monsters plus the creatures SRD 5.2 adds (both CC-BY-4.0; backend/import_srd52.py).
    monsters.json held non-SRD records and is no longer read."""
    extra = SOURCE / "monsters_srd52.json"
    return load_json(SOURCE / "monsters_srd.json") + (load_json(extra) if extra.exists() else [])


def load_tokens(ub: set) -> list:
    """Scryfall's creature tokens (oracle bulk file), priced like a card with their P/T: mana value = (P+T)/2."""
    out = []
    bulk = CACHE / "oracle-cards.jsonl.gz"
    if not bulk.exists():
        return out
    with gzip.open(bulk, "rt", encoding="utf-8") as fh:
        for line in fh:
            c = json.loads(line)
            if c.get("layout") == "token" and "Creature" in c.get("type_line", "") and c.get("oracle_id") not in ub:
                p, t = str(c.get("power", "")), str(c.get("toughness", ""))
                if not (p.isdigit() and t.isdigit()) or int(p) + int(t) == 0:
                    p = t = "2"  # X/X or 0/0 tokens grow with counters (amass, fractals): priced as a 2/2
                out.append(dict(c, power=p, toughness=t, cmc=max(1.0, (int(p) + int(t)) / 2)))
    return out


def _int(value, default=0) -> int:
    m = re.search(r"-?\d+", str(value))
    return int(m.group()) if m else default


def _num(value):
    """3.0 -> 3, 0.125 stays."""
    value = float(value or 0)
    return int(value) if value == int(value) else value


def cr_number(challenge):
    try:
        return _num(Fraction(str(challenge).split()[0]))
    except (ValueError, IndexError, ZeroDivisionError):
        return 0


def trim(rec: dict, pages: dict, planes: dict | None = None) -> dict:
    out = {
        "id": rec["oracle_id"],
        "name": rec.get("name", ""),
        "type_line": rec.get("type_line", ""),
        "mana_cost": rec.get("mana_cost") or "",
        "cmc": _num(rec.get("cmc")),
        "colors": list(rec.get("colors") or []),
        "rarity": rec.get("rarity", ""),
        "power": rec.get("power", ""),
        "toughness": rec.get("toughness", ""),
        "keywords": list(rec.get("keywords") or []),
        "set": rec.get("set", ""),
        "cn": rec.get("collector_number", ""),
        "artist": rec.get("artist", ""),
        "art": (rec.get("image_uris") or {}).get("art_crop"),
        "Armor Class": _int(rec.get("Armor Class"), 10),
        "Hit Points": _int(rec.get("Hit Points"), 1),
        "DC": _int(rec.get("DC")),
        "bonus": _int(rec.get("bonus")),
    }
    for k in ABILITIES:
        out[k] = _int(rec.get(k), 10)
    for k in TEXT_KEYS:
        out[k] = rec.get(k) or ""
    url = wiki_url(rec, pages)
    if url:
        out["wiki"] = url
    plane = ((planes or {}).get(out["set"]) or {}).get("name", "")
    if plane and not plane.startswith("|"):  # wiki scrape noise
        out["plane"] = plane
    if rec.get("tactics"):
        out["tactics"] = rec["tactics"]
    if rec.get("sources"):
        out["sources"] = rec["sources"]
    if rec.get("token"):
        out["token"] = True
    if (rec.get("coverage") or {}).get("lines"):
        out["coverage"] = rec["coverage"]
    return out


def write_site(records: dict) -> None:
    SHARDS.mkdir(parents=True, exist_ok=True)
    for stale in SHARDS.glob("*.json"):
        stale.unlink()
    shards = {}
    for rid, rec in records.items():
        shards.setdefault(rid[:2], {})[rid] = rec
    for prefix, shard in shards.items():
        write_json(shard, SHARDS / f"{prefix}.json")
    rows = [[r["id"], r["name"], r["type_line"],
             "".join(c for c in "WUBRG" if c in r["colors"]),
             cr_number(r["Challenge"]), r["rarity"], r["cmc"], r["set"], r["keywords"], r.get("plane", "")]
            for r in sorted(records.values(), key=lambda r: (r["name"], r["id"]))]
    write_json({"built": datetime.now(timezone.utc).date().isoformat(),
                "count": len(rows), "cols": INDEX_COLS, "rows": rows}, INDEX, sort_keys=False)

    sizes = {p.name: p.stat().st_size for p in SHARDS.glob("*.json")}
    largest = max(sizes, key=sizes.get)
    print(f"creatures: {len(records)}")
    print(f"shards: {len(sizes)} files, {sum(sizes.values())} bytes total")
    print(f"largest shard: {largest} ({sizes[largest]} bytes)")
    print(f"index: {INDEX.stat().st_size} bytes")


def ub_oracle_ids() -> set:
    """Oracle ids of Universes Beyond creature originals, from Scryfall search; cached like the bulk file."""
    if UB_CACHE.exists() and time.time() - UB_CACHE.stat().st_mtime < BULK_MAX_AGE:
        return set(load_json(UB_CACHE))
    ids, url = set(), UB_QUERY
    try:
        while url:
            with _open_url(url) as r:
                page = json.load(r)
            ids.update(c["oracle_id"] for c in page["data"] if c.get("oracle_id"))
            url = page.get("next_page") if page.get("has_more") else None
            time.sleep(0.1)  # Scryfall asks for 50-100 ms between requests
    except (urllib.error.URLError, TimeoutError, KeyError, ValueError) as exc:
        if UB_CACHE.exists():
            logger.warning("UB lookup failed (%s); using stale cache", exc)
            return set(load_json(UB_CACHE))
        raise
    write_json(sorted(ids), UB_CACHE, indent=0)
    return ids


def build(src: Path, force: bool, report_types: bool, report_matches: int = 0) -> int:
    stage_cards(src, force)
    ub = ub_oracle_ids()
    base = MonsterProcessor().process_monsters(load_base_creatures())
    if not base:
        logger.error("No base creatures processed. Aborting.")
        return 1
    converter = CardConverter(base)
    staged = [c for c in read_staged() if c.get("oracle_id") not in ub]
    logger.info("Excluded %d Universes Beyond cards", len(ub))
    # Tokens first: summons link to their stat blocks and use their CR (creature_converter._add_summons).
    tokens = load_tokens(ub)
    token_recs = converter.convert_cards(tokens)
    for rec in token_recs.values():
        rec["token"] = True
        converter.tokens[(rec["name"].lower(), _int(rec.get("power")), _int(rec.get("toughness")))] = (
            rec["oracle_id"], rec["Challenge"].split()[0], rec["name"])
    logger.info("Converted %d creature tokens", len(token_recs))
    converted = {**token_recs, **converter.convert_cards(staged)}
    pages = load_json(WIKI_CACHE) if WIKI_CACHE.exists() else {}
    planes = load_json(PLANES) if PLANES.exists() else {}
    records, preflavor = {}, {}
    for rec in converted.values():  # re-key by oracle_id whatever the converter keyed by
        if flavor_apply:
            rec = flavor_apply(rec)
        # card_flavor.py builds its prompts and hashes from the text before per-card flavor
        preflavor[rec["oracle_id"]] = {k: rec.get(k) or "" for k in ("Traits", "Actions")}
        if card_apply:
            rec = card_apply(rec)
        rec["Traits"] = tidy_spellcasting(rec.get("Traits") or "")
        records[rec["oracle_id"]] = trim(rec, pages, planes)
    if not records:
        logger.error("No creatures converted. Aborting.")
        return 1
    write_site(records)
    write_json(preflavor, BUILD / "preflavor.json", indent=0)
    import items  # instants/sorceries -> SRD spells, equipment -> SRD items (site/data/spells.json, items.json)
    items.build(ub)
    if report_types:
        print("unmatched creature types:")
        for name, n in Counter(getattr(converter, "unmatched_types", {})).most_common(40):
            print(f"  {n:6d}  {name}")
        print("card keywords:")
        for name, n in Counter(k for r in records.values() for k in r["keywords"]).most_common(60):
            print(f"  {n:6d}  {name}")
    if report_matches:
        sample = converter.retrieved[::max(1, len(converter.retrieved) // report_matches)][:report_matches]
        print(f"retrieved bases ({len(converter.retrieved)} cards; threshold {RETRIEVAL_THRESHOLD}):")
        for name, hits in sample:
            print(f"  {name[:34]:34s} " + ", ".join(f"{b} {s:.2f}" for b, s in hits))
        stats = converter.ability_stats
        n = max(1, sum(1 for v in converter.audit.values() if v["lines"]))
        print(f"abilities (threshold {MECH_THRESHOLD} curated, {ABILITY_THRESHOLD} base): {stats['cards']} cards, {n} with a retrieved candidate; "
              f"per such card kept {stats['kept'] / n:.2f}, dropped by budget {stats['dropped'] / n:.2f}, "
              f"already present {stats['present'] / n:.2f}")
        audited = [(k, v) for k, v in converter.audit.items() if v["lines"]]
        for name, a in audited[::max(1, len(audited) // report_matches)][:report_matches]:
            print(f"  {name[:40]}  nudges {a['nudges']}")
            for line, title, score, status in a["lines"]:
                print(f"      {score:.2f} {status:8s} {title[:26]:26s} <- {line[:90]}")
    selfcheck()
    return 0


# ---------------------------------------------------------------- selfcheck

def selfcheck() -> int:
    """Fail loudly if normalisation, bulk parsing or the written site data are wrong."""
    dfc = normalize_card({
        "name": "Day // Night", "oracle_id": "x", "cmc": 3.0, "type_line": "Creature — Human // Creature — Werewolf",
        "card_faces": [
            {"name": "Day", "type_line": "Creature — Human", "power": "2", "toughness": "3",
             "oracle_text": "front", "colors": ["G"], "mana_cost": "{2}{G}", "artist": "A",
             "image_uris": {"art_crop": "u"}},
            {"name": "Night", "type_line": "Creature — Werewolf", "power": "4", "toughness": "4"},
        ]})
    assert (dfc["power"], dfc["toughness"], dfc["type_line"]) == ("2", "3", "Creature — Human"), dfc
    assert dfc["name"] == "Day // Night" and dfc["colors"] == ["G"] and dfc["oracle_text"] == "front", dfc
    assert dfc["image_uris"] == {"art_crop": "u"} and dfc["mana_cost"] == "{2}{G}", dfc
    back = normalize_card({"name": "Land // Beast", "cmc": 0, "card_faces": [
        {"type_line": "Land"}, {"type_line": "Creature — Beast", "power": "5", "toughness": "5", "oracle_id": "b"}]})
    assert (back["power"], back["type_line"], back["oracle_id"]) == ("5", "Creature — Beast", "b"), back
    star = normalize_card({"name": "S", "cmc": 4.0, "power": "*", "toughness": "1+*", "type_line": "Creature — Ooze"})
    assert (star["power"], star["toughness"]) == ("4", "1"), star
    zero = normalize_card({"name": "Z", "cmc": 0.0, "power": "0", "toughness": "0", "type_line": "Artifact Creature — Construct"})
    assert (zero["power"], zero["toughness"]) == ("1", "1"), zero
    zero5 = normalize_card({"name": "Z5", "cmc": 5.0, "power": "0", "toughness": "0", "type_line": "Creature — Hydra"})
    assert (zero5["power"], zero5["toughness"]) == ("5", "5"), zero5
    assert all(v.isnumeric() for c in (dfc, back, star, zero, zero5) for v in (c["power"], c["toughness"]))
    assert not is_creature_card({"type_line": "Token Creature — Goblin", "layout": "token", "games": ["paper"]})
    assert is_creature_card({"type_line": "Land // Creature", "card_faces": [{"type_line": "Creature — Elf"}],
                             "layout": "modal_dfc", "set_type": "expansion", "games": ["paper"]})
    assert cr_number("1/8 (25 XP)") == 0.125 and cr_number("5 (1,800 XP)") == 5 and cr_number("") == 0

    # Bulk parser: plain array-per-line and gzipped JSON Lines must read the same.
    BUILD.mkdir(parents=True, exist_ok=True)
    probe = BUILD / "selfcheck.probe"
    try:
        probe.write_text('[\n{"a": 1},\n{"a": 2}\n]\n', encoding="utf-8")
        assert list(iter_bulk(probe)) == [{"a": 1}, {"a": 2}]
        with gzip.open(probe, "wt", encoding="utf-8") as f:
            f.write('{"a": 1}\n\n{"a": 2}\n')
        assert list(iter_bulk(probe)) == [{"a": 1}, {"a": 2}]
    finally:
        probe.unlink(missing_ok=True)

    if not INDEX.exists():
        print("selfcheck OK (no site data built yet; only unit checks ran)")
        return 0
    total = 0
    for path in sorted(SHARDS.glob("*.json")):
        for rid, rec in load_json(path).items():
            total += 1
            assert rid.startswith(path.stem) and rec["id"] == rid, f"{rid} in wrong shard {path.name}"
            extra, missing = set(rec) - RECORD_KEYS, RECORD_KEYS - set(rec) - {"wiki", "tactics", "plane", "sources", "token", "coverage"}
            assert not extra and not missing, f"{rid}: extra keys {extra}, missing keys {missing}"
            assert type(rec["Armor Class"]) is int and type(rec["Hit Points"]) is int, rid
    index = load_json(INDEX)
    assert index["count"] == total == len(index["rows"]), f"index count {index['count']} != {total} shard records"
    assert index["cols"] == INDEX_COLS and all(len(r) == len(INDEX_COLS) for r in index["rows"])
    print(f"selfcheck OK ({total} records)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--fixture", action="store_true", help="build from the committed Ravnica fixture (default)")
    src.add_argument("--all", action="store_true", help="build from the Scryfall Oracle Cards bulk file")
    ap.add_argument("--force", action="store_true", help="rebuild data/build/creatures.jsonl")
    ap.add_argument("--report-types", action="store_true", help="print unmatched creature types and keyword frequency")
    ap.add_argument("--report-matches", type=int, metavar="N", default=0, help="print N sampled card -> retrieved base matches with scores")
    ap.add_argument("--wiki", action="store_true", help="look up MTG Wiki pages for staged cards (network, opt-in)")
    ap.add_argument("--selfcheck", action="store_true", help="verify normalisation and the built site data")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    if args.selfcheck:
        return selfcheck()
    if args.wiki:
        return run_wiki()
    return build(fetch_bulk() if args.all else FIXTURE, args.force, args.report_types, args.report_matches)


if __name__ == "__main__":
    sys.exit(main())
