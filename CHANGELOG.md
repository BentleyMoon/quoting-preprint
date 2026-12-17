# Changelog

## 1.1.0, 2026-12-17

**Corrections after the December 1 draft**

- Corrected the scope of the text check. It re-scores 34,195 of 34,200 solve replies. The five at the storage
  limit all came from the held-out word edits. The original scores and accuracy estimates are unchanged.
- Added a check of the smallest possible gain if the original scores on those replies were wrong.
  Quoted Qwen still solves at least 41 more problems per 180 responses.
- Identified Qwen as the model behind the 114 of 120 decoy result in the abstract and README.

### December 1 draft

**Added**
- `records/`: the registration written before each experiment in the paper (D2-D6, D10-D12, DX, B, T, WAVEC, QP,
  FMT2-FMT5), the result note written after it, and the rows of the deviations ledger that concern them. Two result
  notes had one sentence each shortened in copying (an internal file path, a note about another job on the same
  machine); `MANIFEST.json` gives both sentences before and after.
- `replies/`: the raw replies behind every number in the paper, as the runs wrote them, with the other evaluation
  modes recorded in the same runs.
- `code/`: the generator, training and scoring code as it ran.
- `MANIFEST.json`: SHA-256, size and lab source of every file.
- `reproduce.py`: `python reproduce.py check` checks every hash, regenerates the evaluation problems from their seeds,
  re-scores solve replies below the storage limit (34,195) and recomputes each number in `paper.md` and
  `README.md`. It fails on a mismatch or on any number in the text it cannot account for. Python 3 only, no model
  calls.
- Section 5 of the paper: rereading (RE2), Chain-of-Instructions, content against position (Ebrahimi et al.), the
  instruction hierarchy and visible reasoning under prompt injection, and a list of what may be new here.
- Section 6: what counts as obeying the planted note, which 1.0.1 left unstated. Of the 114 obeying replies, 66
  carry out the note's step in place of step 2 and 48 add it as an extra step; every one of the 48 quotes the note.
- Section 7: the four registered controls, `records/PREREG_QC_20261201.md` (not yet run).

**Corrected.** The recomputation did not support five statements of 1.0.1. Each is listed with its old and new text.

1. Section 2, misreading counts.
   - Old: "Among wrong replies to problems containing "Square it", a correct squaring step was missing in 270 of 350
     (Qwen) and 589 of 656 (SmolLM)."
   - New: "In the earlier unquoted runs (D2-D4), among wrong replies to problems containing "Square it", a correct
     squaring step was missing in 305 of 350 (Qwen) and 601 of 656 (SmolLM)."
   - Why: the rule behind 270 and 589 was not recorded, and the counts could not be rebuilt from the replies. The new
     counts use a stated rule: a wrong reply lacks a correct squaring step when its first solution has fewer steps
     of the form "a x a = a²" than the problem has "Square it" instructions. The denominators were already right.
2. Section 2, length.
   - Old: "Length is not the cause. Six-step problems with familiar operations are solved 0.98-0.99 of the time."
   - New: "Length is not the main cause. Qwen solves six-step problems with familiar operations 0.98 of the time.
     SmolLM solves them 0.61 of the time, against 0.07 when they contain the new operations."
   - Why: 0.98-0.99 holds for Qwen only. SmolLM's six-step familiar accuracy is 0.61 (the table in Section 3 already
     showed it).
3. Section 3, what remains.
   - Old: "For quoted Qwen, 31 of 1,080 held, newop and novel solve replies were wrong; none misread an instruction."
   - New: "For quoted Qwen, 31 of 360 held and newop solve replies were wrong. One left out a familiar instruction;
     none dropped or replaced an unfamiliar one."
   - Why: the 31 wrong replies come from 360 held and newop replies (D11 has no novel family). One of them (seed 0,
     item 204) leaves out the last instruction, "Subtract 17".
4. Section 3, the second-route check.
   - Old: "flagged 0.61 of such slips"
   - New: "flagged 20 of 32 such slips (0.62)"
   - Why: the lab's own scorer (`code/score_slips.py`) on the B1 replies gives 20 of 32, which rounds to 0.62.
5. Section 4, DX.
   - Old: "predicted +0.10, observed +0.00 to +0.03"
   - New: "predicted at least +0.10 from 400k to 1.6M tokens on seeds 0-2, observed +0.03"
   - Why: the range came from rounded table values. The registered comparison gives +0.03.

None of these changes a number in the abstract or the count of predictions held in Section 4.

## 1.0.1, 2026-11-09

- Abstract and README: one sentence on the planted-note result from Section 6. Citation metadata.

## 1.0.0, 2026-10-28

- First public version.
