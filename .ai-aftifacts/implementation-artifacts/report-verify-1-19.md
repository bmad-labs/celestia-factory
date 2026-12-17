# Story 1.19: verification report

Tested commit: `fcb88d436732666a4d80d8e6d17e5d9a212c767b` (`fix/1-19-login-protocol`), checked out at
`/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-19` on branch `verify/1-19`.
Base of the Story: `824dfe66`. No product code was edited. No VM was started; no UAT was run.

**Verdict:** PASS for the four gates, PASS for the mutant checks (15 of 15 caught), PASS for the AC 1–5
map with one low-level coverage limit noted on AC 3, PASS for UAT case readiness. No product defect
found.

## 1. Gates at `fcb88d43`

Commands run from the `verify-1-19` worktree:

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1188 files already formatted`, exit 0 |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`, exit 0 |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `7620 passed in 558.12s (0:09:18)`, exit 0 (independent re-run in this pass: `7620 passed in 579.90s (0:09:39)`, exit 0) |
| `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, exit 0 |

**Design checks at `fcb88d43`** (run from `designs/`, with the `uv run --with ...` dependencies the tools
README names; the X1–X6 detail rows are on `chore/close-epic-1`, not in this worktree, and no generated
design file was edited):
- `check_api.py`: methods 49, negative cases 291, problems 0, exit 0.
- `check_data.py`: examples 12, negative cases 67, problems 0, exit 0.
- `check_settings.py`: files 2, problems 0, exit 0.
- `check_hooks_negative.py`: negative cases 14, wrongly accepted 0, exit 0.
- `check_states.py`: Story run state 25/25 edges, Help Request 4/4, Escalation 5/5, exit 0.
- `render_api.py --check` (49 methods, 34 agent commands) and `render_records.py --check` (44) are
  idempotent, exit 0.

**Gate break (earlier pass at `eca64d05`):** in an exported copy of `fcb88d43` at
`/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-1-19-work/export`:
- added `runtime/celestia/modules/auth/_gate_break.py` with `import os` and `x=1`: `ruff format --check`
  exited 1 (`1 file would be reformatted, 1188 files already formatted`) and `ruff check` exited 1
  (`Found 2 errors`);
- added `installer/test_gate_break.mjs` with a failing assertion: `node --test` exited 1;
- pytest was broken by each caught mutant below.
All injected files were removed; the exported copy and its log are removed after this report.

## 2. Mutants

The first table records the earlier verifier pass committed at `eca64d05`; the follow-up table below
was run independently in this pass. A fresh export of `fcb88d43` (`git archive fcb88d43`) was used,
never the builder worktree or the `1-19` worktree. Each mutant applied one edit, ran the 648-test
targeted set (auth module, auth API, start, launch, render settings, config/login entities, CLI, login
transport, guard, runner app), and was restored. All 15 were caught.

| Mutant | Edit | Result (failing tests) |
| --- | --- | --- |
| B1 launch names URL | `launch_session_handler.py`: `require_login()` -> `require_login(reveal_url=True)` | 1 failed: `test_should_refuse_cf612_and_open_no_pane_when_claude_code_is_not_logged_in` |
| B2 timer expire no-op | `login_coordinator.py`: `expire()` body removed | 7 failed, incl. `test_auth_module.py:21` and `test_should_stop_the_child_and_clear_the_state_when_the_timer_runs_after_the_deadline` |
| B2b timer entry dropped | `auth_module.py`: `timer_entries` returns `{"tick": {}}` | 4 failed: `test_auth_module.py:21`, runner timer-list tests |
| B3 dead login not cleared | `login_coordinator.py`: remove `self._clear()` on an ended child's refused code | 2 failed: `test_should_clear_the_login_and_stop_the_child_when_the_code_is_not_accepted`, `test_should_begin_a_new_login_when_the_code_was_not_accepted` |
| B4 output empty | `claude_auth_api.py`: `output()` returns `""` | 3 failed: PTY output/read tests and tail test in `test_claude_auth_api.py` |
| B4b wait does not read PTY | `claude_auth_api.py`: `wait_for_end` waits without pumping | 3 failed, incl. `test_should_return_what_the_child_printed_when_it_ended_before_the_output_was_read` |
| B5 wiring | `runner_app.py:1050`: `RequireLoginHandler` replaced by a no-op subclass at composition root | 1 failed: `test_should_refuse_cf612_naming_the_url_and_clone_nothing_when_the_runner_starts_logged_out` (`apps/test_runner_app.py:585`) |
| B6 split URL | `claude_auth_api.py`: accept URL match before a terminator | 1 failed: `test_should_read_the_whole_url_when_the_child_prints_it_in_two_writes` |
| B7 slow runner as not running | `cli_app.py`: timeout branch forced to the not-running message | 1 failed: `test_should_not_say_the_runner_is_not_running_when_the_code_call_times_out` |
| B8 LF not CR | `claude_auth_api.py`: `write` sends `\n` instead of `\r` | 1 failed: `test_should_write_the_code_with_a_carriage_return_when_the_child_reads_it` |
| B9 CF211 gate dropped | `check_tool_use_usecase.py`: skip `names_login_file()` | 10 failed: `test_should_deny_cf211_and_report_it_when_a_tool_names_the_login_file` cases |
| B10 cancel loads config | `login_coordinator.py`: move `config.load()` before the cancel branch | 1 failed: `test_should_cancel_the_login_when_factory_toml_is_broken` |
| AC2 verified state not cleared | `login_coordinator.py`: remove `_clear()` on verified code | 3 failed: `test_login_coordinator.py:124`, `:341`, `:395` |
| AC3 login summary hides URL | `login_command.py`: return message without URL | 1 failed: `apps/test_cli_app.py:1761` |
| AC4 cancel leaves child state | `login_coordinator.py`: `_cancel` does not call `_clear()` | 3 failed: `test_login_coordinator.py:308`, `:551`, `:613[cancel]` |

**Follow-up independent mutation pass (fresh `git archive fcb88d43` export under the temp dir; removed
after the run):** command base
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`
with the test paths shown; all 8 caught (exit 1), 0 survived.

| # | Exact mutation | Command / tests | Counts | Named failures |
| --- | --- | --- | --- | --- |
| M1 | `start_factory_usecase.py`: `self._bus.execute(RequireLoginCommand())` -> `pass` (CF612 start gate removed) | `... test_start_factory_usecase.py test_require_login_handler.py -k "cf612 or name_the_url"` | 1 failed, 1 passed, 73 deselected | `test_should_refuse_cf612_and_send_no_other_command_when_claude_code_is_not_logged_in` |
| M2 | `login_coordinator.py`: `if not reveal_url:` -> `if False:` (launch refusal names URL and starts child) | `... test_login_coordinator.py test_execute_request_usecase.py -k "launch_finds_no_login or launch_finds_a_login_that_waits or refused_for_the_login"` | 3 failed, 339 deselected | `test_should_name_no_url_and_start_no_child_when_a_launch_finds_no_login`; `test_should_name_no_url_when_a_launch_finds_a_login_that_waits`; `test_should_keep_the_sign_in_url_out_of_every_record_and_log_when_a_launch_is_refused_for_the_login` |
| M3 | `login_coordinator.py`: `expire()` body `self._live()` -> `pass` (deadline timer no-op) | `... test_login_coordinator.py test_auth_module.py` | 7 failed, 28 passed | `test_should_stop_the_child_and_clear_the_state_when_the_timer_runs_after_the_deadline`; `test_should_clear_a_login_file_when_the_timer_runs_in_a_runner_that_holds_no_child`; `test_should_stop_the_child_when_the_timer_finds_it_ended`; `test_should_clear_an_unusable_login_file_when_the_timer_runs[broken|array|shape]`; `test_auth_module.py::test_should_stop_a_login_past_its_deadline_when_the_tick_runs_the_expire_entry` |
| M4 | `login_coordinator.py`: remove `self._clear()` in the ended-child refused-code branch | `... test_login_coordinator.py` | 2 failed, 32 passed | `test_should_clear_the_login_and_stop_the_child_when_the_code_is_not_accepted`; `test_should_begin_a_new_login_when_the_code_was_not_accepted` |
| M5 | `check_tool_use_usecase.py`: `if request.names_login_file():` -> `if False and request.names_login_file():` (CF211 guard off) | `... test_check_tool_use_usecase.py -k cf211` | 10 failed, 103 deselected | `test_should_deny_cf211_and_report_it_when_a_tool_names_the_login_file[read|grep|cat|head|redirect|python|less|env-var|case|backslash]` |
| M6 | `login_coordinator.py`: `logger.info("a Claude Code login waits for its code")` -> `logger.info("...: %s", session.url)` (URL secret leak) | `... test_login_coordinator.py` | 1 failed, 33 passed | `test_should_not_put_the_url_the_code_or_a_token_in_a_log_or_a_record` |
| M7 | `require_login_handler.py`: `execute` body `self._login.require_login(reveal_url=True)` -> `pass` (no-op VG1 wiring) | `... test_require_login_handler.py test_runner_app.py -k "name_the_url or runner_starts_logged_out"` | 2 failed, 67 deselected | `test_should_ask_the_gate_to_name_the_url_when_start_runs_the_command`; `test_should_refuse_cf612_naming_the_url_and_clone_nothing_when_the_runner_starts_logged_out` |
| M8 | `launch_session_handler.py`: `self._login.require_login()` -> `self._login.require_login(reveal_url=True)` | `... test_launch_session_handler.py -k cf612` | 1 failed, 34 deselected | `test_should_refuse_cf612_and_open_no_pane_when_claude_code_is_not_logged_in` |

## 3. AC map (Story 1.19, `epics.md:815-839`)

Paths under `runtime/celestia/` unless noted. `LC` is `modules/auth/usecases/test_login_coordinator.py`.

| AC | Tests that cover it | Mutant proof / spot check | Verdict |
| --- | --- | --- | --- |
| 1 `start` no login -> `CF612`, URL + `celestia login --code <code>`, no launch | `LC:324` (`..._refuse_cf612_naming_the_url_when_start_finds_no_login`), `modules/control/usecases/test_start_factory_usecase.py:1094`, `modules/sessions/commands/handlers/test_launch_session_handler.py:888`, `apps/test_runner_app.py:585` (wiring), `modules/auth/commands/handlers/test_require_login_handler.py:8` | B1 and B5 turn red; B5 proves the composition-root wiring | Covered |
| 2 pending login -> URL printed, `--code` fed, second `auth status`, state cleared | `LC:88`, `LC:124`, `LC:271`; `shared/api/impl/test_claude_auth_api.py:79`; `apps/test_cli_app.py:1761`, `:1776`; `shared/transports/cli/test_login_command.py:19`, `:81` | AC2 mutant turns `LC:124` and CLI tests red; B4/B4b/B6/B8 also turn red | Covered |
| 3 VM/container: URL out, code back through `celestia login --code`, no port forwarded, no token | `apps/test_cli_app.py:1761` (URL out, `open_browser=false`), `:1776` (code back); `shared/transports/cli/test_login_command.py:19`, `:45`, `:57`; guest UAT `TC-1.19-03` (BLOCKED for the User) | AC3 summary mutant turns `test_cli_app.py:1761` red. No unit test turns red if a listener is added (VG5 low); auth code has no socket listener (only the runner's Unix RPC in `test_auth_socket.py:57`, `:73`) | Text path covered; no-port-forward remains the User's live UAT |
| 4 timeout or `--cancel` stops child, clears state, `start` still `CF612` | `LC:288`, `LC:308`, `LC:477`, `LC:493`, `LC:613`; `modules/auth/test_auth_module.py:21`; `apps/test_cli_app.py:1798` | B2/B2b and AC4 cancel mutant turn timer/cancel/start-after-ending tests red; B10 turns broken-config cancel red | Covered |
| 5 no URL/code/token in record or log; `registry/login.json` denied | `LC:341` (caplog + every file scan), `LC:369`; `shared/domain/rules/test_render_settings.py:225`, `:238`, `:260`; `modules/sessions/commands/handlers/test_launch_session_handler.py:574`; `modules/guarding/usecases/test_check_tool_use_usecase.py:1212`, `:1237`, `:1261`; Agent caller `modules/auth/test_auth_socket.py:73` (`CF201`) | B9 turns 10 CF211 cases red; AC2 mutant turns `LC:341` red; render-settings/launch deny tests cover `CF608` and the template rows | Covered |

## 4. UAT cases and evidence (verifier-owned, no UAT run)

**Decision 14 / VG2 (redaction).**
- Redacted every authorize URL in `tests/uat/run/2026-11-10-01/evidence/` in a new commit (no history
  rewrite): the four real-URL files (`tc-1.19-01-cf612.txt`, `tc-1.19-01-answer.txt`,
  `tc-1.19-01-login.json`, `tc-1.19-01-login-json.txt`) and the nine remaining stand-in-URL files
  (`repro-02-stop.log`, `tc-1.19-02-login-start.txt`, `tc-1.19-02-login.json`,
  `tc-1.19-02-probe-login.json`, `tc-1.19-02-probe-start.txt`, `tc-1.19-04-login-again.txt`,
  `tc-1.19-04-login-start.txt`, `tc-1.19-04-login.json`, `tc-1.19-04-start.txt`) now hold
  `<redacted-authorize-url>`. The facts (status, code, key set, timestamps, state, mode) stay; all
  redacted JSON files parse. `grep -rnE 'oauth/authorize|client_id=|code_challenge=|9d1c250a'` over
  `tests/uat/run/2026-11-10-01/evidence/` finds nothing.
- `TC-1.19-01` pipes `start --json` through `sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'` before
  `tee` (the comma-aware pattern also keeps the sentence punctuation); it checks `registry/login.json`
  by mode (`600`), key set, `state`, deadline and URL prefix with no control byte, never copying the
  URL into evidence.
- All four cases state the redaction and use redacted commands for saved answers; no case copies
  `registry/login.json` raw.
- `TC-1.19-02` and `TC-1.19-04` now define their run-owned variables and include a Setup block (stand-in
  `claude`, scratch runtime copy, seeded Blueprint, runner, `wait_until.sh`), adapted from the earlier
  run scripts; `TC-1.19-04` waits for the tick timer to clear `login.json` with no call.

**VG3 (TC-1.19-03).** Rewritten to use the run-owned `$FACTORY_HOME=$HOME/.celestia/uat-cf19`, scratch
`$RUNTIME_DIR="$RUN_DIR/runtime"`, the real pinned binary at `$CELESTIA_ROOT/tools/claude/2.1.308/claude`,
and `$PROJECT_ROOT`/`$RUN_DIR`; no demo home (`bmad-labs-celestia-factory-test`) and no machine path
remain. The case includes a valid setup, preconditions, redacted evidence and cleanup of its own
scratch state; it stays BLOCKED for the User's live sign-in.

**UAT run folder for the next Runner:** use `tests/uat/run/2026-12-17-03/`. On the host, `-01` and `-02`
already exist under the main worktree and neither is a 1.19 run; the verify worktree has no `2026-12-17-*`
folder, so `-03` is free. `TC-1.19-03` stays BLOCKED (needs the User's own live sign-in).

**VG6 (plan and statuses).** `tests/uat/test-plan.md` rows for 1.19 and the four case `**Status**` lines
now say NOT RUN on `fcb88d43` for 01, 02 and 04 (the earlier `2026-11-10-01/02` runs were on the first
build and found D1/D2, fixed before this build) and BLOCKED for 03. No UAT PASS is claimed. The spec
`## Verification` section records only the gates, mutants and case fixes.

**VG7 (TC-1.19-04 quote).** Its `Then` now quotes the exact code string
``No login waits; run `celestia login` first`` and asserts equality in the verify command.

**Other case fixes:** every `**Given**`/`**When**`/`**Then**`/`**And**` line ends with two spaces;
each case has Priority, Design Ref, Preconditions and Cleanup; cleanup never removes `$RUN_DIR` or
`evidence/`; own scratch homes are used; 01/03 wait on the runner with
`tests/uat/harness/wait_until.sh`; 02's last start is stated as passing the login gate (it next refuses
`CF604` in the no-App-key scratch home) rather than falsely requiring shared Agents to launch there.

**Tool check.** Host has `tart-box`, `tmux`, `uv`, `git`, `pkill`, `pgrep`, `lsof`, `stat`, `sed`,
`grep`, `diff`, `cp`, `mkdir`, `python3`; `tests/uat/harness/wait_until.sh` is executable. Guest
toolchain is per the environment pack (Homebrew, `uv`, Python 3.14, Node 26, `gh`, `tmux`, iTerm2,
zsh). The VM was not started; guest checks happen in the UAT run.

## 5. Not verified / residual

- UAT cases 01, 02 and 04 are NOT RUN on `fcb88d43`; TC-1.19-03 remains BLOCKED for the User's own
  sign-in. The VM was not started and no UAT result is claimed.
- AC 3's "no port forwarded" has no unit test that goes red when a listener is added (VG5 low, already
  deferred to the User run and the live `TC-1.19-03`).
- AC 5's literal "`registry/login.json` is denied to every session" has one known deferred gap: the
  literal `CF211` match passes a folder scan, a glob, or `cd` then `cat login.json` (reviewer round 2,
  recorded in `deferred-work.md`); the settings `Read` deny and explicit-path guard are covered. No new
  product defect was found; the leader decides whether the deferral stands.
- The real Claude Code 2.1.308 TUI behaviour after a wrong code and the CR submit remain unmeasured
  (B8/live run items in `deferred-work.md` and `spec-1-19-login-protocol.md`).

The exported copy and scratch mutant files used for this report were removed after the run.
