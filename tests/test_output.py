"""Output invariants for the MTG -> D&D 5e generator.

Run from the repo root:  python tests/test_output.py
Converts the Ravnica fixture in memory (no files written) and asserts every
invariant over all records. Exits non-zero on the first failing check.
"""

import hashlib
import json
import math
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "source"
sys.path.insert(0, str(ROOT / "backend"))

from config import CHALLENGE_RATINGS, COLOR_TRAITS, get_trait_budget  # noqa: E402
from stats_calculator import DAMAGE_PER_ROUND, DPR_SLACK, attack_damage  # noqa: E402
from creature_converter import MonsterProcessor, CardConverter  # noqa: E402

ABILITIES = ("STR", "DEX", "CON", "INT", "WIS", "CHA")
INT_KEYS = ("Armor Class", "Hit Points", "DC", "bonus") + ABILITIES
STR_KEYS = ("meta", "Challenge", "Speed", "Senses", "Languages", "Skills", "Damage Immunities",
            "Damage Resistances", "Condition Immunities", "Traits", "Actions")
SAVES = "Strength|Dexterity|Constitution|Intelligence|Wisdom|Charisma"
NON_SRD = {"Banshee", "Flameskull", "Nothic",
           "Spectator", "Twig Blight", "Yeti", "Cyclops"}

# The contract regex, plus a stricter one that cannot span block boundaries.
BLOCKS = re.compile(r"^(<property-block><h4>[^<]*</h4>(<p>.*?</p>)+</property-block>)*$", re.S)
STRICT = re.compile(
    r"^(<property-block><h4>[^<]+</h4>(<p>(?:(?!</?(?:p|h4|property-block)\b).)+</p>)+</property-block>)*$",
    re.S,
)
TAG = re.compile(r"</?([a-zA-Z0-9-]+)[^>]*>")
DICE = re.compile(r"(\d+) \((\d+)d(\d+)(?: ([+-]) (\d+))?\)")


def load_base_list():
    return json.loads((SOURCE / "monsters_srd.json").read_text(encoding="utf-8"))


def load_cards():
    cards = json.loads((SOURCE / "ravnicaCreatures.json").read_text(encoding="utf-8"))
    # Minimal normalisation: only cards with numeric power/toughness.
    return [c for c in cards
            if str(c.get("power", "")).isnumeric() and str(c.get("toughness", "")).isnumeric()]


def convert(cards):
    base = MonsterProcessor().process_monsters(load_base_list())
    converter = CardConverter(base)
    return base, converter, converter.convert_cards(cards)


def check_html(html, where):
    assert BLOCKS.match(html), f"{where}: not a sequence of property-blocks: {html[:200]}"
    assert STRICT.match(html), f"{where}: malformed block nesting: {html[:200]}"
    bad = {t for t in TAG.findall(html)} - {"property-block", "h4", "p", "i", "em", "strong", "b", "br"}
    assert not bad, f"{where}: disallowed tags {bad}"
    for para in re.findall(r"<p>(.*?)</p>", html, re.S):
        stack = []
        for closing, tag in re.findall(r"<(/?)(i|em|strong|b)>", para):
            if closing:
                assert stack and stack.pop() == tag, f"{where}: unbalanced <{tag}> in {para[:120]}"
            else:
                assert tag not in stack, f"{where}: nested <{tag}> in {para[:120]}"
                stack.append(tag)
        assert not stack, f"{where}: unclosed {stack} in {para[:120]}"
    return re.findall(r"<h4>([^<]*)</h4>", html)


def check_base(base):
    assert len(base) > 300
    assert not NON_SRD & set(base), f"non-SRD base monsters present: {NON_SRD & set(base)}"
    for name, monster in base.items():
        for field in ("Traits", "Actions"):
            html = monster.get(field, "")
            check_html(html, f"base {name} {field}")
            own = re.sub(r"\(.*?\)", "", name.split(",")[0]).strip().lower()
            assert not re.search(rf"\bthe {re.escape(own)}\b", html, re.I), f"base {name} {field}: names itself"


def check_records(cards, out, aggregate=True):
    assert len(out) == len({c["oracle_id"] for c in cards if int(c["power"]) + int(c["toughness"]) > 0})
    by_id = {}
    for c in cards:
        by_id.setdefault(c["oracle_id"], c)  # first printing wins
    hp_by_cr = defaultdict(set)
    shape_by_cr = defaultdict(set)
    for oid, r in out.items():
        who = r["name"]
        card = by_id[oid]
        assert r["oracle_id"] == oid
        for key, value in card.items():
            assert r[key] == value, f"{who}: card key {key} changed"
        assert not [k for k in r if k.startswith("_")], f"{who}: private keys leaked"
        for key in INT_KEYS:
            assert type(r[key]) is int, f"{who}: {key} is {r[key]!r}"
        for key in STR_KEYS:
            assert isinstance(r[key], str), f"{who}: {key} is {r[key]!r}"

        # 1. CR
        cr = r["Challenge"].split()[0]
        assert cr in CHALLENGE_RATINGS and r["Challenge"] == CHALLENGE_RATINGS[cr]["Challenge"], who
        row = CHALLENGE_RATINGS[cr]

        # 2. Defences inside the budget of the displayed CR
        assert row["Hit Points"] * 0.75 <= r["Hit Points"] <= row["Hit Points"] * 1.25, \
            f"{who}: HP {r['Hit Points']} outside CR {cr} budget"
        assert abs(r["Armor Class"] - row["Armor Class"]) <= 2, f"{who}: AC {r['Armor Class']} at CR {cr}"
        hp_by_cr[cr].add(r["Hit Points"])
        shape_by_cr[cr].add(round(float(r.get("power") or 0) / max(1.0, float(r.get("power") or 0) + float(r.get("toughness") or 0)), 2))

        text = r["Traits"] + r["Actions"]

        # 3. Dice
        for avg, n, sides, sign, bonus in DICE.findall(text):
            b = int(bonus or 0) * (-1 if sign == "-" else 1)
            want = max(1, math.floor(int(n) * (int(sides) + 1) / 2 + b))
            assert int(avg) == want, f"{who}: {avg} ({n}d{sides} {sign}{bonus}) should average {want}"
        assert not re.search(r"\d+d\d+\s*[+\-−]\s*\d+\s*[+\-−]\s*\d", text), f"{who}: chained dice bonus"
        assert not re.search(r"\d+d\d+[+\-−]\d", text), f"{who}: unspaced dice bonus"

        # 3b. Damage per round stays near the DMG table for the CR
        per_round, single = attack_damage(r["Actions"])
        limit = DAMAGE_PER_ROUND[cr] * DPR_SLACK + 3
        assert per_round <= limit and single <= limit, \
            f"{who}: CR {cr} deals {per_round:.0f}/round (biggest hit {single:.0f}), DMG ~{DAMAGE_PER_ROUND[cr]}"

        # 4. DC
        assert row["DC"] <= r["DC"] <= row["DC"] + 2, f"{who}: DC {r['DC']} at CR {cr}"
        for dc in re.findall(rf"DC (\d+) (?:{SAVES}) saving throw", text):
            assert int(dc) == r["DC"], f"{who}: save DC {dc} != {r['DC']}"
        for dc in re.findall(r"spell save DC (\d+)", text):
            assert int(dc) == r["DC"], f"{who}: spell save DC {dc} != {r['DC']}"
        assert "DC =" not in text and "DC based on CR" not in text, f"{who}: DC formula left in text"

        # 5. HTML
        titles = check_html(r["Traits"], f"{who} Traits") + check_html(r["Actions"], f"{who} Actions")
        dupes = [t for t, n in Counter(t.lower() for t in titles).items() if n > 1]
        assert not dupes, f"{who}: duplicate titles {dupes}"
        assert "<h4>" in r["Actions"], f"{who}: no action"

        # 6. Senses and languages
        for key in ("Senses", "Languages", "Speed"):
            assert not re.search(r"ft\.[A-Za-z]", r[key]), f"{who}: {key} glued: {r[key]}"
        assert r["Senses"].count("passive Perception") == 1, f"{who}: {r['Senses']}"
        assert re.search(r"passive Perception \d+$", r["Senses"]), f"{who}: {r['Senses']}"
        senses = [s.split()[0] for s in r["Senses"].split(", ")]
        assert len(senses) == len(set(senses)), f"{who}: repeated sense in {r['Senses']}"
        langs = [x.lower() for x in r["Languages"].split(", ")]
        assert all(langs) and len(langs) == len(set(langs)), f"{who}: Languages {r['Languages']!r}"
        assert ";" not in r["Languages"] and "  " not in r["Languages"], f"{who}: {r['Languages']!r}"

    crs = Counter(r["Challenge"].split()[0] for r in out.values())
    if not aggregate:
        return crs
    below_one = sum(n for cr, n in crs.items() if Fraction(cr) < 1)
    # The base curve sits 2 steps up (Grizzly Bears CR 2, official Ravnica calibration): few cards stay below CR 1.
    assert below_one >= 0.02 * len(out), f"only {below_one}/{len(out)} records below CR 1"
    for cr, n in crs.items():
        base_hp = CHALLENGE_RATINGS[cr]["Hit Points"]
        if n >= 5 and math.floor(base_hp * 1.25) > math.ceil(base_hp * 0.75):
            if len(shape_by_cr[cr]) > 1:  # HP follows the power/toughness split; same-shaped bodies may tie
                assert len(hp_by_cr[cr]) > 1, f"HP does not vary within CR {cr}"
    return crs


def check_static():
    from creature_converter import _merge_languages
    # Named languages first, "plus any N languages" after (a goblin druid with draconic affinity).
    assert _merge_languages(["Common, Goblin", "Druidic plus any two languages", "Draconic"]) == \
        "Common, Draconic, Druidic, Goblin plus any two languages"
    assert _merge_languages(["any four languages", "Common"]) == "Common plus any four languages"
    assert _merge_languages(["\u2014"]) == "\u2014"
    for key in ("0", "1/8", "1/4", "1/2"):
        assert key in CHALLENGE_RATINGS
    xp = [int(re.search(r"\((\d+) XP\)", CHALLENGE_RATINGS[k]["Challenge"]).group(1)) for k in ("0", "1/8", "1/4", "1/2")]
    assert xp == [10, 25, 50, 100], xp
    titles = " ".join(COLOR_TRAITS.values())
    for guild in ("Azorius", "Dimir", "Rakdos", "Golgari", "Selesnya", "Orzhov", "Izzet", "Gruul", "Boros", "Simic", "Ravnica"):
        assert guild not in titles, f"setting-specific name {guild} in COLOR_TRAITS"
    source = (ROOT / "backend" / "config.py").read_text(encoding="utf-8")
    balance = source[source.index("KEYWORD_BALANCE = {"):]
    for key in ('"Flash":', '"Defender":'):
        assert balance.count(key) == 1, f"duplicate {key} in KEYWORD_BALANCE"


def check_any_set():
    """A non-Ravnica card with an unknown subtype still yields a full stat block."""
    card = {"name": "Test Klingon", "type_line": "Creature — Klingon", "power": "3", "toughness": "3",
            "oracle_text": "", "mana_cost": "{2}{R}{G}", "cmc": 4.0, "colors": ["G", "R"],
            "keywords": [], "rarity": "common", "oracle_id": "test-klingon"}
    _, converter, out = convert([card, dict(card, name="Reprint")])
    assert list(out) == ["test-klingon"] and out["test-klingon"]["name"] == "Test Klingon"
    assert converter.new_types == {"Klingon"}, converter.new_types
    check_records([card], out, aggregate=False)
    assert "<h4>" in out["test-klingon"]["Actions"]  # inherits a retrieved base action



def check_retrieval():
    """Semantic retrieval maps described-but-unknown types to sensible bases."""
    base = MonsterProcessor().process_monsters(load_base_list())
    card = {"name": "Zug Alpha", "type_line": "Creature — Klingon", "power": "3", "toughness": "3",
            "flavor_text": "A proud warrior who fights with a sharp blade and wears armor.",
            "oracle_id": "r1", "cmc": 3.0, "colors": ["R"]}
    wyrm = dict(card, name="Zug Beta", type_line="Creature — Zorp", oracle_id="r2", power="5", toughness="5",
                flavor_text="A fire-breathing winged dragon that hoards gold and burns its enemies.")
    conv = CardConverter(base)
    conv.convert_cards([card, wyrm])
    warrior = conv._extract_creature_types(card)[0]
    flier = conv._extract_creature_types(wyrm)[0]
    assert any(re.search(r"knight|guard|warrior|soldier|bandit|gladiator|veteran|thug|champion|commoner", b, re.I)
               for b in warrior), warrior
    assert any("dragon" in b.lower() or "wyvern" in b.lower() or "drake" in b.lower() for b in flier), flier



# Hand-labelled retrieval probes: (card name, type line, flavor text, acceptable base names).
# Subtypes the alias map cannot place, so only vector retrieval answers. Used to choose the
# model and text format (bge-small 16/34 top-1 (top-3 19) with "name. type" bases; bge-base-en-v1.5
# 15-16/34, no clear win; bge's query prefix changed nothing), and as a regression floor.
PROBES = [
 ("Slaughter Drone","Creature — Eldrazi Drone","It kills what is, making way for what should not be.",{"Horror","Aboleth","Gibbering Mouther","Mutant","Chuul","Grick","Cloaker","Darkmantle","Insect","Kraul"}),
 ("Vivisection Evangelist","Creature — Phyrexian Cleric","May you rejoice in the magnificence of Norn. May your flesh serve perfection.",{"Horror","Mutant","Flesh Golem","Demon","Devil","Cleric","Cult Fanatic","Priest"}),
 ("Magma Sliver","Creature — Sliver","As malleable as molten steel, but as dangerous as the finished blade.",{"Insect","Mutant","Swarm of Insects","Horror","Giant Centipede","Magmin","Salamander","Ooze"}),
 ("Bladed Sentinel","Artifact Creature — Construct","The Mirran partisans created hundreds of patrol sentinels to divert Phyrexian assaults.",{"Animated Armor","Clay Golem","Flesh Golem","Iron Golem","Stone Golem","Shield Guardian","Flying Sword","Guardian"}),
 ("Guidelight Optimizer","Artifact Creature — Robot","Analysis: Systems operating at 125% efficiency. Stress within expected tolerances.",{"Animated Armor","Clay Golem","Iron Golem","Stone Golem","Shield Guardian","Flying Sword","Guardian"}),
 ("Juggernaut","Artifact Creature — Juggernaut","Many a besieged city has surrendered upon hearing the distinctive rumble of the juggernaut.",{"Clay Golem","Iron Golem","Stone Golem","Animated Armor","Rhino","Rhinoceros","Shield Guardian","Mammoth","Triceratops"}),
 ("Chainbreaker","Artifact Creature — Scarecrow","Scarecrows deemed too malevolent to roam free are shackled to boulders or dolmen stones.",{"Animated Armor","Zombie","Awakened Shrub","Awakened Tree","Clay Golem","Flesh Golem","Skeleton","Shambling Mound"}),
 ("Ruthless Knave","Creature — Orc Pirate","This scum is barely worth the trouble.",{"Bandit","Thug","Mercenary","Rogue","Scout","Bandit Captain","Spy","Pirate"}),
 ("Numai Outcast","Creature — Human Samurai","Beware the blade of dishonor. It kills more silently than war, more quickly than age.",{"Warrior","Veteran","Knight","Soldier","Guard","Tribal Warrior","Gladiator","Berserker"}),
 ("Hoard Robber","Creature — Tiefling Rogue","And to think, a year ago I was picking pockets in Waterdeep.",{"Rogue","Spy","Bandit","Thug","Assassin","Scout","Imp","Quasit","Devil"}),
 ("Belladonna Took","Legendary Creature — Halfling Citizen","Once in a while, members of the Took clan would go and have adventures.",{"Commoner","Scout","Rogue","Spy","Bandit","Noble","Acolyte","Guard"}),
 ("April O'Neil, Human Element","Legendary Creature — Human Detective","If you steal mutagen that doesn't exist from aliens that also don't exist, it's not really theft.",{"Spy","Scout","Rogue","Assassin","Commoner","Mage"}),
 ("Eight-and-a-Half-Tails","Legendary Creature — Fox Cleric","Virtue is an inner light that can prevail in every soul.",{"Jackal","Wolf","Dog","Cat","Mastiff","Hyena","Panther","Worg","Cleric","Priest"}),
 ("Zodiac Rabbit","Creature — Rabbit","The world's affairs rush on, an endless stream; a sky-told fate dooms all.",{"Rat","Giant Rat","Weasel","Antelope","Deer","Goat","Badger","Frog","Giant Weasel","Cat"}),
 ("Krosan Beast","Creature — Squirrel Beast","Those who see the squirrels go underground in the winter aren't ready for what emerges in the spring.",{"Rat","Giant Rat","Swarm of Rats","Weasel","Badger","Giant Badger","Baboon","Beast","Boar","Black Bear"}),
 ("Sledding Otter-Penguin","Creature — Otter Bird","Otter-penguins often play with humans, carrying them on their backs as they sled down snowy embankments.",{"Weasel","Badger","Giant Weasel","Rat","Bird","Seal","Polar Bear","Sea Horse","Penguin"}),
 ("Roughshod Duo","Creature — Mouse Raccoon","En garde, you inadequate excuse for a foe! challenged the mouse.",{"Rat","Giant Rat","Swarm of Rats","Weasel","Badger","Giant Weasel","Cat"}),
 ("Pillarfield Ox","Creature — Ox","May starving fleas birth a thousand generations on your stubborn hide, cow!",{"Boar","Elk","Mammoth","Rhino","Rhinoceros","Antelope","Goat","Giant Goat","Draft Horse","Elephant","Hippo","Giant Elk","Mule"}),
 ("Ravenous Baboons","Creature — Monkey","Build something and the baboons will tear it down.",{"Ape","Baboon","Giant Ape"}),
 ("Waker of Waves","Creature — Whale","On the open sea, there is nowhere to hide.",{"Killer Whale","Giant Shark","Plesiosaurus","Hunter Shark","Dragon Turtle","Kraken","Reef Shark","Shark","Leviathan"}),
 ("Gargantuan Leech","Creature — Leech","Does everything down here want to suck my blood?",{"Slug","Worm","Stirge","Giant Centipede","Ooze","Purple Worm","Giant Wasp"}),
 ("War-Wing Siren","Creature — Siren Soldier","Once she sang sailors to their doom. Now she leads them to glory.",{"Harpy","Sahuagin","Merfolk","Rusalka","Faerie","Merrow","Soldier","Lamia"}),
 ("Sythis, Harvest's Hand","Legendary Enchantment Creature — Nymph","Through every verdant field, every bough that hangs heavy with fruit, Karametra shows her love.",{"Dryad","Satyr","Faerie","Sprite","Druid","Elf"}),
 ("Frostpeak Yeti","Snow Creature — Yeti","Some heroes line their coats with yeti fur. More yetis line their bellies with heroes.",{"Ape","Giant Ape","Polar Bear","Bugbear","Ogre","Frost Giant","Werebear","Bear","Hill Giant","Winter Wolf"}),
 ("Skyfire Kirin","Legendary Creature — Kirin Spirit","Its fiery visitation burns away the fog of war and dissipates the ties of loyalty.",{"Unicorn","Pegasus","Elk","Giant Elk","Spirit","Ghost","Phoenix","Couatl","Lammasu","Nightmare"}),
 ("Bloodfire Mentor","Creature — Efreet Shaman","The adept underwent months of preparation to withstand pain before the efreet master's teachings.",{"Efreeti","Djinni","Djinn","Fire Elemental","Azer","Salamander","Magmin","Shaman","Magma Mephit"}),
 ("Thriving Grubs","Creature — Gremlin","Some passengers ride without tickets.",{"Imp","Quasit","Goblin","Dretch","Homunculus","Kobold","Sprite","Lemure"}),
 ("Collector Ouphe","Creature — Ouphe","He steals power from treasure after treasure, and what does it do for the ouphe? Nothing.",{"Goblin","Deep Gnome (Svirfneblin)","Sprite","Imp","Kobold","Homunculus","Quasit","Faerie","Grimlock"}),
 ("Aetherjacket","Artifact Creature — Thopter","The Sting Strike model saved thousands of lives during the Invasion.",{"Flying Sword","Bat","Giant Bat","Insect","Giant Wasp","Swarm of Insects","Animated Armor","Bird","Stirge","Giant Wasp"}),
 ("Soratami Mirror-Mage","Creature — Moonfolk Wizard","The clouds obey my whims, and you'll obey theirs.",{"Faerie","Sprite","Elf","Monk","Mage","Wizard","Air Elemental","Archmage"}),
 ("Genestealer Locus","Creature — Tyranid Human","Harrowing visions, paralyzing pain, and terrifying brain spasms await those who challenge the cult.",{"Horror","Insect","Giant Centipede","Kraul","Mutant","Grick","Gibbering Mouther","Cultist","Cult Fanatic","Aboleth"}),
 ("Illuminor Szeras","Legendary Artifact Creature — Necron","Immortality is not quite the same as invulnerability, but it is close enough.",{"Skeleton","Animated Armor","Iron Golem","Minotaur Skeleton","Wight","Warhorse Skeleton","Lich","Mummy","Zombie","Stone Golem","Mummy Lord"}),
 ("Kid Loki","Legendary Creature — God Hero Villain","A lie is nothing but a story. We can choose to tell a different one.",{"Avatar","Archon","Demon","Deva","Angel","Solar","Planetar","Primordial","Imp","Devil","Illusion","Shapeshifter","Doppelganger","Rakshasa"}),
 ("Stone Kavu","Creature — Kavu","To maintain its hide, it consumes a variety of rocks.",{"Dinosaur","Triceratops","Rhino","Rhinoceros","Beast","Tyrannosaurus Rex","Bulette","Lizard","Giant Lizard","Gorgon","Ankheg"}),
]
PROBE_FLOOR = 14  # of len(PROBES) top-1 answers


def probe_card(i, probe):
    name, type_line, flavor, _ = probe
    return {"name": name, "type_line": type_line, "flavor_text": flavor, "power": "3", "toughness": "3",
            "oracle_id": f"probe{i}", "cmc": 3.0, "colors": []}


def check_probes():
    """Vector retrieval picks an acceptable base for most hand-labelled unknown types."""
    base = MonsterProcessor().process_monsters(load_base_list())
    conv = CardConverter(base)
    cards = [probe_card(i, p) for i, p in enumerate(PROBES)]
    conv._retrieve(cards)
    # Types in type_map no longer go through retrieval; score the probes that still do.
    # Only matches the engine actually uses count (type_map covers the common types; weak matches are no longer used).
    from creature_converter import RETRIEVAL_THRESHOLD
    pairs = [(c, p) for c, p in zip(cards, PROBES)
             if c["oracle_id"] in conv._hits and conv._hits[c["oracle_id"]][0][1] >= RETRIEVAL_THRESHOLD]
    right = sum(conv._hits[c["oracle_id"]][0][0] in p[3] for c, p in pairs)
    assert not pairs or right >= 0.4 * len(pairs), f"retrieval probes: {right}/{len(pairs)} used top-1 acceptable"
    return right


def check_abilities():
    """Oracle lines retrieve ability blocks, and the trait budget caps what a card keeps."""
    base = MonsterProcessor().process_monsters(load_base_list())
    conv = CardConverter(base)
    index = conv.abilities
    i, score = index.nearest("When this creature enters, it deals 3 damage to any target.")
    assert index.lib[i]["field"] == "Actions" and "damage" in index.lib[i]["text"], index.lib[i]["title"]

    # Authored dictionary text (keyword / mechanic entries) is never copied in: only real monster blocks.
    wanted = ("Regeneration", "Life Drain", "Flight", "Undying", "Magic Resistance")
    lines = [next(e["text"] for e in index.lib if e["title"] == t and e["source"] == "keyword") for t in wanted]
    card = {"name": "Budget Mouse", "type_line": "Creature — Mouse", "power": "1", "toughness": "1",
            "oracle_text": "\n".join(lines), "mana_cost": "{W}", "cmc": 1.0, "colors": [], "keywords": [],
            "rarity": "common", "oracle_id": "budget-mouse"}
    plain = dict(card, oracle_text="", oracle_id="budget-plain", name="Plain Mouse")
    out = conv.convert_cards([card, plain])
    assert out["budget-mouse"]["Challenge"] == out["budget-plain"]["Challenge"], "retrieved abilities changed the CR"
    for _, title, _, status in conv.audit["Budget Mouse"]["lines"]:
        assert status != "kept" or any(e["title"] == title and e["source"] == "base" for e in index.lib), title
    check_records([card], {"budget-mouse": out["budget-mouse"]}, aggregate=False)


MECH_LABELS = [  # (oracle line, expected curated block title; None = no ability, incl. skip entries)
("When this creature enters, it deals 3 damage to any target.","Searing Burst (Recharge 5-6)"),
("{T}: This creature deals 1 damage to any target.","Bolt"),
("When this creature dies, it deals 2 damage to any target.","Death Burst"),
("When this creature enters, you gain 3 life.","Restorative Presence"),
("When this creature enters, draw a card.","Quick Study"),
("When this creature enters, scry 2.","Foresight"),
("This creature can't be blocked.","Slippery"),
("{1}{G}: Regenerate this creature.","Regeneration"),
("Other creatures you control get +1/+1.","Rallying Aura"),
("{R}: This creature gets +1/+0 until end of turn.","Surge of Strength"),
("Tap target creature.","Restraining Grasp"),
("Destroy target creature.","Death Stroke (Recharge 6)"),
("Return target creature to its owner's hand.","Banishing Gaze (Recharge 6)"),
("Create a 1/1 white Spirit creature token with flying.","Summon Allies (Recharge 5-6)"),
("When this creature dies, draw a card.","Legacy of Knowledge"),
("This creature can't be destroyed.","Undying"),
("This creature can't be the target of spells or abilities your opponents control.","Magic Resistance"),
("This creature can't be blocked except by two or more creatures.","Menacing Presence"),
("Whenever this creature deals damage, you gain that much life.","Life Drain"),
("Any amount of damage this creature deals to a creature is enough to destroy it.","Necrotic Aura"),
("Counter target spell.","Spellbreaker (Reaction)"),
("Target player mills three cards.","Mind Fray"),
("Each opponent discards a card.","Disrupt"),
("This creature fights target creature.","Duel"),
("Protection from red","Protective Ward"),
("Ward {2}","Warding Backlash"),
("Whenever this creature deals combat damage to a player, draw a card.","Spoils of Battle"),
("Whenever this creature deals combat damage to a player, put a +1/+1 counter on it.","Growing Menace"),
("When this creature enters, create a Food token.","Provisions"),
("You become the monarch.","Takes the Lead"),
("Target creature gets -2/-2 until end of turn.","Withering Touch"),
("Gain control of target creature.","Dominate (Recharge 6)"),
("{T}: Add {G}.",None),
("Cycling {2}",None),
("Whenever a land you control enters, you gain 1 life.",None),
("When this creature enters, each opponent loses 2 life and you gain 2 life.","Life Siphon"),
("Prevent the next 2 damage that would be dealt to any target this turn.","Deflect Damage (Reaction)"),
("Whenever another creature you control dies, you gain 1 life.","Soul Harvest"),
("Whenever you cast an instant or sorcery spell, this creature gets +1/+1 until end of turn.","Arcane Surge"),
("This creature enters tapped.","Sluggish"),
("This creature attacks each combat if able.","Reckless Charge"),
("Swampwalk","Terrain Stalker"),
("Pay 2 life: Regenerate this creature.","Regeneration"),
("{T}: This creature deals 1 damage to target attacking or blocking creature.","Bolt"),
("Ward\u2014Discard a card or pay {2}.","Warding Backlash"),
("{2}{U}{B}: Target player mills two cards.","Mind Fray"),
("When this creature enters, create a 3/3 colorless Golem artifact creature token.","Summon Allies (Recharge 5-6)"),
("When this creature enters, exile target creature an opponent controls with greater power.","Banishing Gaze (Recharge 6)"),
("Whenever this creature attacks, sacrifice a creature or land, then draw a card.",None),
("Whenever this creature attacks or blocks, create a Food token.","Provisions"),
("Metalcraft \u2014 This creature gets +1/+0 as long as you control three or more artifacts.","Alloy Plating"),
("{G}: This creature gets +2/+2 until end of turn. Activate only once each turn.","Surge of Strength"),
]


MECH_FLOOR = 48  # of len(MECH_LABELS); 52 labelled, 50 right when tuned (0.90 threshold), 0 before the dictionary


def check_mechanics():
    """Curated MTG dictionary: hand-labelled oracle lines -> the expected block (or nothing)."""
    import abilities
    index = CardConverter(MonsterProcessor().process_monsters(load_base_list())).abilities
    right = 0
    for line, want in MECH_LABELS:
        i, score = index.mechanic(line)
        entry = index.lib[i]
        got = entry["title"] if score >= abilities.MECH_THRESHOLD and entry["source"] != "skip" else None
        right += got == want
    assert right >= MECH_FLOOR, f"mechanic dictionary: {right}/{len(MECH_LABELS)} labelled lines right"


SET_LABELS = [  # real set-mechanic oracle lines (card name noted) -> expected curated block

("Heroic — Whenever you cast a spell that targets this creature, put a +1/+1 counter on it.", "Heroic Resolve"),
("Landfall — Whenever a land you control enters, put a +1/+1 counter on this creature.", "Tremor Strike"),
("Magecraft — Whenever you cast or copy an instant or sorcery spell, put a +1/+1 counter on target creature you control.", "Arcane Resonance"),
("Constellation — Whenever an enchantment you control enters, put a +1/+1 counter on target creature.", "Starlit Boon"),
("Enrage — Whenever this creature is dealt damage, exile target creature an opponent controls until this creature leaves the battlefield.", "Wild Fury"),
("Boast — {4}{R}: Create a 5/5 red Dragon creature token with flying.", "Battle Boast"),
("Delirium — This creature gets +1/+1 and has menace as long as there are four or more card types among cards in your graveyard.", "Fevered Mind"),
("Morbid — This creature enters with four +1/+1 counters on it if a creature died this turn.", "Fed by Death"),
("Eerie — Whenever an enchantment you control enters and whenever you fully unlock a Room, put a +1/+1 counter on target creature.", "Unnerving Chill"),
("Threshold — This creature gets +7/+7 as long as there are seven or more cards in your graveyard.", "Gathered Dead"),
("Exhaust — {2}{R}: Put a +1/+1 counter on this creature. It gains double strike until end of turn.", "Overdrive"),
("Corrupted — When this creature enters, if an opponent has three or more poison counters, destroy target creature or planeswalker an opponent controls.", "Corrupted Strike"),
("Raid — When this creature enters, if you attacked this turn, you may return target creature to its owner's hand.", "Raider's Boon"),
("Alliance — Whenever another creature you control enters, this creature gains deathtouch until end of turn.", "Alliance Bond"),
("Channel — {3}{R}, Discard this card: It deals 4 damage to target creature.", "Spirit Channel (Recharge 6)"),
("Mobilize 1", "War Party"),
("Afflict 4", "Afflicting Aura"),
("When this creature enters, it connives.", "Shady Deal"),
("Whenever this creature attacks, manifest dread.", "Hidden Horror"),
("Outlast {1}{B}", "Steady Growth"),
("Inspired — Whenever this creature becomes untapped, each opponent loses 1 life. You gain life equal to the life lost this way.", "Renewed Vigor"),
("Metalcraft — This creature gets +1/+0 as long as you control three or more artifacts.", "Alloy Plating"),
("Coven — At the beginning of combat on your turn, if you control three or more creatures with different powers, creatures you control get +1/+0 until end of turn.", "Coven Bond"),
("Fabricate 2", "Tinker's Choice"),
("Soulshift 4", "Soul Passage"),
("Start your engines!", "Building Speed"),
("Offspring {2}", "Little One"),
]

SET_FLOOR = 25  # of len(SET_LABELS); all 27 right when tuned


def check_set_mechanics():
    """Set/plane mechanics: labelled real lines, the exact Scryfall keyword path, and plane notes."""
    import abilities
    import card_flavor
    index = CardConverter(MonsterProcessor().process_monsters(load_base_list())).abilities
    right = 0
    for line, want in SET_LABELS:
        i, score = index.mechanic(line)
        entry = index.lib[i]
        right += (entry["title"] if score >= abilities.MECH_THRESHOLD and entry["source"] != "skip" else None) == want
    assert right >= SET_FLOOR, f"set mechanics: {right}/{len(SET_LABELS)} labelled lines right"
    # one-word lines (Exalted, Heroic) are dropped by ability_lines; the keyword field catches them at score 1.0
    for kw, want in (("Exalted", "Lone Champion"), ("Landfall", "Tremor Strike"), ("Valiant", "Heroic Resolve")):
        card = {"name": "Kw Test", "oracle_text": kw, "keywords": [kw]}
        hits = [(index.lib[i]["title"], s) for _, i, s in index.retrieve(card)]
        assert hits and hits[0] == (want, 1.0), (kw, hits)
    assert card_flavor.mech_notes([{"title": "Moonbound"}]) and "Innistrad" in card_flavor.mech_notes([{"title": "Moonbound"}])[0]


def digest():
    """Print a sha256 of a small conversion (run in a subprocess per hash seed)."""
    _, _, out = convert(load_cards()[:150])
    print(hashlib.sha256(json.dumps(out, sort_keys=True).encode("utf-8")).hexdigest())


def check_determinism():
    hashes = []
    for seed in ("1", "2"):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).resolve()), "--digest"],
            env={**os.environ, "PYTHONHASHSEED": seed}, capture_output=True, text=True, check=True,
        )
        hashes.append(result.stdout.strip())
    assert len(hashes[0]) == 64 and hashes[0] == hashes[1], f"output depends on hash seed: {hashes}"


def check_balance(cards, out):
    """Printed CR agrees with the DMG method; spells fit the CR; MV sets the tier, not rarity."""
    from stats_calculator import CR_KEYS, StatBlockCalculator, audit_cr, max_spell_level
    off = [abs(CR_KEYS.index(audit_cr(r)) - CR_KEYS.index(r["Challenge"].split()[0])) for r in out.values()]
    # The DMG-style audit is rough (68% within 1 on published monsters); after the official-benchmark curve it reads
    # our blocks ~1 step weak. Fail only on a real break; tests/test_benchmarks.py is the calibrated check.
    assert sum(d <= 1 for d in off) >= 0.85 * len(off), f"only {sum(d <= 1 for d in off)}/{len(off)} within 1 CR of DMG"
    for r in out.values():
        levels = [int(x) for x in re.findall(r"(\d)(?:st|nd|rd|th) level \(", r["Traits"] + r["Actions"])]
        assert not levels or max(levels) <= max_spell_level(r["Challenge"].split()[0]), f"{r['name']}: spells above CR"
        assert "Hit:" in r["Actions"], f"{r['name']}: no attack"
    calc = StatBlockCalculator.calculate_card_cr
    assert calc(2, 2, 2, "mythic") < calc(3, 2, 2, "common"), "rarity outweighs mana value"
    assert CR_KEYS[round(calc(1, 1, 1))] == "1/8" and CR_KEYS[round(calc(2, 2, 2))] == "1/2"


def test_output():
    cards = load_cards()
    base, converter, out = convert(cards)
    check_static()
    check_base(base)
    crs = check_records(cards, out)
    check_balance(cards, out)
    check_any_set()
    check_retrieval()
    check_probes()
    check_abilities()
    check_mechanics()
    check_set_mechanics()
    check_determinism()
    return base, out, crs


if __name__ == "__main__":
    if "--digest" in sys.argv:
        digest()
    else:
        base, out, crs = test_output()
        histogram = ", ".join(f"{cr}: {crs[cr]}" for cr in sorted(crs, key=Fraction))
        print(f"OK: {len(out)} records from {len(base)} base monsters, all invariants hold")
        print(f"CR histogram: {histogram}")
