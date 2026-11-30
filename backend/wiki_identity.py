"""What the MTG Wiki says a card *is*: a class (ROLES key) and a body (BODIES key) from the page intro.

"Gisa Cecani is a black-aligned necromancer from Innistrad" -> Warlock; "Ulamog ... is one of the
three Eldrazi titans" -> Eldrazi. Only the identity clause counts (after "is a/an/the/one of", up to
the first comma, period or relative clause), so "rivalry with her twin brother" or "the merfolk sea
god" never name the creature. An embedding match of the clause against short
class descriptions was tried and dropped: bge-small put Krenko's "goblin warrior" nearest Warlock and
Emrakul's "Eldrazi titan" nearest Druid, so only the words count.
The wiki text is matched locally and never published (CC BY-NC-SA).
"""

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from type_map import BODIES, ROLES

ROOT = Path(__file__).resolve().parent.parent
LORE = ROOT / "data" / "wiki" / "lore.json"
PAGES = ROOT / "data" / "wiki" / "pages.json"

# Wiki words for a class that the type line spells differently.
ROLE_WORDS = {
    "necromancer": "Warlock", "witch": "Warlock", "hexer": "Warlock", "lich": "Warlock",
    "mage": "Wizard", "archmage": "Wizard", "magus": "Wizard", "sorceress": "Sorcerer",
    "priest": "Cleric", "priestess": "Cleric", "oracle": "Cleric", "prophet": "Cleric", "hierophant": "Cleric",
    "thief": "Rogue", "spy": "Rogue", "smuggler": "Rogue", "burglar": "Rogue", "spymaster": "Rogue", "crime lord": "Rogue",
    "lord": "Noble", "lady": "Noble", "king": "Noble", "queen": "Noble", "emperor": "Noble", "empress": "Noble",
    "ruler": "Noble", "guildmaster": "Noble", "aristocrat": "Noble", "prince": "Noble", "princess": "Noble",
    "general": "Knight", "commander": "Knight", "captain": "Knight",
    "inventor": "Artificer", "engineer": "Artificer", "tinkerer": "Artificer",
    "hunter": "Ranger", "huntress": "Ranger", "tracker": "Ranger",
    "gladiator": "Warrior", "fighter": "Warrior", "champion": "Warrior",
    "musician": "Bard", "performer": "Bard", "poet": "Bard",
}
# What the intro says the creature does -> one SRD block it earns (necromancers raise zombies in the converter).
WIKI_TRAITS = {
    "assassin": ("Assassin", "Assassinate."),
    "thief": ("Spy", "Cunning Action."), "spy": ("Spy", "Cunning Action."), "smuggler": ("Spy", "Cunning Action."),
    "general": ("Knight", "Leadership (Recharges after a Short or Long Rest)."),
    "commander": ("Knight", "Leadership (Recharges after a Short or Long Rest)."),
    "warlord": ("Knight", "Leadership (Recharges after a Short or Long Rest)."),
    "priest": ("Priest", "Divine Eminence."), "priestess": ("Priest", "Divine Eminence."),
    "hunter": ("Scout", "Keen Hearing and Sight."), "huntress": ("Scout", "Keen Hearing and Sight."),
    "gladiator": ("Gladiator", "Brute."), "champion": ("Gladiator", "Brute."), "berserker": ("Berserker", "Reckless."),
    "pirate": ("Pirate Captain", "Captain's Charm (Bonus Action)."),
    "scholar": ("Sphinx of Lore", "Inscrutable."), "sage": ("Sphinx of Lore", "Inscrutable."),
}
# Words that make a caster a different caster: a "necromancer" Wizard casts a warlock's list.
SPECIALIST = {"necromancer", "witch", "hexer", "lich"}

_CLAUSE = re.compile(r"\b(?:is|was) (?:a|an|the|one of the [\w-]+|one of)\s+(.*?)(?:[.,;:(]| who\b| whose\b| that\b| which\b| from\b| at\b| of the plane\b|$)")


def identity_clause(lore: str) -> str:
    m = _CLAUSE.search(lore or "")
    return m.group(1).lower() if m else ""


def _word(clause: str, words) -> Optional[str]:
    hits = [(m.start(), w) for w in words for m in [re.search(r"\b%ss?\b" % re.escape(w.lower()), clause)] if m]
    return min(hits)[1] if hits else None


def trait(clause: str) -> Optional[Tuple[str, Tuple[str, str]]]:
    """(word, (monster, block)) for the first WIKI_TRAITS word in the identity clause."""
    w = _word(clause, list(WIKI_TRAITS))
    return (w, WIKI_TRAITS[w]) if w else None


def specialist(clause: str) -> bool:
    return _word(clause, SPECIALIST) is not None


def lexical(clause: str) -> Tuple[Optional[str], Optional[str]]:
    """(ROLES key, BODIES key) named by the clause's words, first mention wins."""
    w = _word(clause, list(ROLES) + list(ROLE_WORDS))
    role = ROLE_WORDS.get(w, w) if w else None
    return role, _word(clause, list(BODIES))


def page_title(card: dict, pages: dict, character) -> Optional[str]:
    name = card.get("name", "").split(" // ")[0]
    if pages.get(name):
        return pages[name].split("#")[0]
    return character(card) if "Legendary" in card.get("type_line", "") else None


def identities(cards: List[dict], character) -> Dict[str, Tuple[Optional[str], Optional[str], str]]:
    """{card key: (role, body, clause)} for cards whose wiki intro names an identity."""
    if not LORE.exists() or not PAGES.exists():
        return {}
    lore, pages = json.loads(LORE.read_text(encoding="utf-8")), json.loads(PAGES.read_text(encoding="utf-8"))
    out = {}
    for c in cards:
        title = page_title(c, pages, character)
        clause = identity_clause(lore.get(title) or "") if title else ""
        if not clause:
            continue
        role, body = lexical(clause)
        out[c.get("oracle_id") or c.get("name")] = (role, body, clause)
    return out


if __name__ == "__main__":
    assert identity_clause("Gisa Cecani is a black-aligned necromancer from Innistrad. She has a twin.") == "black-aligned necromancer"
    assert lexical("black-aligned necromancer") == ("Warlock", None)
    assert lexical(identity_clause("Krenko is a guildless goblin warrior who lives on Ravnica.")) == ("Warrior", "Goblin")
    assert lexical(identity_clause('Ulamog, the "Infinite Gyre" is one of the three Eldrazi titans and the monstrosity whose name came to be known as the merfolk sea god Ula.'))[1] == "Eldrazi"
    assert lexical(identity_clause("Gonti is an aetherborn former crime lord who presided over the Night Market.")) == ("Rogue", "Aetherborn")
    assert trait("veteran gladiator of the arena")[1][0] == "Gladiator" and trait("a merfolk") is None
    print("wiki_identity ok")
