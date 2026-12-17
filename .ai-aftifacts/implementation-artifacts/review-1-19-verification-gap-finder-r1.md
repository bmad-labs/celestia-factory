# Story 1.19 review, round 1: Verification Gap Finder

Commit `9e8f2e7b`. Diff `961b4477^..07c2b3c5`. Scratch copy from `git archive 9e8f2e7b`.
Command set: auth module, start/launch/render-settings/default-config/login CLI/auth API/cli_app tests (356 tests).
Baseline: `356 passed`.

## AC-to-test map

Paths are under `runtime/celestia/`. `LC` = `modules/auth/usecases/test_login_coordinator.py`.

| AC | Behaviour | Test (file:line) | Verdict |
| --- | --- | --- | --- |
| 1 | `start` refuses `CF612`, names URL and `celestia login --code <code>` | `LC:239` `..._refuse_cf612_naming_the_url_when_start_finds_no_login`; `modules/control/usecases/test_start_factory_usecase.py:1094`; `modules/sessions/commands/handlers/test_launch_session_handler.py:888` (no pane opened) | Covered. Wiring gap: VG1 |
| 2 | `login` prints URL; `--code` feeds child, re-reads `auth status`, clears state | `LC:82` (start/URL), `LC:118` (feed + clear), `LC:156` (refused code keeps login), `LC:173` (no login waits), `LC:310` (child ends on own, real script), `apps/test_cli_app.py:1729,1744` | Covered |
| 3 | VM: URL out, code back, no port, no token | `apps/test_cli_app.py:1729/1744` (text only); `shared/transports/cli/test_login_command.py:19-57` (`open_browser`) | Text path covered. "No port forwarded" has no test; `TC-1.19-03` is BLOCKED. VG5 |
| 4 | Timeout or `--cancel`: stop child, clear state, `start` still `CF612` | `LC:203` (deadline), `LC:223` (cancel), `LC:239` (start re-gates) | Covered. Start after expiry: VG4 |
| 5 | No URL/code/token in log or record; `login.json` denied to every session | `LC:256` (log + file scan), `LC:284`; `shared/domain/rules/test_render_settings.py:228,238,260`; `test_launch_session_handler.py:559`; mode `0600` at `LC:91` | Covered |

## Mutants (scratch copies, never committed)

| # | Mutant | Red tests | Result |
| --- | --- | --- | --- |
| M1 | `require_login` returns before `raise CF612` | 3 failed, 353 passed | Caught |
| M2 | `logger.info("code %s", code)` before `submit_code` | 1 failed (`LC:256`) | Caught |
| M3 | `LOGIN_FILE_MODE = 0o644` | 1 failed (`LC:82`) | Caught |
| M4 | drop the `login.json` deny line from `runtime/settings/po.json` (valid JSON) | 24 failed, 332 passed | Caught |
| M5 | `cancel` does not clear | 1 failed (`LC:223`) | Caught |
| M6 | log the URL in `_begin` | 1 failed (`LC:256`) | Caught |
| M7 | launch handler skips `require_login()` | 1 failed (`test_launch_session_handler.py:888`) | Caught |
| M8 | runner wiring: `RequireLoginHandler` replaced by a no-op | 0 failed, 356 passed | **Survived** |
| M9 | `--code` success does not clear state | 3 failed | Caught |
| M10 | expired login never expires | 1 failed (`LC:203`) | Caught |
| M11 | drop `login_deny_rule` from the pin check in launch | 1 failed (CF608 test) | Caught |
| M12 | `_clear` does not stop the child | 3 failed | Caught |

11 of 12 caught. One survivor: M8.

## Findings

**VG1 (medium) `apps/runner_app.py:1047`**
`RequireLoginHandler: RequireLoginHandler(login),`
No test runs the real runner wiring of the `start` gate. M8 (no-op handler) passes all 356 tests. `start` then runs `SyncStagingCommand` and later steps before the launch gate raises `CF612`. AD-25 says the gate fires before any window or change. The unit test uses `FakeBus`, so it cannot see a wrong or missing registration.
Suggested test: in `apps/test_runner_app.py`, build the runner with a logged-out fake auth, call `control.start`, assert `CF612` and no sync/launch call.

**VG2 (low) `tests/uat/testcases/TC-1.19-01-cf612-blocks-the-start.md:52` and the `tee` command**
`... start "$PRODUCT_ROOT/blueprint" --json | tee "$RUN_DIR/evidence/tc-1.19-01-cf612.txt"`
The case stores the raw answer, which holds the real authorize URL. Run `2026-11-10-01` committed it: `tests/uat/run/2026-11-10-01/evidence/tc-1.19-01-cf612.txt`, `-login.json`, `-login-json.txt`, `-answer.txt` hold `code_challenge=` and `state=`. NFR-2 and AC5 say no URL in records. The evidence is not a Factory record, but the case should redact: pipe through `sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#'` before `tee`, and check the 0600 file by mode and keys, not by copying it. Remove the committed real URLs from the run `2026-11-10-01` evidence (the challenge is expired; still redact).

**VG3 (low) `TC-1.19-03-url-out-code-back.md:20,32,38,41`**
Uses the demo home `~/.celestia/bmad-labs-celestia-factory-test` and the demo scratch repo `/Users/admin/uat/celestia-factory-test`. `AGENTS.md` section 9 and the leader environment note say a UAT uses its own home (for example `~/.celestia/uat-cf19`). Machine paths also break the `$PROJECT_ROOT`/`$RUN_DIR` rule. A run on the demo home clears the demo state. Suggest: use `$FACTORY_HOME`, set to a run-owned home, and run the CLI over `tart-box ssh` with it.

**VG4 (low) `LC:203`**
`test_should_stop_the_child_and_clear_the_state_when_the_deadline_passes` asserts `code` answers `CF612` after expiry. No unit test asserts the AC4 sentence "`start` still answers `CF612`" after a timeout or cancel (only `TC-1.19-04`, a real run). Suggested test: after cancel and after expiry, call `target.require_login()` and assert `CF612` and `auth.starts == 2`.

**VG5 (low) AC3 "no port is forwarded"**
Nothing in the unit tests can go red if a listener is added. `TC-1.19-03` checks `lsof` but is BLOCKED. Suggested test: an import test that `modules/auth` and `shared/api/impl/claude_auth_api.py` import no `socket`/`http` server module. Otherwise leave to the User run.

**VG6 (low) UAT status lines**
`tests/uat/testcases/TC-1.19-0{1,2,4}-*.md` say `**Status**: NOT RUN` and `Not run yet.` and `tests/uat/test-plan.md:75,657-660` say NOT RUN, while runs `2026-11-10-01/02` exist and `2026-12-17-*` runs are untracked. The cases and plan do not record the result. `AGENTS.md` says the result goes in the Story spec `## Verification`; check that spec names the latest run for each case.

**VG7 (low) `TC-1.19-04-timeout-and-cancel.md:31`**
Message written as `No login waits; run celestia login first`. Code at `login_coordinator.py:29` is ``No login waits; run `celestia login` first`` (with backticks). The check `holds "No login waits"` still passes. Fix the quote.

## UAT case check

| Item | 01 | 02 | 03 | 04 |
| --- | --- | --- | --- | --- |
| Given/When/Then, each line ends with two spaces | yes (wrapped lines end ok) | yes | yes | yes |
| `$PROJECT_ROOT` / `$RUN_DIR`, no machine path | yes | yes | no (VG3) | yes (`/tmp/cfuat-19` named in prose) |
| Own Factory home (not the demo home) | yes `uat-cf19` | yes | **no** (VG3) | yes |
| Cleanup block | yes | yes | `tart-box stop` only; no state reset | yes |
| Names, codes, paths match code (`CF612`, `registry/login.json`, `0600`, `login --code/--cancel --json`, `state: none`) | yes | yes | yes | yes (VG7 quote) |
| Evidence redacted (NFR-2) | **no** (VG2) | no `--json` answers hold the URL (`tc-1.19-02-login-ok.txt`) | not stated | not stated |
| Harness gate stated | yes | yes | BLOCKED, stated | yes |

## Verdict

PASS with one medium (VG1) and six low findings. No AC lacks a test that goes red. The runner wiring of the start gate (M8) and NFR-2 redaction in UAT evidence are the two items to fix.
