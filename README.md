# Quote the instruction

Preprint: [paper.md](paper.md).

Small language models fine-tuned on step-by-step solutions often fail on problems that contain an instruction they
never saw in training: the model drops the unfamiliar step or replaces it with a familiar one. Writing each instruction into the step that carries it out ("Step 2 ('Square it'): 23 x 23 =
529") raised accuracy on held-out problems from 0.63 to 0.91 for Qwen2.5-1.5B and from 0.07 to 0.48 for SmolLM-1.7B.
With a marked decoy note planted in the problem, quoted models obeyed the note in 114 of 120 replies, against at least 33 unquoted (section 6 of the paper).
Each experiment's predictions and scoring were committed before it ran.

Everything behind the numbers is in this repository: the registrations and result notes (`records/`), every model
reply a number is computed from (`replies/`), the code as it ran (`code/`), and the SHA-256 of each file
(`MANIFEST.json`). `python reproduce.py check` re-scores the replies and recomputes every number in the paper and in
this README. It needs Python 3 and nothing else, and makes no model calls.

Version 1.1.0 adds these files, a related-work section and four registered controls, and corrects five statements of
version 1.0.1 ([CHANGELOG.md](CHANGELOG.md)). Questions: futurisminstitute@gmail.com.

Cite with the metadata in [CITATION.cff](CITATION.cff). The text is licensed CC BY 4.0 ([LICENSE](LICENSE)).
