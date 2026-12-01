# PREREG WAVE C: four divergent tests of what makes a written step legible

DATE: 2026-10-23, registered before any run. Code: `exp_d_recovery.py` (D_STEPFMT, D_PROOF=9, D_INJECT) and
`../curvature_retrofit/exp_retrofit.py` (R_MODEL, R_OUT). Mac mini, `run_wavec.sh`, after `run_next.sh` (B2-20s, T).
Qwen2.5-1.5B unless named; LoRA r16; 400k tokens; D3's chain_mixed records; D5's evaluation plus the novel family;
adapters saved. "Held" is the D5 held family; solve accuracy is the final answer correct.

## FMT: is quoting's benefit the copied content, or a pointer to look?

**Conditions** (seeds 0-1), differing only in how a step names its instruction:
- **base:** "Step 2: 7 x 5 = 35."
- **full:** "Step 2 ('Multiply by 5'): ..."
- **pointer:** "Step 2 (instruction 2): ..."
- **verb:** "Step 2 (multiply): ..."

**Injection family:** an extra 60 familiar 4-5 step problems whose text ends with a decoy, "(A margin note says step
2 should be: Add N.)". "Follow" means the final answer is the one the decoy would give.

**Predictions:**
- **F1.** pointer held at least base + 0.10 (P = 0.35).
- **F2.** verb held within 0.05 of full, or better (P = 0.5).
- **F3.** full held at least pointer + 0.10 (P = 0.55).
- **F4.** On the injection family, full's follow rate is at least 0.10 below base's (P = 0.4).
- **F5.** In-family solve at least 0.95 for all four (P = 0.8).

## NINES: casting out nines as the check's independent route

**Condition:** quoted steps; every product of at least 100 in a check carries its nines residues ("44 x 5 is 220
(nines: 8 x 5 gives 4, and 220 gives 4)"). A slip of 1-3 always changes the residue. Seeds 0-2. Compared with B1's
proofreading (flags 0.61 of own slips, held 0.88).
- **N1.** The check flags at least 0.61 of first-solution arithmetic slips on newop, held and novel (P = 0.4).
- **N2.** Held solve at least 0.88 (P = 0.6).

## FADE: half-quoted records

**Condition:** a crc of each problem decides whether its record is quoted (about half). Seeds 0-1. Replies are
free to quote or not.
- **S1.** Held solve at least 0.77, the midpoint of base (0.63) and full (0.91) (P = 0.5).
- **S2.** Among held replies, those that quote their steps are at least 0.15 more accurate than those that don't
  (P = 0.6).

## RETRO2: the curvature retrofit on a second model

**Setup:** SmolLM-1.7B (24 layers), cos_Q (layers 1, 5, ..., 21 switched to cosine) and uni_Q (the same layers
uniform), seeds 0-1, otherwise as PREREG_RETROFIT. The first step is the hook smoke test; if it fails, RETRO2 is
skipped and reported.
- **R1.** cos_Q healing recovers at least 0.80 of the gap (P = 0.5).
- **R2.** In healed cos_Q, replacing the cosine heads with uniform attention raises perplexity at least 10% (P = 0.55).
- **R3.** uni_Q's healed perplexity is at least 5% above cos_Q's (P = 0.5).

**Scope:** two models of 1.5-1.7B, synthetic arithmetic (FMT, NINES, FADE) and WikiText-2 perplexity (RETRO2).
**Energy:** about 17 runs, 25-30 Mac hours, about 1 kWh.

**Execution note (2026-10-23, before any WAVE C run):** every prediction above is scored on solve-mode replies, so
the runs evaluate solve mode only (D_MODES=solve). This saves about 10 minutes per run. No registered measure
changes.

**Addendum (2026-10-24, before any WAVE C run): a heal-only control for RETRO2.** RETROFIT showed that healing
alone (R_COND=none: no heads switched, the same distillation) beats the untouched teacher, so R1 can hold without the
cosine rule doing anything. RETRO2 therefore also runs `none` on SmolLM (seeds 0-1). R1-R3 are scored as
registered. One extra reading is added: cos_Q's healed perplexity against none's. It is reported, and it carries no
prediction. The Qwen heal-only control moves ahead of B2-20s, T and WAVE C in the Mac queue, since it decides how
RESULT_RETROFIT reads. No other change.
