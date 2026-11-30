# Build report — Story 8.5, the sign-in reads before the first start

**Branch**: `feat/8-5-auth-before-first-start`, from `main` at `f7dafd3`
**Commit**: `282953c` — `feat(auth): answer the sign-in before the first start`
**Status**: implementation gates pass; UAT is the leader's phase and is not run here.

## What changed, per file

| File | Lines | Change |
| --- | --- | --- |
| `runtime/celestia/modules/auth/usecases/read_auth_status_usecase.py` | 1–30 | **New.** `ReadAuthStatusUseCase(auth, pin, now)`: calls `ClaudeAuthApi.status(pin)` and maps it through `login_state`, returning `LoginPresenter`. Reads no login file, starts no child, returns no `url`. |
| `runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py` | 1–32 | **New.** Two tests: verified state, and `none` with `statuses == 1`, `starts == 0`, no `url`. |
| `runtime/celestia/shared/transports/cli/login_command.py` | 7, 12–16, 55–61 | `AUTH_LOGGED_IN`, `AUTH_START_FOR_URL`, and `auth_before_runner(state)`. The signed-out sentence names `celestia start`, holds no `http` and no `--code`. |
| `runtime/celestia/shared/transports/cli/test_login_command.py` | 4–13, 93–118 | Two tests for `auth_before_runner`; the signed-in one pins the literal sentence. |
| `runtime/celestia/apps/cli_app.py` | 21–22, 32, 41, 66, 284–297, 325–350, 379, 411 | `_auth_command` takes `auth` and, on `RUNNER_UNAVAILABLE`, calls the new `_auth_without_runner`; `_factory_home` split out of `_runner_for`; `main(auth=…)` added. No third-party import: `test_app_dependencies.py` stays green with `dependencies = []`. |
| `runtime/celestia/apps/test_cli_app.py` | 1232–1303 | Three tests, one per criterion 1–3. |
| `runtime/celestia/apps/test_module_map.py` | 1–36 | **New.** Criterion 4 guard: reads the design module map and asserts exactly one `auth` row, app cell `runner, CLI`, entry `auth.status`. |
| `tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md` | 1–77 | **New.** Criterion 1, GUI session. |
| `tests/uat/testcases/TC-8.5-02-cf612-names-the-start.md` | 1–76 | **New.** Criterion 2, SSH session. |
| `tests/uat/testcases/TC-8.5-03-both-paths-agree.md` | 1–86 | **New.** Criterion 3, GUI session. |
| `tests/uat/test-plan.md` | 513–515 | Three `TC-8.5-*` rows, status `NOT RUN`. |

## Tests

| Measure | Before | After |
| --- | --- | --- |
| pytest | 5,893 passed | 5,901 passed (+8) |
| node | 36 passed | 36 passed |

The 8 new tests: 3 in `test_cli_app.py`, 2 in `test_read_auth_status_usecase.py`, 2 in
`test_login_command.py`, 1 in `test_module_map.py`.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1134 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5901 passed in 352.36s` |
| `node --test "installer/**/test_*.mjs"` | `pass 36`, `fail 0` |

## Mutations, one per new test

Each mutation was applied to the source (or, for the design guard, the assertion), the test failed,
then the mutation was reverted. The reverted tree passes all targeted tests (16 passed).

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_answer_verified_when_claude_code_reports_a_login` | `login_state(status.logged_in, …)` → `login_state(False, …)` | FAILED: got `none`, expected `verified` |
| `test_should_answer_none_and_start_no_child_when_claude_code_reports_no_login` | `login_state(status.logged_in, …)` → `login_state(True, …)` | FAILED: got `verified`, expected `none` |
| `test_should_say_logged_in_when_the_cli_read_is_signed_in` | `AUTH_LOGGED_IN` text → `Claude Code is signed in.` | FAILED: literal sentence differs (the first run survived equality to the constant, so the test was strengthened to the literal) |
| `test_should_name_celestia_start_with_no_url_or_code_when_the_cli_read_is_signed_out` | `AUTH_START_FOR_URL` → `Run \`celestia login\`` | FAILED: `celestia start` absent |
| `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner` | success branch `state is VERIFIED` → `state is NONE` | FAILED: exit 3, expected 0 |
| `test_should_answer_cf612_naming_celestia_start_and_no_url_when_auth_runs_with_no_runner_and_no_sign_in` | failure message → `ErrorCode.LOGIN_REQUIRED.message` | FAILED: message holds `--code` and no `celestia start` |
| `test_should_answer_from_the_runner_and_read_no_status_locally_when_a_runner_runs` | fallback condition → always true | FAILED: local read ran, exit 3 |
| `test_should_list_auth_as_a_runner_and_cli_module_when_the_module_map_is_read` | expected app cell → `runner` | FAILED: design cell is `runner, CLI` |

## Criterion 4 — design citations

Criterion 4 holds without a new design edit. Two lines were verified:

- `designs/01-project-structure/README.md:141` — CLI process row: `` `auth` (`auth.status` only, when no
  runner answers) ``.
- `designs/01-project-structure/README.md:148` — module map: `` | `auth` | business | runner, CLI | … CLI
  entry `auth.status`, which reads `ClaudeAuthApi.status` and no `registry/login.json` ``.

The change was approved as contract clause C2 in `.ai-aftifacts/implementation-artifacts/report-correct-course-epic-8.md:49`
and `:67-77`, and `current-situation-epic-8.md:16` records "C1, C2 and E3=A approved and applied 2026-11-10".
No file under `designs/` was edited.

## Deviations

1. `tests/uat/test-plan.md` has no `TC-8.3-*` rows on `main` (Story 8.3 is unmerged), so the three 8.5
   rows sit after the `TC-8.2-*` rows at lines 513–515 rather than after `TC-8.3-*`.
2. The signed-in `login_command` test now asserts the literal sentence, not equality to the exported
   constant: the constant-equality form passed the mutation above.
3. The UAT cases use the guest's real product repo and Factory home with the installed `$CELESTIA` shim,
   as the spec's table requires, because the sign-in and `claude auth status` must be the real ones; run
   artifacts stay under `$RUN_DIR/evidence/`.

## Smell check on the diff

Fixed: none created by the diff. Accepted:

- Duplicated Code — the three CLI tests repeat the chdir/setup lines; they stay separate so each
  criterion reads alone.
- Speculative Generality — none: `auth_before_runner` has two callers (the CLI path and its tests).
- `_factory_home` is called twice on the fallback path (`_runner_for`, then `_auth_without_runner`); a
  home object passed down would remove it, but the plan names the split and the second call is cheap.

Pre-existing, not touched: `_auth_command` serves both `auth` and `login`; that shape predates 8.5.

## Not done here

- The VM UAT run, its three cases and the `## Verification` section belong to the leader's phase.
- The `CF999` message on the CLI path and the auth-status wait remain the deferred items the spec names.
