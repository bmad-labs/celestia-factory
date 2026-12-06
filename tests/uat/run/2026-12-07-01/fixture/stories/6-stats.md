---
title: 'Print total and done counts with `todo stats`'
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

**Problem:** A user cannot see how much work is done without reading the whole list.

**Approach:** Add a `stats` branch to `todo.cli.main`. It loads the tasks and prints `total: N, done: M` on one line.

## Boundaries & Constraints

**Always:** `todo stats` takes no arguments and prints `total: N, done: M`, exit 0, where `N` is every task and `M` the completed ones. An empty or missing store prints `total: 0, done: 0`. Any extra argument prints the usage on stderr and exits 1.

**Never:** Write to the store. Change the `add`, `list`, `done`, `count` or `clear` output.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Mixed | 3 tasks, 1 done; `stats` | `total: 3, done: 1`, exit 0 | N/A |
| Empty | no store; `stats` | `total: 0, done: 0`, exit 0 | N/A |
| Extra arg | `stats x` | usage on stderr | exit 1 |

</frozen-after-approval>

## Code Map

- `todo/cli.py` -- `main` dispatches with `match args`; add `_stats` and a `case ["stats"]`.
- `todo/store.py` -- read-only: `load(path)`.
- `todo/test_cli.py` -- add the stats tests here.
- `main.py`, `.jscpd.json` -- unchanged.

## Tasks & Acceptance

**Execution:**
- [ ] `todo/cli.py` -- add the `stats` branch
- [ ] `todo/test_cli.py` -- tests for the matrix above

**Acceptance Criteria:**
- Given three tasks and one done, when `todo stats` runs, then it prints `total: 3, done: 1` and exits 0.
- Given no store, when `todo stats` runs, then it prints `total: 0, done: 0` and exits 0.
- Given this Story's head, when the `quality.toml` commands run, then each passes its rule.

## Implementation Notes

**Understanding.** `todo stats` loads through `store.load` and prints the two counts on one line. It never writes.

**Build plan.** Add the branch and the tests; run the Quality Contract commands.
