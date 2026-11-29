# Instants and sorceries → D&D spells: matches and pattern

Data: Scryfall oracle cards (paper, no Universes Beyond) × SRD 5.1 spells (5e-bits, 319 spells, CC-BY-4.0).

## 1. One-to-one matches

46 instant/sorcery names (49 printings) are also SRD spell names, mostly from the D&D-themed sets (AFR, CLB, AFC).
24 more SRD names exist on other card types (Animate Dead, Fly, Web, Stoneskin, Wall of Fire…).

**Faithful (same effect), 26:** Lightning Bolt, Fireball, Magic Missile, Meteor Swarm, Chain Lightning,
Disintegrate, Earthquake, Burning Hands, Thunderwave, Delayed Blast Fireball, Vampiric Touch, Counterspell,
Power Word Kill, Ray of Enfeeblement, Raise Dead, Resurrection, Revivify, Sleep, Cloudkill, Polymorph,
True Polymorph, Time Stop, Silence, Wish, Gust of Wind, Hellish Rebuke.

**Partial, 12:** Guiding Bolt, Regenerate, Hunter's Mark, Cone of Cold, Hideous Laughter, Jump, Shatter,
Shocking Grasp, Contact Other Plane, Divination, Clairvoyance, Commune with Nature.

**Name only, 8:** Simulacrum, Teleport, Darkness, Blur, Modify Memory, Fabricate, Hallow, Foresight.

## 2. What the pairs show

- **Mana value does not predict spell level.** Spearman 0.04 over all 46 pairs, 0.07 over the 26 faithful
  ones (Wish costs 3, Power Word Kill 2, Magic Missile 3 for a 1st-level spell). MTG cost prices efficiency
  inside a 20-life game; 5e level prices absolute power.
- **Damage size does not predict it either.** Mapping "N damage kills an N/N, so match that creature's HP
  with the DMG spell-damage table" lands within one level for only 4 of 11 damage pairs.
- **What does carry over is the effect family and its scope**, and colour → school is consistent for red
  (10 of 12 red pairs are evocation) and loose elsewhere (blue spreads over transmutation, divination,
  evocation; black leans necromancy).

## 3. Pattern (same idea as creatures: borrow, do not invent)

1. **Exact name match → that SRD spell**, verbatim, at its own level.
2. Otherwise **classify the oracle text into an effect family and scope**, then borrow the SRD spell that
   does that thing; its level is the D&D level (MTG numbers only choose between candidates or upcast):

| MTG effect | Scope | SRD spell family (examples from the pairs) | School |
|---|---|---|---|
| N damage to target | single | Lightning Bolt-style bolt, Guiding Bolt, Disintegrate | evocation |
| N damage divided | several targets | Magic Missile, Chain Lightning, Meteor Swarm | evocation |
| N damage to each creature | area | Burning Hands, Thunderwave, Fireball, Earthquake | evocation |
| damage + you gain life | single | Vampiric Touch | necromancy |
| −X/−X | single / all | Ray of Enfeeblement / Cloudkill, Hideous Laughter | necromancy, enchantment |
| destroy creature | single | Power Word Kill, Disintegrate | enchantment, transmutation |
| counter target spell / can't cast | single / zone | Counterspell / Silence | abjuration, illusion |
| tap, doesn't untap | single / all | Hold Person / Sleep | enchantment |
| creature card from graveyard | hand / battlefield / this turn | Raise Dead / Resurrection / Revivify | necromancy, conjuration |
| becomes a copy / transform | single | Polymorph, True Polymorph | transmutation |
| draw, scry, look at cards | self | Divination, Clairvoyance, Contact Other Plane | divination |
| bounce | single | Gust of Wind | evocation |
| end the turn / extra turn | — | Time Stop | transmutation |
| pump / evasion | single | Jump, Fly, Invisibility | transmutation, illusion |
| punish attackers | reaction | Hellish Rebuke | evocation |

3. **Colour picks the damage type** among candidates (R fire/lightning/thunder, W radiant, B necrotic/poison,
   U cold/psychic/force, G poison/piercing) and the class list (W cleric/paladin, U wizard, B warlock,
   R sorcerer, G druid/ranger).
4. **Validation**: the 26 faithful pairs are the golden set: classifying their MTG text must land on their
   own SRD spell (or one of the same family and level ±1).
