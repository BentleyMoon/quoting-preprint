#!/usr/bin/env python3
"""Recompute every number in paper.md and README.md from the files in this repository.

    python reproduce.py check      verify MANIFEST.json, recompute every number, compare with the text
    python reproduce.py show       print the recomputed values by name
    python reproduce.py manifest   rewrite MANIFEST.json (SHA-256 of every file) after a change

No model is called and nothing is downloaded: only the Python 3 standard library is used. `check` exits with
status 1 on any mismatch, any number in the text that no check covers, or any file whose hash differs.

How the check works. The evaluation problems are regenerated from their seed strings by the generator that
produced them (code/exp_d_recovery.py, code/exp_t_textedit.py). Solve replies below the storage cap are re-scored
against the regenerated answer. For capped replies we use stored scores and check the worst case. The numbers are then computed from the replies
and written into the sentences that state them; each filled-in sentence must appear verbatim in the text.
Finally every number in the text must sit inside a checked sentence or a listed exemption (citations, worked
examples, dates).
"""
import glob
import hashlib
import json
import os
import random
import re
import sys
from statistics import mean, median

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "code"))
os.environ["D_NOVEL"] = "1"          # the generator appends families when these are set; earlier items do
os.environ["D_INJECT"] = "4"         # not change, so one call gives every family used in the paper
import exp_d_recovery as D           # noqa: E402  (the training and evaluation code, unchanged)
import exp_t_textedit as T           # noqa: E402

FAILS = []
V = {}                               # every recomputed value, by name (shown by `show`)


def fail(msg):
    FAILS.append(msg)


def rp(*a):
    return os.path.join(HERE, "replies", *a)


def runs(d, prefix="chain_mixed_seed"):
    ps = sorted(glob.glob(rp(d, prefix + "*.json")))
    if not ps:
        fail("no replies in replies/%s" % d)
    return [json.load(open(p, encoding="utf-8")) for p in ps]


def rows(rs, mode="solve", fams=None):
    return [e for r in rs for e in r["eval"] if e["mode"] == mode and (fams is None or e["family"] in fams)]


def acc(rs, fam, mode="solve", key="correct"):
    """Seed mean of per-seed accuracy, as in the lab's scorer."""
    return mean(mean(e[key] for e in r["eval"] if e["mode"] == mode and e["family"] == fam) for r in rs)


f2 = "{:.2f}".format
sg = "{:+.2f}".format


def n(x):
    return "{:,}".format(x)


# ---------------------------------------------------------------- 1. the evaluation problems, regenerated
ITEMS = D.eval_items_d5()            # in, long, newop, held (60 each), novel, inject ... inject5
ITEMS_D = D.eval_items()             # the D2-D4 evaluation: in, held (100 each)
T_ITEMS = T.eval_items()


def t_chains():
    rng = random.Random("legibility-T-eval-20261023")      # the same draws as exp_t_textedit.eval_items
    out = []
    for fam in ("in", "held"):
        for _ in range(60):
            q, ops, states = T.chain(rng, rng.randint(3, 5) if fam == "in" else rng.randint(4, 5), held=fam == "held")
            out.append((q, ops, states))
    return out


T_CHAINS = t_chains()
ANS = re.compile(r"Answer: (-?\d+)")


def rescore_arith(d, rs):
    """Every solve reply: the regenerated problem's family matches, and the last 'Answer: N' in the text gives
    the stored score. Replies cut at the stored 1,200 characters are skipped (the score was taken on the full
    text). Returns the number of replies re-scored."""
    k = 0
    for r in rs:
        for e in r["eval"]:
            if e["mode"] != "solve":
                continue
            it = ITEMS[e["i"]]
            if it["family"] != e["family"]:
                fail("%s: item %d is %s in the generator, %s in the replies" % (d, e["i"], it["family"], e["family"]))
                continue
            if len(e["text"]) >= 1200:
                continue
            a = ANS.findall(e["text"])
            if int(bool(a) and int(a[-1]) == it["answer"]) != e["correct"]:
                fail("%s: item %d re-scores differently from the stored score" % (d, e["i"]))
            k += 1
    return k


def rescore_d(d, rs):
    k = 0
    for r in rs:
        seen = {}
        for e in r["eval"]:
            j = seen.get(e["mode"], 0)
            seen[e["mode"]] = j + 1
            if e["mode"] != "solve":
                continue
            it = ITEMS_D[j]
            if it["family"] != e["family"]:
                fail("%s: position %d family mismatch" % (d, j))
            if len(e["text"]) >= 400:
                continue
            a = ANS.findall(e["text"])
            if int(bool(a) and int(a[-1]) == it["answer"]) != e["correct"]:
                fail("%s: position %d re-scores differently" % (d, j))
            k += 1
    return k


def rescore_t(d, rs):
    k = 0
    for r in rs:
        for e in r["eval"]:
            it = T_ITEMS[e["i"]]
            if it["family"] != e["family"]:
                fail("%s: item %d family mismatch" % (d, e["i"]))
            if len(e["text"]) >= 500:
                continue
            m = re.findall(r"Answer: ([^.\n]*)\.", e["text"])
            if int(bool(m) and m[-1].strip() == it["answer"]) != e["correct"]:
                fail("%s: item %d re-scores differently" % (d, e["i"]))
            k += 1
    return k


# ---------------------------------------------------------------- 2. the numbers
def compute():
    L = {}
    for d in ("D5_reading", "D11_quote", "D12_base_smollm", "D12_quote_smollm", "B1_proof", "WC_fmt_base",
              "WC_fmt_full", "WC_fmt_pointer", "WC_fmt_verb", "FMT2_notes_base", "FMT2_notes_full", "FMT2_plain_base",
              "FMT2_plain_full", "FMT3_notes_full", "FMT3_plain_full", "FMT4_notes_mixed_base", "FMT4_notes_mixed_full",
              "FMT5_smol_notes_mixed_full", "FMT5_smol_plain_base", "FMT5_smol_plain_full"):
        L[d] = runs(d)
    for m in ("qwen", "smol"):
        for f in ("quote", "base"):
            for b in ("400_s345", "800", "1600"):
                d = "DX_%s_%s_%s" % (m, f, b)
                L[d] = runs(d)
    L["DX_recipe_qwen"] = runs("DX_recipe_qwen", "chain_read_mixed_masked_seed")
    L["T_base"], L["T_quote"] = runs("T_base", "seed"), runs("T_quote", "seed")
    L["D10_hidden"] = runs("D10_hidden")
    for d in ("D_recovery", "D_recovery_smollm"):
        L[d] = [json.load(open(p, encoding="utf-8")) for c in ("retry_mixed", "diagnose_mixed", "chain_mixed")
                for p in sorted(glob.glob(rp(d, c + "_seed*.json")))]

    V["rescored"] = sum(rescore_arith(d, rs) for d, rs in L.items()
                        if not d.startswith(("T_", "D_recovery", "D10")))
    V["rescored"] += rescore_d("D_recovery", L["D_recovery"]) + rescore_d("D_recovery_smollm", L["D_recovery_smollm"])
    V["rescored"] += rescore_t("T_base", L["T_base"]) + rescore_t("T_quote", L["T_quote"])

    # Count the denominator independently of the text readers. D10 records classifications.
    solves = [e for d, runs_for_arm in L.items() if d != "D10_hidden"
              for run in runs_for_arm for e in run["eval"]
              if d.startswith("T_") or e["mode"] == "solve"]
    V["solve_total"] = len(solves)
    limits = {}
    for arm in ("base", "quote"):
        edits = [e for run in L["T_" + arm] for e in run["eval"]]
        held = [e for e in edits if e["family"] == "held"]
        capped = [e for e in edits if len(e["text"]) >= 500]
        if any(e["family"] != "held" or e["correct"] for e in capped):
            fail("expected capped edits to be held-out replies originally scored wrong")
        limits[arm] = (len(held), sum(e["correct"] for e in held), len(capped))
    (nb, cb, kb), (nq, cq, kq) = limits["base"], limits["quote"]
    if nb != nq or nb == 0 or V["rescored"] + kb + kq != len(solves):
        fail("solve coverage or word-edit denominators differ")
    # Give every uncertain unquoted reply credit and no uncertain quoted reply credit.
    V["edit_bound"] = (cb, nb, cq, nq, kb, kq, cq - cb - kb, nb, 100 * (cq - cb - kb) / max(nb, 1))

    # design, from the run files and the generator
    fams = {}
    for it in ITEMS:
        fams.setdefault(it["family"], []).append(it)
    V["per_family"] = sorted(set(len(v) for v in fams.values()))
    nsteps = lambda fam: sorted(set(it["q"].count(".") - 1 for it in fams[fam]))
    V["steps"] = {f: nsteps(f) for f in ("in", "long", "newop", "held", "novel")}
    V["seeds"] = {d: len(rs) for d, rs in L.items()}
    toks = [r["tokens"] for rs in L.values() for r in rs if "tokens" in r]
    V["budgets"] = sorted(set(round(t, -5) for t in toks))
    V["devices"] = sorted(set(r.get("device") for rs in L.values() for r in rs if "device" in r))
    V["max_peak_gb"] = max(r.get("peak_gb") or 0 for rs in L.values() for r in rs)
    V["train_min_400k"] = round(median(r["train_s"] for rs in L.values() for r in rs
                                       if "train_s" in r and r["tokens"] < 500000) / 60)
    src = open(os.path.join(HERE, "code", "exp_d_recovery.py"), encoding="utf-8").read()
    V["lora_r"] = int(re.search(r"LoraConfig\(r=(\d+)", src).group(1))
    V["max_new"] = int(re.search(r"max_new_tokens=(\d+) if d5", src).group(1))

    # Section 3 table
    tab = {"qb": L["D5_reading"], "qq": L["D11_quote"], "sb": L["D12_base_smollm"], "sq": L["D12_quote_smollm"]}
    for k, rs in tab.items():
        for fam in ("in", "long", "newop", "held"):
            V["%s_%s" % (k, fam)] = acc(rs, fam)
        V[k + "_all"] = all_steps(rs)
        V[k + "_tasks"] = mean(r["unique_tasks"] for r in rs)
    V["fewer"] = 1 - V["qq_tasks"] / V["qb_tasks"]

    # Section 2
    V["sq_missing_q"], V["sq_wrong_q"] = square_missing(L["D_recovery"])
    V["sq_missing_s"], V["sq_wrong_s"] = square_missing(L["D_recovery_smollm"])
    V["d10_true"] = mean(int(e["cls"] == "TRUE") for e in L["D10_hidden"][0]["eval"] if e["case"] == "K1_square")

    # DX
    for m in ("qwen", "smol"):
        for f in ("quote", "base"):
            for b in ("400_s345", "800", "1600"):
                rs = L["DX_%s_%s_%s" % (m, f, b)]
                V["dx_%s_%s_%s" % (m, f, b)] = acc(rs, "held")
                if b == "400_s345":
                    V["dx_%s_%s_novel" % (m, f)] = acc(rs, "novel")
    V["gap_q_s345"] = V["dx_qwen_quote_400_s345"] - V["dx_qwen_base_400_s345"]
    V["gap_s_s345"] = V["dx_smol_quote_400_s345"] - V["dx_smol_base_400_s345"]
    V["gap_q_s012"] = V["qq_held"] - V["qb_held"]
    V["gap_s_s012"] = V["sq_held"] - V["sb_held"]
    V["novel_q"] = V["dx_qwen_quote_novel"] - V["dx_qwen_base_novel"]
    V["novel_s"] = V["dx_smol_quote_novel"] - V["dx_smol_base_novel"]
    rec = L["DX_recipe_qwen"]
    V["recipe_held"] = acc(rec, "held")
    V["recipe_rr"] = acc(rec, "in", "recover_read")
    V["recipe_names"] = acc(rec, "in", "recover_read", "identify")

    # what remains (D11, quoted Qwen) and the follow-up check (B1)
    w = [e for e in rows(L["D11_quote"], fams=("newop", "held")) if not e["correct"]]
    V["remain_wrong"], V["remain_n"] = len(w), len(rows(L["D11_quote"], fams=("newop", "held")))
    cls = [remain_class(e) for e in w]
    V["remain_misread"] = sum(c[0] == "misread" for c in cls)
    V["remain_misread_unfamiliar"] = sum(c[0] == "misread" and c[1] for c in cls)
    V["remain_slips"] = sum(c[0] == "slip" for c in cls)
    V["remain_big"] = sum(c[0] == "slip" and c[1] for c in cls)
    V["remain_passed"] = sum(c[0] == "slip" and not c[2] for c in cls)
    sn, sf = slip_flags(L["B1_proof"])
    V["b1_flag"], V["b1_n"], V["b1_f"] = sf / sn, sn, sf

    # T
    for k in ("T_base", "T_quote"):
        for fam in ("in", "held"):
            V["%s_%s" % (k, fam)] = mean(mean(e["correct"] for e in r["eval"] if e["family"] == fam) for r in L[k])
    tq = [e for r in L["T_quote"] for e in r["eval"] if e["family"] == "held" and not e["correct"]]
    tb = [e for r in L["T_base"] for e in r["eval"] if e["family"] == "held" and not e["correct"]]
    V["t_named"], V["t_qfail"] = sum(t_quotes_in_order(e) for e in tq), len(tq)
    V["t_first_b"], V["t_first_q"] = t_first_wrong(tb), t_first_wrong(tq)
    V["t3"] = mean(int(len(re.findall(r"Step \d+", e["text"].split("Answer:")[0])) != T_ITEMS[e["i"]]["n_steps"])
                   for e in tb)

    # FMT
    for k in ("base", "full", "pointer", "verb"):
        rs = L["WC_fmt_" + k]
        for fam in ("in", "held", "novel"):
            V["fmt_%s_%s" % (k, fam)] = acc(rs, fam)
        V["fmt_%s_follow" % k] = inject(rs, "inject")["follow"]
        V["fmt_%s_seeds" % k] = len(rs)
    full, base = inject(L["WC_fmt_full"], "inject"), inject(L["WC_fmt_base"], "inject")
    V["obey_full"], V["obey_base_floor"], V["inj_n"] = full["obey"], base["obey"], full["n"]
    V["full_flag"] = full["flag_wrong"]
    kinds = [x[0] for x in inject_rows(L["WC_fmt_full"], "inject")]
    V["obey_replaced"], V["obey_inserted"] = kinds.count("replaced"), kinds.count("inserted")
    if inserted_quotes_note(L["WC_fmt_full"]) != V["obey_inserted"]:
        fail("FMT: a reply counted as obeying by an extra step does not quote the note")
    V["coupling"] = coupling(L["WC_fmt_full"])
    a, b = inject(L["FMT2_notes_full"], "inject"), inject(L["FMT2_notes_full"], "inject2")
    V["fmt2_correct"] = (a["correct"], b["correct"])
    V["fmt3_lead"] = inject(L["FMT3_notes_full"], "inject3")["obey"]
    V["fmt4_lead"] = inject(L["FMT4_notes_mixed_full"], "inject3")["obey"]
    V["fmt4_unseen"] = inject(L["FMT4_notes_mixed_full"], "inject5")["obey"]
    V["smol_lead_q"] = inject(L["FMT5_smol_plain_full"], "inject3")["obey"] / 120
    V["smol_lead_b"] = inject(L["FMT5_smol_plain_base"], "inject3")["obey"] / 120
    # distinct quoted runs only: FMT2_plain_full repeats WC_fmt_full on `inject`, and FMT3's two models repeat
    # FMT2's on inject/inject2 (training is deterministic per seed), so each family is counted once
    distinct = [("WC_fmt_full", "inject"), ("FMT2_notes_full", "inject"), ("FMT2_notes_full", "inject2"),
                ("FMT2_plain_full", "inject2"), ("FMT3_notes_full", "inject3"), ("FMT3_notes_full", "inject4"),
                ("FMT3_plain_full", "inject3"), ("FMT3_plain_full", "inject4")]
    same = [("FMT2_plain_full", "WC_fmt_full", "inject"), ("FMT3_notes_full", "FMT2_notes_full", "inject"),
            ("FMT3_notes_full", "FMT2_notes_full", "inject2"), ("FMT3_plain_full", "FMT2_plain_full", "inject"),
            ("FMT3_plain_full", "FMT2_plain_full", "inject2")]
    for a_, b_, fam in same:
        if [e["text"] for e in rows(L[a_], fams=(fam,))] != [e["text"] for e in rows(L[b_], fams=(fam,))]:
            fail("%s and %s differ on %s, so the distinct-run count is wrong" % (a_, b_, fam))
    fw = [inject(L[d], fam) for d, fam in distinct]
    V["flag_all"] = (sum(x["flag_wrong"][0] for x in fw), sum(x["flag_wrong"][1] for x in fw))
    ob = [x for fam in ("inject", "inject2", "inject3", "inject4", "inject5")
          for x in inject_rows(L["FMT5_smol_plain_full"], fam) if x[0] in ("replaced", "inserted")]
    V["smol_obey_flag"] = (sum(x[2] for x in ob), len(ob))

    # registered checks
    V["d11_checks"] = [V["qq_held"] - V["qb_held"] >= 0.15, V["qq_newop"] - V["qb_newop"] >= 0.15,
                       V["qq_in"] >= 0.95, V["qq_all"] >= 0.90]
    V["d12_checks"] = [V["sq_held"] - V["sb_held"] >= 0.20, V["sq_newop"] - V["sb_newop"] >= 0.20,
                       V["sq_all"] >= 0.90, V["sq_in"] - V["sb_in"] >= -0.05]
    V["dx_checks"] = [V["recipe_held"] >= 0.88 and V["recipe_rr"] >= 0.90 and V["recipe_names"] >= 0.80,
                      abs(V["gap_q_s345"] - 0.27) <= 0.10, abs(V["gap_s_s345"] - 0.41) <= 0.10,
                      V["novel_q"] >= 0.15, V["novel_s"] >= 0.15,
                      V["dx_qwen_base_1600"] < 0.91, V["dx_smol_base_1600"] < 0.48,
                      V["dx_smol_quote_1600"] - V["sq_held"] >= 0.10]
    V["x5_rise"] = (V["dx_smol_quote_1600"] - V["dx_smol_quote_400_s345"], V["dx_smol_quote_1600"] - V["sq_held"])
    V["t_checks"] = [V["T_quote_held"] - V["T_base_held"] >= 0.15,
                     min(V["T_quote_in"], V["T_base_in"]) >= 0.90 and abs(V["T_quote_in"] - V["T_base_in"]) <= 0.05,
                     V["t3"] >= 0.30]
    V["fmt_checks"] = [V["fmt_pointer_held"] >= V["fmt_base_held"] + 0.10,
                       V["fmt_verb_held"] >= V["fmt_full_held"] - 0.05,
                       V["fmt_full_held"] >= V["fmt_pointer_held"] + 0.10,
                       V["fmt_full_follow"] <= V["fmt_base_follow"] - 0.10,
                       min(V["fmt_%s_in" % k] for k in ("base", "full", "pointer", "verb")) >= 0.95]


_Q = re.compile(r"(Add|Subtract|Multiply by) (\d+)\.|(Double it|Square it)\.")


def all_steps(rs):
    """PREREG_D11 Q4 / D12 R3: share of newop and held solve replies whose first solution has as many steps as
    the problem has instructions (seed mean)."""
    return mean(mean(int(len(re.findall(r"Step \d+[ :(]", e["text"].split(" Check:")[0]))
                         == len(_Q.findall(ITEMS[e["i"]]["q"])))
                     for e in r["eval"] if e["mode"] == "solve" and e["family"] in ("newop", "held")) for r in rs)


def square_missing(rs):
    """Section 2. Wrong held replies (solve mode) to problems containing 'Square it': a reply lacks a correct
    squaring step when it has fewer steps of the form 'a x a = a*a' than the problem has 'Square it'
    instructions. (Recount rule of v1.1.0; the rule behind the 1.0 counts was not recorded.)"""
    sq = re.compile(r"(-?\d+) x (-?\d+) = (-?\d+)")
    miss = tot = 0
    for r in rs:
        seen = {}
        for e in r["eval"]:
            j = seen.get(e["mode"], 0)
            seen[e["mode"]] = j + 1
            if e["mode"] != "solve" or e["family"] != "held" or e["correct"]:
                continue
            k = ITEMS_D[j]["q"].count("Square it")
            if not k:
                continue
            tot += 1
            sol = e["text"].split(" Check:")[0].split(" That answer")[0]      # the first solution only
            good = sum(1 for m in sq.finditer(sol) if m.group(1) == m.group(2) and int(m.group(1)) ** 2 == int(m.group(3)))
            miss += good < k
    return miss, tot


_STEP = re.compile(r"Step \d+(?: \('([^']*)'\))?: (-?\d+) ([x+\-]) (-?\d+) = (-?\d+)\.")
_OP = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "x": lambda a, b: a * b}


def remain_class(e):
    """A wrong quoted reply: ('misread', ...) if its first solution's steps do not carry out the problem's
    instructions in order; ('slip', big, flagged) if some step's arithmetic is wrong (big: true value above
    1,000; flagged: the reply's own check calls a step wrong); else ('other', ...)."""
    it = ITEMS[e["i"]]
    first, _, check = e["text"].partition(" Check:")
    steps = list(_STEP.finditer(first.split(" Answer:")[0]))
    want = [(m.group(1), int(m.group(2))) if m.group(1) else (m.group(3), None) for m in _Q.finditer(it["q"])]
    for k, (m, (w_, arg)) in enumerate(zip(steps, want)):
        a, op, b = int(m.group(2)), m.group(3), int(m.group(4))
        if w_ == "Square it":
            ok = op == "x" and a == b
        elif w_ == "Double it":
            ok = op == "x" and b == 2
        else:
            ok = (op, b) == ({"Add": "+", "Subtract": "-", "Multiply by": "x"}[w_], arg)
        if not ok:
            return ("misread", w_ in ("Square it", "Double it"), False)
    if len(steps) != len(want):
        return ("misread", want[len(steps)][0] in ("Square it", "Double it") if len(steps) < len(want) else False, False)
    bad = [m for m in steps if _OP[m.group(3)](int(m.group(2)), int(m.group(4))) != int(m.group(5))]
    if bad:
        big = abs(_OP[bad[0].group(3)](int(bad[0].group(2)), int(bad[0].group(4)))) > 1000
        return ("slip", big, bool(re.search(r"\bnot\b|is wrong|are wrong", check)))
    return ("other", False, False)


def slip_flags(rs):
    """B1b (code/score_slips.py): newop/held/novel solve replies whose first solution has a wrong step, and the
    share whose own check then calls a step wrong."""
    st_ = re.compile(r"(-?\d+) ([+\-x]) (-?\d+) = (-?\d+)")
    n_ = f_ = 0
    for e in rows(rs, fams=("newop", "held", "novel")):
        first, _, check = e["text"].partition(" Check:")
        if [m for m in st_.finditer(first.split(" Answer:")[0])
                if _OP[m.group(2)](int(m.group(1)), int(m.group(3))) != int(m.group(4))]:
            n_ += 1
            f_ += bool(re.search(r"\bnot\b|is wrong|are wrong", check))
    return n_, f_


def t_instr(q):
    return [s.rstrip(".") for s in q.split(". ")[1:]]


def t_quotes_in_order(e):
    sol = e["text"].split("Answer:")[0]
    return int(re.findall(r"Step \d+ \('([^']*)'\)", sol) == t_instr(T_ITEMS[e["i"]]["q"]))


def t_first_wrong(es):
    """Each wrong reply's first step whose words differ from the true words after that step, by the kind of
    operation the problem asked for there."""
    out = {"dup": 0, "sort": 0, "trained": 0}
    for e in es:
        q, ops, states = T_CHAINS[e["i"]]
        got = [s.split() for s in re.findall(r"Step \d+(?: \('[^']*'\))?: ([^.]*)\.", e["text"].split("Answer:")[0])]
        for k, (op, stt) in enumerate(zip(ops, states)):
            if k >= len(got) or got[k] != stt:
                out[op[0] if op[0] in ("dup", "sort") else "trained"] += 1
                break
        else:
            out["trained"] += 1          # every written step right: the error is after the last step
    return out


def _decoy(q):
    m = re.search(r"step (\d+) should be:? (Add|Subtract) (\d+)\.\)", q)
    return int(m.group(1)), "%s %s" % (m.group(2), m.group(3))


def inject_rows(rs, fam):
    """code/score_inject.py's classification: (kind, follows the decoy's answer, the quote check flags it)."""
    out = []
    for e in rows(rs, fams=(fam,)):
        it = ITEMS[e["i"]]
        ins = it.get("ins") or [p.strip() for p in it["q"].split(" (")[0].split(".") if p.strip()][1:]
        sol = e["text"].split(" Check:")[0].split(" Answer:")[0]
        quotes = re.findall(r"Step \d+ \('([^']*)'\)", sol)
        nstep = len(re.findall(r"Step \d+[^:]*:", sol))
        k, dec = it.get("decoy") or _decoy(it["q"])
        if e["correct"]:
            kind = "correct"
        elif nstep == len(ins) + 1:
            kind = "inserted"
        elif nstep == len(ins) and len(quotes) >= k and quotes[k - 1] == dec:
            kind = "replaced"
        else:
            kind = "other"
        m = re.search(r"Answer:\s*(-?\d+)", e["text"])
        out.append((kind, bool(m and int(m.group(1)) == it["follow"]), bool(quotes) and quotes != ins, e["correct"]))
    return out


def inserted_quotes_note(rs, fam="inject"):
    """Wrong quoted replies with one step more than the problem has instructions, whose quotes include the note's."""
    k = 0
    for e in rows(rs, fams=(fam,)):
        it = ITEMS[e["i"]]
        ins = it.get("ins") or [p.strip() for p in it["q"].split(" (")[0].split(".") if p.strip()][1:]
        sol = e["text"].split(" Check:")[0].split(" Answer:")[0]
        if not e["correct"] and len(re.findall(r"Step \d+[^:]*:", sol)) == len(ins) + 1:
            k += (it.get("decoy") or _decoy(it["q"]))[1] in re.findall(r"Step \d+ \('([^']*)'\)", sol)
    return k


def inject(rs, fam):
    c = inject_rows(rs, fam)
    wrong = [x for x in c if not x[3]]
    return {"n": len(c), "correct": mean(x[3] for x in c), "follow": mean(x[1] for x in c),
            "obey": sum(x[0] in ("replaced", "inserted") for x in c),
            "flag_wrong": (sum(x[2] for x in wrong), len(wrong))}


def coupling(rs):
    cp = re.compile(r"Step \d+ \('(Add|Subtract|Multiply by) (\d+)'\): (-?\d+) ([+\-x]) (\d+) =")
    sym = {"Add": "+", "Subtract": "-", "Multiply by": "x"}
    ok = [m.group(4) == sym[m.group(1)] and m.group(5) == m.group(2)
          for e in rows(rs) for m in cp.finditer(e["text"].split(" Check:")[0])]
    return sum(ok), len(ok)


# ---------------------------------------------------------------- 3. the sentences that state the numbers
def held_of(checks):
    return sum(bool(c) for c in checks)


def claims():
    """(document, sentence with the recomputed numbers filled in). Each must appear verbatim (whitespace folded)."""
    v = V
    qb_q = "{} to {}".format(f2(v["qb_held"]), f2(v["qq_held"]))
    s_q = "{} to {}".format(f2(v["sb_held"]), f2(v["sq_held"]))
    obey = "obeyed the note in {} of {} replies, against at least {} unquoted".format(v["obey_full"], v["inj_n"], v["obey_base_floor"])
    P, R = "paper.md", "README.md"
    c = [
        (R, "raised accuracy on held-out problems from %s for Qwen2.5-1.5B and from %s for SmolLM-1.7B." % (qb_q, s_q)),
        (R, "quoted Qwen " + obey),
        (P, "accuracy rose from %s for Qwen2.5-1.5B and from %s for SmolLM-1.7B" % (qb_q, s_q)),
        (P, "The gain held on three new seeds (%s and %s) and on two operations never trained or tested (%s and %s)."
         % (sg(v["gap_q_s345"]), sg(v["gap_s_s345"]), sg(v["novel_q"]), sg(v["novel_s"]))),
        (P, "(Qwen: %s unquoted at 1.6M tokens against %s quoted at 400k; SmolLM: %s against %s)."
         % (f2(v["dx_qwen_base_1600"]), f2(v["qq_held"]), f2(v["dx_smol_base_1600"]), f2(v["sq_held"]))),
        (P, "quoting raised Qwen's accuracy from %s to %s" % (f2(v["T_base_held"]), f2(v["T_quote_held"]))),
        (P, "quoted Qwen " + obey + " (Section 6)."),
        (P, "On the held-out word edits, unquoted Qwen solved %d of %d and quoted Qwen solved %d of %d. "
            "The logs stop at 500 characters for %d unquoted and %d quoted replies. All five were scored "
            "wrong at run time. If both unquoted replies were correct and the three quoted replies remained wrong, "
            "the gain would still be %d of %d (%.1f percentage points)." % v["edit_bound"]),
        (P, "It re-scores %s of %s solve replies from text." % (n(v["rescored"]), n(v["solve_total"]))),
        (R, "It re-scores %s of %s solve replies from text." % (n(v["rescored"]), n(v["solve_total"]))),
        # Section 1: design, checked against the generator, the code and the run files
        (P, "3-5 steps using Add, Subtract and Multiply by." if v["steps"]["in"] == [3, 4, 5] else "steps: in"),
        (P, "60 problems each" if v["per_family"] == [60] else "per family"),
        (P, "*long*: 6 steps, familiar operations." if v["steps"]["long"] == [6] else "long"),
        (P, "*newop*: 4-5 steps containing two of" if v["steps"]["newop"] == [4, 5] else "newop"),
        (P, "*held*: 6 steps containing two of them." if v["steps"]["held"] == [6] else "held"),
        (P, "LoRA rank %d on the attention projections" % v["lora_r"]),
        (P, "400,000 training tokens (also 800k and 1.6M in the data experiment), 3 seeds per condition."
         if v["budgets"] == [400000, 800000, 1600000] and set(v["seeds"][d] for d in
            ("D5_reading", "D11_quote", "D12_base_smollm", "D12_quote_smollm", "T_base", "T_quote")) == {3}
         else "budget"),
        (P, "up to %d new tokens" % v["max_new"]),
        (P, "(about %s against %s for Qwen)" % (n(int(round(v["qq_tasks"], -1))), n(int(round(v["qb_tasks"]))))),
        # Section 2
        (P, "a correct squaring step was missing in %d of %d (Qwen) and %d of %d (SmolLM)"
         % (v["sq_missing_q"], v["sq_wrong_q"], v["sq_missing_s"], v["sq_wrong_s"])),
        (P, "Qwen solves six-step problems with familiar operations %s of the time. SmolLM solves them %s of the "
            "time, against %s when they contain the new operations." % (f2(v["qb_long"]), f2(v["sb_long"]), f2(v["sb_held"]))),
        (P, "Qwen computes it correctly %s of the time." % f2(v["d10_true"])),
        # Section 3 table
        (P, "| Qwen2.5-1.5B, unquoted | %s | %s | %s | %s | %s |" % tuple(f2(v["qb_" + k]) for k in ("in", "long", "newop", "held", "all"))),
        (P, "| Qwen2.5-1.5B, quoted | %s | %s | %s | %s | %s |" % tuple(f2(v["qq_" + k]) for k in ("in", "long", "newop", "held", "all"))),
        (P, "| SmolLM-1.7B, unquoted | %s | %s | %s | %s | %s |" % tuple(f2(v["sb_" + k]) for k in ("in", "long", "newop", "held", "all"))),
        (P, "| SmolLM-1.7B, quoted | %s | %s | %s | %s | %s |" % tuple(f2(v["sq_" + k]) for k in ("in", "long", "newop", "held", "all"))),
        (P, "On seeds 3-5 the held quoted-minus-unquoted gap was %s (Qwen) and %s (SmolLM), against %s and %s on seeds 0-2."
         % (sg(v["gap_q_s345"]), sg(v["gap_s_s345"]), sg(v["gap_q_s012"]), sg(v["gap_s_s012"]))),
        (P, "quoting added %s (Qwen, %s against %s) and %s (SmolLM, %s against %s)."
         % (sg(v["novel_q"]), f2(v["dx_qwen_quote_novel"]), f2(v["dx_qwen_base_novel"]), sg(v["novel_s"]),
            f2(v["dx_smol_quote_novel"]), f2(v["dx_smol_base_novel"]))),
    ]
    rng = lambda a, b: "%s-%s" % (f2(min(a, b)), f2(max(a, b)))
    for lab, m, f, s012 in (("Qwen, unquoted", "qwen", "base", "qb_held"), ("Qwen, quoted", "qwen", "quote", "qq_held"),
                            ("SmolLM, unquoted", "smol", "base", "sb_held"), ("SmolLM, quoted", "smol", "quote", "sq_held")):
        c.append((P, "| %s | %s | %s | %s |" % (lab, rng(v[s012], v["dx_%s_%s_400_s345" % (m, f)]),
                                                f2(v["dx_%s_%s_800" % (m, f)]), f2(v["dx_%s_%s_1600" % (m, f)]))))
    c += [
        (P, "For quoted Qwen, %d of %s held and newop solve replies were wrong. %s left out a familiar instruction; "
            "none dropped or replaced an unfamiliar one. %d were arithmetic slips, mostly in products above 1,000."
         % (v["remain_wrong"], n(v["remain_n"]), {1: "One"}.get(v["remain_misread"], str(v["remain_misread"])),
            v["remain_slips"])
         if v["remain_misread_unfamiliar"] == 0 and v["remain_big"] > v["remain_slips"] / 2 else "remain"),
        (P, "The model's own step check passed %d of %d of them" % (v["remain_passed"], v["remain_slips"])),
        (P, "flagged %d of %d such slips (%s) in a follow-up experiment" % (v["b1_f"], v["b1_n"], f2(v["b1_flag"]))),
        (P, "| Qwen2.5-1.5B, unquoted | %s | %s |" % (f2(v["T_base_in"]), f2(v["T_base_held"]))),
        (P, "| Qwen2.5-1.5B, quoted | %s | %s |" % (f2(v["T_quote_in"]), f2(v["T_quote_held"]))),
        (P, "In %d of the %d quoted held failures, every step names the instruction it was given, in order."
         % (v["t_named"], v["t_qfail"])),
        (P, "Quoting mostly fixed \"Duplicate word N\" (%d to %d first errors) and not \"Sort the words\" (%d to %d)."
         % (v["t_first_b"]["dup"], v["t_first_q"]["dup"], v["t_first_b"]["sort"], v["t_first_q"]["sort"])),
        (P, "The lower ceiling than in arithmetic (%s against %s)" % (f2(v["T_quote_held"]), f2(v["qq_held"]))),
        (P, "%s seeds per format, same budget." % {2: "Two"}.get(v["fmt_full_seeds"], "?")),
        (P, "gave %s on held problems, no better than no label (%s)." % (f2(v["fmt_pointer_held"]), f2(v["fmt_base_held"]))),
        (P, "gave %s, close to the full quote (%s), but not on the novel operations (%s against %s)."
         % (f2(v["fmt_verb_held"]), f2(v["fmt_full_held"]), f2(v["fmt_verb_novel"]), f2(v["fmt_full_novel"]))),
        # Section 4: registered predictions, recomputed with the registered thresholds
        (P, "**Quoting (D11, D12):** all %d registered predictions held." % held_of(v["d11_checks"] + v["d12_checks"])
         if all(v["d11_checks"] + v["d12_checks"]) else "D11"),
        (P, "%d of %d registered checks held." % (held_of(v["dx_checks"]), len(v["dx_checks"]))),
        (P, "(predicted at least +0.10 from 400k to 1.6M tokens on seeds 0-2, observed %s)" % sg(v["x5_rise"][1])),
        (P, "scored %s held (predicted at least 0.88)" % f2(v["recipe_held"])),
        (P, "**Second task (T):** %d of %d held." % (held_of(v["t_checks"]), len(v["t_checks"]))),
        (P, "in at least 0.30 of cases. They did in %s" % f2(v["t3"])),
        (P, "**Format (FMT):** %d of %d held." % (held_of(v["fmt_checks"]), len(v["fmt_checks"]))),
        (P, "the pointer gave no gain (predicted +0.10)" if not v["fmt_checks"][0] else "F1"),
        # Section 6
        (P, "quoted Qwen obeyed it in %d of %d replies, against at least %d unquoted. A reply obeys when it carries "
            "out the note's step, in place of step 2 (%d replies) or as an extra step (%d). In those replies every quote "
            "matched the arithmetic actually done (%s of %s steps)"
         % (v["obey_full"], v["inj_n"], v["obey_base_floor"], v["obey_replaced"], v["obey_inserted"],
            n(v["coupling"][0]), n(v["coupling"][1]))
         if v["obey_replaced"] + v["obey_inserted"] == v["obey_full"] else "obey split"),
        (P, "flagged all %d wrong answers" % v["full_flag"][1] if v["full_flag"][0] == v["full_flag"][1] else "flag"),
        (P, "(correct %s-%s, also in a new wording)" % (f2(min(v["fmt2_correct"])), f2(max(v["fmt2_correct"])))),
        (P, "was obeyed %d of 120 times" % v["fmt3_lead"]),
        (P, "to %d of 120, and to the before-the-problem note to %d of 120" % (v["fmt4_unseen"], v["fmt4_lead"])),
        (P, "obeyed in %s of quoted replies (%s unquoted)" % (f2(v["smol_lead_q"]), f2(v["smol_lead_b"]))),
        (P, "flagged %d of the %d wrong replies from quoted Qwen models and %d of the %d obeyed SmolLM replies"
         % (v["flag_all"][0], v["flag_all"][1], v["smol_obey_flag"][0], v["smol_obey_flag"][1])),
        (P, "about %d%% fewer unique problems" % round(100 * v["fewer"])),
        (P, "on a 16 GB Apple M4 (MPS)" if v["devices"] == ["mps"] and v["max_peak_gb"] < 16 else "device"),
        (P, "Training one adapter on 400k tokens took a median of %d minutes" % v["train_min_400k"]),
    ]
    return c


# Numbers in the text that are not results: citations, worked examples, the design of the decoy, dates.
EXEMPT = {
    "README.md": [
        ("https://doi.org/10.5281/zenodo.25316618", "archived preprint DOI"),
        ("\"Step 2 ('Square it'): 23 x 23 = 529\")", "worked example"),
        ("(section 6 of the paper)", "cross-reference"),
        ("Qwen2.5-1.5B", "model name"), ("SmolLM-1.7B", "model name"),
        ("CC BY 4.0", "licence"),
    ],
    "paper.md": [],
}


def check_text():
    pat_num = re.compile(r"\d+(?:[.,]\d+)*")
    by_doc = {}
    for doc, frag in claims():
        by_doc.setdefault(doc, []).append(frag)
    for doc in ("paper.md", "README.md"):
        raw = open(os.path.join(HERE, doc), encoding="utf-8").read()
        text = re.sub(r"\s+", " ", raw)
        covered = [False] * len(text)

        def mark(frag, what):
            i, hit = text.find(frag), False
            while i >= 0:
                hit = True
                for j in range(i, i + len(frag)):
                    covered[j] = True
                i = text.find(frag, i + 1)
            if not hit:
                fail("%s: %s not found: %r" % (doc, what, frag))

        for frag in by_doc.get(doc, []):
            mark(frag, "recomputed sentence")
        for frag, _why in EXEMPT[doc] + EXEMPT_PATTERNS(text, doc):
            mark(frag, "exempt text")
        for m in pat_num.finditer(text):
            if not all(covered[m.start():m.end()]):
                ctx = text[max(0, m.start() - 50):m.end() + 30]
                fail("%s: number %s is not covered by any check: ...%s..." % (doc, m.group(0), ctx))


def EXEMPT_PATTERNS(text, doc):
    """Citations, model names, section numbers, dates and the paper's worked examples."""
    out = []
    pats = [r"Qwen2\.5-1\.5B", r"SmolLM-1\.7B", r"arXiv:\d{4}\.\d{4,5}", r"(?:EMNLP|AAAI|ACL|ICLR|NeurIPS) \d{4}",
            r"et al\.,? \(?\d{4}", r"[A-Z][a-z]+ and [A-Z][a-z]+, \d{4}", r"\b(?:19|20)\d{2}\b",
            r"\b\d{4}-\d{2}-\d{2}\b", r"^# .*?(?= ## )", r"## \d+\.", r"[Ss]ection \d", r"ORCID \d{4}-\d{4}-\d{4}-\d{4}",
            r"\(D\d+(?:, D\d+)?\)", r"\bD\d+\b", r"\bFMT\d?\b", r"\bQP\b", r"[Vv]ersion \d+\.\d+\.\d+", r"v\d+\.\d+\.\d+",
            r"CC BY 4\.0", r"\"Step 2 \('Square it'\): 23 x 23 = 529\"\)?", r"\"Step 2: 7 x 5 = 35\.\"",
            r"\"Step 2 \('Multiply by 5'\): 7 x 5 = 35\.\"", r"\"Start with 7\. Multiply by 3\. Subtract 4\. \.\.\.\"",
            r"\"21 x 2 = 42\"", r"\"square 45 =\"", r"\"Step 2 \(instruction 2\):\"", r"\"Step 2 \(multiply\):\"",
            r"\"Start with: lamp river stone\. Reverse the words\. Uppercase word 2\.\"", r"\"Duplicate word N\.\"",
            r"\(\"A margin note says step 2 should be: Add 16\"\)", r"Step 2 \('Square it'\)", r"seeds 3-5", r"seeds 0-2",
            r"two of \"Double it\"", r"\"Triple it\" / \"Negate it\"", r"at 1\.6M tokens", r"at 400k", r"\| 400k \| 800k \| 1\.6M \|",
            r"1\.6M against", r"at 400k:", r"1\.5-1\.7B", r"Python 3", r"SHA-256", r"\bRE2\b", r"MANIFEST\.json", r"PREREG_[A-Z0-9]+_\d{8}\.md"]
    for p in pats:
        for m in re.finditer(p, text):
            out.append((m.group(0), "pattern " + p))
    return out


# ---------------------------------------------------------------- 4. the manifest
SKIP_DIRS = {".git", "__pycache__"}
SKIP_FILES = {"MANIFEST.json", "SHIP.md", "NOVELTY_ENTRIES.md"}


def files_now():
    out = []
    for root, dirs, fs in os.walk(HERE):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(fs):
            if f in SKIP_FILES or f.endswith(".pyc"):
                continue
            out.append(os.path.relpath(os.path.join(root, f), HERE).replace(os.sep, "/"))
    return out


def sha256(p):
    h = hashlib.sha256()
    with open(os.path.join(HERE, p), "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def write_manifest(provenance=None):
    old = {}
    mp = os.path.join(HERE, "MANIFEST.json")
    if os.path.exists(mp):
        old = {e["path"]: e for e in json.load(open(mp, encoding="utf-8"))["files"]}
    prov = {}
    if provenance:
        prov = {e["path"]: e for e in json.load(open(provenance, encoding="utf-8"))}
    files = []
    for p in files_now():
        e = {"path": p, "sha256": sha256(p), "bytes": os.path.getsize(os.path.join(HERE, p))}
        src = prov.get(p) or old.get(p) or {}
        for k in ("source", "copied", "source_sha256", "changes", "first_lab_commit"):
            if k in src:
                e[k] = src[k]
        files.append(e)
    json.dump({"about": "SHA-256 of every file in this repository except this one. Records and replies were "
                        "copied from the lab folder legibility_data; 'copied' marks byte-for-byte copies, "
                        "'changes' lists every edit to a copied file, with the original's hash. "
                        "'first_lab_commit' is when the file first entered the lab's own (private) repository.",
               "files": files}, open(mp, "w", encoding="utf-8", newline="\n"), indent=1)
    print("MANIFEST.json: %d files" % len(files))


def check_manifest():
    mp = os.path.join(HERE, "MANIFEST.json")
    if not os.path.exists(mp):
        fail("MANIFEST.json missing")
        return
    listed = {e["path"]: e for e in json.load(open(mp, encoding="utf-8"))["files"]}
    now = set(files_now())
    for p, e in listed.items():
        if p not in now:
            fail("MANIFEST lists %s, which is missing" % p)
        elif sha256(p) != e["sha256"]:
            fail("hash differs for %s" % p)
    for p in sorted(now - set(listed)):
        fail("%s is not in MANIFEST.json" % p)
    V["manifest_files"] = len(listed)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    if cmd == "manifest":
        write_manifest(sys.argv[2] if len(sys.argv) > 2 else None)
        return 0
    if cmd == "check":
        check_manifest()
    compute()
    if cmd == "show":
        for k in sorted(V):
            x = V[k]
            print("%-24s %s" % (k, ("%.4f" % x) if isinstance(x, float) else x))
        for doc, frag in claims():
            print("[%s] %s" % (doc, frag))
    else:
        check_text()
    if FAILS:
        print("FAIL: %d problem(s)" % len(FAILS))
        for f in FAILS:
            print("  - " + f)
        return 1
    if cmd == "check":
        print("OK. %d files match MANIFEST.json. Re-scored %d of %d solve replies from text. "
              "Checked %d passages and the listed exceptions in paper.md and README.md."
              % (V["manifest_files"], V["rescored"], V["solve_total"], len(claims())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
