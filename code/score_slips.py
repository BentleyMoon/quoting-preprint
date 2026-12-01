"""Slip flag rate (B1b / NINES N1): among solve replies on newop, held and novel whose first solution contains a
step with wrong arithmetic ("a op b = c", c wrong), the share whose check then calls some step wrong."""
import json, re, sys, glob
from statistics import mean

STEP = re.compile(r"(-?\d+) ([+\-x]) (-?\d+) = (-?\d+)")
OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "x": lambda a, b: a * b}


def slips(sol):
    return [m for m in STEP.finditer(sol) if OPS[m.group(2)](int(m.group(1)), int(m.group(3))) != int(m.group(4))]


def score(d, fams=("newop", "held", "novel")):
    n = f = 0
    held_acc = []
    for path in sorted(glob.glob("results/%s/chain_mixed_seed*.json" % d)):
        if "faulty" in path:
            continue
        r = json.load(open(path, encoding="utf-8"))
        held_acc.append(mean(e["correct"] for e in r["eval"] if e["mode"] == "solve" and e["family"] == "held"))
        for e in r["eval"]:
            if e["mode"] != "solve" or e["family"] not in fams:
                continue
            first, _, check = e["text"].partition(" Check:")
            if slips(first.split(" Answer:")[0]):
                n += 1
                f += bool(re.search(r"\bnot\b|is wrong|are wrong", check))
    return n, f, mean(held_acc) if held_acc else float("nan"), len(held_acc)


if __name__ == "__main__":
    for d in sys.argv[1:]:
        n, f, h, k = score(d)
        print("%-14s slips %d flagged %d rate %.2f | held %.3f | seeds %d" % (d, n, f, f / n if n else float("nan"), h, k))
