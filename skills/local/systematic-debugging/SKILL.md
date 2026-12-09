---
name: systematic-debugging
description: Use when encountering any bug, test failure, build failure, or unexpected behavior, before proposing fixes
---

# Systematic Debugging

**Iron law: no fix without a root cause.** A symptom fix is a failure. This applies to simple bugs, emergencies, and "obvious" one-line fixes too; guessing is slower than the process.

Complete each phase before the next.

## Phase 1: Root cause

1. **Read the error completely**: full message, stack trace, line numbers, file paths, error codes. It often names the fix.
2. **Reproduce reliably**: exact steps, every time? Not reproducible → gather more data, do not guess.
3. **Check recent changes**: `git diff`, recent commits, new dependencies, config, environment.
4. **Multi-component systems** (CI → build → deploy, API → service → DB): before fixing, log what enters and leaves each boundary and whether env/config propagates. Run once, find the failing layer, then investigate only that layer. Remove the instrumentation afterwards.
5. **Trace backwards** when the error is deep in the call stack: where does the bad value originate, what called this with it? Fix at the source, not the symptom. Details: `root-cause-tracing.md`.

## Phase 2: Pattern

- Find similar working code in the same codebase. If following a reference implementation, read it completely.
- List every difference between working and broken, however small. Do not assume "that can't matter".
- Note the dependencies, config, environment, and assumptions it needs.

## Phase 3: Hypothesis

- State one hypothesis: "X is the root cause because Y".
- Test it with the smallest possible change, one variable at a time.
- Confirmed → Phase 4. Not confirmed → new hypothesis; do not stack fixes. Do not know → say "I don't understand X" and investigate or ask.

## Phase 4: Fix

1. **Failing test first**: simplest reproduction, automated if a framework exists, otherwise a one-off script. Run it; confirm it fails for the expected reason.
2. **One fix** for the root cause. No "while I'm here" changes.
3. **Verify**: the test passes, no other test breaks, the project's validation passes.
4. **Fix did not work**: count attempts. Fewer than 3 → back to Phase 1 with the new information.
5. **3 failed fixes → stop and question the architecture.** Signs: each fix reveals a new problem elsewhere, needs a large refactor, or creates new symptoms. Discuss with {{user}} before attempt 4.

## Red flags: stop and return to Phase 1

- "Quick fix now, investigate later" / "just try X and see"
- Several changes at once, or skipping the failing test
- "It's probably X" or "might work" without understanding
- Listing fixes before tracing the data flow
- "One more attempt" after 2+ failures
- {{User}} says "stop guessing", "is that not happening?", or "we're stuck?"

## No root cause found

If the cause is truly environmental, timing-dependent, or external: document what was investigated, add handling (retry, timeout, clear error), and add logging for next time. Most "no root cause" cases are incomplete investigation.

## Supporting files (read only when needed)

- `root-cause-tracing.md`: trace a bug backwards through the call stack
- `defense-in-depth.md`: validation at multiple layers after the root cause is found
- `condition-based-waiting.md`: replace arbitrary timeouts with condition polling (flaky async tests)
- `find-polluter.sh`: find the test that pollutes shared state
