---
name: Build an LLM Judge
description: This skill should be used when the user wants to grade subjective qualities of a skill or agent's output with an LLM and verify the grader actually works. Trigger when the user asks to "build an llm judge", "create an eval judge", "build a judge for my skill", "validate my judge", "llm as judge", "grade outputs with an llm", "check if my judge agrees with humans", or wants to evaluate a subjective dimension (tone, faithfulness, format, instruction-following) of an AI feature's output.
version: 0.1.0
---

# Build an LLM Judge

## Purpose

Some failures can't be caught by code — tone, faithfulness to a source, whether an answer actually followed a nuanced instruction. For those, use an LLM as a grader. This skill builds a **binary** LLM judge for one dimension and, critically, **validates it against human labels using true-positive rate (TPR) and true-negative rate (TNR) separately** before trusting it.

The validation step is the whole point. A judge is itself a model and can be confidently wrong. On imbalanced data, a judge that rubber-stamps everything `pass` can score 90%+ raw agreement while catching *zero* real failures. Aggregate accuracy hides this; TPR and TNR expose it.

## When to use this

Use after error analysis has identified a subjective failure worth measuring (see the `error-analysis` skill). Reuse the open-code notes from that pass as the judge's few-shot examples — they are the real signal. Reach for a judge only after exhausting cheap deterministic assertions; an LLM judge costs labeled data and ongoing upkeep, so build one only for a failure you'll iterate on repeatedly.

## Workflow

### 1. Define exactly one binary dimension

State a single PASS/FAIL question the judge answers, e.g. *"Does the reply stay in the casual tone the user requested? PASS/FAIL."*

- **Binary only.** Refuse 1–5 / Likert scales — fuzzy scores produce fuzzy, unactionable numbers and inter-rater noise. If two concerns are in play (tone *and* faithfulness), build two judges.

### 2. Gather human-labeled examples

The judge is validated against ground truth, so human labels are required.

- Pull labels from the `error-analysis` open-code notes if available, or have a domain expert label traces PASS/FAIL.
- Aim for **both classes well represented** — at least ~15–20 real failures, ideally 100+ total labels. Rare-failure datasets need more total labels to estimate TPR reliably.
- Select **4–8 strong few-shot critique examples**: each is an `(input, output, label, expert reasoning)` tuple. The expert reasoning — *why* it passed or failed — carries far more signal than rubric wording.

### 3. Write the judge

Use `assets/judge-template.md`. A good judge prompt contains: the one binary question, a one-line rubric, the few-shot critique examples, and a strict output contract — JSON `{"label": "pass"|"fail", "reason": "..."}` so results parse deterministically.

### 4. Validate against the labels

- Hold out the labeled set (don't reuse the few-shot examples as test cases).
- Run the judge over each held-out input and record its label next to the human label.
- Score with `scripts/score.py`, which reports TPR and TNR **separately**, plus a confusion matrix.

```bash
python3 scripts/score.py labels.csv
```

`labels.csv` has a header `predicted,actual` and one row per example, values `pass`/`fail` (the script also accepts `1`/`0`, `true`/`false`). The **positive class is the failure** by default — TPR = "of real failures, how many did the judge catch," TNR = "of real passes, how many did it correctly clear." Override with `--positive pass` if framing the other way.

### 5. Gate on both rates

Trust the judge only when **both** TPR and TNR clear threshold (default ≥ 0.85 each; `--min-tpr` / `--min-tnr` to adjust). The script exits non-zero if either fails — usable directly in CI.

If it fails: **improve the few-shot critique examples, not the rubric verbiage.** Add examples near the boundary where the judge erred, then re-run. Iterate. See `references/validation.md` for why raw accuracy misleads and how to read the confusion matrix.

### 6. Save the artifacts

Keep the final judge prompt as a reusable file and store the validation report (TPR/TNR + confusion matrix + threshold). The same judge prompt can later gate CI and, where applicable, serve as a reward signal for RL.

## Key principles

- Validate on TPR and TNR separately — never a single accuracy/agreement number.
- Binary, not Likert.
- Signal lives in few-shot critique examples, not rubric prose.
- Build a judge only for a subjective failure you'll iterate on; assert everything else in code.

## Additional resources

- **`references/validation.md`** — why accuracy lies on imbalanced data (worked example), reading the confusion matrix, choosing thresholds, and the iterate-the-examples loop.
- **`assets/judge-template.md`** — fill-in LLM judge prompt with the binary question, rubric, few-shot critique slots, and JSON output contract.
- **`scripts/score.py`** — stdlib-only Python; computes TPR, TNR, precision, accuracy, and a confusion matrix from a labels CSV, and gates against thresholds.
