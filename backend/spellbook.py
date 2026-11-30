"""Dynamic spell selection: each caster prepares SRD spells that fit the card, not a fixed class list.

Pool: SRD 5.1 spells of the role's class, up to the highest level the CR allows. Ranking:
  card text   effects in the oracle text (items.SPELL_FAMILIES: counter -> Counterspell, burn -> Fire Bolt...),
              even off the class list: it is the card's own magic
  favoured    the role's signature list (type_map ROLES "spells"/"cantrips")
  damage      a damage spell of the colour identity's damage type on the card's plane
  themes      colour / plane / affinity theme words in the spell's description
Equal ranks are split by a hash of card and spell name, so two Wizards rarely share a whole list.
"""
import json
import re
import zlib
from pathlib import Path
from typing import Dict, Iterable, List

import items

_SRC = Path(__file__).resolve().parent.parent / "data" / "source" / "spells_srd_raw.json"
SPELLS = {s["name"].lower(): s for s in json.loads(_SRC.read_text(encoding="utf-8"))} if _SRC.exists() else {}
PER_LEVEL = {0: 3, 1: 3, 2: 2, 3: 2, 4: 2, 5: 2, 6: 1, 7: 1, 8: 1, 9: 1}


def _classes(s: dict) -> set:
    return {c["name"].lower() for c in s.get("classes", [])}


def _damage(s: dict) -> set:
    return {d["damage_type"]["index"] for d in s.get("damage", []) if isinstance(d, dict) and d.get("damage_type")} \
        if isinstance(s.get("damage"), list) else ({s["damage"]["damage_type"]["index"]}
                                                    if (s.get("damage") or {}).get("damage_type") else set())


def card_spells(oracle: str, colours: Iterable[str], top: int) -> List[str]:
    """SRD spells the card's own effects point to, one per effect sentence, at most level *top*."""
    out = []
    for sentence in re.split(r"(?<=[.\n])\s*", re.sub(r"\([^)]*\)", "", oracle or "")):
        hit = items.classify(sentence)
        if not hit or hit[0] == "tokens":
            continue
        family, cands, mag = hit
        pool = cands.get(next((c for c in colours if c in cands), "*")) or cands.get("*") or []
        pool = [n.lower() for n in pool if n.lower() in SPELLS and SPELLS[n.lower()]["level"] <= top]
        if pool:
            out.append(pool[min(len(pool) - 1, mag)])
    return list(dict.fromkeys(out))


def select(caster: str, favoured: Dict, cantrips: Iterable[str], oracle: str, colours: Iterable[str],
           dtype: str, themes: Iterable[str], top: int, seed: str) -> Dict[int, List[str]]:
    """{level: [spell names, lower case]} for levels 0..top."""
    colours, themes = list(colours or []), {t.lower() for t in themes or ()}
    fav = {n.lower() for lvl in favoured.values() for n in lvl} | {n.lower() for n in cantrips or ()}
    own = card_spells(oracle, colours, top)
    pool = {n: s for n, s in SPELLS.items() if caster in _classes(s) and s["level"] <= top} if caster else {}
    for n in own:
        pool.setdefault(n, SPELLS[n])

    def rank(n: str):
        s = pool[n]
        desc = " ".join(s.get("desc", [])).lower()
        score = 6 * (n in own) + 3 * (n in fav) + 2 * (dtype in _damage(s)) \
            + min(2, sum(1 for t in themes if re.search(r"\b%s" % re.escape(t), desc)))
        return (-score, zlib.crc32(("%s|%s" % (seed, n)).encode()))

    out = {}
    for lvl in range(0, top + 1):
        names = sorted((n for n, s in pool.items() if s["level"] == lvl), key=rank)
        if names:
            out[lvl] = names[:PER_LEVEL[lvl]]
    return out


if __name__ == "__main__":
    assert "counterspell" in card_spells("Counter target spell.", ["U"], 3)
    book = select("wizard", {1: ["charm person"]}, ["message"], "Counter target spell.", ["U"], "cold", ["mind"], 3, "x")
    assert "counterspell" in book[3] and "charm person" in book[1] and book[0], book
    assert all(SPELLS[n]["level"] == lvl for lvl, ns in book.items() for n in ns)
    other = select("wizard", {}, [], "", ["U"], "cold", [], 3, "y")
    assert other != select("wizard", {}, [], "", ["U"], "cold", [], 3, "z")  # different cards, different books
    print("spellbook ok")
