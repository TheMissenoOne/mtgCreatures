"""Context-dependent 5e renderings of MTG mechanics, built only from real monster blocks.

config.KEYWORDS / MECHANICS give one fixed trait per mechanic. VARIANTS gives several readings per
mechanic, picked by creature context (`when`), each one borrowing an existing ability block from a
monster in the base library, so a generated creature is a mix of real monsters. The last variant of
every list has an empty `when` and is the default.

Variant fields:
  id, when {types, colors, guilds, words}, form, cost (1 minor / 2 moderate / 3 strong)
  attack -> donor [monster, block title]: donor's attack becomes one of the creature's attacks
  trait | action -> donor: donor's Traits / Actions block is copied (engine rescales, renames)
Donors come only from data/source/monsters_srd.json (SRD 5.1) and the Tome of Beasts records of
data/source/monsters_ogl.json (SRD wins on a name clash). Neither source keeps Reactions blocks.
  spell -> spells [[name, level]] (SRD 5.1)      stat -> stats {...}
Keys "pattern:<name>" also carry `regex`, matched case-insensitively on oracle text.
"""


def _v(form, id, cost, when, **f):
    return {"id": id, "when": when, "form": form, "cost": cost, **f}


def K(id, monster, block, cost, **when):  # attack
    return _v("attack", id, cost, when, donor=[monster, block])


def T(id, monster, block, cost, **when):
    return _v("trait", id, cost, when, donor=[monster, block])


def A(id, monster, block, cost, **when):
    return _v("action", id, cost, when, donor=[monster, block])


def S(id, spells, cost, **when):
    return _v("spell", id, cost, when, spells=[list(s) for s in spells])


def ST(id, stats, cost, **when):
    return _v("stat", id, cost, when, stats=stats)


# SRD 5.1 spells referenced below, name -> level.
SRD_SPELLS = {
    "Fire Bolt": 0, "Shocking Grasp": 0, "Vicious Mockery": 0, "Guidance": 0,
    "Bless": 1, "Cure Wounds": 1, "Healing Word": 1, "Command": 1, "Shield": 1, "Detect Magic": 1,
    "Identify": 1, "Charm Person": 1, "Heroism": 1, "Entangle": 1, "Disguise Self": 1, "Bane": 1,
    "Comprehend Languages": 1, "Speak with Animals": 1, "Goodberry": 1, "False Life": 1, "Longstrider": 1,
    "Resistance": 0, "Shield of Faith": 1,
    "Locate Animals or Plants": 2, "Locate Creature": 4, "Commune": 5, "Contact Other Plane": 5,
    "Commune With Nature": 5,
    "Hold Person": 2, "Misty Step": 2, "Detect Thoughts": 2, "Zone of Truth": 2, "Suggestion": 2,
    "Mirror Image": 2, "Scorching Ray": 2, "Aid": 2, "Augury": 2, "Gentle Repose": 2, "Spike Growth": 2,
    "Ray of Enfeeblement": 2, "Crown of Madness": 2, "Alter Self": 2, "Enlarge/Reduce": 2,
    "Locate Object": 2, "Prayer of Healing": 2, "Enhance Ability": 2,
    "Animate Dead": 3, "Counterspell": 3, "Dispel Magic": 3, "Lightning Bolt": 3, "Clairvoyance": 3,
    "Speak with Dead": 3, "Bestow Curse": 3, "Slow": 3, "Revivify": 3, "Spirit Guardians": 3,
    "Conjure Animals": 3, "Major Image": 3, "Hypnotic Pattern": 3, "Nondetection": 3,
    "Polymorph": 4, "Banishment": 4, "Confusion": 4, "Blight": 4, "Divination": 4,
    "Conjure Minor Elementals": 4, "Conjure Woodland Beings": 4,
    "Hold Monster": 5, "Raise Dead": 5, "Mass Cure Wounds": 5, "Geas": 5, "Dominate Person": 5,
    "Legend Lore": 5, "Seeming": 5, "Scrying": 5,
    "Harm": 6, "Create Undead": 6, "Chain Lightning": 6, "Programmed Illusion": 6,
    "Simulacrum": 7,
}

VARIANTS = {
    # ------------------------------------------------------------------ evergreen keywords
    "Flying": [
        ST("winged", {"speed": "fly 60 ft."}, 1, words=["wing", "feather", "soar"],
           types=["Bird", "Angel", "Dragon", "Griffin", "Pegasus", "Bat", "Drake", "Harpy", "Phoenix"]),
        T("flyby", "Giant Owl", "Flyby.", 1, types=["Bird", "Bat", "Faerie", "Insect", "Drake", "Owl"]),
        T("incorporeal", "Ghost", "Incorporeal Movement.", 2, types=["Spirit", "Specter", "Shade", "Wraith"]),
        ST("levitate", {"speed": "fly 30 ft. (hover)"}, 1, colors=["U"], words=["float", "drift", "levitate"]),
        ST("flight", {"speed": "fly 60 ft."}, 1),
    ],
    "First strike": [
        K("lance", "Centaur", "Pike.", 1, types=["Knight", "Cavalier"], words=["lance", "charge"]),
        T("ambush", "Doppelganger", "Ambusher.", 1, types=["Viashino", "Cat", "Scout", "Spider"]),
        T("assassinate", "Assassin", "Assassinate.", 2, types=["Assassin", "Rogue", "Ninja"]),
        T("reactive", "Marilith", "Reactive.", 2, types=["Monk", "Naga", "Demon"]),
        ST("quick", {"initiative": 5}, 1),
    ],
    "Double strike": [
        T("sneak", "Spy", "Sneak Attack (1/Turn).", 2, types=["Rogue", "Assassin"]),
        T("eminence", "Priest", "Divine Eminence.", 2, colors=["W"], types=["Cleric", "Knight", "Angel"]),
        T("martial_adv", "Hobgoblin", "Martial Advantage.", 2, types=["Soldier", "Warrior", "Samurai", "Goblin"]),
        T("rampage", "Gnoll", "Rampage.", 2, colors=["R"], types=["Beast", "Hyena", "Wolf", "Berserker"]),
        ST("extra_attack", {"multiattack": 1}, 3),
    ],
    "Deathtouch": [
        K("venom_snake", "Giant Poisonous Snake", "Bite.", 2, types=["Snake", "Serpent", "Naga"], words=["venom", "fang"]),
        K("venom_spider", "Giant Spider", "Bite.", 2, types=["Spider", "Insect", "Scorpion"], colors=["G"], words=["poison"]),
        K("wither", "Shadow", "Strength Drain.", 2, types=["Shade", "Specter", "Horror", "Skeleton", "Zombie"],
          colors=["B"], words=["shadow", "nightmare", "rot"]),
        T("precision", "Assassin", "Assassinate.", 2, types=["Assassin", "Rogue", "Ninja"], words=["blade", "assassin"]),
        T("petrify", "Basilisk", "Petrifying Gaze.", 3, types=["Gorgon", "Basilisk", "Cockatrice"], words=["stone", "gaze"]),
        K("lethal", "Specter", "Life Drain.", 2),
    ],
    "Lifelink": [
        K("vampiric", "Vampire, Vampire Form", "Bite.", 2, types=["Vampire"], colors=["B"], words=["blood", "bite"]),
        K("absorb", "Xanka", "Absorb.", 2, types=["Construct", "Golem", "Thopter"]),
        A("celestial", "Deva", "Healing Touch.", 2, types=["Angel", "Cleric", "Unicorn", "Archon"], colors=["W"], words=["light", "holy"]),
        T("consume", "Will-o'-Wisp", "Consume Life.", 2, types=["Spirit", "Demon", "Devil"], colors=["R"]),
        T("regrowth", "Troll", "Regeneration.", 2, colors=["G"], types=["Troll", "Treefolk", "Plant", "Fungus"]),
        K("drain", "Stirge", "Blood Drain.", 2),
    ],
    "Trample": [
        T("charge", "Rhinoceros", "Charge.", 2, types=["Rhino", "Boar", "Ox", "Goat", "Minotaur"]),
        A("leap", "Bulette", "Deadly Leap.", 3, types=["Wurm", "Frog", "Beast"], guilds=["Gruul"]),
        K("stomp", "Mammoth", "Stomp.", 2, types=["Elephant", "Mammoth", "Giant", "Dinosaur"]),
        T("trample", "Warhorse", "Trampling Charge.", 2),
    ],
    "Vigilance": [
        T("wakeful", "Ettin", "Wakeful.", 1, types=["Construct", "Golem", "Gargoyle", "Hydra", "Giant"]),
        T("keen", "Scout", "Keen Hearing and Sight.", 1, types=["Soldier", "Scout", "Elf", "Knight"], words=["watch", "sentry"]),
        T("reactive", "Marilith", "Reactive.", 2, colors=["W"], types=["Angel", "Archon"]),
        ST("watchful", {"save": "WIS", "skills": "Perception +4"}, 1),
    ],
    "Haste": [
        T("nimble", "Goblin", "Nimble Escape.", 1, types=["Goblin", "Kobold"]),
        T("cunning", "Spy", "Cunning Action.", 1, types=["Rogue", "Ninja", "Scout"]),
        A("haste", "Clay Golem", "Haste.", 2, types=["Construct", "Golem"]),
        ST("swift", {"speed": "+20 ft.", "initiative": 3}, 1, types=["Cat", "Horse", "Hound", "Wolf"], words=["swift", "fast"]),
        T("aggressive", "Orc", "Aggressive.", 1),
    ],
    "Reach": [
        K("web", "Giant Spider", "Web.", 2, types=["Spider"], words=["web", "silk"]),
        K("longbow", "Scout", "Longbow.", 1, types=["Elf", "Archer", "Ranger", "Scout", "Centaur"]),
        K("tendril", "Roper", "Tendril.", 2, types=["Horror", "Octopus", "Kraken", "Squid"]),
        K("constrict", "Giant Constrictor Snake", "Constrict.", 2, types=["Snake", "Serpent", "Naga"]),
        K("slam", "Treant", "Slam.", 2, types=["Treefolk", "Plant"]),
        ST("reach", {"reach": "10 ft."}, 1),
    ],
    "Menace": [
        A("dragon_fear", "Adult Red Dragon", "Frightful Presence.", 2, types=["Dragon", "Drake"]),
        T("fear_aura", "Pit Fiend", "Fear Aura.", 3, types=["Demon", "Devil"]),
        A("visage", "Ghost", "Horrifying Visage.", 2, types=["Spirit", "Specter", "Shade"]),
        T("brute", "Bugbear", "Brute.", 2, types=["Ogre", "Orc", "Minotaur", "Giant", "Troll"]),
        A("menace", "Quasit", "Scare.", 2),
    ],
    "Hexproof": [
        T("vedalken", "Deep Gnome (Svirfneblin)", "Gnome Cunning.", 1, colors=["U"], types=["Vedalken", "Wizard"]),
        T("immunity", "Rakshasa", "Limited Magic Immunity.", 3, types=["Cat", "Demon", "Rakshasa"]),
        T("stone_camo", "Deep Gnome (Svirfneblin)", "Stone Camouflage.", 1, types=["Gnome", "Elemental", "Lizard"], words=["stone", "rock"]),
        T("water_camo", "Giant Octopus", "Underwater Camouflage.", 1, types=["Octopus", "Fish", "Merfolk", "Squid"]),
        T("shielded", "Couatl", "Shielded Mind.", 1, colors=["W"], words=["mind", "rune", "ward"]),
        T("magic_res", "Imp", "Magic Resistance.", 2),
    ],
    "Indestructible": [
        T("undead", "Zombie", "Undead Fortitude.", 2, types=["Zombie", "Skeleton", "Mummy"], colors=["B"]),
        T("carapace", "Tarrasque", "Reflective Carapace.", 3, types=["God", "Avatar", "Golem", "Construct"], words=["darksteel"]),
        T("rejuv", "Lich", "Rejuvenation.", 1, types=["Lich", "Spirit", "Naga"]),
        T("relentless", "Boar", "Relentless.", 2),
    ],
    "Defender": [
        T("still", "Animated Armor", "False Appearance.", 1, types=["Wall", "Construct", "Golem", "Gargoyle"]),
        K("shield_bash", "Gladiator", "Shield Bash.", 1, types=["Soldier", "Knight", "Human"], colors=["W"]),
        K("spiked_shield", "Lizardfolk", "Spiked Shield.", 1, types=["Lizard", "Viashino", "Warrior"]),
        T("barbed", "Barbed Devil", "Barbed Hide.", 2, types=["Plant", "Devil", "Treefolk"], words=["thorn", "spike"]),
        ST("bulwark", {"AC": 2}, 1),
    ],
    "Flash": [
        A("blink", "Blink Dog", "Teleport.", 2, colors=["U"], types=["Faerie", "Wizard", "Dog", "Hound"]),
        A("invisible", "Imp", "Invisibility.", 2, types=["Imp", "Devil", "Faerie", "Spirit"]),
        T("ambusher", "Doppelganger", "Ambusher.", 1, types=["Spider", "Cat", "Snake", "Viashino"]),
        T("surprise", "Bugbear", "Surprise Attack.", 1),
    ],
    # Scry: gazing into the near future to order one's thoughts.
    "Scry": [
        T("tactician", "City Watch Captian", "Tactical Insight.", 1, types=["Soldier", "Knight", "Advisor"]),
        S("portent", [("Guidance", 0), ("Augury", 2)], 1),
    ],
    # Shroud: wards so thick that nothing, not even its allies, can single it out.
    "Shroud": [
        T("magic_resistance", "Imp", "Magic Resistance.", 2, types=["Imp", "Devil", "Fiend"]),
        S("nondetection", [("Nondetection", 3)], 2),
    ],
    # Goad: taunting or maddening a creature into attacking someone else.
    "Goad": [
        S("mockery", [("Vicious Mockery", 0), ("Command", 1)], 1, types=["Bard", "Rogue", "Goblin", "Devil"]),
        S("madness", [("Command", 1), ("Confusion", 4)], 2, types=["Wizard", "Warlock", "Horror", "Sphinx"], words=["mind", "dream"]),
        # Goad is forcing creatures to fight someone else: the project's own write-up (monsters_original.json)
        # of the forced-attack aura the official Master of Cruelties stat block gives that card.
        T("strife", "Warmonger Fiend", "Aura of Strife.", 2),
    ],
    # Keywords the old hand-written dictionary (config.KEYWORDS) covered: now real donor blocks only.
    "Regenerate": [
        T("vampire_regen", "Vampire Spawn", "Regeneration.", 2, types=["Vampire"]),
        T("oni_regen", "Oni", "Regeneration.", 2, types=["Ogre", "Demon"]),
        T("vine_regen", "Vine Lord", "Regeneration.", 2, types=["Plant", "Treefolk", "Fungus", "Elemental"], colors=["G"]),
        T("tide_regen", "Shellycoat", "Regeneration.", 1, types=["Merfolk", "Fish", "Faerie", "Spirit"]),
        T("regen", "Troll", "Regeneration.", 2),
    ],
    "Protection": [
        T("holy_mind", "Couatl", "Shielded Mind.", 1, colors=["W"], words=["mind", "holy", "ward"]),
        T("angelic_resist", "Deva", "Magic Resistance.", 2, types=["Angel", "Cleric", "Knight", "Archon"]),
        T("rakshasa", "Rakshasa", "Limited Magic Immunity.", 3, types=["Demon", "Devil", "Cat"]),
        T("protection", "Imp", "Magic Resistance.", 1),
    ],
    "Infect": [
        K("withering", "Ghost", "Withering Touch.", 2, types=["Spirit", "Specter", "Shade"]),
        T("oil_flesh", "Ala", "Poison Flesh.", 2, types=["Phyrexian", "Horror", "Ooze"], words=["oil", "phyrexian"]),
        K("venom_bite", "Giant Poisonous Snake", "Bite.", 1, types=["Snake", "Serpent"]),
        K("infect", "Shadow", "Strength Drain.", 2),
    ],
    "Toxic": [
        K("sting", "Giant Wasp", "Sting.", 1, types=["Insect", "Scorpion"]),
        T("potent", "Death Butterfly Swarm", "Potent Poison.", 2, types=["Phyrexian", "Horror"], words=["oil"]),
        K("toxic", "Giant Poisonous Snake", "Bite.", 1),
    ],
    "Fear": [
        A("visage", "Ghost", "Horrifying Visage.", 2, types=["Spirit", "Specter", "Shade", "Zombie", "Skeleton"]),
        A("glare", "Mummy", "Dreadful Glare.", 2, types=["Mummy"], words=["decay", "wither"]),
        T("horrific", "Sea Hag", "Horrific Appearance.", 2, types=["Hag", "Horror", "Nightmare"]),
        A("fear", "Quasit", "Scare.", 1),
    ],
    "Bushido": [
        T("brave", "Knight", "Brave.", 1, types=["Samurai", "Knight"]),
        T("brute", "Gladiator", "Brute.", 2, types=["Warrior", "Ogre", "Oni"]),
        T("bushido", "Hobgoblin", "Martial Advantage.", 1),
    ],
    "Bloodthirst": [
        T("shark_frenzy", "Hunter Shark", "Blood Frenzy.", 1, types=["Shark", "Fish", "Vampire", "Leech"]),
        T("rampage", "Gnoll", "Rampage.", 2, types=["Gnoll", "Hyena", "Wolf", "Dog"]),
        T("bloodthirst", "Sahuagin", "Blood Frenzy.", 1),
    ],
    # Landwalk: slipping through terrain the defender holds (the land word in the card picks the terrain).
    "Landwalk": [
        T("forest", "Dryad", "Tree Stride.", 1, words=["forestwalk"]),
        T("mountain", "Earth Elemental", "Earth Glide.", 1, words=["mountainwalk"]),
        T("island", "Merfolk", "Amphibious.", 1, words=["islandwalk"]),
        T("swamp", "Lizardfolk", "Hold Breath.", 1, words=["swampwalk"]),
        T("evasive", "Goblin", "Nimble Escape.", 1),
    ],
    "Ward": [
        T("barbed", "Barbed Devil", "Barbed Hide.", 2, types=["Plant", "Treefolk", "Devil"], colors=["G"]),
        T("heated", "Azer", "Heated Body.", 2, colors=["R"], types=["Elemental", "Dwarf"]),
        T("corrosive", "Black Pudding", "Corrosive Form.", 2, types=["Ooze", "Horror"], colors=["B"]),
        T("immunity", "Rakshasa", "Limited Magic Immunity.", 3, colors=["U", "W"], words=["rune", "ward"]),
        T("ward", "Imp", "Magic Resistance.", 2),
    ],
    "Prowess": [
        S("battlemage", [("Shield", 1), ("Fire Bolt", 0), ("Misty Step", 2)], 2, types=["Wizard", "Warlock", "Shaman"]),
        T("eminence", "Priest", "Divine Eminence.", 2),
    ],

    # ------------------------------------------------------------------ Ravnica mechanics
    "Convoke": [
        A("animate_trees", "Treant", "Animate Trees.", 3, guilds=["Selesnya"], types=["Treefolk", "Plant", "Dryad"]),
        A("leadership", "Knight", "Leadership.", 2, types=["Knight", "Soldier", "Advisor"]),
        S("conclave", [("Bless", 1), ("Aid", 2), ("Conjure Woodland Beings", 4)], 2, colors=["G", "W"], types=["Druid", "Cleric", "Elf"]),
        T("convoke", "Hobgoblin", "Martial Advantage.", 2),
    ],
    "Bloodrush": [
        T("frenzy", "Hunter Shark", "Blood Frenzy.", 2, types=["Shark", "Fish", "Beast", "Wolf"], words=["blood"]),
        A("leadership", "Knight", "Leadership.", 2, types=["Shaman", "Warrior"]),
        T("rage", "Berserker", "Reckless.", 2),
    ],
    "Scavenge": [
        K("disease", "Otyugh", "Bite.", 2, guilds=["Golgari"], types=["Ooze", "Horror", "Insect"]),
        K("ghoul", "Ghoul", "Claws.", 2, types=["Zombie", "Ghoul"], colors=["B"]),
        T("carrion", "Vulture", "Keen Sight and Smell.", 1, types=["Bird", "Rat", "Hyena"]),
        T("scavenge", "Will-o'-Wisp", "Consume Life.", 2),
    ],
    "Unleash": [
        T("rampage", "Gnoll", "Rampage.", 2, types=["Beast", "Wolf", "Hyena", "Gnoll"]),
        T("berserk", "Flesh Golem", "Berserk.", 1, types=["Construct", "Golem"]),
        T("minotaur", "Minotaur", "Reckless.", 1, types=["Minotaur"], guilds=["Rakdos"]),
        T("unleash", "Berserker", "Reckless.", 1),
    ],
    "Detain": [
        K("chain", "Chain Devil", "Chain.", 2, types=["Devil"], words=["chain", "shackle"]),
        S("lawmage", [("Hold Person", 2), ("Command", 1), ("Zone of Truth", 2)], 2, types=["Wizard", "Advisor", "Human"]),
        K("paralyze", "Ghoul", "Claws.", 2, colors=["B"], types=["Zombie", "Ghoul"]),
        A("slow", "Stone Golem", "Slow.", 2, types=["Construct", "Golem"], guilds=["Azorius"]),
        K("detain", "Kobold Trapsmith", "Stunner (1/Day).", 2),
    ],
    "Overload": [
        A("whirlwind", "Air Elemental", "Whirlwind.", 3, types=["Elemental", "Djinn"]),
        A("lightning_strike", "Storm Giant", "Lightning Strike.", 3, types=["Giant"], words=["storm", "sky"]),
        S("overcharge", [("Shocking Grasp", 0), ("Lightning Bolt", 3), ("Chain Lightning", 6)], 3, types=["Wizard", "Shaman", "Weird"]),
        A("behir", "Behir", "Lightning Breath.", 3, types=["Serpent", "Wurm", "Behemoth"]),
        A("overload", "Bronze Dragon Wyrmling", "Breath Weapons.", 2),
    ],
    "Cipher": [
        T("spell_storing", "Shield Guardian", "Spell Storing.", 2, types=["Construct", "Golem", "Homunculus"]),
        T("telepathy", "Aboleth", "Probing Telepathy.", 1, types=["Horror", "Sphinx"], words=["mind", "thought"]),
        S("spy", [("Detect Thoughts", 2), ("Disguise Self", 1), ("Nondetection", 3)], 2, types=["Wizard"], words=["spy", "agent"]),
        T("cipher", "Spy", "Sneak Attack (1/Turn).", 2),
    ],
    "Extort": [
        K("vampire", "Vampire Spawn", "Bite.", 2, types=["Vampire"]),
        K("spirit", "Specter", "Life Drain.", 2, types=["Spirit", "Specter", "Thrull"]),
        K("absorb", "Xanka", "Absorb.", 2, types=["Construct", "Golem"], words=["coin", "debt"]),
        K("extort", "Stirge", "Blood Drain.", 2),
    ],
    "Evolve": [
        T("heads", "Hydra", "Multiple Heads.", 2, types=["Hydra", "Serpent"], guilds=["Simic"]),
        T("absorb", "Shambling Mound", "Lightning Absorption.", 1, types=["Plant", "Ooze", "Elemental"]),
        A("enlarge", "Duergar", "Enlarge.", 2, types=["Mutant", "Dwarf", "Giant"], colors=["G"]),
        ST("evolve", {"CON": 2, "STR": 1}, 1),
    ],
    "Battalion": [
        A("leadership", "Knight", "Leadership.", 2, types=["Knight"], words=["legion", "charge"]),
        T("martial_adv", "Hobgoblin", "Martial Advantage.", 2, guilds=["Boros"], types=["Soldier", "Goblin"]),
        T("battalion", "Wolf", "Pack Tactics.", 2),
    ],
    "Populate": [
        A("animate_trees", "Treant", "Animate Trees.", 3, guilds=["Selesnya"], types=["Treefolk", "Plant", "Dryad"]),
        A("children", "Vampire, Vampire Form", "Children of the Night.", 2, types=["Vampire", "Bat", "Rat"], colors=["B"]),
        A("specter", "Wraith", "Create Specter.", 2, types=["Spirit", "Specter", "Wraith"]),
        A("doubling", "Doppelrat", "Arcane Doubling (recharges after 10 minutes).", 3, types=["Rat"]),
        S("populate", [("Conjure Animals", 3), ("Conjure Woodland Beings", 4)], 2),
    ],
    "Radiance": [
        T("angelic", "Deva", "Angelic Weapons.", 2, colors=["W"], types=["Angel", "Archon", "Cleric"]),
        A("storm", "Kraken", "Lightning Storm.", 3, guilds=["Izzet"], types=["Kraken", "Leviathan"]),
        S("radiance", [("Bless", 1), ("Spirit Guardians", 3)], 2),
    ],
    "Haunt": [
        A("possess", "Ghost", "Possession.", 3, types=["Spirit", "Specter"], guilds=["Orzhov"]),
        A("nightmare", "Night Hag", "Nightmare Haunting.", 2, types=["Hag", "Nightmare"], words=["dream", "nightmare"]),
        A("visage", "Ghost", "Horrifying Visage.", 2, types=["Spirit", "Specter", "Shade", "Wraith"], words=["haunt", "ghost"]),
        A("haunt", "Quasit", "Scare.", 1),
    ],
    "Replicate": [
        A("doubling", "Doppelrat", "Arcane Doubling (recharges after 10 minutes).", 3, types=["Rat"]),
        S("copyist", [("Mirror Image", 2), ("Major Image", 3), ("Simulacrum", 7)], 3, guilds=["Izzet"], types=["Wizard"]),
        S("replicate", [("Mirror Image", 2)], 1),
    ],
    "Forecast": [
        T("inscrutable", "Androsphinx", "Inscrutable.", 1, types=["Sphinx"], guilds=["Azorius"]),
        T("divine_aware", "Planetar", "Divine Awareness.", 1, colors=["W"], types=["Angel", "Cleric", "Archon"]),
        S("seer", [("Augury", 2), ("Clairvoyance", 3), ("Divination", 4)], 1, colors=["U"], types=["Wizard", "Advisor", "Cleric"]),
        ST("forecast", {"initiative": 3, "skills": "Insight +4"}, 1),
    ],
    "Graft": [
        T("bound", "Shield Guardian", "Bound.", 2, types=["Construct", "Golem", "Homunculus"]),
        T("regen", "Troll", "Regeneration.", 2, types=["Mutant", "Ooze", "Troll"], guilds=["Simic"]),
        ST("graft", {"CON": 2}, 1),
    ],
    "Dredge": [
        T("tunneler", "Purple Worm", "Tunneler.", 1, types=["Worm", "Wurm", "Insect"], words=["undercity", "sewer", "muck"]),
        S("necromancy", [("Speak with Dead", 3), ("Gentle Repose", 2), ("Animate Dead", 3)], 2, colors=["B"], types=["Shaman", "Wizard"]),
        T("rejuv", "Lich", "Rejuvenation.", 1, types=["Lich", "Spirit"]),
        T("dredge", "Zombie", "Undead Fortitude.", 2),
    ],
    "Transmute": [
        S("alchemist", [("Alter Self", 2), ("Enlarge/Reduce", 2), ("Polymorph", 4)], 2, types=["Wizard", "Artificer"]),
        A("rust", "Rust Monster", "Antennae.", 1, words=["metal", "iron", "rust"]),
        T("shapechanger", "Doppelganger", "Shapechanger.", 2, types=["Shapeshifter"]),
        T("transmute", "Morphoi", "Shapeshifter.", 1),
    ],
    "Hellbent": [
        T("relentless", "Boar", "Relentless.", 2, colors=["B"], types=["Boar", "Zombie", "Beast"]),
        T("hellbent", "Berserker", "Reckless.", 1),
    ],
    "Riot": [
        ST("rush", {"initiative": 3, "speed": "+10 ft."}, 1, types=["Goblin", "Wolf", "Cat"]),
        ST("bulk", {"STR": 1, "CON": 1}, 1, types=["Beast", "Rhino", "Boar", "Giant"]),
        T("riot", "Orc", "Aggressive.", 1),
    ],
    "Mentor": [
        S("teacher", [("Heroism", 1), ("Enhance Ability", 2), ("Guidance", 0)], 1, types=["Wizard", "Cleric", "Advisor"]),
        A("bandit_lord", "Bandit Lord", "Leadership (Recharges after a Short or Long Rest).", 2, types=["Rogue", "Pirate", "Human"]),
        A("chieftain", "Kobold Chieftain", "Inspiring Presence (Recharge after Short or Long Rest).", 2, types=["Kobold"]),
        A("mentor", "Knight", "Leadership.", 2),
    ],
    "Jump-start": [
        T("leap", "Giant Frog", "Standing Leap.", 1, types=["Frog", "Cat", "Goblin"], words=["leap", "jump"]),
        A("drift", "Eonic Drifter", "Drift Backward (1/Day).", 2, types=["Wizard", "Weird"], words=["time", "again", "echo"]),
        S("experiments", [("Fire Bolt", 0), ("Shocking Grasp", 0), ("Scorching Ray", 2)], 1, guilds=["Izzet"]),
        S("jumpstart", [("Fire Bolt", 0)], 1),
    ],
    "Surveil": [
        T("keen", "Scout", "Keen Hearing and Sight.", 1, types=["Scout", "Bird", "Rat", "Rogue"]),
        T("telepathy", "Aboleth", "Probing Telepathy.", 1, types=["Horror", "Sphinx"], guilds=["Dimir"]),
        S("watcher", [("Clairvoyance", 3), ("Detect Thoughts", 2), ("Scrying", 5)], 2, types=["Wizard", "Advisor"]),
        ST("surveil", {"skills": "Perception +5, Insight +3"}, 1),
    ],
    "Undergrowth": [
        A("engulf", "Shambling Mound", "Engulf.", 3, types=["Plant", "Treefolk", "Elemental"]),
        S("rot_magic", [("Entangle", 1), ("Spike Growth", 2), ("Blight", 4)], 2, types=["Druid", "Shaman", "Elf"]),
        K("undergrowth", "Violet Fungus", "Rotting Touch.", 1),
    ],
    "Addendum": [
        S("law", [("Command", 1), ("Zone of Truth", 2), ("Geas", 5)], 2, guilds=["Azorius"], types=["Wizard", "Advisor"]),
        A("mark", "Ink Devil", "Devil's Mark.", 2, types=["Devil", "Imp"], words=["contract", "law", "pact"]),
        T("addendum", "Priest", "Divine Eminence.", 2),
    ],
    "Adapt": [
        T("heads", "Hydra", "Multiple Heads.", 2, types=["Hydra", "Serpent"], guilds=["Simic"]),
        ST("growth", {"STR": 2, "CON": 2}, 2, colors=["G"], words=["grow", "adapt"]),
        A("adapt", "Duergar", "Enlarge.", 2),
    ],
    "Afterlife": [
        T("demise", "Efreeti", "Elemental Demise.", 2, types=["Elemental", "Djinn"]),
        A("specter", "Wraith", "Create Specter.", 2, types=["Spirit", "Wraith", "Specter"], guilds=["Orzhov"]),
        T("afterlife", "Magma Mephit", "Death Burst.", 1),
    ],
    "Spectacle": [
        A("luring_song", "Harpy", "Luring Song.", 2, guilds=["Rakdos"], types=["Harpy", "Bard", "Devil"]),
        S("showman", [("Vicious Mockery", 0), ("Hypnotic Pattern", 3), ("Crown of Madness", 2)], 2, types=["Bard", "Shaman", "Wizard"]),
        T("spectacle", "Sahuagin", "Blood Frenzy.", 2),
    ],
    "Amass": [
        A("children", "Vampire, Vampire Form", "Children of the Night.", 2, types=["Vampire", "Bat", "Rat"]),
        A("specter", "Wraith", "Create Specter.", 2, colors=["B"], types=["Zombie", "Army", "Spirit"]),
        T("martial_adv", "Hobgoblin", "Martial Advantage.", 2, types=["Soldier", "Orc", "Goblin"]),
        T("amass", "Tribal Warrior", "Pack Tactics.", 2),
    ],
    "Proliferate": [
        K("disease", "Giant Rat (Diseased)", "Bite.", 1, types=["Rat"], colors=["B", "G"]),
        A("spores", "Vrock", "Spores.", 2, types=["Phyrexian", "Horror", "Demon"], words=["phyrexian", "oil"]),
        T("stench", "Hezrou", "Stench.", 1, types=["Demon", "Frog"]),
        T("proliferate", "Ghast", "Stench.", 1),
    ],
    "Disguise": [
        T("mimic", "Mimic", "False Appearance (Object Form Only).", 1, types=["Mimic", "Construct"]),
        T("shapechanger", "Doppelganger", "Shapechanger.", 2, types=["Shapeshifter", "Rogue"]),
        S("masked", [("Disguise Self", 1), ("Alter Self", 2), ("Seeming", 5)], 1, guilds=["Dimir"], types=["Wizard"]),
        T("darakhul", "Ghoul, Darakhul", "Master of Disguise.", 1, types=["Zombie", "Ghoul", "Spirit"]),
        A("disguise", "Sea Hag", "Illusory Appearance.", 1),
    ],
    "Collect evidence": [
        T("tracker", "Invisible Stalker", "Faultless Tracker.", 1, types=["Hound", "Dog", "Detective"], words=["clue", "case"]),
        S("lore", [("Identify", 1), ("Locate Object", 2), ("Speak with Dead", 3), ("Legend Lore", 5)], 1, types=["Wizard", "Advisor", "Cleric"]),
        T("collect", "Clockwork Hound", "Diligent Tracker.", 1),
    ],
    "Suspect": [
        T("thug", "Thug", "Pack Tactics.", 2, types=["Rogue", "Criminal", "Human"], colors=["B", "R"]),
        T("darakhul", "Ghoul, Darakhul", "Master of Disguise.", 1, types=["Zombie", "Ghoul", "Shapeshifter"]),
        A("suspect", "Quasit", "Scare.", 2),
    ],
    "Investigate": [
        T("senses", "Wolf", "Keen Hearing and Smell.", 1, types=["Hound", "Wolf", "Cat", "Dog"]),
        T("treasure_sense", "Xorn", "Treasure Sense.", 1, types=["Elemental", "Dwarf"], words=["gold", "treasure"]),
        S("detective", [("Detect Magic", 1), ("Locate Object", 2), ("Clairvoyance", 3)], 1, colors=["W", "U"], types=["Detective", "Advisor", "Wizard"]),
        T("stalker", "Invisible Stalker", "Faultless Tracker.", 1, types=["Elemental", "Spirit"]),
        T("investigate", "Clockwork Hound", "Diligent Tracker.", 1),
    ],

    # ------------------------------------------------------------------ oracle-text patterns
    # token_creation: the engine handles the summon; these say HOW the minions arrive.
    "pattern:token_creation": [
        A("called", "Vampire, Vampire Form", "Children of the Night.", 2, colors=["B"], types=["Vampire", "Bat", "Rat"]),
        A("grown", "Treant", "Animate Trees.", 2, colors=["G"], types=["Treefolk", "Plant", "Dryad", "Elf"]),
        A("risen", "Wraith", "Create Specter.", 2, colors=["B"], types=["Zombie", "Spirit", "Wraith", "Specter"]),
        T("bat_swarm", "Skin Bat", "Summon Bat Swarm.", 1, types=["Bat"]),
        S("summon", [("Conjure Animals", 3)], 2),
    ],
    "pattern:reanimation": [
        S("necromancer", [("Animate Dead", 3), ("Speak with Dead", 3), ("Create Undead", 6)], 2,
          colors=["B"], types=["Wizard", "Shaman", "Warlock", "Zombie"]),
        A("raise", "Wraith", "Create Specter.", 2, types=["Wraith", "Specter", "Spirit"]),
        S("resurrect", [("Revivify", 3), ("Raise Dead", 5)], 2, colors=["W"], types=["Cleric", "Angel"]),
        S("reanimate", [("Animate Dead", 3)], 2),
    ],
    "pattern:sacrifice": [
        T("devotion", "Cultist", "Dark Devotion.", 1, types=["Cleric", "Human", "Warlock"], words=["cult", "ritual"]),
        A("sacrifice_life", "Nihilethic Zombie", "Sacrifice Life.", 1, types=["Zombie", "Thrull"]),
        T("sacrifice", "Will-o'-Wisp", "Consume Life.", 2),
    ],
    "pattern:counters_growth": [
        T("heads", "Hydra", "Multiple Heads.", 2, types=["Hydra"]),
        A("enlarge", "Duergar", "Enlarge.", 2, types=["Giant", "Mutant", "Dwarf"]),
        ST("growth", {"STR": 2, "CON": 2}, 1),
    ],
    # The library is the planeswalker's mind: drawing is a thought arriving, each colour reaching for it its own way.
    "pattern:card_draw": [
        T("cunning", "Spy", "Cunning Action.", 1, types=["Rogue", "Ninja", "Rat"]),
        S("study", [("Identify", 1), ("Detect Thoughts", 2)], 1, colors=["U"]),
        S("whispers", [("Speak with Dead", 3)], 1, colors=["B"]),
        S("instinct", [("Speak with Animals", 1), ("Locate Animals or Plants", 2)], 1, colors=["G"]),
        S("omens", [("Guidance", 0), ("Augury", 2)], 1, colors=["W"]),
        S("card_draw", [("Detect Magic", 1), ("Comprehend Languages", 1), ("Legend Lore", 5)], 1),
    ],
    # Mana: energy drawn from memories of places; a creature that makes mana feeds its allies' magic.
    "pattern:mana": [
        S("grove", [("Guidance", 0), ("Goodberry", 1)], 1, colors=["G"]),
        S("blessing", [("Resistance", 0), ("Bless", 1)], 1, colors=["W"]),
        S("focus", [("Resistance", 0), ("Shield of Faith", 1)], 1, colors=["U"]),
        S("blood_price", [("False Life", 1)], 1, colors=["B"]),
        S("fervor", [("Guidance", 0), ("Heroism", 1)], 1, colors=["R"]),
        S("channel", [("Guidance", 0), ("Longstrider", 1)], 1),
    ],
    # Tutor: deliberately finding the one spell or ally. Black makes a pact, blue researches, green communes,
    # white seeks guidance, red gambles (Contact Other Plane can cost its mind).
    "pattern:tutor": [
        S("research", [("Identify", 1), ("Legend Lore", 5)], 2, colors=["U"]),  # first: blue wins colour ties
        S("dark_pact", [("Speak with Dead", 3), ("Contact Other Plane", 5)], 2, colors=["B"]),
        S("commune", [("Locate Animals or Plants", 2), ("Commune With Nature", 5)], 2, colors=["G"]),
        S("guidance", [("Augury", 2), ("Commune", 5)], 2, colors=["W"]),
        S("gamble", [("Contact Other Plane", 5)], 2, colors=["R"]),
        S("seek", [("Locate Object", 2), ("Locate Creature", 4)], 2),
    ],
    # Counter target spell: interrupting an incantation mid-sentence.
    "pattern:counter": [
        S("unravel", [("Dispel Magic", 3)], 2, guilds=["Simic", "Selesnya"]),
        S("counterspell", [("Counterspell", 3)], 2),
    ],
    "pattern:discard": [
        T("gibbering", "Gibbering Mouther", "Gibbering.", 2, types=["Horror", "Ooze"]),
        A("nightmare", "Night Hag", "Nightmare Haunting.", 2, types=["Hag", "Nightmare", "Shade"]),
        S("discard", [("Bane", 1), ("Bestow Curse", 3), ("Confusion", 4)], 2),
    ],
    "pattern:exile": [
        A("swallow", "Behir", "Swallow.", 3, types=["Wurm", "Serpent", "Leviathan", "Worm"]),
        A("engulf", "Gelatinous Cube", "Engulf.", 2, types=["Ooze"]),
        A("ethereal", "Ghost", "Etherealness.", 1, types=["Spirit", "Specter"]),
        S("exile", [("Banishment", 4)], 3),
    ],
    "pattern:treasure": [
        T("xorn", "Xorn", "Treasure Sense.", 1, types=["Elemental", "Dwarf"]),
        A("pilfer", "Wharfling", "Pilfer.", 1, types=["Rogue", "Pirate", "Otter", "Monkey", "Goblin"]),
        T("mimic", "Map Mimic", "Mimic Page.", 1, types=["Mimic", "Shapeshifter"], words=["map", "page"]),
        ST("treasure", {"treasure": "double", "skills": "Sleight of Hand +4"}, 1),
    ],
    "pattern:gain_control": [
        A("vampire", "Vampire, Vampire Form", "Charm.", 3, types=["Vampire"], colors=["B"]),
        A("enslave", "Aboleth", "Enslave.", 3, types=["Horror", "Leviathan", "Octopus"]),
        A("seduce", "Succubus/Incubus", "Charm.", 3, types=["Demon", "Devil"], words=["seduce", "allure"]),
        A("fey_charm", "Dryad", "Fey Charm.", 2, types=["Dryad", "Faerie", "Elf"], colors=["G"]),
        S("gain_control", [("Charm Person", 1), ("Suggestion", 2), ("Dominate Person", 5)], 3),
    ],
    "pattern:copy_spell": [
        T("mimicry", "Raven", "Mimicry.", 1, types=["Shapeshifter", "Hag"]),
        T("spell_storing", "Shield Guardian", "Spell Storing.", 2, types=["Construct", "Golem"]),
        S("copy_spell", [("Counterspell", 3), ("Dispel Magic", 3)], 2),
    ],
    "pattern:tap": [
        K("ghoul", "Ghoul", "Claws.", 2, colors=["B"], types=["Zombie", "Ghoul"]),
        A("slow", "Stone Golem", "Slow.", 2, types=["Construct", "Golem"], guilds=["Azorius"]),
        K("paralyzing", "Lich", "Paralyzing Touch.", 3, types=["Lich", "Wizard"], colors=["B"]),
        A("glare", "Mummy", "Dreadful Glare.", 2, types=["Mummy", "Specter"]),
        S("tap", [("Hold Person", 2), ("Slow", 3), ("Hold Monster", 5)], 2),
    ],
    "pattern:shrink": [
        K("shadow", "Shadow", "Strength Drain.", 2, colors=["B"], types=["Shade", "Specter", "Horror"]),
        K("rot", "Mummy", "Rotting Fist.", 2, types=["Mummy", "Zombie"]),
        A("weakening", "Young Gold Dragon", "Breath Weapons.", 2, types=["Dragon", "Drake"], colors=["W"]),
        S("blighter", [("Ray of Enfeeblement", 2), ("Blight", 4), ("Harm", 6)], 2, types=["Wizard", "Shaman", "Warlock"]),
        K("shrink", "Specter", "Life Drain.", 2),
    ],
    "pattern:damage_any": [
        K("hurl_flame", "Efreeti", "Hurl Flame.", 2, colors=["R"], types=["Elemental", "Efreet", "Djinn"]),
        K("tail_spike", "Manticore", "Tail Spike.", 2, types=["Manticore", "Beast", "Wyvern"]),
        A("lightning", "Storm Giant", "Lightning Strike.", 3, types=["Giant"]),
        K("damage", "Barbed Devil", "Hurl Flame.", 2),
    ],
    "pattern:gain_life": [
        T("regen", "Troll", "Regeneration.", 2, colors=["G"], types=["Troll", "Treefolk", "Plant"]),
        S("healer", [("Cure Wounds", 1), ("Healing Word", 1), ("Prayer of Healing", 2), ("Mass Cure Wounds", 5)], 2,
          types=["Cleric", "Druid", "Advisor"]),
        A("deva", "Deva", "Healing Touch.", 2, types=["Angel", "Archon"]),
        A("horn", "Unicorn", "Healing Touch.", 2, types=["Unicorn", "Pegasus", "Horse", "Elk", "Antelope"]),
        # Default: an anatomy-free spell (the Unicorn's touch healed "with the tip of its horn" on tigers).
        S("gain_life", [("Cure Wounds", 1), ("Healing Word", 1)], 2),
    ],
    "pattern:extra_combat": [
        A("warleader", "Knight", "Leadership.", 2, types=["Angel", "Knight", "Soldier"],
          words=["warleader", "commander", "captain", "legion"]),
        T("martial", "Hobgoblin", "Martial Advantage.", 2, types=["Warrior", "Berserker", "Samurai"]),
        A("rally", "Knight", "Leadership.", 2),
    ],
    "pattern:mill": [
        A("phantasms", "Cloaker", "Phantasms.", 2, guilds=["Dimir"], types=["Illusion", "Shade"]),
        A("confusion_gaze", "Library Automaton", "Gaze of Confusion.", 2, types=["Construct", "Golem", "Wizard"]),
        T("forgetful", "Alehouse Drake", "Forgetful Spellcasting.", 1, types=["Drake", "Faerie"]),
        S("mindbender", [("Detect Thoughts", 2), ("Confusion", 4), ("Programmed Illusion", 6)], 2, types=["Wizard", "Illusion"]),
        T("mill", "Gibbering Mouther", "Gibbering.", 2),
    ],
}


# ------------------------------------------------------------------ expanded readings (SRD 5.1 + Tome of Beasts)
# More contexts per common mechanic, so creature type, colour and the plane's colour themes
# (color_identity.py words) pick different donors. Inserted before each list's default.
EXTRA = {
    "Trample": [
        T("gore_charge", "Minotaur", "Charge.", 2, types=["Minotaur", "Bull", "Ox"], words=["horn", "gore"]),
        T("pounce", "Saber-Toothed Tiger", "Pounce.", 2, types=["Cat", "Lion", "Tiger"], words=["pounce", "fang", "leap"]),
        T("dino_charge", "Triceratops", "Trampling Charge.", 2, types=["Dinosaur"], words=["horn", "stomp"]),
        K("elephant_stomp", "Elephant", "Stomp.", 2, types=["Elephant", "Loxodon", "Mammoth"], words=["stomp", "rock"]),
        T("boar_charge", "Boar", "Charge.", 1, types=["Boar", "Pig", "Swine"]),
        T("goat_charge", "Giant Goat", "Charge.", 1, types=["Goat", "Sheep"], words=["ram"]),
        T("elk_charge", "Giant Elk", "Charge.", 1, types=["Elk", "Deer", "Antelope"]),
        T("dark_charge", "Black Knight Commander", "Charge.", 2, types=["Knight", "Horse"], colors=["B"], words=["nightmare", "grave", "lance"]),
        T("fenris", "Son Of Fenris", "Trampling Charge.", 3, types=["Wolf", "Serpent"], words=["fang", "storm"]),
        T("iron_charge", "Gorgon", "Trampling Charge.", 2, types=["Construct", "Golem", "Juggernaut"], words=["metal", "iron", "oil"]),
        T("rolling", "Shoggoth", "Rolling Charge.", 3, types=["Ooze", "Horror", "Eldrazi"]),
        T("rampage_r", "Gnoll", "Rampage.", 2, colors=["R"], types=["Gnoll", "Hyena", "Warrior"], words=["blood", "fast"]),
    ],
    "Menace": [
        A("dreadful_glare", "Mummy", "Dreadful Glare.", 2, types=["Mummy", "Zombie"], words=["decay", "wither"]),
        T("horrific", "Sea Hag", "Horrific Appearance.", 2, types=["Hag", "Nightmare"], words=["nightmare", "haunt"]),
        A("terror_mask", "Dissimortuum", "Terrifying Mask.", 2, types=["Horror", "Spirit", "Shade"], words=["mask", "nightmare"]),
        T("fearsome_gaze", "Einherjar", "Fearsome Gaze.", 2, types=["Warrior", "Berserker", "Soldier"], words=["rune", "storm", "legion"]),
        A("frightful_charge", "Black Knight Commander", "Frightful Charge (Recharges after a Short or Long Rest).", 2,
          types=["Knight", "Horse"], colors=["B"]),
        A("devil_fear", "Automata Devil", "Fear Aura.", 3, types=["Devil", "Construct"], words=["chain", "metal"]),
        A("madness", "Adult Void Dragon", "Aura of Madness.", 3, types=["Eldrazi", "Horror"], words=["mind", "dream", "nightmare"]),
        A("dino_presence", "Spinosaurus", "Frightful Presence.", 2, types=["Dinosaur"]),
    ],
    "Deathtouch": [
        T("medusa", "Medusa", "Petrifying Gaze.", 3, types=["Gorgon"], words=["stone", "gaze"]),
        K("withering", "Ghost", "Withering Touch.", 2, types=["Spirit", "Specter", "Shade", "Wraith"], words=["ghost", "haunt", "wither"]),
        K("wight_drain", "Wight", "Life Drain.", 2, types=["Zombie", "Skeleton", "Knight"], colors=["B"], words=["grave", "blood"]),
        T("butterfly", "Death Butterfly Swarm", "Potent Poison.", 2, types=["Insect"], words=["venom", "poison"]),
        T("deadly_precision", "Tosculi Elite Bow Raider", "Deadly Precision.", 2, types=["Archer", "Scout", "Ranger"], words=["venom", "blade"]),
        T("poison_flesh", "Ala", "Poison Flesh.", 2, types=["Hag", "Ooze", "Phyrexian"], words=["rot", "venom", "oil"]),
        K("dart", "Deep Gnome (Svirfneblin)", "Poisoned Dart.", 1, types=["Gnome", "Goblin", "Rogue", "Assassin"], words=["dart", "venom"]),
        K("spit_poison", "Guardian Naga", "Spit Poison.", 2, types=["Naga", "Serpent"], words=["venom"]),
        K("venom_fist", "Venomous Mummy", "Venomous Fist.", 2, types=["Mummy"], words=["venom"]),
    ],
    "Vigilance": [
        T("all_around", "Mamura", "All-Around Vision.", 2, types=["Eye", "Horror", "Fungus"], words=["eye"]),
        T("divine_aware", "Planetar", "Divine Awareness.", 2, types=["Angel", "Archon"], words=["holy", "light"]),
        T("sentinel", "Empty Cloak", "Diligent Sentinel.", 1, types=["Construct", "Golem", "Wall"], words=["watch", "ward", "sentry"]),
        T("pack_sense", "Wolf", "Keen Hearing and Smell.", 1, types=["Wolf", "Dog", "Hound", "Jackal"]),
        T("eagle_eye", "Giant Eagle", "Keen Sight.", 1, types=["Bird", "Griffin", "Hippogriff"], words=["sky", "soar", "wing"]),
        T("protector", "Temple Dog", "Protector's Initiative.", 2, types=["Dog", "Soldier", "Cleric"], words=["legion"]),
        T("defensive_zone", "Gearforged Templar", "Defensive Zone.", 2, types=["Knight", "Soldier"], words=["metal", "iron", "law"]),
        T("blood_sense", "Red Hag", "Blood Sense.", 1, types=["Hag", "Vampire"], words=["blood"]),
    ],
    "Flash": [
        T("shadow_stealth", "Shadow", "Shadow Stealth.", 1, types=["Shade", "Rogue", "Ninja"], colors=["B"], words=["shadow", "nightmare"]),
        A("quasit_invis", "Quasit", "Invisibility.", 1, types=["Demon", "Imp", "Devil"]),
        A("hag_passage", "Green Hag", "Invisible Passage.", 2, types=["Hag", "Faerie"], colors=["G"], words=["thorn", "grow"]),
        A("unicorn_port", "Unicorn", "Teleport (1/Day).", 2, types=["Unicorn", "Angel", "Pegasus"], colors=["W"], words=["holy", "light"]),
        T("leshy_camo", "Leshy", "Camouflage.", 1, types=["Plant", "Treefolk", "Druid"], words=["thorn", "grow"]),
        T("sand_stealth", "Anubian", "Sand Stealth.", 1, types=["Jackal", "Mummy", "Snake"], words=["desert", "sand"]),
        T("swamp_stealth", "Serpopard", "Swamp Stealth.", 1, types=["Frog", "Lizard", "Crocodile"], words=["muck", "swamp"]),
        T("sea_camo", "Giant Octopus", "Underwater Camouflage.", 1, types=["Octopus", "Squid", "Fish", "Merfolk", "Kraken"]),
        T("elf_surprise", "Elvish Veteran Archer", "Surprise Attack.", 1, types=["Elf", "Archer", "Scout"]),
        T("spider_ambush", "Sand Spider", "Ambusher.", 2, types=["Spider", "Insect"]),
        T("misty_escape", "Vampire, Bat Form", "Misty Escape.", 3, types=["Vampire"], words=["blood", "mist"]),
        T("snow_invis", "Ice Maiden", "Snow Invisibility.", 1, colors=["U"], words=["snow", "ice", "frost"]),
    ],
    "Lifelink": [
        A("kiss", "Succubus/Incubus", "Draining Kiss.", 2, types=["Demon", "Vampire", "Faerie"], words=["seduce", "allure", "kiss"]),
        K("specter_drain", "Specter", "Life Drain.", 2, types=["Spirit", "Specter", "Shade"]),
        A("soul_drain", "Soul Eater", "Soul Drain.", 3, types=["Demon", "Horror"], words=["soul", "pact", "debt"]),
        K("drain_life", "Koschei", "Drain Life.", 3, types=["Lich", "Warlock"], words=["ritual", "pact"]),
        T("blood_armor", "Herald Of Blood", "Blood Armor.", 2, types=["Vampire", "Cleric"], words=["blood", "ritual"]),
        A("siphon_aura", "Red Hag", "Siphoning Aura (Recharge 5-6).", 2, types=["Hag", "Warlock", "Shaman"], words=["blood", "ritual"]),
        K("deathwisp", "Deathwisp", "Life Drain.", 2, types=["Spirit"], words=["ghost", "haunt"]),
        A("unicorn_heal", "Unicorn", "Healing Touch.", 2, types=["Unicorn"], colors=["W"]),
    ],
    "Defender": [
        T("immutable", "Stone Golem", "Immutable Form.", 2, types=["Wall", "Golem", "Gargoyle"], words=["stone", "rock"]),
        T("gargoyle_still", "Gargoyle", "False Appearance.", 1, types=["Gargoyle", "Statue"], words=["stone"]),
        T("tree_still", "Treant", "False Appearance.", 1, types=["Plant", "Treefolk"], colors=["G"]),
        T("protector_def", "Temple Dog", "Protector's Initiative.", 2, types=["Dog", "Soldier", "Cleric", "Knight"], colors=["W"], words=["ward", "holy", "law"]),
        T("rock_camo", "Stone Giant", "Stone Camouflage.", 1, types=["Giant", "Elemental"], words=["rock", "stone"]),
        T("zone_def", "Gearforged Templar", "Defensive Zone.", 2, types=["Construct"], words=["metal", "iron"]),
        T("mind_wall", "Couatl", "Shielded Mind.", 1, colors=["U"], types=["Illusion", "Wall"], words=["mind", "rune"]),
    ],
    "First strike": [
        T("hydra_heads", "Hydra", "Reactive Heads.", 2, types=["Hydra"]),
        T("quick_draw", "Baba Yaga's Horsemen, Red Sun", "Quick Draw.", 2, types=["Knight", "Samurai"], words=["blade", "lance"]),
        T("rat_nimble", "Ratfolk", "Nimbleness.", 1, types=["Rat", "Mouse", "Rogue"]),
        T("inhuman_quick", "Vile Barber", "Inhumanly Quick.", 2, types=["Faerie", "Assassin"], colors=["B"], words=["blade"]),
        T("forest_quick", "Vila", "Forest Quickness.", 1, types=["Elf", "Dryad"], colors=["G"]),
        T("martial_fs", "Hobgoblin", "Martial Advantage.", 2, types=["Soldier", "Warrior"], words=["legion", "warleader"]),
        T("pack_fs", "Wolf", "Pack Tactics.", 1, types=["Wolf", "Dog", "Hyena"]),
    ],
    "Haste": [
        T("speed_surge", "Elder Shadow Drake", "Speed Surge (3/Day).", 2, types=["Drake", "Dragon"], words=["wing", "sky"]),
        T("snow_speed", "Wolf Spirit Swarm", "Speed Over Snow.", 1, types=["Wolf"], words=["snow", "ice", "frost"]),
        T("rushing_slam", "Temple Dog", "Rushing Slam.", 2, types=["Dog", "Construct", "Golem"]),
        T("centaur_charge", "Centaur", "Charge.", 1, types=["Centaur", "Horse", "Knight"], words=["charge", "lance"]),
        T("lion_pounce", "Lion", "Pounce.", 1, types=["Cat", "Lion"], words=["leap"]),
        T("ogre_aggressive", "Ogre Chieftain, Corrupted", "Aggressive.", 2, types=["Ogre", "Giant", "Troll"]),
        T("frenzy_h", "Sahuagin", "Blood Frenzy.", 1, types=["Fish", "Shark", "Merfolk"], words=["blood"]),
        T("battle_frenzy", "Einherjar", "Battle Frenzy.", 2, types=["Berserker", "Warrior"], words=["rune", "storm", "legion"]),
        T("reckless_h", "Berserker", "Reckless.", 1, colors=["R"], types=["Barbarian", "Minotaur"]),
    ],
    "Indestructible": [
        T("iron_form", "Iron Golem", "Immutable Form.", 2, types=["Golem", "Construct"], words=["metal", "iron"]),
        T("oni_regen", "Oni", "Regeneration.", 2, types=["Ogre", "Demon"]),
        T("naga_rejuv", "Guardian Naga", "Rejuvenation.", 3, types=["Naga", "Snake", "Serpent"]),
        T("mummy_rejuv", "Mummy Lord", "Rejuvenation.", 3, types=["Mummy"], words=["grave", "decay", "law"]),
        T("death_throes", "Balor", "Death Throes.", 3, types=["Demon"], colors=["R"]),
        T("relentless_adv", "Dullahan", "Relentless Advance.", 2, types=["Knight", "Horseman", "Spirit"], colors=["B"]),
        T("cold_regen", "Beli", "Cold Regeneration.", 2, colors=["U"], words=["snow", "ice", "frost"]),
        T("vine_regen", "Vine Lord", "Regeneration.", 2, types=["Plant", "Treefolk", "Fungus"], colors=["G"]),
    ],
    "Ward": [
        T("fey_resist", "Dryad", "Magic Resistance.", 1, types=["Dryad", "Faerie", "Elf"], colors=["G"]),
        T("golem_resist", "Clay Golem", "Magic Resistance.", 2, types=["Golem", "Construct"]),
        T("devil_resist", "Bearded Devil", "Magic Resistance.", 1, types=["Devil", "Demon", "Imp"]),
        T("turn_resist", "Haugbui", "Turn Resistance.", 1, types=["Zombie", "Skeleton", "Spirit"], colors=["B"]),
        T("arcane_guard", "Spectral Guardian", "Variant: Arcane Guardian.", 2, types=["Spirit", "Wizard"], words=["rune", "ward"]),
    ],
    "Hexproof": [
        T("holy_mind", "Couatl", "Shielded Mind.", 1, colors=["W"], types=["Angel", "Cleric", "Monk"], words=["mind", "holy"]),
        T("grick_camo", "Grick", "Stone Camouflage.", 1, types=["Horror", "Worm", "Insect"], words=["stone", "rock"]),
        T("water_veil", "Rusalka", "Watery Camouflage.", 1, types=["Merfolk", "Fish", "Serpent", "Spirit"], colors=["U"]),
        T("swamp_veil", "Miremal", "Swamp Camouflage.", 1, types=["Frog", "Lizard", "Fungus"], colors=["B", "G"], words=["muck"]),
        T("fey_resist_h", "Dryad", "Magic Resistance.", 1, types=["Dryad", "Faerie", "Elf"], colors=["G"]),
    ],
    "Double strike": [
        T("frenzy_ds", "Hunter Shark", "Blood Frenzy.", 2, types=["Shark", "Fish", "Vampire"], words=["blood"]),
        T("gladiator_brute", "Gladiator", "Brute.", 2, types=["Warrior", "Gladiator", "Soldier"]),
        T("minotaur_reckless", "Minotaur", "Reckless.", 2, types=["Minotaur", "Berserker"]),
        T("savage_hunger", "Beggar Ghoul", "Savage Hunger.", 1, types=["Zombie", "Ghoul"]),
        K("dagger_flurry", "Ratfolk Rogue", "Rat Dagger Flurry.", 2, types=["Rat", "Rogue", "Ninja"]),
        T("pack_ds", "Wolf", "Pack Tactics.", 1, types=["Wolf", "Hyena", "Dog"]),
    ],
    "Prowess": [
        S("storm_bolts", [("Shocking Grasp", 0), ("Scorching Ray", 2), ("Lightning Bolt", 3)], 2,
          colors=["U", "R"], types=["Wizard", "Shaman", "Weird"], words=["storm"]),
        S("mind_arts", [("Detect Thoughts", 2), ("Suggestion", 2), ("Confusion", 4)], 2,
          colors=["U"], types=["Advisor", "Sphinx"], words=["mind", "thought"]),
        S("war_magic", [("Shield", 1), ("Misty Step", 2), ("Mirror Image", 2)], 2, types=["Monk", "Warrior", "Knight", "Samurai"]),
        K("eldritch_blade", "Fext", "Eldritch Blade.", 2, types=["Warlock", "Knight"], colors=["B"], words=["pact"]),
        T("magic_fists", "Couatl", "Magic Weapons.", 1, types=["Monk", "Samurai"]),
    ],
    "Flying": [
        T("eagle_sight", "Giant Eagle", "Keen Sight.", 1, types=["Bird", "Griffin", "Hippogriff"], words=["sky", "soar"]),
        T("misty_wings", "Vampire, Bat Form", "Misty Escape.", 3, types=["Vampire", "Bat"], words=["blood", "mist"]),
    ],
    # From AFR/CLB, where Wizards printed D&D monsters as cards: the mechanic each card got for its monster.
    "pattern:sacrifice": [
        A("animate_chains", "Chain Devil", "Animate Chains (Recharges after a Short or Long Rest).", 2, types=["Devil"], words=["chain"]),
        T("rust_metal", "Rust Monster", "Rust Metal.", 2, words=["artifact", "rust", "metal"]),
    ],
    "pattern:shrink": [
        T("stench", "Hezrou", "Stench.", 2, types=["Demon", "Frog", "Ooze"], words=["blocked", "stench"]),
        T("hag_horror", "Sea Hag", "Horrific Appearance.", 2, types=["Hag"], words=["opponents"]),
    ],
    "pattern:treasure": [
        T("xorn_sense", "Xorn", "Treasure Sense.", 1, types=["Elemental", "Dwarf", "Dragon"], words=["gold", "treasure"]),
    ],
    "pattern:attacks_if_able": [
        T("berserk", "Clay Golem", "Berserk.", 2, types=["Golem", "Construct"]),
        T("frenzied_rage", "Deep One", "Frenzied Rage.", 2, types=["Merfolk", "Fish", "Horror"]),
        T("reckless_a", "Berserker", "Reckless.", 1, types=["Berserker", "Warrior", "Barbarian", "Minotaur"]),
        T("aggressive_a", "Orc", "Aggressive.", 1),
    ],
    "pattern:fight": [
        K("constrict_f", "Giant Constrictor Snake", "Constrict.", 2, types=["Snake", "Serpent", "Wurm"]),
        A("deadly_leap", "Bulette", "Deadly Leap.", 2, types=["Beast", "Insect", "Worm"], words=["leap"]),
        T("pounce_f", "Saber-Toothed Tiger", "Pounce.", 2, types=["Cat", "Lion"]),
        T("rampage_f", "Gnoll", "Rampage.", 2, types=["Gnoll", "Hyena", "Wolf"]),
        T("brute_f", "Bugbear", "Brute.", 1),
    ],
    "pattern:blink": [
        A("unicorn_blink", "Unicorn", "Teleport (1/Day).", 2, types=["Unicorn", "Angel"], colors=["W"]),
        T("misty_blink", "Vampire, Bat Form", "Misty Escape.", 3, types=["Vampire"]),
        A("void_port", "Adult Void Dragon", "Teleport.", 3, types=["Eldrazi", "Horror", "Dragon"]),
        A("blink_dog", "Blink Dog", "Teleport (Recharge 4–6).", 2),
    ],
}
for _k, _extra in EXTRA.items():
    _cur = VARIANTS.get(_k, [])
    if _cur and not _cur[-1].get("when"):
        VARIANTS[_k] = _cur[:-1] + _extra + _cur[-1:]  # the default stays last
    else:
        VARIANTS[_k] = _cur + _extra


PATTERN_REGEX = {
    "pattern:token_creation": r"\bcreate[s]? (?:a|an|one|two|three|four|five|x|\w+) .*?\btokens?\b",
    "pattern:reanimation": r"(?:return|put) (?:target |a |all |up to \w+ target )?creature cards? (?:from (?:your |a |an opponent's )?graveyard|exiled with [^.]*?) (?:to|onto) the battlefield",
    "pattern:sacrifice": r"\bsacrifice (?:a|another|an?) (?:creature|artifact|permanent)\b",
    "pattern:counters_growth": r"\+1/\+1 counters? on",
    "pattern:card_draw": r"\bdraws? (?:a|two|three|x|\w+) cards?\b|\bput (?:it|them|that card|those cards|the chosen cards?|\w+ cards?) into your hand",
    "pattern:discard": r"\bdiscards? (?:a|two|x|\w+ )?cards?\b",
    "pattern:exile": r"\bexile (?:target|another target|each|all)\b",
    "pattern:treasure": r"\btreasure tokens?\b",
    "pattern:gain_control": r"\bgain control of\b",
    "pattern:copy_spell": r"\bcopy (?:target|that|it)\b.*?\bspell\b|\bcopy target (?:instant|sorcery)",
    "pattern:tap": r"\btap target (?:creature|permanent)\b",
    "pattern:shrink": r"gets? -\d+/-\d+|gets? -x/-x|-1/-1 counters? on",
    "pattern:damage_any": r"deals? (?:\d+|x) damage to any target",
    "pattern:gain_life": r"\byou gain (?:\d+|x|that much) life\b",
    "pattern:extra_combat": r"\badditional combat phase\b|\buntap all creatures you control\b",
    "pattern:tutor": r"search your library for|reveal the top \w+ cards.{0,200}?(?:put|choose).{0,160}?(?:into your hand|onto the battlefield)",
    "pattern:counter": r"\bcounter target\b",
    "pattern:mana": r"\badd (?:\{[wubrgcsx0-9]\}|one mana|\w+ mana|mana)",
    "pattern:spellcast": r"whenever you cast (?:or copy )?an instant or sorcery",
    "pattern:attacks_if_able": r"attacks? each (?:combat|turn) if able",
    "pattern:fight": r"\bfights?\b",
    "pattern:blink": r"phases? out|return (?:this creature|~|it) to its owner's hand|exile (?:this creature|~|it), then return it",
    "pattern:mill": r"\bmills? (?:\d+|x|a|\w+) cards?\b|puts? the top \w+ cards? of (?:your|their|his or her) library into (?:your|their|his or her) graveyard",
}
VARIANTS["pattern:spellcast"] = VARIANTS["Prowess"]  # "whenever you cast an instant or sorcery" is prowess
for _k, _rx in PATTERN_REGEX.items():
    for _var in VARIANTS[_k]:
        _var["regex"] = _rx


if __name__ == "__main__":
    import os
    import re
    import sys

    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, here)
    os.chdir(os.path.dirname(here))
    from fractions import Fraction

    import json

    from creature_converter import MonsterProcessor

    def load(path, keep=lambda r: True):
        return MonsterProcessor().process_monsters([r for r in json.load(open(path, encoding="utf-8")) if keep(r)])

    # the only licensed donor pools: SRD 5.1 (+ the creatures SRD 5.2 adds) and Tome of Beasts
    base = load("data/source/monsters_srd.json")
    base.update(load("data/source/monsters_srd52.json"))
    ogl = load("data/source/monsters_ogl.json", lambda r: str(r.get("source", "")).startswith("Tome of Beasts"))
    ogl.update(load("data/source/monsters_original.json"))  # the project's own write-ups

    def donor_record(name):  # SRD wins on a name clash
        return base.get(name) or ogl.get(name)

    def donor_cr(name):
        try:
            return float(Fraction(str(donor_record(name).get("Challenge", "")).split()[0]))
        except (ValueError, IndexError, ZeroDivisionError):
            return 99.0

    def block(name, title, section):
        html = (donor_record(name) or {}).get(section) or ""
        # A usage tag ("(3/Day)", "(Recharge 5–6)") may follow the title, as the engine allows.
        m = re.search(r"<h4>" + re.escape(title.rstrip(".")) + r"(?:\s*\([^)]*\))?\.</h4>(.*?)</property-block>", html, re.S)
        return m and m.group(1)

    REQUIRED = {"attack": "donor", "trait": "donor", "action": "donor", "spell": "spells", "stat": "stats"}
    SECTION = {"attack": "Actions", "trait": "Traits", "action": "Actions"}
    WHEN_KEYS = {"types", "colors", "guilds", "words"}
    GUILDS = {"Azorius", "Dimir", "Rakdos", "Golgari", "Selesnya", "Orzhov", "Izzet", "Gruul", "Boros", "Simic"}
    COVERAGE = ["Regenerate", "Protection", "Infect", "Toxic", "Fear", "Bushido", "Bloodthirst",
                "Landwalk", "Scry", "Shroud", "Goad", "Flying", "First strike", "Double strike", "Deathtouch", "Lifelink", "Trample", "Vigilance", "Haste",
                "Reach", "Menace", "Hexproof", "Indestructible", "Defender", "Flash", "Ward", "Prowess",
                "Convoke", "Bloodrush", "Scavenge", "Unleash", "Detain", "Overload", "Cipher", "Extort", "Evolve",
                "Battalion", "Populate", "Radiance", "Haunt", "Replicate", "Forecast", "Graft", "Dredge", "Transmute",
                "Hellbent", "Riot", "Mentor", "Jump-start", "Surveil", "Undergrowth", "Addendum", "Adapt", "Afterlife",
                "Spectacle", "Amass", "Proliferate", "Disguise", "Collect evidence", "Suspect", "Investigate"]
    COVERAGE += list(PATTERN_REGEX)
    assert set(COVERAGE) == set(VARIANTS), set(COVERAGE) ^ set(VARIANTS)

    n, donors, high_defaults = 0, set(), []
    for key, lst in VARIANTS.items():
        assert 2 <= len(lst) <= 20, f"{key}: {len(lst)} variants"
        assert lst[-1]["when"] == {}, f"{key}: last variant must be default"
        # colours only break ties when mixed with types/guilds/words; a colour-only meaning wins on colour
        for v in lst[:-1]:
            assert v["when"], f"{key}/{v['id']}: only the last variant may be a default"
        # trait/action donors > 4 CR steps above the creature are skipped: keep a low-CR fallback
        assert any(v["form"] in ("spell", "stat", "attack") or donor_cr(v["donor"][0]) <= 2 for v in lst), \
            f"{key}: no option usable by a low-CR creature"
        d = lst[-1]
        if d.get("donor") and d["form"] != "attack" and donor_cr(d["donor"][0]) > 2:
            high_defaults.append(f"{key}({d['donor'][0]} CR {donor_cr(d['donor'][0]):g})")
        ids = [v["id"] for v in lst]
        assert len(ids) == len(set(ids)), f"{key}: duplicate ids"
        for v in lst:
            n += 1
            tag = f"{key}/{v['id']}"
            assert v["form"] in REQUIRED and v.get(REQUIRED[v["form"]]), tag
            assert v["cost"] in (1, 2, 3), tag
            assert not {"text", "title", "weapon"} & set(v), f"{tag}: no prose fields allowed"
            w = v["when"]
            assert set(w) <= WHEN_KEYS, tag
            assert set(w.get("colors", [])) <= set("WUBRG"), tag
            assert set(w.get("guilds", [])) <= GUILDS, tag
            assert all(x == x.lower() for x in w.get("words", [])), tag
            if v["form"] in SECTION:
                name, title = v["donor"]
                body = block(name, title, SECTION[v["form"]])
                assert body, f"{tag}: {v['donor']} not in SRD/Tome of Beasts {SECTION[v['form']]}"
                if v["form"] == "attack":
                    assert "Attack:" in re.sub("<.*?>", "", body), f"{tag}: donor is not an attack"
                if v["form"] == "action":
                    assert "Attack:" not in re.sub("<.*?>", "", body), f"{tag}: attack donor should use form attack"
                donors.add(name)
            if v["form"] == "spell":
                for name, lvl in v["spells"]:
                    assert SRD_SPELLS.get(name) == lvl, f"{tag}: {name} ({lvl}) not in SRD set"
            if key.startswith("pattern:"):
                re.compile(v["regex"], re.I)
    hits = {"pattern:token_creation": "create two 1/1 white Soldier creature tokens",
            "pattern:reanimation": "return target creature card from your graveyard to the battlefield",
            "pattern:damage_any": "it deals 3 damage to any target", "pattern:mill": "target player mills three cards",
            "pattern:shrink": "target creature gets -2/-2 until end of turn"}
    for k, s in hits.items():
        assert re.search(VARIANTS[k][0]["regex"], s, re.I), k
    print(f"ok: {len(VARIANTS)} mechanics, {n} variants, {len(donors)} donor monsters "
          f"({len(donors - set(base))} from Tome of Beasts)")
    if high_defaults:
        print("defaults above CR 2 (no fitting low-CR donor):", ", ".join(high_defaults))
