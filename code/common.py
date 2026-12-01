# -*- coding: utf-8 -*-
"""Shared plumbing for the legibility-of-training-data pilots (PREREG_LEGIBILITY_20261006.md).

Every model call goes through verifier_frontier.backend.generate, so the lab's served-model check, GPU
priority and cache rules apply. This project is a GUEST on the machine:
  - nothing runs while shoofly has a run or pilot in flight (it has operator priority);
  - nothing runs below MIN_COMMIT_GB of free commit;
  - a model is only ever called while ollama ALREADY has it loaded for the lab daemon, so the guest never
    loads a model and never adds model memory. It adds one small stream of requests beside the daemon's.
Results are append-only JSONL, one row per (experiment, model, item, version), so every run resumes.
"""
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ENGINE, "verifier_frontier"))
sys.path.insert(0, os.path.join(ENGINE, "ternary_native"))
RESULTS = os.path.join(HERE, "results")
LOG = os.path.join(HERE, "GUEST.log")
MIN_COMMIT_GB = 6.0
BATCH = 4           # prompts per call: one small stream beside the daemon, never a flood

ROSTER = ["qwen3.6:35b-a3b", "gemma4:31b", "qwen2.5-coder:32b", "qwen3.5:9b", "gemma4:12b",
          "hermes3:8b", "dolphin-llama3:8b", "qwen2.5-coder:7b"]


def log(msg):
    line = "%s %s" % (time.strftime("%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def loaded_models():
    try:
        with urllib.request.urlopen("http://localhost:11434/api/ps", timeout=10) as r:
            return [m["name"] for m in json.loads(r.read().decode("utf-8")).get("models", [])]
    except Exception:
        return []


def shoofly_busy():
    try:
        import run_lane
        return bool(run_lane.shoofly_active())
    except Exception:
        return True          # if the check itself fails, assume shoofly needs the machine


def commit_free_gb():
    import run_lane
    return run_lane.commit_available_gb()


def may_run(model):
    """Why the guest must wait, or '' if it may send one batch to `model` now."""
    if shoofly_busy():
        return "shoofly run in flight"
    if commit_free_gb() < MIN_COMMIT_GB:
        return "commit free below %.0f GB" % MIN_COMMIT_GB
    if model not in loaded_models():
        import run_guest
        if run_guest.idle_model() != model:
            return "%s not loaded by the lab" % model
    return ""


def generate(prompts, model, temperature=0.0, max_tokens=200):
    import backend
    return [c[0] if c else "" for c in backend.generate(prompts, model, n=1, temperature=temperature,
                                                         max_tokens=max_tokens)]


def path(exp):
    return os.path.join(RESULTS, "%s.jsonl" % exp)


def done_keys(exp):
    keys = set()
    p = path(exp)
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            try:
                keys.add(json.loads(line)["key"])
            except (ValueError, KeyError):
                pass
    return keys


def append(exp, rows):
    with open(path(exp), "a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")


def rows(exp):
    p = path(exp)
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []
