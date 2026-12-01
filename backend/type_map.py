"""MTG subtype -> D&D 5e building blocks.

BODIES: creature types (what the thing physically is).
ROLES:  class/profession subtypes (the combat kit it fights with).

Body fields:
  base      exact key of the processed base-monster dict, or None (build from natural/kind)
  kind      5e creature type
  size      natural size, None = keep base's
  scales    True when size should follow P/T (engine decides)
  humanoid  True = sapient biped; base only feeds senses/speed/trait, ROLE supplies the kit
  folk      True = MTG uses the type both for animals and for animal-folk (Cat Soldier = leonin,
            Bird Soldier = aven, Elephant Cleric = loxodon...). Treat as humanoid when a ROLE is present.
  overlay   True = modifier type that rides on another body (Phyrexian)
  natural   [(attack name, damage type)] used when no base / no role weapon
  damage    signature damage type; by_color optionally overrides per MTG color letter
  senses / speed: override strings ("" = keep base's / engine default)
  trait     optional [donor monster, block title]: a real SRD / Tome of Beasts block (see TRAIT_DONORS)
Spells are SRD 5.1 only (so no hex / armor of agathys / hunger of hadar: not in the SRD).
"""

SIZES = {"Tiny", "Small", "Medium", "Large", "Huge", "Gargantuan"}


def B(base, kind, size=None, natural=(), damage=None, senses="", speed="", trait=None, **extra):
    d = {"base": base, "kind": kind, "size": size, "humanoid": False, "natural": list(natural),
         "damage": damage, "senses": senses, "speed": speed, "trait": trait}
    d.update(extra)
    return d


def H(base, size="Medium", trait=None, senses="", speed="", damage=None, kind="humanoid",
      natural=(("Unarmed Strike", "bludgeoning"),), **extra):
    """Sapient humanoid race: the ROLE supplies weapons/spells."""
    return B(base, kind, size, natural, damage, senses, speed, trait, humanoid=True, **extra)


BITE = ("Bite", "piercing")
CLAW = ("Claw", "slashing")
SLAM = ("Slam", "bludgeoning")
ELEMENT_COLORS = {"W": "radiant", "U": "cold", "B": "necrotic", "R": "fire", "G": "thunder"}

BODIES = {
    # --- humanoid races -------------------------------------------------
    "Human": H(None),
    "Elf": H(None, senses="darkvision 60 ft."),
    "Vedalken": H(None),
    "Viashino": H("Lizardfolk", natural=[BITE]),
    "Aetherborn": H(None, senses="darkvision 60 ft.", damage="necrotic"),
    "Goblin": H("Goblin", size="Small"),
    "Centaur": H("Centaur", size="Large", speed="50 ft."),
    "Loxodon": H(None),
    "Merfolk": H("Merfolk", speed="10 ft., swim 40 ft."),
    "Minotaur": H("Minotaur", size="Large", natural=[("Gore", "piercing")]),
    "Kor": H(None),
    "Kithkin": H(None, size="Small"),
    "Dwarf": H(None, senses="darkvision 60 ft.", speed="25 ft."),
    "Orc": H("Orc", senses="darkvision 60 ft."),
    "Gnome": H("Deep Gnome (Svirfneblin)", size="Small"),
    "Kobold": H("Kobold", size="Small"),
    "Mutant": H(None, damage="acid"),
    "Giant": H("Stone Giant", size="Huge", kind="giant", scales=True, natural=[SLAM, ("Rock", "bludgeoning")]),
    "Ogre": H("Ogre", size="Large", kind="giant"),
    "Cyclops": B(None, "giant", "Huge", [SLAM, ("Rock", "bludgeoning")]),
    "Troll": B("Troll", "giant", "Large", [BITE, CLAW]),
    "Faerie": H("Sprite", size="Tiny", kind="fey", speed="10 ft., fly 40 ft."),
    "Shapeshifter": H("Doppelganger", kind="monstrosity"),
    "Werewolf": H("Werewolf, Hybrid Form", natural=[BITE, CLAW]),
    "Vampire": H("Vampire Spawn", kind="undead", damage="necrotic", natural=[BITE]),
    "Djinn": H("Djinni", size="Large", kind="elemental", damage="thunder"),
    # --- divine / celestial --------------------------------------------
    "Angel": H("Deva", kind="celestial", scales=True, damage="radiant"),
    "Archon": H(None, size="Large", kind="celestial", damage="radiant", senses="truesight 60 ft.", speed="30 ft., fly 60 ft."),
    # An aspect or projection of a larger power (MTG Wiki): its colour says which power, so the SRD base
    # (BASE_BY_COLOR), creature type and damage follow the colour. It outranks Spirit (Shadowmoor's spirit
    # avatars are no undead); a Dragon or Dinosaur Avatar keeps that shape.
    "Avatar": B(None, "celestial", None, [SLAM], "radiant", "truesight 60 ft.", scales=True, outranks=["Spirit"],
                by_color={"W": "radiant", "U": "lightning", "B": "necrotic", "R": "fire", "G": "thunder"},
                kind_by_color={"B": "fiend", "R": "elemental", "G": "elemental"},
                alignment_by_color={"W": "lawful good", "U": "lawful neutral", "B": "neutral evil", "R": "chaotic neutral",
                                    "G": "neutral"}),
    "God": H(None, size="Huge", kind="celestial", scales=True, damage="radiant", senses="truesight 120 ft."),
    "Nephilim": B(None, "celestial", "Huge", [SLAM], "psychic"),
    "Lammasu": B(None, "celestial", "Large", [CLAW], "radiant"),
    "Sphinx": B("Sphinx of Lore", "monstrosity", "Large", [CLAW], "psychic"),  # SRD 5.2; colour picks below
    "Pegasus": B("Pegasus", "celestial", "Large", [("Hooves", "bludgeoning")]),
    "Unicorn": B("Unicorn", "celestial", "Large", [("Horn", "piercing"), ("Hooves", "bludgeoning")], "radiant"),
    "Phoenix": B(None, "elemental", "Large", [("Talons", "slashing")], "fire"),
    "Praetor": H(None, size="Large", kind="aberration", damage="poison"),
    "Phyrexian": B(None, "construct", None, [CLAW], "poison", overlay=True),
    # --- fiends ---------------------------------------------------------
    "Demon": B(None, "fiend", "Large", [CLAW, ("Horns", "piercing")], "fire", "darkvision 120 ft.", "30 ft., fly 60 ft.", scales=True, by_color={"B": "necrotic", "R": "fire"}),
    "Devil": B("Imp", "fiend", "Small", [CLAW], "fire", "darkvision 60 ft."),
    "Imp": B("Imp", "fiend", "Tiny", [("Sting", "piercing")], "poison"),
    "Nightmare": B("Nightmare", "fiend", "Large", [("Hooves", "bludgeoning")], "fire"),
    "Hellion": B(None, "monstrosity", "Large", [("Mandibles", "piercing")], "fire", "tremorsense 60 ft.", "40 ft., burrow 20 ft.", ("Molten Body", "A creature that touches this creature or hits it with a melee attack takes 1d6 fire damage.")),
    "Thrull": B(None, "monstrosity", "Medium", [CLAW], "necrotic"),
    "Homunculus": B("Homunculus", "construct", "Tiny", [BITE], "poison"),
    # --- undead / spirits ----------------------------------------------
    "Zombie": B("Zombie", "undead", "Medium", [SLAM], "necrotic"),
    "Skeleton": B("Skeleton", "undead", "Medium", [CLAW], "necrotic"),
    "Spirit": B("Specter", "undead", None, [("Ghostly Touch", "cold")], "cold", scales=True, by_color={"W": "radiant", "B": "necrotic"}),
    "Specter": B("Specter", "undead", "Medium", [("Life Drain", "necrotic")], "necrotic"),
    "Shade": B("Shadow", "undead", "Medium", [("Shadow Touch", "necrotic")], "necrotic"),
    "Horror": B(None, "aberration", None, [BITE, CLAW], "psychic", scales=True),
    # --- aberrations / eldritch ----------------------------------------
    "Eldrazi": B("Gibbering Mouther", "aberration", None, [("Tendril", "bludgeoning")], "force", "blindsight 60 ft.", scales=True, by_color={"C": "force", "U": "psychic"}),
    "Eye": B(None, "aberration", "Small", [("Gaze", "psychic")], "psychic", "darkvision 120 ft.", "0 ft., fly 30 ft. (hover)"),
    "Illusion": B(None, "illusion", "Medium", [("Phantasmal Strike", "psychic")], "psychic"),
    "Weird": B(None, "elemental", "Medium", [SLAM], "lightning", by_color={"R": "fire", "U": "cold", "B": "acid", "G": "thunder", "W": "radiant"}),
    "Fractal": B(None, "elemental", None, [SLAM], "force", scales=True),
    "Elemental": B(None, "elemental", None, [SLAM], "fire", "darkvision 60 ft.", scales=True, by_color=ELEMENT_COLORS),
    "Ooze": B("Ochre Jelly", "ooze", None, [("Pseudopod", "bludgeoning")], "acid", scales=True),
    # --- dragons / big monsters ----------------------------------------
    "Dragon": B(None, "dragon", None, [BITE, CLAW], "fire", scales=True, by_color={"W": "cold", "U": "lightning", "B": "acid", "R": "fire", "G": "poison"}),
    "Drake": B(None, "dragon", "Medium", [BITE, CLAW], "fire", by_color={"W": "cold", "U": "lightning", "B": "acid", "R": "fire", "G": "poison"}),
    "Hydra": B("Hydra", "monstrosity", None, [BITE], "poison", scales=True),
    "Wurm": B("Purple Worm", "monstrosity", None, [BITE], "acid", scales=True),
    "Leviathan": B("Kraken", "monstrosity", None, [SLAM], "bludgeoning", scales=True),
    "Kraken": B("Kraken", "monstrosity", None, [("Tentacle", "bludgeoning")], "lightning", scales=True),
    "Serpent": B(None, "monstrosity", "Huge", [BITE, ("Constrict", "bludgeoning")], "cold", speed="10 ft., swim 50 ft.", scales=True),
    "Dinosaur": B("Tyrannosaurus Rex", "beast", None, [BITE], "piercing", scales=True),
    "Basilisk": B("Basilisk", "monstrosity", "Medium", [BITE], "poison"),
    "Gorgon": B("Medusa", "monstrosity", "Medium", [("Snake Hair", "poison")], "poison"),  # MTG gorgons are snake-haired, not bulls
    "Gargoyle": B("Gargoyle", "elemental", "Medium", [BITE, CLAW], "bludgeoning"),
    "Griffin": B("Griffon", "monstrosity", "Large", [("Beak", "piercing"), CLAW]),
    "Wall": B(None, "construct", "Large", [SLAM], "bludgeoning"),
    # --- constructs ------------------------------------------------------
    "Construct": B("Animated Armor", "construct", None, [SLAM], "bludgeoning", scales=True),
    "Golem": B("Stone Golem", "construct", None, [SLAM], "bludgeoning", scales=True),
    "Thopter": B(None, "construct", "Tiny", [("Blade Wing", "slashing")], speed="0 ft., fly 60 ft."),
    "Myr": B("Animated Armor", "construct", "Small", [SLAM], senses="darkvision 60 ft."),
    # --- plants / fungi --------------------------------------------------
    "Plant": B("Awakened Shrub", "plant", None, [("Vine", "bludgeoning")], "poison", scales=True),
    "Fungus": B("Violet Fungus", "plant", None, [("Spore Touch", "poison")], "poison", scales=True),
    "Saproling": B("Awakened Shrub", "plant", "Small", [SLAM], "poison"),
    "Treefolk": B("Treant", "plant", None, [SLAM], "bludgeoning", scales=True),
    "Dryad": B("Dryad", "fey", "Medium", [("Club", "bludgeoning")], "poison"),
    # --- beasts ----------------------------------------------------------
    "Beast": B(None, "beast", None, [BITE, CLAW], scales=True),
    "Insect": B("Giant Wasp", "beast", None, [("Sting", "piercing")], "poison", scales=True),
    "Spider": B("Giant Spider", "beast", None, [BITE], "poison", scales=True),
    "Scorpion": B("Giant Scorpion", "beast", None, [("Claw", "bludgeoning"), ("Sting", "piercing")], "poison", scales=True),
    "Worm": B(None, "beast", None, [BITE], "acid", scales=True),
    "Leech": B(None, "beast", "Small", [("Blood Drain", "piercing")], "necrotic", speed="10 ft., swim 30 ft."),
    "Lizard": B("Giant Lizard", "beast", None, [BITE], folk=True),
    "Salamander": B(None, "beast", "Small", [BITE], "cold", speed="20 ft., swim 30 ft.", folk=True),  # MTG salamanders are amphibians, not fire snakes
    "Crocodile": B("Crocodile", "beast", None, [BITE], scales=True),
    "Snake": B("Giant Poisonous Snake", "beast", None, [BITE], "poison", folk=True),
    "Frog": B("Giant Frog", "beast", None, [BITE], folk=True),
    "Turtle": B("Archelon", "beast", None, [BITE], scales=True),  # SRD 5.2
    "Fish": B("Quipper", "beast", None, [BITE], scales=True),
    "Shark": B("Hunter Shark", "beast", None, [BITE], scales=True),
    "Octopus": B("Giant Octopus", "beast", None, [("Tentacles", "bludgeoning")], scales=True, folk=True),
    "Squid": B("Giant Octopus", "beast", None, [("Tentacles", "bludgeoning")], scales=True),
    "Jellyfish": B(None, "beast", None, [("Sting", "poison")], "poison"),
    "Starfish": B(None, "beast", "Small", [("Grasping Arms", "bludgeoning")], "acid", speed="10 ft., swim 20 ft."),
    "Crab": B("Giant Crab", "beast", None, [("Claw", "bludgeoning")], scales=True),
    "Rat": B("Giant Rat", "beast", "Small", [BITE], folk=True),
    "Mole": B(None, "beast", "Small", [CLAW], senses="blindsight 30 ft.", speed="20 ft., burrow 20 ft.", folk=True),
    "Squirrel": B(None, "beast", "Tiny", [BITE], speed="20 ft., climb 30 ft.", folk=True),
    "Bat": B("Bat", "beast", None, [BITE], folk=True),
    "Bird": B("Eagle", "beast", None, [("Talons", "slashing")], folk=True),
    "Cat": B("Panther", "beast", None, [BITE, CLAW], folk=True),  # leonin when paired with a ROLE
    "Dog": B("Mastiff", "beast", "Medium", [BITE], folk=True),
    "Wolf": B("Wolf", "beast", "Medium", [BITE]),
    "Boar": B("Boar", "beast", "Medium", [("Tusk", "slashing")], folk=True),
    "Bear": B("Brown Bear", "beast", "Large", [BITE, CLAW], folk=True),
    "Ape": B("Giant Ape", "beast", "Large", [("Fist", "bludgeoning")], scales=True, folk=True),
    "Elephant": B("Elephant", "beast", "Huge", [("Gore", "piercing"), ("Stomp", "bludgeoning")], folk=True),  # loxodon when paired with a ROLE
    "Rhino": B("Rhinoceros", "beast", "Large", [("Gore", "piercing")], folk=True),
    "Elk": B("Elk", "beast", "Large", [("Antlers", "piercing"), ("Hooves", "bludgeoning")], folk=True),
    "Antelope": B("Deer", "beast", "Medium", [("Horns", "piercing")]),
    "Horse": B("Riding Horse", "beast", "Large", [("Hooves", "bludgeoning")]),
    "Camel": B("Camel", "beast", "Large", [BITE]),
    "Goat": B("Goat", "beast", "Medium", [("Ram", "bludgeoning")], folk=True),
    "Sheep": B("Goat", "beast", "Medium", [("Ram", "bludgeoning")]),
}


def R(base, ability, weapon, caster=None, cantrips=(), spells=None, trait=None):
    return {"base": base, "ability": ability, "weapon": weapon, "caster": caster,
            "cantrips": list(cantrips), "spells": spells or {}, "trait": trait}


WIZARD_SPELLS = {1: ["magic missile", "shield", "mage armor"], 2: ["misty step", "scorching ray", "hold person"],
                 3: ["counterspell", "fireball", "lightning bolt"], 4: ["greater invisibility", "ice storm"],
                 5: ["cone of cold", "wall of force"]}

ROLES = {
    "Soldier": R("Veteran", "STR", ("Spear", "piercing")),
    "Warrior": R("Tribal Warrior", "STR", ("Greataxe", "slashing")),
    "Knight": R("Knight", "STR", ("Longsword", "slashing")),
    "Berserker": R("Berserker", "STR", ("Greataxe", "slashing")),
    "Barbarian": R("Berserker", "STR", ("Greataxe", "slashing")),
    "Samurai": R("Veteran", "STR", ("Longsword", "slashing")),
    "Mercenary": R("Thug", "STR", ("Longsword", "slashing")),
    "Pirate": R("Pirate", "DEX", ("Scimitar", "slashing")),
    "Rogue": R("Spy", "DEX", ("Shortsword", "piercing")),
    "Assassin": R("Assassin", "DEX", ("Shortsword", "piercing")),
    "Ninja": R("Spy", "DEX", ("Shortsword", "slashing")),
    "Scout": R("Scout", "DEX", ("Longbow", "piercing")),
    "Archer": R("Scout", "DEX", ("Longbow", "piercing")),
    "Ranger": R("Scout", "WIS", ("Longbow", "piercing"), "ranger", (), {1: ["hunter's mark", "cure wounds", "speak with animals"], 2: ["pass without trace", "spike growth"], 3: ["conjure animals", "wind wall"], 4: ["freedom of movement", "locate creature"], 5: ["commune with nature", "tree stride"]}),
    "Pilot": R(None, "DEX", ("Hand Crossbow", "piercing")),
    "Detective": R("Spy", "INT", ("Rapier", "piercing")),
    "Citizen": R("Commoner", "STR", ("Club", "bludgeoning")),
    "Peasant": R("Commoner", "STR", ("Pitchfork", "piercing")),
    "Minion": R("Thug", "STR", ("Club", "bludgeoning")),
    "Noble": R("Noble", "CHA", ("Rapier", "piercing"), "bard", ["vicious mockery", "message"], {1: ["command", "charm person"], 2: ["suggestion", "enthrall"]}),
    # GGtR: advokists and other Azorius/Orzhov counsellors are mages, not rapier-armed nobles.
    "Advisor": R(None, "INT", ("Dagger", "piercing"), "wizard", ["message", "mage hand"], {1: ["command", "charm person", "comprehend languages"], 2: ["suggestion", "detect thoughts", "calm emotions"], 3: ["tongues", "sending"], 4: ["compulsion"], 5: ["dominate person", "geas"]}),
    "Elder": R(None, "WIS", None),
    "Monk": R(None, "WIS", ("Unarmed Strike", "bludgeoning")),
    "Wizard": R("Mage", "INT", ("Quarterstaff", "bludgeoning"), "wizard", ["fire bolt", "ray of frost", "mage hand"], WIZARD_SPELLS),
    "Sorcerer": R("Mage", "CHA", ("Dagger", "piercing"), "sorcerer", ["fire bolt", "shocking grasp", "acid splash"], {1: ["magic missile", "shield", "thunderwave"], 2: ["scorching ray", "mirror image", "misty step"], 3: ["fireball", "haste", "lightning bolt"], 4: ["polymorph", "wall of fire"], 5: ["cone of cold", "telekinesis"]}),
    "Warlock": R(None, "CHA", ("Dagger", "piercing"), "warlock", ["eldritch blast", "chill touch", "minor illusion"], {1: ["charm person", "expeditious retreat", "protection from evil and good"], 2: ["hold person", "darkness", "misty step"], 3: ["fear", "vampiric touch", "counterspell"], 4: ["banishment", "blight", "dimension door"], 5: ["hold monster", "contact other plane"]}),
    "Artificer": R(None, "INT", ("Light Crossbow", "piercing"), "wizard", ["mending", "shocking grasp", "fire bolt"], {1: ["shield", "grease", "identify"], 2: ["heat metal", "magic weapon", "web"], 3: ["haste", "glyph of warding", "protection from energy"], 4: ["fabricate", "stoneskin"], 5: ["animate objects", "creation"]}),
    "Bard": R(None, "CHA", ("Rapier", "piercing"), "bard", ["vicious mockery", "dancing lights", "minor illusion"], {1: ["healing word", "hideous laughter", "charm person"], 2: ["heat metal", "suggestion", "shatter"], 3: ["hypnotic pattern", "fear", "sending"], 4: ["confusion", "greater invisibility"], 5: ["dominate person", "mass cure wounds"]}),
    "Cleric": R("Priest", "WIS", ("Mace", "bludgeoning"), "cleric", ["sacred flame", "guidance", "spare the dying"], {1: ["bless", "cure wounds", "guiding bolt", "shield of faith"], 2: ["spiritual weapon", "hold person", "aid"], 3: ["spirit guardians", "revivify", "mass healing word"], 4: ["guardian of faith", "death ward"], 5: ["flame strike", "mass cure wounds"]}),
    "Paladin": R("Knight", "CHA", ("Longsword", "slashing"), "paladin", [], {1: ["bless", "divine favor", "shield of faith"], 2: ["aid", "magic weapon", "find steed"], 3: ["revivify", "daylight"], 4: ["banishment", "death ward"], 5: ["dispel evil and good", "raise dead"]}),
    "Druid": R("Druid", "WIS", ("Quarterstaff", "bludgeoning"), "druid", ["shillelagh", "produce flame", "druidcraft"], {1: ["entangle", "cure wounds", "faerie fire"], 2: ["barkskin", "moonbeam", "flame blade"], 3: ["call lightning", "conjure animals", "plant growth"], 4: ["giant insect", "polymorph"], 5: ["insect plague", "tree stride"]}),
    "Shaman": R("Druid", "WIS", ("Spear", "piercing"), "druid", ["produce flame", "guidance", "shillelagh"], {1: ["thunderwave", "fog cloud", "cure wounds"], 2: ["flaming sphere", "gust of wind", "heat metal"], 3: ["call lightning", "sleet storm", "wind wall"], 4: ["conjure minor elementals", "ice storm", "wall of fire"], 5: ["conjure elemental", "commune with nature"]}),
}


# Bodies whose SRD base depends on colour (first match in card colour order R, U, G, W, B).
BASE_BY_COLOR = {
    # SRD 5.2 additions: Ixalan's dinosaurs and the three sphinxes by colour.
    "Dinosaur": {"R": "Allosaurus", "W": "Ankylosaurus", "U": "Pteranodon"},
    "Sphinx": {"W": "Sphinx of Valor", "B": "Sphinx of Wonder"},
    "Avatar": {"W": "Deva", "U": "Djinni", "B": "Nalfeshnee", "R": "Efreeti", "G": "Treant",
               "C": "Stone Giant"},  # colourless: the Archaics, giant wise beings of Arcavios
    "Elemental": {"R": "Fire Elemental", "U": "Water Elemental", "G": "Earth Elemental", "W": "Air Elemental", "B": "Earth Elemental"},
}
# Humanoid races with no class subtype borrow a plain SRD humanoid instead of fighting with bare fists.
RACE_DEFAULT = {"Human": "Guard", "Dwarf": "Guard", "Elf": "Scout", "Kor": "Scout", "Kithkin": "Guard"}


# Frequent MTG types that used to fall back to vector retrieval (which gave a fox a hippogriff's beak).
CLAW, TAIL, GORE, SLAM = ("Claw", "slashing"), ("Tail", "bludgeoning"), ("Gore", "piercing"), ("Slam", "bludgeoning")
BODIES.update({
    "Sliver": B(None, "monstrosity", "Medium", [("Barbed Tail", "piercing"), CLAW]),
    "Drone": B("Gibbering Mouther", "aberration", scales=True),
    "Processor": B("Gibbering Mouther", "aberration", scales=True),
    "Kavu": B("Giant Lizard", "monstrosity", scales=True),
    "Fox": B("Jackal", "beast", "Small"),
    "Scarecrow": B("Animated Armor", "construct", "Medium"),
    "Robot": B("Animated Armor", "construct", scales=True),
    "Assembly-Worker": B("Animated Armor", "construct", "Medium"),
    "Juggernaut": B("Stone Golem", "construct", "Large"),
    "Toy": B("Flying Sword", "construct", "Small"),
    "Rabbit": B("Weasel", "beast", "Tiny"),
    "Mouse": B("Rat", "beast", "Tiny"),
    "Otter": B("Weasel", "beast", "Small"),
    "Raccoon": B("Badger", "beast", "Small"),
    "Wolverine": B("Giant Badger", "beast", "Medium"),
    "Monkey": B("Baboon", "beast", "Small"),
    "Ox": B("Draft Horse", "beast", "Large"),
    "Mount": B("Riding Horse", "beast", "Large"),
    "Whale": B("Killer Whale", "beast", scales=True),
    "Yeti": B("Polar Bear", "monstrosity", "Large"),
    "Siren": B("Harpy", "monstrosity", "Medium"),
    "Efreet": B("Efreeti", "elemental", "Large", damage="fire"),
    "Nymph": B("Dryad", "fey", "Medium"),
    "Ouphe": B("Sprite", "fey", "Small"),
    "Kirin": B("Pegasus", "celestial", "Large"),
    "Hag": B("Green Hag", "fey", "Medium"),
    "Gremlin": B("Kobold", "fey", "Small"),
    "Nightstalker": B("Shadow", "undead", "Medium", damage="necrotic"),
    "Lhurgoyf": B(None, "monstrosity", scales=True, natural=[GORE, TAIL]),
    "Atog": B(None, "monstrosity", "Medium", [BITE]),
    "Head": B(None, "construct", "Medium", [SLAM]),  # Unfinity's robot heads
    "Hippo": B("Hippopotamus", "beast", "Large", [BITE]),  # SRD 5.2
    "Volver": B(None, "monstrosity", scales=True, natural=[BITE]),
    "Mongoose": B("Weasel", "beast", "Small"),
    "Possum": B("Weasel", "beast", "Small"),
    "Licid": B(None, "monstrosity", "Small", [("Tendril", "bludgeoning")]),
    "Orgg": B(None, "monstrosity", "Large", [CLAW, BITE]),
    "Sponge": B(None, "ooze", "Small", [SLAM]),
    "Demigod": B(None, "celestial", scales=True, natural=[SLAM], damage="radiant"),
    "Incarnation": B(None, "elemental", scales=True, natural=[SLAM]),
    "Moonfolk": H(None),
    "Tiefling": H(None, damage="fire"),
    "Halfling": H(None, size="Small"),
})
ROLES.update({
    "Reveler": R(None, "CHA", ("Club", "bludgeoning")),  # Theros' revelling nymphs and satyrs
    "Ally": R("Veteran", "STR", ("Longsword", "slashing")),
    "Rebel": R("Bandit", "DEX", ("Scimitar", "slashing")),
    "Nomad": R("Scout", "DEX", ("Shortsword", "piercing")),
    "Survivor": R("Commoner", "STR", ("Club", "bludgeoning")),
    "Spellshaper": R("Acolyte", "INT", ("Dagger", "piercing"), "wizard", ["fire bolt", "light"], WIZARD_SPELLS),
})


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "backend")
    import main
    from creature_converter import MonsterProcessor

    base = MonsterProcessor().process_monsters(main.load_base_creatures())
    for table in (BODIES, ROLES):
        for name, e in table.items():
            assert e["base"] is None or e["base"] in base, (name, e["base"])
            assert e.get("size") is None or e["size"] in SIZES, (name, e.get("size"))
    required = """Human Soldier Detective Wizard Warrior Elf Spirit Beast Elemental Rogue Shaman Zombie Lizard Goblin
    Insect Cleric Vampire Druid Ogre Vedalken Plant Mutant Assassin Advisor Horror Knight Centaur Thrull Angel Giant
    Scout Merfolk Cat Dog Wurm Drake Skeleton Sphinx Berserker Minotaur Demon Bird Illusion Elephant Golem Faerie
    Griffin Construct Weird Troll Avatar Citizen Spider Dragon Homunculus Dryad Crocodile Shade Boar Ooze Archer Frog
    Snake Gorgon Gargoyle Cyclops Fish Rat Nephilim Octopus Artificer Shapeshifter Wall Shark Crab Leech Archon Mole
    Devil Hydra Leviathan Fungus Phoenix Imp Rhino Nightmare God Serpent Mercenary Minion Elk Wolf Eye Ape Phyrexian
    Djinn Horse Sheep Antelope Pilot Specter Warlock Starfish Bard Worm Basilisk Bear Jellyfish Thopter Fractal
    Pegasus Bat Squirrel Monk Praetor Scorpion Turtle Camel Goat Lammasu Hellion Barbarian Unicorn Eldrazi Aetherborn
    Kor Kithkin Dwarf Orc Noble Peasant Pirate Ninja Samurai Elder Treefolk Kraken Squid Salamander Dinosaur
    Saproling Myr Gnome Kobold Werewolf Ranger Paladin Sorcerer""".split()
    missing = [t for t in required if t not in BODIES and t not in ROLES]
    assert not missing, missing
    print(f"OK: {len(BODIES)} bodies, {len(ROLES)} roles, {len(set(required))} required subtypes covered, "
          f"{sum(e['base'] is None for e in BODIES.values())} bodies built without base")


# Type traits are real SRD / Tome of Beasts blocks (the converter borrows and rescales them), never written here.
# Types with no fitting donor get none.
TRAIT_DONORS = {
    "Elf": ("Drider", "Fey Ancestry."), "Dwarf": ("Duergar", "Duergar Resilience."),
    "Centaur": ("Centaur", "Charge."), "Kithkin": ("Wolf", "Pack Tactics."), "Kor": ("Giant Goat", "Sure-Footed."),
    "Archon": ("Deva", "Angelic Weapons."), "God": ("Deva", "Magic Resistance."), "Demon": ("Quasit", "Magic Resistance."),
    "Devil": ("Magma Mephit", "Death Burst."), "Hellion": ("Azer", "Heated Body."), "Thopter": ("Giant Owl", "Flyby."),
    "Salamander": ("Giant Frog", "Amphibious."), "Starfish": ("Troll", "Regeneration."),
    "Soldier": ("Hobgoblin", "Martial Advantage."), "Knight": ("Knight", "Brave."), "Berserker": ("Berserker", "Reckless."),
    "Barbarian": ("Berserker", "Reckless."), "Rogue": ("Spy", "Sneak Attack (1/Turn)."), "Assassin": ("Assassin", "Assassinate."),
    "Ninja": ("Shadow", "Shadow Stealth."), "Scout": ("Scout", "Keen Hearing and Sight."),
    "Archer": ("Tosculi Elite Bow Raider", "Deadly Precision."), "Detective": ("Clockwork Hound", "Diligent Tracker."),
    "Noble": ("Knight", "Leadership (Recharges after a Short or Long Rest)."),
    "Advisor": ("Knight", "Leadership (Recharges after a Short or Long Rest)."),
    "Paladin": ("Priest", "Divine Eminence."), "Artificer": ("Shield Guardian", "Spell Storing."),
    "Pirate": ("Pirate Captain", "Captain's Charm (Bonus Action)."),
}
for _t, _d in TRAIT_DONORS.items():
    (BODIES.get(_t) or ROLES[_t])["trait"] = list(_d)
