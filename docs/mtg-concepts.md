# MTG concepts -> 5e equivalents (borrowed, never written)

A planeswalker's **library is their mind**, the **hand** the thoughts at the front of it, the **graveyard** forgotten
memories and fallen allies, **exile** erasure into the Blind Eternities. The engine reads card text with that frame
and borrows an SRD spell or a real monster ability for each concept (backend/mechanic_variants.py).

| MTG concept | Lore reading | 5e equivalent (by context) |
|---|---|---|
| Tutor (search library / reveal top N, choose) | deliberately finding one spell or ally | **U** research: identify, legend lore · **B** dark pact: speak with dead, contact other plane · **G** commune: locate animals or plants, commune with nature · **W** guidance: augury, commune · **R** gamble: contact other plane (it can cost the caster's mind) · default: locate object, locate creature |
| Draw a card | a thought arriving | **U** identify, detect thoughts · **B** speak with dead · **G** speak with animals, locate animals or plants · **W** guidance, augury · rogues: Spy's Cunning Action |
| Scry | ordering one's near future | soldiers/advisors: City Watch Captain's Tactical Insight (Tome of Beasts) · default: guidance, augury |
| Counter target spell | interrupting an incantation | counterspell (Simic/Selesnya: dispel magic) |
| Shroud | wards too thick to single out | fiends: Imp's Magic Resistance · default: nondetection |
| Goad | taunting or maddening a creature into attacking others | bards/rogues/goblins: vicious mockery, command · default: command, confusion |
| Discard, mill, exile, reanimation, haste, trample, vigilance, deathtouch, lifelink, flying, reach, menace, hexproof, flash | as before | see backend/mechanic_variants.py |

The same colour reading applies to instants and sorceries on the Spells & Items page (backend/items.py): Demonic
Tutor -> speak with dead, Mystical Tutor -> identify, Worldly Tutor -> locate animals or plants, Enlightened Tutor ->
augury, Gamble -> contact other plane; card draw follows the same colours.

Colour decides a meaning only when the meaning is defined by colour alone (tutors, card draw); mixed with types,
guilds or words, colour just breaks ties. A tutor replaces the generic card-draw meaning on the same card.
Spells above a creature's CR are trimmed; an innate spellcasting block left empty is removed.
