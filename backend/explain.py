"""Show where a card's stat block comes from: matched bases, and the source of every block.

    python backend/explain.py "Gonti, Night Minister" "Ulamog, the Ceaseless Hunger"
"""
import re
import sys

import main
from abilities import BLOCK_RE
from creature_converter import CardConverter, MonsterProcessor


def explain(names):
    want = {n.lower() for n in names}
    cards = [c for c in main.read_staged() if c["name"].lower() in want
             or c["name"].split(" // ")[0].lower() in want]
    base = MonsterProcessor().process_monsters(main.load_base_creatures())
    conv = CardConverter(base)
    out = conv.convert_cards(cards)
    for card in cards:
        rec = out.get(card["oracle_id"]) or out.get(card["name"])
        primary, named = conv._extract_creature_types(card)
        origin = {}
        for t in primary + named:
            for f in ("Traits", "Actions"):
                for title in BLOCK_RE.findall(base[t].get(f, "")):
                    origin.setdefault(title.lower(), "base:" + t)
        for line, title, score, status in conv.audit.get(card["name"], {}).get("lines", []):
            if status == "kept":
                origin[title.lower() + "."] = "card: %s (%.2f)" % (line[:60], score)
        origin.update(conv.sources.get(card["name"], {}))
        print("=" * 70)
        print(card["name"], "|", card.get("type_line"), "| MV", card.get("cmc"), card.get("power"), "/", card.get("toughness"))
        print("oracle:", (card.get("oracle_text") or "").replace("\n", " / ")[:300])
        print("types: primary", primary, "name", named, "| meta", rec["meta"], "|", rec["Challenge"])
        for f in ("Traits", "Actions"):
            for title in BLOCK_RE.findall(rec[f]):
                print("  %-7s %-34s <- %s" % (f[:6], title, origin.get(title.lower(), "keyword/color/default")))


if __name__ == "__main__":
    explain(sys.argv[1:])
