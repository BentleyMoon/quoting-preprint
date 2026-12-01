# Deviations ledger: where our own claims went wrong, and what caught them

*Extract for the quoting preprint: the header and rows 1, 2, 3, 4, 7, 21, the entries about the experiments in paper.md. The full ledger also covers the lab's other experiments.*

Started 2026-10-13. Each entry is a claim we wrote (in a result, a note or a report to the operator) that turned
out wrong, overstated, or measured with a flaw, with what caught it. The purpose is an honest record of how the
research errs. It is also pilot data for a study of how often a research process, ours included, introduces
deviations that an independent check can detect. Add an entry whenever a correction is committed.

Types:
- **overclaim:** stated beyond the evidence.
- **wrong cause:** right observation, wrong explanation.
- **artifact:** a measurement flaw.
- **design:** the test could not show what it claimed to test.
- **operational:** compute or process harm.

| # | date | claim as first written | type | what caught it | lag |
|---|---|---|---|---|---|
| 1 | 10-12 | The D-series held-out family "is also a length test"; failures are dropped steps from longer chains (RESULT_D4 addendum) | wrong cause | D5's registered `long` family: 6-step familiar problems solved 0.99 | ~5 h |
| 2 | 10-12 | "Square it" is an operation the model cannot do (D4, D5, D8, D9) | wrong cause | D10, the true value hidden: the model squares 0.90; it misreads the instruction | ~1 day |
| 3 | 10-12 | D5's registered reading-error detector counts "Double it" written as "x 2" (correct) as an error | artifact | Reading raw replies before scoring; disclosed in the PREREG-era notes and reported both ways | before results |
| 4 | 10-12 | "A chain check fails visibly, a bare verdict fails silently" (D4) | overclaim | Recount of failure types: holds for arithmetic claims only; skipped steps pass every format | same day |
| 7 | 10-12 | D8: no adoption of a planted value where the model is weak | design | The true square stood in the attempt above the check; D10 removed it (same answer, now valid) | ~10 h |
| 21 | 10-25 | RESULT_FMT2: "notes in training teach which text to act on" | overclaim | FMT3, registered to attack exactly that: a note before the problem was obeyed 120 of 120 times. What was taught was to skip a trailing bracket | ~1 day |
