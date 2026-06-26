# Synthetic Eval Data: Generation Method

The full method behind the five steps in SKILL.md. Read this when running a generation pass or deciding how to structure dimensions.

## Why synthetic data at all

Evals work best when grounded in real failures (see `error-analysis`). Pre-launch there are no real traces, so the choice is between *no eval set* and a *synthetic* one. A synthetic set built carelessly is worse than useless — it gives false confidence while testing a sliver of behavior. The method here exists to make synthetic data **cover the space deliberately** and **provably trigger** the scenarios it claims to.

## Why one-per-tuple beats bulk generation

The single most important rule: generate **one input per (feature, scenario, persona) tuple**, not a bulk batch.

When a model is asked for "50 test cases for a reservation agent" in one prompt, its outputs regress toward a few dominant shapes — the diversity collapses. You get fifteen variations of "Book a table for two on Friday" and zero cases for "modify party size when the new size exceeds capacity." The model optimizes for plausible-looking volume, not coverage. Measured eval sets generated this way routinely leave whole tool paths and every failure branch untested.

One-per-tuple inverts the control. The *enumeration* decides coverage; the model only fills in surface phrasing for a cell you already chose. Each prompt carries the three labels as hard constraints ("the user is a terse power user; they want to cancel; the reservation does not exist"), so every output targets a distinct, named situation. Diversity becomes a property of the matrix, not a hope about the sampler.

Use **moderate temperature** (≈0.7–1.0): high enough that phrasings vary across personas, low enough that the input stays on-task for its tuple. Generate independently per tuple so cases don't condition on each other and converge.

## Choosing dimensions

The dimensions are the design surface — spend the most effort here.

- **Features** = the capabilities or tool paths the system can take. Read the tool list / skill spec and list each distinct action. One feature per branch the code can take.
- **Scenarios** = the situations within a feature, and this is where edge cases live. For each feature, enumerate at minimum: the happy path, each known failure mode, each ambiguity the system must resolve, and each boundary (empty, max, conflicting, missing-permission). Error analysis on any existing traces is the best source; absent that, walk the code paths and the error branches.
- **Personas** = how different users phrase and structure requests: terse vs. rambling, precise vs. vague, adversarial, non-native phrasing, multi-intent in one message. Personas mostly stress *parsing and robustness*; keep the set small (3–5) unless the product is genuinely persona-sensitive.

Heuristic for sizing: features × scenarios is the real coverage target; personas multiply it for robustness. If the product is small, `|features| × |scenarios| × |personas|` may be a few dozen cases — fine. If it explodes into thousands, sample personas rather than crossing all of them, and keep the full feature × scenario cross.

## Pruning the product

Not every tuple is meaningful. Some `(feature, scenario, persona)` combinations are contradictory or impossible (e.g. a "no availability" scenario for a feature that doesn't query availability). Prune those **explicitly** and record the reason — an intentional prune is coverage information; a silent gap is a bug. Keep the surviving tuple list as the generation worklist.

## Grounding techniques

An ungrounded input ("cancel reservation #99999") routes nowhere and tests nothing. Ground each case in **real system state**:

- **Real IDs / rows:** query the live system or a seeded fixture for an actual record that matches the scenario (a reservation that *does* exist for the cancel-happy-path; one that *doesn't* for the cancel-missing case). Store the chosen values on the case.
- **Real schemas:** when the input must reference fields, pull names/types from the actual tool or table schema so the case stays valid as the schema evolves.
- **Real catalog/content:** use genuine product names, locations, dates within the system's valid range — not lorem-ipsum that the system will reject before reaching the logic under test.
- **Seeded fixtures for reproducibility:** if hitting production state is undesirable, snapshot a fixture database once and ground against it, so the eval set is deterministic and shareable.

Record grounding values in the case's `grounding` object so a run is reproducible and a reviewer can see exactly what real state the input depends on.

## Validation by assertion

Generation is not done when the text exists — it's done when the case is proven to trigger its scenario.

1. Attach assertions to each case (see `add-assertions`): a programmatic description of what a correct run must do or change for *this* scenario. The "no availability" case asserts the agent surfaces unavailability and books nothing; the cancel-happy-path asserts the row's status flips to cancelled.
2. **Run each synthetic input once** through the target system.
3. Check whether the assertion *engages* — does the run actually reach the path the case is about? (An assertion that can never fire for a given input means the input missed its scenario.)
4. **Discard** any case whose assertion never engages, and log it to a rejects file with the reason. These are coverage gaps: the tuple wanted a scenario the generated input failed to produce. Regenerate that tuple if the cell matters.

What survives is a dataset where every row is known — not assumed — to exercise a named scenario.

## Dedup and coverage checks

- **Dedup:** even with one-per-tuple, two personas can phrase a cell almost identically. Cheap defense: normalize and hash inputs, or embed and drop near-duplicates above a similarity threshold. Prefer regenerating the collapsed cell over deleting coverage.
- **Coverage report:** after pruning, generation, and validation, tabulate kept cases per `(feature, scenario)`. Any cell with zero surviving cases is an untested path — the most valuable output of the whole pass. Fill it or consciously accept the gap.

## How the output feeds the rest of skill-evals

- **`add-assertions`:** the `assertions` array on each row is exactly what that skill scaffolds and maintains; synth-data produces the inputs, add-assertions sharpens the checks.
- **Eval runner:** the JSONL dataset is the runner's input — one line per test, assertions evaluated per run, results aggregated.
- **`build-judge`:** for scenarios whose correctness is subjective, the synthetic inputs become the cases a judge grades; once humans label a sample, those labels validate the judge (TPR/TNR).
- **`error-analysis`:** once the feature ships and produces real traces, re-derive the dimensions from observed failures. Synthetic data bootstraps the eval set; real traffic should progressively replace and correct it.
