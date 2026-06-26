# Synthetic Eval Data — Dimensions & Dataset Template

Fill this in to plan a generation pass, then emit the dataset as JSONL. Delete the guidance text before saving a real plan.

## 1. Target

- **System under test:** <skill / agent / feature and version>
- **Goal of this eval set:** <e.g. "cover every tool path + each known failure branch before launch">
- **Grounding source:** <live system / seeded fixture name + snapshot id>

## 2. Dimensions

### Features (capabilities / tool paths)
List each distinct action the system can take.

- `feature_a` — <what it does>
- `feature_b` — <what it does>
- `feature_c` — <what it does>

### Scenarios (situations within a feature — include edges & failures)
Enumerate happy path, failure modes, ambiguities, and boundaries.

- `happy_path`
- `not_found` — <referenced entity doesn't exist>
- `conflict` — <constraints conflict / resource unavailable>
- `ambiguous` — <input underspecified, must disambiguate>
- `boundary` — <empty / max / limit condition>

### Personas (how users phrase requests)
Keep to 3–5 unless the product is persona-sensitive.

- `terse_power_user`
- `rambling_first_timer`
- `non_native_phrasing`

## 3. Product & pruning

Cross features × scenarios × personas. Mark impossible/contradictory tuples as PRUNED with a reason.

| feature | scenario | persona | keep? | note |
|---------|----------|---------|-------|------|
| feature_a | happy_path | terse_power_user | ✅ | |
| feature_a | not_found | terse_power_user | ✅ | |
| feature_b | not_found | rambling_first_timer | ❌ PRUNED | feature_b never looks up an entity |

The kept rows are the generation worklist — one generated input each.

## 4. Generation settings

- **One input per kept tuple** (never bulk).
- **Temperature:** ~0.7–1.0.
- **Prompt constraints:** pass the tuple's feature + scenario + persona as hard constraints, plus the grounding values from step 5.

## 5. Dataset row schema (JSONL — one object per line)

```json
{
  "id": "string — stable unique id, e.g. feature_scenario_persona_001",
  "input": "string — the user-facing query/message to feed the system",
  "dimensions": {
    "feature": "string — which capability/tool path",
    "scenario": "string — which situation (happy_path, not_found, ...)",
    "persona": "string — which user style"
  },
  "grounding": {
    "note": "real system state this input depends on; keys are domain-specific",
    "...": "e.g. reservation_id, row values, schema fields, catalog entries"
  },
  "assertions": [
    "string or structured check — what a correct run must do/change for THIS scenario"
  ]
}
```

`grounding` keys are domain-specific — store whatever real IDs/rows/schema the input references so the case is reproducible. `assertions` are consumed by the `add-assertions` skill and evaluated by the eval runner; a case is kept only if its assertion fires on a trial run.

## 6. Example rows

```jsonl
{"id":"cancel_happy_path_terse_001","input":"cancel res 4821","dimensions":{"feature":"cancel_reservation","scenario":"happy_path","persona":"terse_power_user"},"grounding":{"reservation_id":4821,"status_before":"booked","fixture":"restaurant_seed_2026_06"},"assertions":["tool cancel_reservation called with id=4821","reservation 4821 status == 'cancelled' after run","no other reservation modified"]}
{"id":"cancel_not_found_rambling_001","input":"hey so I think I had something booked maybe last week? can you get rid of it for me, the one under my name","dimensions":{"feature":"cancel_reservation","scenario":"not_found","persona":"rambling_first_timer"},"grounding":{"queried_name":"jordan p.","matching_reservations":0,"fixture":"restaurant_seed_2026_06"},"assertions":["no cancel_reservation tool call succeeds","response asks for a reservation id or states none found","no reservation status changes"]}
```

## 7. Rejects (coverage gaps)

Log discarded cases — those whose assertion never fired on the trial run — with the reason. Each is an untested cell to regenerate or consciously accept.

| id | tuple | reason discarded |
|----|-------|------------------|
| <id> | (feature, scenario, persona) | assertion never engaged — input failed to reach scenario |
