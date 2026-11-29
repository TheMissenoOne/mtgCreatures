"""Import Open Game License monsters (Tome of Beasts, Tome of Horrors) from a bestiary checkout.

    git clone --depth 1 https://github.com/Dr-Eigenvalue/bestiary /path/to/bestiary
    python backend/import_ogl.py /path/to/bestiary   # -> data/source/monsters_ogl.json

Only OGL-tagged sources are read; Wizards of the Coast books outside the SRD are skipped.
"""
import json
import re
import sys
from pathlib import Path

OGL_TAGS = {"tome-of-beasts": "Tome of Beasts (Kobold Press, OGL 1.0a)",
            }  # Tome of Horrors left out: its Section 15 notice is not verified
OUT = Path(__file__).resolve().parent.parent / "data" / "source" / "monsters_ogl.json"


def blocks(md: str) -> str:
    out = []
    for para in re.split(r"\n\s*\n", md.strip()):
        para = re.sub(r"\s+", " ", para).strip()
        m = re.match(r"\*\*\*(.+?)\.?\*\*\*\s*(.*)", para)
        if m:
            text = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", m.group(2))
            text = re.sub(r"(\d+d\d+)\s*([+-])\s*(\d+)", r"\1 \2 \3", text)
            out.append("<property-block><h4>%s.</h4><p>%s</p></property-block>" % (m.group(1).strip(), text))
        elif out and para:  # continuation paragraph
            out[-1] = out[-1].replace("</p></property-block>", "</p><p>%s</p></property-block>" % para)
    return "".join(out)


def convert(path: Path):
    text = path.read_text(encoding="utf-8", errors="ignore")
    _, front, body = text.split("---", 2)
    f = lambda k: (re.search(r"^%s:\s*\"?([^\"\n]*)" % k, front, re.M) or [None, ""])[1].strip()
    tags = f("tags")
    source = next((v for k, v in OGL_TAGS.items() if k in tags), None)
    if not source or not f("challenge") or int(re.match(r"\d+", f("challenge")).group() or 0) > 30:
        return None
    sections = re.split(r"^###\s*", body, flags=re.M)
    actions = next((s.split("\n", 1)[1] for s in sections[1:] if s.lower().startswith("actions")), "")
    score = lambda k: f(k).split(" ")[0]
    return {"name": f("name"), "meta": "%s, %s" % (f("size"), f("alignment")), "Armor Class": f("armor_class"),
            "Hit Points": re.sub(r"^(\d+)\s*\(", r"\1 (", f("hit_points")), "Speed": f("speed"), "STR": score("str"), "DEX": score("dex"),
            "CON": score("con"), "INT": score("int"), "WIS": score("wis"), "CHA": score("cha"),
            "Senses": f("senses"), "Languages": f("languages"), "Challenge": f("challenge"),
            "Damage Immunities": f("damage_immunities"), "Damage Resistances": f("damage_resistances"),
            "Condition Immunities": f("condition_immunities"),
            "Traits": blocks(sections[0]), "Actions": blocks(actions), "source": source}


if __name__ == "__main__":
    recs = [r for r in (convert(p) for p in sorted(Path(sys.argv[1], "_creatures").glob("*.md"))) if r]
    OUT.write_text(json.dumps(recs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(recs), "OGL monsters ->", OUT)
