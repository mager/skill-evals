# A/B Design for Skill Lift Evals

## Why paired design, not independent groups

Paired design means every task runs under both conditions (with and without the skill). This is better than running different tasks under different conditions because it cancels out task difficulty as a confounder.

Without pairing: high lift might mean the treatment group got easier tasks.
With pairing: the same task runs twice. Task difficulty is held constant.

## Choosing your task set

**10 tasks minimum.** Below 10, a single task swinging IMPROVED or BROKE produces dramatic-looking but meaningless numbers.

**30 tasks for publishing or gating a decision.** At 30, you have enough signal to see spiky per-task results (some tasks improve, some regress) without the aggregate hiding the story.

**Diversity > volume.** 15 varied tasks beat 30 near-duplicates. Vary:
- Input length and complexity
- Edge cases vs. happy paths
- Failure-prone scenarios you identified in error analysis
- Tasks where you expect the skill to help vs. tasks that are out of scope

## How many runs per condition?

If your grader is **deterministic** (code passes tests, JSON validates): 1 run per condition per task is sufficient.

If your grader is **non-deterministic** (LLM judge, model output varies): run 3–5 times per condition per task and treat success as "majority pass" or average the score. The `passk` skill handles multi-sample statistics for the single-condition case; for lift you can compute per-condition pass rates from the aggregated counts.

## Reading spiky per-task results

Aggregate lift hides the most important information. Always look at the task breakdown:

- **Tasks where lift is large and positive**: the skill is doing real work here. Check why — is the instruction precise? Is the triggering accurate?
- **Tasks where lift is negative (regressions)**: the skill is interfering with correct behavior. This is the most actionable finding. Common causes: overly broad instructions that override correct behavior on out-of-scope inputs, conflicting rules, instructions tuned too tightly on one model version.
- **Tasks where lift is zero**: the skill is neutral. These might be out of scope, or the model didn't need the guidance.

SkillsBench (84 tasks, 11 domains) found +16pp average lift from curated skills — but that average hid healthcare at +52pp, software engineering at +4.5pp, and 16 tasks that got *worse*. The regressions were diagnostic: they pointed to instructions that were correct for the domain but misleading on edge cases.

## Statistical significance

For most practical skill development, you don't need formal significance testing. The purpose is development feedback, not publication.

If you do want a significance test: McNemar's test is the right choice for paired binary outcomes (two conditions, same tasks). It tests whether the number of tasks that flipped FAIL→PASS is significantly different from PASS→FAIL.

Rough rule of thumb: if your lift is ≥10pp and you have ≥20 tasks with no regressions, trust it. If your lift is <5pp or you have regressions, inspect the task breakdown before acting.

## Comparing two skill versions

To compare v1 vs v2 (instead of without vs with), the method is identical — just substitute v1 as baseline and v2 as treatment. This is useful for:
- Iterative skill refinement (does v2 beat v1?)
- Testing compact vs. comprehensive versions
- Testing different triggering descriptions

The `lift.py --baseline v1 --treatment v2` flag handles this directly.

## Re-run cadence

Skills are prompt artifacts written against a specific model's behavior. After any model update:

1. Re-run the same task set under both conditions.
2. Compare the new lift to the previous lift.
3. A drop in lift (especially new regressions) signals that the model's behavior changed in a way that interacts with the skill's instructions.

Treat this the same as a regression test in software: the benchmark baseline is a snapshot; re-running it is maintenance.

## Discovery is part of the eval

SkillsBench found that skills force-loaded into context scored 55.4% on their hardest setting, while realistic retrieval from a noisy pool of ~34,000 skills landed at 38.4% (vs. 35.4% no-skills baseline). The skill's name, description, and triggering conditions are part of the artifact being tested — not metadata about it.

When lift is lower than expected, check:
- Does the skill's `description` frontmatter accurately describe when it should trigger?
- Would a model retrieving from a large skills catalog know to load this one given the task?
- Is the trigger phrase in the SKILL.md's `description:` specific enough to avoid false positives?
