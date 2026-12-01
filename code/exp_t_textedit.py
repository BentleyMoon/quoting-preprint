# -*- coding: utf-8 -*-
"""Experiment T: does quoting the instruction help outside arithmetic? (PREREG_T_20261023.md)

D11/D12 found that writing each instruction into its step ("Step 2 ('Square it'): ...") fixes a reading failure
on unfamiliar operations -- in arithmetic. T moves the same contrast to word-editing chains with exact answers:
  "Start with: lamp river stone. Reverse the words. Uppercase word 2. Append cloud."
Training operations: Reverse the words / Uppercase word N / Drop word N / Append W / Swap words N and M.
Held out of training: "Sort the words." (alphabetical) and "Duplicate word N."
Records are worked solutions only (no checks), each step showing the words after it:
  unquoted  "Step 1: stone river lamp."
  quoted    "Step 1 ('Reverse the words'): stone river lamp."
Training reuses exp_d_recovery.train_and_eval (Qwen2.5-1.5B, LoRA r16, 400k tokens) with its record generator
swapped for this one; evaluation is solve mode, exact match of the final "Answer: ..." line.

  T_QUOTE=1 D_SEEDS=0,1,2 python exp_t_textedit.py
"""
import json
import os
import random
import re
import sys
import time

WORDS = ("lamp river stone cloud apple field mirror garden candle forest window bridge pencil harbor meadow "
         "rocket violin island basket ladder planet saddle tunnel valley orange marble feather lantern compass "
         "kettle pepper silver timber jacket wagon falcon summit button ribbon").split()
TRAIN_OPS = ("reverse", "upper", "drop", "append", "swap")
HELD_OPS = ("sort", "dup")
QUOTE = os.environ.get("T_QUOTE") == "1"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results", "T_quote" if QUOTE else "T_base")


def apply(op, ws):
    name, a = op
    if name == "reverse":
        return ws[::-1]
    if name == "upper":
        return ws[:a - 1] + [ws[a - 1].upper()] + ws[a:]
    if name == "drop":
        return ws[:a - 1] + ws[a:]
    if name == "append":
        return ws + [a]
    if name == "swap":
        i, j = a
        w = list(ws); w[i - 1], w[j - 1] = w[j - 1], w[i - 1]
        return w
    if name == "sort":
        return sorted(ws, key=str.lower)
    if name == "dup":
        return ws[:a] + [ws[a - 1]] + ws[a:]
    raise ValueError(name)


def text(op):
    name, a = op
    if name == "reverse":
        return "Reverse the words"
    if name == "sort":
        return "Sort the words"
    if name == "swap":
        return "Swap words %d and %d" % a
    return {"upper": "Uppercase word %s", "drop": "Drop word %s", "append": "Append %s", "dup": "Duplicate word %s"}[name] % a


def pick(rng, ws, ops):
    while True:
        name = rng.choice(ops)
        n = len(ws)
        if name == "reverse":
            return (name, None)
        if name == "sort" and sorted(ws, key=str.lower) != ws:     # a sort that changes nothing tests nothing
            return (name, None)
        if name in ("upper", "dup"):
            return (name, rng.randint(1, n))
        if name == "drop" and n > 2:
            return (name, rng.randint(1, n))
        if name == "append" and n < 6:
            return (name, rng.choice(WORDS))
        if name == "swap" and n > 1:
            i, j = sorted(rng.sample(range(1, n + 1), 2))
            return (name, (i, j))


def chain(rng, steps, held=False):
    ws = rng.sample(WORDS, 3)
    start, ops, states = list(ws), [], []
    held_at = {1, steps - 2} if held else set()
    for k in range(steps):
        op = pick(rng, ws, HELD_OPS if k in held_at else TRAIN_OPS)
        ws = apply(op, ws)
        ops.append(op); states.append(list(ws))
    q = "Start with: %s. " % " ".join(start) + " ".join(text(o) + "." for o in ops)
    return q, ops, states


def solution(ops, states):
    lines = []
    for k, (op, st) in enumerate(zip(ops, states), 1):
        head = "Step %d ('%s'): " % (k, text(op)) if QUOTE else "Step %d: " % k
        lines.append(head + " ".join(st) + ".")
    return " ".join(lines) + " Answer: %s." % " ".join(states[-1])


def example(rng, cond):
    q, ops, states = chain(rng, rng.randint(3, 5))
    return "Problem: %s\nSolution: " % q, solution(ops, states)


def eval_items(n=60):
    rng = random.Random("legibility-T-eval-20261023")
    items = []
    for fam in ("in", "held"):
        for _ in range(n):
            q, ops, states = chain(rng, rng.randint(3, 5) if fam == "in" else rng.randint(4, 5), held=fam == "held")
            items.append({"family": fam, "q": q, "answer": " ".join(states[-1]), "n_steps": len(ops)})
    return items


def main():
    import torch
    sys.path.insert(0, HERE)
    import exp_d_recovery as D
    D.example = example                     # train_and_eval draws its records from this module's generator
    os.makedirs(OUT, exist_ok=True)
    items = eval_items()
    for seed in D.SEEDS:
        p = os.path.join(OUT, "seed%d.json" % seed)
        if os.path.exists(p):
            continue
        stats, model, tok, dev = D.train_and_eval("textedit", seed, keep_model=True)
        model.eval(); model.gradient_checkpointing_disable(); model.get_base_model().config.use_cache = True
        tok.padding_side = "left"
        if os.environ.get("D_SAVE_ADAPTER") == "1":
            model.save_pretrained(os.path.join(OUT, "adapter_seed%d" % seed))
        rows = []
        prompts = ["Problem: %s\nSolution: " % it["q"] for it in items]
        for i in range(0, len(prompts), 32):
            enc = tok(prompts[i:i + 32], return_tensors="pt", padding=True).to(dev)
            with torch.no_grad():
                g = model.generate(**enc, max_new_tokens=200, do_sample=False, pad_token_id=tok.pad_token_id)
            for j, row in enumerate(g):
                it = items[i + j]
                txt = tok.decode(row[enc["input_ids"].shape[1]:], skip_special_tokens=True)
                m = re.findall(r"Answer: ([^.\n]*)\.", txt)
                rows.append({"family": it["family"], "i": i + j, "correct": int(bool(m) and m[-1].strip() == it["answer"]),
                             "steps_written": len(re.findall(r"Step \d+", txt.split("Answer:")[0])),
                             "n_steps": it["n_steps"], "text": txt[:500]})
        stats["eval"] = rows
        json.dump(stats, open(p, "w"), indent=1)
        print(time.strftime("%m-%d %H:%M:%S"), "T done", "quote" if QUOTE else "base", seed, flush=True)


if __name__ == "__main__":
    if "--show" in sys.argv:
        r = random.Random(3)
        for _ in range(2):
            p, c = example(r, "x"); print(p + c)
        it = [x for x in eval_items() if x["family"] == "held"][0]; print(it)
        sys.exit(0)
    main()
