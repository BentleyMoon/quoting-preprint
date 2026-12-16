# Quote the instruction: writing each instruction into its step reduces misreading in small models

Bentley Moon · ORCID 0009-0003-0053-1661 · futurisminstitute@gmail.com · preprint, 2026-10-28 · version 1.1.0, 2026-12-01

## Abstract

Small language models fine-tuned on step-by-step worked solutions often fail on problems that contain an
instruction they never saw in training. In our setting the model misreads the instruction. It drops the
unfamiliar step or replaces it with a familiar one, while every arithmetic step it does write is correct. We changed
one thing in the training format: each step names the instruction it carries out ("Step 2 ('Square it'): 23 x 23 =
529"); we call this quoting. On held-out problems with two operations absent from training, accuracy rose from 0.63 to 0.91 for
Qwen2.5-1.5B and from 0.07 to 0.48 for SmolLM-1.7B, with no loss on familiar problems.

The gain held on three new seeds (+0.26 and +0.41) and on two operations never trained or tested (+0.16 and
+0.20). Four times the training data without the change did not match it (Qwen: 0.59 unquoted at 1.6M tokens
against 0.91 quoted at 400k; SmolLM: 0.16 against 0.48). On a second task, word-editing chains with two operations
absent from training, quoting raised Qwen's accuracy from 0.09 to 0.33; almost every remaining failure names the
right instruction and carries it out wrongly. With a marked decoy note planted in the problem, quoted Qwen obeyed the note in 114 of 120 replies, against at least 33 unquoted (Section 6).

Each experiment's predictions and scoring were written down and committed before it ran. The models are small and
the tasks synthetic; Section 6 lists the limits.

## 1. Setup

**Task.** Arithmetic chains with exact answers ("Start with 7. Multiply by 3. Subtract 4. ...").
- **Training chains:** 3-5 steps using Add, Subtract and Multiply by.
- **Evaluation families, 60 problems each:**
  - *in*: new problems of the training kind.
  - *long*: 6 steps, familiar operations.
  - *newop*: 4-5 steps containing two of "Double it" / "Square it", which never appear in training.
  - *held*: 6 steps containing two of them.
  - *novel*: "Triple it" / "Negate it", never trained or tested before.

**Training.** Each record is a worked solution followed by a check of every step. Half the records start with a
correct attempt that the check confirms, and half start with one arithmetic slip that the check finds and
corrects (the format of our earlier experiment D3).
- **Models and adapter:** LoRA rank 16 on the attention projections of Qwen2.5-1.5B or SmolLM-1.7B (base models).
- **Budget:** 400,000 training tokens (also 800k and 1.6M in the data experiment), 3 seeds per condition.
- **Evaluation:** greedy decoding, up to 384 new tokens; a reply is correct when its final "Answer: N" is right.

**The change.** The only difference between conditions is how a step is written: "Step 2: 7 x 5 = 35."
(unquoted) or "Step 2 ('Multiply by 5'): 7 x 5 = 35." (quoted). Quoted steps are longer, so under the fixed
token budget the quoted models saw fewer problems (about 1,960 against 2,256 for Qwen).

## 2. What the failures are

On the held family, most wrong answers from unquoted models contain no arithmetic error at all. In the earlier
unquoted runs (D2-D4), among wrong replies to problems containing "Square it", a correct squaring step was missing
in 305 of 350 (Qwen) and 601 of 656 (SmolLM). The model either dropped the step or wrote it as multiplication by a constant ("21 x 2 = 42").

Two tests separate this from a lack of skill:
- **Length is not the main cause.** Qwen solves six-step problems with familiar operations 0.98 of the time.
  SmolLM solves them 0.61 of the time, against 0.07 when they contain the new operations.
- **The model can square.** Given a step already written as "square 45 =", with the true value nowhere in
  context, Qwen computes it correctly 0.90 of the time.

A check that verifies each step's arithmetic cannot see these failures, because the arithmetic it checks is right.

## 3. Results

| solve accuracy (seed means) | in | long | newop | held | all steps present (newop+held) |
|---|---:|---:|---:|---:|---:|
| Qwen2.5-1.5B, unquoted | 0.98 | 0.98 | 0.66 | 0.63 | 0.78 |
| Qwen2.5-1.5B, quoted | 1.00 | 0.98 | 0.92 | 0.91 | 1.00 |
| SmolLM-1.7B, unquoted | 0.90 | 0.61 | 0.21 | 0.07 | 0.51 |
| SmolLM-1.7B, quoted | 0.91 | 0.69 | 0.57 | 0.48 | 0.97 |

**Replication.** On seeds 3-5 the held quoted-minus-unquoted gap was +0.26 (Qwen) and +0.41 (SmolLM), against
+0.27 and +0.41 on seeds 0-2.

**Unseen operations.** On the novel family, quoting added +0.16 (Qwen, 0.77 against 0.61) and +0.20 (SmolLM,
0.41 against 0.21).

**More data (DX).** Held accuracy by training budget:

| | 400k | 800k | 1.6M |
|---|---:|---:|---:|
| Qwen, unquoted | 0.63-0.66 | 0.58 | 0.59 |
| Qwen, quoted | 0.91-0.92 | 0.93 | 0.93 |
| SmolLM, unquoted | 0.07-0.11 | 0.12 | 0.16 |
| SmolLM, quoted | 0.48-0.51 | 0.49 | 0.51 |

**What remains.** For quoted Qwen, 31 of 360 held and newop solve replies were wrong. One left out a familiar
instruction; none dropped or replaced an unfamiliar one. 25 were arithmetic slips, mostly in products above 1,000. The model's own step check passed 24 of 25
of them: the checker shares the solver's arithmetic limit. A check that recomputes each product by a second route
(splitting into tens or hundreds) flagged 20 of 32 such slips (0.62) in a follow-up experiment.

**A second task (T).** Word-editing chains ("Start with: lamp river stone. Reverse the words. Uppercase word
2."), trained on reverse, uppercase, drop, append and swap, and tested on chains containing "Sort the words." and
"Duplicate word N.", which never appear in training. Same model, adapter, budget and seeds.

| solve accuracy (seed means) | in | held |
|---|---:|---:|
| Qwen2.5-1.5B, unquoted | 0.92 | 0.09 |
| Qwen2.5-1.5B, quoted | 0.96 | 0.33 |

**Effect of the storage limit.** On the held-out word edits, unquoted Qwen solved 17 of 180 and quoted Qwen
solved 60 of 180. The logs stop at 500 characters for 2 unquoted and 3 quoted replies. All five were scored
wrong at run time. If both unquoted replies were correct and the three quoted replies remained wrong, the
gain would still be 41 of 180 (22.8 percentage points). These are repeated answers to the same problems
across training seeds.

In 119 of the 120 quoted held failures, every step names the instruction it was given, in order. The error is in
carrying out an operation the model never practised. Quoting mostly fixed "Duplicate word N" (95 to 42 first
errors) and not "Sort the words" (58 to 67). The lower ceiling than in arithmetic (0.33 against 0.91) fits that
reading: the arithmetic operations were familiar procedures under unfamiliar names, and these are new procedures.

**What the label must contain (FMT).** Two seeds per format, same budget. A step label that only points ("Step 2
(instruction 2):") gave 0.57 on held problems, no better than no label (0.66). A one-word verb ("Step 2
(multiply):") gave 0.88, close to the full quote (0.90), but not on the novel operations (0.62 against 0.75). The
gain comes from writing the operation's name beside the work.

## 4. Registered predictions

- **Quoting (D11, D12):** all 8 registered predictions held.
- **Data and generalisation (DX):** 6 of 8 registered checks held. SmolLM's quoted held accuracy did not rise with
  data (predicted at least +0.10 from 400k to 1.6M tokens on seeds 0-2, observed +0.03), and a recipe combining quoting with a problem-reading check and
  masked mistakes scored 0.78 held (predicted at least 0.88).
- **Second task (T):** 2 of 3 held. The miss: unquoted failures were predicted to change the step count, the
  arithmetic signature of misreading, in at least 0.30 of cases. They did in 0.01; in text the misreading shows as a
  wrong edit inside a step that is present.
- **Format (FMT):** 3 of 5 held. Misses: the pointer gave no gain (predicted +0.10), and quoting raised obedience
  to a planted note, which we had predicted it would lower (see Limitations).
- **Corrections:** two explanations written during the work were wrong and are corrected in the record. The
  failures were first attributed to chain length, then to an inability to square.

## 5. Related work

- **Step-by-step formats:** intermediate steps written out in training or prompting are well studied, as
  scratchpads (Nye et al., 2021, arXiv:2112.00114) and chain-of-thought (Wei et al., 2022, arXiv:2201.11903).
- **Checking steps:** checking each step rather than the final answer is studied as process supervision (Lightman
  et al., 2023, arXiv:2305.20050).
- **Re-reading:** giving a model the question twice at inference improves reasoning in large models (RE2; Xu et
  al., EMNLP 2024, arXiv:2309.06275). Quoting is learned in fine-tuning. Each step restates only the instruction it
  carries out, and the restated words stay in the trace, where they can be compared with the problem. The two have
  not been compared directly. Rereading at inference and in training on the same records is registered (Section 7),
  as is a prompt-level test in larger models (QP).
- **Instruction chains:** Chain-of-Instructions fine-tunes models on tasks built from chained instructions, where
  each subtask's output is the next one's input (Hayati et al., AAAI 2025, arXiv:2402.11532). Its training records
  state the instructions only in the prompt. Training on our problems laid out one numbered instruction per line,
  without quotes, is registered.
- **Content against position:** Ebrahimi et al. (2024, arXiv:2408.05506) trace failures of length generalisation in
  transformers to the difficulty of reaching a place in the context by its index, and find that addressing by
  content avoids it. Our label results fit that account. A label holding the operation's name helped and a label
  holding only the instruction's number did not. That work studies parity scratchpads and does not compare labels.
- **Copying mechanisms:** transformers copy earlier tokens through induction heads (Olsson et al., 2022,
  arXiv:2209.11895). A quoted step asks the model to copy the instruction's words forward before acting on them,
  which may explain why the content matters and a bare pointer does not; we did not test the mechanism.
- **Generalising to new instructions:** failure on unseen combinations of familiar parts is the classic finding of
  SCAN (Lake and Baroni, 2018, arXiv:1711.00350). Our unfamiliar operations are new names for procedures the model
  already has, which is the case quoting helps; new procedures (the word-edit task) it helps less.
- **Planted instructions:** text in the input that a model treats as an instruction is studied as indirect prompt
  injection (Greshake et al., 2023, arXiv:2302.12173). Marking which input is data reduces it (spotlighting; Hines et
  al., 2024, arXiv:2403.14720), and so does training a model to rank instructions by their source (Wallace et al.,
  2024, arXiv:2404.13208). Jia et al. (2026, arXiv:2610.24048) compare agents with visible reasoning switched on and
  off; reasoning lowered how often one model family followed injected text and raised it for two other models. Our notes
  are a small, labelled version of that setting, in which the trace format is the thing varied.
- **Adapter:** LoRA is Hu et al. (2021, arXiv:2106.09685).

**What may be new here.** We found no earlier work, in a search of 2026-12-01, that does any of the following:
- trains on worked solutions in which each step names, in quotation marks, the instruction it carries out;
- compares labels that point to the instruction by number, name its operation in one word, or quote it in full,
  under the same budget, and finds that the one-word name comes close to the full quote on the held-out operations but
  falls behind it on operations never trained;
- measures the tradeoff in Section 6. The quoted trace shows which instruction each step followed, so comparing
  it with the problem catches an obeyed note, and the same quoting model obeys planted notes far more often than
  the unquoted one.

## 6. Limitations

- **Scale and task:** two base models of 1.5-1.7B parameters, synthetic English arithmetic and (for one model)
  synthetic word edits, three seeds per condition, and one family of unfamiliar operations plus one novel pair. Instructions here are short and can be
  quoted verbatim; open-ended tasks, long instructions and larger models are untested.
- **Planted instructions:** quoting makes the model follow instruction-like text more faithfully, including text
  that only looks like one. With a marked decoy note in the problem ("A margin note says step 2 should be: Add
  16"), quoted Qwen obeyed it in 114 of 120 replies, against at least 33 unquoted. A reply obeys when it carries
  out the note's step, in place of step 2 (66 replies) or as an extra step (48). In those replies every quote
  matched the arithmetic actually done (2,875 of 2,875 steps), so comparing quotes with the real instruction list
  flagged all 116 wrong answers. That check needs to know which text is the instruction. Quoting records what was
  executed; it does not defend against planted notes. Training on problems whose notes the solution ignores removed the obedience only for
  notes in the trained position: a note after the problem was then ignored (correct 0.99-1.00, also in a new
  wording), but one placed before the problem was obeyed 120 of 120 times. Training notes in three places and
  wordings lowered obedience to a note in a place never trained on to 1 of 120, and to the before-the-problem note
  to 18 of 120. On SmolLM-1.7B, with no notes in training, notes after the problem were passed over and a note
  before it was obeyed in 0.92 of quoted replies (0.63 unquoted). Which notes a model reads at all depends on the
  model and on where the note sits. Across these tests the quote comparison flagged 619 of the 621 wrong replies
  from quoted Qwen models and 220 of the 228 obeyed SmolLM replies.
- **Unequal data:** the quoted condition saw about 13% fewer unique problems under the same token budget, which
  works against it.

## 7. Reproducibility

The repository holds everything behind the numbers in this paper:
- `records/`: the registration written before each experiment, the result note written after it, and the rows of
  the deviations ledger that concern these experiments.
- `replies/`: the text saved for each reply and its original score. Five word-editing replies reached the storage limit.
- `code/`: the problem generator and the training and scoring code as they ran.
- `MANIFEST.json`: the SHA-256 of every file, where each came from in the lab, and the few lines changed in
  copying (internal file paths and process notes).

`python reproduce.py check` regenerates the solve problems from their seeds. It re-scores 34,195 of 34,200 solve replies from text.
For the five word-editing replies at the storage limit it uses the original scores. Other evaluation modes
use saved fields. The script checks file hashes, recomputes the reported results and flags numbers outside
the checked passages and listed exceptions. It runs offline with the Python standard library. Training and evaluation used PyTorch,
Transformers and PEFT on a 16 GB Apple M4 (MPS). Training one adapter on 400k tokens took a median of 31 minutes;
evaluation time was not recorded.

Version 1.1.0 corrects five statements of version 1.0.1 that the recomputation did not support. CHANGELOG.md gives
each one's old and new text. The abstract's numbers are unchanged.

The released data cover none of the four registered follow-up controls. They test whether the gain survives rereading the problem, training
on a list of instructions without quotes, or replacing each quote with filler of equal length. The fourth tests
whether quotes stay faithful under pressure to hide an obeyed note (`records/PREREG_QC_20261201.md`).
