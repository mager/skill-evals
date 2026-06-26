---
name: pass@k and pass^k
description: This skill should be used when the user wants to measure an AI system's capability versus its reliability from repeated samples. Trigger when the user asks to "compute pass@k", "pass@k", "pass^k", "pass at k", "capability vs reliability", "unbiased pass@k estimator", "how reliable is my agent", or wants to estimate the chance that at least one (or all) of k attempts succeeds on a task.
version: 0.1.0
---

# pass@k and pass^k

## Purpose

The same model answers two very different questions depending on how you sample it, and people constantly conflate them:

- **pass@k** — out of k attempts, does *at least one* succeed? This measures **capability**. It *rises* with k.
- **pass^k** — out of k attempts, do they *all* succeed? This measures **reliability**. It *falls* with k.

This skill computes both from sampled runs, using the **unbiased estimator** for pass@k rather than the naive plug-in `1-(1-p)^k`. The output is a small table that shows pass@k climbing and pass^k collapsing as k grows — the two honest numbers behind a single per-attempt success rate.

The gap is stark. A model with a 75% per-attempt success rate has **pass@10 ≈ 1.0** (almost certainly succeeds at least once in ten tries) but **pass^10 ≈ 5.6%** (almost never succeeds ten times running). Same model, opposite stories. For a customer-facing agent that must follow policy on every turn, pass^k is the number that matters, and it is brutal.

## When to use this

- **pass@k** when *one success is enough*: code generation with tests, retrieval, search, brainstorming, any best-of-k workflow where you keep the winner.
- **pass^k** when *every trial must succeed*: customer-facing agents, policy- or safety-following, multi-step workflows where one failure breaks the chain, anything user-visible at scale.

Use this after you can score a single run as success/failure (often via the `build-judge` or assertion checks from `error-analysis`). Always state *which* metric you mean when you report a number.

## Workflow

### 1. Sample n runs per task

For each task in your eval set, run the system **n independent times** (same input, fresh sampling) and record whether each run succeeded. n must be at least as large as the biggest k you want to report — to estimate pass@10 you need n ≥ 10 samples per task, and more is better. Typical choices: n = 10 or n = 20.

### 2. Score each run as success/failure

Reduce every run to a binary success using whatever grader fits: deterministic assertions for objective tasks, an LLM judge for subjective ones. Count successes per task.

### 3. Record results in one of two shapes

**Aggregated** (one row per task):

```
task_id,n_samples,c_successes
t1,10,7
t2,10,9
t3,10,3
```

**Raw per-sample** (one row per run; the script derives n and c per `task_id`):

```
task_id,success
t1,pass
t1,fail
t1,pass
```

JSONL works too: `{"task_id": "t1", "n_samples": 10, "c_successes": 7}` or `{"task_id": "t1", "success": true}` per line.

### 4. Run the script

```bash
python3 scripts/passk.py results.csv            # default sweep k = 1,2,5,10
python3 scripts/passk.py results.jsonl --k 10   # single k
python3 scripts/passk.py results.csv --k 1,2,3,5,8
```

It prints pass@k (unbiased) alongside pass^k (empirical and unbiased) across the sweep. Tasks with fewer than k samples are skipped for that k with a clear note, so the sweep never silently lies.

### 5. Read the table honestly

- Watch pass@k rise and pass^k fall across k. If they don't, suspect a data problem.
- Report the metric that matches the use case, and name it. "94% pass@5" and "60% pass^5" can describe the same system; quoting the flattering one without saying which is how capability gets mistaken for reliability.

## Key principles

- pass@k measures capability and increases with k; pass^k measures reliability and decreases with k.
- Use the unbiased combinatorial estimator, never the naive `1-(1-p)^k` plug-in (see `references/estimators.md` for why it is biased).
- n must be ≥ the largest k you report.
- For production agents, lead with pass^k — it is the honest number.

## Additional resources

- **`references/estimators.md`** — capability vs reliability in depth, why the plug-in estimator is biased and the combinatorial one is not, the numerically stable product form, the pass^k definitions, and the 75% → pass@10≈1.0 / pass^10≈5.6% worked example.
- **`scripts/passk.py`** — stdlib-only Python; computes unbiased pass@k and pass^k across a k-sweep from aggregated or raw per-sample results.
