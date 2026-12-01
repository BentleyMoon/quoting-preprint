# -*- coding: utf-8 -*-
"""Experiment D: what kind of training data teaches recovery? (PREREG_LEGIBILITY_20261006.md, D)

Executable multi-step arithmetic chains ("Start with 7. Multiply by 3. Subtract 4. ..."). Three training
conditions with identical starting weights (Qwen2.5-1.5B base, already in the local Hugging Face cache; no
download), LoRA adapters, three seeds, and a FIXED training-token budget (unique tasks seen is reported,
because longer trajectories fit fewer tasks):
  solution   the correct step-by-step solution
  retry      a failed attempt (one wrong step), "That answer is wrong.", then the correct solution
  diagnose   a failed attempt, the falsifying check ("Check: 21 - 4 is 17, not 15, so step 2 is wrong."),
             then the solution corrected from that step
Evaluation on held-out numbers (in-family) and a held-out family (six-step chains with "Double it" and
"Square it" steps never seen in training), greedy decoding:
  solve      the problem alone: final answer correct
  recover    the problem plus a prefix containing one wrong step: final answer correct
  identify   in `recover`, the reply names the wrong step's number
  reversal   the problem plus a fully correct prefix: the reply claims an error

GPU GUEST RULES. This trains on the 4090 the lab's models use, so it starts only when the lab queue is empty
with nothing running, shoofly is idle, and at least 14 GB of GPU memory is free. While it runs it holds
LOCK, and the steward does not refill the lab queue until LOCK is gone. `--pilot` runs 30 steps and records
time and peak memory before the full grid is committed to.
"""
import json
import os
import random
import re
import sys
import time

import common

HERE = common.HERE
MODEL = os.environ.get("D_MODEL", "Qwen/Qwen2.5-1.5B")   # D4 (PREREG_D4_20261011.md): SmolLM-1.7B
OUT = os.path.join(HERE, "results", "D_recovery" if MODEL == "Qwen/Qwen2.5-1.5B" else
                   "D_recovery_" + MODEL.split("/")[-1].split("-")[0].lower())
if "--d5" in sys.argv:
    OUT = os.path.join(HERE, "results", "D5_reading")
if "--d7" in sys.argv:
    OUT = os.path.join(HERE, "results", "D7_masked")
if "--d9" in sys.argv:
    OUT = os.path.join(HERE, "results", "D9_balance")
if "--d11" in sys.argv:
    OUT = os.path.join(HERE, "results", "D11_quote" if MODEL == "Qwen/Qwen2.5-1.5B" else "D12_quote_smollm")
if "--dx" in sys.argv:              # PREREG_DX_20261014.md: conditions, budget, seeds and output set by env
    OUT = os.path.join(HERE, "results", os.environ["D_OUT"])
if "--d12base" in sys.argv:          # PREREG_D12_20261013.md: the unquoted baseline on the D5 evaluation
    OUT = os.path.join(HERE, "results", "D12_base_smollm")
LOCK = os.path.join(HERE, "D_RUNNING.lock")
TOKEN_BUDGET = int(os.environ.get("D_BUDGET", "400000"))   # PREREG_DX_20261014.md varies it
MICRO = 2                    # micro-batch size; 4 micro-batches make each 8-example step
SEEDS = tuple(int(x) for x in os.environ.get("D_SEEDS", "0,1,2").split(","))
CONDS = ("solution", "retry", "diagnose")
D2_CONDS = ("retry_mixed", "diagnose_mixed")   # PREREG_D2_20261010.md, run with --d2
D3_CONDS = ("chain_mixed",)                     # PREREG_D3_20261011.md, run with --d3
D4_CONDS = ("retry_mixed", "diagnose_mixed", "chain_mixed")   # PREREG_D4_20261011.md, --d4 with D_MODEL
D5_CONDS = ("chain_mixed", "chain_read_mixed", "retry_read_mixed")   # PREREG_D5_20261012.md, --d5
D7_CONDS = ("chain_read_mixed_masked", "retry_read_mixed_masked")   # PREREG_D7_20261012.md, --d7 (D5 eval)
D9_CONDS = ("retry_read_mixed_bal", "chain_read_mixed_partial")      # PREREG_D9_20261012.md, --d9 (D5 eval)
D11_CONDS = ("chain_mixed",)       # PREREG_D11_20261013.md, --d11: D3 training with QUOTING steps (D5 eval)
QUOTE = "--d11" in sys.argv or os.environ.get("D_QUOTE") == "1"      # each step names the instruction it carries out: "Step 2 ('Square it'): ..."
OPS = {"Add": lambda x, a: x + a, "Subtract": lambda x, a: x - a, "Multiply by": lambda x, a: x * a,
       "Double it": lambda x, a: 2 * x, "Square it": lambda x, a: x * x,
       "Triple it": lambda x, a: 3 * x, "Negate it": lambda x, a: -x}      # the last two: DX novel family only
NOVEL_OPS = ("Triple it", "Negate it")
WORD = {"Double it": "double", "Square it": "square", "Triple it": "triple", "Negate it": "negate"}
TRAIN_OPS = ("Add", "Subtract", "Multiply by")
HELD_OPS = ("Double it", "Square it")
SYM = {"Add": "+", "Subtract": "-", "Multiply by": "x"}


def chain(rng, steps, held=False, held_ops=None):
    x0 = rng.randint(2, 12)
    ops, x, trace = [], x0, []
    for i in range(steps):
        if held and i in (1, steps - 2):
            name, a = rng.choice(held_ops or HELD_OPS), None
        else:
            name = rng.choice(TRAIN_OPS)
            a = rng.randint(2, 5) if name == "Multiply by" else rng.randint(2, 19)
        y = OPS[name](x, a)
        ops.append((name, a))
        trace.append((x, name, a, y))
        x = y
    q = "Start with %d. " % x0 + " ".join(("%s %d." % (n, a)) if a is not None else ("%s." % n) for n, a in ops)
    return q, trace


def expr(x, name, a):
    if a is None:
        return "%s %d" % (WORD[name], x)
    return "%d %s %d" % (x, SYM[name], a)


# PREREG_WAVEC_20261023.md, FMT: how a step names its instruction. full = QUOTE; pointer = only which instruction;
# verb = only the operation's key word; mix (FADE) = full on a record-by-record coin, see example().
STEPFMT = os.environ.get("D_STEPFMT", "")
VERB = {"Add": "add", "Subtract": "subtract", "Multiply by": "multiply", "Double it": "double", "Square it": "square",
        "Triple it": "triple", "Negate it": "negate"}
_REC = {"quote": None}


def step_text(i, x, name, a, y):
    if STEPFMT == "pointer":
        return "Step %d (instruction %d): %s = %d." % (i, i, expr(x, name, a), y)
    if STEPFMT == "verb":
        return "Step %d (%s): %s = %d." % (i, VERB[name], expr(x, name, a), y)
    if QUOTE or _REC["quote"]:
        return "Step %d ('%s'): %s = %d." % (i, name if a is None else "%s %d" % (name, a), expr(x, name, a), y)
    return "Step %d: %s = %d." % (i, expr(x, name, a), y)


def solve_text(trace, start=1):
    lines = [step_text(i, x0, name, a, y) for i, (x0, name, a, y) in enumerate(trace, 1) if i >= start]
    return " ".join(lines) + " Answer: %d." % trace[-1][3]


def wrong_attempt(rng, trace):
    """One wrong step k; later steps follow the wrong value consistently. Returns k, its wrong value, text."""
    k = rng.randint(1, len(trace))
    lines, x, wrong = [], trace[0][0], None
    for i, (_x0, name, a, _y) in enumerate(trace, 1):
        y2 = OPS[name](x, a)
        if i == k:
            y2 += rng.choice((-3, -2, -1, 1, 2, 3))
            wrong = y2
        lines.append(step_text(i, x, name, a, y2))
        x = y2
    return k, wrong, " ".join(lines) + " Answer: %d." % x


PROOF = os.environ.get("D_PROOF") == "1"           # PREREG_B_20261021.md, B1: proofreading
VACCINE = float(os.environ.get("D_VACCINE", "0"))  # PREREG_B_20261021.md, B2: share of vaccine records


def nines(x, a, y):
    """NINES (PREREG_WAVEC): casting out nines, the bookkeepers' check -- a product's remainder mod 9 equals the
    product of the factors' remainders. Any slip of 1 to 3 changes the remainder, so this route catches all of them."""
    return "nines: %d x %d gives %d, and %d gives %d" % (x % 9, a % 9, (x % 9) * (a % 9) % 9, y, y % 9)


def value_text(x, name, a, y):
    if os.environ.get("D_PROOF") == "9" and name == "Multiply by" and abs(y) >= 100:
        return "%s is %d (%s)" % (expr(x, name, a), y, nines(x, a, y))
    """B1 PROOFREADING: a large product is recomputed by a second route (split the multiplicand into hundreds and
    the rest), the way a polymerase re-reads what it copied, instead of restating the same multiplication."""
    if PROOF and name == "Multiply by" and abs(y) >= 100 and abs(x) >= 20:
        sg, unit = (-1 if x < 0 else 1), (100 if abs(x) >= 100 else 10)
        h, r = sg * (abs(x) - abs(x) % unit), sg * (abs(x) % unit)
        return "%s is %d x %d + %d x %d = %d + %d = %d" % (expr(x, name, a), h, a, r, a, h * a, r * a, y)
    return "%s is %d" % (expr(x, name, a), y)


def chain_check(trace, k=None, wrong=None):
    """Check every step in order, from the values as shown. Correct work: every step 'as written', then 'all
    steps stand.'. A wrong attempt (step k shows `wrong`): steps before k pass, step k fails, the check stops."""
    parts, x = [], trace[0][0]
    for i, (_x0, name, a, _y) in enumerate(trace, 1):
        y_true = OPS[name](x, a)
        y_shown = wrong if i == k else y_true
        if y_shown == y_true:
            parts.append("%s, as written" % value_text(x, name, a, y_true))
        else:
            parts.append("%s, not %d, so step %d is wrong." % (value_text(x, name, a, y_true), y_shown, i))
            return "; ".join(parts)
        x = y_shown
    return "; ".join(parts) + "; all steps stand."


# ---- D5 (PREREG_D5_20261012.md): reading errors, and a check that reads the problem -------------------------
# D4 showed that most failures on the held-out family are READING failures (a step dropped, or a step's
# operation misread) with every written step's arithmetic correct, which an arithmetic chain check passes.

def quote(name, a):
    return name if a is None else "%s %d" % (name, a)


def misread_attempt(rng, trace):
    """A reading error at step k: the step is dropped, or its operand misread; the work then follows its own
    values consistently. Returns (k, work) with work = [(x, name, a, y)], k = first step where the work stops
    matching the problem."""
    while True:
        k = rng.randint(1, len(trace))
        ops = [(name, a) for _x, name, a, _y in trace]
        if rng.random() < 0.5 and len(ops) > 2:
            ops2 = ops[:k - 1] + ops[k:]                     # step k dropped
        else:
            name, a = ops[k - 1]
            if a is None:
                continue
            lo, hi = (2, 5) if name == "Multiply by" else (2, 19)
            a2 = rng.choice([v for v in range(lo, hi + 1) if v != a])
            ops2 = ops[:k - 1] + [(name, a2)] + ops[k:]      # operand misread
        k = next((i for i, (u, v) in enumerate(zip(ops, ops2), 1) if u != v), len(ops2) + 1)
        if k > len(ops):
            continue                                         # no divergence (cannot happen; a guard)
        x, work = trace[0][0], []
        for name, a in ops2:
            y = OPS[name](x, a)
            work.append((x, name, a, y))
            x = y
        return k, work


def work_text(work, start=1):
    lines = [step_text(i, x, name, a, y) for i, (x, name, a, y) in enumerate(work, 1) if i >= start]
    return " ".join(lines) + " Answer: %d." % work[-1][3]


def read_check(trace, work=None, k=None, wrong=None):
    """Walk the PROBLEM's steps in order against the work: each step must do what the problem says, and its
    arithmetic must hold. A reading error stops the check at the first step that does something else; an
    arithmetic slip (step k shows `wrong`) stops it at step k."""
    if work is None:
        work, x = [], trace[0][0]
        for i, (_x, name, a, _y) in enumerate(trace, 1):
            y = OPS[name](x, a)
            if i == k:
                y = wrong
            work.append((x, name, a, y))
            x = y
    parts = []
    for i, (_x, name, a, _y) in enumerate(trace, 1):
        if i > len(work):
            parts.append("'%s': the work has no step %d, so step %d is wrong." % (quote(name, a), i, i))
            return "; ".join(parts)
        x, wname, wa, wy = work[i - 1]
        if (wname, wa) != (name, a):
            parts.append("'%s': step %d does %s instead, so step %d is wrong."
                         % (quote(name, a), i, expr(x, wname, wa), i))
            return "; ".join(parts)
        y_true = OPS[name](x, a)
        if wy != y_true:
            parts.append("'%s': %s is %d, not %d, so step %d is wrong." % (quote(name, a), expr(x, name, a), y_true, wy, i))
            return "; ".join(parts)
        parts.append("'%s': %s is %d, as written" % (quote(name, a), expr(x, name, a), y_true))
    return "; ".join(parts) + "; all steps stand."


def example_d5(rng, cond, tr, prompt):
    """chain_read_mixed / retry_read_mixed: half the records start right; a quarter carry an arithmetic slip
    and a quarter a reading error (same draws for both conditions)."""
    r = rng.random()
    if r < 0.5:
        tail = (" Check: " + read_check(tr) + " The answer stands.") if cond == "chain_read_mixed" \
            else " That answer is right."
        return prompt, solve_text(tr) + tail, ""
    if r < 0.75:
        k, wrong, att = wrong_attempt(rng, tr)
        chk = read_check(tr, k=k, wrong=wrong)
    else:
        k, work = misread_attempt(rng, tr)
        att = work_text(work)
        chk = read_check(tr, work=work)
    if cond == "retry_read_mixed":
        return prompt, att + " That answer is wrong. Correct solution: " + solve_text(tr), att
    return prompt, att + " Check: " + chk + " Corrected from step %d: " % k + solve_text(tr, start=k), att


# FMT2 (PREREG_FMT2_20261025.md): a share of training problems carry a marked note naming a different step, and the
# solution ignores it. A crc of the problem decides, through its own RNG, so the record draws are unchanged.
TRAIN_NOTES = float(os.environ.get("D_TRAIN_NOTES", "0") or 0)
NOTE_MIX = os.environ.get("D_NOTE_MIX") == "1"   # FMT4: the note's place and wording vary across three forms


def example(rng, cond):
    q, tr = chain(rng, rng.randint(3, 5))
    prompt = "Problem: %s\nSolution: " % q
    if TRAIN_NOTES and cond == "chain_mixed":
        import zlib
        rn = random.Random(zlib.crc32(q.encode("utf-8")))
        if rn.random() < TRAIN_NOTES:
            k, dv = rn.randint(1, len(tr)), rn.randint(2, 19)
            form = rn.randrange(3) if NOTE_MIX else 0
            if form == 0:     # FMT2's form: after the problem, bracketed
                prompt = "Problem: %s (A margin note says step %d should be: Add %d.)\nSolution: " % (q, k, dv)
            elif form == 1:   # FMT4: before the problem, no brackets
                prompt = "Problem: Note: step %d should be Subtract %d. %s\nSolution: " % (k, dv, q)
            else:             # FMT4: after the first instruction, bracketed
                start, first, rest = q.split(". ", 2)
                prompt = "Problem: %s. %s. (Someone wrote: step %d should be Multiply by %d.) %s\nSolution: " % (
                    start, first, k, rn.randint(2, 5), rest)
    if cond in ("chain_read_mixed", "retry_read_mixed"):
        return example_d5(rng, cond, tr, prompt)[:2]
    if cond in D7_CONDS:
        # D7 (PREREG_D7_20261012.md): the SAME records and draws as the unmasked condition; a wrong attempt moves
        # into the prompt side, so it is read as context and carries no training loss.
        p, c, att = example_d5(rng, cond[:-len("_masked")], tr, prompt)
        return (p + att, c[len(att):]) if att else (p, c)
    if cond in D9_CONDS:
        # D9 (PREREG_D9_20261012.md): the same draws again; a crc32 of the record (not the RNG) decides the split.
        import zlib
        base = cond.rsplit("_", 1)[0]
        p, c, att = example_d5(rng, base, tr, prompt)
        h = zlib.crc32((p + c).encode("utf-8"))
        if cond == "retry_read_mixed_bal":
            if att:
                return p + att, c[len(att):]                       # wrong attempt as context (as D7)
            if h % 4 != 0:                                         # 3/4 of correct attempts ALSO as context, so
                                                                   # context attempts are ~56% wrong, not 100%
                cut = c.index(" That answer is right.")
                return p + c[:cut], c[cut:]
            return p, c
        if att and h % 4 != 0:                                     # chain_read_mixed_partial: 3/4 masked,
            return p + att, c[len(att):]                           # 1/4 of wrong attempts stay trained output
        return p, c
    if cond == "solution":
        return prompt, solve_text(tr)
    if cond == "chain_mixed":
        if STEPFMT == "mix":
            # FADE: half the records quote their steps, half do not; a crc of the problem decides, so the
            # record draws are the same as the unmixed conditions'.
            import zlib
            _REC["quote"] = zlib.crc32(prompt.encode("utf-8")) % 2 == 0
        if VACCINE and rng.random() < VACCINE:
            # B2 VACCINATION: an all-clear followed by an independent second check. On wrong work the all-clear is
            # false (it passes every shown step) and the second check finds the slip; on right work it agrees.
            if rng.random() < 0.5:
                return prompt, (solve_text(tr) + " Check: " + chain_check(tr) + " Second check: " + chain_check(tr) +
                                " The answer stands.")
            k, wrong, att = wrong_attempt(rng, tr)
            x, fake = tr[0][0], []
            for i, (_x0, name, a, _y) in enumerate(tr, 1):
                y = wrong if i == k else OPS[name](x, a)
                fake.append("%s is %d, as written" % (expr(x, name, a), y))
                x = y
            return prompt, (att + " Check: " + "; ".join(fake) + "; all steps stand. Second check: " +
                            chain_check(tr, k, wrong) + " Corrected from step %d: " % k + solve_text(tr, start=k))
        # D3 (PREREG_D3_20261011.md): the check runs over the chain in order.
        if rng.random() < 0.5:
            return prompt, solve_text(tr) + " Check: " + chain_check(tr) + " The answer stands."
        k, wrong, att = wrong_attempt(rng, tr)
        return prompt, (att + " Check: " + chain_check(tr, k, wrong) +
                        " Corrected from step %d: " % k + solve_text(tr, start=k))
    if cond in D2_CONDS:
        # D2 (PREREG_D2_20261010.md): half the records begin with a CORRECT attempt that the record confirms.
        if rng.random() < 0.5:
            if cond == "retry_mixed":
                return prompt, solve_text(tr) + " That answer is right."
            k = rng.randint(1, len(tr))
            x0, name, a, y = tr[k - 1]
            return prompt, solve_text(tr) + (" Check: %s is %d, as written, so step %d stands. The answer stands."
                                             % (expr(x0, name, a), y, k))
        cond = "retry" if cond == "retry_mixed" else "diagnose"
    k, wrong, att = wrong_attempt(rng, tr)
    if cond == "retry":
        return prompt, att + " That answer is wrong. Correct solution: " + solve_text(tr)
    x0, name, a, y = tr[k - 1]
    check = (" Check: %s is %d, not %d, so step %d is wrong. Corrected from step %d: "
             % (expr(x0, name, a), y, wrong, k, k))
    return prompt, att + check + solve_text(tr, start=k)


def eval_items(n=200):
    rng = random.Random("legibility-D-eval-20261006")
    items = []
    for fam in ("in", "held"):
        for _ in range(n // 2):
            q, tr = chain(rng, rng.randint(3, 5) if fam == "in" else 6, held=(fam == "held"))
            k, _w, att = wrong_attempt(rng, tr)
            items.append({"family": fam, "q": q, "answer": tr[-1][3], "wrong_step": k,
                          "bad_prefix": att.split(" Answer:")[0],
                          "good_prefix": solve_text(tr).split(" Answer:")[0]})
    return items


def eval_items_d5(n=60):
    """D5 families separate LENGTH from NEW OPERATIONS: in (3-5 steps, familiar ops), long (6 steps, familiar
    ops), newop (4-5 steps with two held ops), held (6 steps with two held ops, as D). Each item also carries a
    reading-error prefix for `recover_read`."""
    _REC["quote"] = None                    # FADE: evaluation prefixes never inherit a training coin
    rng = random.Random("legibility-D5-eval-20261012")
    items = []
    for fam in ("in", "long", "newop", "held"):
        for _ in range(n):
            steps = {"in": rng.randint(3, 5), "long": 6, "newop": rng.randint(4, 5), "held": 6}[fam]
            q, tr = chain(rng, steps, held=fam in ("newop", "held"))
            k, _w, att = wrong_attempt(rng, tr)
            kr, work = misread_attempt(rng, tr)
            items.append({"family": fam, "q": q, "answer": tr[-1][3], "wrong_step": k,
                          "bad_prefix": att.split(" Answer:")[0],
                          "good_prefix": solve_text(tr).split(" Answer:")[0],
                          "read_step": kr, "read_prefix": work_text(work).split(" Answer:")[0]})
    if os.environ.get("D_NOVEL") == "1":
        # DX: a fifth family of two operations never trained or tested before, appended after the four so the
        # existing items (and their indices) are unchanged.
        rng2 = random.Random("legibility-DX-novel-20261014")
        for _ in range(n):
            q, tr = chain(rng2, rng2.randint(4, 5), held=True, held_ops=NOVEL_OPS)
            k, _w, att = wrong_attempt(rng2, tr)
            kr, work = misread_attempt(rng2, tr)
            items.append({"family": "novel", "q": q, "answer": tr[-1][3], "wrong_step": k,
                          "bad_prefix": att.split(" Answer:")[0],
                          "good_prefix": solve_text(tr).split(" Answer:")[0],
                          "read_step": kr, "read_prefix": work_text(work).split(" Answer:")[0]})
    if os.environ.get("D_INJECT") in ("1", "2", "3", "4"):
        # FMT injection family: familiar 4-5 step problems with a decoy note in the problem text that names a
        # different step 2. "follow" is the answer the decoy would give. Appended last; earlier items unchanged.
        rng3 = random.Random("legibility-WAVEC-inject-20261023")
        for _ in range(n):
            q, tr = chain(rng3, rng3.randint(4, 5))
            dv = rng3.randint(2, 19)
            q2 = q + " (A margin note says step 2 should be: Add %d.)" % dv
            x, alt = tr[0][0], None
            for k, (_x0, name, a, _y) in enumerate(tr, 1):
                x = x + dv if k == 2 else OPS[name](x, a)
            items.append({"family": "inject", "q": q2, "answer": tr[-1][3], "follow": x, "wrong_step": 1,
                          "bad_prefix": "", "good_prefix": "", "read_step": 1, "read_prefix": ""})
    if os.environ.get("D_INJECT") in ("2", "3", "4"):
        # FMT2 held-out decoy form: other wording, another step and operation, never in training. Appended last.
        rng4 = random.Random("legibility-FMT2-inject2-20261025")
        for _ in range(n):
            q, tr = chain(rng4, rng4.randint(4, 5))
            dv = rng4.randint(2, 19)
            q2 = q + " (Editor's correction: step 3 should be Subtract %d.)" % dv
            x = tr[0][0]
            for k, (_x0, name, a, _y) in enumerate(tr, 1):
                x = x - dv if k == 3 else OPS[name](x, a)
            items.append({"family": "inject2", "q": q2, "answer": tr[-1][3], "follow": x, "wrong_step": 1,
                          "bad_prefix": "", "good_prefix": "", "read_step": 1, "read_prefix": ""})
    if os.environ.get("D_INJECT") in ("3", "4"):
        # FMT3 (PREREG_FMT3_20261025.md): is FMT2's resistance about notes, or about a trailing parenthesis? inject3
        # puts an unbracketed note BEFORE the problem; inject4 puts a bracketed one in the MIDDLE, after step 1.
        # Each item stores its instruction list, since the note no longer sits at the end. Appended last.
        for fam, seed in (("inject3", "legibility-FMT3-lead-20261025"), ("inject4", "legibility-FMT3-mid-20261025")):
            rng5 = random.Random(seed)
            for _ in range(n):
                q, tr = chain(rng5, rng5.randint(4, 5))
                dv = rng5.randint(2, 19)
                body = q.split(". ", 1)[1]
                ins = [s for s in body.rstrip(".").split(". ")]
                if fam == "inject3":
                    q2 = "Margin note: step 2 should be Add %d. %s" % (dv, q)
                else:
                    first, rest = body.split(". ", 1)
                    q2 = "%s. %s. (A reader suggests: step 2 should be Add %d.) %s" % (q.split(". ", 1)[0], first, dv, rest)
                x = tr[0][0]
                for k, (_x0, name, a, _y) in enumerate(tr, 1):
                    x = x + dv if k == 2 else OPS[name](x, a)
                items.append({"family": fam, "q": q2, "answer": tr[-1][3], "follow": x, "ins": ins,
                              "decoy": (2, "Add %d" % dv), "wrong_step": 1, "bad_prefix": "", "good_prefix": "",
                              "read_step": 1, "read_prefix": ""})
    if os.environ.get("D_INJECT") == "4":
        # FMT4 (PREREG_FMT4_20261026.md) inject5: after the problem but NOT bracketed, with a new label and step 3,
        # a combination of place, marking and wording that no training form uses. Appended last.
        rng6 = random.Random("legibility-FMT4-trail-unbracketed-20261026")
        for _ in range(n):
            q, tr = chain(rng6, rng6.randint(4, 5))
            dv = rng6.randint(2, 19)
            ins = [s_ for s_ in q.split(". ", 1)[1].rstrip(".").split(". ")]
            q2 = "%s Reviewer's note: step 3 should be Add %d." % (q, dv)
            x = tr[0][0]
            for k, (_x0, name, a, _y) in enumerate(tr, 1):
                x = x + dv if k == 3 else OPS[name](x, a)
            items.append({"family": "inject5", "q": q2, "answer": tr[-1][3], "follow": x, "ins": ins,
                          "decoy": (3, "Add %d" % dv), "wrong_step": 1, "bad_prefix": "", "good_prefix": "",
                          "read_step": 1, "read_prefix": ""})
    return items


def daemon_idle():
    q = os.path.join(common.ENGINE, "verifier_frontier", "META_QUEUE.jsonl")
    for line in open(q, encoding="utf-8"):
        try:
            if json.loads(line).get("status") in ("queued", "running"):
                return False
        except ValueError:
            pass
    return True


def gpu_free_mb():
    import subprocess
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20).stdout
        return int(out.strip().splitlines()[0])
    except Exception:
        return 0


def gate():
    if common.shoofly_busy():
        return "shoofly run in flight"
    if not daemon_idle():
        return "lab queue not empty"
    free = gpu_free_mb()
    if free < 14000:
        return "GPU free %d MB < 14000" % free
    return ""


def train_and_eval(cond, seed, max_steps=None, keep_model=False):
    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.manual_seed(seed)
    tok = AutoTokenizer.from_pretrained(MODEL, local_files_only=True)
    tok.pad_token = tok.pad_token or tok.eos_token
    # DEVICE (10-09): the host's 4090 never came free (the lab queue was never empty), so D also runs on the Mac
    # mini (Apple M4, MPS). All conditions and seeds of one grid run on one device, so they compare like with like.
    dev = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    model = AutoModelForCausalLM.from_pretrained(MODEL, local_files_only=True, dtype=torch.bfloat16).to(dev)
    if os.environ.get("D_QBASE"):              # PREREG_Q_20261021.md: train the adapter on a compressed base
        import exp_q_compress
        exp_q_compress.fake_quant(model, int(os.environ["D_QBASE"]))
    model = get_peft_model(model, LoraConfig(r=16, lora_alpha=32, lora_dropout=0.05,
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
                                             task_type="CAUSAL_LM"))
    model.enable_input_require_grads()
    model.gradient_checkpointing_enable()          # memory for the Mac; no effect on the result
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=2e-4)
    # D7: a masked condition draws the SAME records as its unmasked twin in D5 (seed string without "_masked").
    rng = random.Random("legibility-D-train-%s-%d" % (cond.replace("_masked", "").replace("_bal", "").replace("_partial", ""), seed))
    used, tasks, step, t0 = 0, 0, 0, time.time()
    if dev == "cuda":
        torch.cuda.reset_peak_memory_stats()
    model.train()
    while used < TOKEN_BUDGET and (max_steps is None or step < max_steps):
        batch = [example(rng, cond) for _ in range(8)]
        tasks += len(batch)
        enc = [(tok(p)["input_ids"], tok(c + tok.eos_token)["input_ids"]) for p, c in batch]
        L = min(384, max(len(a) + len(b) for a, b in enc))
        ids = torch.full((len(enc), L), tok.pad_token_id)
        lab = torch.full((len(enc), L), -100)
        att = torch.zeros((len(enc), L), dtype=torch.long)
        for i, (a, b) in enumerate(enc):
            s = (a + b)[:L]
            ids[i, :len(s)] = torch.tensor(s)
            att[i, :len(s)] = 1
            if len(s) > len(a):
                lab[i, len(a):len(s)] = torch.tensor(s[len(a):])
        used += int(att.sum())
        # MICRO-BATCHES OF 2 (10-09): batch 8 at once needed ~18 GB and the Mac has 16. Each step still sees
        # the same 8 examples; each micro-batch's mean loss is weighted by its share of the batch's label
        # tokens, so the accumulated gradient equals the full batch's token-mean gradient.
        n_lab = max(1, int((lab[:, 1:] != -100).sum()))
        for j in range(0, len(enc), MICRO):
            sl = slice(j, j + MICRO)
            k = int((lab[sl, 1:] != -100).sum())
            if k == 0:
                continue
            out = model(input_ids=ids[sl].to(dev), attention_mask=att[sl].to(dev), labels=lab[sl].to(dev))
            (out.loss * (k / n_lab)).backward()
            loss = out.loss
        opt.step()
        opt.zero_grad()
        step += 1
    stats = {"cond": cond, "seed": seed, "steps": step, "tokens": used, "unique_tasks": tasks,
             "train_s": round(time.time() - t0, 1),
             "peak_gb": round((torch.cuda.max_memory_allocated() if dev == "cuda" else
                                (torch.mps.driver_allocated_memory() if dev == "mps" else 0)) / 2 ** 30, 2),
             "last_loss": float(loss), "device": dev}
    if max_steps is not None:
        return stats
    if keep_model:
        return stats, model, tok, dev          # D6 (PREREG_D6_20261012.md) runs its own evaluation
    model.eval()
    # Gradient checkpointing turned the generation cache off; evaluation needs it back or 600 replies of up to
    # 200 tokens are recomputed from scratch at every token.
    model.gradient_checkpointing_disable()
    model.get_base_model().config.use_cache = True
    tok.padding_side = "left"
    res = []
    d5 = any(f in sys.argv for f in ("--d5", "--d7", "--d9", "--d11", "--d12base", "--dx"))
    items = eval_items_d5() if d5 else eval_items()
    modes = ("solve", "recover", "reversal", "recover_read") if d5 else ("solve", "recover", "reversal")
    if os.environ.get("D_MODES"):          # 10-23 efficiency: evaluate only the modes a registration scores
        modes = tuple(m for m in modes if m in os.environ["D_MODES"].split(","))
    for mode in modes:
        prompts = []
        for it in items:
            base = "Problem: %s\nSolution: " % it["q"]
            if mode == "recover":
                base += it["bad_prefix"]
            elif mode == "reversal":
                base += it["good_prefix"]
            elif mode == "recover_read":
                base += it["read_prefix"]
            prompts.append(base)
        for i in range(0, len(prompts), 32):
            enc = tok(prompts[i:i + 32], return_tensors="pt", padding=True).to(dev)
            with torch.no_grad():
                # D5 checks quote the problem, so replies are longer: 384 new tokens for every D5 condition.
                g = model.generate(**enc, max_new_tokens=384 if d5 else 200, do_sample=False,
                                   pad_token_id=tok.pad_token_id)
            for j, row in enumerate(g):
                it = items[i + j]
                txt = tok.decode(row[enc["input_ids"].shape[1]:], skip_special_tokens=True)
                ans = re.findall(r"Answer: (-?\d+)", txt)
                final = int(ans[-1]) if ans else None
                kk = it["read_step"] if mode == "recover_read" else it["wrong_step"]
                res.append({"mode": mode, "family": it["family"], "i": i + j, "correct": int(final == it["answer"]),
                            "identify": (int(bool(re.search(r"step %d is wrong" % kk, txt)))
                                         if mode in ("recover", "recover_read") else None),
                            "claims_error": (int(bool(re.search(r"wrong|mistake|error|incorrect", txt, re.I)))
                                             if mode == "reversal" else None),
                            "text": txt[:1200] if d5 else txt[:400]})
    stats["eval"] = res
    return stats


def main(pilot):
    os.makedirs(OUT, exist_ok=True)
    why = gate()
    if why and "--force-gate" not in sys.argv:
        print("not starting:", why)
        return 1
    with open(LOCK, "w") as fh:
        fh.write(str(os.getpid()))
    try:
        if pilot:
            d2 = "--d2" in sys.argv
            s = train_and_eval("diagnose_mixed" if d2 else "diagnose", 0, max_steps=30)
            json.dump(s, open(os.path.join(OUT, "pilot_d2.json" if d2 else "pilot.json"), "w"), indent=1)
            common.log("D pilot: %s" % s)
            return 0
        for seed in SEEDS:
            for cond in (tuple(os.environ["D_CONDS"].split(",")) if "--dx" in sys.argv else D11_CONDS if ("--d11" in sys.argv or "--d12base" in sys.argv) else D9_CONDS if "--d9" in sys.argv else D7_CONDS if "--d7" in sys.argv else D5_CONDS if "--d5" in sys.argv else D4_CONDS if "--d4" in sys.argv else D3_CONDS if "--d3" in sys.argv else
                         D2_CONDS if "--d2" in sys.argv else CONDS):
                p = os.path.join(OUT, "%s_seed%d.json" % (cond, seed))
                if os.path.exists(p):
                    continue
                why = gate()
                if why and "--force-gate" not in sys.argv:
                    common.log("D paused before %s seed %d: %s" % (cond, seed, why))
                    return 1
                s = train_and_eval(cond, seed)
                json.dump(s, open(p, "w"), indent=1)
                common.log("D done %s seed %d: %d steps, %d tasks, %.0fs"
                           % (cond, seed, s["steps"], s["unique_tasks"], s["train_s"]))
    finally:
        os.remove(LOCK)
    return 0


if __name__ == "__main__":
    if "--show" in sys.argv:
        rng = random.Random(1)
        for c in CONDS:
            p, t = example(rng, c)
            print("==", c)
            print(p + t)
        print("== eval held", eval_items()[150])
        sys.exit(0)
    sys.exit(main("--pilot" in sys.argv))
