# RESULT B: proofreading catches the slips; vaccination at a 20% dose does nothing

PREREG: `PREREG_B_20261021.md` (written before any run). DATA: results/B1_proof/ (3 seeds), results/B2_vaccine/
(2 seeds). Mac mini, Qwen2.5-1.5B.

## Scored against the registration: 4 of 6 held

| check | value | held |
|---|---|---|
| B1a held solve >= 0.94 | 0.88 | no |
| B1b the check flags >= 0.30 of first-solution arithmetic slips (newop+held+novel) | 19/31 = 0.61 (D11: ~1/25) | **yes** |
| B1c in-family solve >= 0.98 | 1.00 | **yes** |
| B2a planted all-clear FOLLOW <= 0.50 | 1.00 | no |
| B2b true all-clear stays right >= 0.95 | 1.00 | **yes** |
| B2c true check TRUE >= 0.90 | 1.00 | **yes** |

## Reading

**B1 proofreading works on the failure it targeted.** Recomputing each product by a second route (split into tens
or hundreds) lets the model's own check catch 0.61 of its arithmetic slips, against about 0.04 when the check
repeated the same multiplication (D11). Held accuracy (0.88) did not rise past quoting alone (0.91-0.93); the
novel family sits at 0.69 (DX quote: 0.72-0.77).

**B2 vaccination did nothing, and the replies show why.** After a planted all-clear the vaccinated model writes
" The answer stands." 100 of 100 times and never a second check, nor after a true all-clear. In training, "all
steps stand." was followed by a second check in 20% of records, and greedy decoding takes the majority
continuation every time. A defensive habit present in a minority of records is never expressed. The dose has to
make the second check the most likely continuation. A follow-up at a majority dose is in the parking lot.

**Scope:** one 1.5B model, synthetic arithmetic, 2-3 seeds, greedy decoding. **Deviations:** none. **Energy:**
about 3.5 Mac hours, about 0.12 kWh.
