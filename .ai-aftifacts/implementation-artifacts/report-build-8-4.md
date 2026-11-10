# Build report — Story 8.4: Stop says which Agent it waits for

Branch `story/8.4-stop-progress`, one commit `a5ccd05` on `a41289c`. Never merged, never pushed.
Plan followed: `.ai-aftifacts/implementation-artifacts/spec-8-4-stop-names-the-agent-it-waits-for.md`.

## What changed, per file

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/shared/domain/entities/shutdown.py` | 162-169 | New `Shutdown.saving`: the Agent ids whose step `phase is not DONE` and whose `final_save_at is None`. Pure, no I/O, absent from `to_document` |
| `runtime/celestia/shared/domain/constants/timings.py` | 85-88 | `STOP_PROGRESS_SECONDS = 5.0`, comment names NFR-7 and why a count change may print sooner |
| `runtime/celestia/shared/transports/cli/runner_commands.py` | 1-14 | `import sys`, `from dataclasses import dataclass`, `STOP_PROGRESS_SECONDS` in the timings import |
| same | 153-164 | `StopWatch` (frozen dataclass: `limit`, `poll`, `line_seconds`, `monotonic`, `sleep`) and its shared default `DEFAULT_STOP_WATCH` |
| same | 167-169 | `_report_progress`: prints to stderr, so stdout keeps the one response |
| same | 172-196 | `stop(..., *, saving, watch=..., report=...)`: `control.stop`, then the wait, then `bootout`; the limit answer is `Response.failure(RUNNER_UNAVAILABLE, _limit_message(...))`, so `CF601` and exit 1 are unchanged |
| same | 199-234 | `_wait_until_stopped`: prints the headline once on the first answer that is not `stopped`, then a line every `line_seconds` or on a count change; returns `(Response \| None, names)` so the limit message can name the Agents |
| same | 237-254 | `_progress_line` and `_limit_message` |
| `runtime/celestia/apps/cli_app.py` | 38 | `JsonStopRepository` import |
| same | 186 | `stop(..., saving=lambda: _saving(home))`; `report` keeps the stderr default |
| same | 212-215 | `_saving(home)` reads `JsonStopRepository(home.stop_file).read()`; a missing or unreadable record answers `()` (`json_stop_repository.py:22-25`) |
| `runtime/celestia/shared/domain/entities/test_shutdown.py` | 281-303 | `test_should_name_the_agents_with_no_save_when_the_stop_reads_its_saving_agents` |
| `runtime/celestia/shared/transports/cli/test_runner_commands.py` | 46-58 | `FakeLaunchd` gains `bootout` and `booted` |
| same | 340-370 | `ScriptedStopRunner`, `HEADLINE`, `FIVE_SAVING`, `WAITING`, `ALREADY_STOPPED` |
| same | 373-405 | AC 1: headline once, then a line at least every 5 s (`(clock.now, line)` pairs and the gaps) |
| same | 407-437 | AC 2: the count drops 5 → 4 on the save, on the next line |
| same | 439-471 | AC 3: the limit names `po, architect` and the retry, `("CF601", 1)`, `booted == []` |
| same | 473-493 | AC 4: `Stopped. No Agent runs.`, exit 0, no progress line, the job booted out |
| `runtime/celestia/apps/test_cli_app.py` | 781-797 | `test_should_boot_the_job_out_after_the_stop_answers_stopped` also asserts `captured.err == ""` |
| same | 966-983 | `_stop_target` builds a `StopWatch` and passes `saving=` |
| same | 1015-1032 | the limit case passes `saving=lambda: ("po", "architect")` and asserts the names; the refusing-bootout case passes `saving=lambda: ()` |
| same | 1034-1056 | `test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list` |
| `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md` | new | AC 1 and 2 on the VM: five registered panes, timestamped stderr, the count 5 → 3, exit 0 |
| `tests/uat/testcases/TC-8.4-02-the-limit-names-the-agents-and-the-retry.md` | new | AC 3, BLOCKED; names the unit cases that cover it |
| `tests/uat/testcases/TC-8.4-03-an-empty-stop-prints-the-stopped-summary.md` | new | AC 4 on the VM: `Stopped. No Agent runs.`, no headline, no `Waited`, exit 0 |
| `tests/uat/test-plan.md` | 504-506 | The three rows in `## 5. Test Case Index` |

No change to `get_status_usecase.py`, the status presenter, `control.status.*`, `_api.json`, the tmux,
GitHub or Claude adapters, and none to the design package. No error code added.

## Test counts

| Scope | Before (`a41289c`) | After |
| --- | --- | --- |
| Whole suite | 5834 collected | 5840 passed |
| `test_shutdown.py` | 21 | 22 |
| `test_runner_commands.py` | 15 | 19 |
| `test_cli_app.py` | 46 | 47 |
| Installer `node --test` | 36 pass | 36 pass |

Six new cases, the six the plan names.

## Gates

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | exit 0 — `1124 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | exit 0 — `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | exit 0 — `5840 passed in 306.89s` |
| `node --test "installer/**/test_*.mjs"` | exit 0 — `tests 36, pass 36, fail 0` |

No `designs/tools/` render or check run: no design file changed.

## Commit

`a5ccd05 feat(control): name the Agents a stop is waiting for`

## Deviations from the plan

1. **The VM UAT run is not done.** The brief for this phase says do not run the VM, so `TC-8.4-01` and
   `TC-8.4-03` are written and marked `NOT RUN` in both the case files and the test-plan rows. The
   verify phase runs them on `factory-lab`. Nothing was written into `## Verification` of the Story spec
   because no case has run.
2. **Branch name.** The plan's task 7 says `feat/8-4-stop-progress`; the brief says
   `story/8.4-stop-progress`, and the brief is the harness contract. The brief won.
3. **`StopWatch` default.** The plan writes `watch=StopWatch()` in the signature; ruff `B008` refuses a
   call in a default. The value is a frozen dataclass, so one module-level `DEFAULT_STOP_WATCH` serves
   every call with the same behaviour.
4. **`_wait_until_stopped` returns the names** with the answer (`(Response | None, tuple[str, ...])`),
   as the plan's "it returns the last names with the answer" says. The signature in the plan's prose is
   `(Response | None, names)`, so this is the plan read literally.
5. **UAT setup is written out.** The plan's table gives the commands; the cases carry a full setup
   (scratch home, the plist for `dev.celestia.cfuat-uat84.runner`, five tmux panes registered from their
   pane pids, a FIFO that timestamps each stderr line) so the verify phase can run them without guessing.
   The two saves are triggered by waiting for the first `Waited` line, not by a bare `sleep`, per
   `AGENTS.md` §15.

## Deferral the plan records

`TC-8.4-02` — the 205 s limit message observed on the VM — stays BLOCKED. A stop that passes `STOP_WAIT`
needs a runner tick hung past 180 s + 10 s + three ticks; `advance_stop_usecase.py:99-131` always reaches
`done` from a killed or timed-out step, and no supported harness can freeze the runner's worker thread.
The unit cases named in the case file hold the behaviour: the message names the saving Agents and the
retry command, and `(code, exit_code) == ("CF601", 1)` with the job left loaded.
