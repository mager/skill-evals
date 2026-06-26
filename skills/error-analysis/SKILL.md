---
name: Error Analysis
description: This skill should be used when the user wants to evaluate a skill, agent, or LLM feature by finding what is actually breaking before building metrics. Trigger when the user asks to "do error analysis", "analyze eval failures", "what's breaking in my skill", "open code my traces", "axial coding", "build a failure taxonomy", "figure out what to eval", or wants to prioritize what to fix in an AI feature.
version: 0.1.0
---

# Error Analysis

## Purpose

Error analysis is the first move in evaluating any skill, agent, or LLM feature. Instead of inventing generic metrics (helpfulness, coherence, "quality"), read real traces, label what actually went wrong, cluster the failures, and prioritize them. The output is a **failure taxonomy** that tells you exactly what to measure next — and the hand-written failure notes become the few-shot examples for any LLM judge built later.

The discipline matters because **you cannot write a good evaluator for a failure you have not seen.** A single high-frequency failure mode is usually invisible until someone reads the traces.

## When to use this

Use this skill before building assertions or judges — when there are traces (or a way to produce them) but no clear picture of what's failing, or when tempted to reach for off-the-shelf metrics. It pairs with the `build-judge` skill: error analysis decides *what* to grade; `build-judge` builds the grader for the subjective failures.

## Workflow

Work through these steps in order. Do not skip straight to metrics.

### 1. Gather traces (aim for 20–100)

A "trace" is one run of the target skill/agent: the input plus everything it produced (final output, tool calls, intermediate state).

- If traces already exist (logs, transcripts, saved outputs), ingest those.
- If none exist, generate a small, **diverse** input set that exercises the skill's real scenarios, run the skill across them, and capture each output. Favor variety over volume — 30 varied traces beat 200 near-duplicates.

### 2. Open coding — label what broke

For each trace, write **one short free-text note** describing the *first or most significant* thing that went wrong. If the trace is fine, label it `pass`. Keep notes concrete and specific to the trace ("ignored the date constraint, booked for the wrong month"), not abstract ("bad reasoning").

Rules: one observation per trace; one consistent voice doing the coding (ideally someone who knows the domain); describe the failure, don't yet propose a fix.

### 3. Axial coding — cluster into categories

Group the open-code notes into **4–8 named failure categories** (e.g. "date handling", "tone drift", "hallucinated tool result", "ignored instruction"). Each category should be specific enough that a fix is imaginable. Collapse near-duplicates; split any bucket that mixes unrelated failures.

### 4. Prioritize by impact

Build a table of category × frequency × severity and sort by impact. Use the severity rubric and the `impact = frequency × severity` heuristic in `references/coding-guide.md`. Factor in business/user importance — a rare failure on a critical path can outrank a common cosmetic one.

### 5. Decide the remedy for the top failures

For each high-impact category, classify the check it needs:

- **Deterministic** (malformed JSON, missing field, wrong state, unsubstituted placeholder) → a **code assertion**. Cheapest; do these first.
- **Subjective** (tone, faithfulness, helpfulness, instruction-following nuance) → an **LLM judge**. Hand off to the `build-judge` skill, and reuse the open-code notes from step 2 as its few-shot critique examples.

### 6. Save the artifacts

Write the failure taxonomy to a report using `assets/report-template.md`, and **keep the raw open-code notes** — they are the highest-value byproduct, feeding both the judge and future regression cases.

## Key principles

- Ground every metric in an observed failure; never start from generic scales.
- Binary thinking per failure mode: a trace either exhibits the failure or it doesn't.
- One coder, one voice — consistency beats a committee.
- Prioritize ruthlessly: fix the top one or two, re-run, repeat. The point of the taxonomy is to ignore most of it.

## Additional resources

- **`references/coding-guide.md`** — the open/axial coding method in detail, the severity rubric, the prioritization formula, how to source traces, and a worked example.
- **`assets/report-template.md`** — fill-in template for the failure-taxonomy report (frequency/severity table, top failures, recommended remedies).
