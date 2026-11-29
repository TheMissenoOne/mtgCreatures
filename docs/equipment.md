# Equipment → D&D items: matches and pattern

Data: Scryfall oracle cards with type Equipment (paper; Universes Beyond originals excluded with
`is:ub not:reprint` for every card type, not just creatures) × SRD 5.1 equipment (237) and magic items (362),
5e-bits, CC-BY-4.0.

## 1. One-to-one matches

18 Equipment names are SRD item names, almost all from the D&D-themed sets (AFR, AFC, CLB):

| Card | MTG effect | SRD item | Fit |
|---|---|---|---|
| Greatsword | +3/+0 | Greatsword, 2d6 slashing | faithful |
| Greataxe | +4/+0 | Greataxe, 1d12 slashing | faithful |
| +2 Mace | +2/+2 | Mace +2 (weapon +2) | faithful |
| Leather Armor | +0/+1, ward 1 | Leather armor, AC 11 + Dex | faithful |
| Plate Armor | +3/+3, ward 1 | Plate, AC 18 | faithful |
| Winged Boots | flying, ward 4 | Winged Boots, flying speed | faithful |
| Cloak of the Bat | flying, haste | Cloak of the Bat, flight in darkness | faithful |
| Boots of Speed | +1/+0, haste | Boots of Speed, double speed | faithful |
| Vorpal Sword | +2/+0, deathtouch, "loses the game" | Vorpal Sword, +3, decapitates | faithful |
| Belt of Giant Strength | base 10/10 | Belt of Giant Strength, STR set high | faithful |
| Dancing Sword | +2/+1, becomes a flying 2/1 | Dancing Sword, flies and attacks alone | faithful |
| Javelin of Lightning | +2/+0, first strike | Javelin of Lightning, lightning line | partial |
| Holy Avenger | double strike | Holy Avenger, +3, radiant vs fiends | partial |
| Robe of Stars | +0/+3, phase out | Robe of Stars, +1 saves, astral plane | partial |
| Goggles of Night | combat damage → scry, draw | Goggles of Night, darkvision | name only |
| Robe of the Archmagi | combat damage → draw | Robe of the Archmagi, caster bonuses | partial |
| Grappling Hook | double strike, force block | grappling hook (gear) | name only |
| Thieves' Tools | Treasure, unblockable | thieves' tools | partial |

## 2. What the pairs show

Equipment translates far more cleanly than spells:

- **The name gives the item.** 64% of the 489 Equipment cards contain a weapon, armor or worn-item noun
  (sword, blade, axe, helm, shield, cloak, boots, ring…, compound words included: Lightblade, Warclub).
- **Power bonus = weapon size**: +1 light (dagger, shortsword), +2 one-handed (longsword, mace),
  +3/+4 heavy (greatsword 2d6, greataxe 1d12).
- **Toughness bonus = armor**: +1 light (leather, AC 11), +2 medium, +3 heavy (plate, AC 18); a shield noun
  is a shield (+2 AC).
- **Both bonuses = a magic weapon or armor** whose enhancement is the smaller bonus, capped at +3
  (+2 Mace → mace +2). DMG rarity follows: +1 uncommon, +2 rare, +3 very rare.
- **Granted keywords = the item's property**: flying → flying speed (Winged Boots, Cloak of the Bat),
  haste → Boots of Speed, deathtouch → Vorpal-style lethality, ward → bonus to saves / magic resistance,
  first strike → initiative bonus, double strike → extra attack.
- MTG rarity does not track D&D rarity (common Boots of Speed is rare in D&D), so rarity comes from the
  borrowed item or from the enhancement bonus.

## 3. Pattern

1. **Exact name match → that SRD item**, verbatim.
2. **Base item from the name noun**, else from the bonus profile (power only → weapon by size, toughness only
   → armor by weight, none → wondrous item by slot or by the keyword it grants).
3. **Enhancement and property from the card**: the smaller of the two bonuses is the +N (max +3); each granted
   keyword borrows the property of the SRD item that has it (table above); colour picks an extra damage type
   when the card adds damage (R fire, W radiant, B necrotic, U cold, G poison).
4. **Rarity** from the borrowed item or the DMG +N rule, never from MTG rarity.
5. **Golden set**: the 11 faithful pairs must map back to their own SRD item.
