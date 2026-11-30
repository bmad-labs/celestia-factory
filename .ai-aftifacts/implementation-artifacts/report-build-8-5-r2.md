# Build report — Story 8.5, fix round 1

**Branch**: `feat/8-5-auth-before-first-start`
**Base commit**: `282953c`
**Fix commit**: `4b81f62` — `fix(auth): answer install-check when Claude Code is missing`
**Triage**: `triage-8-5-r1.md`; verifier report `report-verify-8-5.md`.

## Per id

| id | Change | Where |
| --- | --- | --- |
| H1 | `_auth_without_runner` wraps the local read in `try/except FactoryError` and answers `CF607` (`TOOL_CHECK_FAILED`, exit 3) with a message naming `celestia install-check`; the "runner log" sentence no longer reaches a machine with no runner. New test `test_should_answer_cf607_naming_install_check_when_auth_runs_with_no_runner_and_no_claude`. | `apps/cli_app.py:337-346`; `apps/test_cli_app.py:1303-1320` |
| H2 | New test patches `cli_app.ClaudeAuthProcessApi` with a recorder and runs `main(["auth"])`; it asserts the reader received `(home.claude_tools, home.claude_config)` in that order. | `apps/test_cli_app.py:1323-1347` |
| M1 | The local refusal now carries `presenter.to_data()` in the response object (`Response(LOGIN_REQUIRED, message, data)`), and a new test calls `_auth_without_runner` with a seeded stale `registry/login.json`: it asserts `data == {"state": "none"}` and the file byte-equal. A failure answer still prints no `data`, so the test reads the response object, as the verifier's F3 requires. | `apps/cli_app.py:347-350`; `apps/test_cli_app.py:1350-1365` |
| M2 | `celestia login` with no runner now answers `CF612` with `auth_before_runner(LoginState.NONE)`, naming `celestia start`; the code is never echoed. New test covers `login --code 123456 --json`. | `apps/cli_app.py:312-316`; `apps/test_cli_app.py:1368-1385` |
| M3 | The verifier's case edits are kept: `TC-8.5-01` now asserts `"method" in data` is `False`, so the case cannot pass on `control.auth`; the same commit carries the other verifier fixes to all three cases. | `tests/uat/testcases/TC-8.5-0{1,2,3}-*.md` |
| M4 | `FakeAuth` takes `error: FactoryError | None` and raises it from `status`, and records every `pin` in `pins`; the reader's signed-out test asserts `auth.pins == [PIN]`. | `modules/auth/usecases/fakes.py:31-50`; `modules/auth/usecases/test_read_auth_status_usecase.py:31` |

## Mutations

Every new or changed test was made red by removing the behaviour, then the source was restored.

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_answer_cf607_naming_install_check_when_auth_runs_with_no_runner_and_no_claude` | `except FactoryError` → `except ValueError`, so the `CF999` error escapes | FAILED: exit 1, expected 3 |
| `test_should_read_the_factory_claude_tools_and_config_folder_when_auth_runs_with_no_runner` | Swap the two arguments to `ClaudeAuthProcessApi(home.claude_config, home.claude_tools)` | FAILED: recorded paths reversed |
| `test_should_answer_none_and_keep_the_stale_login_when_no_runner_reads_the_state` | Read `registry/login.json` and answer `{"state": "pending", "url": <stale>}` | FAILED: response data held the stale URL |
| `test_should_refuse_cf612_naming_celestia_start_when_login_code_runs_with_no_runner` | Delete the `RUNNER_UNAVAILABLE` branch in the login path, so `call_runner`'s `CF601` answer returns | FAILED: exit 1, expected 3 (`CF601`) |
| `test_should_answer_none_and_start_no_child_when_claude_code_reports_no_login` | `self._auth.status(self._pin)` → `self._auth.status("")` | FAILED: pin recorded as `""`, expected `2.1.308` |

Targeted suite after each revert: 71 passed.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1134 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5905 passed in 354.28s` (was 5,901; +4 new tests) |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

## Not fixed

- F2/edge-F2 — the fallback still triggers on `RUNNER_UNAVAILABLE` rather than only on `is_running() == false`, so a booting runner costs one timeout before the local answer. Triage accepted this: one call covers a stopped runner, a stale socket and a dropped call.
- F6/F7/F8/F9 — `claude` writing JSON to stderr, a status read over 10 s, the duplicate home probe and a silently defaulted pin: the triage's fix list stops at H1/H2/M1-M4; these stay open.
- `celestia auth` outside a product repo and the `data.method` divergence are the triage's accepted items, unchanged.

## Notes

- `AGENTS.md` carries the leader's uncommitted edit and was not staged: the commit holds only the seven files named above.
- The verifier's probe under `/tmp/verify-8-5/` was not copied into the repo.
- The UAT cases remain `NOT RUN`; the VM run is the leader's phase.
