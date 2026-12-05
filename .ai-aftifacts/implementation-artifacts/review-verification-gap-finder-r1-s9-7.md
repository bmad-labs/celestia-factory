# Review — Verification Gap Finder, round 1, Story 9.7

Lens: Verification Gap Finder (`bmad-code-review` → `review-prompts/verification-gap.md`).
Object: `git diff 8cfd5fe4..be5a25f4` on `feat/9-7-labs-tab-budget-truth`.
Story: `epics.md:2374-2401`, CAP-7.

## What I ran

| Check | Result |
| --- | --- |
| `pytest -q --collect-only` | 6560 tests collected |
| Full `pytest -q` | **6560 passed, 0 failed** in 6:55 — the claim holds |
| Focused run (metering, sessions, the four new rule files, tmux, statusline, runner) | 507 passed |
| `tests/uat/run/` | latest folders end at `2026-12-05-03`; no 9.7 run folder |

## AC to test audit

| AC | Test exists | Verification verdict |
| --- | --- | --- |
| 1 placeholder kill | yes | read option name is not pinned (F4); real tmux unmeasured (F3) |
| 2 end line | yes | only `stop` and `crash` pinned; `story-end` not (F2) |
| 3 Lab destroyed closes panes | yes | pinned by `test_should_close_the_panes_when_the_lab_is_destroyed` |
| 4 old reading adds $0 + Role | yes | pinned; local-date branch untested (accepted, low) |
| 5 new session counts in full | yes | pinned |
| 6 seven-field line, `0 sub`, transcript count | yes | exact line and real transcript file pinned; model precedence untested (F5) |

## Findings

### F1 — High — The only UAT spend check cannot pass as written

- **Where:** `tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:181-182`
- **Quoted:** `**Then** today's spend is the live session's whole cost, and the old reading adds $0` / `(verify: `jq '.spent_usd' ...` is the live session's`
- **Gap:** `SumMetersUseCase` sums **every** reading of the day (`sum_meters_usecase.py:157-166`; its docstring: "the spend counts every reading of the day, because money spent is spent even when its session is gone"). Scenarios 1–3 already ran a Dev session today and leave its `meter/<id>.json`; the expected total is one session's cost, so the assertion fails even when the fix is correct.
- **Wrong implementation that still passes:** none can make it pass — the case is wrong, not the code. A correct fix is reported as failure.
- **Smallest closing check:** capture `budget.json` before seeding the old reading and assert the delta equals the live session's whole cost (old reading adds $0), or compare `spent_usd` with the sum of today's `meter/*.json`; or run scenario 4 on a fresh `FACTORY_HOME`.

### F2 — Medium — AC2's kept-pane reason is pinned only for `stop`; `story-end` is not

- **Where:** `runtime/celestia/modules/sessions/usecases/advance_stop_usecase.py:146`
- **Quoted:** `line = pane_end_line(end_reason, now)`
- **Gap:** the only `AdvanceStopUseCase` line assertion uses the default reason `stop` (`test_advance_stop_usecase.py:252`); the `crash` line is pinned in the other use case (`test_refresh_session_status_usecase.py:220`). `test_refresh_session_status_usecase.py:720-729` drives the real `story-end` stop — the reason UAT scenario 2 uses — but never reads `case.tmux.printed`. `runtime-update`, `epic-restart` and `signal-restart` are also unpinned.
- **Wrong implementation that still passes:** replace `pane_end_line(end_reason, now)` with `pane_end_line("stop", now)` for every non-`lab-destroyed` reason. All 6560 tests pass; the first real `story-end` pane would read `session ended stop`.
- **Smallest closing check:** add `assert case.tmux.printed == [("@3", "session ended story-end at <time>")]` at `test_refresh_session_status_usecase.py:733`, or parametrize `test_should_keep_the_pane_and_print_the_end_line_when_a_session_ends` over `sorted(END_REASONS - {"lab-destroyed"})`.

### F3 — Medium — The story's UAT gate is not run; no real-boundary evidence exists

- **Where:** `.ai-aftifacts/implementation-artifacts/report-build-9-7.md:37`
- **Quoted:** `` `TC-9.7-01` is `NOT RUN` (drivable, unscheduled). No VM was started; no `tests/uat/run/` folder exists for this Story. ``
- **Gap:** AC1, AC2 and AC4/AC6 have only fake-`tmux` or fake-run evidence. The live 2.1.308 status-line input (Q2), the real tmux 3.x `set-option -p`, the real `respawn-pane`, and the tab's pane count are unmeasured. `AGENTS.md` §9 says the UAT runs at the end of the Story; the case is drivable, so `NOT RUN` records a skipped gate.
- **Wrong outcome that ships:** a reading that is correct in unit tests but wrong on the real terminal — exactly Q2 — and no case to catch it.
- **Smallest closing check:** run `TC-9.7-01` on `factory-lab` and record PASS/FAIL/BLOCKED plus the run folder in the spec's `## Verification`. If the leader keeps the VM off, mark the case BLOCKED naming the live Claude turn and Q2, not `NOT RUN`.

### F4 — Low — AC1's read option is never asserted; the two-instance fake ignores `-F`

- **Where:** `runtime/celestia/shared/api/impl/tmux_cli_api.py:21`
- **Quoted:** `PLACEHOLDER_FORMAT = f"#{{pane_id}} #{{{PLACEHOLDER_OPTION}}}"`
- **Gap:** `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens` (`test_tmux_cli_api.py:164-170`) answers any `list-panes` with the canned `%5 1\n%6 0\n%7\n` and asserts only the final `kill-pane` argv; no test asserts the `list-panes ... -F` argv. The handler fake checks only the substring `"celestia-placeholder"` (`test_launch_session_handler.py:134`).
- **Wrong implementation that still passes:** drift the read name to `@celestia-placeholder2` while the write stays `@celestia-placeholder` (the write is pinned in `test_should_mark_the_empty_tabs_pane_with_its_option_when_the_placeholder_opens`). The runner would find nothing; every test passes.
- **Smallest closing check:** assert the exact `list-panes -s -t factory -F '#{pane_id} #{@celestia-placeholder}'` argv in the two-instance test.

### F5 — Low — AC4's model precedence is not tested

- **Where:** `runtime/celestia/modules/metering/usecases/write_meter_reading_usecase.py:71`
- **Quoted:** `start.model if start is not None else reading.model,`
- **Gap:** every fixture uses `"claude-sonnet-5-5"` in both the record (`test_write_meter_reading_usecase.py:38`) and `STATUS_LINE`, so the record cannot be told from the status-line input.
- **Wrong implementation that still passes:** `reading.model` instead of `start.model`; D19 says the model comes from `session.started`.
- **Smallest closing check:** make one `_start(model="claude-opus-4-6")` differ from `STATUS_LINE` and assert the line shows `claude-opus-4-6`.

## Other findings

- **Restart leaves one dead pane per Agent and the relaunch splits a second one.** `advance_stop_usecase.py:146` keeps the pane for `runtime-update`/`epic-restart`/`signal-restart`; `relaunch.py:59-70` issues a `LaunchSessionCommand`, and `tmux_cli_api.py:90-102` splits because the tab and its kept pane still exist (`_finish_when_done` skips `end_session()` for `ShutdownMode.RESTART`, `advance_stop_usecase.py:186`). Every deploy restart therefore grows the Factory and Labs tabs, breaking AC1's "one pane per Agent". No test asserts the pane count after a restart: `test_should_record_the_restart_reason_and_keep_the_step_when_a_restart_step_ends` checks the record only. Decide whether a restart reuses the kept pane or closes it, and assert the tab's pane count after the relaunch.

## Accepted (no finding)

- The `written < today` local-date compare (`sum_meters_usecase.py:180`) is not timezone-tested; a UTC-only compare would pass every test. The AC speaks of a day, not a timezone, and the case seeds whole days.
- `test_should_print_zero_sub_when_the_transcript_cannot_be_read` covers an unreadable transcript; a start record with no `transcript` field also prints `0 sub` (`write_meter_reading_usecase.py:90-92`) but is only reached by UAT.
- The 6560 figure is the collection count; the full suite passes (6560 passed, 0 failed).
