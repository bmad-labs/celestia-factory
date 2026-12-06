---
title: 'Remove every task with `todo clear`'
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

**Problem:** A user cannot empty the list except by deleting the state file by hand.

**Approach:** Add a `clear` branch to `todo.cli.main`. It saves an empty list through `store.save` and prints `Cleared.`.

## Boundaries & Constraints

**Always:** `todo clear` takes no arguments, saves an empty list, prints `Cleared.` and exits 0. A missing store prints `Cleared.` and creates no file. Any extra argument prints the usage on stderr and exits 1.

**Never:** Delete the state file itself. Change the `add`, `list`, `done` or `count` output.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Clear | 2 tasks; `clear` | `Cleared.`, exit 0; store holds `[]` | N/A |
| Empty | no store; `clear` | `Cleared.`, exit 0; no file created | N/A |
| Extra arg | `clear x` | usage on stderr | exit 1 |

</frozen-after-approval>

## Code Map

- `todo/cli.py` -- `main` dispatches with `match args`; add `_clear` and a `case ["clear"]`.
- `todo/store.py` -- `save(path, tasks)` writes through a temp file.
- `todo/test_cli.py` -- add the clear tests here.
- `main.py`, `.jscpd.json` -- unchanged.

## Tasks & Acceptance

**Execution:**
- [ ] `todo/cli.py` -- add the `clear` branch
- [ ] `todo/test_cli.py` -- tests for the matrix above

**Acceptance Criteria:**
- Given two tasks, when `todo clear` runs, then it prints `Cleared.`, exits 0, and `todo list` prints nothing.
- Given no store, when `todo clear` runs, then it prints `Cleared.` and creates no file.
- Given this Story's head, when the `quality.toml` commands run, then each passes its rule.

## Implementation Notes

**Understanding.** `todo clear` saves `[]` through `store.save` and prints one line. It takes no other argument. It does not remove the state file.

**Build plan.** Add the branch and the tests; run the Quality Contract commands.
