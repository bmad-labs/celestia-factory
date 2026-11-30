# Build report — Story 8.5, fix round 2

**Branch**: `feat/8-5-auth-before-first-start`
**Base commit**: `4b81f62`
**Fix commit**: `e950830` — `fix(auth): name the command that installs Claude Code`
**Triage**: `triage-8-5-r2.md`.

## Per id

| id | Change | Where |
| --- | --- | --- |
| N1 | The `CF607` sentence now names `celestia start`, which installs the pinned Claude Code (`prepare_claude_code_usecase.py:55-58`) and prints the sign-in step. `install-check` no longer appears. Test renamed to `…_naming_celestia_start_…`. | `apps/cli_app.py:339-344`; `apps/test_cli_app.py:1304-1321` |
| N2 | The `CF607` branch is decided by `(home.claude_tools / pin / "claude").is_file()` before the read, not by the exception. A present binary whose read fails stays `CF999` with "run `celestia start` and read its log"; the runner-log sentence is gone. A new parametrized test covers bad JSON and a timeout (the timeout case patches `CLAUDE_AUTH_STATUS_TIMEOUT` to 0.05 s). | `apps/cli_app.py:338-352`; `apps/test_cli_app.py:1324-1348` |
| N3 | `login`, `login --code` and `login --cancel` with no runner answer `CF601` with "The Factory runner is not running; run `celestia start`, then run `celestia login` again." They claim no sign-in state; `CF612` stays on the `auth` path only. The old one-case test becomes a three-case parametrized test. | `apps/cli_app.py:313-315`; `apps/test_cli_app.py:1399-1418` |

The H2 recording test keeps its assertion and now seeds a present `claude` file, because the existence
check runs before the reader is built.

## Mutations

| Pin | Mutation | Result |
| --- | --- | --- |
| N1 | Put `celestia install-check` back in the `CF607` sentence | `test_should_answer_cf607_naming_celestia_start_when_auth_runs_with_no_runner_and_no_claude`: FAILED, `celestia start` absent |
| N2 (any error → tool missing) | Map every `FactoryError` to `CF607` | Both `test_should_answer_cf999_naming_celestia_start_when_a_present_claude_does_not_answer` cases: FAILED, exit 3, expected 1 |
| N2 (timeout labelled tool missing) | Return `CF607` when the error text holds "did not answer" | `[…][timeout]`: FAILED, exit 3, expected 1; `[…][bad-json]` stayed green |
| N2 (existence decides) | `is_file()` on the absent binary is what makes `CF607`; removing the file from the H1 case is the Given, and the branch is exercised by both H1 and the N2 cases | green before the mutations, red under both N2 mutations above |
| N3 | Answer with `auth_before_runner(LoginState.NONE)` under `CF601`, asserting "not logged in" | All three `test_should_refuse_cf601_naming_celestia_start_when_login_runs_with_no_runner` cases: FAILED |
| H2 (re-proved) | Swap `ClaudeAuthProcessApi(home.claude_config, home.claude_tools)` | `test_should_read_the_factory_claude_tools_and_config_folder_when_auth_runs_with_no_runner`: FAILED, recorded paths reversed |

Every mutation was reverted; the targeted suite then passed 75 tests.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1134 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5909 passed in 355.59s` (was 5,905; +4: two N2 cases and two added N3 cases) |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

## Not fixed

- A second `celestia start` during an install can remove the live staging folder. Deferred by the
  triage: installer concurrency lives in `control`'s install API and needs its own Story with a lock.
- `install-check` judges the pinned Claude by `--version` only, so a pin that answers the version but
  fails `auth status` passes. Deferred: pre-existing depth of `install-check`; `start`'s own smoke test
  is the check that catches it, which is why N1 names `start`.

`AGENTS.md` was not staged; the commit holds `cli_app.py` and `test_cli_app.py` only. No error code was
added and no design file was edited. The UAT cases remain `NOT RUN`; the VM run is the leader's phase.
