"""Instants/sorceries -> SRD spells, Equipment -> SRD items (see docs/spells.md, docs/equipment.md).

    python backend/items.py          # writes site/data/spells.json and site/data/items.json

Nothing is written from scratch: a card becomes the SRD spell or item with the same name, else the SRD
spell/item that does what the card does (effect family + scope + colour), with the card's own numbers only
choosing between candidates. Cards whose effect matches no family are left out (quality over quantity).
"""

import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "source"
BULK = ROOT / "data" / "cache" / "oracle-cards.jsonl.gz"
OUT = ROOT / "site" / "data"
SPELL_SETS = None  # every set (was Ravnica only); a set of codes here limits the spells again

norm = lambda n: re.sub(r"[^a-z ]", "", (n or "").lower().replace("’", "'")).strip()

# ---------------------------------------------------------------- spells

# (family, oracle regex, {colour or "*": [SRD candidates, weakest first]}) -- first matching family wins.
SPELL_FAMILIES = [
    ("counter", r"\bcounter target\b", {"*": ["Counterspell"]}),
    ("silence", r"can't cast spells", {"*": ["Silence"]}),
    ("extra turn", r"extra turn|end the turn", {"*": ["Time Stop"]}),
    ("wish", r"outside the game", {"*": ["Wish"]}),
    ("revive this turn", r"creature cards? [^.]*put there from the battlefield this turn", {"*": ["Revivify"]}),
    ("reanimate", r"(?:return|put) [^.]*creature cards? [^.]*graveyard [^.]*(?:to|onto) the battlefield",
     {"B": ["Animate Dead", "Create Undead"], "*": ["Resurrection"]}),
    ("raise to hand", r"return [^.]*creature cards? [^.]*graveyard[^.]*to (?:your|its owner's) hand", {"*": ["Raise Dead"]}),
    ("rebuke", r"deals damage to (?:you|the player who cast)", {"*": ["Hellish Rebuke"]}),
    ("polymorph", r"destroy target creature.*?reveals? [^.]*creature card|becomes an? (?:\d+/\d+ )?\w+ (?:artifact )?creature with base",
     {"*": ["Polymorph"]}),
    ("drain", r"deals? \d+ damage[^.]*(?:and|\.)[^.]*you gain|loses? \d+ life and you gain", {"*": ["Vampiric Touch"]}),
    ("damage divided", r"damage divided", {"R": ["Magic Missile", "Scorching Ray", "Chain Lightning", "Meteor Swarm"],
                                           "*": ["Magic Missile", "Scorching Ray", "Chain Lightning", "Meteor Swarm"]}),
    ("damage each", r"deals? (?:\d+|x) damage to each (?:creature|opponent|other creature)",
     {"R": ["Burning Hands", "Thunderwave", "Fireball", "Delayed Blast Fireball"], "U": ["Ice Storm", "Cone of Cold"],
      "W": ["Flame Strike", "Sunbeam"], "B": ["Circle of Death"], "G": ["Insect Plague"], "*": ["Thunderwave", "Fireball"]}),
    ("damage single", r"deals? (?:\d+|x) damage to (?:any target|target)",
     {"R": ["Fire Bolt", "Scorching Ray", "Lightning Bolt", "Disintegrate"], "W": ["Sacred Flame", "Guiding Bolt"],
      "B": ["Inflict Wounds", "Blight", "Finger of Death"], "U": ["Ray of Frost", "Shocking Grasp", "Lightning Bolt"],
      "G": ["Poison Spray", "Moonbeam", "Call Lightning"], "*": ["Fire Bolt", "Guiding Bolt"]}),
    ("destroy all", r"destroy all creatures|exile all creatures|all creatures get -(?:\d+|X)/-(?:\d+|X)",
     {"B": ["Circle of Death"], "*": ["Cloudkill", "Meteor Swarm"]}),
    ("destroy", r"destroy target [^.]*creature",
     {"B": ["Blight", "Finger of Death", "Power Word Kill"], "R": ["Disintegrate"], "W": ["Banishment"], "U": ["Banishment"],
      "*": ["Disintegrate", "Power Word Kill"]}),
    ("exile", r"exile target (?:\w+ )*(?:creature|permanent)", {"*": ["Banishment"]}),
    ("weaken", r"target creature gets -(?:\d+|X)/-(?:\d+|X)", {"B": ["Ray of Enfeeblement", "Blight"], "*": ["Ray of Enfeeblement"]}),
    ("weaken all", r"creatures [^.]*get -(?:\d+|X)/-(?:\d+|X)", {"*": ["Cloudkill"]}),
    ("bounce", r"return target [^.]*(?:creature|permanent)[^.]* to its owner's hand", {"*": ["Gust of Wind"]}),
    ("tap all", r"tap all creatures", {"*": ["Sleep", "Hypnotic Pattern"]}),
    ("hold", r"tap target creature|doesn't untap", {"*": ["Hold Person", "Hold Monster"]}),
    ("control", r"gain control of target", {"*": ["Charm Person", "Dominate Person", "Dominate Monster"]}),
    ("tokens", r"create [^.]*creature tokens?", {"*": []}),  # summoning spell chosen by token type: token_spell()
    ("copy", r"becomes a copy|copy of target creature", {"*": ["True Polymorph"]}),
    ("team pump", r"creatures you control get \+\d+/\+\d+", {"*": ["Bless", "Heroism"]}),
    ("pump", r"target creature gets \+\d+/\+\d+", {"*": ["Divine Favor", "Enlarge/Reduce"]}),
    ("flying", r"gains? flying", {"*": ["Fly"]}),
    ("evasion", r"can't be blocked", {"*": ["Invisibility"]}),
    ("protection", r"hexproof|protection from|indestructible", {"*": ["Protection from Evil and Good", "Death Ward"]}),
    ("prevent", r"prevent all (?:combat )?damage", {"*": ["Fog Cloud", "Shield"]}),
    ("heal", r"you gain \d+ life", {"*": ["Cure Wounds", "Mass Cure Wounds", "Heal"]}),
    ("look at hand", r"look at target (?:player|opponent)'s hand|reveals? (?:their|his or her) hand", {"*": ["Detect Thoughts"]}),
    # The library is the caster's mind (docs/mtg-concepts.md): each colour reaches into it its own way.
    ("tutor", r"search your library|reveal the top \w+ cards.{0,200}?(?:put|choose).{0,160}?(?:into your hand|onto the battlefield)",
     {"U": ["Identify", "Legend Lore"], "B": ["Speak with Dead", "Contact Other Plane"],
      "G": ["Locate Animals or Plants", "Commune With Nature"], "W": ["Augury", "Commune"], "R": ["Contact Other Plane"],
      "*": ["Locate Object", "Locate Creature"]}),
    ("discard", r"discards? ", {"*": ["Command", "Modify Memory"]}),
    ("draw", r"draws? (?:a|two|three|four|\w+) cards?|scry \d|surveil \d",
     {"U": ["Identify", "Detect Thoughts", "Divination"], "B": ["Speak with Dead", "Contact Other Plane"],
      "G": ["Speak with Animals", "Locate Animals or Plants"], "W": ["Guidance", "Augury", "Divination"],
      "R": ["Augury", "Contact Other Plane"], "*": ["Augury", "Divination", "Contact Other Plane"]}),
]
CLASSES = {"W": ["Cleric", "Paladin"], "U": ["Wizard"], "B": ["Warlock"], "R": ["Sorcerer"], "G": ["Druid", "Ranger"]}


def magnitude(oracle: str, family: str = "") -> int:
    """0 weak (<=2), 1 moderate (3-4), 2 strong (5-7), 3 huge (8+), from the effect's first number.

    X counts as moderate for divided damage (Fireball) and huge elsewhere (Disintegrate, Earthquake).
    """
    m = re.search(r"(?:deals?|gets? [+-]|gain|draw|create|lose) (\d+|X)\b", oracle)
    words = re.search(r"\b(two|three|four|five|six|seven|eight)\b", oracle)
    if m and m.group(1) == "X":
        return 1 if family == "damage divided" else 3
    n = int(m.group(1)) if m else {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}.get(
        words.group(1) if words else "", 1)
    return 0 if n <= 2 else 1 if n <= 4 else 2 if n <= 7 else 3


def classify(oracle: str):
    text = re.sub(r"\([^)]*\)", "", oracle or "")
    for family, pattern, cands in SPELL_FAMILIES:
        if re.search(pattern, text, re.I):
            return family, cands, magnitude(text, family)
    return None


TOKEN_SPELLS = [  # token creature type -> SRD summoning spell; humanoid tokens have no SRD equivalent
    (r"Spirit", "Spirit Guardians"), (r"Angel|Archon", "Conjure Celestial"), (r"Zombie|Skeleton", "Animate Dead"),
    (r"Thopter|Servo|Construct|Golem|Myr|Robot|Germ|artifact creature", "Animate Objects"),
    (r"Elemental|Weird", "Conjure Minor Elementals"), (r"Insect|Spider|Scorpion", "Giant Insect"),
    (r"Elf|Faerie|Dryad|Saproling|Plant|Treefolk|Fungus|Satyr", "Conjure Woodland Beings"), (r"Horse|Pegasus", "Phantom Steed"),
    (r"Wolf|Bear|Cat|Bird|Beast|Rhino|Elephant|Boar|Snake|Bat|Rat|Frog|Lizard|Ox|Dinosaur|Elk|Hound|Dog|Squirrel|Ape|"
     r"Hydra|Wurm|Crab|Fish|Octopus|Shark|Bird|Hippo|Goat|Sheep|Raccoon|Otter|Rabbit|Fox|Badger|Mole|Turtle|Kavu", "Conjure Animals"),
]
_TOKEN_TYPE = re.compile(r"(?i:create) [^.]*?((?:[A-Z][a-z]+ )+)(?:artifact |enchantment )*creature tokens?")


def token_spell(oracle: str):
    m = _TOKEN_TYPE.search(oracle)
    kind = (m.group(1) if m else "") + (" artifact creature" if re.search(r"artifact creature token", oracle) else "")
    kind = re.sub(r"\b(?:White|Blue|Black|Red|Green|Colorless|And|Legendary|Snow)\b ?", "", kind)
    return next((spell for pat, spell in TOKEN_SPELLS if re.search(r"\b(?:%s)\b" % pat, kind)), None), kind.strip()


def spell_for(card, spells):
    """-> (SRD spell record, how it was chosen) or None."""
    exact = spells.get(norm(card["name"]))
    if exact:
        return exact, "same name as the SRD spell"
    hit = classify(card.get("oracle_text") or "")
    if not hit:
        return None
    family, cands, mag = hit
    if family == "tokens":
        pick, kind = token_spell(re.sub(r"\([^)]*\)", "", card.get("oracle_text") or ""))
        if not pick or norm(pick) not in spells:
            return None  # e.g. Soldier tokens: no SRD spell summons humanoids
        return spells[norm(pick)], "effect: tokens (%s) -> %s" % (kind or "creature", pick)
    colour = next((c for c in card.get("colors") or [] if c in cands), "*")
    pool = [n for n in cands.get(colour) or cands["*"] if norm(n) in spells]
    if not pool:
        return None
    pick = pool[min(len(pool) - 1, mag)]  # candidates are listed weakest first
    srd = spells[norm(pick)]
    extra = mag - min(len(pool) - 1, mag)  # the card hits harder than the strongest candidate: cast it higher
    how = "effect: %s (%s) -> %s" % (family, ["weak", "moderate", "strong", "huge"][mag], pick)
    if extra and srd.get("higher_level") and len(pool) >= 3 and family in ("damage single", "damage each", "damage divided", "drain"):
        cast = min(9, int(srd["level"]) + 2 * extra)
        how += ", cast at %s level" % _ord(cast)
        return dict(srd, _cast=cast), how
    return srd, how


def _ord(n: int) -> str:
    return "%d%s" % (n, {1: "st", 2: "nd", 3: "rd"}.get(n, "th"))


def spell_record(card, srd, how):
    paras = srd.get("desc") or []
    return {
        "name": srd["name"], "level": int(srd["level"]), "school": srd["school"]["name"],
        "casting_time": srd.get("casting_time", ""), "range": srd.get("range", ""),
        "components": ", ".join(srd.get("components") or []), "duration": srd.get("duration", ""),
        "concentration": bool(srd.get("concentration")), "ritual": bool(srd.get("ritual")),
        "desc": paras, "higher_level": srd.get("higher_level") or [],
        "cast_at": srd.get("_cast") or 0,
        "cast_damage": next((d.get("damage_at_slot_level", {}).get(str(srd["_cast"])) for d in (srd.get("damage") or [])
                             if srd.get("_cast")), ""),
        "classes": sorted({c for col in card.get("colors") or [] for c in CLASSES.get(col, [])})
        or [c["name"] for c in srd.get("classes") or []],
        "source": how,
    }


# ---------------------------------------------------------------- equipment

NOUNS = {
    "sword": "Longsword", "blade": "Longsword", "saber": "Scimitar", "katana": "Longsword", "axe": "Battleaxe",
    "cleaver": "Handaxe", "hammer": "Warhammer", "sledge": "Maul", "bow": "Longbow", "crossbow": "Crossbow, light",
    "knife": "Dagger", "dirk": "Dagger", "stake": "Dagger", "spike": "Spear", "saw": "Handaxe", "staff": "Quarterstaff",
    "spear": "Spear", "lance": "Lance", "pike": "Pike", "javelin": "Javelin", "trident": "Trident", "whip": "Whip",
    "lash": "Whip", "flail": "Flail", "mace": "Mace", "club": "Club", "maul": "Maul", "scythe": "Glaive",
    "sickle": "Sickle", "glaive": "Glaive", "halberd": "Halberd", "rapier": "Rapier", "scimitar": "Scimitar",
    "dagger": "Dagger", "morningstar": "Morningstar", "greatsword": "Greatsword", "greataxe": "Greataxe",
    "longbow": "Longbow", "shortbow": "Shortbow", "sling": "Sling", "net": "Net", "pick": "War pick",
    "armor": "Chain Mail", "mail": "Chain Mail", "plate": "Plate Armor", "skin": "Hide Armor", "hide": "Hide Armor",
    "carapace": "Scale Mail", "scale": "Scale Mail", "shield": "Shield", "aegis": "Shield", "buckler": "Shield",
    # worn and held items without SRD base stats: wondrous slot names
    "helm": "helm", "helmet": "helm", "hood": "helm", "crown": "helm", "mask": "helm", "circlet": "helm",
    "ring": "ring", "amulet": "amulet", "pendant": "amulet", "necklace": "amulet", "talisman": "amulet",
    "charm": "amulet", "cloak": "cloak", "cape": "cloak", "mantle": "cloak", "shroud": "cloak", "wings": "cloak",
    "robe": "robe", "boots": "boots", "greaves": "boots", "belt": "belt", "harness": "belt", "girdle": "belt",
    "bracers": "bracers", "gloves": "gauntlets", "gauntlet": "gauntlets", "gauntlets": "gauntlets", "fist": "gauntlets",
    "hand": "gauntlets", "goggles": "goggles", "lens": "goggles", "banner": "banner", "pennant": "banner",
    "standard": "banner", "rod": "rod", "scepter": "rod", "wand": "wand", "torch": "torch", "lantern": "lantern",
    "saddle": "saddle", "bridle": "saddle", "tome": "tome", "book": "tome", "orb": "orb", "idol": "idol", "totem": "idol", "relic": "idol", "skull": "idol",
}
WEAPON_BY_POWER = {1: "Dagger", 2: "Longsword", 3: "Greatsword", 4: "Greataxe"}
ARMOR_BY_TOUGHNESS = {1: "Leather Armor", 2: "Scale Mail", 3: "Plate Armor"}
# Granted keyword -> the SRD magic item whose property expresses it.
KEYWORD_ITEMS = [("flying", "Winged Boots"), ("haste", "Boots of Speed"), ("double strike", "Scimitar of Speed"),
                 ("first strike", "Scimitar of Speed"), ("deathtouch", "Dagger of Venom"),
                 ("lifelink", "Sword of Life Stealing"), ("menace", "Mace of Terror"), ("indestructible", "Adamantine Armor"),
                 ("hexproof", "Cloak of Protection"), ("ward", "Cloak of Protection"), ("protection from", "Cloak of Protection"),
                 ("shroud", "Cloak of Protection"), ("trample", "Mace of Smiting"), ("vigilance", "Cloak of Protection"),
                 ("base power and toughness", "Belt of Giant Strength")]
RARITY_BY_BONUS = {1: "Uncommon", 2: "Rare", 3: "Very Rare"}
# Other recurring equipment abilities -> the SRD magic item that does the same (first existing candidate wins).
ABILITY_ITEMS = [
    ("summons warriors", r"create [^.]*(?:soldier|warrior|knight|human|citizen|samurai)[^.]*token", ["Horn of Valhalla"]),
    ("summons constructs", r"create [^.]*(?:thopter|servo|construct|robot|golem|germ|myr)[^.]*token", ["Figurine of Wondrous Power"]),
    ("summons creatures", r"create [^.]*creature token", ["Bag of Tricks"]),
    ("card advantage", r"draws? (?:a|two|three|that many) cards?|look at the top|search your library|\bscry\b",
     ["Ioun Stone of Insight", "Robe of Eyes"]),
    ("tap target", r"tap (?:up to one )?target creature|doesn't untap", ["Wand of Paralysis"]),
    ("destroy target", r"destroy target", ["Sword of Sharpness"]),
    ("deals damage", r"deals? (?:\d+|x) damage to (?:any target|target|each)", ["Wand of Magic Missiles"]),
    ("gain life", r"gains? (?:\d+ |that much )?life", ["Periapt of Wound Closure"]),
    ("regenerate", r"\bregenerate", ["Ring of Regeneration"]),
    ("can't block", r"can't block", ["Wand of Fear"]),
    ("can't be blocked", r"can't be blocked", ["Cloak of Elvenkind"]),
]


def base_noun(name: str):
    for w in reversed(re.findall(r"[a-z]+", name.lower())):
        w2 = w[:-1] if w.endswith("s") and w[:-1] in NOUNS else w
        if w2 in NOUNS:
            return NOUNS[w2]
        for n in sorted(NOUNS, key=len, reverse=True):
            if len(n) >= 4 and w2.endswith(n):
                return NOUNS[n]
    return None


def item_record(card, gear, magic):
    oracle = re.sub(r"\([^)]*\)", "", card.get("oracle_text") or "")
    exact = magic.get(norm(card["name"])) or gear.get(norm(card["name"]))
    m = re.search(r"Equipped creature gets ([+-]\d+)/([+-]\d+)", oracle)
    p, t = (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    source = []
    if exact and exact.get("desc") and exact in magic.values():
        return {"base": exact["name"], "category": exact["equipment_category"]["name"],
                "rarity": (exact.get("rarity") or {}).get("name", ""), "desc": exact["desc"][1:] or exact["desc"],
                "bonus": 0, "stats": "", "properties": [], "source": ["same name as the SRD magic item"]}
    noun = (exact or {}).get("name") or base_noun(card["name"])
    if noun:
        source.append("item from the card name: %s" % noun)
    elif p > 0 and p >= t:
        noun = WEAPON_BY_POWER[min(4, p)]
        source.append("weapon size from +%d power: %s" % (p, noun))
    elif t > 0:
        noun = ARMOR_BY_TOUGHNESS[min(3, t)]
        source.append("armor weight from +%d toughness: %s" % (t, noun))
    if noun in ("Chain Mail",) and t > 0:  # a generic "armor"/"mail" name: weight from the toughness bonus
        noun = ARMOR_BY_TOUGHNESS[min(3, t)]
        source.append("armor weight from +%d toughness: %s" % (t, noun))
    base = gear.get(norm(noun)) if noun else None
    is_armor = bool(base and base.get("armor_class"))
    props_idx = {x["index"] for x in (base or {}).get("properties") or []}
    expected = 1 if "light" in props_idx else 3 if "heavy" in props_idx else 2  # power a plain weapon of this size adds
    if is_armor:
        bonus = min(3, max(0, t - 3))  # toughness is the armor itself; beyond plate it is enchantment
    elif p > 0 and t > 0:
        bonus = min(3, p, t)
    elif base and p > 0:
        bonus = min(3, max(0, p - expected))
    else:
        bonus = 0
    stats = ""
    if base and base.get("damage"):
        stats = "%s %s" % (base["damage"]["damage_dice"], base["damage"]["damage_type"]["name"].lower())
        category = "Weapon (%s)" % base["name"].lower()
    elif base and base.get("armor_class"):
        ac = base["armor_class"]
        stats = "AC %s%s" % ("+%d" % ac["base"] if base["name"] == "Shield" else ac["base"],
                             "" if base["name"] == "Shield" else " + Dex modifier" if ac.get("dex_bonus") and not ac.get("max_bonus")
                             else " + Dex modifier (max %d)" % ac["max_bonus"] if ac.get("dex_bonus") else "")
        category = "Armor (%s)" % base["name"].lower()
    else:
        category = "Wondrous item (%s)" % noun if noun else "Wondrous item"
    if bonus:
        source.append("+%d enhancement from the card's +%d/+%d" % (bonus, p, t))
    props = []
    low = oracle.lower()
    if not base and (p > 0 or t > 0):  # worn item: a stat bonus is the SRD item that grants it
        bonus = 0
        for want, item, kw in ((t > 0, "Ring of Protection", "toughness bonus"), (p > 0, "Gauntlets of Ogre Power", "power bonus")):
            if want and magic.get(norm(item)):
                props.append({"from": item, "keyword": kw, "text": magic[norm(item)]["desc"][1:] or magic[norm(item)]["desc"]})
    for kw, item in KEYWORD_ITEMS:
        if re.search(r"(?:(?:has|have|gains?) [^.]*)?\b%s\b" % kw if " " in kw and kw.startswith("base") else
                     r"(?:has|have|gains?) [^.]*\b%s\b" % kw, low) and item not in [x["from"] for x in props]:
            src = magic.get(norm(item))
            if src:
                props.append({"from": item, "keyword": kw, "text": src["desc"][1:] or src["desc"]})
    for label, pattern, cands in ABILITY_ITEMS:
        item = next((c for c in cands if magic.get(norm(c))), None)
        if item and re.search(pattern, low) and item not in [x["from"] for x in props]:
            if label.startswith("summons") and any(x["keyword"].startswith("summons") for x in props):
                continue
            props.append({"from": item, "keyword": label, "text": magic[norm(item)]["desc"][1:] or magic[norm(item)]["desc"]})
    order = ["", "Common", "Uncommon", "Rare", "Very Rare", "Legendary"]
    found = [RARITY_BY_BONUS.get(bonus, "")] + [(magic[norm(x["from"])].get("rarity") or {}).get("name", "") for x in props]
    rarity = max((r for r in found if r in order), key=order.index, default="") or ("Rare" if props else "Common")
    if not (base or props or bonus):  # nothing D&D can use (quality over quantity)
        return None
    covered = [kw for kw, _ in KEYWORD_ITEMS] + [pat for _, pat, _ in ABILITY_ITEMS]
    left = [l for l in low.split("\n") if l.strip()
            and not l.startswith(("equip", "reconfigure", "for mirrodin", "flash", "living weapon"))
            and not re.match(r"equipped creature gets [+-]\d+/[+-]\d+\.?$", l) and "attach it to target creature" not in l
            and not any(re.search(c, l) for c in covered)]
    note = ["%d card abilit%s with no SRD equivalent not converted" % (len(left), "y" if len(left) == 1 else "ies")] if left else []
    return {"base": noun or "", "category": category, "rarity": rarity, "desc": [], "bonus": bonus, "stats": stats,
            "properties": props, "source": source + ["%s: property of the SRD %s" % (x["keyword"], x["from"]) for x in props] + note}


# ---------------------------------------------------------------- build

def card_common(c):
    return {"id": c["oracle_id"], "name": c["name"], "mana_cost": c.get("mana_cost") or "", "type_line": c.get("type_line", ""),
            "colors": c.get("colors") or [], "rarity": c.get("rarity", ""), "set": c.get("set", ""),
            "art": (c.get("image_uris") or {}).get("art_crop"), "artist": c.get("artist", "")}


def load_srd():
    spells = {norm(s["name"]): s for s in json.loads((SRC / "spells_srd_raw.json").read_text(encoding="utf-8"))}
    gear = {norm(x["name"]): x for x in json.loads((SRC / "srd_Equipment.json").read_text(encoding="utf-8"))}
    magic = {norm(x["name"]): x for x in json.loads((SRC / "srd_Magic-Items.json").read_text(encoding="utf-8"))
             if not x.get("variant")}
    return spells, gear, magic


def build(ub: set):
    import spellcraft  # each card becomes its own spell on the SRD template (spellcraft.py)
    spells, gear, magic = load_srd()
    planes_path = ROOT / "data" / "wiki" / "planes.json"
    planes = {k: (v or {}).get("name") for k, v in (json.loads(planes_path.read_text()) if planes_path.exists() else {}).items()}
    out_spells, out_items, skipped = [], [], {"spell": 0, "item": 0}
    with gzip.open(BULK, "rt", encoding="utf-8") as f:
        for line in f:
            c = json.loads(line)
            if (c.get("oracle_id") in ub or "paper" not in c.get("games", ()) or c.get("layout") in ("token", "art_series")
                    or c.get("set_type") in ("funny", "token", "memorabilia", "minigame")):
                continue
            tl = c.get("type_line", "")
            if c.get("oracle_text") is None and c.get("card_faces"):
                face = c["card_faces"][0]
                c = dict(c, oracle_text=face.get("oracle_text"), mana_cost=face.get("mana_cost"), type_line=face.get("type_line", tl))
            if (re.search(r"\b(Instant|Sorcery)\b", c["type_line"]) and "Creature" not in c["type_line"]
                    and (SPELL_SETS is None or c.get("set") in SPELL_SETS)):
                got = spell_for(c, spells)
                if got:
                    fam = re.search(r"effect: ([a-z ]+?) \(", got[1])
                    hit = classify(c.get("oracle_text") or "")
                    out_spells.append({**card_common(c), "spell": spellcraft.build(
                        c, got[0], got[1], fam.group(1) if fam else "", planes.get(c.get("set")), hit[2] if hit else 0)})
                else:
                    skipped["spell"] += 1
            elif "Equipment" in c["type_line"]:
                rec = item_record(c, gear, magic)
                if rec:
                    out_items.append({**card_common(c), "item": rec})
                else:
                    skipped["item"] += 1
    # Spell text is written once per spell name (srd_spells.json: SRD wording or the card's own spell);
    # each card row keeps only what differs.
    text = {}
    for r in out_spells:
        sp = r["spell"]
        text.setdefault(sp["name"], {k: sp.pop(k) for k in ("desc", "higher_level", "range", "components", "duration",
                                                            "concentration", "ritual", "casting_time", "school")})
        for k in ("desc", "higher_level", "range", "components", "duration", "concentration", "ritual", "casting_time", "school"):
            sp.pop(k, None)
    (OUT / "srd_spells.json").write_text(json.dumps(text, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    for name, rows in (("spells", out_spells), ("items", out_items)):
        rows.sort(key=lambda r: r["name"])
        (OUT / ("%s.json" % name)).write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print("spells %d (unmatched left out: %d), items %d (left out: %d)"
          % (len(out_spells), skipped["spell"], len(out_items), skipped["item"]))
    return out_spells, out_items


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "backend"))
    import main
    build(main.ub_oracle_ids())
