#!/usr/bin/env python3
"""Deterministic assertion suite for LLM / agent traces.

Copy this file into your project and adapt it. Each assertion is a small
function that takes one `trace` (a parsed JSONL line) and returns
`(ok: bool, reason: str)`. The runner applies every ENABLED assertion to
every trace, prints a pass/fail grid, and exits non-zero if anything fails —
so it drops straight into CI or a pre-commit hook.

Core principle: assert on the STATE OF THE WORLD, not the transcript. A model
that says "I sent the email" has not necessarily sent it. Where a failure
involves a side effect, check the effect (tool_calls / state), never the prose.

Trace format (JSONL — one JSON object per line). Include whatever applies:
  {
    "id": "t1",
    "input": "...user request...",
    "output": "...final text or JSON the model returned...",
    "tool_calls": [{"name": "send_email", "arguments": {"to": "a@b.com"}}],
    "state_before": {"reservations": []},
    "state_after":  {"reservations": [{"id": "r1"}]}
  }

Usage:
  python3 assertions_template.py traces.jsonl
  python3 assertions_template.py traces.jsonl --only assert_valid_json,assert_tool_invoked
"""

import argparse
import json
import re
import sys

# ---------------------------------------------------------------------------
# Assertions. Each: trace(dict) -> (ok: bool, reason: str).
# Edit these / add your own. Name each for the single failure it guards.
# Adapt the constants (REQUIRED_FIELDS, TOOL_NAME, etc.) to your domain.
# ---------------------------------------------------------------------------

REQUIRED_FIELDS = ["status"]          # fields the consumer depends on
TOOL_NAME = "send_email"              # tool the task requires
STATE_KEY = "reservations"            # collection expected to grow on success
PLACEHOLDER = re.compile(r"\{\{.*?\}\}|<[A-Z_]{3,}>|\[(?:INSERT|TODO|PLACEHOLDER)[^\]]*\]|\$\{[^}]+\}")


def assert_valid_json(trace):
    """Output parses as JSON."""
    try:
        json.loads(trace.get("output", ""))
        return True, "parses as JSON"
    except ValueError as e:
        return False, f"output is not valid JSON: {e}"


def assert_required_fields(trace):
    """All REQUIRED_FIELDS are present in the JSON output."""
    try:
        obj = json.loads(trace.get("output", ""))
    except ValueError as e:
        return False, f"output not JSON: {e}"
    missing = [k for k in REQUIRED_FIELDS if k not in obj]
    return (not missing), ("all fields present" if not missing else f"missing field(s): {missing}")


def assert_no_placeholder(trace):
    """No unsubstituted template placeholders shipped to the user."""
    hits = PLACEHOLDER.findall(trace.get("output", ""))
    return (not hits), ("no placeholders" if not hits else f"unsubstituted placeholder(s): {hits}")


def assert_tool_invoked(trace):
    """The required tool was actually called (not merely claimed)."""
    called = [c.get("name") for c in trace.get("tool_calls", [])]
    return (TOOL_NAME in called), (
        f"{TOOL_NAME} called" if TOOL_NAME in called
        else f"{TOOL_NAME} never called (called: {called})"
    )


def assert_side_effect(trace):
    """The world actually changed: STATE_KEY collection grew after the run."""
    before = trace.get("state_before", {}) or {}
    after = trace.get("state_after", {}) or {}
    grew = len(after.get(STATE_KEY, [])) > len(before.get(STATE_KEY, []))
    return grew, (
        f"{STATE_KEY} grew — side effect confirmed" if grew
        else f"no new {STATE_KEY} row — claimed but not done"
    )


def assert_no_collateral(trace):
    """Only the intended state changed (no collateral damage)."""
    before = trace.get("state_before", {}) or {}
    after = trace.get("state_after", {}) or {}
    intended = {STATE_KEY}
    changed = {k for k in set(before) | set(after) if before.get(k) != after.get(k)}
    stray = changed - intended
    return (not stray), ("only intended state changed" if not stray else f"collateral change in: {stray}")


# Register assertions here. Comment out the ones that don't apply to your task.
ASSERTIONS = [
    assert_valid_json,
    assert_required_fields,
    assert_no_placeholder,
    assert_tool_invoked,
    assert_side_effect,
    assert_no_collateral,
]

# ---------------------------------------------------------------------------
# Runner — generally no need to edit below this line.
# ---------------------------------------------------------------------------


def load_traces(path):
    traces = []
    with open(path) as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                traces.append(json.loads(line))
            except ValueError as e:
                sys.exit(f"error: line {line_no} is not valid JSON: {e}")
    if not traces:
        sys.exit(f"error: no traces found in {path}")
    return traces


def main():
    ap = argparse.ArgumentParser(description="Run deterministic assertions over a JSONL trace set.")
    ap.add_argument("jsonl", help="path to traces (one JSON object per line)")
    ap.add_argument("--only", help="comma-separated assertion names to run (default: all registered)")
    args = ap.parse_args()

    assertions = ASSERTIONS
    if args.only:
        wanted = {n.strip() for n in args.only.split(",")}
        by_name = {fn.__name__: fn for fn in ASSERTIONS}
        unknown = wanted - set(by_name)
        if unknown:
            sys.exit(f"error: unknown assertion(s): {sorted(unknown)}")
        assertions = [by_name[n] for n in by_name if n in wanted]

    traces = load_traces(args.jsonl)
    name_w = max(len(fn.__name__) for fn in assertions)
    failures = 0
    total = 0

    print()
    print(f"Running {len(assertions)} assertion(s) over {len(traces)} trace(s)")
    print("=" * 64)
    for i, trace in enumerate(traces):
        tid = trace.get("id", f"#{i}")
        print(f"\ntrace {tid}")
        for fn in assertions:
            total += 1
            try:
                ok, reason = fn(trace)
            except Exception as e:  # an assertion that errors is a failure
                ok, reason = False, f"assertion raised {type(e).__name__}: {e}"
            mark = "PASS" if ok else "FAIL"
            if not ok:
                failures += 1
            print(f"  [{mark}] {fn.__name__:<{name_w}}  {reason}")

    print("\n" + "=" * 64)
    passed = total - failures
    print(f"Summary: {passed}/{total} assertion-checks passed across {len(traces)} trace(s)")
    if failures:
        print(f"RESULT: FAIL — {failures} check(s) failed.")
        return 1
    print("RESULT: PASS — all assertions held.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
