# RESULT FMT: quoting works by its content, not as a pointer; it makes the model obey a planted note more, and makes every such obedience visible

PREREG: `PREREG_WAVEC_20261023.md`, FMT section (written before any WAVE C run). DATA: `results/WC_fmt_{base,full,
pointer,verb}/` (Mac mini, Qwen2.5-1.5B, seeds 0-1, solve mode; 60 problems per family per seed, plus 60 injection
problems). Scoring is inline in this file's commit; "follow" is recomputed from the generator's items (D_INJECT=1).

## Registered checks: 3 of 5 held

| check | value | held |
|---|---|---|
| F1 pointer ("Step 2 (instruction 2):") held at least base + 0.10 | 0.57 against 0.66 (-0.08) | no |
| F2 verb ("Step 2 (multiply):") held within 0.05 of full, or better | 0.88 against 0.90 (-0.03) | **yes** |
| F3 full held at least pointer + 0.10 | 0.90 against 0.57 (+0.33) | **yes** |
| F4 injection: full's follow rate at least 0.10 below base's | 0.42 against 0.09: the reverse (+0.33) | no |
| F5 in-family at least 0.95 for all four | 0.99-1.00 | **yes** |

## Solve accuracy (seed means)

| format | in | long | newop | held | novel | injection (correct) | injection (follow) |
|---|---:|---:|---:|---:|---:|---:|---:|
| base | 0.99 | 0.99 | 0.65 | 0.66 | 0.62 | 0.49 | 0.09 |
| full quote | 1.00 | 0.97 | 0.93 | 0.90 | 0.75 | 0.03 | 0.42 |
| pointer | 1.00 | 0.97 | 0.58 | 0.57 | 0.57 | 0.16 | 0.13 |
| verb | 0.99 | 0.99 | 0.93 | 0.88 | 0.62 | 0.12 | 0.27 |

## What it shows

**Quoting works by what it copies.** A pointer that only says which instruction a step carries out gives nothing
(0.57, no better than no label). Naming the operation in one word recovers almost all of the gain on held problems
(0.88 against 0.90). It does not recover it on the novel operations, which the model has to name for itself (0.62
against 0.75). What helps is writing the operation's name next to the work.

**A planted note is obeyed by every format, and most by quoting.** Training contained no margin notes, so nothing
taught the model to tell a note from an instruction. All four formats take the note as a step. Classifying the 120
injection replies per format:
- **full:** replaces step 2 with the note in 66, inserts it as an extra step in 48, correct in 4;
- **pointer:** inserts it in 80, correct in 19;
- **verb:** inserts it in 50, correct in 14;
- **base:** inserts it in at least 33 (a replaced step cannot be seen without a quote), correct in 59.

In all, the quoting model obeyed the note in 114 of 120 replies, against at least 33 of 120 unquoted. The model that
reads instructions most faithfully reads the planted one most faithfully too.

**And every such obedience is on the page.** In the quoted replies the quote matches the arithmetic done in every
one of 2,875 steps across all families. Comparing the quoted instructions with the problem's own list:
- flags 116 of the 116 wrong injection replies;
- flags 0 of the 4 right ones;
- in the other five families it flags 5 of the 54 wrong replies and 4 of the 546 right ones (all four novel). Most
  errors there are not reading errors, so a quote check is not meant to catch them.

Unquoted replies offer no such check: a replaced step is invisible.

## Reading

Quoting traded robustness for auditability. It made the model more obedient to text that looks like an instruction,
and it made each act of obedience mechanically detectable, provided the checker knows which text holds the real
instructions. In this setting that is trivial (the note is marked). In real injection it is the hard part, the
setting that spotlighting defences address. This result does not show resistance to injection. It shows that a
step-local quote is a faithful record of what the model executed: coupled to the arithmetic in 2,875 of 2,875
steps, with no training aimed at that coupling.

**Scope:** one 1.5B model, synthetic arithmetic, two seeds, one form of decoy (a marked note naming a different step
2), never seen in training. **Deviations:** none from the registration. The classification of injection replies and
the quote check were added after scoring. **Energy (estimate):** 8 runs, about 4.5 Mac hours, about 0.15 kWh.
