# Validating an LLM Judge

Why a single accuracy number is dangerous, and how to validate a judge properly. Read this when running `scripts/score.py` or interpreting its output.

## The core problem: accuracy hides failure on imbalanced data

Eval datasets are usually imbalanced — most outputs pass, failures are rare. That breaks aggregate metrics.

Suppose 100 traces, 90 genuinely pass and 10 genuinely fail. A lazy judge that labels **everything** `pass`:

- Raw agreement / accuracy = 90/100 = **90%**. Looks great.
- Failures caught = **0/10**. The judge is useless for its actual job.

The headline number rewards exactly the wrong behavior. This is why a judge must never be validated on accuracy or raw agreement alone.

Real judges show subtler versions of this. Factual-consistency judges have been measured at >95% precision on clean cases but only 30–60% recall on the inconsistent ones — i.e. they wave through 40–70% of the very failures they were built to catch, while the aggregate score still looks healthy.

## The two rates that matter

Define the **positive class as the failure you're trying to catch** (the default in `score.py`).

- **True-positive rate (TPR / recall / sensitivity)** = TP / (TP + FN) = *of the real failures, how many did the judge catch?* Low TPR → failures slip through.
- **True-negative rate (TNR / specificity)** = TN / (TN + FP) = *of the real passes, how many did the judge correctly clear?* Low TNR → the judge cries wolf, flagging good outputs.

A trustworthy judge needs **both** high. They trade off: you can max TPR by flagging everything (TNR → 0) or max TNR by flagging nothing (TPR → 0). Reporting them separately makes the trade visible; a single number erases it.

Precision (TP / (TP + FP)) is also reported — useful when false alarms are expensive — but TPR and TNR are the primary gate because they're each conditioned on a true class and so are robust to class imbalance.

## Reading the confusion matrix

```
                 actual FAIL      actual PASS
judge FAIL       TP               FP            ← FP = false alarms (hurts TNR)
judge PASS       FN               TN            ← FN = missed failures (hurts TPR)
```

- Many **FN** (bottom-left) → judge is too lenient. Raise TPR by adding few-shot examples of the failures it missed.
- Many **FP** (top-right) → judge is too aggressive. Raise TNR by adding few-shot examples of good outputs it wrongly flagged.

## Choosing thresholds

Default gate: **TPR ≥ 0.85 and TNR ≥ 0.85**. Adjust to the stakes:

- High-stakes failures (safety, money, data) → push the minimum TPR up (0.90–0.95); you'd rather over-flag than miss.
- Noisy, low-cost failures → a lower TPR may be fine if TNR stays high so the judge isn't constantly crying wolf.

Whatever you pick, record it with the result so the bar is explicit and reviewable.

## The iteration loop

When the gate fails, **fix the examples, not the rubric.**

1. Look at the judge's errors (FN and FP rows).
2. For each, add a few-shot critique example near that boundary: the input, the output, the correct label, and a one-line expert reason. Boundary cases teach the most.
3. Re-run on the held-out labels. Watch both rates move.
4. Stop when both clear threshold. Resist endlessly tuning rubric wording — past a point it adds noise, not signal.

Keep the few-shot set tight (4–8 strong examples). A judge stuffed with mediocre examples is worse than one with a few sharp ones.

## Don't test on your training examples

The few-shot critique examples baked into the judge prompt must **not** appear in the validation set — that inflates both rates and tells you nothing about generalization. Hold the labeled test set separate from the examples shown to the judge.

## After validation

A validated judge is a reusable artifact:

- **CI gate:** run it on a regression set on every change; `score.py` already exits non-zero below threshold.
- **Online monitoring:** sample production traffic through the same judge to catch drift.
- **RL reward:** where the dimension is part of a training objective, the same rubric can score rollouts.

Re-validate periodically — models, prompts, and traffic drift, and a judge that was aligned six months ago may not be today.
