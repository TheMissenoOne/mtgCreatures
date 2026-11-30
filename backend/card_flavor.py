"""Per-card LLM flavor layer (Claude Message Batches API, claude-haiku-5-5).

For every built card: card-specific titles for each trait/action block, prose rewritten in the
card's voice (every mechanic frozen as [[n]] placeholders, validated by flavor.validate) and one
DM tactics sentence. MTG Wiki intros (data/wiki/lore.json) are fed in as background context.
Results live in data/flavor/cards.json (committed) and are applied by main.py at build time.

    python backend/card_flavor.py lore [--limit N] [--titles T ...]  # fetch wiki intros (network)
    python backend/card_flavor.py planes [--limit N] [--sets CODE ...]  # set -> plane + plane intro (network)
    python backend/card_flavor.py submit [--limit N] [--ids ID ...] [--yes]
    python backend/card_flavor.py collect
    python backend/card_flavor.py check                             # offline self-test

The anthropic package is imported lazily by submit/collect only (credentials: `ant auth login`
or ANTHROPIC_API_KEY).
"""

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flavor  # noqa: E402
from config import MECHANICS  # noqa: E402

ROOT = flavor.ROOT
SHARDS = ROOT / "site" / "data" / "shards"
JSONL = ROOT / "data" / "build" / "creatures.jsonl"
CARDS_FILE = ROOT / "data" / "flavor" / "cards.json"
BATCHES_FILE = ROOT / "data" / "flavor" / "card_batches.json"
PAGES_FILE = ROOT / "data" / "wiki" / "pages.json"
LORE_FILE = ROOT / "data" / "wiki" / "lore.json"
PLANES_FILE = ROOT / "data" / "wiki" / "planes.json"
PREFLAVOR = ROOT / "data" / "build" / "preflavor.json"
KEYS_FILE = ROOT / "data" / "flavor" / "block_keys.json"  # legacy title-only blocks: {oid: {block id: block_key}}
WIKI_API = "https://mtg.wiki/api.php"
UA = "mtgCreatures-build/1.0"

MODEL = "claude-haiku-5-5"
MAX_TOKENS = 4000  # adaptive thinking counts toward this
PRICE_IN, PRICE_OUT, PRICE_CACHED = 0.10 * 0.5, 0.50 * 0.5, 0.01 * 0.5  # $/Mtok, batch = 50%
BATCH_REQUESTS = 5000
LORE_CHARS = 600
TACTICS_WORDS = 30

SYSTEM = """You write flavor for a Magic: The Gathering themed D&D 5e bestiary. For one creature card you get its name, type line, colors, set, oracle text, flavor text, optional MTG Wiki background, and its stat-block traits/actions as "blocks". Each block has an id, a title, a template (prose with [[n]] placeholders) and "rewrite" (true/false).

Return JSON {"blocks": [{"id", "title", "text"}], "tactics": "..."} with one entry per block, same ids:
- title: a card-specific name for the block, 1 to 3 words, letters only (no digits, no punctuation, no trailing period), recognisable as the same ability (a bite stays a kind of bite). Use only names and words the card or its background supports; invent no proper nouns.
- text: when rewrite is true, the template rewritten in this card's voice: evocative but clear, table-usable rules prose. When rewrite is false, return an empty string.
- tactics: ONE sentence, at most 30 words, telling the DM how this creature fights (opening move, preferred target, when it retreats), drawn from the card's oracle text and background. No digits, no number words, no proper nouns.

Rules for text (an automatic validator rejects a block that breaks them; the original is then kept):
1. Every [[n]] placeholder appears exactly once, unchanged, in the same order. They stand for numbers, dice, DCs, distances, labels and spell lists: build sentences that read correctly for any value.
2. Never write a digit or a number word (one, two, once, twice, half, double, first, both ...).
3. Keep every rules term the same number of times: conditions, damage types, ability and skill names, sizes, and words like advantage, saving throw, attack, hit, damage, action, turn, extra, speed; also names of other blocks (bite, claw ...).
4. Keep logic words the same number of times: not, unless, only, instead, until, while, if, when, or, and, each, every, any, all, another, other, no, never, must, except, within, before, after, start, end, next. Prefer commas or a new sentence over an added "and".
5. Do not add, remove or change any mechanical effect, condition, trigger or duration. Keep HTML tags exactly as they are.
6. Call the creature only "this creature", "it" or "its"; never use its name or a capitalised proper noun. Plain ASCII punctuation, similar length as the template.
MTG Wiki background (creature or plane) is context only: paraphrase, never quote it, and use it only to inform tone, titles and tactics (it is CC BY-NC-SA text). It never changes mechanics.

Example. template: "%s"
text: "%s"
""" % (flavor.EXAMPLE_SRC, flavor.EXAMPLE_OUT)

SCHEMA = {
    "type": "object",
    "properties": {
        "blocks": {"type": "array", "items": {
            "type": "object",
            "properties": {"id": {"type": "string"}, "title": {"type": "string"}, "text": {"type": "string"}},
            "required": ["id", "title", "text"], "additionalProperties": False}},
        "tactics": {"type": "string"},
    },
    "required": ["blocks", "tactics"], "additionalProperties": False,
}

TITLE_RE = re.compile(r"[A-Za-z][A-Za-z'-]*(?: [A-Za-z][A-Za-z'-]*){0,2}")


def _load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- blocks, lore, hash

def blocks_of(rec):
    """-> [{id, title, template, values, rewrite}] for every <p> in Traits (T0..) and Actions (A0..)."""
    out = []
    for prefix, field in (("T", "Traits"), ("A", "Actions")):
        for i, (title, body) in enumerate(flavor.paragraphs(rec.get(field))):
            template, values = flavor.tokenize(body)
            out.append({"id": "%s%d" % (prefix, i), "title": title, "template": template, "values": values,
                        "rewrite": flavor.eligible(template)})
    return out


def lore_for(rec, pages=None, lore=None):
    """MTG Wiki intro for the card page, else its first subtype page ('' if none)."""
    # ponytail: title rule copied from main.wiki_titles (main.py is not import-safe).
    pages = _load(PAGES_FILE, {}) if pages is None else pages
    lore = _load(LORE_FILE, {}) if lore is None else lore
    name = rec.get("name", "").split(" // ")[0]
    subtypes = rec.get("type_line", "").partition(" — ")[2].split()
    title = pages.get(name) or (pages.get(subtypes[0]) if subtypes else None)
    return lore.get(title.split("#")[0], "") if title else ""


def plane_for(rec, planes=None, lore=None):
    """-> (plane name, plane intro) for the card's set ('' , '' if unknown)."""
    planes = _load(PLANES_FILE, {}) if planes is None else planes
    lore = _load(LORE_FILE, {}) if lore is None else lore
    p = planes.get(rec.get("set", ""))
    return (p["name"], lore.get(p["page"], "")) if p else ("", "")


def block_key(b):
    """Identity of one block: its id plus tokenized template. A cached block is valid while this still matches."""
    return hashlib.sha1(("%s\0%s" % (b["id"], b["template"])).encode("utf-8")).hexdigest()[:10]


_legacy = None


def _legacy_keys():
    global _legacy
    if _legacy is None:
        _legacy = _load(KEYS_FILE, {})
    return _legacy


def valid_blocks(oid, entry, blocks, h=None):
    """-> {block id: cached block} still valid for the card's current *blocks*.

    New entries carry `k` (block_key) per block. Legacy blocks: `src` must equal the template; title-only
    ones are vouched for by block_keys.json, or by a matching whole-card hash *h* (old cache semantics).
    """
    whole = h is not None and entry.get("h") == h
    cached = entry.get("blocks", {})

    def same_block(got, b):
        """Generic attack lines share a template ('Mace' and 'Unarmed Strike' alike), so the template alone
        cannot tell blocks apart: the cached title must belong to this block (source title, or a shared word)."""
        if "title" not in got or not re.search(r"\b(?:reach|range)\b[^.]*\btarget\b", b["template"]):
            return True  # prose traits have distinctive templates; only attack lines ("reach ... target") collide
        if got.get("t0"):
            return got["t0"] == b["title"]
        words = lambda t: set(re.findall(r"[a-z]+", re.sub(r"\(.*?\)", "", (t or "").lower()))) - {"of", "the", "and", "a"}
        return bool(words(got["title"]) & words(b["title"]))

    def fits(cid, got, b):
        key = block_key({"id": cid, "template": b["template"]})
        # Hashes and block_keys.json are built from templates, not titles: on attack lines they prove nothing.
        if not same_block(got, b):
            return False
        if "k" in got:
            return got["k"] == key
        if "src" in got:
            return got["src"] == b["template"]
        return cid == b["id"] and (whole or _legacy_keys().get(oid, {}).get(cid) == key)

    out, used = {}, set()
    for b in blocks:
        # Same position first; a block that only moved (an engine change inserted or dropped
        # a block before it) keeps its flavor from the old position.
        for cid in [b["id"]] + [c for c in cached if c != b["id"] and c[0] == b["id"][0]]:
            if cid not in used and cid in cached and fits(cid, cached[cid], b):
                out[b["id"]] = cached[cid]
                used.add(cid)
                break
    return out


def is_done(oid, entry, blocks, h=None):
    """No block lacks valid cached flavor and the card has tactics."""
    return bool(entry) and "tactics" in entry and len(valid_blocks(oid, entry, blocks, h)) == len(blocks)


_NOTES = None


def mech_notes(blocks):
    """'Mechanic (planes): how it shows there' for blocks that came from a set mechanic with a plane hint."""
    global _NOTES
    if _NOTES is None:
        _NOTES = {}
        for spec_entry in MECHANICS.values():
            spec = spec_entry[1]
            if len(spec_entry) > 2 and isinstance(spec, tuple):
                _NOTES[spec[0].rstrip(".")] = "%s (%s): %s" % (spec[0], spec_entry[2]["planes"], spec_entry[2]["flavor"])
    return [_NOTES[b["title"].rstrip(".")] for b in blocks if b["title"].rstrip(".") in _NOTES]


def fingerprint(rec, blocks, lore, plane=("", "")):
    keys = [rec.get("name", ""), rec.get("type_line", ""), rec.get("oracle_text", ""), rec.get("flavor_text", ""),
            [(b["id"], b["template"]) for b in blocks], lore, list(plane)]
    return hashlib.sha1(json.dumps(keys, ensure_ascii=False).encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- accept + apply

def accept(blocks, data, extra_terms=None):
    """Validate a parsed model answer -> (entry or None, [reject messages]). Blocks are judged one by one."""
    by_id = {b["id"]: b for b in blocks}
    entry, rejects = {"blocks": {}}, []
    items = data.get("blocks") if isinstance(data, dict) else None
    for item in items if isinstance(items, list) else []:
        b = by_id.get(item.get("id")) if isinstance(item, dict) else None
        if not b:
            rejects.append("unknown block %r" % (item,))
            continue
        got = {}
        title = str(item.get("title", "")).strip().rstrip(".")
        if TITLE_RE.fullmatch(title):
            got["title"] = title
        elif title:
            rejects.append("%s: bad title %r" % (b["id"], title))
        text = item.get("text")
        if b["rewrite"] and text:
            why = flavor.validate(b["template"], text, extra_terms)
            if not why and flavor.rehydrate(text, b["values"]) is None:
                why = ["values do not survive re-tokenizing"]
            if why:
                rejects.append("%s: %s" % (b["id"], "; ".join(why)))
            else:
                got.update(src=b["template"], out=text)
        if got:
            got["t0"] = b["title"]  # the source title: a cached title is reused only on the block it was written for
            entry["blocks"][b["id"]] = got
    for b in blocks:  # every block the model saw is now answered, whether or not anything of it was kept
        entry["blocks"].setdefault(b["id"], {})["k"] = block_key(b)
    tactics = data.get("tactics") if isinstance(data, dict) else None
    if isinstance(tactics, str) and tactics.strip():
        tactics = " ".join(tactics.split())
        if len(tactics.split()) > TACTICS_WORDS + 10 or re.search(r"\d|[<>\[\]]", tactics) \
                or flavor.NUMBER_WORD_RE.search(tactics):
            rejects.append("tactics: too long or contains numbers/markup")
        else:
            entry["tactics"] = tactics
    entry["tactics"] = entry.get("tactics", "")  # "" = answered, nothing usable: not a todo forever
    kept = any(len(v) > 1 for v in entry["blocks"].values()) or entry["tactics"]
    return (entry if kept else None), rejects


_cards = None


def _stutter(new: str, src: str) -> bool:
    """A word doubled by rehydration ('radius radius', 'feet feet') that the source does not have."""
    m = re.search(r"\b(\w+) \1\b", re.sub(r"<[^>]+>", " ", new), re.I)
    return bool(m) and not re.search(r"\b%s %s\b" % (m.group(1), m.group(1)), src, re.I)


def _rewrite_field(html, prefix, blocks):
    """Swap accepted titles/prose into one Traits/Actions string."""
    ms, out, pos, n = list(flavor._PIECE_RE.finditer(html)), [], 0, 0
    for m in ms:
        if m.group("h4") is not None:  # the h4 belongs to the next <p>
            span, got = "h4", blocks.get("%s%d" % (prefix, n))
            if got and got.get("title"):
                old = m.group("h4")
                new = got["title"] + ("." if old.rstrip().endswith(".") else "")
            else:
                continue
        else:
            span, got = "p", blocks.get("%s%d" % (prefix, n))
            n += 1
            if not (got and got.get("out")):
                continue
            new = flavor.rehydrate(got["out"], flavor.tokenize(m.group("p"))[1])
            if new is None or flavor.tokenize(m.group("p"))[0] != got["src"]:
                continue
            if _stutter(new, m.group("p")):  # "10-foot radius" + "radius": keep the procedural sentence
                continue
        out += [html[pos:m.start(span)], new]
        pos = m.end(span)
    return "".join(out) + html[pos:]


def _follow_renames(actions: str, old_titles) -> str:
    """Renamed attacks ('Bite' -> 'Venom Fang') are renamed inside the Multiattack text too ('two bite attacks')."""
    new_titles = re.findall(r"<h4>(.*?)</h4>", actions)
    bare = lambda t: re.sub(r"\s*\(.*?\)", "", t).rstrip(".").lower()
    pairs = [(bare(o), bare(n)) for o, n in zip(old_titles, new_titles) if bare(o) != bare(n) and not bare(o).startswith("multiattack")]
    if not pairs:
        return actions

    def fix(m):
        block = m.group(0)
        for old, new in pairs:
            block = re.sub(r"\b%s(s?)\b" % re.escape(old), lambda w: new + w.group(1), block)
        return block
    return re.sub(r"<property-block><h4>Multiattack.*?</property-block>", fix, actions, flags=re.S)


def apply_card(rec):
    """Build hook: apply cached titles/prose/tactics to a converted record. Never raises."""
    global _cards
    try:
        if _cards is None:
            _cards = (_load(CARDS_FILE, {}), _load(PAGES_FILE, {}), _load(LORE_FILE, {}), _load(PLANES_FILE, {}))
        cards, pages, lore, planes = _cards
        entry = cards.get(rec.get("oracle_id", ""))
        if not entry:
            return rec
        blocks = blocks_of(rec)
        good = valid_blocks(rec["oracle_id"], entry, blocks,
                            fingerprint(rec, blocks, lore_for(rec, pages, lore), plane_for(rec, planes, lore)))
        old_titles = re.findall(r"<h4>(.*?)</h4>", rec.get("Actions") or "")
        for prefix, field in (("T", "Traits"), ("A", "Actions")):
            if isinstance(rec.get(field), str):
                rec[field] = _rewrite_field(rec[field], prefix, good)
        rec["Actions"] = _follow_renames(rec.get("Actions") or "", old_titles)
        # Tactics describe the whole block; stale once any block changed under them.
        tactics = entry.get("tactics") if len(good) == len(blocks) else None
        if tactics:
            rec["tactics"] = tactics
        if isinstance(rec.get("sources"), dict):
            rec["sources"]["llm"] = [len(good), len(blocks), bool(tactics)]
    except Exception:
        pass
    return rec


# ---------------------------------------------------------------- requests

def build_requests(ids=None):
    """-> {oracle_id: {"rec", "blocks", "lore", "h"}} for built cards (shards + staged oracle text)."""
    shard_recs = {}
    for path in sorted(SHARDS.glob("*.json")):
        shard_recs.update(_load(path, {}))
    cards = {}
    if JSONL.exists():
        with open(JSONL, encoding="utf-8") as f:
            for line in f:
                c = json.loads(line)
                if c.get("oracle_id") in shard_recs and c["oracle_id"] not in cards:
                    cards[c["oracle_id"]] = {k: c.get(k, "") for k in ("oracle_text", "flavor_text", "set_name")}
    pages, lore, planes = _load(PAGES_FILE, {}), _load(LORE_FILE, {}), _load(PLANES_FILE, {})
    pre = _load(PREFLAVOR, {})  # shards carry applied card flavor; hash the text from before it
    for oid, fields in pre.items():
        if oid in cards:
            cards[oid].update(fields)
    reqs = {}
    for oid, r in sorted(shard_recs.items()):
        if ids and oid not in ids:
            continue
        rec = {**r, **cards.get(oid, {})}
        blocks = blocks_of(rec)
        if blocks:
            text, plane = lore_for(rec, pages, lore), plane_for(rec, planes, lore)
            reqs[oid] = {"rec": rec, "blocks": blocks, "lore": text, "plane": plane, "notes": mech_notes(blocks),
                         "h": fingerprint(rec, blocks, text, plane)}
    return reqs


def user_message(q):
    r = q["rec"]
    lines = ["Card: %s" % r["name"], "Type: %s" % r.get("type_line", ""), "Colors: %s" % "".join(r.get("colors") or []) or "colorless",
             "Set: %s" % (r.get("set_name") or r.get("set", "")), "Oracle text: %s" % r.get("oracle_text", ""),
             "Flavor text: %s" % r.get("flavor_text", "")]
    if q["lore"]:
        lines.append("MTG Wiki background (context only, paraphrase, never quote): %s" % q["lore"])
    if q["plane"][0]:
        lines.append("Plane: %s. MTG Wiki plane background (context only, paraphrase, never quote): %s"
                     % q["plane"])
    if q.get("notes"):
        lines.append("Plane mechanic notes: " + "; ".join(q["notes"]))
    lines.append("Blocks:\n" + json.dumps([{"id": b["id"], "title": b["title"], "template": b["template"],
                                            "rewrite": b["rewrite"]} for b in q["blocks"]], ensure_ascii=False))
    return "\n".join(lines)


def estimate(reqs):
    sys_tok = len(SYSTEM) / 3.5
    tin = sum(len(user_message(q)) / 3.5 for q in reqs.values())
    tout = sum(600 + 120 + sum(len(b["template"]) / 3.5 + 12 for b in q["blocks"]) for q in reqs.values())
    cost = tin * PRICE_IN / 1e6 + tout * PRICE_OUT / 1e6 + (len(reqs) * sys_tok * PRICE_CACHED) / 1e6
    return len(reqs), tin, tout, cost


def todo(ids=None, limit=None):
    cards = _load(CARDS_FILE, {})
    reqs = {o: q for o, q in build_requests(ids).items() if not is_done(o, cards.get(o), q["blocks"], q["h"])}
    return dict(list(reqs.items())[:limit]) if limit else reqs


def cmd_migrate(args):
    """One-time: vouch for legacy title-only blocks (no src, no k) of cards whose whole-card hash matches the
    CURRENT build, into block_keys.json. Run it on a build made BEFORE a dictionary change; deterministic."""
    cards, keys = _load(CARDS_FILE, {}), _load(KEYS_FILE, {})
    n = 0
    for oid, q in sorted(build_requests().items()):
        e = cards.get(oid)
        if not e or e.get("h") != q["h"]:
            continue
        for b in q["blocks"]:
            got = e["blocks"].get(b["id"])
            if got and "src" not in got and "k" not in got:
                keys.setdefault(oid, {})[b["id"]] = block_key(b)
                n += 1
    _save(KEYS_FILE, keys)
    print("block keys: %d new, %d cards in %s" % (n, len(keys), KEYS_FILE))
    return 0


def cmd_submit(args):
    reqs = todo(set(args.ids) if args.ids else None, args.limit)
    n, tin, tout, cost = estimate(reqs)
    print("cards to flavor: %d   ~input %.0fk tok   ~output %.0fk tok (incl. thinking)   est. cost $%.2f (batch pricing, %s)"
          % (n, tin / 1e3, tout / 1e3, cost, MODEL))
    if not args.yes or not n:
        print("dry run; pass --yes to submit" if n else "nothing to do")
        return 0
    import anthropic
    from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
    from anthropic.types.messages.batch_create_params import Request

    client = anthropic.Anthropic()
    system = [{"type": "text", "text": SYSTEM, "cache_control": {"type": "ephemeral"}}]
    log = _load(BATCHES_FILE, {"batches": []})
    items = list(reqs.items())
    for i in range(0, len(items), BATCH_REQUESTS):
        chunk = items[i:i + BATCH_REQUESTS]
        batch = client.messages.batches.create(requests=[
            Request(custom_id=oid, params=MessageCreateParamsNonStreaming(
                model=MODEL, max_tokens=MAX_TOKENS, system=system,
                messages=[{"role": "user", "content": user_message(q)}],
                output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}}))
            for oid, q in chunk])
        log["batches"].append({"id": batch.id, "h": {oid: q["h"] for oid, q in chunk}, "collected": False})
        _save(BATCHES_FILE, log)
        print("submitted batch %s (%d requests)" % (batch.id, len(chunk)))
    return 0


def cmd_collect(args):
    log = _load(BATCHES_FILE, {"batches": []})
    pending = [b for b in log["batches"] if not b["collected"]]
    if not pending:
        print("no pending batches")
        return 0
    import anthropic

    client = anthropic.Anthropic()
    cards, reqs = _load(CARDS_FILE, {}), None
    ok = bad = 0
    for b in pending:
        info = client.messages.batches.retrieve(b["id"])
        if info.processing_status != "ended":
            print("batch %s still %s" % (b["id"], info.processing_status))
            continue
        reqs = reqs or build_requests()
        for res in client.messages.batches.results(b["id"]):  # any order: key by custom_id
            oid, r = res.custom_id, res.result
            q = reqs.get(oid)
            if r.type != "succeeded":
                print("REJECT %s: %s" % (oid, r.type))
                bad += 1
            elif r.message.stop_reason in ("refusal", "max_tokens"):
                print("REJECT %s: stop_reason %s" % (oid, r.message.stop_reason))
                bad += 1
            elif not q or q["h"] != b["h"].get(oid):
                print("SKIP %s: card changed since submit" % oid)
            else:
                try:
                    data = json.loads(next(c.text for c in r.message.content if c.type == "text"))
                except (StopIteration, ValueError):
                    print("REJECT %s: no JSON" % oid)
                    bad += 1
                    continue
                entry, rejects = accept(q["blocks"], data)
                for m in rejects:
                    print("REJECT %s %s" % (oid, m))
                bad += len(rejects)
                if entry:
                    cards[oid] = {**entry, "h": q["h"]}
                    ok += 1
        b["collected"] = True
        _save(CARDS_FILE, cards)
        _save(BATCHES_FILE, log)
    print("cards accepted: %d   rejected blocks/results: %d   cache size: %d" % (ok, bad, len(cards)))
    return 0


# ---------------------------------------------------------------- offline (Claude Code subagents)

AGENT_DIR = ROOT / "data" / "flavor" / "card_batches"
AGENT_OUT = ROOT / "data" / "flavor" / "card_out"


def cmd_extract(args):
    """Write todo cards as batch files for subagents: data/flavor/card_batches/batch_NNN.json.
    A subagent writes data/flavor/card_out/batch_NNN.json = {oracle_id: {"blocks": [...], "tactics": "..."}}."""
    reqs = todo(set(args.ids) if args.ids else None, args.limit)
    AGENT_DIR.mkdir(parents=True, exist_ok=True)
    for p in AGENT_DIR.glob("batch_*.json"):
        p.unlink()
    items = list(reqs.items())
    for n, i in enumerate(range(0, len(items), args.batch_size), 1):
        _save(AGENT_DIR / ("batch_%03d.json" % n), {
            "instructions": SYSTEM + "\nOutput: one JSON object mapping each card id to its result object.",
            "cards": {oid: {"h": q["h"], "prompt": user_message(q)} for oid, q in items[i:i + args.batch_size]}})
    print("cards: %d   batches: %d in %s" % (len(items), len(list(AGENT_DIR.glob("batch_*.json"))), AGENT_DIR))
    return 0


def cmd_merge(args):
    """Validate subagent output files into the cards cache (same checks as collect)."""
    cards, reqs = _load(CARDS_FILE, {}), build_requests()
    ok = bad = 0
    for out in sorted(AGENT_OUT.glob("batch_*.json")):
        src = _load(AGENT_DIR / out.name, {}).get("cards", {})
        results = _load(out, None)
        if not isinstance(results, dict):
            print("REJECT %s: not a JSON object" % out.name)
            continue
        for oid, data in results.items():
            q = reqs.get(oid)
            if not q or oid not in src or q["h"] != src[oid]["h"]:
                print("SKIP %s: unknown or changed card" % oid)
                continue
            if not isinstance(data, dict) or not isinstance(data.get("blocks"), list):
                print("REJECT %s: bad shape" % oid)
                bad += 1
                continue
            entry, rejects = accept(q["blocks"], data)
            for m in rejects:
                print("REJECT %s %s" % (oid, m))
            bad += len(rejects)
            if entry:
                cards[oid] = {**entry, "h": q["h"]}
                ok += 1
    _save(CARDS_FILE, cards)
    print("cards accepted: %d   rejected blocks: %d   cache size: %d" % (ok, bad, len(cards)))
    return 0


LOCAL_URL = "http://127.0.0.1:8080/v1/chat/completions"  # llama.cpp llama-server


def cmd_local(args):
    """Flavor todo cards with a local OpenAI-compatible server (llama.cpp); saves every 25 cards."""
    reqs = todo(None, args.limit)
    cards = _load(CARDS_FILE, {})
    ok = bad = 0
    for n, (oid, q) in enumerate(reqs.items(), 1):
        body = {"model": "local", "temperature": 0.7, "max_tokens": 3000,
                "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user_message(q)}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "flavor", "schema": SCHEMA}},
                "chat_template_kwargs": {"enable_thinking": False}}
        req = urllib.request.Request(args.url, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                data = json.loads(json.load(r)["choices"][0]["message"]["content"])
        except Exception as exc:  # server hiccup or invalid JSON: skip the card, it stays todo
            print("FAIL %s: %s" % (oid, exc))
            continue
        entry, rejects = accept(q["blocks"], data)
        bad += len(rejects)
        if entry:
            cards[oid] = {**entry, "h": q["h"], "by": "local"}
            ok += 1
        if n % 25 == 0 or n == len(reqs):
            _save(CARDS_FILE, cards)
            print("local: %d/%d cards, accepted %d, rejected blocks %d" % (n, len(reqs), ok, bad), flush=True)
    return 0


# ---------------------------------------------------------------- lore

def _clean_lore(text):
    text = re.sub(r"\s+", " ", re.sub(r"\[\d+\]", "", text or "")).strip()
    if len(text) <= LORE_CHARS:
        return text
    cut = text[:LORE_CHARS]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return cut[:end + 1] if end > LORE_CHARS // 2 else cut.rsplit(" ", 1)[0] + "..."


def fetch_lore(titles):
    """One API call for up to 20 titles -> {title: trimmed plain-text intro}."""
    body = urllib.parse.urlencode({"action": "query", "prop": "extracts", "exintro": 1, "explaintext": 1,
                                   "exlimit": "max", "redirects": 1, "format": "json",
                                   "titles": "|".join(titles)}).encode()
    req = urllib.request.Request(WIKI_API, data=body, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        q = json.load(r)["query"]
    ren = {n["from"]: n["to"] for k in ("normalized", "redirects") for n in q.get(k, [])}
    got = {p["title"]: _clean_lore(p.get("extract")) for p in q.get("pages", {}).values()}
    return {t: got.get(ren.get(ren.get(t, t), ren.get(t, t)), "") for t in titles}


def cmd_lore(args):
    lore = _load(LORE_FILE, {})
    pages = _load(PAGES_FILE, {})
    wanted = args.titles or sorted({v.split("#")[0] for v in pages.values() if v})
    wanted = [t for t in wanted if t not in lore]
    if args.limit:
        wanted = wanted[:args.limit]
    for i in range(0, len(wanted), 20):
        if i:
            time.sleep(1.1)
        try:
            lore.update(fetch_lore(wanted[i:i + 20]))
        except Exception as exc:
            print("lore stopped: %s" % exc)
            _save(LORE_FILE, lore)
            return 1
        _save(LORE_FILE, lore)
    print("lore: %d fetched, %d titles cached, %d non-empty" % (len(wanted), len(lore), sum(1 for v in lore.values() if v)))
    return 0


# ---------------------------------------------------------------- planes

_PLANE_RE = re.compile(r"^\s*\|\s*(?:plane|world|setting)\s*=[ \t]*(.*)$", re.M | re.I)  # an empty field must not take the next line
_LINK_RE = re.compile(r"\[\[([^\]|#]+)[^\]|]*(?:\|([^\]]*))?\]\]")


def parse_plane(wikitext):
    """Infobox set plane/world/setting field -> {"name", "page"} of its first plane, or None."""
    if "Infobox set" not in (wikitext or ""):
        return None
    m = _PLANE_RE.search(wikitext)
    if not m:
        return None
    raw = re.sub(r"<ref[^>]*?(?:/>|>.*?</ref>)|<!--.*?-->", "", m.group(1), flags=re.S)
    link = _LINK_RE.search(raw)
    if link:
        page, name = link.group(1).strip(), (link.group(2) or link.group(1)).strip()
    else:
        page = name = re.split(r"<br|,|;", re.sub(r"<[^>]+>|'{2,}", "", raw))[0].strip()
    return {"name": name, "page": page} if name and name.lower() not in ("n/a", "none", "unknown", "multiversal") else None


def fetch_wikitext(titles):
    """One API call for up to 50 titles -> {title: wikitext or None}, following redirects."""
    body = urllib.parse.urlencode({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                                   "redirects": 1, "format": "json", "titles": "|".join(titles)}).encode()
    req = urllib.request.Request(WIKI_API, data=body, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        q = json.load(r)["query"]
    ren = {n["from"]: n["to"] for k in ("normalized", "redirects") for n in q.get(k, [])}
    got = {}
    for p in q.get("pages", {}).values():
        revs = p.get("revisions")
        got[p["title"]] = revs[0]["slots"]["main"].get("*") if revs else None
    return {t: got.get(ren.get(ren.get(t, t), ren.get(t, t))) for t in titles}


def staged_sets():
    sets = {}
    with open(JSONL, encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            sets.setdefault(c["set"], c.get("set_name") or "")
    return sets


def cmd_planes(args):
    planes, lore = _load(PLANES_FILE, {}), _load(LORE_FILE, {})
    sets = staged_sets()
    todo_sets = sorted(c for c in (args.sets or sets) if c not in planes and sets.get(c))
    if args.limit:
        todo_sets = todo_sets[:args.limit]
    calls = 0
    try:
        for suffix in ("", " (set)"):  # a bare name may be the plane page; the set page then has "(set)"
            open_sets = [c for c in todo_sets if c not in planes]
            for i in range(0, len(open_sets), 50):
                chunk = open_sets[i:i + 50]
                titles = sorted({sets[c] + suffix for c in chunk})
                if calls:
                    time.sleep(1.1)
                calls += 1
                texts = fetch_wikitext(titles)
                for c in chunk:
                    text = texts.get(sets[c] + suffix)
                    if text and "Infobox set" in text:
                        planes[c] = parse_plane(text)
        for c in todo_sets:
            planes.setdefault(c, None)  # not found, or no plane field
    except Exception as exc:
        print("planes stopped: %s" % exc)
        _save(PLANES_FILE, {k: v for k, v in planes.items() if v or k not in todo_sets})
        return 1
    _save(PLANES_FILE, planes)
    pages = sorted({planes[c]["page"] for c in todo_sets if planes.get(c)} - set(lore))
    for i in range(0, len(pages), 20):
        time.sleep(1.1)
        lore.update(fetch_lore(pages[i:i + 20]))
        _save(LORE_FILE, lore)
    hit = [c for c in todo_sets if planes.get(c)]
    print("planes: %d/%d sets resolved a plane; %d plane intros fetched" % (len(hit), len(todo_sets), len(pages)))
    for c in todo_sets:
        print("  %-5s %-45s %s" % (c, sets[c], (planes.get(c) or {}).get("name")))
    return 0


# ---------------------------------------------------------------- check

def self_test():
    global _cards
    rec = {"oracle_id": "oid", "name": "Test Wolf", "type_line": "Creature — Wolf", "oracle_text": "Haste", "flavor_text": "",
           "Traits": "<property-block><h4>Keen Smell.</h4><p>The creature has advantage on Wisdom (Perception) checks "
                     "that rely on smell and it knows where its prey hides.</p></property-block>",
           "Actions": "<property-block><h4>Bite.</h4><p><i>Melee Weapon Attack:</i> +4 to hit, reach 5 ft., one target. "
                      "<i>Hit:</i> 7 (2d6) piercing damage.</p></property-block>"}
    blocks = blocks_of(rec)
    assert [b["id"] for b in blocks] == ["T0", "A0"] and blocks[0]["rewrite"] and not blocks[1]["rewrite"], blocks
    good = ("Nothing hides from this creature: it has advantage on Wisdom (Perception) checks that rely on smell and "
            "it knows where its prey hides.")
    terms = {"Bite"}
    entry, rej = accept(blocks, {"blocks": [{"id": "T0", "title": "Hound Nose", "text": good},
                                            {"id": "A0", "title": "Rending Fangs", "text": ""}],
                                 "tactics": "Hunts the weakest straggler and fades into the trees when hurt."}, terms)
    assert not rej and entry["blocks"]["T0"]["out"] == good and entry["tactics"], (entry, rej)
    # a bad block (dropped placeholder / dropped term / bad title) is rejected, the rest kept
    bad_text = good.replace("and it knows", "knows")
    entry, rej = accept(blocks, {"blocks": [{"id": "T0", "title": "Hound 2", "text": bad_text},
                                            {"id": "A0", "title": "Rending Fangs", "text": ""}], "tactics": "Bites 3 times."}, terms)
    assert len(rej) == 3 and entry["blocks"]["T0"] == {"k": block_key(blocks[0])} and entry["blocks"]["A0"]["title"] \
        and not entry["tactics"], (entry, rej)
    flavor_blocks = blocks_of({"Actions": rec["Actions"].replace("7 (2d6) piercing damage.", "7 (2d6) piercing damage "
                               "and the target is knocked prone unless it is large or larger in size.")})
    a = flavor_blocks[0]
    assert accept([{**a, "rewrite": True}], {"blocks": [{"id": "A0", "title": "Fangs", "text": a["template"].replace("[[3]]", "")}],
                                             "tactics": ""}, terms)[1], "dropped placeholder accepted"
    # apply: full round trip with a fresh fingerprint, then stale/tampered caches are ignored
    lore = {}
    entry, _ = accept(blocks, {"blocks": [{"id": "T0", "title": "Hound Nose", "text": good},
                                          {"id": "A0", "title": "Rending Fangs", "text": ""}], "tactics": "Hunts the weakest straggler."}, terms)
    entry["h"] = fingerprint(rec, blocks, "")
    saved = _cards
    try:
        _cards = ({"oid": entry}, {}, lore, {})
        got = apply_card(dict(rec))
        assert "<h4>Hound Nose.</h4><p>%s</p>" % good in got["Traits"] and "<h4>Rending Fangs.</h4>" in got["Actions"], got
        assert got["tactics"] and "+4 to hit" in got["Actions"] and got["Actions"].count("<p>") == 1, got
        # per block: a changed template drops only that block's flavor; the rest of the card keeps it
        moved = {**rec, "Traits": rec["Traits"].replace("smell", "scent")}
        part = apply_card(dict(moved))
        assert "Hound Nose" not in part["Traits"] and "<h4>Rending Fangs.</h4>" in part["Actions"], part
        assert "tactics" not in part, "tactics written for the old block must not be shown"
        assert is_done("oid", entry, blocks, "x") and not is_done("oid", entry, blocks_of(moved), "x"), "is_done"
        assert not is_done("oid", {k: v for k, v in entry.items() if k != "tactics"}, blocks, "x"), "no tactics must be todo"
        # legacy entries (no k): src guards prose blocks, title-only blocks need the whole-card hash or a block_keys.json entry
        legacy = {"blocks": {"T0": {"title": "Hound Nose", "src": blocks[0]["template"], "out": good}, "A0": {"title": "Rending Bite"}},
                  "tactics": "t", "h": "stale"}
        assert set(valid_blocks("oid", legacy, blocks, "now")) == {"T0"}, "legacy title-only block kept without proof"
        assert set(valid_blocks("oid", {**legacy, "h": "now"}, blocks, "now")) == {"T0", "A0"}
        global _legacy
        _legacy = {"oid": {"A0": block_key(blocks[1])}}
        assert set(valid_blocks("oid", legacy, blocks, "now")) == {"T0", "A0"}, "block_keys.json ignored"
        changed = blocks_of({**rec, "Actions": rec["Actions"].replace("piercing damage.", "piercing damage and the target is knocked prone.")})
        assert set(valid_blocks("oid", legacy, changed, "now")) == {"T0"}
        _legacy = {}
        assert mech_notes([{"title": "Heroic Resolve"}, {"title": "Bite"}]) == [
            "Heroic Resolve (Theros, Bloomburrow): a mortal hero emboldened by the gods' favor"]
        assert "Plane mechanic notes: Heroic Resolve" in user_message(
            {"rec": rec, "lore": "", "plane": ("", ""), "blocks": blocks, "notes": mech_notes([{"title": "Heroic Resolve"}])})
        assert fingerprint(rec, blocks, "lore") != entry["h"], "lore not in cache key"
        assert fingerprint(rec, blocks, "", ("Theros", "x")) != entry["h"], "plane not in cache key"
        assert plane_for({"set": "ths"}, {"ths": {"name": "Theros", "page": "Theros (plane)"}}, {"Theros (plane)": "t"}) == ("Theros", "t")
        assert plane_for({"set": "zzz"}, {"zzz": None}, {}) == ("", "")
        box = "{{Infobox set\n  |release = x\n  |plane = [[Theros (plane)|Theros]]<ref>r</ref>\n  |keywords = a\n}}"
        assert parse_plane(box) == {"name": "Theros", "page": "Theros (plane)"}, parse_plane(box)
        assert parse_plane("{{Infobox set\n|world = Dominaria, Mirrodin\n}}")["name"] == "Dominaria"
        assert parse_plane("{{Infobox set\n|design = x\n}}") is None and parse_plane("no box |plane = x") is None
        assert apply_card({**rec, "oracle_id": "other"}) == {**rec, "oracle_id": "other"}
    finally:
        _cards = saved
    assert _clean_lore("A. " * 400).endswith(".") and len(_clean_lore("word " * 400)) <= LORE_CHARS + 3
    assert len(SYSTEM) > 1000 and json.dumps(SCHEMA)


def cmd_check(args):
    self_test()
    print("self-test ok")
    cards = _load(CARDS_FILE, {})
    bad = 0
    for oid, e in sorted(cards.items()):
        for bid, b in e.get("blocks", {}).items():
            why = []
            if "out" in b:
                why = flavor.validate(b["src"], b["out"])
            if "title" in b and not TITLE_RE.fullmatch(b["title"]):
                why.append("bad title")
            if why:
                bad += 1
                print("INVALID %s %s: %s" % (oid, bid, "; ".join(why)))
    print("cards cache: %d entries, %d invalid blocks" % (len(cards), bad))
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lore")
    p.add_argument("--limit", type=int)
    p.add_argument("--titles", nargs="*")
    p.set_defaults(fn=cmd_lore)
    p = sub.add_parser("planes")
    p.add_argument("--limit", type=int)
    p.add_argument("--sets", nargs="*")
    p.set_defaults(fn=cmd_planes)
    p = sub.add_parser("submit")
    p.add_argument("--limit", type=int)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--yes", action="store_true")
    p.set_defaults(fn=cmd_submit)
    sub.add_parser("collect").set_defaults(fn=cmd_collect)
    sub.add_parser("migrate", help="one-time: write block_keys.json for legacy title-only blocks").set_defaults(fn=cmd_migrate)
    p = sub.add_parser("extract", help="write batch files for Claude Code subagents")
    p.add_argument("--limit", type=int)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--batch-size", type=int, default=20)
    p.set_defaults(fn=cmd_extract)
    sub.add_parser("merge", help="validate subagent output into the cache").set_defaults(fn=cmd_merge)
    p = sub.add_parser("local", help="flavor todo cards with a local llama.cpp server")
    p.add_argument("--limit", type=int)
    p.add_argument("--url", default=LOCAL_URL)
    p.set_defaults(fn=cmd_local)
    sub.add_parser("check").set_defaults(fn=cmd_check)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
