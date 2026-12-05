# Review — Verification Gap Finder, round 2, Story 9.7

Lens: Verification Gap Finder (`bmad-code-review` → `review-prompts/verification-gap.md`), only this lens.
Model: deepseek-v4.1-flash (medium). Session `review-verification-gap-finder-r2-s9-7`.
Object: `git diff be5a25f4..88fb021a` on `feat/9-7-labs-tab-budget-truth`; `git diff 8cfd5fe4..88fb021a` for context.
Round-1 reports read first; a row is repeated only when its new test still does not falsify the fix.

## What I ran

| Check | Result |
| --- | --- |
| `pytest --collect-only -q` | **6581 tests collected** |
| Full `pytest -q` | **6581 passed, 0 failed** in 6:39 — the spec's count holds |
| Focused run (10 changed test files) | 260 passed in 6.6 s |
| Mutation matrix (below) | 8 of 9 reverts fail the cited test; one does not |
| `tests/uat/run/` | latest folder `2026-12-05-03`; still **no 9.7 run folder**; case says NOT RUN |

Mutation method: patch one source line, run the cited test, restore the file, `git status` clean afterwards.

| # | Revert | Test run | Result |
| --- | --- | --- | --- |
| M1a | drop `self._kill_session_panes(session_id)` (`launch_session_handler.py:152`) | handler relaunch test (3 params) | **3 failed** — falsifies |
| M1b | same revert | `test_should_keep_one_pane_when_a_crash_resumes_the_session` | **1 passed** — does NOT falsify |
| M1c | same revert | whole `test_runner_app.py` (56 tests) | **56 passed** — nothing in the app catches it |
| M2 | destroy branch kills `entry.window_id` only (`advance_stop_usecase.py:147`) | destroy test | failed — falsifies |
| M3 | drop the not-fresh `_print_end` call (`refresh_session_status_usecase.py:141`) | story-end test | failed — falsifies |
| M4 | drop the pane-owner `display` check (`tmux_cli_api.py:184`) | stale-pane test | failed — falsifies |
| M5 | drop the whole-file fallback (`claude_transcript_api.py:44`) | tail test | failed — falsifies |
| M6 | drop the user-prompt clear (`running_subagents.py:25`) | earlier-turn test | failed — falsifies |
| M7 | `start.model` → `reading.model` (`write_meter_reading_usecase.py:71`) | model test | failed — falsifies |
| M8 | first-seen baseline = `reading.cost_usd` (`sum_meters_usecase.py:181`) | unregistered-session test | failed — falsifies |
| R1 | `moment_of(record.time)` → `self._now()` (`refresh_session_status_usecase.py:219`) | 34 refresh tests | **all passed** |
| R2 | same in `advance_stop_usecase.py:150` | 33 advance-stop tests | **all passed** |
| R3 | drop the assistant `stop_reason` clear (`running_subagents.py:28-30`) | 22 rule/transcript/meter tests | **all passed** |

## Findings

### F1 — High — The runner crash-resume test passes with the pane-replacement fix reverted

- **Changed surface:** a relaunch kills the panes whose `@celestia-session` names the same session before it spawns (`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:152`, `self._kill_session_panes(session_id)`).
- **Impacted consumer:** the runner's crash-resume tick, `RefreshSessionStatusUseCase._resume` (`refresh_session_status_usecase.py:268-304`), reported at `runtime/celestia/apps/test_runner_app.py:846-891`.
- **Existing test evidence:** the test asserts at `test_runner_app.py:891`, `assert tools_run.respond.session_of == {"%2": DEAD_SESSION}`. Its fake says no tmux session exists: `ToolsAnswer` holds `self.session = False` and `self.panes = 0` (`test_runner_app.py:167-169`), and `has-session` answers 1 (`:179-180`). The test sets only `session_of["%1"]` and `dead.add(1)` (`:867-868`). So the resume takes `new-session`, which returns pane `%1` again, and `dead.add(1)` makes the launch's own retry issue `kill-pane -t %1`. Both assertions at `:889-890` are satisfied by that retry, not by the fix.
- **Missing verification:** an assertion that the pane tagged before the tick is gone *because the launch replaced it*, made from a fake that models the running tmux session and its one existing pane.
- **Demonstration:** I commented out `launch_session_handler.py:152`. The cited test passed, and all 56 tests in `test_runner_app.py` passed (M1b, M1c). A regression that removes the kill ships with the app-level evidence still green; only the handler unit test catches it.
- **Consequence:** the crash-resume path — the one the story and the UAT exercise — is not protected at the runner boundary. The test's own comment, "the relaunch replaces it", is not what it observes.
- **Disposition:** `patch`. Before the tick, set `tools_run.respond.session = True` and `tools_run.respond.panes = 1` (and keep `dead.add(1)`), then assert `panes == 2`, `session_of == {"%2": DEAD_SESSION}`, and that `list-panes -s -t factory -F '#{pane_id} #{@celestia-session}'` appears before `split-window`. With the fix reverted, `%1` stays tagged and `%2` is tagged beside it, so the test fails.

### F2 — Medium — The corrected UAT spend check still measures the live court, not the old reading

- **Changed surface:** scenario 4 now compares `spent_usd` before and after the old reading appears (`tests/uat/testcases/TC-9.7-01-the-labs-tab-and-the-budget-tell-the-truth.md:199-203`), `jq '.spent_usd' ...budget-after.json` equals `...budget-before.json`.
- **Impacted consumer:** the meter pass of a running court. `SumMetersUseCase` sums every reading's cumulative cost minus its baseline (`sum_meters_usecase.py:157-166`), so any live Agent that takes one turn between the two copies raises the total.
- **Existing test evidence:** the case seeds the old reading after `cp ... before` (`:168`) and waits only for `updated_at` to change (`:192-194`); it does not stop or isolate the other Agents. The story's own precondition keeps the court running (`Preconditions: celestia start`).
- **Missing verification:** a comparison that isolates the seeded session's contribution, or tolerates the other sessions' movement.
- **Demonstration:** the PO, DM or Review Lead answers anything between the two copies; `spent_usd(after) > spent_usd(before)` by a few cents, a correct $0 contribution is reported as FAIL. The inverse error is also possible if no meter pass runs: the case waits 120 s and BLOCKS.
- **Consequence:** the case that is supposed to close round-1 F1 can fail for a reason unrelated to the fix.
- **Disposition:** `patch`. Compare the delta against the seeded reading's $104.83: assert `spent_usd(after) - spent_usd(before) < 1` (a live turn is cents; a wrong baseline is $104.83), or run scenario 4 on a scratch `FACTORY_HOME` with one runner and one seeded reading. The Role check is a second gap: the seeded session is `lab-2-dev`, so `by_role` already holds `"dev"` from `lab-1-dev`; seed the old reading as `operations-director` and assert `.by_role["operations-director"] == 0` (key present, spend zero) instead.

### F3 — Medium — The record's own time is not pinned in either end-line writer

- **Changed surface:** the end line now uses the record's time, not the tick's: `refresh_session_status_usecase.py:219`, `line = pane_end_line(reason, moment_of(record.time) or self._now())`, and `advance_stop_usecase.py:150`, `line = pane_end_line(end_reason, moment_of(record.time) or self._now())`.
- **Impacted consumer:** any retried tick that reads a `session.ended` written earlier — the exact `story-end` case (`ConfirmFinalSaveUseCase` writes before the pane exits) and the "another tick already recorded that end" case.
- **Existing test evidence:** the new story-end test (`test_refresh_session_status_usecase.py:724-726`) writes the record at `case.clock` and ticks at the same `case.clock`, so `record.time == now`; the advance-stop retried-tick test (`test_advance_stop_usecase.py:543-568`) writes the earlier record at `NOW` and ticks at `NOW + 11 s` but never reads `tmux.printed`. Replacing both expressions with `self._now()` passes 34 refresh and 33 advance-stop tests (R1, R2).
- **Missing verification:** one assertion where the record's time differs from the tick's time, and one for the record's reason over the step's reason.
- **Demonstration:** the line reads `session ended crash at <tick time>` instead of the record's time; the retried advance-stop case prints the step's `stop` where the record says `crash`. All tests stay green. UAT scenario 2 explicitly checks the line against the record's `time` (`TC-9.7-01:108-111`), so only the VM run would catch it.
- **Consequence:** a late tick stamps the wrong time (and in advance-stop the wrong reason) on the kept pane, contradicting the record.
- **Disposition:** `patch`. In the story-end test, set `case.clock.now = NOW + timedelta(minutes=3)` before `case.tick()` and assert the line still says `2026-11-02T09:00:00Z`. In `test_should_finish_the_step_when_another_tick_already_recorded_that_end`, assert `tmux.printed == [("@7", "s-po", "session ended crash at 2026-11-02T09:00:00Z")]` with the clock at `NOW + 11 s`.

### F4 — Low — The new "turn ended without a tool call" clear has no test

- **Changed surface:** `running_subagents.py:27-30`: an assistant entry whose `stop_reason` is not `tool_use` clears every open start (`if isinstance(stop_reason, str) and stop_reason != "tool_use": started.clear()`).
- **Impacted consumer:** the status line's `N sub` count (`write_meter_reading_usecase.py:87-95`), on a transcript that ends at an `end_turn` with no new prompt.
- **Existing test evidence:** the new test (`test_running_subagents.py:54-62`) covers only the `user` prompt clear. Removing the `stop_reason` branch passes 22 rule, transcript and meter tests (R3).
- **Missing verification:** a start followed by an assistant `end_turn` entry, with no later prompt.
- **Demonstration:** the branch is deleted; a session killed between turns keeps showing the last turn's subagent count until the next prompt. No test fails.
- **Consequence:** a stale `N sub` on the status line, one of the ACs this story fixes.
- **Disposition:** `patch`. Add `lines = [_tool_use("t-1"), json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn"}})]` and assert `0`.

### F5 — Low — The relaunch test's three labels run one path; the fresh relaunch is unrepresented

- **Changed surface:** the pane option is keyed by session id (`launch_session_handler.py:198-211`), so only a relaunch that keeps the id can find the kept pane.
- **Impacted consumer:** `test_should_keep_one_pane_per_agent_when_a_session_relaunches` (`test_launch_session_handler.py:323-344`), cited in the spec as the `[relaunch, crash-resume, runtime-restart]` evidence.
- **Existing test evidence:** the parameter `label` is never read; all three cases execute `_command(home)` then `_command(home, SESSION)` (`:328, :332`). The Launcher also fixes `new_session_id=lambda: SESSION` (`:121`), so a fresh launch cannot get another id. The assertion is `list(launcher.session_tags) == ["%4"]` (`:337`), the fake's tag map, not a tab pane count.
- **Missing verification:** the fresh relaunch (`resume_session_id=None`, a new id), which is what an Epic restart and a crash with no transcript use.
- **Demonstration:** a fresh relaunch calls `_kill_session_panes(new_id)`, finds no pane, and splits beside the kept pane; the tab then holds two panes for one Agent. The three labels all pass because none of them is fresh. Whether RD-5 (keep the ended pane) or AC1 (one pane per Agent) wins is a decision the test does not make.
- **Consequence:** the test's name claims coverage of crash-resume and runtime-restart that it does not have, and the fresh path is unverified.
- **Disposition:** `patch`. Drop the unused labels, or give the fixture a callable session-id source and add a fresh-relaunch case with the expected pane count decided.

## Other findings

- **The kept pane dies before the replacement is proven.** `launch_session_handler.py:152` kills the session's panes, then `:155` launches. If the launch refuses with `CF999` after two dead panes (`:244-248`), the previous kept pane and its end line are already gone, and the Agent has no pane. No test asserts the state after a failed relaunch. The smallest check: a Launcher with a pre-tagged pane and `dead_panes=[1, 1]`, asserting the chosen outcome (old pane kept until the new one is alive, or explicitly gone).
- **One destroy path is not guarded.** `advance_stop_usecase.py:77` calls `_close_lab_panes` outside the `try` that wraps the entry-present path (`:80-84`). `_lab_session_ids` (`:175-182`) reads records with no `FactoryError`/`OSError` guard, so an unreadable log raises out of `execute` and the destroy step never finishes; the same read failure on the entry-present path is only a warning. No test covers unreadable records on either path.

## Answers to the round-2 questions

| Question | Answer |
| --- | --- |
| Does each new test fail when its fix is reverted? | No. Seven do; the runner crash-resume test does not (F1). The record-time and assistant-stop-reason behaviours have no test at all (F3, F4). |
| Does the relaunch test count panes? | It counts the fake's tagged panes per session (`session_tags`), not the tab's pane count, and its three labels run the same resume (F5). |
| Does the destroy test cover an ended Agent? | Yes. `lab-1-dev` is in the records and not the registry; the test asserts `%8` and `%9` are both killed (`test_advance_stop_usecase.py:259-293`). |
| Does the story-end test assert the printed line and reason? | Yes, line and `story-end` reason, with a dead window whose verdict says otherwise (`test_refresh_session_status_usecase.py:724-726`). Its time equals the tick's, so the record-time precedence is still unpinned (F3). |
| Does the meter test use a session's cost? | Yes: `cost_usd=2.5`, asserts `spent_usd == 2.5` and `by_role == {"review-lead": 2.5}`; reverting the baseline fails it (M8). |
| Is the record count 6581? | Yes: 6581 collected, **6581 passed, 0 failed**. |
| Is the UAT case corrected? | Scenario 3 yes (per-session option, ended Dev included, trailing spaces restored). Scenario 4 is better but the delta still includes the live court (F2), and its `by_role.dev` check cannot fail because `lab-1-dev` already contributes `dev` (the seeded old session is `lab-2-dev`). The case is still NOT RUN. |
