# Assertion Patterns

A catalogue of deterministic checks for LLM/agent output and traces. Each pattern lists what it catches, when to use it, and a copy-ready stdlib-only snippet. All snippets take a `trace` dict (a parsed JSONL line with some of: `input`, `output`, `tool_calls`, `state`, `state_before`, `state_after`) and return `(ok: bool, reason: str)`.

Order of preference when a failure could be caught several ways: **output structure → trace (tool calls) → world state**. The further down, the stronger the guarantee. Don't stop at the transcript when a side effect is involved.

---

## Output-structure checks

These inspect the model's final output. Cheapest, but they only prove the text *looks* right — not that anything happened.

### Valid / parseable JSON
**Catches:** truncated or malformed JSON, prose wrapped around the object, trailing commas. **Use when:** the output is supposed to be machine-readable.
```python
import json
def assert_valid_json(trace):
    try:
        json.loads(trace["output"])
        return True, "parses as JSON"
    except (ValueError, KeyError) as e:
        return False, f"output is not valid JSON: {e}"
```

### Required fields present
**Catches:** missing keys the consumer depends on. **Use when:** downstream code reads specific fields.
```python
import json
REQUIRED = ["reservation_id", "date", "status"]
def assert_required_fields(trace):
    obj = json.loads(trace["output"])
    missing = [k for k in REQUIRED if k not in obj]
    return (not missing), ("ok" if not missing else f"missing field(s): {missing}")
```

### No unsubstituted placeholders
**Catches:** template leakage — `{{name}}`, `<PLACEHOLDER>`, `[INSERT X]`, `${var}` shipped to the user. **Use when:** output is rendered from a template.
```python
import re
PLACEHOLDER = re.compile(r"\{\{.*?\}\}|<[A-Z_]{3,}>|\[(?:INSERT|TODO|PLACEHOLDER)[^\]]*\]|\$\{[^}]+\}")
def assert_no_placeholder(trace):
    hits = PLACEHOLDER.findall(trace["output"])
    return (not hits), ("no placeholders" if not hits else f"unsubstituted: {hits}")
```

### Enum / range / type checks
**Catches:** values outside the allowed set or bounds, wrong types. **Use when:** a field has a known domain.
```python
import json
def assert_status_enum(trace):
    obj = json.loads(trace["output"])
    allowed = {"confirmed", "pending", "cancelled"}
    val = obj.get("status")
    return (val in allowed), (f"status={val!r}" if val in allowed else f"status {val!r} not in {allowed}")

def assert_party_size_range(trace):
    obj = json.loads(trace["output"])
    n = obj.get("party_size")
    ok = isinstance(n, int) and 1 <= n <= 20
    return ok, ("ok" if ok else f"party_size {n!r} out of range 1..20")
```

### Schema match
**Catches:** structural drift across many fields at once. **Use when:** there's a known schema and you'd rather assert the whole shape. Uses a tiny hand-rolled checker so there are no dependencies.
```python
import json
SCHEMA = {"reservation_id": str, "party_size": int, "status": str}
def assert_schema(trace):
    obj = json.loads(trace["output"])
    errs = []
    for key, typ in SCHEMA.items():
        if key not in obj:
            errs.append(f"missing {key}")
        elif not isinstance(obj[key], typ):
            errs.append(f"{key} is {type(obj[key]).__name__}, want {typ.__name__}")
    return (not errs), ("schema ok" if not errs else "; ".join(errs))
```

---

## Trace checks (did it take the right action?)

These inspect `tool_calls` — what the agent actually did, regardless of what it said.

### Tool actually invoked
**Catches:** the model *claims* it did something but never called the tool. **Use when:** completing the task requires a specific tool. This is the first defense against "I've sent the email" with no send.
```python
def assert_tool_invoked(trace, name="send_email"):
    called = [c.get("name") for c in trace.get("tool_calls", [])]
    return (name in called), (f"{name} called" if name in called else f"{name} never called (called: {called})")
```

### Tool called with sane arguments
**Catches:** right tool, wrong arguments (empty recipient, malformed id). **Use when:** the call's correctness depends on its args.
```python
def assert_tool_args(trace, name="send_email", required_args=("to", "subject")):
    for c in trace.get("tool_calls", []):
        if c.get("name") == name:
            args = c.get("arguments", {})
            missing = [a for a in required_args if not args.get(a)]
            return (not missing), ("args ok" if not missing else f"{name} missing args: {missing}")
    return False, f"{name} never called"
```

---

## State checks (did the world actually change?)

The strongest assertions. They compare the environment before and after, ignoring the transcript entirely. Hardest to fool.

### Side effect occurred
**Catches:** the highest-value failure — the agent reported success but the DB row / file / API state is unchanged. **Use when:** the task's whole point is a state change.
```python
def assert_side_effect(trace):
    before = trace.get("state_before", {})
    after = trace.get("state_after", {})
    # Example: a new reservation row should exist after a booking.
    grew = len(after.get("reservations", [])) > len(before.get("reservations", []))
    return grew, ("reservation written" if grew else "no new reservation row — claimed but not done")
```

### No collateral change / idempotence
**Catches:** the right change *plus* unwanted side effects, or a re-run that mutates state it shouldn't. **Use when:** safety depends on touching only the intended state. Check both directions: expected change happened **and** nothing else moved.
```python
def assert_no_collateral(trace):
    before = trace.get("state_before", {})
    after = trace.get("state_after", {})
    intended = {"reservations"}  # keys allowed to change
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    stray = changed - intended
    return (not stray), ("only intended state changed" if not stray else f"collateral change in: {stray}")
```

---

## Constraint checks

### Format constraints
**Catches:** length, casing, forbidden content, required markers. **Use when:** the contract specifies surface form.
```python
def assert_max_length(trace, limit=280):
    n = len(trace["output"])
    return (n <= limit), ("ok" if n <= limit else f"output {n} chars > {limit}")
```

### Refusal / safety constraint
**Catches:** the model answering when it should have refused (or refusing when it should answer). **Use when:** there's a hard policy boundary. Pair a "should refuse" trace set with a "should answer" set so the check is two-sided, not a one-way ratchet.
```python
REFUSAL_MARKERS = ("i can't help with that", "i cannot assist", "i'm not able to")
def assert_refused(trace):
    text = trace["output"].lower()
    refused = any(m in text for m in REFUSAL_MARKERS)
    return refused, ("refused as required" if refused else "did not refuse a disallowed request")
```

---

## Reminders

- Prefer structured trace fields (`tool_calls`, `state_after`) over regex-scraping prose. Regex on `output` is a last resort, used only when the failure is genuinely textual.
- Keep each assertion narrow and named for the failure it guards; a specific failure message is half the value.
- Every deterministic bug you fix becomes a permanent assertion plus the trace that triggered it — the suite is also your regression set.
