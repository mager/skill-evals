#!/usr/bin/env python3
"""Score an LLM judge against human labels.

Reads a CSV of judge predictions vs. human ground truth and reports
true-positive rate (TPR) and true-negative rate (TNR) SEPARATELY, plus a
confusion matrix, precision, and accuracy. Gates the result against minimum
TPR/TNR thresholds and exits non-zero if either fails — so it can be dropped
straight into CI.

The positive class is the FAILURE you are trying to catch (default), so:
  TPR = of the real failures, how many did the judge catch?
  TNR = of the real passes,   how many did the judge correctly clear?

Usage:
  python3 score.py labels.csv
  python3 score.py labels.csv --min-tpr 0.9 --min-tnr 0.85
  python3 score.py labels.csv --positive pass      # flip which class is positive

CSV format: a header row naming a `predicted` and an `actual` column (any order;
extra columns ignored). If no recognized header is present, the first two
columns are treated as predicted,actual. Accepted label values (case-insensitive):
  fail / pass, 1 / 0, true / false, fail / ok, f / p, yes / no
"""

import argparse
import csv
import sys

# Map many spellings to a canonical pair. "fail" is the conventional positive
# (the thing we want to catch); "pass" is the negative.
_FAIL = {"fail", "f", "1", "true", "yes", "y", "bad", "positive", "pos"}
_PASS = {"pass", "p", "0", "false", "no", "n", "ok", "good", "negative", "neg"}


def normalize(value):
    """Return 'fail' or 'pass' for a raw cell, or None if unrecognized."""
    v = value.strip().lower()
    if v in _FAIL:
        return "fail"
    if v in _PASS:
        return "pass"
    return None


def load_rows(path):
    """Yield (predicted, actual) raw string pairs from the CSV."""
    with open(path, newline="") as f:
        reader = csv.reader(f)
        rows = [r for r in reader if any(cell.strip() for cell in r)]
    if not rows:
        sys.exit("error: no data rows found in CSV")

    header = [c.strip().lower() for c in rows[0]]
    pred_i, act_i = 0, 1
    data = rows
    if "predicted" in header and "actual" in header:
        pred_i = header.index("predicted")
        act_i = header.index("actual")
        data = rows[1:]
    elif any(h in ("predicted", "actual", "pred", "judge", "human") for h in header):
        # A header is present but not the exact names — try common aliases.
        def find(*names):
            for n in names:
                if n in header:
                    return header.index(n)
            return None
        p = find("predicted", "pred", "judge")
        a = find("actual", "human", "truth", "label")
        if p is not None and a is not None:
            pred_i, act_i, data = p, a, rows[1:]

    for line_no, r in enumerate(data, start=2):
        if len(r) <= max(pred_i, act_i):
            sys.exit(f"error: row {line_no} has too few columns: {r}")
        yield r[pred_i], r[act_i]


def score(path, positive):
    """Build the confusion matrix. `positive` is the canonical label treated
    as positive ('fail' by default)."""
    negative = "pass" if positive == "fail" else "fail"
    tp = fp = tn = fn = 0
    bad = []
    for line_no, (praw, araw) in enumerate(load_rows(path), start=2):
        pred = normalize(praw)
        act = normalize(araw)
        if pred is None or act is None:
            bad.append((line_no, praw, araw))
            continue
        pred_pos = pred == positive
        act_pos = act == positive
        if act_pos and pred_pos:
            tp += 1
        elif act_pos and not pred_pos:
            fn += 1
        elif not act_pos and pred_pos:
            fp += 1
        else:
            tn += 1
    return dict(tp=tp, fp=fp, tn=tn, fn=fn, bad=bad,
                positive=positive, negative=negative)


def rate(numer, denom):
    return numer / denom if denom else float("nan")


def fmt(x):
    return "n/a" if x != x else f"{x:.3f}"  # x != x catches NaN


def main():
    ap = argparse.ArgumentParser(description="Score an LLM judge vs. human labels (TPR/TNR).")
    ap.add_argument("csv", help="path to labels CSV (predicted,actual)")
    ap.add_argument("--positive", choices=["fail", "pass"], default="fail",
                    help="which class is positive / the target to catch (default: fail)")
    ap.add_argument("--min-tpr", type=float, default=0.85, help="minimum acceptable TPR (default 0.85)")
    ap.add_argument("--min-tnr", type=float, default=0.85, help="minimum acceptable TNR (default 0.85)")
    args = ap.parse_args()

    r = score(args.csv, args.positive)
    tp, fp, tn, fn = r["tp"], r["fp"], r["tn"], r["fn"]
    total = tp + fp + tn + fn

    if total == 0:
        sys.exit("error: no usable labeled rows (all rows unrecognized?)")

    tpr = rate(tp, tp + fn)   # recall on the positive (failure) class
    tnr = rate(tn, tn + fp)   # specificity
    precision = rate(tp, tp + fp)
    accuracy = rate(tp + tn, total)

    pos, neg = r["positive"], r["negative"]
    print()
    print(f"Judge validation — positive class = {pos!r} ({total} labeled rows)")
    print("=" * 56)
    print(f"  TPR (caught real {pos}s)      : {fmt(tpr)}   [{tp}/{tp + fn}]")
    print(f"  TNR (cleared real {neg}es)    : {fmt(tnr)}   [{tn}/{tn + fp}]")
    print(f"  Precision (flagged-{pos} hits): {fmt(precision)}   [{tp}/{tp + fp}]")
    print(f"  Accuracy / raw agreement     : {fmt(accuracy)}   [{tp + tn}/{total}]")
    print()
    print("  Confusion matrix")
    print(f"                    actual {pos:<5}   actual {neg:<5}")
    print(f"    judge {pos:<5}      {tp:>6}          {fp:>6}")
    print(f"    judge {neg:<5}      {fn:>6}          {tn:>6}")
    print()

    if r["bad"]:
        print(f"  warning: skipped {len(r['bad'])} unrecognized row(s); first few:")
        for line_no, praw, araw in r["bad"][:5]:
            print(f"    line {line_no}: predicted={praw!r} actual={araw!r}")
        print()

    tpr_ok = not (tpr != tpr) and tpr >= args.min_tpr
    tnr_ok = not (tnr != tnr) and tnr >= args.min_tnr
    print(f"  Gate: TPR ≥ {args.min_tpr} and TNR ≥ {args.min_tnr}")
    print(f"    TPR {fmt(tpr)} {'PASS' if tpr_ok else 'FAIL'}")
    print(f"    TNR {fmt(tnr)} {'PASS' if tnr_ok else 'FAIL'}")

    if tpr_ok and tnr_ok:
        print("  RESULT: PASS — judge is aligned enough to trust.")
        print()
        return 0
    print("  RESULT: FAIL — do not trust this judge yet.")
    if not tpr_ok:
        print("    Low TPR → judge misses real failures. Add few-shot examples of the missed (FN) cases.")
    if not tnr_ok:
        print("    Low TNR → judge over-flags good output. Add few-shot examples of the wrongly-flagged (FP) cases.")
    print()
    return 1


if __name__ == "__main__":
    sys.exit(main())
