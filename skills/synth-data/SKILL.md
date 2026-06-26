---
name: Synthetic Eval Data
description: This skill should be used when the user needs to build an eval set but has no production traffic yet, or not enough of it. Trigger when the user asks to "generate synthetic eval data", "make an eval set", "generate test cases", "I have no production traffic", "bootstrap evals", "build a synthetic dataset for my skill", "create test inputs", or wants to exercise every tool/scenario/edge case of a new skill or agent before it ships.
version: 0.1.0
---

# Synthetic Eval Data

## Purpose

A good eval set is built from real traces. Before a skill or agent ships, there are none — and "just write some test cases" tends to produce a handful of near-identical happy-path inputs that exercise nothing interesting. This skill generates a **realistic, diverse, grounded** eval set from scratch by enumerating what the system must handle, generating one input per combination, anchoring each in real system state, and keeping only the inputs that provably trigger their intended scenario.

The output is a dataset that covers the feature/scenario/persona space deliberately rather than accidentally, ready to feed `add-assertions`, `build-judge`, and the eval runner.

## When to use this

- A new skill, agent, or feature has **no traffic history** to sample from.
- Existing traffic is too thin or too uniform to cover the edge cases that matter.
- A specific need to **exercise every tool, scenario, or edge case** before launch — e.g. confirming each tool path and each failure branch has at least one test.

Use after a rough sense of the system's intended behavior exists, and before building judges or wiring CI. Pairs with `add-assertions` (every synthetic case carries assertions) and `error-analysis` (real traces, once they exist, refine the dimensions discovered here).

## The method

Generation quality comes from structure, not volume. Follow these five steps in order.

### 1. Define the dimensions

Enumerate the axes the system must handle, in three families:

- **Features** — the distinct capabilities or tool paths (e.g. `book_reservation`, `cancel`, `modify_party_size`).
- **Scenarios** — the situations within a feature, including edge and failure cases (e.g. `happy path`, `no availability`, `ambiguous date`, `conflicting constraints`).
- **Personas** — the kinds of users and how they phrase things (e.g. `terse power user`, `rambling first-timer`, `non-native speaker`).

Aim for coverage, not exhaustiveness — the dimensions that change system behavior, not every cosmetic variant. Record them with `assets/dimensions-template.md`.

### 2. Take the cartesian product

Cross the dimensions into tuples: `(feature, scenario, persona)`. Each tuple is one cell of the coverage matrix and will become exactly one test case. Drop nonsensical combinations explicitly (note why), so the kept set is intentional. The tuple list **is** the spec for what to generate.

### 3. Generate one input per tuple

Generate **one** query per tuple, at **moderate temperature**, with the tuple's three labels in the prompt as constraints. Do not ask a model for "50 examples" in one shot — bulk generation collapses into a few repeated shapes and silently under-covers the space (see `references/generation-method.md`). One-per-tuple guarantees each input targets a distinct, named cell.

### 4. Ground every input in real system state

A synthetic input that references invented IDs or non-existent records tests nothing. Anchor each case in **real state**: actual record IDs, real database rows, real tool schemas, real catalog entries. Pull the grounding values from the live system (or a seeded fixture), and store them on the case so the input is reproducible and actually routable.

### 5. Validate by assertion, then discard the duds

Attach one or more **programmatic assertions** to each case describing what a correct run must do (see `add-assertions`). Then **run each synthetic input once** through the target system and check that its assertion *fires* — i.e. the case genuinely reaches the scenario it claims. Discard any input whose assertion never engages: it failed to trigger the intended path and would only add noise. What survives is a dataset where every row is known to exercise a named scenario.

## Output

Write the dataset as JSONL, one case per line, following the schema in `assets/dimensions-template.md`:

```
{"id": "...", "input": "...", "dimensions": {"feature": "...", "scenario": "...", "persona": "..."}, "grounding": {...}, "assertions": [...]}
```

This format feeds directly into the eval runner (each line is a test) and into `add-assertions` (the `assertions` array). Keep the discarded cases in a separate file with the reason, so coverage gaps are visible.

## Key principles

- Structure beats volume — enumerate the space, then fill it one cell at a time.
- One input per tuple; never bulk-generate.
- Grounded in real state, or it tests nothing.
- A case earns its place only by firing its assertion.
- Re-derive dimensions from real traces once they exist; synthetic data is a bootstrap, not a permanent substitute.

## Additional resources

- **`references/generation-method.md`** — the full method: why one-per-tuple beats bulk (diversity collapse), how to choose dimensions, grounding techniques, validation-by-assertion, dedup/coverage checks, and how the output feeds `add-assertions` and the eval runner.
- **`assets/dimensions-template.md`** — fill-in template for declaring features/scenarios/personas, the JSONL row schema, and concrete example rows.
