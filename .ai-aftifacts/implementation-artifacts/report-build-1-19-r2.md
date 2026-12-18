# Story 1.19 round 2: build report

Branch `fix/1-19-login-protocol`, base `824dfe66`. Story file: `spec-1-19-login-protocol.md` (new sections `Round 2`, `Review Triage Log`). Paths under `runtime/celestia/` unless noted. Fake URL in fixtures: `https://claude.com/cai/oauth/authorize?state=example`. No real URL, code or token in any test, record or this report.

Base for the red-first proofs: a scratch copy of `824dfe66` with the new test files copied over it. Where a test passes on the base, the row names the mutant that kills it.

## Triage rows

| Row | Result | Test (red-first proof) |
| --- | --- | --- |
| B1 URL leak | Fixed. `LoginCoordinator.require_login(reveal_url=False)`; a launch refusal says `Run celestia login ...`, names no URL, starts no child. `RequireLoginHandler` (the `start` gate) passes `reveal_url=True`, so `start_factory_usecase.py` needed no edit. | `test_login_coordinator.py::test_should_name_no_url_and_start_no_child_when_a_launch_finds_no_login`, `..._a_login_that_waits`; `test_execute_request_usecase.py::test_should_keep_the_sign_in_url_out_of_every_record_and_log_when_a_launch_is_refused_for_the_login` (scans every file under the test root and `caplog`); `test_launch_session_handler.py` asserts the gate is called with `revealed is False`. Red on base: all three fail. Mutant `require_login(reveal_url=True)` in `launch_session_handler.py:110` is killed by the handler test (it survived before the patch). Neighbour (AC 1): `test_should_refuse_cf612_naming_the_url_when_start_finds_no_login`, `test_should_ask_the_gate_to_name_the_url_when_start_runs_the_command`. |
| B2 deadline | Fixed. `LoginCoordinator.expire()`, tick entry `auth.expire-login` (`auth_module.timer_entries`, wired `apps/runner_app.py` after `login`). Also clears an unusable or stale `login.json` and a finished child. | `test_should_stop_the_child_and_clear_the_state_when_the_timer_runs_after_the_deadline` (fake clock, no call), `test_should_keep_the_login_when_the_timer_runs_before_the_deadline`, `..._runner_that_holds_no_child`, `test_auth_module.py`, `test_should_clear_an_unusable_login_file_when_the_timer_runs` (3 cases). Red on base: `AttributeError: expire`. The two timer-list tests in `apps/test_runner_app.py` gain `auth.expire-login`. |
| B3 dead login | Fixed. A refused code to an ended child clears the login and stops the child; `_live()` clears a login whose child ended (`LoginChild.is_running()`). Test at the old `:156` rewritten. | `test_should_clear_the_login_and_stop_the_child_when_the_code_is_not_accepted`, `test_should_begin_a_new_login_when_the_code_was_not_accepted`, `..._when_the_child_ended_without_a_login`, `test_should_begin_a_new_login_naming_the_new_url_when_start_runs_after_the_login_ended` (deadline, cancel). Red on base. |
| B4 child's words | Fixed. `LoginChild.output()`; the refusal carries the last non-empty line with terminal codes, URLs, the echoed code and 20+ character tokens cut out, capped at 200 characters. Round 2 patch: `PtyLoginChild.wait_for_end` reads the master while it waits, because macOS drops unread PTY output when the child ends (a lens probe and my own first test showed it). | `test_should_name_what_the_child_said_without_the_url_the_code_or_a_token_when_the_code_is_refused`, `test_should_say_only_that_the_code_was_refused_when_the_child_said_nothing`; PTY: `test_should_return_what_the_child_printed_when_it_ended_before_the_output_was_read` (real `/bin/sh` child that exits), `test_should_keep_only_the_tail_...`. Mutant (the wait does not read) is killed by both PTY tests. |
| B5 wiring | Fixed (test only). | `apps/test_runner_app.py::test_should_refuse_cf612_naming_the_url_and_clone_nothing_when_the_runner_starts_logged_out`: real `build_runner`, real `control.start`. It passes on base by design; mutant M8 (no-op `RequireLoginHandler`) fails it. The lens reproduced the kill with a handler stub. |
| B6 split URL | Fixed. `_authorize_url` accepts a match only when a character follows it, or at the end of the output when the wait ends. Patch: `start_login` refuses a URL whose child ends within 0.2 s (`URL_SETTLE`). | `test_should_read_the_whole_url_when_the_child_prints_it_in_two_writes` (red on base: cut URL), `test_should_read_the_url_when_nothing_follows_it_before_the_wait_runs_out`, `test_should_refuse_a_url_when_the_child_ended_right_after_printing_it`. |
| B7 slow runner | Fixed. `apps/cli_app.py`: "not running" only for the not-listening message (`RUNNER_NOT_RUNNING`); a timeout keeps its text plus `Run celestia auth to see the login state.` | `test_should_not_say_the_runner_is_not_running_when_the_code_call_times_out`. Red on base. |
| B8 CR | Fixed. `PtyLoginChild.write` sends the code + `\r`. The live run with the User confirms it. | `test_should_write_the_code_with_a_carriage_return_when_the_child_reads_it` (raw-mode slave reads `b"example-code\r"`). Red on base. |
| B9 guard | Built. `CF211 LOGIN_FILE_DENIED` in `utils/error_codes.py`; `CheckToolUseUseCase` denies any tool call that names the Factory's `registry/login.json` (Read, Grep, Glob, Bash `cat`/`head`/`less`/redirect/`python -c`), alert rule `protected-path`. A product file of the same relative name is allowed (the word must start at the Factory home). Guard checked before: a Bash `cat <home>/registry/login.json` passed on the base. | `test_should_deny_cf211_and_report_it_when_a_tool_names_the_login_file` (10 cases: read, grep, cat, head, redirect, python, less, env var, case, backslash), `..._when_it_names_another_login_file`, `..._a_product_file_called_registry_login_json` (3 cases). Red on base: `ErrorCode.LOGIN_FILE_DENIED` missing and the calls pass. |
| B10 three answers | Fixed. `cancel` before the config load; a second `--code` after success answers `verified`; `cancel` with nothing pending says `No login waits; there is nothing to cancel.` | `test_should_cancel_the_login_when_factory_toml_is_broken`, `test_should_answer_verified_when_a_code_arrives_after_the_login_succeeded`, `test_should_say_nothing_was_cancelled_when_no_login_waits`. Red on base. |

"Not fixed" items: BH5, BH10 deferred as the triage says. BH7, BH8, EC10, EC6/BH9 did not fall out of the change and are deferred with a blocker each. All in `deferred-work.md` (10 new entries: those six plus the three below and the `_said` form). BH7's reading before the end exists now only while the code is awaited; reading between URL and code stays deferred. VG2 and VG3 belong to the verifier.

## Review (round 2)

The lens subagents ran from `cd919b1e`. The Agent tool takes no name for a teammate, so each carries its name in the prompt and in the task description.

| Lens | Session name | Model, effort |
| --- | --- | --- |
| Blind Hunter | `review-blind-hunter-r2-s1-19` | Opus 5.5, high |
| Edge Cases Hunter | `review-edge-cases-hunter-r2-s1-19` | Opus 5.5, high |
| Verification Gap Finder | `review-verification-gap-finder-r2-s1-19` | Sonnet 5.5, medium |

Patched: the empty `output()` on macOS (finding 1, with a byte cap); the B1 launch-handler mutant that survived; `CF211` matching a product file and a Grep pattern; `CF211` case and backslash tests; a URL of an ended child handed out; the `--code`-only CLI hint; `_live` never removing an unusable `login.json`; VG4; a test that set a private field.
Deferred (new entries): the `CF211` folder scan and indirect names; the child a graceful runner stop leaves; the `_said` form on a wrapped or redrawn line.
Rejected: the frozen matrix row "Paste code, not accepted: state stays `pending`" (a frozen block); it now holds only while the child runs. VG1 closed, no action.
Full table: `spec-1-19-login-protocol.md`, `## Review Triage Log` (16 rows). One lens finding could not be fixed by me: the design package lags the code (next section).

## For the leader: design rows I did not edit

- `designs/05-claude-code-integration/hooks.md:33`: the `PreToolUse` row lists CF202, 203, 204, 208, 209, 210; add `CF211` (login file, any Role).
- `designs/01-project-structure/modules.md:70` (`LoginCoordinator`) and `:78` (`RequireLoginCommand`): add the timer entry `auth.expire-login` on `tick` (`LoginCoordinator.expire()`); say that only `start` (the User's call) names the URL and a launch refusal names none and starts no child.
- `designs/01-project-structure/shared-domain.md:151` (`ClaudeAuthApi`): `LoginChild` gains `is_running() -> bool` and `output() -> str` (the tail of what the child printed, never logged or stored).
- `designs/01-project-structure/shared-domain.md` and the spec matrix: refused code, ended child: the state is cleared, not `pending`.

## Gates (on the final tree)

1. `ruff format --check`: 1188 files already formatted.
2. `ruff check`: all checks passed.
3. `pytest`: 7620 passed (base run of round 1: 5801 at the Story build; the first round-2 run before the review patches: 7606).
4. `node --test "installer/**/test_*.mjs"`: 37 passed, 0 failed.

## Smell check (own diff)

Shotgun Surgery: none. Feature Envy: none. Data Clumps: none. Long Method: `LoginCoordinator._code` is 40 lines; accepted, each branch is one AD-25 case. Divergent Change: none. Duplicated Code: none. Large Class: no. Long Parameter List: no. Primitive Obsession: `cli_app.py` compares `response.message` with `RUNNER_NOT_RUNNING` to tell a missing socket from a slow runner; accepted, a typed reason needs a change in `RunnerRpcApi`'s error contract (named in the triage log). Message Chains: none. Dead Code: none (`_drain` removed). Speculative Generality: none.

## Not verified

No real `claude auth login`, no browser, no clipboard, no VM (the verifier owns the UAT cases). The real Claude Code 2.1.308 output after a wrong code, and its Enter key (CR), are unmeasured; both wait for the live run.
