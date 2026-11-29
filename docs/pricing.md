# Pricing primitives

`python backend/pricing.py` fits two ridge regressions over the primitive formulas (backend/primitives.py) and
writes `data/source/pricing.json`. Nothing is priced by hand: a primitive's price is its fitted weight.

| Model | Data | Held-out within 1 (5-fold CV) |
|---|---|---|
| Spell level | 319 SRD spells | 56% within one level |
| Creature CR | 742 SRD + Tome of Beasts monsters | 75% within one CR step |

For comparison, the DMG-style audit (HP/AC/damage only) placed published monsters within one CR step 68% of the time.
Run on the site's 15,421 generated creatures, the CR model agrees with the printed CR within one step for 90%.

Choices the data backed: area damage counts at most 4 targets (a party; cross-validation: no cap 73%, cap 4 75%);
attack riders count half their damage (they can be saved); recharge abilities count their average uptime.

## Creature CR: price per primitive (CR steps, ladder 0, 1/8, 1/4, 1/2, 1, 2, ...)

| Primitive | Price |
|---|---|
| legendary resistance | +3.21 steps |
| log effective HP | +1.09 steps |
| magic resistance | +1.00 steps |
| regeneration | +0.74 steps |
| highest spell level | +0.56 steps |
| best to-hit | +0.28 steps |
| AC | +0.22 steps |
| soft condition | -0.20 steps |
| hard condition | +0.19 steps |
| innate spellcasting | +0.12 steps |
| log damage per round | +0.07 steps |
| medium condition | -0.03 steps |
| effective HP | +0.02 steps |
| damage per round | +0.01 steps |

Raw HP and damage are priced per point next to their logs: roughly one step per 50 effective HP and a small
slope on damage per round on top of the log terms; legendary resistance mostly marks legendary monsters.

## Spell level: price per primitive

| Primitive | Price |
|---|---|
| effect: heal | +3.33 levels |
| range miles, sight or unlimited | +2.60 levels |
| effect: teleport | +2.29 levels |
| other planes | +2.29 levels |
| effect: control | +2.23 levels |
| effect: transform | +2.23 levels |
| hard condition (paralyzed, stunned...) | +2.22 levels |
| medium condition (restrained, frightened...) | +2.21 levels |
| effect: protect | +1.94 levels |
| effect: detect | +1.93 levels |
| effect: debuff | +1.90 levels |
| effect: summon | +1.90 levels |
| number of effects | -1.86 levels |
| effect: buff | +1.86 levels |
| effect: move | +1.69 levels |
| effect: create | +1.61 levels |
| effect: illusion | +1.58 levels |
| effect: counter | +1.50 levels |

## Limits

- Spell level is idiosyncratic in 5e; 56% within one level is the honest ceiling of these features.
- Conditions are priced per severity class (hard / medium / soft), not per condition.
- These are associations in published content, not playtest results.
