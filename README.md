# skill-evals

A Claude Code plugin for **evaluating the skills and agents you build**. Stop guessing whether your skill works — find what's actually breaking, then grade the subjective stuff with an LLM judge you've proven you can trust.

Built for anyone shipping Claude Code skills/agents (and happily dogfooded on real ones). Grounded in the eval patterns from [awesome-evals](https://github.com/benchflow-ai/awesome-evals/blob/main/PATTERNS.md).

## Why

"Evals" gets thrown around to mean ten different things, and most people skip the one that matters: looking at what their thing actually does wrong. This plugin encodes the high-leverage path:

1. **Read real traces and label what broke** — before inventing any metric.
2. **Grade the subjective failures with an LLM judge** — and *validate that judge against human labels* so it isn't a rubber stamp.

That's the whole v0.1. Cheap deterministic checks first, expensive LLM judges only where they earn it.

## Skills

### `error-analysis`
Find what's actually breaking before building metrics. Walks the open-coding → axial-coding → prioritize loop: sample 20–100 traces, label the first failure in each, cluster into 4–8 named categories, and rank by `frequency × severity`. Outputs a failure taxonomy and decides, per failure, whether it needs a cheap code assertion or an LLM judge.

**Triggers:** "do error analysis", "what's breaking in my skill", "open code my traces", "build a failure taxonomy".

### `build-judge`
Build a **binary** LLM-as-judge for one subjective dimension (tone, faithfulness, instruction-following) and validate it properly. The key move: score the judge against human labels using **true-positive rate and true-negative rate separately** — because on imbalanced data a judge can hit 90% accuracy while catching zero real failures. Includes a stdlib-only scoring script that gates on both rates and exits non-zero for CI.

**Triggers:** "build an llm judge", "validate my judge", "llm as judge", "check if my judge agrees with humans".

```bash
# Validate a judge from a CSV of predicted,actual labels:
python3 skills/build-judge/scripts/score.py labels.csv --min-tpr 0.85 --min-tnr 0.85
```

## Install

Local (for development / dogfooding):

```bash
claude --plugin-dir /path/to/skill-evals
```

Then just talk to it — the skills auto-trigger on the phrases above. Or invoke explicitly via `/skill-evals:error-analysis` and `/skill-evals:build-judge`.

## Roadmap (post-0.1)

- `add-assertions` — scaffold deterministic checks from observed failures
- `passk` — pass@k vs pass^k (capability vs reliability) with the unbiased estimator
- `synth-data` — generate grounded synthetic eval sets when you have no traffic
- `eval-runner` agent — run a suite and report

## License

MIT
