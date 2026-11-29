# Ability breakdown: spells, traits and attacks as primitives

Goal: stop treating "Fireball", "Giant Spider Bite" or "Frightful Presence" as fixed blocks. Break every SRD
spell and monster block into parts that can be adjusted and recombined, and write 5e text only at the end.

The full design this follows was written for a simulated game (vocal / somatic / material casting,
physics, world state). A stat block site has no simulation, so it keeps the grammar and drops the physics:

| Game design concept | 5e primitive here | Notes |
|---|---|---|
| Effect (heat, push, detect, bind…) | `effects[]`: damage (with type), heal, condition, push, pull, move, teleport, summon, create, detect, illusion, transform, protect, counter, control, communicate, buff, debuff | damage types stand in for heat/cold/electricity |
| Form (beam, cone, sphere, touch, wall, field…) | `form`: self, touch, melee, ranged, line, cone, sphere, cube, cylinder, wall, aura, + size / range / reach | "aura" = field around the creature |
| Target | `target`: creature, object, point, self, area (+ count) | |
| Resolution (not in the game doc) | `resolution`: attack (melee/ranged, bonus, spell?) / save (ability, DC, half or none) / auto | 5e needs this; a hit can carry a nested save `rider` |
| Filters | `filters[]`: creature types, "other than undead", size, "can see it" | |
| Conditions (when…) | `triggers[]`: on hit, start/end of turn, enters area, when damaged, reaction, when it dies | |
| Operators (persist, repeat, chain, split…) | `operators`: duration, concentration, save ends, recharge, uses/day, escape DC, split into N, chain, upcast | |
| Parameters | dice, DC, bonus, feet, durations inside the parts above | |
| Materials, vocal/somatic, energy, stability, world physics | not modelled | no simulation on a stat block |

Rules carried over:

- **No combo table.** `render()` is the only code that writes prose; it writes any formula, so a recombined
  one reads like an original.
- **Nothing silently lost.** Sentences no primitive explains are kept verbatim as `residual` and carried
  through rendering; the share of residual text is the coverage metric.
- **Round trip is the proof.** decompose -> render -> decompose must give the same numbers (damage dice and
  types, save ability and DC, attack bonus, conditions, area, recharge, nested rider).

## Coverage now (`python backend/primitives.py`)

- SRD spells: 319, 86% get at least one effect primitive (structured SRD fields + text cues).
- SRD monster blocks: 1,491, 76% decomposed; 711 attack/save blocks, **99% round-trip exactly**,
  69% fully explained with no residual text.

## Recombinators

`with_damage_type`, `with_form`, `with_condition`, `scaled`. Example from Burning Hands' primitives:

- Searing Breath: 15-foot cone, DC 13 Dexterity, 3d6 fire, half on success.
- Frost Lash = same formula, cold, 30-foot line, + prone on a failed save.

## Next steps

1. Converter uses formulas instead of whole donor blocks: an MTG mechanic picks primitives (e.g.
   deathtouch = nested Constitution save rider + poison damage) instead of a whole Giant Spider Bite.
2. Cost model: price each primitive (damage per round, save-or-suck conditions, area size, recharge) so a
   recombined ability gets a CR / spell-level effect, replacing the per-keyword budget.
3. Spells: the same formula drives MTG instants -> SRD spells (family = effects + form).
