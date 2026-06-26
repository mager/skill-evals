---
name: Add Assertions
description: This skill should be used when the user wants to turn deterministic failures into runnable code checks for a skill, agent, or LLM feature. Trigger when the user asks to "add assertions", "scaffold assertions", "write code checks for my skill", "deterministic eval checks", "assert my agent output", "check the output is valid JSON / has the right fields / actually called the tool", or wants the cheapest eval layer before reaching for an LLM judge.
version: 0.1.0
---

# Add Assertions

## Purpose

Assertions are the cheapest rung of the eval ladder: plain code that checks an output or trace for a known failure. No model call, no labels, zero grader drift, and they run in milliseconds. Any failure that a few lines of code can detect should be an assertion — not an LLM judge.

The output of this skill is a runnable assertion suite that turns the deterministic items from an error-analysis pass into a CI gate.

**The principle that matters most: assert on the state of the world, not the transcript.** Models routinely *claim* success they did not achieve — "I've sent the email" when no `send_email` call occurred, "Updated the record" when the row is unchanged. A transcript-only check passes; the user is misled. Whenever a failure involves a side effect, assert against the actual effect (the tool call, the DB row, the file, the API state), never the model's narration of it.

## When to use this

Use immediately after the `error-analysis` skill produces a failure taxonomy: every failure tagged *deterministic remedy* becomes an assertion here. Use it **before** `build-judge` — exhaust the free, drift-proof checks before spending labeled data on an LLM judge. The suite this produces is what the `eval-runner` agent executes and reports on.

Reach for an LLM judge only for the residue: genuinely subjective failures (tone, faithfulness, nuance) that no assertion can express.

## Workflow

### 1. Collect the deterministic failures

Pull the failures marked "code assertion" from the error-analysis taxonomy (or, absent a formal pass, list the concrete, checkable things that have gone wrong: malformed JSON, missing field, placeholder left in, wrong tool, no side effect). Each becomes one assertion.

### 2. Pick the cheapest check per failure

For each failure, choose the simplest check that catches it. Consult `references/assertion-patterns.md` for the catalogue. Prefer, in order: a structural check on the output (parses? field present? in range?), then a trace check (was the right tool called with sane args?), then a state check (did the world actually change, and *only* as intended?). State checks are the strongest and the easiest to fool yourself into skipping — don't.

### 3. Write the assertion

Copy `assets/assertions_template.py` into the project and adapt it. Each assertion is a small function that takes a trace and returns pass/fail with a short reason. Keep each one narrow and named for the failure it guards (`assert_valid_json`, `assert_tool_invoked`, `assert_no_placeholder`). A narrow assertion that fails tells you exactly what broke; a kitchen-sink check does not.

Guidelines:
- One failure mode per assertion.
- Make the failure message specific ("missing field `reservation_id`", not "bad output").
- Check both directions for state: the expected change happened **and** nothing else changed (no collateral damage / idempotence).
- Assert against structured trace data (`tool_calls`, `state`), not by regex-scraping prose, wherever the trace provides it.

### 4. Run over a trace set

Point the runner at a JSONL file of traces — one JSON object per line with whatever fields apply (`input`, `output`, `tool_calls`, `state`, `state_before`/`state_after`). The runner applies every enabled assertion to every trace and prints a pass/fail grid plus a summary. Each trace is the input-plus-everything-produced; capture tool calls and state, not just the final text, or the state assertions have nothing to check.

### 5. Wire into CI

The runner exits non-zero if any assertion fails on any trace, so it drops straight into a CI step or pre-commit hook. The discipline: when a new deterministic bug is found, add the trace that triggered it to the JSONL set and an assertion that catches it, in the same change. Fixed bugs then stay fixed — the assertion suite doubles as a regression set.

## Key principles

- Assert on the world, not the transcript. A claimed action is not a completed action.
- Cheapest check that catches the failure; assertions before judges.
- One failure per assertion; specific failure messages.
- Every fixed deterministic bug becomes a permanent assertion + regression trace.

## Additional resources

- **`references/assertion-patterns.md`** — catalogue of common assertion patterns (JSON validity, required fields, placeholders, enum/range/type, schema match, tool-invoked, side-effect-occurred, no-collateral-change, format/refusal constraints) with copy-ready snippets, what each catches, and when to use it.
- **`assets/assertions_template.py`** — runnable stdlib-only Python: labeled assertion functions plus a JSONL trace runner that reports pass/fail per assertion per trace and exits non-zero on any failure (CI-ready). Copy and adapt.
