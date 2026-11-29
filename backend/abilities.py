"""Ability retrieval: oracle-text lines -> D&D stat-block ability blocks, plus attribute nudges.

The library is every KEYWORDS / COLOR_TRAITS block and every Traits/Actions block of the
processed base monsters. Each card oracle line retrieves its nearest block; the converter
spends the card's trait budget on the candidates (nothing here touches CR).
"""

import re
from typing import Any, Dict, List

import numpy as np

from config import COLOR_TRAIT_BALANCE, COLOR_TRAITS, KEYWORD_BALANCE, KEYWORDS, MECHANICS
from embeddings import embed

BLOCK_RE = re.compile(r"<property-block><h4>(.*?)</h4>.*?</property-block>", re.S)

# Cosine a line needs to retrieve a block. Read from `main.py --all --report-matches`: hits
# at or above this were the right mechanic (damage, flight, regeneration, pack tactics);
# 0.05 below, lines drifted to generic blocks (Keen Senses, Multiattack) on shared verbs.
ABILITY_THRESHOLD = 0.80
# Cosine a line needs to hit a curated MECHANICS example (MTG text vs MTG text). Tuned on the
# labelled lines of tests/test_output.py and sampled `--report-matches`: 0.90 is mostly right (0.80-0.88 was ~15% right), below
# that lines drift to a neighbouring mechanic on shared words (tap, counter, graveyard).
MECH_THRESHOLD = 0.90
# Cap on the attribute nudge either direction, and how many z-score points (a line's cosine to
# a descriptor, against that descriptor's spread over every oracle line of the run) make one step.
NUDGE_MAX = 2
NUDGE_Z = 1.0

DESCRIPTORS = {
    "STR": "brute strength: crushes, smashes, tramples, overpowers with heavy blows and sheer size",
    "DEX": "agility and speed: nimble, quick, flying, evasive, striking first, darting out of reach",
    "CON": "toughness and endurance: hardy, resilient, regenerates, indestructible, shrugs off damage",
    "INT": "arcane intellect: spells, knowledge, cunning plans, drawing cards, countering magic, scheming",
    "WIS": "perception and instinct: senses, awareness, scrying, nature, divine insight, foresight",
    "CHA": "presence and command: leads, inspires, intimidates, charms, commands allies and fear",
}
_ATTRS = list(DESCRIPTORS)

_TAG = re.compile(r"<[^>]+>")
_PAREN = re.compile(r"\([^)]*\)")
_MANA = re.compile(r"\{[^}]*\}")


def mtg_norm(line: str) -> str:
    """Rules-text shape: {T} -> 'tap,', mana symbols -> {M}, numbers and X -> N."""
    line = line.replace("{T}", "tap,")
    return " ".join(re.sub(r"\b(\d+|X)\b", "N", _MANA.sub("{M}", line)).split())


def _plain(html: str) -> str:
    return " ".join(_PAREN.sub(" ", _TAG.sub(" ", html)).split())


def _entry(html: str, cost: float, field: str, source: str, base_cr: str = None) -> Dict[str, Any]:
    title = BLOCK_RE.match(html).group(1).rstrip(".")
    return {"title": title, "html": html, "cost": cost, "field": field, "source": source,
            "base_cr": base_cr, "text": re.sub(r"\d+", "N", re.sub(r"\b[Tt]he creature\b", "this creature", _plain(html)))}


def build_library(base_creatures: Dict[str, Any]) -> List[Dict[str, Any]]:
    from stats_calculator import get_cr_from_challenge  # late: stats_calculator needs config only

    lib = [_entry(KEYWORDS[k], KEYWORD_BALANCE[k]["cost"], "Traits", "keyword") for k in KEYWORDS]
    lib += [_entry(COLOR_TRAITS[k], COLOR_TRAIT_BALANCE[k]["cost"], "Traits", "color") for k in COLOR_TRAITS]
    known = {e["title"].lower(): e["cost"] for e in lib}
    seen = {e["text"] for e in lib}
    for name in sorted(base_creatures):
        base = base_creatures[name]
        cr = get_cr_from_challenge(base["Challenge"])
        for field in ("Traits", "Actions"):
            for m in BLOCK_RE.finditer(base.get(field, "")):
                e = _entry(m.group(0), 0, field, "base", cr)
                e["monster"] = name
                # Multiattack only names other actions, so it would match any damage line.
                if e["text"] in seen or e["title"].startswith("Multiattack"):
                    continue
                seen.add(e["text"])
                # ponytail: no balance data for monster blocks. A title that is also a keyword
                # reuses its cost; otherwise 1, +1 when it forces a saving throw. Tune by hand.
                e["cost"] = known.get(e["title"].lower(), 1 + ("saving throw" in e["text"]))
                lib.append(e)
    return lib


def mechanic_entries() -> tuple:
    """(entries, example texts, owner entry index per example) from config.MECHANICS."""
    entries, texts, owner = [], [], []
    for key, (examples, spec, *_) in MECHANICS.items():
        if spec is None:
            e = {"title": key, "html": "", "cost": 0, "field": "", "source": "skip", "base_cr": None, "text": ""}
        elif isinstance(spec, str):
            e = _entry(KEYWORDS[spec], KEYWORD_BALANCE[spec]["cost"], "Traits", "mech")
        else:
            title, body, field, cost = spec
            e = _entry(f"<property-block><h4>{title}.</h4><p>{body}</p></property-block>", cost, field, "mech")
        entries.append(e)
        for ex in examples.split(" | "):
            texts.append(mtg_norm(ex))
            owner.append(len(entries) - 1)
    return entries, texts, np.array(owner)


def mechanic_keywords() -> Dict[str, int]:
    """{Scryfall keyword: position in the mechanic_entries() list} from the `kw` meta of MECHANICS."""
    return {kw: i for i, (examples, spec, *meta) in enumerate(MECHANICS.values()) for kw in (meta[0]["kw"] if meta else [])}


def ability_lines(card: Dict[str, Any]) -> List[str]:
    """Oracle lines with the card's own name and reminder text removed."""
    name = card.get("name", "")
    short = name.split(",")[0]
    lines = []
    for line in (card.get("oracle_text") or "").split("\n"):
        for n in sorted({name, short}, key=len, reverse=True):
            if n:
                line = line.replace(n, "this creature")
        line = " ".join(_PAREN.sub(" ", line).split())
        if len(line) >= 8 and line not in lines:
            lines.append(line)
    return lines


class AbilityIndex:
    def __init__(self, base_creatures: Dict[str, Any]):
        self.lib = build_library(base_creatures)
        self.lib_vecs = embed([f"{e['title']}. {e['text']}" for e in self.lib])
        # Curated entries sit after the base library; lib_vecs (the fallback) covers only the base part.
        entries, texts, self.mech_owner = mechanic_entries()
        self.mech_base = len(self.lib)
        self.kw_index = {kw: self.mech_base + i for kw, i in mechanic_keywords().items()}
        self.lib += entries
        self.mech_vecs = embed(texts)
        self.desc_vecs = embed(list(DESCRIPTORS.values()))
        self._vecs: Dict[str, np.ndarray] = {}
        self._stats = None  # per-descriptor (mean, std) of line cosines

    def prepare(self, cards: List[Dict[str, Any]]) -> None:
        """Embed every oracle line of *cards* in one batch."""
        todo = sorted({v for c in cards for l in ability_lines(c) for v in (l, mtg_norm(l))} - set(self._vecs))
        for line, vec in zip(todo, embed(todo)):
            self._vecs[line] = vec
        # ponytail: stats come from the lines of the current run; a tiny run gets no nudges.
        if len(self._vecs) >= 200:
            sims = np.stack(list(self._vecs.values())) @ self.desc_vecs.T
            self._stats = (sims.mean(axis=0), sims.std(axis=0) + 1e-6)

    def retrieve(self, card: Dict[str, Any]) -> List[tuple]:
        """[(line, library index, cosine)] best per library block, cosine desc, >= threshold.

        Curated MECHANICS first (own threshold; a skip entry consumes the line), the base
        monster library only as fallback.
        """
        best: Dict[int, tuple] = {}
        for kw in card.get("keywords") or []:  # exact Scryfall keyword of a set mechanic: certain
            if kw in self.kw_index:
                best[self.kw_index[kw]] = (kw, self.kw_index[kw], 1.0)
        for line in ability_lines(card):
            i, score = self.mechanic(line)
            if score >= MECH_THRESHOLD:
                if self.lib[i]["source"] == "skip":
                    continue
            else:
                i, score = self.nearest(line)
                if score < ABILITY_THRESHOLD:
                    continue
            if score > best.get(i, ("", 0, 0.0))[2]:
                best[i] = (line, i, score)
        return sorted(best.values(), key=lambda h: (-h[2], h[1]))

    def mechanic(self, line: str) -> tuple:
        """(library index, cosine) of the closest curated MECHANICS example."""
        sims = self.mech_vecs @ self._vec(mtg_norm(line))
        j = int(np.argmax(sims))
        return self.mech_base + int(self.mech_owner[j]), float(sims[j])

    def nearest(self, line: str) -> tuple:
        """(library index, cosine) of the block closest to *line*, threshold or not."""
        sims = self.lib_vecs @ self._vec(line)
        i = int(np.argmax(sims))
        return i, float(sims[i])

    def nudges(self, card: Dict[str, Any]) -> Dict[str, int]:
        """Per-attribute step in [-NUDGE_MAX, NUDGE_MAX]: which descriptors the card's lines sit closest to."""
        lines = ability_lines(card)
        if not lines or self._stats is None:
            return {}
        mean, std = self._stats
        z = np.max((np.stack([self._vec(l) for l in lines]) @ self.desc_vecs.T - mean) / std, axis=0)
        steps = np.clip(np.round((z - z.mean()) / NUDGE_Z), -NUDGE_MAX, NUDGE_MAX)
        return {a: int(v) for a, v in zip(_ATTRS, steps)}

    def _vec(self, line: str) -> np.ndarray:
        if line not in self._vecs:
            self._vecs[line] = embed([line])[0]
        return self._vecs[line]
