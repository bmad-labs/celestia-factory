# Build report — Story 9.7

Branch `feat/9-7-labs-tab-budget-truth`, from `main` at `8cfd5fe4`.

## Delivered

- The placeholder carries the `@celestia-placeholder` pane option; the runner lists the server's panes
  and kills it before the first Lab Agent pane opens.
- A pane is created with `remain-on-exit on`; an ended session is respawned with
  `session ended <reason> at <time>` as its last line; `lab-destroyed` closes the pane.
- A first-seen reading written before today adds `$0`; its Role comes from the newest
  `session.started` line. A first-seen reading of today counts in full.
- The status line prints `<display name> · <Role> · <model> <effort> · <n> sub · $<cost> · ctx <%> · 5h <%>`,
  with `0 sub`; Role and model from the registry and `session.started`, effort from `effort.level` else
  the record, and the subagent count from transcript starts without a result.

## Tests

First red: `test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day`
failed at `assert 105.59 == 0.76` before the meter fix.

| Gate | Result |
| --- | --- |
| `ruff format --check` | 1151 files already formatted |
| `ruff check` | All checks passed! |
| `pytest` | 6560 passed, 0 failed |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## UAT

`TC-9.7-01` is `NOT RUN` (drivable, unscheduled). No VM was started; no `tests/uat/run/` folder exists
for this Story.

## Not proven

The live status-line input on Claude Code 2.1.308 (Q2): the documented input has `effort.level` and no
subagent count, so the transcript path is the source until the next court run records the capture in
TC-9.7-01. The tmux 3.x `set-option -p` call and the respawn shape are unmeasured on `factory-lab`.
