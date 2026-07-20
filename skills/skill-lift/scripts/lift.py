#!/usr/bin/env python3
"""Compute skill lift: pass-rate difference between two conditions (with vs without a skill).

Usage:
  python3 lift.py results.csv                          # expects 'with'/'without' conditions
  python3 lift.py results.jsonl                        # same
  python3 lift.py results.csv --baseline v1 --treatment v2  # custom condition names

Input formats (auto-detected):

  Per-run CSV/JSONL (one row per task × condition run):
    CSV header:  task_id,condition,success
    JSONL keys:  {"task_id": "t01", "condition": "with", "success": "pass"}

  Aggregated CSV/JSONL (already-counted):
    CSV header:  task_id,condition,n_runs,c_successes
    JSONL keys:  {"task_id": "t01", "condition": "without", "n_runs": 5, "c_successes": 3}

success accepts: pass/fail, 1/0, true/false, yes/no, p/f (case-insensitive).

Output: per-task pass rates for each condition, aggregate lift in percentage
points, and a list of regressions (tasks where the treatment made things worse).
"""

import argparse
import csv
import json
import sys
from collections import defaultdict

_TRUE = {"pass", "p", "1", "true", "yes", "y", "ok", "good", "success", "1.0"}
_FALSE = {"fail", "f", "0", "false", "no", "n", "bad", "failure", "0.0"}


def _as_bool(value):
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


def _read_rows(path):
    with open(path, newline="") as f:
        text = f.read()
    stripped = text.lstrip()
    is_jsonl = path.endswith((".jsonl", ".ndjson", ".json")) or stripped.startswith("{")
    if is_jsonl:
        rows = []
        for i, line in enumerate(text.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                sys.exit(f"error: JSONL parse failure on line {i}: {e}")
        return rows
    reader = csv.DictReader(text.splitlines())
    return [r for r in reader if any((v or "").strip() for v in r.values())]


def load_results(path, baseline, treatment):
    """Returns {task_id: {condition: (n_runs, c_successes)}}."""
    rows = _read_rows(path)
    if not rows:
        sys.exit("error: no data rows found")

    keys = set(rows[0].keys())
    aggregated = "n_runs" in keys and "c_successes" in keys

    data = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # [n, c]

    for i, r in enumerate(rows, start=1):
        tid = str(r.get("task_id", f"task_{i}"))
        cond = str(r.get("condition", "")).strip()
        if not cond:
            sys.exit(f"error: row {i} missing 'condition' field: {r}")
        if cond not in (baseline, treatment):
            continue  # ignore other conditions

        if aggregated:
            try:
                n = int(float(r["n_runs"]))
                c = int(float(r["c_successes"]))
            except (KeyError, ValueError):
                sys.exit(f"error: row {i} has bad n_runs/c_successes: {r}")
            data[tid][cond][0] += n
            data[tid][cond][1] += c
        else:
            b = _as_bool(r.get("success"))
            if b is None:
                sys.exit(f"error: row {i} has unrecognized success value: {r.get('success')!r}")
            data[tid][cond][0] += 1
            data[tid][cond][1] += (1 if b else 0)

    return {tid: {cond: tuple(counts) for cond, counts in conds.items()}
            for tid, conds in data.items()}


def _rate(n, c):
    return c / n if n > 0 else None


def _pct(r):
    return f"{r * 100:.0f}%" if r is not None else "n/a"


def _fmt_task_result(base_rate, treat_rate):
    if base_rate is None or treat_rate is None:
        return "missing data"
    delta = treat_rate - base_rate
    if delta > 0:
        return "IMPROVED"
    if delta < 0:
        return "BROKE"
    return "no change"


def main():
    ap = argparse.ArgumentParser(
        description="Compute skill lift (pass-rate delta between two conditions).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="Input: CSV/JSONL with (task_id, condition, success) or "
               "(task_id, condition, n_runs, c_successes).",
    )
    ap.add_argument("results", help="path to results CSV or JSONL")
    ap.add_argument("--baseline", default="without",
                    help="condition name for baseline (default: 'without')")
    ap.add_argument("--treatment", default="with",
                    help="condition name for treatment (default: 'with')")
    args = ap.parse_args()

    data = load_results(args.results, args.baseline, args.treatment)
    if not data:
        sys.exit("error: no matching tasks found — check condition names match your data")

    task_ids = sorted(data.keys())
    total_base_n = total_base_c = 0
    total_treat_n = total_treat_c = 0

    rows_out = []
    improved, broke, unchanged, missing = [], [], [], []

    for tid in task_ids:
        conds = data[tid]
        bn, bc = conds.get(args.baseline, (0, 0))
        tn, tc = conds.get(args.treatment, (0, 0))
        base_rate = _rate(bn, bc)
        treat_rate = _rate(tn, tc)
        label = _fmt_task_result(base_rate, treat_rate)

        rows_out.append((tid, bn, bc, base_rate, tn, tc, treat_rate, label))

        if base_rate is None or treat_rate is None:
            missing.append(tid)
        elif treat_rate > base_rate:
            improved.append(tid)
        elif treat_rate < base_rate:
            broke.append(tid)
        else:
            unchanged.append(tid)

        total_base_n += bn
        total_base_c += bc
        total_treat_n += tn
        total_treat_c += tc

    base_overall = _rate(total_base_n, total_base_c)
    treat_overall = _rate(total_treat_n, total_treat_c)
    lift_pp = (
        (treat_overall - base_overall) * 100
        if base_overall is not None and treat_overall is not None
        else None
    )

    total_runs = total_base_n + total_treat_n
    print()
    print(f"Skill lift report — {len(task_ids)} task(s), {total_runs} total run(s)")
    print("=" * 60)
    print(f"{'Condition':<12}  {'Pass rate':>10}")
    print("-" * 60)
    print(f"{args.baseline:<12}  {_pct(base_overall):>10}  ({total_base_c}/{total_base_n})")
    print(f"{args.treatment:<12}  {_pct(treat_overall):>10}  ({total_treat_c}/{total_treat_n})")
    lift_str = (
        f"{lift_pp:+.0f}pp" if lift_pp is not None else "n/a"
    )
    print(f"{'lift':<12}  {lift_str:>10}")
    print()
    print("Task breakdown:")
    for tid, bn, bc, br, tn, tc, tr, label in rows_out:
        base_s = f"{args.baseline}={_pct(br)}({bc}/{bn})" if bn else f"{args.baseline}=missing"
        treat_s = f"{args.treatment}={_pct(tr)}({tc}/{tn})" if tn else f"{args.treatment}=missing"
        print(f"  {tid:<12}  {base_s:<22}  {treat_s:<22}  → {label}")

    print()
    if broke:
        print(f"Regressions ({len(broke)} task(s) where {args.treatment} performed WORSE):")
        for tid in broke:
            print(f"  {tid}")
        print("  → Inspect skill instructions for rules that could mislead on these inputs.")
    else:
        print("No regressions.")

    if missing:
        print(f"\nMissing data ({len(missing)} task(s) lack results for one or both conditions):")
        for tid in missing:
            print(f"  {tid}")

    summary = []
    if improved:
        summary.append(f"{len(improved)} improved")
    if unchanged:
        summary.append(f"{len(unchanged)} unchanged")
    if broke:
        summary.append(f"{len(broke)} regressed")
    print(f"\nSummary: {', '.join(summary) if summary else 'no data'}.")
    print()


if __name__ == "__main__":
    main()
