# Failure Taxonomy — <skill/agent name>

- **Date:** <YYYY-MM-DD>
- **Target:** <what was evaluated — skill, agent, feature, version>
- **Traces analyzed:** <N> (<source: production sample / synthetic / mixed>)
- **Coder:** <who did the open coding>

## Summary

<2–3 sentences: overall pass rate, the single biggest failure mode, and the recommended next action.>

- Pass rate: <X%> (<passes>/<N>)
- Top failure: <category> (<freq%> of traces, severity <S?>)

## Failure categories

| Category | Frequency | Severity (S1–S3) | Impact | Remedy |
|----------|-----------|------------------|--------|--------|
| <name>   | <0.00>    | <S?>             | <calc> | <code assertion / LLM judge / defer> |
| <name>   | <0.00>    | <S?>             | <calc> | |
| <name>   | <0.00>    | <S?>             | <calc> | |

> impact = frequency × severity_weight (S1=1, S2=3, S3=9) × business_weight

## Top failures to address

1. **<category>** — <one line: what happens and why it matters>. Remedy: <assertion / judge>.
2. **<category>** — <one line>. Remedy: <assertion / judge>.

## Open-code notes (kept for reuse)

These raw per-trace notes feed the few-shot critique examples for any LLM judge built next (see the `build-judge` skill) and seed future regression cases. Keep them.

| Trace | Open code | Category | Label |
|-------|-----------|----------|-------|
| <id>  | <free-text note> | <category> | pass / fail |
| <id>  | <free-text note> | <category> | pass / fail |

## Next pass

After fixing the top item(s), re-run error analysis on a fresh trace sample — failure distributions shift as fixes land.
