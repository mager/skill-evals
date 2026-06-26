# pass@k / pass^k Estimators

Why these two metrics answer different questions, why the naive estimator is biased, and how the script computes the unbiased version. Read this when interpreting `passk.py` output or explaining the numbers.

## Capability vs reliability

Take a model with a per-attempt success probability `p` on some task. Two distinct questions:

- **Capability — pass@k:** probability that *at least one* of k attempts succeeds. As k grows you get more shots, so this *increases* toward 1.
- **Reliability — pass^k:** probability that *all* k attempts succeed. As k grows you need more things to go right, so this *decreases* toward 0.

They move in opposite directions from the same `p`. Conflating them is the single most common eval mistake: a team ships "92% on our benchmark," meaning pass@k with k>1, then is surprised the agent fails one user in three on a single live turn.

### Worked example: p = 0.75

| k | pass@k (≥1 success) | pass^k (all succeed) |
|---|---------------------|----------------------|
| 1 | 0.750 | 0.750 |
| 2 | 0.938 | 0.563 |
| 5 | 0.999 | 0.237 |
| 10 | ~1.000 | 0.056 |

A model that's right 75% of the time looks nearly perfect through the pass@10 lens (≈1.0) and nearly unusable through the pass^10 lens (≈5.6%). Both are true. The right one depends entirely on whether one success is enough or every attempt must land.

## Which to use when

- **pass@k** — one success is enough: code generation graded by tests, retrieval/search, candidate generation, any best-of-k pipeline that keeps the winner and discards the rest.
- **pass^k** — every trial must succeed: customer-facing agents, policy/safety compliance, multi-step chains where any single failure breaks the task, anything run at scale where the per-attempt failure rate becomes a steady stream of incidents.

For production agents, **pass^k is the honest, brutal number.** Lead with it.

## Why the naive estimator is biased

The tempting shortcut: estimate `p̂ = c/n` (successes over samples), then report `pass@k ≈ 1 - (1 - p̂)^k`.

This is **biased** when computed from a finite sample. `p̂` is itself a noisy estimate, and plugging a noisy `p̂` into the nonlinear function `1-(1-p)^k` does not yield an unbiased estimate of the true pass@k — by Jensen's inequality the expectation of the nonlinear transform isn't the transform of the expectation. With small n the error is large, and it doesn't average out across tasks in the way you want. This is exactly the trap the HumanEval paper called out.

## The unbiased estimator

Instead of estimating `p` and transforming it, estimate pass@k **directly** as a combinatorial quantity over the n samples you actually drew. For a task with `n` samples and `c` successes:

```
pass@k = 1 - C(n - c, k) / C(n, k)
```

`C(n-c, k) / C(n, k)` is the probability that a randomly chosen size-k subset of the n samples contains *no* success (all k drawn from the `n-c` failures). One minus that is the probability the subset contains at least one success — an unbiased estimate of pass@k for that task. Average across tasks for the benchmark number.

This requires `n ≥ k`. If a task has fewer than k samples the quantity is undefined; `passk.py` skips those tasks for that k and says so rather than fudging.

### Numerically stable product form

Don't build huge factorials. The ratio telescopes into a product of k terms:

```
C(n - c, k) / C(n, k) = ∏_{i=0}^{k-1} (n - c - i) / (n - i)
```

Each factor is between 0 and 1, so this stays well-conditioned even for large n. `passk.py` uses exactly this form. (Edge case: if `n - c < k` there aren't enough failures to fill a k-subset, so the no-success probability is 0 and pass@k = 1.)

## pass^k definitions

`passk.py` reports pass^k two ways:

- **Empirical:** `(c/n)^k` per task, averaged. The plug-in analogue — simple, slightly biased for the same Jensen reason, fine when n is large relative to k.
- **Unbiased:** `C(c, k) / C(n, k)` per task, averaged — the probability a randomly chosen size-k subset of the n samples is *entirely* successes. This is the direct, unbiased reliability analogue of the pass@k estimator, computed in the same stable product form `∏_{i=0}^{k-1} (c - i)/(n - i)`. Prefer this one. (If `c < k`, it's 0 — you never observed k successes to draw from.)

The two pass^k columns converge as n grows; large gaps between them signal that n is too small for the k you're asking about.

## Practical notes

- Set `n` to at least the largest k you intend to report; n = 10–20 is typical, more for rare-success tasks.
- The estimators assume the n samples per task are i.i.d. draws at the inference settings you'll ship (temperature, etc.). Sampling at temperature 0 makes every draw identical and the metrics degenerate — sample at the real serving temperature.
- Always pair the number with its name. "pass@5 = 0.94" and "pass^5 = 0.60" may be the same system; reporting only the first is how capability gets sold as reliability.
