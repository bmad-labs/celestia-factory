# Blind Hunter review — Story 8.4, round 2 (`a41289c..d536777`)

Lens: Blind Hunter. Read the code at `d536777`, not the plan's claims. No edit was made.

Gates re-run on the branch:

- `uv run --no-project --with ruff==0.17.3 ruff format --check` → `1124 files already formatted`
- `uv run --no-project --with ruff==0.17.3 ruff check` → `All checks passed!`
- `pytest runtime/celestia/shared/transports/cli/test_runner_commands.py runtime/celestia/apps/test_cli_app.py runtime/celestia/shared/domain/entities/test_shutdown.py` → `96 passed`
- Exit-code probe (a subprocess that suppresses an `OSError` write on a stderr pipe whose reader left) → `returncode 120`

No VM run, no full suite, no `node --test`.

Count: **1 high, 5 medium, 7 low.**

## Round 1 status

| id | State |
| --- | --- |
| H1 headline vs health clause | Fixed at the test layer: `headlines = sum(text.startswith(HEADLINE) ...)` and `headlines == 1` (`TC-8.4-01:191,208`). Holds. |
| M1 cadence | Half fixed. The look-ahead removes the arithmetic drift; the unbounded poll answer still breaks the promise (M1 below). |
| M2 closed stderr | Fixed at the wait: the bootout always runs. The process exit code is still wrong (H1 below). |
| M3 unknown is not empty | Fixed in the product (`_saving` → `None`, `Reading the shutdown state`). The limit message loses the names silently (L2 below). |
| M4 vanished runner | Fixed as triaged, and the bootout leaves a state `celestia start` refuses (M2 below). |
| M5 progress line on stderr | Fixed by the e2e assertion at `tests/e2e/test_factory_lifecycle.py:125-126`. |
| M6 CLI count wiring | Fixed by `test_should_count_the_agents_from_stop_json_on_the_cli_progress_line`. |
| M7 fractional stamps | Fixed: `latency=0.01` and fractional stamps. The one case that breaks the bound is still not scripted (L4 below). |
| M8 launchd label | Fixed: the scratch checkout gives `slug == "cfuat-uat84"`, so `runner_label` matches `LABEL` (`github_repo.py:51`). |
| M9 window id | Fixed: `#{window_id}` is read and carried per session. |
| M10 tmux server | Fixed: `-L celestia-uat84` plus `kill-session -t uat84`, never `kill-server`. |
| L1 `final_save` property | Fixed (`shutdown.py:168`, regression test at `test_shutdown.py:281`). |
| L2 demo output | Fixed at `docs/demo/live-demo.md:380-382`. |
| L3, L4 | Accepted, not fixed, as the triage says. |
| Round-1 finding 9 (`No Agent is still saving` while the stop still runs) | **Never triaged, still in the code, and now pinned by a new test** (L1 below). |

## Findings

| # | Sev | Location | Quoted code | Fix |
| --- | --- | --- | --- | --- |
| 1 | high | `runtime/celestia/shared/transports/cli/runner_commands.py:173` | `with contextlib.suppress(OSError):` | The write error is suppressed, but CPython's final flush of the same stream fails again and sets exit **120**, so `celestia stop 2>&1 \| head -1` still does not exit 0 (AC 4 and `TC-8.4-01`'s `exit=0`); the CLI's own last `print` (`cli_app.py:388`) fails the same way when stdout shares the pipe. Reproduced on the host: a suppressed write to a stderr pipe whose reader left returns `120`. On `OSError`, rebind the stream so shutdown cannot fail: `sys.stderr = open(os.devnull, "w")` (or `os.dup2(devnull, 2)`), and prove it with a subprocess, not a monkeypatched object. |
| 2 | medium | `runtime/celestia/apps/cli_app.py:177` (used at `runner_commands.py:234`) | `runner = RunnerRpcApi(home.socket)` | The stop poll keeps `RUNNER_ANSWER_TIMEOUT` 30 s (`timings.py`), so one stalled `control.status` leaves no line for 30 s, and the headline waits for that same call because `report(headline)` sits after the first poll (`runner_commands.py:241-242`) — AC 1's "at least every 5 s" fails in exactly the "slow or hung" case the Story exists for; round-1 finding 3 asked for a stop poll timeout and it was not added. Give the wait its own client (`RunnerRpcApi(home.socket, answer_timeout=timedelta(seconds=STOP_POLL_SECONDS))`) and print the headline before the first poll. |
| 3 | medium | `runtime/celestia/shared/transports/cli/runner_commands.py:195` | `if stopped is None and unreachable:` | A non-OK `control.status` is not proof the runner is gone: a 30 s timeout and a cut or oversized answer both answer CF601 (`runner_rpc_api.py:51-55,76-83`), and the code then `launchd.bootout`s a job whose record still says `stopping: true`, so the message's own advice ("run `celestia start` again") answers **CF602** "A stop or restart is still running…" (`start_factory_usecase.py:114-120`) until the new runner's ticks finish the stale stop. Boot out only when `runner.is_running()` is false; otherwise keep the job and answer "the runner did not answer; run `celestia status`". |
| 4 | medium | `runtime/celestia/shared/transports/cli/test_runner_commands.py:511` | `def write(self, text): raise BrokenPipeError(32, "Broken pipe")` | The closed-stream case asserts `result.exit_code == 0` from the returned `Response`, so it cannot see finding 1: the process exit code is 120. Drive a real subprocess whose stderr pipe is closed after one line and assert the process code, or the case proves only the bootout. |
| 5 | medium | `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md:200` | `print("count-drops", bool(counts) and counts[0] == 5 and min(counts) <= 3)` | AC 2 says the drop follows a *save*, but the count also drops when `advance_stop` SIGTERMs an unsaved step at 180 s and marks it `DONE` (`Shutdown.saving` excludes `DONE`), so a stop that killed both panes passes this check with no save at all; the record copied at `:164` is never read. Assert that `tc-8401-stop-record-saved.json` holds `final_save_at` for `po` and `architect`, and that the drop lands well inside 180 s. |
| 6 | medium | `tests/uat/testcases/TC-8.4-03-an-empty-stop-prints-the-stopped-summary.md:95` | `grep -q 'Waited\|Stopping. Each Agent saves' … && echo PROGRESS-FOUND \|\| echo PROGRESS-NONE` | `grep` exits 2 on a missing file, so the `\|\|` branch prints `PROGRESS-NONE` and the case passes when the evidence files were never written — a false pass on the one check that proves no progress line. Test the files exist first, or compare `grep -c` output with an expected `0:0`. |
| 7 | low | `runtime/celestia/shared/transports/cli/runner_commands.py:261` | `count = "No Agent is still saving"` | The line still prints while `control.status` answers `running` (between the last save and the step's `done`), so the User reads "nothing is saving" and still waits — round-1 finding 9, which the triage never routed, and the new `test_should_word_each_progress_line_for_the_state_it_reads` (`:570`) now locks the wording in. Say `No Agent is saving now; waiting for the runner to finish. Waited n s.` |
| 8 | low | `runtime/celestia/shared/transports/cli/runner_commands.py:271` | `message = f"The Factory is still stopping after {int(limit.total_seconds())} s."` | With `names is None` the answer drops "Still saving" and says nothing about it, so the User cannot tell a court with nothing left to save from an unreadable record — AC 3 names the Agents, and the new type makes the silent branch reachable. Add "Still saving: unknown (the stop record did not read)." when `names is None`. |
| 9 | low | `runtime/celestia/shared/domain/constants/timings.py:86` | `so its line repeats at this cadence; a change in the count prints one sooner` | The comment describes the measurement the fix removed: `_wait_until_stopped` now fires one poll early, so the printed gap is 4 s for `STOP_PROGRESS_SECONDS = 5.0`. State the look-ahead and why 4 s is the measurement, or the next reader retunes the constant blind. |
| 10 | low | `runtime/celestia/shared/transports/cli/test_runner_commands.py:412` | `assert stamps[0] < 1.0` | The headline prints in the first iteration before any sleep, so `stamps[0]` is the 0.01 s call latency and this line cannot fail; `len(lines) >= 4` also passes when the loop prints every 1 s poll, so over-reporting is unpinned. Assert the window (`4.0 <= gap <= 5.0`) and the exact count for the wait, and drop both loose lines. |
| 11 | low | `runtime/celestia/apps/test_cli_app.py:1115` | `assert captured.out.startswith("Stopped.")` | `startswith` still passes when a `Waited` line also lands on stdout, which is the `--json` contract round 1 asked to pin. Add `assert "Waited" not in captured.out`. |
| 12 | low | `.ai-aftifacts/planning-artifacts/epics.md:2118` | `git status` → ` M .ai-aftifacts/planning-artifacts/epics.md` | The AC 1 reword ("may carry the health clause after it") that `TC-8.4-01` and the `test-plan.md` row now rely on is uncommitted, so nothing in `a41289c..d536777` carries it; a reader of the commit sees an AC that the case no longer tests. Commit the AC edit with the Story, or revert the case to the committed wording. |
| 13 | low | `runtime/celestia/apps/test_cli_app.py:1085` | `def stop_with_watch(runner, launchd, label, *, saving):` | The new seam case pins the wiring for a readable record only; nothing drives `celestia stop` with a malformed `stop.json`, so the `None` branch that carries M3 is proven by the pure function alone (`test_should_read_no_state_when_the_stop_record_is_missing` reads `_saving`, not the stream). Add one case with `stop.json` holding an unreadable document and assert the `Reading the shutdown state` line on stderr. |

## Not fixed, named

- Round-1 finding 9 stays in the product and is now pinned by a test (finding 7).
- `_limit_message`'s names branch is untested for `None`; only the wording of `_progress_line` is (finding 8).
- The `stop` docstring at `runner_commands.py:189` still says "The wait is what makes the bootout safe: it unloads the job only after every session ended", which finding 3 makes false. One docstring line; not counted as its own finding.
