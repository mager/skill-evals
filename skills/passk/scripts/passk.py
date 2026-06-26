#!/usr/bin/env python3
"""Compute pass@k (capability) and pass^k (reliability) from sampled runs.

Reads per-task sampling results and reports two metrics that move OPPOSITELY
with k and answer different questions about the same model:

  pass@k  — probability at least ONE of k samples succeeds (capability).
            Rises with k. Use when one success is enough (codegen, retrieval).
  pass^k  — probability ALL k samples succeed (reliability).
            Falls with k. Use when every trial must succeed (customer-facing
            agents, policy-following).

pass@k uses the UNBIASED estimator from the HumanEval paper, NOT the naive
plug-in 1-(1-p)^k (which is biased when estimated from a finite sample):

  pass@k = 1 - C(n-c, k) / C(n, k)      averaged across tasks

where n = samples drawn for a task and c = successes among them. This is the
expected probability that a size-k subset of the n samples contains at least
one success. It is computed here in a numerically stable product form (no large
factorials):

  C(n-c, k) / C(n, k) = prod_{i=0}^{k-1} (n - c - i) / (n - i)

pass^k is reported two ways:
  - empirical  : (c/n)^k per task, averaged   (matches pass@k's plug-in spirit)
  - unbiased   : C(c, k) / C(n, k) per task, averaged   (prob a size-k subset
                 is all-successes; the analogue of the pass@k estimator)

Usage:
  python3 passk.py results.csv                 # default sweep: k = 1,2,5,10
  python3 passk.py results.jsonl --k 10        # single k
  python3 passk.py results.csv --k 1,2,3,5,8   # custom sweep

Input formats (auto-detected by extension / content):

  Aggregated — one row per task with the counts:
    CSV header:  task_id,n_samples,c_successes
    JSONL keys:  {"task_id": "t1", "n_samples": 10, "c_successes": 7}

  Raw per-sample — one row per sample; counts are derived per task_id:
    CSV header:  task_id,success      (success = pass/fail/1/0/true/false)
    JSONL keys:  {"task_id": "t1", "success": true}
"""

import argparse
import csv
import json
import math
import sys
from collections import OrderedDict

_TRUE = {"pass", "p", "1", "true", "yes", "y", "ok", "good", "success", "1.0"}
_FALSE = {"fail", "f", "0", "false", "no", "n", "bad", "failure", "0.0"}


def _as_bool(value):
    """Interpret a success cell as True/False, or None if unrecognized."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    v = str(value).strip().lower()
    if v in _TRUE:
        return True
    if v in _FALSE:
        return False
    return None


def _subset_ratio(n, c, k):
    """C(n-c, k) / C(n, k) via a stable product. Probability a size-k subset
    of n samples contains NO success (all drawn from the n-c failures)."""
    if k > n:
        return None  # undefined: can't draw k distinct from n
    # If there are fewer than k failures, every size-k subset hits a success.
    if n - c < k:
        return 0.0
    ratio = 1.0
    for i in range(k):
        ratio *= (n - c - i) / (n - i)
    return ratio


def _all_success_ratio(n, c, k):
    """C(c, k) / C(n, k) via a stable product. Probability a size-k subset is
    entirely successes — the unbiased pass^k analogue."""
    if k > n:
        return None
    if c < k:
        return 0.0
    ratio = 1.0
    for i in range(k):
        ratio *= (c - i) / (n - i)
    return ratio


def load_tasks(path):
    """Return OrderedDict task_id -> (n_samples, c_successes)."""
    rows = _read_rows(path)
    if not rows:
        sys.exit("error: no data rows found")

    keys = set(rows[0].keys())
    aggregated = "n_samples" in keys and "c_successes" in keys
    tasks = OrderedDict()

    if aggregated:
        for i, r in enumerate(rows, start=1):
            tid = str(r.get("task_id", f"task_{i}"))
            try:
                n = int(float(r["n_samples"]))
                c = int(float(r["c_successes"]))
            except (KeyError, ValueError, TypeError):
                sys.exit(f"error: row {i} has bad n_samples/c_successes: {r}")
            if c > n or n <= 0 or c < 0:
                sys.exit(f"error: row {i} invalid counts (need 0<=c<=n, n>0): n={n} c={c}")
            # Merge if a task_id repeats.
            pn, pc = tasks.get(tid, (0, 0))
            tasks[tid] = (pn + n, pc + c)
        return tasks

    # Raw per-sample: derive counts per task_id.
    if "success" not in keys:
        sys.exit("error: need columns/keys either (n_samples,c_successes) or (task_id,success)")
    for i, r in enumerate(rows, start=1):
        tid = str(r.get("task_id", "all"))
        b = _as_bool(r["success"])
        if b is None:
            sys.exit(f"error: row {i} has unrecognized success value: {r['success']!r}")
        n, c = tasks.get(tid, (0, 0))
        tasks[tid] = (n + 1, c + (1 if b else 0))
    return tasks


def _read_rows(path):
    """Read CSV or JSONL into a list of dicts."""
    with open(path, newline="") as f:
        text = f.read()
    stripped = text.lstrip()
    # JSONL if it looks like JSON objects per line (and isn't a CSV header).
    is_jsonl = path.endswith((".jsonl", ".ndjson", ".json")) or stripped.startswith("{")
    if is_jsonl:
        rows = []
        for line_no, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"error: JSONL parse failure on line {line_no}: {e}")
        return rows
    reader = csv.DictReader(text.splitlines())
    return [r for r in reader if any((v or "").strip() for v in r.values())]


def pass_at_k(tasks, k):
    """Unbiased pass@k averaged across tasks. Returns (value, n_skipped)."""
    vals, skipped = [], 0
    for n, c in tasks.values():
        nosucc = _subset_ratio(n, c, k)
        if nosucc is None:
            skipped += 1
            continue
        vals.append(1.0 - nosucc)
    return (sum(vals) / len(vals) if vals else None), skipped


def pass_pow_k(tasks, k):
    """pass^k averaged across tasks, both empirical and unbiased.
    Returns (empirical, unbiased, n_skipped)."""
    emp, unb, skipped = [], [], 0
    for n, c in tasks.values():
        r = _all_success_ratio(n, c, k)
        if r is None:
            skipped += 1
            continue
        emp.append((c / n) ** k)
        unb.append(r)
    e = sum(emp) / len(emp) if emp else None
    u = sum(unb) / len(unb) if unb else None
    return e, u, skipped


def _fmt(x):
    return "  n/a " if x is None else f"{x:6.3f}"


def main():
    ap = argparse.ArgumentParser(
        description="Compute unbiased pass@k (capability) and pass^k (reliability).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Input: CSV/JSONL with (task_id,n_samples,c_successes) or (task_id,success).",
    )
    ap.add_argument("results", help="path to results CSV or JSONL")
    ap.add_argument("--k", default=None,
                    help="single k or comma-separated sweep (default: 1,2,5,10)")
    args = ap.parse_args()

    tasks = load_tasks(args.results)
    total_n = sum(n for n, _ in tasks.values())
    total_c = sum(c for _, c in tasks.values())
    max_n = max(n for n, _ in tasks.values())
    overall_p = total_c / total_n if total_n else float("nan")

    if args.k:
        try:
            ks = [int(x) for x in str(args.k).split(",") if x.strip()]
        except ValueError:
            sys.exit(f"error: --k must be integers, got {args.k!r}")
    else:
        ks = [1, 2, 5, 10]
    ks = sorted({k for k in ks if k >= 1})

    print()
    print(f"pass@k / pass^k  —  {len(tasks)} task(s), {total_n} samples, "
          f"per-sample success p ≈ {overall_p:.3f}")
    print("=" * 64)
    print("    k     pass@k     pass^k     pass^k")
    print("       (capability) (reliab.)  (reliab.)")
    print("        unbiased    empirical  unbiased")
    print("-" * 64)
    any_skipped = False
    for k in ks:
        pak, sk1 = pass_at_k(tasks, k)
        pek_e, pek_u, sk2 = pass_pow_k(tasks, k)
        note = ""
        if max(sk1, sk2) > 0:
            any_skipped = True
            note = f"  (k>n for {max(sk1, sk2)} task(s))"
        print(f"  {k:>3}    {_fmt(pak)}     {_fmt(pek_e)}     {_fmt(pek_u)}{note}")
    print("-" * 64)
    print("  pass@k rises with k (capability); pass^k falls with k (reliability).")
    if any_skipped:
        print(f"  note: tasks with fewer than k samples (n<k, max n={max_n}) are")
        print("        skipped for that k — draw more samples per task to extend the sweep.")
    print()


if __name__ == "__main__":
    main()
