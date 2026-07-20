---
name: Skill Lift
description: This skill should be used when the user wants to measure whether a SKILL.md actually improves agent performance. Trigger when the user asks to "measure skill lift", "does my skill help", "with/without eval", "A/B test my skill", "skill lift", "benchmark my skill", "does the skill earn its context window", or wants to compare two skill versions against each other.
version: 0.1.0
---

# Skill Lift

## Purpose

A SKILL.md is a prompt. Prompts rot, drift, or never worked in the first place. **Skill lift** treats the skill itself as the unit under test: run the same task set with and without the skill loaded, hold the model constant, and measure the difference.

This is the only way to know whether your skill is paying rent.

The method is deliberately simple — it's the same graders you already have (assertions, LLM judge from `build-judge`), applied twice under two conditions. What's specific here is the **paired structure** and the **re-run cadence**: a skill tuned against one model version can stop working silently after the next one.

## When to use this

- Before publishing a skill — confirm it actually helps before asking others to load it.
- After a model update — skills can break across model versions; re-run lift to check.
- When comparing two skill versions — same task set, variant A vs variant B (instead of baseline).
- After any substantial skill edit — treat it like a regression test.

## Workflow

### 1. Define your task set (10–30 tasks)

Pick tasks that are representative of the skill's target use case. Aim for diversity — edge cases, common cases, failure-prone cases. More tasks = more statistical confidence; 10 is a reasonable start, 30 gives a cleaner signal.

Write each task as a prompt the agent will receive:

```
task_id,prompt
t01,"Refactor this function to use a list comprehension: ..."
t02,"Add type hints to this class: ..."
t03,"Write a docstring for this function: ..."
```

Or JSONL:
```jsonl
{"task_id": "t01", "prompt": "Refactor this function..."}
```

### 2. Choose your grader

Pick the cheapest grader that catches the failures your skill targets:

- **Deterministic assertion** — output contains X, passes tests, valid JSON, etc.
- **LLM judge** — for subjective dimensions (use `build-judge` to validate it first)

The grader must return a **binary pass/fail per run**. If you have multiple dimensions, sum them or pick the one most central to the skill's value.

### 3. Run the WITHOUT condition

Run each task with the skill **not loaded**. Record results:

```
task_id,condition,success
t01,without,pass
t02,without,fail
t03,without,pass
```

For noisy tasks (LLM output varies), run each task 3–5 times per condition and average. The `passk` skill handles multi-sample statistics if needed.

### 4. Run the WITH condition

Re-run the same task set with the skill loaded. Same model, same temperature, same grader.

```
task_id,condition,success
t01,with,pass
t02,with,pass
t03,with,pass
```

Keep everything else constant — the only thing that should differ is whether the skill is in context.

### 5. Compute lift

```bash
python3 scripts/lift.py results.csv
```

Output:
```
Skill lift report — 3 tasks, 6 runs

Condition    Pass rate
-----------  ---------
without       67% (2/3)
with         100% (3/3)
lift          +33pp

Task breakdown:
  t01  without=pass  with=pass   →  no change
  t02  without=fail  with=pass   →  FIXED
  t03  without=pass  with=pass   →  no change

No regressions.
```

Tasks where lift is negative ("BROKE") are regressions — the skill hurt performance on those inputs. SkillsBench found 16 of 84 tasks got *worse* with skills loaded; inspect those first.

### 6. Inspect the regressions

For any task where `with` performs worse than `without`:

1. Read the skill's instructions — are there rules that would mislead on this task?
2. Check if the task is in scope — skills with broad instructions sometimes override correct behavior on out-of-scope inputs.
3. Tighten the triggering conditions or add a guard clause rather than expanding the skill.

### 7. Re-run after model updates

Skills are prompt artifacts; they're written against a model's behavior at a point in time. After any model update, re-run the same lift benchmark. Track lift across versions — it's a leading indicator of silent degradation.

## Key principles

- Hold everything constant except the skill. Same model, same temperature, same grader, same task set.
- Run at least 10 tasks. A lift on 3 tasks is noise.
- Negative lift on individual tasks is a signal, not an anomaly. Inspect them.
- Compact, focused skills consistently outperform comprehensive ones. SkillsBench: +18.8pp for curated compact skills vs −2.9pp for exhaustive ones.
- Self-generated skills (ask the model to write its own SKILL.md) are net negative (−1.3pp). Curation isn't optional.
- The skill's name, description, and triggering metadata are part of the artifact under test. A poorly-described skill fails at the discovery step before the instructions even run.

## Version comparison

To compare two skill versions (instead of skill vs no-skill), use `condition` values of `v1` and `v2`:

```
task_id,condition,success
t01,v1,pass
t01,v2,fail
...
```

```bash
python3 scripts/lift.py results.csv --baseline v1 --treatment v2
```

## Additional resources

- **`references/ab-design.md`** — paired A/B design rationale, sample size guidance, statistical significance caveats, and how to interpret spiky per-task results.
- **`scripts/lift.py`** — stdlib-only Python; computes per-task lift and aggregate pass rates from CSV or JSONL, flags regressions, supports custom baseline/treatment condition names.
