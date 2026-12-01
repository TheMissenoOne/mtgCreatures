"""Configuration and data definitions for the MTG to D&D 5e conversion.

Holds the CR baseline table, the score -> CR ladder, and for every keyword /
colour trait both its stat-block HTML (KEYWORDS / COLOR_TRAITS) and its numeric
balance entry (KEYWORD_BALANCE / COLOR_TRAIT_BALANCE).

Trait cost system: every trait has a complexity "cost"; the sum of applied
trait costs may not exceed TRAIT_BUDGETS for the creature's CR.
"""

# ==========================================================
# D&D 5e Challenge Rating data
# ==========================================================

CHALLENGE_RATINGS = {
    # Baseline row per CR: XP, AC, HP, proficiency ("bonus", DMG table), save DC, attack bonus.
    # AC, HP, attack bonus and save DC are medians of ~2,100 published monsters per CR (tests/benchmark_bestiary.py),
    # CR 1/8-12; above CR 12 the DMG curve scaled to meet them (few published samples there).
    "0":   {"Challenge": "0 (10 XP)", "Armor Class": 12, "Hit Points": 4, "bonus": 2, "DC": 10, "attack": 3},
    "1/8": {"Challenge": "1/8 (25 XP)", "Armor Class": 12, "Hit Points": 11, "bonus": 2, "DC": 11, "attack": 4},
    "1/4": {"Challenge": "1/4 (50 XP)", "Armor Class": 13, "Hit Points": 15, "bonus": 2, "DC": 11, "attack": 4},
    "1/2": {"Challenge": "1/2 (100 XP)", "Armor Class": 13, "Hit Points": 22, "bonus": 2, "DC": 12, "attack": 4},
    "1": {"Challenge": "1 (200 XP)", "Armor Class": 13, "Hit Points": 28, "bonus": 2, "DC": 12, "attack": 4},
    "2": {"Challenge": "2 (450 XP)", "Armor Class": 14, "Hit Points": 42, "bonus": 2, "DC": 13, "attack": 5},
    "3": {"Challenge": "3 (700 XP)", "Armor Class": 14, "Hit Points": 52, "bonus": 2, "DC": 13, "attack": 5},
    "4": {"Challenge": "4 (1100 XP)", "Armor Class": 15, "Hit Points": 71, "bonus": 2, "DC": 14, "attack": 6},
    "5": {"Challenge": "5 (1800 XP)", "Armor Class": 15, "Hit Points": 84, "bonus": 3, "DC": 14, "attack": 6},
    "6": {"Challenge": "6 (2300 XP)", "Armor Class": 15, "Hit Points": 95, "bonus": 3, "DC": 15, "attack": 7},
    "7": {"Challenge": "7 (2900 XP)", "Armor Class": 16, "Hit Points": 105, "bonus": 3, "DC": 15, "attack": 7},
    "8": {"Challenge": "8 (3900 XP)", "Armor Class": 16, "Hit Points": 119, "bonus": 3, "DC": 15, "attack": 8},
    "9": {"Challenge": "9 (5000 XP)", "Armor Class": 16, "Hit Points": 127, "bonus": 4, "DC": 16, "attack": 8},
    "10": {"Challenge": "10 (5900 XP)", "Armor Class": 17, "Hit Points": 140, "bonus": 4, "DC": 16, "attack": 9},
    "11": {"Challenge": "11 (7200 XP)", "Armor Class": 17, "Hit Points": 154, "bonus": 4, "DC": 17, "attack": 9},
    "12": {"Challenge": "12 (8400 XP)", "Armor Class": 17, "Hit Points": 161, "bonus": 4, "DC": 17, "attack": 10},
    "13": {"Challenge": "13 (10000 XP)", "Armor Class": 18, "Hit Points": 174, "bonus": 5, "DC": 17, "attack": 10},
    "14": {"Challenge": "14 (11500 XP)", "Armor Class": 18, "Hit Points": 188, "bonus": 5, "DC": 18, "attack": 11},
    "15": {"Challenge": "15 (13000 XP)", "Armor Class": 18, "Hit Points": 201, "bonus": 5, "DC": 18, "attack": 11},
    "16": {"Challenge": "16 (15000 XP)", "Armor Class": 18, "Hit Points": 215, "bonus": 5, "DC": 19, "attack": 12},
    "17": {"Challenge": "17 (18000 XP)", "Armor Class": 19, "Hit Points": 221, "bonus": 6, "DC": 19, "attack": 12},
    "18": {"Challenge": "18 (20000 XP)", "Armor Class": 19, "Hit Points": 235, "bonus": 6, "DC": 19, "attack": 13},
    "19": {"Challenge": "19 (22000 XP)", "Armor Class": 19, "Hit Points": 248, "bonus": 6, "DC": 20, "attack": 13},
    "20": {"Challenge": "20 (25000 XP)", "Armor Class": 19, "Hit Points": 268, "bonus": 6, "DC": 22, "attack": 14},
    "21": {"Challenge": "21 (33000 XP)", "Armor Class": 19, "Hit Points": 302, "bonus": 7, "DC": 22, "attack": 15},
    "22": {"Challenge": "22 (41000 XP)", "Armor Class": 20, "Hit Points": 335, "bonus": 7, "DC": 22, "attack": 15},
    "23": {"Challenge": "23 (50000 XP)", "Armor Class": 21, "Hit Points": 369, "bonus": 7, "DC": 22, "attack": 16},
    "24": {"Challenge": "24 (62000 XP)", "Armor Class": 21, "Hit Points": 402, "bonus": 7, "DC": 22, "attack": 16},
    "25": {"Challenge": "25 (75000 XP)", "Armor Class": 21, "Hit Points": 436, "bonus": 8, "DC": 22, "attack": 16},
    "26": {"Challenge": "26 (90000 XP)", "Armor Class": 21, "Hit Points": 470, "bonus": 8, "DC": 22, "attack": 16},
    "27": {"Challenge": "27 (105000 XP)", "Armor Class": 22, "Hit Points": 537, "bonus": 8, "DC": 23, "attack": 17},
    "28": {"Challenge": "28 (120000 XP)", "Armor Class": 22, "Hit Points": 604, "bonus": 8, "DC": 23, "attack": 17},
    "29": {"Challenge": "29 (135000 XP)", "Armor Class": 22, "Hit Points": 671, "bonus": 9, "DC": 23, "attack": 19},
    "30": {"Challenge": "30 (155000 XP)", "Armor Class": 22, "Hit Points": 738, "bonus": 9, "DC": 24, "attack": 19},
}
# No CR 30 ceiling: the ladder goes on past the DMG table, extending its last steps (XP +20,000, HP +40 per CR: the Tarrasque has 676;
# proficiency every 4 CRs, DC/attack every 3, AC every 5). ponytail: linear guess, no published monster up here.
for _k in range(31, 61):
    _d = _k - 30
    CHALLENGE_RATINGS[str(_k)] = {"Challenge": "%d (%d XP)" % (_k, 155000 + 20000 * _d), "Armor Class": 22 + _d // 5,
                                  "Hit Points": 738 + 40 * _d, "bonus": 9 + (_d + 1) // 4, "DC": 24 + _d // 3,
                                  "attack": 19 + _d // 3}



ATTRIBUTES = ["STR", "DEX", "CON", "INT", "WIS", "CHA"]

# ==========================================================
# COLOR TRAITS (stat-block HTML). Keys are internal colour-pair identifiers;
# titles and text are setting-agnostic.
# ==========================================================
COLOR_TRAITS = {
    "azorius": "<property-block><h4>Lawful Authority.</h4><p>Once per combat, the creature can cast <em>Hold Person</em> (DC based on CR) without components. It has advantage on Intelligence (History) and Investigation checks related to law and governance.</p></property-block>",

    "dimir": "<property-block><h4>Shadow Operative.</h4><p>The creature has advantage on Dexterity (Stealth). During the first round of combat, attacks made against surprised creatures are automatic critical hits.</p></property-block>",

    "rakdos": "<property-block><h4>Blood Fervor.</h4><p>When reduced below half its hit points, the creature gains advantage on attack rolls and adds 1d8 fire damage to all attacks until the end of its next turn.</p></property-block>",

    "golgari": "<property-block><h4>Grave Resilience.</h4><p>The creature has resistance to poison and necrotic damage. When reduced to 0 HP, it can make a Constitution saving throw (DC 10 + damage taken) to instead drop to 1 HP.</p></property-block>",

    "selesnya": "<property-block><h4>Collective Unity.</h4><p>All allied creatures within 10 feet gain +1 AC. The creature can cast <em>Entangle</em> once per combat.</p></property-block>",

    "orzhov": "<property-block><h4>Debt Collector.</h4><p>Whenever this creature deals damage, the target must succeed on a Wisdom saving throw or have disadvantage on its next attack roll.</p></property-block>",

    "izzet": "<property-block><h4>Arcane Overload.</h4><p>Once per combat, when the creature casts a spell or deals elemental damage, it may maximize one damage die.</p></property-block>",

    "gruul": "<property-block><h4>Clan Rampage.</h4><p>If the creature moves at least 20 feet straight toward a target and hits it with a melee attack, the attack deals an extra 2d8 damage.</p></property-block>",

    "boros": "<property-block><h4>Legion Tactics.</h4><p>The creature adds its proficiency bonus to initiative. If an ally is within 5 feet of the target, it deals an extra 1d6 damage.</p></property-block>",

    "simic": "<property-block><h4>Adaptive Evolution.</h4><p>At the start of each of its turns, the creature may choose to gain resistance to one damage type until the start of its next turn.</p></property-block>",

    # Mono-color traits (single-color cards)
    "white": "<property-block><h4>Restorative Aura.</h4><p>At the start of each of its turns, this creature grants one creature of its choice within 30 feet temporary hit points equal to its proficiency bonus. This creature also has advantage on saving throws against being frightened.</p></property-block>",

    "blue": "<property-block><h4>Arcane Insight.</h4><p>This creature can cast one cantrip of its choice from the wizard spell list, using Intelligence as its spellcasting ability. It has advantage on Intelligence (Arcana) checks and can read all writing regardless of language.</p></property-block>",

    "black": "<property-block><h4>Death Hunger.</h4><p>When this creature reduces an enemy to 0 hit points, it regains hit points equal to its proficiency bonus. It has advantage on saving throws against being charmed and on death saving throws.</p></property-block>",

    "red": "<property-block><h4>Savage Fury.</h4><p>When this creature hits with a melee attack, it can make one additional attack with disadvantage against the same target as a bonus action. This creature also has advantage on initiative rolls.</p></property-block>",

    "green": "<property-block><h4>Natural Resilience.</h4><p>This creature has advantage on Constitution saving throws. When reduced below half its hit points, it regains 1d6 hit points at the start of each of its turns until it reaches 0 HP or is healed above half.</p></property-block>",


    # Three-, four-, five-color and colorless traits
    "bant": "<property-block><h4>Exalted Bulwark.</h4><p>The creature has advantage on saving throws against spells. Once per combat, when it is hit by an attack, it can use its reaction to gain resistance to that attack's damage.</p></property-block>",

    "esper": "<property-block><h4>Cold Calculation.</h4><p>Once per combat, the creature can cast <em>Counterspell</em> (DC based on CR) without components. It has advantage on Intelligence saving throws.</p></property-block>",

    "grixis": "<property-block><h4>Necrotic Ambition.</h4><p>When the creature reduces an enemy to 0 hit points, it can make one additional melee attack as a bonus action.</p></property-block>",

    "jund": "<property-block><h4>Predator's Hunger.</h4><p>When the creature hits a creature that is below half its hit points, the attack deals an extra 1d8 damage and the creature regains hit points equal to its proficiency bonus.</p></property-block>",

    "naya": "<property-block><h4>Primal Bounty.</h4><p>If the creature moves at least 15 feet straight toward a target and hits it with a melee attack, the target must succeed on a Strength saving throw (DC based on CR) or be knocked prone. Allies within 10 feet gain +1 to damage rolls.</p></property-block>",

    "abzan": "<property-block><h4>Enduring Legacy.</h4><p>When the creature is reduced to 0 hit points, it can make a Constitution saving throw (DC 10 + damage taken) to instead drop to 1 hit point. Allies within 10 feet have advantage on death saving throws.</p></property-block>",

    "jeskai": "<property-block><h4>Flowing Discipline.</h4><p>The creature can take the Dash or Disengage action as a bonus action. Once per combat, when it casts a spell or hits with an attack, it can make one additional attack.</p></property-block>",

    "sultai": "<property-block><h4>Ruthless Excess.</h4><p>The creature has resistance to poison damage. When it reduces an enemy to 0 hit points, it regains hit points equal to its proficiency bonus and can move up to half its speed without provoking opportunity attacks.</p></property-block>",

    "mardu": "<property-block><h4>Relentless Horde.</h4><p>The creature has advantage on attack rolls against any creature that has already been attacked this round. If an ally within 5 feet of the target hits it, this creature deals an extra 1d6 damage.</p></property-block>",

    "temur": "<property-block><h4>Elemental Frenzy.</h4><p>Once per combat, when the creature hits with an attack, it can deal an extra 1d8 cold, fire or lightning damage (its choice). It has advantage on initiative rolls.</p></property-block>",

    "fourcolor": "<property-block><h4>Chromatic Convergence.</h4><p>The creature has resistance to one damage type of its choice, which it can change as a bonus action. Once per combat, it can reroll one failed saving throw.</p></property-block>",

    "fivecolor": "<property-block><h4>Prismatic Dominion.</h4><p>The creature has advantage on saving throws against spells and magical effects. Once per combat, it can use its reaction to reroll one attack roll or saving throw.</p></property-block>",

    "colorless": "<property-block><h4>Hollow Resolve.</h4><p>The creature is immune to being charmed and has advantage on saving throws against being frightened. It does not need to eat, drink or sleep.</p></property-block>",
}

# ==========================================================
# NUMERIC BALANCE: per-colour trait
# ==========================================================
# Fields:
#   - cost: trait complexity cost (see TRAIT_BUDGETS)
#   - cr_offense / cr_defense: approximate CR adjustment on each side (float)
#   - dpr_bonus: approximate extra damage per round granted by the trait
#   - hp_multiplier: direct HP multiplier (1.2 = +20% HP)
#   - notes: free-form guidance
COLOR_TRAIT_BALANCE = {

    "azorius": {"cost": 2, "cr_offense": 0.2, "cr_defense": 0.6, "dpr_bonus": 0.0, "hp_multiplier": 1.00,
                "mechanism": "Save Throw + Control",
                "notes": "Controle tático; usa saves (Hold Person). Favor usar para criaturas com capacidade inteligente de combate. Legendary Action + Recharge."},

    "dimir": {"cost": 2, "cr_offense": 0.6, "cr_defense": 0.3, "dpr_bonus": 2.5, "hp_multiplier": 1.00,
              "mechanism": "Assassinate + Stealth",
              "notes": "Assassino/stealth — aumenta DPR inicial em surprise rounds. Advantage on Stealth, critical hits vs surprised creatures. Reaction-based."},

    "rakdos": {"cost": 2, "cr_offense": 0.8, "cr_defense": -0.1, "dpr_bonus": 3.0, "hp_multiplier": 1.00,
               "mechanism": "Fervor + High Damage",
               "notes": "Alto dano em explosão; mais ofensivo que defensivo. When bloodied, gain advantage on attacks. Extra d8 fire damage."},

    "golgari": {"cost": 2, "cr_offense": 0.3, "cr_defense": 1.0, "dpr_bonus": 0.5, "hp_multiplier": 1.20,
                "mechanism": "Regeneration + Evasion",
                "notes": "Recursão/resistência; aumenta efetivamente HP e durabilidade. Resistance to necrotic/poison. Regains 1d4 HP at end of turn."},

    "selesnya": {"cost": 2, "cr_offense": 0.2, "cr_defense": 0.6, "dpr_bonus": 0.5, "hp_multiplier": 1.05,
                 "mechanism": "Aura + Team Buff",
                 "notes": "Buff de aliados; utilitário defensivo em grupo. All allies within 10ft gain +1 AC. Aura effect, not ability-based."},

    "orzhov": {"cost": 2, "cr_offense": 0.3, "cr_defense": 0.4, "dpr_bonus": 0.8, "hp_multiplier": 1.00,
               "mechanism": "Drain + Debuff",
               "notes": "Drain/controle; penaliza inimigos em retribuição. When attacks hit, target has disadvantage on next attack. Reaction-based drain 1d4 HP."},

    "izzet": {"cost": 2, "cr_offense": 0.7, "cr_defense": 0.0, "dpr_bonus": 2.0, "hp_multiplier": 1.00,
              "mechanism": "Spell-like + High Damage",
              "notes": "Explosões de dano mágico; maximização ocasional aumenta DPR efetivo. Spell-like ability (recharge per day). Can max one damage die per spell."},

    "gruul": {"cost": 2, "cr_offense": 0.9, "cr_defense": 0.1, "dpr_bonus": 4.0, "hp_multiplier": 1.00,
             "mechanism": "Mobile + Extra Damage",
             "notes": "High DPR quando se move e ataca; ruim sem mobilidade. If moves 20+ ft and hits, adds 2d8 damage. Disadvantage when immobilized."},

    "boros": {"cost": 2, "cr_offense": 0.5, "cr_defense": 0.4, "dpr_bonus": 1.5, "hp_multiplier": 1.00,
              "mechanism": "Team Attack + Tactics",
              "notes": "Sinergia em grupo; vantagem tática. Adds proficiency to initiative. Extra 1d6 damage if ally within 5ft of target. Bonus Action ability."},

    "simic": {"cost": 2, "cr_offense": 0.4, "cr_defense": 0.6, "dpr_bonus": 0.5, "hp_multiplier": 1.10,
              "mechanism": "Adaptive + Resistances",
              "notes": "Adaptabilidade -> aumenta defesa e utilidade. At start of turn, choose 1 damage resistance (resets each turn). HP multiplier reflects hardiness."},

    # Mono-color traits
    "white": {"cost": 1, "cr_offense": 0.1, "cr_defense": 0.4, "dpr_bonus": 0.0, "hp_multiplier": 1.00,
              "mechanism": "Aura/Heal",
              "notes": "Suporte/cura passiva; leve aumento defensivo via temp HP allies. Advantage vs frightened."},

    "blue":  {"cost": 1, "cr_offense": 0.2, "cr_defense": 0.2, "dpr_bonus": 0.5, "hp_multiplier": 1.00,
              "mechanism": "Spell-like",
              "notes": "Cantrip ofensivo/utilitário; pequena pressão mágica. Arcana proficiency advantage."},

    "black": {"cost": 1, "cr_offense": 0.3, "cr_defense": 0.3, "dpr_bonus": 0.0, "hp_multiplier": 1.00,
              "mechanism": "Drain/Heal",
              "notes": "Dreno leve via kills; resilência contra charme e morte."},

    "red":   {"cost": 1, "cr_offense": 0.5, "cr_defense": 0.0, "dpr_bonus": 2.0, "hp_multiplier": 1.00,
              "mechanism": "Bonus Attack",
              "notes": "Ataque bônus com desvantagem aumenta DPR; vantagem em iniciativa para burst."},

    "green": {"cost": 1, "cr_offense": 0.0, "cr_defense": 0.5, "dpr_bonus": 0.0, "hp_multiplier": 1.05,
              "mechanism": "Regeneration",
              "notes": "Regeneração passiva abaixo de half HP; durabilidade extra em fights longas."},

    # Three-, four-, five-color and colorless traits
    "bant": {"cost": 3, "cr_offense": 0.3, "cr_defense": 0.9, "dpr_bonus": 0.5, "hp_multiplier": 1.10,
          "mechanism": "Reaction Resist", "notes": "Multicolor/colorless generic trait."},

    "esper": {"cost": 3, "cr_offense": 0.4, "cr_defense": 0.7, "dpr_bonus": 0.5, "hp_multiplier": 1.00,
           "mechanism": "Counterspell", "notes": "Multicolor/colorless generic trait."},

    "grixis": {"cost": 3, "cr_offense": 0.9, "cr_defense": 0.2, "dpr_bonus": 3.0, "hp_multiplier": 1.00,
            "mechanism": "Bonus Attack", "notes": "Multicolor/colorless generic trait."},

    "jund": {"cost": 3, "cr_offense": 0.8, "cr_defense": 0.4, "dpr_bonus": 3.5, "hp_multiplier": 1.00,
          "mechanism": "Extra Damage + Drain", "notes": "Multicolor/colorless generic trait."},

    "naya": {"cost": 3, "cr_offense": 0.7, "cr_defense": 0.5, "dpr_bonus": 2.0, "hp_multiplier": 1.05,
          "mechanism": "Charge + Aura", "notes": "Multicolor/colorless generic trait."},

    "abzan": {"cost": 3, "cr_offense": 0.3, "cr_defense": 1.0, "dpr_bonus": 0.5, "hp_multiplier": 1.20,
           "mechanism": "Undying + Aura", "notes": "Multicolor/colorless generic trait."},

    "jeskai": {"cost": 3, "cr_offense": 0.8, "cr_defense": 0.3, "dpr_bonus": 3.0, "hp_multiplier": 1.00,
            "mechanism": "Extra Attack", "notes": "Multicolor/colorless generic trait."},

    "sultai": {"cost": 3, "cr_offense": 0.5, "cr_defense": 0.8, "dpr_bonus": 1.0, "hp_multiplier": 1.10,
            "mechanism": "Resist + Drain", "notes": "Multicolor/colorless generic trait."},

    "mardu": {"cost": 3, "cr_offense": 0.8, "cr_defense": 0.3, "dpr_bonus": 3.0, "hp_multiplier": 1.00,
           "mechanism": "Pack Tactics", "notes": "Multicolor/colorless generic trait."},

    "temur": {"cost": 3, "cr_offense": 0.7, "cr_defense": 0.4, "dpr_bonus": 3.0, "hp_multiplier": 1.00,
           "mechanism": "Elemental Burst", "notes": "Multicolor/colorless generic trait."},

    "fourcolor": {"cost": 3, "cr_offense": 0.4, "cr_defense": 0.7, "dpr_bonus": 0.5, "hp_multiplier": 1.05,
               "mechanism": "Adaptive Resist", "notes": "Multicolor/colorless generic trait."},

    "fivecolor": {"cost": 3, "cr_offense": 0.5, "cr_defense": 0.8, "dpr_bonus": 1.0, "hp_multiplier": 1.05,
               "mechanism": "Magic Resist + Reroll", "notes": "Multicolor/colorless generic trait."},

    "colorless": {"cost": 1, "cr_offense": 0.1, "cr_defense": 0.3, "dpr_bonus": 0.0, "hp_multiplier": 1.00,
               "mechanism": "Immunity", "notes": "Multicolor/colorless generic trait."},
}


# ==========================================================
# KEYWORDS (D&D 5e mechanics for statblock display)
# ==========================================================
# MTG keywords converted to authentic D&D 5e mechanics
# Keys name the keywords the engine recognises and prices (KEYWORD_BALANCE). The block texts are no longer
# published: every keyword borrows a real SRD / Tome of Beasts block from mechanic_variants.VARIANTS.
KEYWORDS = {

    # Core MTG → D&D 5e conversions
    "Flying": "<property-block><h4>Flight.</h4><p>The creature has a flying speed equal to its walking speed. Creatures on the ground have disadvantage on melee attack rolls against this creature.</p></property-block>",

    "Haste": "<property-block><h4>Pent-Up Energy.</h4><p>The creature gains a +2 bonus to initiative rolls. On its first turn of combat, it can use its bonus action to take the Attack action.</p></property-block>",

    "Vigilance": "<property-block><h4>Combat Readiness.</h4><p>When this creature makes a melee attack, it doesn't provoke opportunity attacks from the target and its defensive reaction isn't expended.</p></property-block>",

    "Trample": "<property-block><h4>Trampling Charge.</h4><p>When the creature moves through a hostile creature's space and succeeds on a melee attack roll, it can move through that creature's space as if the space were difficult terrain. If the creature ends its movement in an occupied space, that creature is knocked prone.</p></property-block>",

    "Lifelink": "<property-block><h4>Life Drain.</h4><p>Whenever this creature deals damage to a creature, the creature that dealt the damage regains hit points equal to half the damage dealt (minimum 1).</p></property-block>",

    "Deathtouch": "<property-block><h4>Necrotic Aura.</h4><p>Any creature hit by this creature's attack must succeed on a Constitution saving throw (DC = 8 + the creature's proficiency bonus + its Strength or Dexterity modifier) or take an additional 1d6 necrotic damage and be vulnerable to necrotic damage until the end of its next turn.</p></property-block>",

    "Hexproof": "<property-block><h4>Magic Resistance.</h4><p>The creature has advantage on saving throws against spells and magical effects. Spells and magical effects cannot target this creature unless it allows it (it can allow beneficial effects).</p></property-block>",

    "Indestructible": "<property-block><h4>Undying.</h4><p>The creature has resistance to all damage. When reduced to 0 hit points, it can make a Constitution saving throw (DC 10 + damage taken) to instead drop to 1 hit point instead.</p></property-block>",

    "Reach": "<property-block><h4>Long Reach.</h4><p>This creature's melee attacks have a reach of 10 feet, instead of 5 feet.</p></property-block>",

    "Menace": "<property-block><h4>Menacing Presence.</h4><p>A creature must have advantage on attack rolls to hit this creature, unless at least two other creatures are within 5 feet of this creature. This creature also has advantage on attack rolls against creatures it's flanking.</p></property-block>",

    "First Strike": "<property-block><h4>Reactive Strike.</h4><p>The creature has a +3 bonus to initiative. During the first round of combat, this creature can take an additional reaction.</p></property-block>",

    "Double Strike": "<property-block><h4>Rapid Strike.</h4><p>When the creature takes the Attack action on its turn, it can make one additional attack using the same action.</p></property-block>",

    "Flash": "<property-block><h4>Sudden Appearance.</h4><p>This creature can use its reaction when initiative is rolled to enter combat immediately, taking its turn before creatures with lower initiative.</p></property-block>",

    "Defender": "<property-block><h4>Guardian's Stance.</h4><p>This creature cannot take the Attack action on its turn. Instead, it can make a melee attack with disadvantage as a reaction when a hostile creature enters its reach.</p></property-block>",

    # Set-specific mechanics (D&D 5e aligned)
    "Forecast": "<property-block><h4>Predictive Analysis.</h4><p>At the start of each of its turns, this creature can use its bonus action to prepare a tactical response. Until the start of its next turn, the creature gains advantage on initiative or adding +2 to its next attack roll.</p></property-block>",

    "Radiance": "<property-block><h4>Radiating Effect.</h4><p>When this creature uses an ability that affects a target, up to three other creatures of the same creature type within 30 feet must make a Wisdom saving throw (same DC) or be affected by half the effect (rounded down).</p></property-block>",

    "Transmute": "<property-block><h4>Adaptive Tactics.</h4><p>As an action, this creature can swap one of its ability scores (minimum 3, maximum 18) for another prepared ability within 24 hours of preparation (equivalent to a long rest). It can use this trait only once per long rest.</p></property-block>",

    "Dredge": "<property-block><h4>Resurrection Recovery.</h4><p>When this creature is reduced to 0 hit points, it can make a Constitution saving throw (DC 10 + damage taken). On a success, it regains 1d6 hit points instead and must complete a long rest before using this trait again.</p></property-block>",

    "Bloodthirst": "<property-block><h4>Battle Fury.</h4><p>When this creature enters combat and an enemy has already taken damage this turn, this creature gains +2 to its attack rolls and deals an extra 1d6 damage with weapon attacks until the end of its next turn.</p></property-block>",

    "Replicate": "<property-block><h4>Mirrored Action.</h4><p>When this creature uses an ability that affects one target, it can pay an additional cost (expending a use of another ability) to target up to two additional creatures within 30 feet with the same effect.</p></property-block>",

    "Haunt": "<property-block><h4>Lingering Spirit.</h4><p>When this creature would be reduced to 0 hit points by a creature it can see, it can instead become invisible and intangible until the end of its next turn, moving up to half its speed. The triggering creature must make a Wisdom saving throw (DC = 8 + Proficiency + Charisma mod) or be frightened until the end of its next turn.</p></property-block>",

    "Hellbent": "<property-block><h4>Desperate Power.</h4><p>When this creature has no bonus actions remaining on its turn, it gains +1 to its attack rolls and damage rolls until the end of its turn.</p></property-block>",

    "Convoke": "<property-block><h4>Communal Power.</h4><p>This creature's allies within 10 feet can use their reaction to grant this creature advantage on an ability check or attack roll it's making. A creature can use this reaction only once per turn.</p></property-block>",

    "Graft": "<property-block><h4>Adaptive Growth.</h4><p>This creature enters with 2 growth counters. When another allied creature enters the battlefield within 5 feet, this creature can move one growth counter to that creature, increasing its attack and damage rolls by +1 until the counter is removed.</p></property-block>",

    "Detain": "<property-block><h4>Binding Hold.</h4><p>As an action, this creature can target one creature it can see within 30 feet. The target must make a Strength saving throw (DC = 8 + Proficiency + Strength mod). On a failure, the target is restrained until the start of this creature's next turn. If the target is restrained at the start of its turn, it can repeat the save.</p></property-block>",

    "Battalion": "<property-block><h4>Coordinated Strike.</h4><p>When this creature attacks with at least two other allies within 5 feet of the target, this creature has advantage on the attack roll and deals an extra 1d6 damage on a hit.</p></property-block>",

    "Cipher": "<property-block><h4>Spell Cipher.</h4><p>When this creature deals melee damage to a creature, it can trigger one prepared spell-like ability (recharge 5–6). The ability is cast on the target without expending a spell slot.</p></property-block>",

    "Scavenge": "<property-block><h4>Carrion Recovery.</h4><p>As an action, this creature can gain temporary hit points equal to 1d6 + its Constitution modifier if a creature has died within 10 feet of it since its last turn. It can gain temporary hit points this way only once per day.</p></property-block>",

    "Bloodrush": "<property-block><h4>Frenzied Strike.</h4><p>As a reaction when a nearby creature attacks, this creature can make a melee attack roll with advantage against that creature. If the attack hits, the attacking creature has disadvantage on its attack roll.</p></property-block>",

    "Overload": "<property-block><h4>Cascade Effect.</h4><p>When this creature uses an ability that targets one creature, it can pay double the resource cost to target all creatures in a 20-foot radius instead. Affected creatures make a Dexterity saving throw (same DC) and take half damage on a success.</p></property-block>",

    "Extort": "<property-block><h4>Profane Drain.</h4><p>Whenever this creature deals damage with an ability, each creature within 10 feet of it must make a Wisdom saving throw (DC = 8 + Proficiency + Charisma mod) or take 1d4 psychic damage. This creature regains hit points equal to the total damage dealt.</p></property-block>",

    "Unleash": "<property-block><h4>Primal Fury.</h4><p>This creature can enter with a fury counter. While it has this counter, this creature cannot use reactions and its movement speed is increased by 10 feet, and it has advantage on Strength checks and saving throws. The counter persists until the end of combat.</p></property-block>",

    "Populate": "<property-block><h4>Conjured Ally.</h4><p>As a bonus action, this creature can create a duplicate of itself with half its hit points (rounded down) within 5 feet of it. The duplicate acts immediately after this creature in initiative and obeys this creature's mental commands. The duplicate lasts until the end of the encounter.</p></property-block>",

    "Evolve": "<property-block><h4>Adaptive Evolution.</h4><p>Whenever an allied creature with higher hit points than this creature enters within 10 feet of it, this creature gains a growth counter. When this creature gains 3 growth counters, it regains 1d8 hit points and loses all counters.</p></property-block>",

    "Addendum": "<property-block><h4>Tactical Amendment.</h4><p>If this creature uses an ability during its main action phase (before declaring an action), it gains advantage on the next ability check or save it makes before the end of its turn.</p></property-block>",

    "Mentor": "<property-block><h4>Tactical Guidance.</h4><p>When this creature hits with a melee attack, one allied creature within 5 feet gains a +2 bonus to its next attack roll before the end of this creature's next turn.</p></property-block>",

    "Surveil": "<property-block><h4>Tactical Assessment.</h4><p>As a bonus action, this creature can look at the next 3 creatures to act in initiative order within 60 feet. You can rearrange the order in which they will act (this affects initiative for this encounter only).</p></property-block>",

    "Undergrowth": "<property-block><h4>Graveyard Empowerment.</h4><p>For each allied dead or unconscious creature within 30 feet, this creature gains +1 to its attack rolls and damage rolls (maximum +5). When an unconscious creature regains consciousness, this bonus decreases by 1.</p></property-block>",

    "Riot": "<property-block><h4>Frenzied Entry.</h4><p>When this creature enters combat, it can choose one: gain a +2 bonus to attack rolls until the end of its next turn, or gain an additional reaction until the end of its next turn.</p></property-block>",

    "Jump-start": "<property-block><h4>Resurrection.</h4><p>When this creature would be reduced to 0 hit points, it can use its reaction to regain 1d8 + Constitution modifier hit points instead. It must complete a short rest before using this trait again.</p></property-block>",

    "Afterlife": "<property-block><h4>Spectral Echo.</h4><p>When this creature is reduced to 0 hit points, 1d4 spectral servants (1 HP, flying) appear in unoccupied spaces within 5 feet of it. They act immediately after this creature in initiative and obey its commands.</p></property-block>",

    "Spectacle": "<property-block><h4>Crowd Momentum.</h4><p>You can use this creature's ability for half the normal cost if an enemy within 30 feet has taken damage since the start of this creature's last turn.</p></property-block>",

    "Adapt": "<property-block><h4>Reactive Adaptation.</h4><p>As a bonus action on its turn, this creature can gain a mutations counter. When this creature gains 3 mutations counters, it gains advantage on all attack rolls and saving throws until the end of its next turn, then loses all counters.</p></property-block>",

    "Ward": "<property-block><h4>Warded.</h4><p>When a creature targets this creature with a spell or effect, the creature must succeed on a Wisdom saving throw (DC based on CR) or the spell or effect fails.</p></property-block>",

    "Prowess": "<property-block><h4>Spell Surge.</h4><p>Whenever a creature within 30 feet casts a spell, this creature gains a +1 bonus to its next attack roll and damage roll before the end of its next turn.</p></property-block>",

    "Regenerate": "<property-block><h4>Regeneration.</h4><p>The creature regains 5 hit points at the start of its turn. If it takes fire or acid damage, this trait doesn't function at the start of its next turn.</p></property-block>",

    "Protection": "<property-block><h4>Protective Ward.</h4><p>The creature has advantage on saving throws against effects from one creature type or damage type of its choice, chosen at the end of a long rest.</p></property-block>",

    "Fear": "<property-block><h4>Dread Presence.</h4><p>Creatures that are not undead or constructs have disadvantage on attack rolls against this creature unless they succeed on a Wisdom saving throw (DC based on CR) at the start of the fight.</p></property-block>",

    "Infect": "<property-block><h4>Withering Strike.</h4><p>Hits from this creature's attacks reduce the target's hit point maximum by an amount equal to half the damage dealt. The reduction lasts until the target finishes a long rest.</p></property-block>",

    "Toxic": "<property-block><h4>Toxic Strike.</h4><p>When this creature hits with an attack, the target takes extra poison damage equal to its proficiency bonus.</p></property-block>",

    "Bushido": "<property-block><h4>Honor Bound.</h4><p>When this creature blocks or is blocked, or when it is the target of an attack, it gains a +1 bonus to AC and to attack rolls until the end of the turn.</p></property-block>",
}

# ==========================================================
# NUMERIC BALANCE: per-keyword
# ==========================================================
#   KEY: {
#       "cost": int,             # trait complexity cost; respects TRAIT_BUDGETS
#       "cr_offense": float,     # approximate CR adjustment, offensive side
#       "cr_defense": float,     # approximate CR adjustment, defensive side
#       "dpr_bonus": float,      # approximate extra damage per round
#       "hp_delta": int,         # flat HP increase
#       "save_dc_delta": int,    # added to the CR's save DC (capped by the converter)
#       "mechanism": str,        # 5e mechanism (Reaction, Resistances, ...)
#       "notes": str
#   }

KEYWORD_BALANCE = {

    # Core - D&D 5e aligned with costs
    "Flying":        {"cost": 1, "cr_offense": 0.10, "cr_defense": 0.25, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Movement",
                      "notes": "Mobilidade defensiva; dificulta ataques corpo-a-corpo sem voo. Use Fly Speed = Walk Speed."},

    "Haste":         {"cost": 2, "cr_offense": 0.75, "cr_defense": -0.10, "dpr_bonus": 4.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Legendary Action",
                      "notes": "Ação adicional na primeira rodada ou por turn (limited). Usar como Legendary Action (costs 1 action) se CR >= 5."},

    "Vigilance":     {"cost": 1, "cr_offense": 0.10, "cr_defense": 0.25, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Reaction",
                      "notes": "Mantém reação e reduz vulnerabilidade ao atacar. Implementar como 'can use reaction and still attack'."},

    "Trample":       {"cost": 2, "cr_offense": 0.50, "cr_defense": 0.0, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Melee Action",
                      "notes": "Transfere dano excessivo contra múltiplos inimigos: aumenta DPR contra grupos. DC DEX save ou é derrubado."},

    "Lifelink":      {"cost": 2, "cr_offense": 0.10, "cr_defense": 0.75, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Regeneration",
                      "notes": "Regeneração via dano cauado; aumenta durabilidade. Heal = 50% damage dealt. Add +10 HP to reflect average healing per turn."},

    "Deathtouch":    {"cost": 3, "cr_offense": 2.00, "cr_defense": 0.0, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 2,
                      "mechanism": "Save Throw (CON)",
                      "notes": "Alvo ferido deve fazer save ou toma dano duplicado. DC = 8 + Proficiency + DEX/STR mod. Major offense boost!"},

    "Hexproof":      {"cost": 3, "cr_offense": 0.0, "cr_defense": 1.50, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Resistances+Evasion",
                      "notes": "Proteção contra direcionamento mágico: immunity to spells/effects unless choose. Forte aumento defensivo."},

    "Indestructible": {"cost": 4, "cr_offense": 0.0, "cr_defense": 3.00, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                       "mechanism": "Regeneration+Immunity",
                       "notes": "Não pode ser reduzido abaixo de 1 HP por dano + immunity to non-magical B/P/S. Impacto MUITO alto na resistência."},

    "Reach":         {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.0, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Melee",
                      "notes": "Aumenta alcance de ataque (10 ft vs 5 ft padrão). Facilita controlar espaço."},

    "Menace":        {"cost": 2, "cr_offense": 0.40, "cr_defense": 0.35, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Movement Restriction",
                      "notes": "Dificulta bloquear sem múltiplos atacantes: apply disadvantage to escapes/grapples unless enemy has 2+ allies adjacent."},

    "First Strike":  {"cost": 2, "cr_offense": 0.50, "cr_defense": 0.0, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Initiative/Action Order",
                      "notes": "Ataca antes em primeiro round: vantagem em matar alvos frágeis. +2 to Initiative for first round only."},

    "Double Strike": {"cost": 3, "cr_offense": 1.50, "cr_defense": 0.0, "dpr_bonus": 6.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Legendary Action",
                      "notes": "Ataque adicional em cada rodada; grande aumento de DPR. Use como Extra Action (costs 2 Legendary Actions if applicable)."},

    # Set-specific / blocks - D&D 5e aligned with costs
    "Forecast":      {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.10, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Reaction",
                      "notes": "Pequeno efeito ativado no início do turno; utilitário contínuo. Use como recharge ability (recharge 5-6 per turn)."},

    "Radiance":      {"cost": 3, "cr_offense": 1.00, "cr_defense": 0.0, "dpr_bonus": 3.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Area Effect (Aura)",
                      "notes": "Efeito que se espalha — transforma alvo único em múltiplos alvos (perto com cores compatíveis). Usar como Aura (15-30ft)."},

    "Transmute":     {"cost": 1, "cr_offense": 0.20, "cr_defense": 0.10, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Bonus Action",
                      "notes": "Troca de efeitos (utility); pouco impacto direto no CR. Use como Long Rest recharge ability."},

    "Dredge":        {"cost": 2, "cr_offense": 0.10, "cr_defense": 1.00, "dpr_bonus": 0.5, "hp_delta": 10, "save_dc_delta": 0,
                      "mechanism": "Regeneration+Recharge",
                      "notes": "Recursão de habilidades: aumenta resiliência. Add HP pool and recharge ability from graveyard once per Long Rest."},

    "Bloodthirst":   {"cost": 2, "cr_offense": 0.50, "cr_defense": 0.0, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Conditional Bonus",
                      "notes": "Entra com bônus se oponente foi ferido — situacional. +2 to attack rolls and +1d6 damage if enemy took damage this turn."},

    "Replicate":     {"cost": 3, "cr_offense": 1.00, "cr_defense": 0.0, "dpr_bonus": 3.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Area Effect + Recharge",
                      "notes": "Copiar um efeito aumenta DPR efetivo; cada cópia custa ação. Use como recharge spell-like ability."},

    "Haunt":         {"cost": 2, "cr_offense": 0.60, "cr_defense": 0.40, "dpr_bonus": 1.5, "hp_delta": 0, "save_dc_delta": 1,
                      "mechanism": "Delayed Triggered Ability",
                      "notes": "Efeito retardado/recorrente — aumenta ofensa e resistência. Implementar como 'if haunted creature dies, trigger effect'."},

    "Hellbent":      {"cost": 2, "cr_offense": 0.50, "cr_defense": -0.25, "dpr_bonus": 1.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Conditional Bonus",
                      "notes": "Bonus forte com estômago vazio (condicional). +1 to attack rolls and +1d6 damage while no unused abilities remain."},

    "Convoke":       {"cost": 1, "cr_offense": 0.30, "cr_defense": 0.10, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Team Action",
                      "notes": "Habilidade de reduzir custos com aliados — utilitária. Allied creatures can expend minor resource to reduce cost."},

    "Graft":         {"cost": 1, "cr_offense": 0.40, "cr_defense": 0.40, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Buff/Buff Transfer",
                      "notes": "Contadores que podem ser redistribuídos; aumenta durabilidade e sinergia. Gain +1/+1 counter on entry; can move to allies."},

    "Detain":        {"cost": 2, "cr_offense": 1.00, "cr_defense": 0.50, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 2,
                      "mechanism": "Save Throw (WIS) + Restrained",
                      "notes": "Bloqueio de permanentes: forte controle. Target cannot use activated abilities, attack or block until next turn. Save allowed (DC per CR)."},

    "Battalion":     {"cost": 2, "cr_offense": 0.60, "cr_defense": 0.10, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Team Attack",
                      "notes": "Dispara com ataque em grupo (3+ atacantes) — sinergia. +2d6 damage if attacking with 2+ ally creatures."},

    "Cipher":        {"cost": 3, "cr_offense": 1.50, "cr_defense": 0.0, "dpr_bonus": 5.0, "hp_delta": 0, "save_dc_delta": 1,
                      "mechanism": "Spell-like + Recharge",
                      "notes": "Repetição de feitiços ao causar dano — potencial ofensivo elevado. When hit, can cast encoded spell once (recharge per day)."},

    "Scavenge":      {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.60, "dpr_bonus": 0.5, "hp_delta": 5, "save_dc_delta": 0,
                      "mechanism": "Bonus Action+Buff",
                      "notes": "Exilar do cemitério para buff; tanto utilitário quanto defensivo. As action, exile 1 spent ability to gain +2 AC until end of turn."},

    "Bloodrush":     {"cost": 1, "cr_offense": 0.45, "cr_defense": -0.10, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Reaction + Buff",
                      "notes": "Discard-to-buff; bom para combos. As reaction, give nearby ally +2 to attack and +1d6 damage until end of turn."},

    "Overload":      {"cost": 3, "cr_offense": 1.50, "cr_defense": -0.25, "dpr_bonus": 4.0, "hp_delta": 0, "save_dc_delta": 1,
                      "mechanism": "Area Effect (AoE Save)",
                      "notes": "Transforma alvo em AoE; muito poderoso em multi-alvo. Cast as AoE at +cost; all targets in 20ft radius make save or take half damage."},

    "Extort":        {"cost": 1, "cr_offense": 0.20, "cr_defense": 0.20, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Life Drain (Reaction)",
                      "notes": "Pequeno drain ao conjurar; acumula com múltiplos casts. When creature casts spell, drain 1d4 HP from neaby enemy and gain it."},

    "Unleash":       {"cost": 1, "cr_offense": 0.50, "cr_defense": -0.50, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Conditional Buff",
                      "notes": "+1/+1 ao entrar; não pode bloquear se tem marcador — trade-off ofensa/defesa. Gain +1 damage; cannot be targeted by protective effects."},

    "Populate":      {"cost": 2, "cr_offense": 0.50, "cr_defense": 0.40, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Summon + Team",
                      "notes": "Cria tokens — aumenta presença em campo. As bonus action, create 1 token copy of an ally creature (CR must allow)."},

    "Evolve":        {"cost": 1, "cr_offense": 0.45, "cr_defense": 0.45, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Scaling (Buff)",
                      "notes": "Escala com entrada de criiaturas maiores; bom em jogos longos. Whenever powerful ally enters, gain +1/+1 counter (max 3)."},

    "Addendum":      {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.10, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Conditional Bonus",
                      "notes": "Bônus se usado na main phase; pequena vantagem estratégica. If used before end of main phase, gain +2 to next attack."},

    "Mentor":        {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.10, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Team Buff",
                      "notes": "Coloca +1/+1 em aliados menores; melhora ataques. When attacking, give weaker ally +1 to attack rolls until end of turn."},

    "Surveil":       {"cost": 1, "cr_offense": 0.15, "cr_defense": 0.10, "dpr_bonus": 0.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Bonus Action (Utility)",
                      "notes": "Manipulação de topo de deck/efeitos futuros — utilitário. As bonus action, look at next 3 ability/actions and choose order."},

    "Undergrowth":   {"cost": 2, "cr_offense": 0.50, "cr_defense": 0.50, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Scaling (Dynamic)",
                      "notes": "Escala fortemente com número de cards de criatura no cemitério; escalável. Gain +1 to damage rolls per 3 spent abilities."},

    "Riot":          {"cost": 1, "cr_offense": 0.50, "cr_defense": 0.10, "dpr_bonus": 2.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Choice Buff",
                      "notes": "Escolha entre +1/+1 ou haste — útil e simples. On entry, choose: +1 damage rolls OR take additional action this turn."},

    "Jump-start":    {"cost": 1, "cr_offense": 0.40, "cr_defense": 0.0, "dpr_bonus": 1.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Recharge (Graveyard)",
                      "notes": "Permite reusar feitiços do cemitério com custo; aumenta DPR em jogadas longas. Can reuse spent ability from graveyard (recharge per day)."},

    "Afterlife":     {"cost": 2, "cr_offense": 0.35, "cr_defense": 0.60, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Summon (On Death)",
                      "notes": "Spawn de tokens ao morrer — acrescenta resistência. When reduced to 0 HP, create 2d4 familiar spirit tokens (1 HP, flying)."},

    "Spectacle":     {"cost": 1, "cr_offense": 0.40, "cr_defense": 0.0, "dpr_bonus": 1.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Conditional Discount",
                      "notes": "Custo alternativo se oponente perdeu vida — situacionalmente poderoso. If enemy took damage this turn, ability costs 50% less."},

    "Adapt":         {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.25, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Bonus Action (Buff)",
                      "notes": "Pagamento por counters; pequeno buff por recurso. As bonus action, gain +1/+1 counter (once, then can't repeat)."},

    "Ward": {"cost": 1, "cr_offense": 0.2, "cr_defense": 0.4, "dpr_bonus": 0, "hp_delta": 0, "save_dc_delta": 0,
          "mechanism": "Reaction (Counter)", "notes": "Generic mapping of a common MTG keyword."},

    "Prowess": {"cost": 1, "cr_offense": 0.3, "cr_defense": 0.1, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
             "mechanism": "Trigger (Buff)", "notes": "Generic mapping of a common MTG keyword."},

    "Regenerate": {"cost": 1, "cr_offense": 0.1, "cr_defense": 0.5, "dpr_bonus": 0, "hp_delta": 0, "save_dc_delta": 0,
                "mechanism": "Regeneration", "notes": "Generic mapping of a common MTG keyword."},

    "Protection": {"cost": 1, "cr_offense": 0.1, "cr_defense": 0.3, "dpr_bonus": 0, "hp_delta": 0, "save_dc_delta": 0,
                "mechanism": "Advantage", "notes": "Generic mapping of a common MTG keyword."},

    "Fear": {"cost": 1, "cr_offense": 0.1, "cr_defense": 0.3, "dpr_bonus": 0, "hp_delta": 0, "save_dc_delta": 0,
          "mechanism": "Fear Aura", "notes": "Generic mapping of a common MTG keyword."},

    "Infect": {"cost": 1, "cr_offense": 0.4, "cr_defense": 0.0, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
            "mechanism": "Max HP Reduction", "notes": "Generic mapping of a common MTG keyword."},

    "Toxic": {"cost": 1, "cr_offense": 0.2, "cr_defense": 0.0, "dpr_bonus": 1.5, "hp_delta": 0, "save_dc_delta": 0,
           "mechanism": "Extra Damage", "notes": "Generic mapping of a common MTG keyword."},

    "Bushido": {"cost": 1, "cr_offense": 0.15, "cr_defense": 0.25, "dpr_bonus": 0.5, "hp_delta": 0, "save_dc_delta": 0,
             "mechanism": "Reaction (Buff)", "notes": "Generic mapping of a common MTG keyword."},

    "Flash":         {"cost": 1, "cr_offense": 0.25, "cr_defense": 0.15, "dpr_bonus": 1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Movement (Initiative)",
                      "notes": "Capacidade de entrar fora de hora; vantagem tática pequena. Can cast/enter as reaction; +1 Initiative bonus."},

    "Defender":      {"cost": 0.5, "cr_offense": -0.50, "cr_defense": 0.25, "dpr_bonus": -1.0, "hp_delta": 0, "save_dc_delta": 0,
                      "mechanism": "Limiting (Can't Attack)",
                      "notes": "Não pode atacar normalmente; papel de tanque/segurador. Cannot use melee attacks; immune to forced movement."},

}

# ==========================================================
# RARITY MULTIPLIERS
# ==========================================================

# ==========================================================
# TRAIT COST BUDGETS (CR-based complexity limits)
# ==========================================================
# Maximum trait complexity points a creature may carry, by CR.
# Higher CR = more complex traits allowed. This prevents CR 1 goblins from having 5 traits.
# Traits applied should have their costs summed and not exceed the budget for the CR.
#
# "cost" field in KEYWORD_BALANCE and COLOR_TRAIT_BALANCE defines how many points a trait uses.
# Reduced/lite versions: (Lite) suffix, cost = ceil(full_cost / 2)
#
TRAIT_BUDGETS = {
    # CR 0: at most 1 point — one mono-color trait or nothing (CR 0 = weakest)
    0:  1,
    # CR 1: 2 points — one guild trait (cost 2) or one keyword + mono-color (1+1)
    1:  2,
    # CR 2-3: 3 points — starting to gain complexity
    2:  3,
    3:  3,
    # CR 4-5: 4 points — one guild trait + a simple keyword
    4:  4,
    5:  4,
    # CR 6-8: 5-6 points — meaningful multi-trait combinations
    6:  5,
    7:  5,
    8:  6,
    # CR 9-12: 6-8 points — multiple potent traits
    9:  6,
    10: 7,
    11: 7,
    12: 8,
    # CR 13+: 8-16 points — legendary complexity
    13: 8,
    14: 9,
    15: 9,
    16: 10,
    17: 10,
    18: 11,
    19: 11,
    20: 12,
    21: 12,
    22: 13,
    23: 13,
    24: 14,
    25: 14,
    26: 15,
    27: 15,
    28: 16,
    29: 16,
    30: 16,
}

def get_trait_budget(cr: float) -> int:
    """Return max trait complexity points allowed for a given CR."""
    cr_int = int(cr)
    if cr_int in TRAIT_BUDGETS:
        return TRAIT_BUDGETS[cr_int]
    elif cr_int < 0:
        return TRAIT_BUDGETS[0]
    else:
        return TRAIT_BUDGETS[30]  # fallback for very high CRs


# ==========================================================
# MECHANICS: curated MTG rules-text -> 5e ability dictionary
# ==========================================================
# Oracle lines are matched against these MTG-language examples (MTG text vs MTG text; 5e prose
# shares no vocabulary with rules text). Entry: key -> (examples joined by " | ", spec).
#   spec None            -> skip: the mechanic has no 5e meaning (mana, lands, casting costs)
#   spec "Keyword"       -> an existing KEYWORDS block (cost from KEYWORD_BALANCE)
#   spec (title, body, field, cost) -> a new block. Placeholders are filled from the card's CR row:
#       {dmg} one-shot burst (HP/6)  {dmgs} small rider (HP/12)  {big} finisher (HP/3)
#       {heal} (HP/8)  {atk} attack bonus. "DC 13" is rewritten to the card's own DC like any block.
# ponytail: costs follow KEYWORD_BALANCE (1 minor, 2 solid, 3 strong); 0 = a drawback.
MECHANICS = {
    # --- offence
    "etb_damage": ("when this creature enters, it deals N damage to any target | when this creature enters, it deals N damage to target creature | this creature deals N damage to each opponent",
        ("Searing Burst (Recharge 5-6)", "One creature the creature can see within 60 feet must make a Dexterity saving throw (DC 13), taking {dmg} fire damage on a failed save, or half as much on a success.", "Actions", 2)),
    "tap_damage": ("{T}: this creature deals N damage to any target | {M}, {T}: this creature deals N damage to target creature | {M}: this creature deals N damage to any target",
        ("Bolt", "<i>Ranged Spell Attack:</i> +{atk} to hit, range 60 ft., one target. <i>Hit:</i> {dmgs} force damage.", "Actions", 2)),
    "area_damage": ("this creature deals N damage to each creature and each player | this creature deals N damage to each other creature | this deals N damage to each creature your opponents control",
        ("Shockwave (Recharge 6)", "Each creature other than the creature within 15 feet must make a Dexterity saving throw (DC 13), taking {dmg} thunder damage on a failed save, or half as much on a success.", "Actions", 3)),
    "dies_damage": ("when this creature dies, it deals N damage to any target | when this creature dies, it deals damage to each creature | when this creature dies, it deals N damage to each opponent",
        ("Death Burst", "When the creature dies, each creature within 10 feet of it must make a Dexterity saving throw (DC 13), taking {dmgs} fire damage on a failed save, or half as much on a success.", "Traits", 2)),
    "drain": ("each opponent loses N life and you gain that much life | when this creature enters, each opponent loses N life and you gain N life | target player loses N life and you gain N life | target opponent loses N life",
        ("Life Siphon", "One creature within 30 feet must succeed on a Constitution saving throw (DC 13) or take {dmgs} necrotic damage; the creature regains hit points equal to the damage dealt.", "Actions", 2)),
    "shrink": ("target creature gets -N/-N until end of turn | target creature an opponent controls gets -N/-N | put a -N/-N counter on target creature",
        ("Withering Touch", "One creature within 30 feet must succeed on a Constitution saving throw (DC 13) or take {dmgs} necrotic damage and have disadvantage on attack rolls until the end of its next turn.", "Actions", 2)),
    "fight": ("this creature fights target creature | target creature you control fights target creature | this creature deals damage equal to its power to target creature",
        ("Duel", "One creature within 5 feet. The creature and the target each make one melee attack against the other.", "Actions", 2)),
    "destroy": ("destroy target creature | destroy target nonblack creature | destroy target creature or planeswalker | destroy all creatures",
        ("Death Stroke (Recharge 6)", "One creature the creature can see within 30 feet must make a Constitution saving throw (DC 13), taking {big} necrotic damage on a failed save, or half as much on a success.", "Actions", 3)),
    "disenchant": ("destroy target artifact or enchantment | destroy target artifact | {M}, sacrifice this creature: destroy target enchantment",
        ("Dispel Magic", "The creature ends one spell of 3rd level or lower on a target within 30 feet, or destroys one nonmagical object there.", "Actions", 1)),
    "bounce": ("return target creature to its owner's hand | exile target creature | when this creature enters, exile target creature an opponent controls | exile target permanent | return target nonland permanent to its owner's hand",
        ("Banishing Gaze (Recharge 6)", "One creature within 30 feet must succeed on a Charisma saving throw (DC 13) or be banished to a harmless demiplane until the end of its next turn.", "Actions", 3)),
    "tap_target": ("tap target creature | {M}, {T}: tap target creature | when this creature enters, tap target creature an opponent controls | tap all creatures your opponents control",
        ("Restraining Grasp", "One creature within 30 feet must succeed on a Strength saving throw (DC 13) or be restrained until the end of its next turn.", "Actions", 2)),
    "freeze": ("target creature doesn't untap during its controller's next untap step | target creature doesn't untap during its controller's untap step | enchanted creature doesn't untap",
        ("Chilling Grip", "One creature the creature hits has its speed reduced to 0 until the end of its next turn.", "Traits", 1)),
    "cow": ("target creature can't block this turn | creatures target opponent controls can't block this turn | target creature can't attack or block | each opponent's creatures attack each combat if able",
        ("Cowing Presence", "One creature within 30 feet must succeed on a Wisdom saving throw (DC 13) or be frightened of the creature until the end of its next turn.", "Actions", 2)),
    "steal": ("gain control of target creature | gain control of target creature until end of turn | you control enchanted creature",
        ("Dominate (Recharge 6)", "One creature within 30 feet must succeed on a Wisdom saving throw (DC 13) or be charmed by the creature until the end of its next turn.", "Actions", 3)),
    "mill": ("target player mills N cards | {M}{M}: target player mills N cards | when this creature enters, mill three cards | each player mills N cards",
        ("Mind Fray", "One creature within 30 feet must succeed on an Intelligence saving throw (DC 13) or take {dmgs} psychic damage and be unable to take reactions until the start of its next turn.", "Actions", 2)),
    "discard": ("each opponent discards a card | target player discards a card | when this creature enters, target opponent discards a card",
        ("Disrupt", "One creature within 30 feet must succeed on a Wisdom saving throw (DC 13) or be unable to take bonus actions or reactions until the end of its next turn.", "Actions", 2)),
    "counterspell": ("counter target spell | counter target spell unless its controller pays {M} | counter target noncreature spell",
        ("Spellbreaker (Reaction)", "When a creature within 60 feet casts a spell, the creature forces it to make a Constitution saving throw (DC 13). On a failure, the spell fails.", "Actions", 3)),
    "poison": ("infect | toxic N | whenever this creature deals damage to a creature, it gets a poison counter | wither",
        ("Venomous Strike", "A creature hit by the creature's attack must succeed on a Constitution saving throw (DC 13) or take {dmgs} poison damage and be poisoned until the end of its next turn.", "Traits", 2)),
    "on_hit": ("whenever this creature deals combat damage to a player, that player discards a card | whenever this creature deals combat damage to a player, that player mills N cards | annihilator N | whenever this creature attacks, defending player sacrifices a creature",
        ("Crippling Strike", "When the creature hits with a melee attack, the target must succeed on a Constitution saving throw (DC 13) or be unable to take reactions until the start of its next turn.", "Traits", 2)),
    "sacrifice_self": ("{M}, sacrifice this creature: this creature deals N damage to any target | sacrifice this creature: it deals N damage to each creature | sacrifice this creature: draw a card | sacrifice this creature: create a token",
        ("Final Sacrifice", "As an action, the creature drops to 0 hit points. Each creature within 10 feet must make a Dexterity saving throw (DC 13), taking {dmg} force damage on a failed save, or half as much on a success.", "Actions", 2)),
    # --- defence
    "regenerate": ("{M}: regenerate this creature | regenerate this creature | {M}{M}: regenerate this creature",
        ("Regeneration", "The creature regains {heal} hit points at the start of its turn if it has at least 1 hit point.", "Traits", 2)),
    "prevent": ("{M}: prevent the next N damage that would be dealt to any target this turn | prevent all combat damage that would be dealt to this creature | prevent the next N damage that would be dealt to this creature this turn",
        ("Deflect Damage (Reaction)", "When the creature or an ally within 30 feet takes damage, the creature reduces the damage by {dmgs}.", "Actions", 1)),
    "protection": ("protection from black | protection from red | protection from white | {M}: target creature gains protection from the color of your choice until end of turn | protection from artifacts",
        ("Protective Ward", "The creature has resistance to damage from spells and advantage on saving throws against spells.", "Traits", 2)),
    "ward": ("ward {M} | ward-pay N life | ward-discard a card | whenever this creature becomes the target of a spell or ability an opponent controls, counter it unless that player pays {M}",
        ("Warding Backlash", "When a creature targets the creature with a spell or attack, that creature must succeed on a Wisdom saving throw (DC 13) or take {dmgs} psychic damage.", "Traits", 2)),
    "thorns": ("whenever this creature is dealt damage, it deals that much damage to target creature | whenever this creature is dealt damage, it deals N damage to each opponent | whenever a creature deals damage to this creature, destroy that creature",
        ("Retaliate", "When a creature hits the creature with a melee attack, it takes {dmgs} damage of the creature's choosing.", "Traits", 2)),
    "rise_again": ("when this creature dies, return it to the battlefield | return this card from your graveyard to the battlefield | persist | undying | unearth {M}",
        ("Rise Again", "Once per day, when reduced to 0 hit points, the creature instead returns to {heal} hit points at the start of its next turn.", "Traits", 2)),
    "raise_dead": ("return target creature card from your graveyard to the battlefield | return target creature card from your graveyard to your hand | return all creature cards from your graveyard to the battlefield",
        ("Spirit Recall", "Once per day, when an ally within 30 feet dies, it returns to 1 hit point at the start of its next turn.", "Actions", 3)),
    "dies_token": ("when this creature dies, create a N/N token | when this creature dies, create two N/N creature tokens | when this creature dies, each player creates a creature token",
        ("Lingering Spawn", "When reduced to 0 hit points, the creature leaves behind 1d4 minions (CR 0, appropriate to its kind) in nearby spaces. They act on its initiative.", "Traits", 2)),
    "dies_draw": ("when this creature dies, draw a card | when this creature dies, you may draw a card | when this creature dies, return a card from your graveyard to your hand",
        ("Legacy of Knowledge", "When the creature dies, one creature of its choice within 30 feet has advantage on its next ability check or attack roll.", "Traits", 1)),
    "dies_life": ("when this creature dies, you gain N life | when this creature dies, each creature you control gains N life | when this creature dies, target creature gets +N/+N",
        ("Parting Gift", "When the creature dies, each ally within 30 feet regains {heal} hit points.", "Traits", 1)),
    "blink": ("exile target creature you control, then return it to the battlefield | this creature phases out | return target creature you control to your hand | ninjutsu {M}",
        ("Phase Step", "As a bonus action, the creature teleports up to 30 feet to an unoccupied space it can see.", "Actions", 1)),
    "shapechange": ("you may have this creature enter as a copy of any creature on the battlefield | create a token that's a copy of target creature | this creature becomes a copy of target creature | changeling",
        ("Shapechanger", "As an action, the creature can polymorph into a creature it has seen of its own challenge rating or lower, or back into its true form.", "Actions", 2)),
    "indestructible": ("this creature can't be destroyed | this creature is indestructible | damage and effects that say destroy don't destroy this creature", "Indestructible"),
    "hexproof": ("this creature can't be the target of spells or abilities your opponents control | this creature can't be the target of spells or abilities | hexproof", "Hexproof"),
    # --- evasion and keyword-likes (existing KEYWORDS blocks)
    "menace": ("this creature can't be blocked except by two or more creatures | can't be blocked except by N or more creatures | this creature can't be blocked by only one creature", "Menace"),
    "lifelink": ("whenever this creature deals damage, you gain that much life | you gain life equal to the damage this creature deals | whenever this creature deals combat damage, you gain that much life", "Lifelink"),
    "deathtouch": ("any amount of damage this creature deals to a creature is enough to destroy it | whenever this creature deals damage to a creature, destroy that creature | destroy that creature at end of combat", "Deathtouch"),
    "first_strike": ("during your turn, this creature has first strike | this creature has first strike as long as it is attacking | whenever this creature attacks, it gains first strike until end of turn", "First Strike"),
    "double_strike": ("this creature deals combat damage twice | this creature deals both first-strike and regular combat damage", "Double Strike"),
    "trample": ("this creature can deal excess combat damage to the player | excess damage is dealt to the player or planeswalker this creature is attacking | this creature has trample as long as", "Trample"),
    "vigilance": ("attacking doesn't cause this creature to tap | this creature has vigilance as long as", "Vigilance"),
    "reach": ("this creature can block creatures with flying | this creature can block creatures with flying or reach", "Reach"),
    "haste": ("this creature can attack the turn it comes under your control | this creature has haste", "Haste"),
    "flying": ("this creature can't be blocked except by creatures with flying or reach | this creature has flying as long as | creatures you control have flying", "Flying"),
    "flash": ("you may cast this spell as though it had flash | you may cast creature spells as though they had flash | this creature can be cast any time you could cast an instant", "Flash"),
    "unblockable": ("this creature can't be blocked | this creature can't be blocked this turn | intimidate | horsemanship | shadow",
        ("Slippery", "Once per turn, the creature can move through the space of a hostile creature, and the first attack made against it each round has disadvantage.", "Traits", 2)),
    "hard_to_pin": ("this creature can't be blocked by creatures with power N or less | creatures with power less than this creature's power can't block it | this creature can't be blocked by more than one creature | this creature can't be blocked by walls",
        ("Hard to Pin", "Opportunity attacks against the creature are made with disadvantage.", "Traits", 1)),
    "landwalk": ("swampwalk | islandwalk | forestwalk | mountainwalk | plainswalk | this creature can't be blocked as long as defending player controls a swamp",
        ("Terrain Stalker", "In its favored terrain the creature has advantage on Dexterity (Stealth) checks and ignores difficult terrain.", "Traits", 1)),
    "must_attack": ("this creature attacks each combat if able | this creature must be blocked if able | all creatures able to block this creature do so | this creature attacks each turn if able",
        ("Reckless Charge", "At the start of its turn the creature can gain advantage on all melee attack rolls until the start of its next turn; attack rolls against it then have advantage.", "Traits", 1)),
    "cant_block": ("this creature can't block | this creature can block only creatures with flying | this creature can't attack or block alone | this creature can't attack unless defending player controls an island",
        ("Poor Guardian", "The creature can't make opportunity attacks.", "Traits", 0)),
    "wide_guard": ("this creature can block an additional creature each combat | this creature can block any number of creatures | whenever this creature blocks a creature, prevent all damage that would be dealt to you",
        ("Interpose", "When an ally within 5 feet is targeted by an attack, the creature can use its reaction to become the target instead.", "Traits", 1)),
    "sluggish": ("this creature doesn't untap during your untap step | this creature enters tapped | you may choose not to untap this creature during your untap step | this creature enters tapped and doesn't untap",
        ("Sluggish", "The creature's walking speed is reduced by 10 feet.", "Traits", 0)),
    "fleeting": ("at the beginning of the end step, sacrifice this creature | at the beginning of your next end step, exile this creature | vanishing N | fading N | when this creature becomes the target of a spell or ability, sacrifice it",
        ("Fleeting", "The creature vanishes after 1 minute, leaving nothing behind.", "Traits", 0)),
    # --- growth and pump
    "pump_self": ("{M}: this creature gets +N/+N until end of turn | {M}{M}: this creature gets +N/+N until end of turn | {M}: this creature gets +N/-N until end of turn | {M}{M}: this creature gets +N/+N until end of turn. activate only once each turn",
        ("Surge of Strength", "As a bonus action, the creature gains a +2 bonus to attack and damage rolls until the end of its turn.", "Actions", 1)),
    "pump_attack": ("whenever this creature attacks, it gets +N/+N until end of turn | whenever this creature blocks, it gets +N/+N until end of turn | battle cry | whenever this creature attacks, target creature gets +N/+N until end of turn | bushido N | flanking",
        ("Ferocious Charge", "Once per turn, when the creature hits with a melee attack, it deals an extra {dmgs} damage.", "Traits", 1)),
    "grow": ("whenever this creature deals combat damage to a player, put a +N/+N counter on it | {M}: put a +N/+N counter on this creature | whenever you gain life, put a +N/+N counter on this creature | whenever you draw a card, put a +N/+N counter on this creature | renown N | training | at the beginning of your upkeep, put a +N/+N counter on this creature",
        ("Growing Menace", "Each time the creature hits with an attack, its damage rolls gain a cumulative +1 bonus, to a maximum of +3, for 1 minute.", "Traits", 2)),
    "conditional_pump": ("this creature gets +N/+N as long as you control an artifact | threshold - this creature gets +N/+N as long as there are seven or more cards in your graveyard | as long as it's your turn, this creature gets +N/+N | this creature gets +N/+N for each artifact you control | this creature gets +N/+N as long as you have N or less life",
        ("Bloodied Fury", "While the creature has half its hit points or fewer, it has a +2 bonus to damage rolls.", "Traits", 1)),
    "spell_surge": ("whenever you cast an instant or sorcery spell, this creature gets +N/+N until end of turn | whenever you cast a noncreature spell, this creature gets +N/+N | landfall - whenever a land you control enters, this creature gets +N/+N until end of turn | prowess",
        ("Arcane Surge", "When a creature within 60 feet casts a spell, the creature has a +2 bonus to damage rolls until the end of its next turn.", "Traits", 1)),
    "lord": ("other creatures you control get +N/+N | creatures you control get +N/+N | other zombies you control get +N/+N | other creatures you control get +N/+N and have haste | other goblin creatures you control get +N/+N",
        ("Rallying Aura", "Allies within 30 feet of the creature that can see it add +1 to attack and damage rolls.", "Traits", 2)),
    "pump_other": ("target creature gets +N/+N until end of turn | put a +N/+N counter on target creature | when this creature enters, put a +N/+N counter on target creature you control | {M}, {M}: target creature gets +N/+N until end of turn | creatures you control get +N/+N until end of turn",
        ("Bolster Ally", "As a bonus action, one ally within 30 feet gains {dmgs} temporary hit points and a +1 bonus to attack rolls until the end of its next turn.", "Actions", 1)),
    "grant_keyword": ("{M}: this creature gains flying until end of turn | this creature gains first strike until end of turn | {M}: this creature gains deathtouch until end of turn | {M}: this creature gains haste until end of turn | this creature gains trample until end of turn",
        ("Adapt Tactics", "As a bonus action, until the end of its turn the creature gains one of: a flying speed equal to its walking speed, advantage on its first attack, or a +2 bonus to damage rolls.", "Actions", 1)),
    "grant_ally": ("target creature gains flying until end of turn | other creatures you control have flying | creatures you control gain trample until end of turn | other creatures you control have haste | target creature gains haste until end of turn",
        ("Lend Aid", "As a bonus action, one ally within 30 feet gains a 30-foot flying speed or advantage on its next attack until the end of its next turn.", "Actions", 1)),
    "untap_ally": ("untap target creature | untap all creatures you control | untap target permanent",
        ("Rouse Ally", "As a bonus action, one ally within 30 feet can immediately use its reaction to move half its speed without provoking opportunity attacks.", "Actions", 1)),
    # --- tokens and card flow
    "tokens": ("create a N/N creature token | when this creature enters, create a N/N colorless golem artifact creature token | when this creature enters, create a N/N red goblin creature token | create two N/N green saproling creature tokens | whenever this creature attacks, create a N/N token | create a N/N white spirit creature token with flying | remove three spore counters from this creature: create a N/N green saproling creature token | fabricate N | mobilize N | afterlife N",
        ("Summon Allies (Recharge 5-6)", "The creature summons 1d4 minions (CR 0, appropriate to its kind) within 30 feet. They act on its initiative and vanish after 1 minute.", "Actions", 3)),
    "food": ("create a food token | when this creature enters, create a food token | create a blood token",
        ("Provisions", "Once per day as a bonus action, the creature or an ally within 5 feet regains {heal} hit points.", "Actions", 1)),
    "treasure": ("create a treasure token | investigate | when this creature enters, create a clue token | create a gold token",
        ("Hoard", "The creature carries loot: when defeated, it drops 2d6 x 10 gp worth of treasure.", "Traits", 1)),
    "draw": ("when this creature enters, draw a card | draw a card | when this creature enters, draw a card, then discard a card | {M}: draw a card, then discard a card | you may discard a card. if you do, draw a card | {T}: draw a card",
        ("Quick Study", "When combat begins, the creature can use its reaction to give one ally within 30 feet advantage on its next ability check or attack roll.", "Traits", 1)),
    "combat_draw": ("whenever this creature deals combat damage to a player, draw a card | whenever this creature deals combat damage to a player, create a treasure token | whenever this creature attacks, draw a card",
        ("Spoils of Battle", "When the creature hits a creature with a melee attack, it gains {dmgs} temporary hit points.", "Traits", 1)),
    "scry": ("when this creature enters, scry N | when this creature enters, surveil N | when this creature enters, it explores | look at the top N cards of your library",
        ("Foresight", "The creature can't be surprised and has a +2 bonus to initiative rolls.", "Traits", 1)),
    "lifegain": ("when this creature enters, you gain N life | you gain N life | whenever another creature you control enters, you gain N life | whenever this creature attacks, you gain N life",
        ("Restorative Presence", "When the creature joins combat, it and each ally within 30 feet regain {heal} hit points.", "Traits", 1)),
    "ally_enters": ("whenever another creature enters under your control, put a +N/+N counter on it | whenever another creature you control enters, you gain N life | whenever another creature you control enters, draw a card | whenever a creature enters the battlefield under your control, this creature gets +N/+N",
        ("Welcome Allies", "When an ally joins combat within 30 feet of the creature, it gains {dmgs} temporary hit points.", "Traits", 1)),
    "ally_dies": ("whenever another creature dies, put a +N/+N counter on this creature | whenever another creature you control dies, you gain N life | whenever a creature dies, each opponent loses N life | whenever another creature you control dies, draw a card",
        ("Soul Harvest", "When another creature within 30 feet dies, the creature regains {heal} hit points.", "Traits", 2)),
    "initiative": ("you become the monarch | when this creature enters, you take the initiative | at the beginning of your end step, draw a card if you're the monarch",
        ("Takes the Lead", "The creature has advantage on initiative rolls, and allies within 30 feet that can see it have a +2 bonus to initiative rolls.", "Traits", 1)),
    "monstrosity": ("{M}{M}{M}: monstrosity N | {M}{M}: adapt N | when this creature becomes monstrous | {M}: bolster N",
        ("Monstrous Surge", "Once per day, when bloodied, the creature can use its bonus action to gain 10 temporary hit points and a +2 bonus to damage rolls for 1 minute.", "Actions", 2)),
    # --- skip: no 5e meaning (explicit so these lines don't drift to random blocks)
    "skip_mana": ("{T}: add {G} | {T}: add one mana of any color | {M}: add {M} | {T}: add {C}{C} | spend this mana only to cast creature spells | add one mana of any color", None),
    "skip_land": ("whenever a land you control enters | you may play an additional land on each of your turns | search your library for a basic land card, put it onto the battlefield tapped, then shuffle | basic landcycling {M} | this creature's power and toughness are each equal to the number of lands you control", None),
    "skip_library": ("you may look at the top card of your library any time | play with the top card of your library revealed | you may play lands from the top of your library | {M}, {M}: search your library for a rebel permanent card with mana value N or less, put it onto the battlefield, then shuffle", None),
    "skip_cost_kw": ("cycling {M} | kicker {M}{M} | morph {M}{M} | evoke {M}{M} | echo {M}{M} | cumulative upkeep {M} | bestow {M}{M} | level up {M} | suspend N-{M} | madness {M} | foretell {M}{M} | dash {M}{M} | blitz {M}{M} | disturb {M}{M} | plot {M}{M} | warp {M}{M} | squad {M} | offspring {M} | mutate {M}{M} | disguise {M}{M} | prototype {M}{M} - N/N | encore {M}{M}{M}", None),
    "skip_cast": ("this spell can't be countered | instant and sorcery spells you cast cost {M} less to cast | affinity for artifacts | convoke | improvise | this spell costs {M} less to cast for each | you may cast this spell from your graveyard", None),
    "skip_choose": ("as this creature enters, choose a color | as this creature enters, choose a creature type | choose a background | when this creature enters, choose one - | choose two - | doctor's companion | friends forever | partner", None),
    "skip_meta": ("draft this card face up | you have no maximum hand size | start your engines! | when this creature leaves the battlefield, return the exiled card to the battlefield under its owner's control | when this creature enters, you get {E}{E} | proliferate | saddle N | daybound | nightbound", None),
    "skip_transform": ("at the beginning of each upkeep, if no spells were cast last turn, transform this creature | {M}{M}: transform this creature. activate only as a sorcery | meld | at the beginning of your upkeep, if you control N or more creatures, transform this creature", None),
    "skip_aura": ("enchanted creature gets +N/+N | equipped creature gets +N/+N | equip {M} | reconfigure {M} | enchant creature | living weapon | attach to target creature you control", None),
    "skip_stat": ("this creature enters with N +N/+N counters on it | this creature enters with two +N/+N counters on it | if this creature was kicked, it enters with two +N/+N counters on it | this creature's power and toughness are each equal to the number of creatures you control | this creature's power is equal to the number of cards in your hand | this creature enters with two -N/-N counters on it | backup N | modular N | ravenous | devour N | tribute N | soulbond", None),
    "skip_kw": ("flying, vigilance | flying, haste | flying, trample | first strike | flying, lifelink | trample, haste | reach, trample | deathtouch, lifelink | defender, flying | vigilance, trample | flying, first strike | first strike, haste | flying, deathtouch | reach, vigilance | vigilance, haste | vigilance | defender | deathtouch | lifelink", None),
}


# ==========================================================
# SET / PLANE MECHANICS (backend/set_mechanics.py) merged into MECHANICS
# ==========================================================
from set_mechanics import SET_MECHANICS  # noqa: E402

MECHANICS.update(SET_MECHANICS)


def _drop_example(key, *phrases):
    """Remove example phrases that now belong to a set mechanic, so they don't compete."""
    ex, spec = MECHANICS[key][:2]
    kept = [e for e in ex.split(" | ") if not any(p in e for p in phrases)]
    MECHANICS[key] = (" | ".join(kept), spec)


_drop_example("skip_meta", "start your engines", "you get {E}{E}", "proliferate", "saddle N", "daybound", "nightbound")
_drop_example("tokens", "fabricate N", "mobilize N")
_drop_example("monstrosity", "bolster N")
_drop_example("scry", "it explores")
_drop_example("spell_surge", "landfall")
_drop_example("skip_cost_kw", "plot {M}{M}", "offspring {M}")
_drop_example("conditional_pump", "threshold")
