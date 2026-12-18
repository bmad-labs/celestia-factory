---
title: 'Log in to Claude Code before the Factory starts'
type: 'feature'
created: '2026-11-09'
status: 'in-review'
route: 'dispatch'
baseline_commit: 'c6f365c'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `celestia start` launches tmux windows without checking whether Claude Code is authenticated in
the Factory config folder. An unauthenticated install then fails deep inside a session, and a VM has no
browser the User can reach.

**Approach:** Detect the login with `claude auth status --json` at `start` and before every launch. Refuse
`CF612` naming the authorize URL. Add `control.auth` and `control.login` so the runner runs `claude auth login`
as a supervised PTY child, relays the URL out and the pasted code in, then verifies with `auth status` again.
The Factory moves text only; Claude Code keeps the credential.

## Boundaries & Constraints

**Always:** `control.auth` and `control.login` accept only the User's caller; an Agent gets `CF201`. No URL,
code or token enters `.factory/`, a record or a log line; only `registry/login.json` holds the pending state,
mode `0600`. One pending login at a time. A pending URL is answered unchanged by a second start. The login
child runs from the Factory config folder with the pinned binary.

**Never:** store or copy a token; forward a port; add a host-side browser service; log command output; change
`runtime/config/profiles/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start, logged in | `celestia start`, `loggedIn: true` | start continues, no auth message | N/A |
| Start, no login | `loggedIn: false`, no pending | no session, answer `CF612`, message names the URL and `celestia login --code <code>` | a login child is started so the URL exists |
| Start, login pending | a pending login | no session, `CF612` with the same URL, child untouched | N/A |
| Paste code, accepted | `control.login {action: code, code}` then status true | state `verified`, child stopped, `login.json` gone | N/A |
| Paste code, not accepted | status still false | `CF612`, state stays `pending` | message names the retry command |
| Timeout | now past `deadline` | child stopped, state cleared, `CF612` on the next code/start | no child left |
| Cancel | `control.login {action: cancel}` | child stopped, `login.json` gone | N/A |
| Agent caller | a registered session calls `control.*` | `CF201` | nothing changes |

</frozen-after-approval>

> **Superseding note (leader detail X6, 2026-12-17):** the frozen row "Paste code, not accepted: state stays
> `pending`" holds only while the login child still runs. When the child has ended, a refused code clears the
> login instead (triage B3). The frozen text above stays unchanged.

## Code Map

- `designs/03-ingress-api/_api.json` -- the two rows restored from `8b8a82c`; `render_api.py` and
  `tools/render_agent_commands.py` regenerate `rpc/`, `agent-commands.md` and the catalog.
- `designs/01-project-structure/{error-codes.md,modules.md,shared-domain.md,configuration.md,README.md}` and
  `designs/README.md` -- the design rows the proposal approves.
- `runtime/celestia/utils/error_codes.py` -- the Enum; `error-codes.md` message must match byte for byte.
- `shared/api/impl/claude_cli_process_api.py` -- the shape to copy: `tools/<pin>/claude`, `CLAUDE_CONFIG_DIR`.
- `shared/domain/types/factory_home.py` -- `claude_config` is the login child's config folder; add
  `login_file` there.
- `modules/control/usecases/start_factory_usecase.py` -- gate after `_prepare_claude_code`, before
  `SyncStagingCommand`.
- `modules/sessions/commands/handlers/launch_session_handler.py` -- the one launch function; gate before
  `ensure_session`.
- `apps/runner_app.py` -- `OutsideCalls`, `real_outside_calls`, `_launch_session_handler`, the RPC map.
- `apps/cli_app.py` + `shared/transports/cli/` -- `celestia auth`, `celestia login`, the `open` call.
- `shared/domain/rules/bind_caller.py` and `rpc_server._refusal` -- every `control.*` already refuses an
  Agent with `CF201`; reuse it.

## Tasks & Acceptance

**Execution:**
- [x] `designs/*` + `error_codes.py` + `components` -- apply the approved rows, render, byte-match `CF612`
- [x] `shared/domain/enums/login_state.py`, `entities/login_session.py`, `rules/login_state.py` -- the pure
      state table and the pending-login entity
- [x] `shared/domain/apis/claude_auth_api.py`, `shared/api/impl/claude_auth_api.py` -- `status`, PTY
      `start_login`, `submit_code`, `stop`
- [x] `modules/auth/{auth_controller,models,usecases/login_coordinator}.py` -- one pending login, deadline,
      verify, cancel/expire, no secret in logs
- [x] `runner_app.py`, `start_factory_usecase.py`, `launch_session_handler.py` -- wiring and both gates
- [x] `apps/cli_app.py`, `shared/transports/cli/login_command.py` -- `auth`, `login`, `open_browser`
- [x] tests beside each subject; `spec-1-19-login-protocol.md`; `tests/uat/TC-1.19-01..04`

**Acceptance Criteria:**
- Given `celestia start` and no login, when it runs, then it answers `CF612`, names the URL and
  `celestia login --code <code>`, and no launch command is sent.
- Given a pending login, when `celestia login --code <code>` succeeds, then `auth status` is checked,
  `registry/login.json` is gone and the next start continues.
- Given an Agent caller, when it calls `control.auth` or `control.login`, then the answer is `CF201`.
- Given any record, log or `.factory/` file after a full login flow, then no URL, code or token appears.
- Given a timeout or `--cancel`, then the child is stopped and the pending state is cleared.

## Implementation Notes

- The config carries two new keys, `login_timeout_min` (default 10) and `open_browser` (default true), in
  `factory.toml`, its schema (both copies), the annotated example and the shipped default. `open_browser`
  mirrors `open_iterm_on_start`: `celestia login` reads it without the schema load, and a VM sets it false.
- Every `--settings` template denies `Read(//<home>/registry/login.json)`, and the launch handler requires
  the rule for every Role, so a template without it refuses `CF608`. The validator keeps no holdout or
  secrets deny, but it now has the login deny.
- The start gate goes through `RequireLoginCommand` to `RequireLoginHandler`, so a use case never calls
  another module's use case (modules.md rule). The launch handler may call the auth use case directly,
  because a command handler is an allowed caller.
- `status()` raises `CF999` when `claude auth status --json` fails or prints no `loggedIn` boolean. A
  `loggedIn: false` answer is a normal state, not an error.
- `start_login` reads the URL for at most `LOGIN_URL_TIMEOUT` (20 s), not the whole login deadline; the
  child stays alive for the code. A child that prints no URL is stopped before `CF999`.
- After the code, the coordinator checks `auth status` once. A false answer keeps the pending login and
  answers `CF612`, so the User can paste again while the child is alive.
- An expired login, or one whose child this runner process lost (a restart), is cleared and answers `none`;
  `start` and `require_login` then begin a fresh login.
- The e2e stand-in `claude` answers `auth status --json` as logged in, and the new CLI/e2e/unit tests were
  added beside their subjects. The UAT cases are written; no VM run was made for this Story.

## Round 2 (review fixes, base `824dfe66`)

Triage: `triage-1-19-r1.md`. Paths are under `runtime/celestia/`.

**Tasks:**
- [x] B1 `modules/auth/usecases/login_coordinator.py` -- `require_login(reveal_url=False)`: a launch refusal
      names no URL and starts no child; `RequireLoginHandler` (the `start` gate) passes `reveal_url=True`.
- [x] B2 `LoginCoordinator.expire()` and `auth_module.timer_entries` (`auth.expire-login` on `tick`, wired in
      `apps/runner_app.py`): the deadline, a finished child and a `login.json` of a dead runner clear with no call.
- [x] B3 a refused code to an ended child, or a child that ended on its own, clears the login; the next
      `login` or `start` begins a new one.
- [x] B4 `LoginChild.output()`; the refusal carries the child's last line, cut of terminal codes, URL, echoed code
      and token-like text.
- [x] B5 `apps/test_runner_app.py` -- `control.start` with a logged-out auth answers `CF612` and clones nothing.
- [x] B6 `_authorize_url` accepts a match only when a terminator follows, or at the end of the output.
- [x] B7 `apps/cli_app.py` -- "not running" only when the socket does not listen; a slow runner keeps its message.
- [x] B8 `PtyLoginChild.write` ends the code with CR.
- [x] B9 `CF211`: the guard denies any tool call that names `registry/login.json` (`check_tool_use_request.py`).
- [x] B10 `cancel` needs no config; a second `--code` after success answers `verified`; `cancel` with nothing
      pending says so.

**Notes:**
- `LoginChild` gains `is_running()` and `output()`; the output is never logged or stored.
- The matrix row "Paste code, not accepted: state stays `pending`" now holds only while the child still runs. An
  ended child cannot take another code, so the login is cleared (B3). The frozen row is unchanged.
- Deferred, each with its blocker in `deferred-work.md`: BH5, BH10, BH7, BH8, EC10, EC6/BH9 (orphan child), the
  `CF211` folder scan, the child left by a graceful stop, the `_said` form.
- The guard `CF211` is literal on purpose: it names the Factory's `registry/login.json` by path, so a folder scan, a
  glob or `cd` then `cat` pass. The `Read` deny rule and the post-MVP sandbox are the rest of the cover.

## Review Triage Log

Round 2, lenses `review-blind-hunter-r2-s1-19` (Opus 5.5 high), `review-edge-cases-hunter-r2-s1-19`
(Opus 5.5 high), `review-verification-gap-finder-r2-s1-19` (Sonnet 5.5 medium). Diff `824dfe66..cd919b1e`.

| # | Lens | Finding | Verdict | Route |
| --- | --- | --- | --- | --- |
| 1 | BH, EC | `output()` is empty on macOS: the child ended before the read and the PTY dropped its output | medium, probed | patch: `PtyLoginChild.wait_for_end` reads the master as it waits, bounded tail |
| 2 | EC | Output read has no byte cap; a chatty helper holds the worker | low | patch: `PUMP_READS` per call, `PRINTED_LIMIT_BYTES` tail |
| 3 | BH, VG | The B1 test injects the refusal; a launch handler with `reveal_url=True` passes every test | medium, mutant survived | patch: launch handler test asserts `revealed is False` |
| 4 | BH, EC | `CF211` matches a product file `registry/login.json` and a Grep pattern | medium | patch: word must start at the Factory home; tests |
| 5 | BH, EC | `CF211` passes a folder scan, a glob, `cd` then `cat` | medium | defer (design decision which `registry/` files Agents may read); docstring states the limit |
| 6 | VG | `CF211` case and backslash folding has no test | low | patch: three parametrized cases |
| 7 | BH, EC | design package lacks `CF211` in `hooks.md`, `is_running`/`output`, `auth.expire-login`, and the URL rule | not mine | reported to the leader (X1/X2); no edit under `planning-artifacts/` |
| 8 | BH, EC | B6: a URL at the end of the output is handed out for a child that already ended | medium | patch: `start_login` refuses a child that ends within `URL_SETTLE` |
| 9 | BH, EC | B7 hint is written for `--code`, compares message text | low | patch: neutral hint "to see the login state"; message compare kept (one constant) |
| 10 | BH | graceful runner stop leaves the child | medium | defer (new entry; the EC6 entry covers the crash case only) |
| 11 | BH | `_said` leaks wrapped fragments; "last line" unmeasured | low | defer (needs the real binary) |
| 12 | BH | frozen matrix row says "state stays `pending`" | not a defect of the code | reject (frozen block, human-owned); noted in Round 2 Notes and the report |
| 13 | BH | test sets private `_config` | low | patch |
| 14 | EC | an unusable `login.json` logs every tick and is never removed | low | patch: `_live` clears it |
| 15 | VG | VG4: no test that `start` begins a new login after a deadline or a cancel | low | patch: parametrized test |
| 16 | VG | VG1 closed, B1-B10 fixes go red under mutation | none | no action |

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- expected: clean
- `uv run --no-project --with ruff==0.17.3 ruff check` -- expected: clean
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- expected: all pass
- `node --test "installer/**/test_*.mjs"` -- expected: all pass
- `python3 tools/render_api.py`, `uv run --no-project tools/render_agent_commands.py`,
  `python3 tools/check_api.py`, `python3 tools/check_data.py` from `designs/` -- expected: clean

**Results (2026-11-09):**
- `ruff format --check` and `ruff check`: clean.
- `pytest`: 5801 passed (50 more than the baseline).
- `node --test "installer/**/test_*.mjs"`: 36 passed.
- `check_api.py`: 47 methods, 281 negative cases, 0 problems. `check_data.py`: 12 examples, 67 negative
  cases, 0 problems. `check_settings.py`: 2 files, 0 problems. Renderers are idempotent.
- A real PTY run of `ClaudeAuthProcessApi` against a stand-in `claude` read the URL, fed the code,
  turned `auth status` to logged in, and stopped the child.

**UAT:** TC-1.19-01 NOT RUN (needs the guest's real Factory-owned Claude Code 2.1.308 with its passing
smoke record, and a seeded Blueprint); TC-1.19-02 NOT RUN; TC-1.19-03 BLOCKED (the User's own sign-in);
TC-1.19-04 NOT RUN. No VM run was made for this Story.

## Verification (independent, 2026-11-10, commit `961b447`)

**Gates, re-run on a clean tree:**
- `ruff format --check`: 1115 files already formatted. `ruff check`: all checks passed.
- `pytest`: 5801 passed (baseline 5751: +50). `node --test "installer/**/test_*.mjs"`: 36 passed.
- `designs/`: `check_api.py` 47 methods, 281 negative cases, 0 problems; `check_data.py` 12 examples,
  67 negative cases, 0 problems; `check_settings.py` 2 files, 0 problems; `render_api.py --check` and
  `render_records.py --check` change nothing. `check_data.py` and `check_settings.py` need
  `--with jsonschema==4.26.0 --with ruamel.yaml` under `uv run --no-project`.
- Re-run after the three code and design fixes below: format/check clean, `pytest` 5801 passed,
  `check_api.py` 47/281/0, both renderers idempotent.

**Falsification (mutation, then `git checkout` restore; tree clean after each):**

| Mutation | Caught by |
| --- | --- |
| start gate line removed | 9 failures, incl. `test_should_refuse_cf612_and_send_no_other_command_when_claude_code_is_not_logged_in` |
| launch gate line removed | `test_should_refuse_cf612_and_open_no_window_when_claude_code_is_not_logged_in` |
| authorize-URL pattern narrowed | `test_should_read_the_first_authorize_url_when_the_child_prints_it` |
| code not written to the child | `test_should_feed_the_code_and_clear_the_state_when_the_status_verifies` |
| `_clear` does not stop the child | the deadline and cancel tests (3 failures) |
| `control.*` opened to Agents | `test_should_refuse_cf201_when_an_agent_calls_the_login` |
| login deny no longer required at launch | `test_should_refuse_with_cf608_when_the_template_carries_no_holdout_deny_rule` |
| login deny removed from `po.json` | `test_should_carry_the_holdout_and_secrets_deny_rules_when_a_non_validator_template_is_rendered[po]` |
| **URL added to the start-time `logger.info` line** | SURVIVED on the first pass; **caught after the fix** (`test_should_not_put_the_url_the_code_or_a_token_in_a_log_or_a_record`) |

**Findings, in triage order:**

1. **Blocker for AC 6 (`no secret in logs`), FIXED and re-checked.** The URL/`code` scan in
   `test_should_not_put_the_url_the_code_or_a_token_in_a_log_or_a_record` ran
   `target.execute(LoginRequest("start"))` outside `caplog.at_level`, so the root logger's default
   `WARNING` level dropped the `INFO` line: the URL in that line passed the whole file. The test now wraps
   `start`, `status`, the expired `status`, a second `start` and `code` in `caplog.at_level(logging.INFO)`;
   the same mutation now fails that test.
2. **Wrong design row, FIXED.** `modules.md:69` said `LoginPresenter` returns (`state`, `url?`,
   `method?`); the code (`login_presenter.py:12`) and `_api.json` `control.login.output` return `state`
   and `url` only. The row now says `state`, `url?`.
3. **Duplicated enum clause in the generated RPC docs, FIXED.** The three `_api.json` descriptions for
   `control.auth.state`, `control.login.action` and `control.login.state` repeated their own `Values: …`
   sentence that `render_api.py` already appends. The descriptions are trimmed, the files re-rendered, and
   `grep "Values:.*Values:" rpc/` finds nothing.
4. **UAT `TC-1.19-04` asserted a message the code never prints** (`"the message says the login expired"`;
   the code answers `No login waits; run celestia login first`). Corrected in the case.
5. **UAT paths did not match the plan's harness.** `--home` is `~/.celestia/<repo>` itself, so
   `login.json` is `$FACTORY_HOME/registry/login.json`, the factory root is
   `$FACTORY_HOME/gate/state/.factory`, and the pinned tool is
   `$CELESTIA_ROOT/tools/claude/<pin>/claude`. The cases used `$RUN_DIR/home/.celestia/acme-shop/…` and
   `$RUN_DIR/tools/…`. Corrected in the four cases, and `$CELESTIA_ROOT` / `$RUNTIME_DIR` are now in the
   plan's variable table.
6. **`TC-1.19-01` was rewritten to run on the real install, and its safety leg is settled.** The case
   now starts from the guest's real Factory-owned Claude Code 2.1.308 (`$CELESTIA_ROOT` is the real
   `~/.celestia`, so the pin check and the passing smoke record of Story 1.18 satisfy `CF606` without a
   stand-in and without a new smoke turn) and a seeded Blueprint at `$PRODUCT_ROOT/blueprint` with
   `intent/`, `prds/`, `architecture/` and `architecture/designs/`, so `CF604` passes. It runs the real
   runner, CLI and `claude auth login` with `CLAUDE_CONFIG_DIR=$FACTORY_HOME/claude`, a fresh folder with
   no credential: the guest's own `~/.claude` login is never read or changed, and the gate answers
   `CF612` with the URL. The case asserts no tmux window and no `session.started`. It is NOT RUN: no VM
   run was made, and no AC is marked done.

**Seam note:** the start gate has no integration test through the real `CommandBus`; `test_runner_app.py`
proves `RequireLoginHandler` is registered, and the use-case test proves its position with a fake bus.
Acceptable, but the seam is only covered by two halves.

## Verification (independent verifier, 2026-12-17, commit `fcb88d43`)

**Gates (worktree `verify-1-19`, HEAD `fcb88d43`):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -> 1188 files already formatted, exit 0.
- `uv run --no-project --with ruff==0.17.3 ruff check` -> all checks passed, exit 0.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -> 7620
  passed in 558.12s, exit 0.
- `node --test "installer/**/test_*.mjs"` -> 37 passed, 0 failed, exit 0.
- Gate break in an exported copy (`git archive fcb88d43`): an unformatted file with an unused import gave
  `ruff format --check` exit 1 (1 file would be reformatted) and `ruff check` exit 1 (2 errors); a failing
  `installer/test_gate_break.mjs` gave `node --test` exit 1.

**Mutants (fresh exported copy of `fcb88d43`, 15 of 15 caught; targeted suite 648 tests, plus the
smaller subsets named in the report):**
- B1 launch `reveal_url=True`: 1 failed (`test_should_refuse_cf612_and_open_no_pane_when_claude_code_is_not_logged_in`).
- B2 `expire()` no-op: 7 failed (timer tests); B2b `timer_entries` drops `auth.expire-login`: 4 failed
  (`test_auth_module.py:21` plus runner timer-list tests).
- B3 ended-child refused code does not clear: 2 failed (`test_should_clear_the_login_and_stop_the_child_when_the_code_is_not_accepted`, `test_should_begin_a_new_login_when_the_code_was_not_accepted`).
- B4 `output()` empty: 3 failed; B4b `wait_for_end` does not read the PTY: 3 failed (macOS dropped-output
  tests).
- B5 wiring: a no-op `RequireLoginHandler` subclass at `apps/runner_app.py:1050`: 1 failed
  (`test_should_refuse_cf612_naming_the_url_and_clone_nothing_when_the_runner_starts_logged_out`).
- B6 split URL: 1 failed (`test_should_read_the_whole_url_when_the_child_prints_it_in_two_writes`).
- B7 slow runner as not running: 1 failed (`test_should_not_say_the_runner_is_not_running_when_the_code_call_times_out`).
- B8 LF instead of CR: 1 failed (`test_should_write_the_code_with_a_carriage_return_when_the_child_reads_it`).
- B9 CF211 gate dropped: 10 failed (`test_should_deny_cf211_and_report_it_when_a_tool_names_the_login_file` cases).
- B10 cancel loads config first: 1 failed (`test_should_cancel_the_login_when_factory_toml_is_broken`).
- AC checks: verified state not cleared: 3 failed; login summary hides URL: 1 failed; cancel leaves child
  and state: 3 failed.

**AC map:** AC 1–5 each map to tests that go red under the mutants above; full file:line table is in
`report-verify-1-19.md`. AC 3's "no port forwarded" has no unit test that goes red when a listener is
added (VG5 low); it stays with the User's live run of `TC-1.19-03`.

**UAT cases and evidence (verifier-owned changes, not a UAT result):** all 13 files in
`tests/uat/run/2026-11-10-01/evidence/` redact every authorize URL (the four real URLs and the nine
stand-in fixture URLs) to `<redacted-authorize-url>` in a new commit (no history rewrite); no
`oauth/authorize`, `client_id=` or `code_challenge=` remains and the JSON files parse; `TC-1.19-01`
redacts before `tee` and checks `login.json` by mode and keys; `TC-1.19-02`/`TC-1.19-04` define their
run-owned variables and include Setup blocks; `TC-1.19-03` uses the run-owned `$FACTORY_HOME` and no
machine paths; `TC-1.19-04` quotes ``No login waits; run `celestia login` first``; all four cases
redact with `sed -E 's#(oauth/authorize)[^ ",]*#\1?<redacted>#'`, have two-space GWT lines, own scratch
homes, cleanup that keeps `$RUN_DIR/evidence/`, and pass the plan status as NOT RUN on `fcb88d43` (03
BLOCKED for the User). Next run folder: `tests/uat/run/2026-12-17-03/`. No VM run was made for this
verification.

**Follow-up pass (same commit `fcb88d43`, fresh export):**
- Gates re-run: `ruff format --check` 1188 files already formatted; `ruff check` all checks passed;
  `pytest` 7620 passed in 579.90s (0:09:39); `node --test "installer/**/test_*.mjs"` 37 passed, 0 failed.
- Design checks at `fcb88d43` (X1–X6 rows are on `chore/close-epic-1`, not this worktree; no generated
  file edited): `check_api.py` 49 methods, 291 negative cases, 0 problems; `check_data.py` 12 examples,
  67 negative cases, 0 problems; `check_settings.py` 2 files, 0 problems; `check_hooks_negative.py`
  14 negative cases, 0 wrongly accepted; `check_states.py` 25/4/5 edges matched; `render_api.py --check`
  (49 methods) and `render_records.py --check` (44) idempotent.
- Independent mutants in a fresh `git archive fcb88d43` scratch copy: 8 of 8 caught (0 survived) — CF612
  start gate removed (1 failed, incl. `test_should_refuse_cf612_and_send_no_other_command_when_claude_code_is_not_logged_in`);
  launch refusal `reveal_url` branch removed (3 failed); `expire()` no-op (7 failed, 28 passed);
  ended-child refused-code `_clear()` removed (2 failed, 32 passed); CF211 guard disabled (10 failed);
  `_begin` logs the URL (1 failed, 33 passed); no-op `RequireLoginHandler` (2 failed, incl. runner wiring
  test); launch handler `reveal_url=True` (1 failed). Scratch copy removed.

## Verification (UAT run, 2026-12-17, commit `eca64d05` / product `fcb88d43`)

**UAT on VM `factory-lab`** (run folder `tests/uat/run/2026-12-17-03/`):
- TC-1.19-01 PASS (`evidence/tc-1.19-01-cf612.txt`, `-login-mode.txt`, `-login-check.txt`,
  `-windows-before.txt`, `-windows-after.txt`, `-session-started.txt`): `CF612` with redacted authorize
  URL and `celestia login --code <code>`, `login.json` mode `600` with pending state, no new tmux window,
  no `session.started`.
- TC-1.19-02 PASS (`evidence/tc-1.19-02-login-ok.txt`, `-code.txt`, `-calls.log`, `-start.txt`): pending
  URL printed, code verified with a second `auth status`, `login.json` gone and child ended, next start
  passed the login gate (`CF604`, not `CF612`).
- TC-1.19-03 BLOCKED: not run; needs the User's live sign-in.
- TC-1.19-04 PASS (`evidence/tc-1.19-04-login-start.txt`, `-timeout-code.txt`, `-start.txt`,
  `-login-again.txt`, `-cancel.txt`): timeout cleared child and state and answered `CF612`; start still
  answered `CF612`; cancel answered `state: none` and cleared child and state.
- Evidence redaction scan: zero `client_id=` / `code_challenge=` hits in `evidence/` and run logs.
- VM `tart-box status` after run: `factory-lab is off` (relay on, guest bridge off). Full report:
  `.ai-aftifacts/implementation-artifacts/report-uat-1-19.md`.

## Verification (live UAT, 2026-12-18, run `tests/uat/run/2026-12-18-02/`)

- TC-1.19-03 PASS: guest printed the redacted authorize URL with `open_browser = false`; the User opened
  it on the host and signed in; the host clipboard watcher sent the copied code through
  `celestia login --code`; response was `ok`/`CF000`/`state: verified`, `registry/login.json` gone, no
  diff in listening ports and no Factory listener, no token strings in evidence. VM stopped after run;
  evidence redacted (`url-out-ok`, `code-back-ok`, `listen-diff-clean`, `no-token-strings`).

