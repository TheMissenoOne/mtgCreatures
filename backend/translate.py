"""Card abilities, line by line, as 5e blocks (the shape of the ability sets the action economy).

    activated with {T}      -> Action             activated without {T} -> Bonus Action
    "When ~ enters"         -> Reaction when the first round of combat begins
    "Whenever ~ attacks"    -> trait: when it attacks          combat damage -> trait: when it hits
    "When ~ dies"           -> trait: when it drops to 0 hit points
    upkeep / end step       -> trait: at the start / end of each of its turns
    another creature dies   -> Reaction                         you cast a spell -> trait (once per round)
    static ("Zombies you control have flying") -> an aura on allies within 30 feet
Costs: sacrifice a creature = one willing ally within 5 feet drops to 0 hit points; sacrifice an artifact or
land = an object it carries is destroyed; sacrifice ~ = the creature dies; pay N life = it takes necrotic damage.
Numbers come from the creature's CR (damage per round, DC, attack bonus); damage type from its colour identity.
A line whose effect has no rule here is reported untranslated (no block), never guessed.
"""
import re
from typing import Dict, List, Optional, Tuple

from stats_calculator import dice_expression

NUM = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "x": 3}
KW_5E = {  # a keyword granted to allies or gained for a turn, in 5e terms
    "flying": "a flying speed equal to their walking speed", "haste": "the ability to take the Dash action as a bonus action",
    "vigilance": "immunity to being surprised", "trample": "the ability to move through hostile creatures' spaces",
    "first strike": "advantage on initiative rolls", "double strike": "one extra weapon attack when they take the Attack action",
    "deathtouch": "an extra 1d6 poison damage on their weapon hits", "lifelink": "healing equal to half the damage of their weapon hits",
    "menace": "disadvantage for enemies on opportunity attacks against them", "reach": "+5 feet of reach",
    "hexproof": "advantage on saving throws against spells", "indestructible": "resistance to all damage",
    "ward": "advantage on saving throws against spells", "protection": "advantage on saving throws against spells",
}


def _n(word: str) -> int:
    return int(word) if word.isdigit() else NUM.get(word.lower(), 2)


class Ctx:
    def __init__(self, dpr: float, dc: int, attack: int, dtype: str):
        self.dpr, self.dc, self.attack = dpr, dc, attack
        self.dtype = dtype if dtype and dtype not in ("piercing", "slashing", "bludgeoning") else "force"

    def dmg(self, share: float, die: int = 6) -> str:
        return dice_expression(max(2.0, self.dpr * share), die)


# (effect regex on the lower-case clause, key, writer(ctx, match, share) -> clause starting lower case)
def _effects():
    E = []
    def add(rx, key, fn):
        E.append((re.compile(rx), key, fn))
    target = (r"(?:any target|target creature or planeswalker|target creature|target player or planeswalker|target player|"
              r"target opponent|each opponent|target creature or player|target planeswalker|target battle|that player|"
              r"defending player|target attacking or blocking creature|another target creature|that creature|"
              r"each player|target creature an opponent controls|up to one target creature)")
    target = target[:-1] + r"|the player or planeswalker it's attacking|each blocking creature)"
    add(r"deals? (?:\d+ |x |that much )?damage(?: equal to [^,.]*?)? to " + target, "damage", lambda c, m, s: (
        "one creature it can see within 60 feet must make a DC %d Dexterity saving throw, taking %s %s damage on a "
        "failed save, or half as much damage on a successful one" % (c.dc, c.dmg(s), c.dtype)))
    add(r"deals? (\d+|x) damage to each (?:creature|other creature|opponent|player|creature your opponents control|creature and each player)",
        "area", lambda c, m, s: (
            "each creature of its choice within 20 feet of it must make a DC %d Dexterity saving throw, taking %s %s "
            "damage on a failed save, or half as much damage on a successful one" % (c.dc, c.dmg(s * 0.6), c.dtype)))
    add(r"(?:each opponent|target opponent|target player|that player|defending player|they|each player) loses? (\d+|x|life equal)", "drain",
        lambda c, m, s: "one creature it can see within 60 feet takes %s necrotic damage, and the creature regains hit "
                        "points equal to half that damage" % c.dmg(s * 0.6))
    add(r"you gain (\d+|x|that much|life equal)", "heal", lambda c, m, s: "the creature regains %s hit points" % c.dmg(s * 0.8, 8))
    add(r"destroy (?:target|up to one target|another target) [^.]*?(?:creature|nonland permanent|permanent)\b", "destroy", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Constitution saving throw or take %s "
        "necrotic damage" % (c.dc, c.dmg(s * 1.5, 10))))
    add(r"(?:each|target) (?:opponent|player) sacrifices (?:a|an|two)", "edict", lambda c, m, s: (
        "one hostile creature it can see within 60 feet must succeed on a DC %d Constitution saving throw or take %s "
        "necrotic damage" % (c.dc, c.dmg(s * 1.2, 10))))
    add(r"destroy (?:target|up to one target|another target) (?:[\w-]+ )*?(?:artifact|enchantment)", "sunder", lambda c, m, s: (
        "one nonmagical object it can see within 60 feet is destroyed, or one construct there must succeed on a DC %d "
        "Constitution saving throw or take %s force damage" % (c.dc, c.dmg(s, 10))))
    add(r"exile (?:target|up to one target|all) cards? from (?:a|target player's|an opponent's|each opponent's|all) graveyards?|"
        r"exile (?:all|target) (?:[\w-]+ )*?cards? from (?:a|an opponent's|all) graveyard", "consecrate", lambda c, m, s: (
            "one corpse within 30 feet of it crumbles to dust and can't be raised as undead"))
    add(r"exile (?:up to (?:one|two) )?(?:other )?target (?:[\w-]+ )*?(?:creature|permanent|nonland permanent)", "banish", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Charisma saving throw or be banished to a "
        "harmless pocket plane until the end of its next turn" % c.dc))
    add(r"return (?:up to one |up to two )?target (?:[\w-]+ )*?(?:creature|permanent)[^.]*? to (?:its|their) owner's hand", "bounce", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Charisma saving throw or be teleported up to "
        "60 feet to an unoccupied space the creature can see" % c.dc))
    add(r"(?<!un)\btap (?:target|up to \w+ target) (?:[\w-]+ )*?(?:creatures?|permanents?)|doesn't untap", "restrain", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Strength saving throw or be restrained until "
        "the end of its next turn" % c.dc))
    add(r"gain control of target", "control", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Wisdom saving throw or be charmed by it until "
        "the end of its next turn, obeying its spoken commands" % c.dc))
    add(r"counter (?:target|that) (?:[\w-]+ )*?(?:spell|ability)", "counter", lambda c, m, s: (
        "the caster of a spell it can see within 60 feet must succeed on a DC %d Intelligence saving throw or the spell "
        "fails and has no effect" % c.dc))
    add(r"target [^,.]*?creature[^,.]*? gets -(\d+|x)/-(\d+|x)|put (?:a|one|two|three|\w+) -1/-1 counters? on "
        r"(?:target|that|up to one target|each other) creature", "weaken", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Constitution saving throw or take %s necrotic "
        "damage and have disadvantage on attack rolls until the end of its next turn" % (c.dc, c.dmg(s * 0.6))))
    add(r"(?:each opponent|target opponent|target player|that player|each player|defending player) mills? (?:that many|\w+) cards?|"
        r"puts? the top (\w+) cards? of (?:their|target player's|his or her) library|puts? those cards into (?:their|his or her) graveyard",
        "mill", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Intelligence saving throw or take %s psychic "
        "damage as its memories unravel" % (c.dc, c.dmg(s * 0.5))))
    add(r"(?:each opponent|target opponent|target player|that player|each player|defending player) discards?|"
        r"reveals (?:their|his or her) hand", "discard", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Intelligence saving throw or take %s psychic "
        "damage and lose its concentration" % (c.dc, c.dmg(s * 0.5))))
    add(r"regenerate (?:~|this creature|target creature)", "regenerate", lambda c, m, s: (
        "the creature regains %s hit points" % c.dmg(0.35, 8)))
    add(r"draws? (?:a|one|two|three|that many|\w+ )?cards?|scry \d|surveil \d|investigate|search your library|look at the top|"
        r"reveal the top|exile the top (?:card|\w+ cards) of your library|conjure|seek|connives?|explores?|venture into the dungeon|take the initiative", "insight",
        lambda c, m, s: "the creature has advantage on the next attack roll, ability check or saving throw it makes "
                        "before the end of its next turn")
    add(r"put (a|one|two|three|that many|a number of|x|\w+) \+1/\+1 counters? on (?:~|it|this creature)", "grow", lambda c, m, s: (
        "the creature gains %s temporary hit points, and its weapon attacks deal an extra %s damage until it finishes a "
        "long rest (this doesn't stack)" % (c.dmg(s * 0.5, 8), c.dmg(0.1))))
    add(r"put (a|one|two|three|x|\w+) \+1/\+1 counters? on (?:target|another target|each other|each|up to one target) (?:[\w-]+ )*?creatures?", "empower",
        lambda c, m, s: "one ally within 30 feet of it gains %s temporary hit points" % c.dmg(s * 0.5, 8))
    add(r"target (?:attacking |blocking )?creature[^,.]*? gets \+(\d+|x)/\+(\d+|x)", "rally", lambda c, m, s: (
        "one ally it can see within 30 feet gains a +2 bonus to attack rolls and %s temporary hit points until the end "
        "of its next turn" % c.dmg(s * 0.3, 8)))
    add(r"(?:~|this creature|it) gets \+(\d+|x)/[+-](\d+|x)", "fury", lambda c, m, s: (
        "the creature's weapon attacks deal an extra %s damage until the end of its turn" % c.dmg(0.15)))
    add(r"(?:~|this creature|and) gains? (flying|haste|trample|vigilance|first strike|deathtouch|lifelink|menace|reach|hexproof|indestructible)",
        "surge", lambda c, m, s: "the creature gains %s until the end of its next turn" % KW_5E[m.group(1)].replace("their", "its"))
    add(r"(?:target [^,.]*?creature[^,.]*? gains|put an?) (flying|haste|trample|vigilance|first strike|deathtouch|lifelink|menace|reach|hexproof|indestructible|protection)(?: counter)?",
        "bestow", lambda c, m, s: "one ally it can see within 30 feet gains %s until the end of its next turn" % KW_5E[m.group(1)].replace("their", "its"))
    add(r"target [^.]*?(?:becomes an? (?:[\w-]+ )+with base power and toughness|loses all abilities)", "polymorph", lambda c, m, s: (
        "one creature it can see within 60 feet must succeed on a DC %d Wisdom saving throw or take the shape of a "
        "harmless Tiny beast with 1 hit point until the end of its next turn, keeping its own hit points underneath" % c.dc))
    add(r"untap (?:~|this creature|it)\b", "ready", lambda c, m, s: "the creature regains its reaction if it had spent it")
    add(r"return (?:up to one )?(?:other )?target (?:[\w-]+ )*?(?:permanent|creature) you control to its owner's hand", "relocate",
        lambda c, m, s: "one ally it can see within 30 feet teleports up to 30 feet to an unoccupied space it can see")
    add(r"return (?:it|~|this creature|this card) (?:from your graveyard )?to (?:its owner's hand|the battlefield)", "undying", lambda c, m, s: (
        "the creature returns to life at the start of its next turn with half its hit points (once per day)"))
    add(r"proliferate", "proliferate", lambda c, m, s: "each ally within 30 feet of it that has temporary hit points gains %s more" % c.dmg(0.2, 8))
    add(r"(?:that creature|~|it|this creature) fights? (?:target|up to one target|another target)", "fight", lambda c, m, s: (
        "the creature makes one melee attack against a creature within its reach: +%d to hit, %s %s damage on a "
        "hit" % (c.attack, c.dmg(s * 0.8), "bludgeoning")))
    add(r"return (?:target |a |up to one target )?(?:[\w-]+ )*?creature cards? from (?:your|a|an opponent's) graveyard to the battlefield|"
        r"cast (?:a |an )?(?:[\w-]+ )*?creature spells? from your graveyard",
        "reanimate", lambda c, m, s: (
            "one dead humanoid within 30 feet of it rises as an SRD Zombie under its control until that undead is "
            "destroyed or 24 hours pass"))
    add(r"return (?:target |a |up to one target |up to one )?(?:[\w-]+,? )*?(?:or )?(?:[\w-]+ )*?cards? (?:from your graveyard to (?:your hand|the battlefield)|in your graveyard)", "recall",
        lambda c, m, s: "the creature regains one expended use of one of its limited-use abilities")
    add(r"prevent (?:all |the next \d+ )?(?:combat )?damage", "prevent", lambda c, m, s: (
        "the damage the triggering attack or effect deals is reduced by %s" % c.dmg(s * 0.6)))
    add(r"(?:~|this creature) can't be blocked", "elusive", lambda c, m, s: (
        "the creature can move through the spaces of hostile creatures, and its movement doesn't provoke opportunity attacks"))
    add(r"creatures your opponents control get -(\d+)/-?(\d+)|creatures your opponents control lose", "dread", lambda c, m, s: (
        "hostile creatures within 30 feet of it have a -1 penalty to attack rolls"))
    add(r"((?:other )?(?:[a-z]+ )?creatures?|[a-z]+s) you control(?: with [^,.]*?)? get \+(\d+)/\+(\d+)", "anthem", lambda c, m, s: (
        "%s within 30 feet of it gain a +%d bonus to attack and damage rolls" % (
            _allies(m.group(1)), max(1, min(3, int(m.group(2)))))))
    add(r"(?:all ((?:other )?(?:[a-z]+ )?creatures|[a-z]+s)|(?:each )?((?:other )?(?:[a-z]+ )?creatures?|[a-z]+s) you control)"
        r"(?: with [^,.]*?)? (?:have|has|gain) (flying|haste|trample|vigilance|first strike|double strike|deathtouch|lifelink|menace|reach|hexproof|indestructible)",
        "lord", lambda c, m, s: "%s within 30 feet of it have %s" % (_allies(m.group(1) or m.group(2)), KW_5E[m.group(3)]))
    return E


def _allies(phrase: str) -> str:
    phrase = phrase.replace("other ", "").strip()
    if phrase in ("creatures", "creature"):
        return "allied creatures"
    if phrase.endswith(" creatures") or phrase.endswith(" creature"):
        return "allied %s creatures" % phrase.rsplit(" ", 1)[0]  # "snow creatures" -> allied snow creatures
    kind = phrase[:-1] if phrase.endswith("s") else phrase
    return "allied %ss" % kind


EFFECTS = _effects()
TITLES = {"regenerate": "Regeneration", "dread": "Dreadful Presence", "ready": "Ready", "relocate": "Reposition", "undying": "Undying",
          "proliferate": "Swell", "edict": "Grim Toll", "sunder": "Sundering", "consecrate": "Consecration",
          "bestow": "Blessing", "polymorph": "Twisting Curse", "damage": "%s Burst", "area": "%s Wave", "drain": "Life Drain", "heal": "Mending", "destroy": "Deathblow",
          "banish": "Banishing Glare", "bounce": "Displacement", "restrain": "Binding Glare", "control": "Domination",
          "counter": "Spell Break", "weaken": "Withering", "mill": "Mind Rot", "discard": "Mind Rot", "insight": "Insight",
          "grow": "Growth", "empower": "Empower Ally", "rally": "Rally", "fury": "Battle Fury", "surge": "Surge",
          "fight": "Pounce", "reanimate": "Raise the Fallen", "recall": "Recollection", "prevent": "Ward Off",
          "elusive": "Elusive", "anthem": "Inspiring Presence", "lord": "Commanding Presence"}
# Lines handled elsewhere (summons, transformation, cost reduction, CR) or with nothing to play at the table.
ELSEWHERE = re.compile(r"\bcreates?\b[^.]*\btokens?\b|\btransform|costs? \{?\w*\}? less|\benters (?:the battlefield )?tapped|"
                       r"power and toughness are|power is equal|toughness is equal|gets \+\d+/\+\d+ (?:as long as|for each)|"
                       r"enters with |you get \{e\}|\bas long as\b|^enchanted creature|becomes (?:colorless|the color)|can block (?:any number|an additional)|"
                       r"look at the top card of your library any time|deals \d+ damage to you\.?$|, you lose \d+ life\.?$|"
                       r"^at the beginning of the end step, sacrifice|^when you control no|"
                       r"gains flashback|sacrifice (?:~|this creature|it) unless|deals that much damage to you|"
                       r"enters with (?:a|an|one|two|three|x|\w+) [+-]1/[+-]1 counters?|^\d+/\d+$|^level |can't attack unless|"
                       r"^as long as|^threshold —|^during your turn|doesn't untap|can block only|counters? on (?:~|this creature)$|"
                       r"put an? (?!\+1/\+1|-1/-1)\w+ counter on (?:~|this creature)|return the exiled|cards exiled with|"
                       r"sacrifice the chosen|^this creature can't|^~ can't|"
                       r"can't block|attacks each (?:combat|turn) if able|as long as it's your turn|\bescape\b|"
                       r"^(?:flash|defender)$|this spell can't be countered|play with the top card", re.I)
MANA = re.compile(r"\badd \{|\badd (?:one|two|three|\w+) mana\b|^when you cast|^as an additional cost|kicked|"
                  r"enters prepared|can't be prevented|(?:^|, )(?:you )?mill (?:a|one|two|three|four|\w+) cards?\.?$|^you may have (?:~|this creature) enter as a copy|^as (?:~|this creature) enters, choose", re.I)
_TRIGGERS = [
    (r"^when(?:ever)? (?:~|this creature) (?:enters|is turned face up)|^when(?:ever)? (?:~|this creature) or another", "enters"),
    (r"^at the beginning of combat", "attacks"),
    (r"^whenever (?:~|this creature) becomes tapped", "attacks"),
    (r"^whenever (?:~|this creature) is dealt damage", "targeted"),
    (r"^whenever (?:~|this creature) blocks or becomes blocked|^whenever (?:~|this creature) blocks|^whenever (?:~|this creature) becomes blocked", "targeted"),
    (r"^at the beginning of (?:each of )?your (?:postcombat|second) main phase", "end"),
    (r"^at the beginning of (?:each of )?your (?:precombat |first )?main phase|^at the beginning of your draw step", "start"),
    (r"^when (?:~|this creature) is put into (?:a|your) graveyard", "dies"),
    (r"^whenever a player casts|^whenever an opponent casts", "foe casts"),
    (r"^whenever one or more (?:[\w-]+ )*?(?:creatures|[a-z]+s) you control deal combat damage", "hits"),
    (r"^whenever (?:a|another) (?:[\w-]+ )*?creature you control[^,]*? dies", "ally dies"),
    (r"^whenever (?:a|another) (?:[\w-]+ )*?creature you control[^,]*? enters", "ally arrives"),
    (r"^whenever (?:a|another) (?:[\w-]+ )*?creature you control attacks|^whenever you attack|"
     r"^whenever one or more (?:other )?(?:[\w-]+ )*?(?:creatures|[a-z]+s) you control attack", "attacks"),
    (r"^whenever (?:a|another) (?:[\w-]+ )*?creature you control deals combat damage", "hits"),
    (r"^when(?:ever)? (?:~|this creature) leaves the battlefield", "dies"),
    (r"^(?:landfall — )?whenever a land (?:you control )?enters", "start"),
    (r"^at the beginning of each (?:upkeep|end step|player's upkeep|opponent's upkeep)", "start"),
    (r"^when(?:ever)? (?:~|this creature) (?:attacks|attacks or blocks|blocks)", "attacks"),
    (r"^whenever (?:~|this creature) deals (?:combat )?damage", "hits"),
    (r"^when(?:ever)? (?:~|this creature) dies|^when (?:~|this creature) is put into a graveyard", "dies"),
    (r"^at the beginning of (?:your|each) (?:upkeep|turn|precombat main phase)", "start"),
    (r"^at the beginning of (?:your|each) end step", "end"),
    (r"^whenever (?:another|a|one or more other|one or more) (?:[\w-]+ )*?creatures? (?:you control )?dies", "ally dies"),
    (r"^whenever you cast", "you cast"),
    (r"^whenever an opponent casts", "foe casts"),
    (r"^whenever you gain life", "gain life"),
    (r"^whenever (?:another|a|one or more other|one or more) (?:[\w-]+ )*?creatures? (?:you control )?enters", "ally arrives"),
    (r"^whenever a creature you control (?:dies|is put into)", "ally dies"),
    (r"^whenever (?:a|another) (?:[\w-]+ )*?creature you control becomes the target", "targeted"),
    (r"^whenever (?:~|this creature) becomes blocked|^whenever (?:~|this creature) becomes the target", "targeted"),
]
SHARE = {"action": 0.6, "bonus action": 0.35, "enters": 0.5, "attacks": 0.25, "hits": 0.25, "dies": 0.6, "start": 0.2,
         "end": 0.2, "ally dies": 0.25, "you cast": 0.2, "foe casts": 0.3, "gain life": 0.2, "ally arrives": 0.2,
         "targeted": 0.3, "static": 0.0}


def ability_lines(card: dict) -> List[str]:
    """The front face's ability lines, reminder text and keyword-only lines removed, the card's name as '~'."""
    face = (card.get("card_faces") or [card])[0]
    text = re.sub(r"\([^)]*\)", "", face.get("oracle_text") or card.get("oracle_text") or "")
    name = (face.get("name") or card.get("name", "")).split(" // ")[0]
    if name:
        text = text.replace(name, "~").replace(name.split(",")[0], "~")
    kws = {k.lower() for k in card.get("keywords") or []}
    out = []
    for line in (l.strip() for l in text.split("\n")):
        if line.startswith(("•", "-")) and out:  # a mode of the line above ("choose one —")
            out[-1] += " " + line.lstrip("•- ")
            continue
        if not line:
            continue
        parts = [p.strip().lower() for p in line.split(",")]
        if all(any(p.startswith(k) for k in kws) for p in parts):
            continue  # keyword line: the keyword variants handle it
        out.append(line)
    return out


def _cost(cost: str) -> Tuple[str, str, str]:
    """(action type, usage tag, cost clause) for an activated ability's cost."""
    c = cost.lower()
    kind = "action" if "{t}" in c else "bonus action"
    clause = ""
    if re.search(r"sacrifice (?:~|this creature)", c):
        clause = "the creature dies, and "
    elif re.search(r"sacrifice (?:a|an|another|two) (?:[\w-]+ )*?creatures?", c):
        clause = "one willing allied creature within 5 feet of it drops to 0 hit points, and "
    elif re.search(r"sacrifice (?:a|an|another) (?:artifact|land|permanent|food|treasure|clue|enchantment)", c):
        clause = "it destroys one object it carries, and "
    elif m := re.search(r"pay (\d+) life", c):
        clause = "it takes %d necrotic damage, and " % (int(m.group(1)) * 2)
    tag = "1/Day" if "sacrifice" in c or "exile" in c else None
    mana = sum(int(x) if x.isdigit() else 1 for x in re.findall(r"\{(\d+|[wubrgcx])\}", c))
    if tag is None and mana >= 3:
        tag = "Recharge 5–6"
    return kind, tag or "", clause


def translate_line(line: str, ctx: Ctx, title_used: set) -> Optional[Tuple[str, str, str]]:
    """(field, html, form) for one ability line, or None when no rule covers it."""
    named = re.match(r"^([A-Z][^—:]{2,40}) — (.*)$", line)
    title, body = (named.group(1).strip(), named.group(2)) if named else (None, line)
    low = body.lower()
    form, trigger_text, effect = "static", "", low
    if m := re.match(r"^([^:\"]{1,80}?):\s*(.+)$", body):
        if re.search(r"\{|sacrifice|pay \d+ life|discard|exile|tap", m.group(1).lower()):
            form, (kind, tag, clause) = "activated", _cost(m.group(1))
            effect = m.group(2).lower()
    if form == "static":
        trig = next((t for rx, t in _TRIGGERS if re.match(rx, low)), None)
        if not trig and re.match(r"^(?:when|whenever)\b", low) and "," in low:
            cond = low.split(",", 1)[0]  # an unlisted trigger, read by its verb
            trig = ("hits" if re.search(r"deals? (?:combat )?damage", cond) else "attacks" if re.search(r"\battacks?\b", cond)
                    else "ally dies" if re.search(r"\bdies\b|put into a graveyard from the battlefield", cond)
                    else "ally arrives" if re.search(r"\benters?\b", cond) else "you cast" if re.search(r"\bcasts?\b", cond)
                    else "gain life" if "gain life" in cond else None)
        if trig:
            form, trigger_text = trig, low
            effect = low.split(",", 1)[1].strip() if "," in low else low
        elif re.match(r"^(?:when|whenever|at)\b", low):
            return None  # a trigger with no table moment
    share = SHARE["action" if form == "activated" and kind == "action" else "bonus action" if form == "activated" else form]
    hits = []
    for rx, key, fn in EFFECTS:
        mm = rx.search(effect)
        if mm:
            hits.append((mm.start(), key, fn, mm))
    if not hits:
        return None
    hits.sort(key=lambda h: h[0])
    if any(h[1] == "undying" for h in hits):  # the creature coming back: a death trait, whatever the shape
        title = title or TITLES["undying"]
        return "Traits", ("<property-block><h4>%s (1/Day).</h4><p>When the creature drops to 0 hit points, it returns to "
                          "life at the start of its next turn with half its hit points.</p></property-block>" % title), "dies"
    modal = "choose one" in effect or "choose two" in effect
    clauses = [fn(ctx, mm, share or 0.4) for _, key, fn, mm in hits[:3 if modal else 2]]
    key = hits[0][1]
    what = ("one of the following: " + "; or ".join(clauses)) if modal and len(clauses) > 1 else " and ".join(clauses)
    title = title or (TITLES[key] % ctx.dtype.title() if "%s" in TITLES[key] else TITLES[key])
    while title.lower() in title_used:
        title += " II" if not title.endswith(" II") else "I"
    title_used.add(title.lower())
    if form == "activated":
        head = "%s (%s)" % (title, tag) if tag else title
        verb = "As an action" if kind == "action" else "As a bonus action"
        text = "%s, %s%s." % (verb, clause, what)
        return "Actions", "<property-block><h4>%s.</h4><p>%s</p></property-block>" % (head, text[0].upper() + text[1:]), form
    lead = {"enters": "When the first round of combat begins, the creature can use its reaction so that ",
            "attacks": "When the creature attacks, ", "hits": "When the creature hits a creature with an attack (once per turn), ",
            "dies": "When the creature drops to 0 hit points, ", "start": "At the start of each of its turns, ",
            "end": "At the end of each of its turns, ",
            "ally dies": "When another creature within 30 feet of it dies, the creature can use its reaction so that ",
            "you cast": "When the creature or an ally within 30 feet of it casts a spell (once per round), ",
            "foe casts": "When a hostile creature within 60 feet of it casts a spell, the creature can use its reaction so that ",
            "gain life": "When the creature regains hit points (once per turn), ",
            "ally arrives": "When an ally of the creature appears within 30 feet of it (once per round), ",
            "targeted": "When a creature targets it with an attack or spell, the creature can use its reaction so that ",
            "static": ""}[form]
    reaction = form in ("enters", "ally dies", "foe casts", "targeted")
    text = lead + what + "."
    head = "%s (Reaction)" % title if reaction else title
    if form == "static" and key == "reanimate":  # "you may cast Zombies from your graveyard": a daily rite
        return "Actions", "<property-block><h4>%s (1/Day).</h4><p>As an action, %s.</p></property-block>" % (title, what), form
    if form == "static" and key not in ("anthem", "lord", "elusive", "dread"):
        return None  # a static line that is not an aura or evasion reads as a one-off effect: no rule
    text = text[0].upper() + text[1:]
    field = "Actions" if reaction else "Traits"
    return field, "<property-block><h4>%s.</h4><p>%s</p></property-block>" % (head, text), form


def translate(card: dict, ctx: Ctx) -> Dict:
    """{"blocks": [(field, html, line)], "lines": n ability lines, "done": translated or handled elsewhere,
    "missing": [lines with no rule]}"""
    used, blocks, missing, done, spells = set(), [], [], 0, []
    lines = [l for l in ability_lines(card) if not MANA.search(l)]
    for line in lines:
        if ELSEWHERE.search(line):
            done += 1
            continue
        got = translate_line(line, ctx, used)
        if got and re.search(r"<h4>Insight\b", got[1]):
            spells.append(line)  # card draw / tutoring: the spell variants (Legend Lore, Augury...) read it better
            done += 1
        elif got:
            blocks.append((got[0], got[1], line))
            done += 1
        else:
            missing.append(line)
    return {"blocks": blocks, "lines": len(lines), "done": done, "missing": missing, "pattern": missing + spells}


if __name__ == "__main__":
    c = Ctx(30, 15, 7, "necrotic")
    geralf = translate({"name": "Geralf, Stitcher Visionary", "oracle_text": "Zombies you control have flying.\n"
                        "{2}{U}, {T}: Exile target creature card from your graveyard that was put there from anywhere "
                        "this turn. Create a tapped token that's a copy of it."}, c)
    assert "allied zombies within 30 feet of it have a flying speed" in geralf["blocks"][0][1].lower(), geralf
    qb = translate({"name": "Questing Beast", "keywords": ["Vigilance", "Deathtouch", "Haste"], "oracle_text":
                    "Vigilance, deathtouch, haste\n~ can't be blocked by creatures with power 2 or less.\n"
                    "Whenever ~ deals combat damage to an opponent, it deals that much damage to target planeswalker that player controls."}, c)
    assert qb["lines"] == 2 and qb["done"] == 2, qb
    burn = translate_line("{1}{R}, {T}: ~ deals 2 damage to any target.", c, set())
    assert burn[0] == "Actions" and "As an action" in burn[1] and "Recharge" not in burn[1], burn  # 2 mana: at will
    etb = translate_line("When ~ enters, target opponent loses 2 life and you gain 2 life.", c, set())
    assert "(Reaction)" in etb[1] and "necrotic" in etb[1] and "regains" in etb[1], etb
    sac = translate_line("Sacrifice another creature: ~ gets +2/+2 until end of turn.", c, set())
    assert "As a bonus action, one willing allied creature" in sac[1] and "(1/Day)" in sac[1], sac
    assert translate_line("This creature has haste.", c, set()) is None  # self keyword, not an aura
    assert "allied slivers" in translate_line("All Slivers have first strike.", c, set())[1].lower()
    print("translate ok")
