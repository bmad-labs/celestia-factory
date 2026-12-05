# Verify report — Story 9.7, round 1

Story: 9.7 The Labs tab and the budget tell the truth (`epics.md:2374-2401`; CAP-7
`SPEC.md:102-118`; D7, D8, D9, D19; FR-45, NFR-3; AD-13; RD-3, RD-5; G1-G5). Branch
`feat/9-7-labs-tab-budget-truth`, head `be5a25f4`, base `main` at `8cfd5fe4`. Verifier
`verifier-9-7`, independent of the builder.

**Verdict: PASS.** All four gates match the record. Each acceptance criterion has a test
that turns red under a targeted mutation. AC1-AC6 hold with `file:line` evidence. One
defect is in the UAT case, not the code: Scenario 3 expects a pane kept from an earlier
`story-end` to close at `lab-destroy`, which RD-5 and `tmux.md:9` do not say, so that
scenario will fail as written (F1). Fix F1 before the case runs. F2-F5 are minor.

## Gates

Run from the repo root on `be5a25f4`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | `1151 files already formatted` |
| 2 | `ruff check` | `All checks passed!` |
| 3 | `pytest` | `6560 passed in 377.57s (0:06:17)` |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0` |

Counts match `report-build-9-7.md` and the spec's Verification table (`spec...md:101,103,104`).

## Mutations (own export)

Export: detached worktree `/tmp/verify-9-7` at `be5a25f4`, removed after the checks.
Baseline of the target suites: `212 passed in 20.39s`.

| # | Mutation | Result | Red test |
| --- | --- | --- | --- |
| 1 | `open_placeholder` stops writing `@celestia-placeholder`, and `placeholders()` reads the opener's in-memory map (the D7 bug) | **2 failed, 1 passed** | `test_should_mark_the_empty_tabs_pane_with_its_option_when_the_placeholder_opens`; `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens` |
| 2 | `_end_pane` kills the window for every reason (the pre-change rule) | **2 failed, 56 passed** | `test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends`; `test_should_finish_the_step_and_warn_when_the_window_cannot_be_closed` |
| 3 | `_baseline` starts every first-seen reading at `0.0` (the D9 bug) | **1 failed, 27 passed** | `test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day`: `assert 105.59 == 0.76` |
| 4 | the presenter drops the Role and `<n> sub` fields (a five-field line) | **9 failed, 24 passed** | `test_should_print_role_model_effort_and_zero_sub_when_the_line_renders`; the two `test_statusline_app.py` line cases |

Mutation 3 reproduces the spec's red evidence exactly (`105.59 == 0.76`). Mapping note:
the job's "AC3" for the old reading is **AC4** in `epics.md`; "AC4" for the line is **AC6**.

## AC check

| AC | Result | Evidence |
| --- | --- | --- |
| 9.7-1 | PASS | `open_placeholder` sets the pane option (`tmux_cli_api.py:140`); `placeholders()` lists the server by it (`:142-155`); the handler kills them before the Launcher's pane when `lab_of(...)` is a Lab id (`launch_session_handler.py:152-153`, `:197-209`). Tests `test_tmux_cli_api.py:140-182`, `test_launch_session_handler.py:294-310` assert the kill precedes `new-session` |
| 9.7-2 | PASS | `pane_end_line.py:6-9` renders `session ended <reason> at <ISO UTC>`; `print_pane_end` keeps the pane with `remain-on-exit on` then `respawn-pane -k` (`tmux_cli_api.py:157-175`); `advance_stop_usecase.py:133-149` and the crash path (`refresh_session_status_usecase.py:132-136`, `:214-221`) print it. Tests `test_advance_stop_usecase.py:241-252`, `test_refresh_session_status_usecase.py:205-222`, `test_pane_end_line.py:12-19` (every `EndReason`) |
| 9.7-3 | PASS | `end_reason == "lab-destroyed"` kills the pane and prints no line (`advance_stop_usecase.py:142-145`); test `test_advance_stop_usecase.py:255-271` asserts `(killed, printed) == (["@7"], [])` |
| 9.7-4 | PASS | A first-seen reading whose local day is before today starts at itself (`sum_meters_usecase.py:180-182`); the Role falls back to the newest `session.started` (`:196-208`, `:210-216`). Test `test_sum_meters_usecase.py:150-180` asserts `0.76`, `by_role == {"dev": 0.76}`, a stable second pass |
| 9.7-5 | PASS | A first-seen reading of today starts at `0.0`, so the whole cost counts (`:181`); test `test_sum_meters_usecase.py:93-107` |
| 9.7-6 | PASS | Presenter joins display name, Role, `model effort`, `<n> sub`, cost, ctx, 5h (`status_line_presenter.py:14-40`); `_line` takes Role/model/effort from the registry and `session.started`, effort from `effort.level` first (`write_meter_reading_usecase.py:61-95`); `running_subagents.py:9-36` counts `Agent`/`Task` starts without a result. Tests `test_write_meter_reading_usecase.py:81-116`, `test_statusline_app.py:69-104`, `test_status_line.py:133-141` |

## Spot checks

| Item | Read |
| --- | --- |
| `remain-on-exit` / respawn | Set at Agent window create (`tmux_cli_api.py:106`) and on the placeholder (`:139`); `print_pane_end` sets it again then `respawn-pane -k -- sh -c "printf …; exec sleep 86400"`, pane id kept (`:157-175`). A missing pane answers `False`, not an error. Mutation 2 turns AC2 red |
| Role fallback | `registered.get(id) or started.get(id)` then the old baseline (`sum_meters_usecase.py:204-208`); `started` is the newest start per id (`:210-216`, `cost_inputs.newest_starts`). Test asserts `"dev"` from a `sessions.jsonl` line |
| Transcript subagent count | Input count is not read (the documented 2.1.308 input has none, spec `:61-67`); the count is the transcript tail's starts minus result ids, a missing file prints `0 sub` (`write_meter_reading_usecase.py:88-95`). App test writes a real transcript and prints `1 sub` |
| Destroyed-Lab close | Only the session ending with `lab-destroyed` loses its pane (`advance_stop_usecase.py:142`); `_destroy_lab` stops the Validator only (`execute_request_usecase.py:1773-1775`). No other kill path exists |

## UAT and record

- Case: `tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md`, four
  scenarios (placeholder, end line, destroy, old reading + line).
- Label: `NOT RUN (drivable, unscheduled)` in `tests/uat/test-plan.md:634` and spec `:117`.
  Consistent.
- Record counts: the spec's three gate lines and red evidence match this run.

## Findings

**F1 — medium. UAT Scenario 3 cannot pass as written.** The Given is a Lab whose Story
ended and whose Validator is the last live session; AC2 keeps the Dev's pane with its
`story-end` line (`advance_stop_usecase.py:147`), and `_destroy_lab` stops only the
Validator (`execute_request_usecase.py:1771-1773`). So after `lab-destroy` the Dev pane
still exists, and `comm -23` at `TC-9.7-01...md:139-141` is not empty. RD-5 and
`tmux.md:9` close the pane of the session that ends with `lab-destroyed`, not every kept
pane. Fix the case to count only the Validator's pane, or decide a design change with
`bmad-correct-course`. No code change is justified by the current contract.

**F2 — low. UAT format.** `TC-9.7-01...md:189` (`**And** the live pane's status line reads`)
lacks the two trailing spaces the other Given/When/Then lines have.

**F3 — low, smell (Duplicated Code).** The seven-entry Role title map exists twice:
`role_title.py:5-13` and `github_writes.py:24-32`. Import one from the other.

**F4 — low.** The `set-option -p` at `tmux_cli_api.py:140` is not checked; a tmux that
rejects the user option silently loses AC1. The real-tmux probe is already in the spec's
"Not proven".

**F5 — info.** `_started_roles` (`sum_meters_usecase.py:153`, `:209-215`) scans every session log
on any meter pass that has an unregistered reading, which is every pass once a session
ends. Cost grows with history; no AC depends on it.

**F6 — accepted gap.** The plan's Done clause ("Q2 recorded before the status-line code;
G3 confirmed before the pane code") was not met: the spec defers both to the next court
run (spec `:61-67`, `:120-121`). The leader's VM-off decision covers this; the UAT case
records the measurement.
