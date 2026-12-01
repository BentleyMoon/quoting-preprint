# Code

These files are copies of the lab code as it ran. `MANIFEST.json` gives each file's hash.

- `exp_d_recovery.py`: the arithmetic problems, the training records, LoRA training and evaluation for every
  arithmetic experiment in the paper (D2-D12, DX, B, the FMT series). Environment variables choose the model
  (`D_MODEL`), budget (`D_BUDGET`), seeds (`D_SEEDS`), quoting (`D_QUOTE`, `--d11`), label format (`D_STEPFMT`),
  planted notes (`D_TRAIN_NOTES`, `D_NOTE_MIX`, `D_INJECT`) and the novel family (`D_NOVEL`). Each registration in
  `records/` names the settings it used.
- `exp_t_textedit.py`: the word-editing task (T).
- `exp_d6_faithful.py`: D6, which trains through `exp_d_recovery.py` and then writes the check itself, true or
  planted, to see whether the model's correction follows it.
- `common.py`: shared paths and logging.
- `score_inject.py`, `score_slips.py`, `read_results.py`: the scorers used for the result notes. `read_results.py`
  also imports lab modules that are not part of this package; `reproduce.py` does not need it.
- `exp_qc.py`, `score_qc.py`: the four registered controls (`records/PREREG_QC_20261201.md`), not yet run.

The trainer starts only when the lab machine it was written for is idle (`gate()`), so on any other machine run it
with `--force-gate`. Training needs PyTorch, Transformers and PEFT with the base models in the local Hugging Face
cache. The problem generators need only Python 3, which is why `reproduce.py` can rebuild every evaluation problem
without them.
