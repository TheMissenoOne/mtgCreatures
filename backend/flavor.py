"""Offline flavor layer: rewrite trait/action PROSE without touching game balance.

Every mechanical token (numbers, dice, DCs, labels, spell lists) is frozen into
[[n]] placeholders before a rewriting agent sees the text, and every rewrite is
validated against its source template before it enters data/flavor/cache.json.
At build time apply() swaps in cached prose with the creature's own numbers.
No LLM and no network here.

    python backend/flavor.py extract [--batch-size 30]
    python backend/flavor.py merge
    python backend/flavor.py check
"""

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [ROOT / "data" / "source" / "monsters_srd.json"]
FLAVOR_DIR = ROOT / "data" / "flavor"
CACHE_FILE = FLAVOR_DIR / "cache.json"
BATCH_DIR = FLAVOR_DIR / "batches"
OUT_DIR = FLAVOR_DIR / "out"
FIELDS = ("Traits", "Actions")
MIN_FREE_WORDS = 8

# ---------------------------------------------------------------------------
# Tokenizer
# ---------------------------------------------------------------------------

_UNIT = (r"(?:foot|feet|ft\.?|mile|minute|hour|day|round|pound|percent|level|lb\.?|inch|inche|yard"
         r"|month|year|week|turn|time|gp|sp|cp|HP|AC|%)")
_SHAPE = r"(?:radius|cone|line|cube|sphere|cylinder|square|long|wide|tall|high|thick|deep|diameter)"
_NUM = r"\d+(?:,\d{3})*(?:\.\d+)?"
_NUMBER_WORDS = (
    r"(?<![A-Za-z])(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve"
    r"|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty"
    r"|sixty|seventy|eighty|ninety|hundred|thousand|once|twice|thrice|half|halve[sd]?|doubles?"
    r"|doubled|triples?|tripled|quarter|both|pair|dozen|first|second|third|fourth|fifth|sixth"
    r"|seventh|eighth|ninth|tenth)(?![A-Za-z])"
)
NUMBER_WORD_RE = re.compile(_NUMBER_WORDS, re.I)

TOKEN_RE = re.compile(
    "|".join(
        [
            # 0) spell lists, frozen whole (must win over everything inside them)
            r"(?:(?<=prepared:)|(?<=spells:)|(?<=components:)).+",
            r"(?:(?<=\(at will\):)|(?<=at will:)|(?<=slots\):)|(?<=slot\):)|(?<=/day:)|(?<=/day each:))"
            r"(?:(?!<br\s*/?>|</li>|\n).)+",
            # 1) emphasis spans and plain-text attack labels
            r"<(?P<t>i|em|strong)>.*?</(?P=t)>",
            r"(?:Melee or Ranged|Melee|Ranged) (?:Weapon|Spell) Attack:|\bHit:|\bHit or Miss:",
            # 2) recharge / usage limits
            r"\(?Recharges? \d(?:\s?[–-]\s?\d)?\)?",
            r"\(?Recharges after a (?:Short or Long|Short|Long) Rest\)?",
            r"\(?\d+/(?:Day|Turn|Rest)(?: each)?\)?",
            # 4a) any parenthetical that mentions a DC (formulas, "same DC")
            r"\([^()<]*\bDC\b[^()<]*\)",
            # 3) dice, optional printed average and modifiers
            r"\d+ \(\d+d\d+(?: ?[+\-−×x] ?\d+)*\)",
            r"\d+d\d+(?: ?[+\-−×] ?\d+)*",
            # 4b) DCs, with "+ words" formula tails
            r"\bDC ?=? ?\d+(?: \+ [^)+.,;:<]+)*",
            # 5) signed bonuses
            r"[+\-−]\d+(?: to hit)?",
            # 6) numbers with ordinal / range / unit / shape
            _NUM + r"(?:st|nd|rd|th)?(?:\s?[/–-]\s?" + _NUM + r"(?:st|nd|rd|th)?)?"
            r"(?:[- ]" + _UNIT + r"s?(?![A-Za-z]))?(?:[- ]" + _SHAPE + r"(?![A-Za-z]))?"
            r"(?: \(\d+ slots?\))?",
            # 7) number words
            _NUMBER_WORDS,
        ]
    ),
    re.I | re.S,
)
PLACEHOLDER_RE = re.compile(r"\[\[(\d+)\]\]")
TAG_RE = re.compile(r"<[^>]+>")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]*")


def tokenize(text):
    """-> (template with [[n]] placeholders, list of the frozen substrings)."""
    values = []

    def freeze(m):
        values.append(m.group(0))
        return "[[%d]]" % (len(values) - 1)

    return TOKEN_RE.sub(freeze, text), values


def detokenize(template, values):
    return PLACEHOLDER_RE.sub(lambda m: values[int(m.group(1))], template)


def free_text(template):
    """Template with placeholders and tags blanked out."""
    return TAG_RE.sub(" ", PLACEHOLDER_RE.sub(" ", template))


def free_words(template):
    return len(WORD_RE.findall(free_text(template)))


def key_of(template):
    return hashlib.sha1(template.encode("utf-8")).hexdigest()[:12]


# ---------------------------------------------------------------------------
# Corpus
# ---------------------------------------------------------------------------

_PIECE_RE = re.compile(r"<h4>(?P<h4>.*?)</h4>|<p>(?P<p>.*?)</p>", re.S)
_LEAD_TITLE_RE = re.compile(r"\s*(?:<(?:em|i)>\s*)?<strong>\s*([^<]+)")


def paragraphs(html):
    """Yield (title, body) for each <p> body; title is the nearest heading (context only)."""
    title = ""
    for m in _PIECE_RE.finditer(html or ""):
        if m.group("h4") is not None:
            title = TAG_RE.sub("", m.group("h4")).strip()
            continue
        body = m.group("p")
        lead = _LEAD_TITLE_RE.match(body)  # monsters.json style: <em><strong>Title.</strong></em>
        yield (lead.group(1).strip() if lead else title), body


def _trait_htmls():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    # ponytail: same rule as the build (monsters.json first, then SRD entries with new names),
    # copied rather than imported because main.py is not import-safe. Keep the two in step.
    raw, seen = [], set()
    for path in SOURCES:
        for m in json.loads(path.read_text(encoding="utf-8")) if path.exists() else []:
            if isinstance(m, dict) and m.get("name") not in seen:
                seen.add(m.get("name"))
                raw.append(m)
    monsters = []  # processed prose only: that is what reaches the output
    try:
        import logging

        logging.disable(logging.CRITICAL)
        from creature_converter import MonsterProcessor

        monsters += list(MonsterProcessor().process_monsters(raw).values())
    except Exception as exc:  # the converter is being rewritten; raw data still works
        print("warning: MonsterProcessor unavailable (%s); using raw monsters only" % exc, file=sys.stderr)
        monsters = list(raw)
    finally:
        logging.disable(logging.NOTSET)
    for m in monsters:
        for field in FIELDS:
            if isinstance(m.get(field), str):
                yield m[field]
    import config

    for table in (config.KEYWORDS, config.COLOR_TRAITS):
        for html in table.values():
            if isinstance(html, str):
                yield html


_corpus = None


def corpus():
    """-> {"templates": {id: {"src", "title", "values"}}, "titles": set}. Built once."""
    global _corpus
    if _corpus is None:
        templates, titles = {}, set()
        for html in _trait_htmls():
            for title, body in paragraphs(html):
                if title:
                    titles.add(title)
                template, values = tokenize(body)
                assert detokenize(template, values) == body, "round trip failed: %r" % body
                templates.setdefault(key_of(template), {"src": template, "title": title, "values": values})
        _corpus = {"templates": templates, "titles": titles}
    return _corpus


def eligible(template):
    return free_words(template) >= MIN_FREE_WORDS


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

_DAMAGE = "acid bludgeoning cold fire force lightning necrotic piercing poison psychic radiant slashing thunder"
_CONDITIONS = ("blinded charmed deafened frightened grappled incapacitated invisible paralyzed petrified "
               "poisoned prone restrained stunned unconscious exhaustion")
_ABILITIES = "Strength Dexterity Constitution Intelligence Wisdom Charisma"
_SKILLS = ("Acrobatics|Animal Handling|Arcana|Athletics|Deception|History|Insight|Intimidation|Investigation|"
           "Medicine|Nature|Perception|Performance|Persuasion|Religion|Sleight of Hand|Stealth|Survival")
_SIZES = "Tiny Small Medium Large Huge Gargantuan"
_RULES = ("advantage|disadvantage|saving throw|save|attack roll|damage roll|ability check|check|hit point|"
          "temporary hit point|action|bonus action|reaction|legendary action|opportunity attack|resistance|"
          "resistant|immunity|immunities|immune|vulnerable|vulnerability|vulnerabilities|concentration|"
          "proficiency|proficiency bonus|proficient|initiative|speed|critical hit|difficult terrain|"
          "short rest|long rest|magical|nonmagical|damage|attack|spell|hit|miss|turn|round|"
          "maximum|minimum|extra|additional|rounded down|rounded up|success|failure|succeed|fail|"
          "ally|allies|allied|enemy|enemies|hostile|willing|melee|ranged|weapon")
_LOGIC = ("not|cannot|can't|unless|only|instead|until|while|if|when|whenever|or|and|each|every|any|all|"
          "another|other than|other|no|never|always|must|except|within|against|"
          "before|after|start|end|next")
BASE_TERMS = [t for group in (_DAMAGE, _CONDITIONS, _ABILITIES, _SIZES) for t in group.split()]
BASE_TERMS += [t for group in (_SKILLS, _RULES, _LOGIC) for t in group.split("|")]


def _title_terms(titles):
    terms = set()
    for title in titles:
        t = re.sub(r"\([^)]*\)?", "", title).strip(" .:")
        if len(t) >= 3 and not re.search(r"\d", t):
            terms.add(t)
    return terms


_lexicon_cache = {}


def lexicon_re(extra_terms):
    """One alternation, longest term first, so 'bonus action' wins over 'action'."""
    key = frozenset(extra_terms)
    if key not in _lexicon_cache:
        terms = {t.lower().replace("’", "'") for t in BASE_TERMS} | {t.lower().replace("’", "'") for t in key}
        alt = "|".join(re.escape(t) for t in sorted(terms, key=lambda t: (-len(t), t)))
        _lexicon_cache[key] = re.compile(r"(?<![A-Za-z])(?:%s)(?:e?s)?(?![A-Za-z])|n't(?![A-Za-z])" % alt, re.I)
    return _lexicon_cache[key]


def term_counts(template, extra_terms):
    text = free_text(template).replace("’", "'")
    return Counter(re.sub(r"\s+", " ", m.group(0).lower()) for m in lexicon_re(extra_terms).finditer(text))


_CAP_WORD_RE = re.compile(r"[A-Z][A-Za-z'’-]*")


def validate(src, out, extra_terms=None):
    """-> list of reasons the rewrite is rejected; empty means accepted.

    extra_terms: additional frozen vocabulary; defaults to every heading in the corpus.
    """
    if not isinstance(out, str):
        return ["output is not a string"]
    if extra_terms is None:
        extra_terms = _title_terms(corpus()["titles"])
    reasons = []
    rep = re.search(r"\b(\w+) \1\b", out, re.I)
    if rep and not re.search(r"\b%s %s\b" % (rep.group(1), rep.group(1)), src, re.I):
        reasons.append("repeated word: %r" % rep.group(0))
    if re.search(r"\bA (?:One|Two|Three)\b", out):
        reasons.append("garbled article")

    n = len(PLACEHOLDER_RE.findall(src))
    if PLACEHOLDER_RE.findall(out) != [str(i) for i in range(n)]:
        reasons.append("placeholders differ: expected [[0]]..[[%d]] once each, in order" % (n - 1))
    if "[[" in PLACEHOLDER_RE.sub("", out) or "]]" in PLACEHOLDER_RE.sub("", out):
        reasons.append("malformed placeholder")

    free = free_text(out)
    if re.search(r"\d", free):
        reasons.append("digit outside placeholders")
    word = NUMBER_WORD_RE.search(free)
    if word:
        reasons.append("number word outside placeholders: %r" % word.group(0))

    if Counter(TAG_RE.findall(src)) != Counter(TAG_RE.findall(out)):
        reasons.append("HTML tags differ")
    elif "<" in TAG_RE.sub("", out) or ">" in TAG_RE.sub("", out):
        reasons.append("stray angle bracket")

    a, b = term_counts(src, extra_terms), term_counts(out, extra_terms)
    if a != b:
        diff = ["%s %d->%d" % (t, a[t], b[t]) for t in sorted(set(a) | set(b)) if a[t] != b[t]]
        reasons.append("rules terms changed: " + ", ".join(diff[:8]))

    if not 0.6 * len(src) <= len(out) <= 1.6 * len(src):
        reasons.append("length %d outside 0.6x-1.6x of source %d" % (len(out), len(src)))

    bad = sorted({c for c in out if not (" " <= c <= "~" or c == "\n") and c not in src})
    if bad:
        reasons.append("characters not in source: %r" % "".join(bad))

    # ponytail: proper-name guard = no capitalised word mid-sentence that the source lacks.
    # A new name used as the first word of a sentence slips through; add a word list if it happens.
    src_words = {w.lower() for w in WORD_RE.findall(free_text(src))}
    for m in _CAP_WORD_RE.finditer(free):
        before = free[: m.start()].rstrip()
        starts_sentence = not before or before[-1] in ".!?:"
        if not starts_sentence and m.group(0).lower() not in src_words:
            reasons.append("new capitalised word (proper name?): %r" % m.group(0))
            break
    return reasons


# ---------------------------------------------------------------------------
# Cache + apply
# ---------------------------------------------------------------------------

_cache = None


def load_cache():
    global _cache
    if _cache is None:
        try:
            _cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _cache = {}
    return _cache


def save_cache(cache):
    FLAVOR_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, sort_keys=True, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def rehydrate(out_template, values):
    """Cached prose with this creature's values, or None if the values would not survive intact."""
    try:
        text = detokenize(out_template, values)
        return text if tokenize(text)[1] == values else None
    except Exception:
        return None


_P_RE = re.compile(r"(<p>)(.*?)(</p>)", re.S)


def _flavor_p(m):
    try:
        template, values = tokenize(m.group(2))
        entry = load_cache().get(key_of(template))
        if not entry or entry.get("src") != template:
            return m.group(0)
        text = rehydrate(entry["out"], values)
        if text is not None:  # a word doubled by rehydration ('10-foot radius radius'): keep the source
            rep = re.search(r"\b(\w+) \1\b", re.sub(r"<[^>]+>", " ", text), re.I)
            if rep and not re.search(r"\b%s %s\b" % (rep.group(1), rep.group(1)), m.group(2), re.I):
                text = None
        return m.group(0) if text is None else m.group(1) + text + m.group(3)
    except Exception:
        return m.group(0)


def apply(record):
    """Swap cached flavor prose into record['Traits'] / record['Actions']. Never raises."""
    if not load_cache() or not isinstance(record, dict):
        return record
    for field in FIELDS:
        if isinstance(record.get(field), str):
            record[field] = _P_RE.sub(_flavor_p, record[field])
    return record


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

EXAMPLE_SRC = ("The creature has advantage on Wisdom (Perception) checks that rely on smell. If it moves at least [[0]] "
               "straight toward a target and then hits it with a bite attack on the same turn, the target takes an "
               "extra [[1]] piercing damage.")
EXAMPLE_OUT = ("Blood on the wind is enough: this creature has advantage on Wisdom (Perception) checks that rely on "
               "smell. If it surges at least [[0]] straight toward a target and then hits it with a bite attack on the "
               "same turn, its jaws tear deep, dealing an extra [[1]] piercing damage.")

INSTRUCTIONS = """You are rewriting D&D 5e monster trait and action descriptions for a Magic: The Gathering themed bestiary.
Make the wording vivid and atmospheric, but it must remain precise, usable rules text that plays exactly the same at the table. Only the prose changes; the mechanics are frozen.

Each item has an "id", a "title" (the name of the trait or action: context only, never output it) and a "text" to rewrite. An automatic validator rejects any rewrite that breaks one of these rules:

1. Placeholders. [[0]], [[1]], [[2]] ... stand for numbers, dice, DCs, distances, durations, counts and fixed labels (such as "Melee Weapon Attack:", "Hit:", or a spell name). Every placeholder must appear exactly once, unchanged, in the same order as in the source, with the same spacing around it. Do not guess what a placeholder contains; build the sentence around it so that it still reads correctly for any value (a placeholder may be "one" or "three", "10 feet" or "60-foot cone").
2. No numbers of your own. Never write a digit and never write a number word (one, two, once, twice, half, halved, double, first, second, both, pair, dozen, quarter ...).
3. Rules terms stay, the same number of times each. That covers conditions (blinded, charmed, frightened, grappled, poisoned, prone, restrained, stunned ...), damage types (fire, necrotic, piercing ...), ability and skill names (Strength, Wisdom, Perception, Stealth ...), sizes (Tiny to Gargantuan), and these words: advantage, disadvantage, saving throw, save, attack roll, damage roll, ability check, check, hit points, temporary hit points, damage, attack, hit, miss, action, bonus action, reaction, turn, round, speed, initiative, resistance, immunity, immune, vulnerable, concentration, proficiency, proficient, magical, nonmagical, spell, extra, additional, maximum, minimum, success, failure, succeed, fail, ally, allied, enemy, hostile, willing, melee, ranged, weapon, short rest, long rest, critical hit, difficult terrain, opportunity attack. Singular stays singular and plural stays plural ("check" and "checks" are counted separately). Names of other traits and actions mentioned in the text (bite, claw, tail, web ...) also stay exactly as often as written.
4. Logic and timing words stay, the same number of times each: not, cannot, can't (and every other n't contraction), unless, only, instead, until, while, if, when, whenever, or, and, each, every, any, all, another, other, no, never, always, must, except, within, against, before, after, start, end, next. Do not add one and do not drop one. This is the rule rewrites fail most often: count your "and", "or", "all", "no" and "end" before you finish, and prefer a comma, a semicolon, a colon or a new sentence over an added "and".
5. Keep every condition and restriction: who is affected, when it triggers, how often, how long it lasts, what ends it, what happens on a success and on a failure. Do not add, remove, strengthen or weaken any mechanical effect, and do not reorder cause and consequence.
6. HTML tags (<i>, <br>, <li> ...) stay exactly as they are, the same tags the same number of times.
7. Refer to the monster only as "this creature", "it" or "its". Never give it a name, a species or a title, even if the source does (rewrite "the dragon" as "this creature"), and do not introduce capitalised proper nouns.
8. Keep roughly the same length (between about two thirds and one and a half times the source). Plain ASCII punctuation only: straight quotes, "-" as the only dash, no ellipsis character.

Worked example
source:  "%s"
rewrite: "%s"
(Same placeholders in the same order; advantage, Wisdom, Perception, checks, hits, bite, attack, turn, extra, piercing and damage each appear exactly as often as before; still one "if" and one "and"; the second "the target" became implicit, which is fine because "target" is not a counted word; no digits or number words.)

Output: write a single JSON object that maps every id to its rewritten text, for example {"3f2a9c0d1e4b": "rewritten text", "a81b22c07f1d": "rewritten text"}, to the output path you were given (if none was given, the "output" field of this file, relative to the repository root). Write valid JSON and nothing else: no commentary, no markdown fences, no extra keys, and no titles in the values.""" % (EXAMPLE_SRC, EXAMPLE_OUT)


def cmd_extract(args):
    templates = corpus()["templates"]
    cache = load_cache()
    todo = [(k, t) for k, t in templates.items() if eligible(t["src"]) and k not in cache]
    todo.sort(key=lambda kt: (kt[1]["title"].lower(), kt[0]))
    BATCH_DIR.mkdir(parents=True, exist_ok=True)
    for old in BATCH_DIR.glob("batch_*.json"):
        old.unlink()
    n_batches = 0
    for i in range(0, len(todo), args.batch_size):
        n_batches += 1
        name = "batch_%03d.json" % n_batches
        batch = {
            "instructions": INSTRUCTIONS,
            "output": "data/flavor/out/" + name,
            "items": [{"id": k, "title": t["title"], "text": t["src"]} for k, t in todo[i : i + args.batch_size]],
        }
        (BATCH_DIR / name).write_text(json.dumps(batch, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    n_eligible = sum(eligible(t["src"]) for t in templates.values())
    print("unique templates:      %d" % len(templates))
    print("skipped (too short):   %d" % (len(templates) - n_eligible))
    print("eligible:              %d" % n_eligible)
    print("already cached:        %d" % (n_eligible - len(todo)))
    print("to rewrite:            %d" % len(todo))
    print("batches written:       %d (size %d) in %s" % (n_batches, args.batch_size, BATCH_DIR.relative_to(ROOT)))
    return 0


def cmd_merge(args):
    templates = corpus()["templates"]
    cache = dict(load_cache())
    accepted, rejects = 0, {}
    for path in sorted(OUT_DIR.glob("batch_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            assert isinstance(data, dict), "top level is not an object"
        except Exception as exc:
            print("REJECT %s: unreadable (%s)" % (path.name, exc))
            continue
        for key, out in data.items():
            if key not in templates:
                reasons = ["unknown id (template no longer in the corpus)"]
            elif not eligible(templates[key]["src"]):
                reasons = ["template is too short to be rewritten"]
            else:
                reasons = validate(templates[key]["src"], out)
                if not reasons and rehydrate(out, templates[key]["values"]) is None:
                    reasons = ["values do not survive re-tokenizing (text glued to a placeholder?)"]
            if reasons:
                rejects[key] = reasons
                print("REJECT %s %s: %s" % (path.name, key, "; ".join(reasons)))
            else:
                rejects.pop(key, None)
                cache[key] = {"src": templates[key]["src"], "out": out}
                accepted += 1
    save_cache(cache)
    global _cache
    _cache = cache
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "rejects.json").write_text(json.dumps(rejects, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    print("accepted: %d   rejected: %d   cache size: %d" % (accepted, len(rejects), len(cache)))
    return 0


def self_test():
    global _cache
    terms = {"Bite"}
    src, values = tokenize(
        "The target must succeed on a DC 13 Constitution saving throw or take 7 (2d6) poison damage "
        "and be poisoned for 1 minute. It does not have advantage on this save if hit by the bite."
    )
    assert values == ["DC 13", "7 (2d6)", "1 minute"], values
    good = ("Venom floods the wound: the target must succeed on a [[0]] Constitution saving throw or take [[1]] "
            "poison damage and be poisoned for [[2]]. It does not have advantage on this save if hit by the bite.")
    assert validate(src, good, terms) == [], validate(src, good, terms)
    bad = {
        "placeholder order": good.replace("[[0]]", "[[9]]").replace("[[1]]", "[[0]]").replace("[[9]]", "[[1]]"),
        "placeholder dropped": good.replace(" for [[2]]", ""),
        "digit added": good.replace("the wound", "the wound 3 times"),
        "number word added": good.replace("the wound", "the wound twice"),
        "advantage -> disadvantage": good.replace("advantage", "disadvantage"),
        "'not' removed": good.replace("does not have", "has"),
        "damage type changed": good.replace("poison damage", "acid damage"),
        "tag added": good.replace("Venom", "<i>Venom</i>"),
        "proper name": good.replace("the target must", "the target of Rakdos must"),
        "too long": good + " " + good,
        "non-ascii": good.replace("wound:", "wound—"),
        "action name dropped": good.replace("by the bite", "by it"),
    }
    assert validate(EXAMPLE_SRC, EXAMPLE_OUT, terms) == [], validate(EXAMPLE_SRC, EXAMPLE_OUT, terms)
    for name, text in bad.items():
        assert validate(src, text, terms), "self-test: %s was accepted" % name

    body = "The target takes 9 (2d8) fire damage and is knocked prone unless it is huge or larger in size."
    tpl, vals = tokenize(body)
    out = "Flame hammers the target for [[0]] fire damage and it is knocked prone unless it is huge or larger in size."
    html = "<property-block><h4>Burn.</h4><p>%s</p></property-block><p>stray" % body
    saved, key = _cache, key_of(tpl)
    try:
        _cache = {}
        assert apply({"Traits": html})["Traits"] == html, "apply is not a no-op on an empty cache"
        _cache = {key: {"src": tpl, "out": out}}
        got = apply({"Traits": html, "Actions": None, "x": 1})
        assert got["Traits"] == html.replace(body, detokenize(out, vals)), got
        for tampered in (out + " It also takes 5 damage.", out.replace("[[0]]", "[[3]]"), out.replace("[[0]]", "")):
            _cache = {key: {"src": tpl, "out": tampered}}
            assert apply({"Traits": html})["Traits"] == html, "tampered cache entry was applied: %r" % tampered
        _cache = {key: {"src": tpl + "x", "out": out}}
        assert apply({"Traits": html})["Traits"] == html, "entry with a mismatched src was applied"
        assert apply({"Traits": "<p><p></i>[[7]]</p>"})["Traits"] == "<p><p></i>[[7]]</p>"
    finally:
        _cache = saved
    return 2 + len(bad) + 6


def cmd_check(args):
    print("self-test: %d assertions ok" % self_test())
    templates = corpus()["templates"]  # asserts tokenize/detokenize round trip for every paragraph
    print("round trip: ok for %d unique templates" % len(templates))
    elig = {k for k, t in templates.items() if eligible(t["src"])}
    stray = [k for k in templates if re.search(r"\d", free_text(templates[k]["src"]))]
    stray_elig = [k for k in stray if k in elig]
    print("templates with a digit outside placeholders: %d (eligible: %d)" % (len(stray), len(stray_elig)))
    for k in stray_elig[:10]:
        print("  %s %s" % (k, templates[k]["src"][:160]))

    cache = load_cache()
    invalid, orphans = 0, 0
    for key, entry in sorted(cache.items()):
        reasons = []
        if not isinstance(entry, dict) or not isinstance(entry.get("src"), str) or not isinstance(entry.get("out"), str):
            reasons = ["malformed entry"]
        else:
            if key_of(entry["src"]) != key:
                reasons.append("hash does not match src")
            reasons += validate(entry["src"], entry["out"])
            n = len(PLACEHOLDER_RE.findall(entry["src"]))
            if rehydrate(entry["out"], ["<i>v%d</i>" % i for i in range(n)]) is None:
                reasons.append("round trip with dummy values failed")
            if key in templates:
                if rehydrate(entry["out"], templates[key]["values"]) is None:
                    reasons.append("round trip with corpus values failed")
            else:
                orphans += 1
        if reasons:
            invalid += 1
            print("INVALID %s: %s" % (key, "; ".join(reasons)))
    covered = len(elig & set(cache))
    print("cache entries: %d   invalid: %d   orphans: %d" % (len(cache), invalid, orphans))
    print("coverage: %d / %d eligible templates (%.1f%%)" % (covered, len(elig), 100.0 * covered / max(1, len(elig))))
    return 1 if invalid or stray_elig else 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("extract", help="write batches of uncached templates")
    p.add_argument("--batch-size", type=int, default=30)
    p.set_defaults(fn=cmd_extract)
    sub.add_parser("merge", help="validate rewritten batches into the cache").set_defaults(fn=cmd_merge)
    sub.add_parser("check", help="self-test and validate the cache").set_defaults(fn=cmd_check)
    args = parser.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
