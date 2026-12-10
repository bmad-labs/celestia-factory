---
title: 'Print the task count with `todo count`'
type: 'feature'
created: '2026-12-07'
status: 'ready-for-dev'
baseline_revision: ''
route: ''
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/.ai-aftifacts/specs/spec-todo-cli/SPEC.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/design/design.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A user cannot see how many tasks the list holds without counting the `list` output.

**Approach:** Add a `count` branch to `todo.cli.main`. It loads the tasks through `store.load` and prints the number on one line.

## Boundaries & Constraints

**Always:** `todo count` takes no arguments and prints the integer count on one line, exit 0. An empty or missing store prints `0`. Any extra argument prints the usage on stderr and exits 1.

**Never:** Change the `add`, `list`, `done` or `clear` output. Write to the store.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Count | 2 tasks; `count` | `2`, exit 0 | N/A |
| Empty | no store; `count` | `0`, exit 0 | N/A |
| Extra arg | `count x` | usage on stderr | exit 1 |

</frozen-after-approval>

## Code Map

- `todo/cli.py` -- `main` dispatches with `match args`; add `_count` and a `case ["count"]`.
- `todo/store.py` -- read-only: `load(path)`.
- `todo/test_cli.py` -- add the count tests here.
- `main.py`, `.jscpd.json` -- unchanged.

## Tasks & Acceptance

**Execution:**
- [ ] `todo/cli.py` -- add the `count` branch
- [ ] `todo/test_cli.py` -- tests for the matrix above

**Acceptance Criteria:**
- Given `todo add "a"` and `todo add "b"`, when `todo count` runs, then it prints `2` and exits 0.
- Given no store, when `todo count` runs, then it prints `0` and exits 0.
- Given this Story's head, when the `quality.toml` commands run, then each passes its rule.

## Implementation Notes

**Understanding.** `todo count` loads through `store.load` (a missing or corrupt file loads as an empty list) and prints the number of tasks. It takes no other argument and never writes.

**Build plan.** Add the branch and the tests; run the Quality Contract commands.
