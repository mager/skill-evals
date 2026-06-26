# Error Analysis: Coding Guide

Detailed method for the open coding → axial coding → prioritize workflow. Read this when running an error-analysis pass.

## Why this method

Error analysis is borrowed from qualitative research. "Coding" here means *labeling data*, not writing software. The goal is to discover the real failure modes of an AI feature from evidence, rather than guessing at metrics. Teams that skip this step almost always build judges for failures that don't matter and miss the one that does.

A canonical example: an apartment-leasing assistant was failing on date handling in ~66% of traces — by far its biggest problem — and nobody knew until someone read the transcripts. Fixing that one category took success from 66% to 95%. No generic "helpfulness" metric would ever have pointed there.

## Sourcing traces

A good trace set is **diverse and representative**, not large.

- **From production:** sample real logs/transcripts. Stratify across features, user types, and time so you don't over-sample one path.
- **No production yet:** construct inputs across the dimensions that matter (features × scenarios × user personas), run the skill, and capture outputs. Generate inputs one scenario at a time so they don't collapse into near-duplicates.
- **Capture the whole trace:** input, final output, and — for agents — the tool calls and resulting state. Failures often live in the steps, not the final text.

Target 20–100 traces. Below ~20 you can't see frequency; above ~100 the marginal trace rarely teaches you anything new in a first pass.

## Open coding

For each trace, write one short, concrete note about the **first or most significant** failure. Pass-only traces get the note `pass`.

Good open codes are specific and observational:
- ✅ "Claimed it sent the email but no send_email tool call appears in the trace."
- ✅ "Answer drifted into a formal tone after the user asked for casual."
- ❌ "Bad output." (not specific)
- ❌ "Should add retry logic." (a fix, not an observation)

Guidelines:
- **One observation per trace.** If a trace has several failures, record the most important; the rest surface as patterns across other traces.
- **One coder.** A single consistent voice produces a coherent taxonomy. A domain expert is ideal.
- **Describe, don't solve.** Fixes come after prioritization.

## Axial coding

Cluster the open codes into 4–8 named categories. Each category is a candidate failure mode you might eventually measure.

- Name categories by the failure, not the fix: "date handling", "instruction ignored", "hallucinated fact", "format invalid".
- Merge synonyms; split any bucket holding genuinely different failures.
- If you end up with >8 categories, the granularity is too fine for a first pass — group upward. If you have 1–2, the granularity is too coarse — look harder.

An LLM can help cluster a large pile of notes, but a human should name and sanity-check the final categories.

## Severity rubric

Rate each failure category's severity when it occurs:

| Severity | Meaning | Examples |
|----------|---------|----------|
| **S3 — Critical** | Wrong action in the world, data loss, safety/policy violation, or a confidently wrong answer the user will act on | Issued wrong refund; deleted the wrong record; fabricated a citation |
| **S2 — Major** | Task not completed, or completed wrong in a way the user will notice and have to redo | Ignored a constraint; returned malformed output that breaks downstream; missed a required step |
| **S1 — Minor** | Task essentially succeeds; the flaw is cosmetic or mild | Slightly off tone; verbose; minor formatting nit |

## Prioritization

Compute impact for each category:

```
impact = frequency × severity_weight × business_weight
```

- **frequency** = share of traces exhibiting the failure (e.g. 0.30).
- **severity_weight** = S1→1, S2→3, S3→9 (roughly order-of-magnitude jumps so a critical failure isn't drowned out by a common cosmetic one). Tune to taste.
- **business_weight** = optional multiplier (default 1) for failures on a critical path or a flagship use case.

Sort descending. Address the top one or two, ship the fix, then re-run error analysis on fresh traces. Failure distributions shift as you fix things — yesterday's #3 is often today's #1.

## Remedy decision

For each prioritized failure, pick the cheapest check that catches it:

| Failure type | Detectable by | Build |
|--------------|---------------|-------|
| Malformed output, missing field, wrong state, unsubstituted placeholder | a few lines of code | **Code assertion** (free, no drift) |
| Tone, faithfulness, helpfulness, nuance of instruction-following | judgment | **LLM judge** — use the `build-judge` skill |

Always exhaust deterministic assertions before reaching for a judge. Assert on the *state of the world* (did the tool actually fire? did the row change?), not just on what the transcript claims.

## Worked example (abbreviated)

20 traces of a scheduling agent, open-coded, then clustered:

| Category | Frequency | Severity | Impact | Remedy |
|----------|-----------|----------|--------|--------|
| Date handling (wrong day/month) | 0.40 | S3 (9) | 3.6 | Code assertion on parsed date + LLM judge on intent |
| Ignored "no weekends" constraint | 0.20 | S2 (3) | 0.6 | Code assertion against rule |
| Overly formal tone | 0.25 | S1 (1) | 0.25 | LLM judge (tone) — low priority |
| Verbose confirmations | 0.15 | S1 (1) | 0.15 | Defer |

Top priority is unambiguous: date handling. Everything below it waits until that's fixed and re-measured.
