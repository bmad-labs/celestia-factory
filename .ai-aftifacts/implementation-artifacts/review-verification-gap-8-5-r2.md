# Verification-gap review — Story 8.5, round 2

- Lens: Verification Gap Finder. Fresh session.
- Target: `git diff f7dafd3..4b81f62` on `feat/8-5-auth-before-first-start` (fix commit `4b81f62`).
- Inputs: `review-verification-gap-8-5-r1.md`, `triage-8-5-r1.md`, `report-build-8-5-r2.md`.
- Tree: `git archive 4b81f62`, so the results are the commit, not the working tree. The working tree moved
  during this round (a newer uncommitted auth fix in `cli_app.py` and `test_cli_app.py`); gap 1 below is
  read against `4b81f62` and was not re-checked against that newer edit.
- Method: mutations in `/tmp/verify-gap-8-5-r2/repo` (host tree exported, never the repo tree). Each
  mutation changed one place, then a test list ran, then the file was restored.
  - Targeted: `pytest runtime/celestia/apps/test_cli_app.py runtime/celestia/apps/test_module_map.py
    runtime/celestia/modules/auth runtime/celestia/shared/transports/cli` → 199 passed.
  - Normal path: `pytest runtime/celestia/apps runtime/celestia/modules/auth runtime/celestia/shared/transports/cli`
    → 312 passed, so the new tests run in the gate.
  - Full suite with the one green mutation: 5905 passed.

## Round-1 ids, pinned or not

| id | Mutation (behaviour removed) | Result |
| --- | --- | --- |
| H1 | Delete the `try/except FactoryError` in `_auth_without_runner` (`cli_app.py:338-345`) | RED: `test_should_answer_cf607_naming_install_check_when_auth_runs_with_no_runner_and_no_claude` |
| H1 | `FakeAuth.status` no longer raises `self.error` (`fakes.py:49-51`) | RED: same test (answers exit 0, expected 3) |
| H2 | Swap the reader arguments, `ClaudeAuthProcessApi(home.claude_config, home.claude_tools)` (`cli_app.py:337`) | RED: `test_should_read_the_factory_claude_tools_and_config_folder_when_auth_runs_with_no_runner` |
| M1 | Read `registry/login.json` and answer `EXPIRED` with its stale URL (`cli_app.py:346`) | RED: `test_should_answer_none_and_keep_the_stale_login_when_no_runner_reads_the_state` |
| M2 | Delete the `RUNNER_UNAVAILABLE` branch of `login` (`cli_app.py:313-315`) | RED: `test_should_refuse_cf612_naming_celestia_start_when_login_code_runs_with_no_runner` |
| M4 | Reader calls `self._auth.status("")` instead of the pin (`read_auth_status_usecase.py:29`) | RED: `test_should_answer_none_and_start_no_child_when_claude_code_reports_no_login` |

H1, H2, M1, M2 and M4 are pinned. Each red test fails for the stated reason: exit code, recorded path,
answered `data`, or the recorded pin.

## Gaps

1. **`runtime/celestia/apps/cli_app.py:339`** — the pin the CLI reads is unpinned: `ReadAuthStatusUseCase(reader, "9.9.9")` keeps the whole suite green (5905 passed), so a wrong pin ships as `CF607` on a machine whose sign-in reads fine. Fix: in `test_cli_app.py`'s local signed-in test, seed a product `factory.toml` with a non-default `claude_code_version` and assert `auth.pins == [<that pin>]`.
2. **`tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md:34`, `TC-8.5-02-cf612-names-the-start.md:33`, `TC-8.5-03-both-paths-agree.md:33`** — the precondition says `grep -c auth_before_runner … prints 1`; the file holds 3 matching lines (import at `cli_app.py:66`, calls at `:314` and `:346`), so all three cases stop before their Given. Fix: `grep -q 'def _auth_without_runner' "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py"` exits 0.

## The `CF607` branch and AC 1

AC 1 asks for exit 0 on a machine where the sign-in can be read. No test proves the new `CF607` branch
cannot swallow such an answer.

- The branch fires only on `except FactoryError` from the reader (`cli_app.py:338-345`), and the reader's
  answer-versus-raise split is pinned at its own boundary
  (`shared/api/impl/test_claude_auth_api.py:43,62` and the new `test_read_auth_status_usecase.py`).
- A signed-in reader that answers never reaches the branch: forcing the branch after a successful read
  turns `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner` red (checked).
- The one production cause of a spurious raise on a signed-in machine is the pin: a pin naming no
  installed binary makes `ClaudeAuthProcessApi.status` raise, and the branch then answers `CF607` "run
  `celestia install-check`" with exit 3. `test_should_answer_the_signed_in_state_and_exit_zero…` injects
  `FakeAuth`, which ignores the pin, so it passes under a bogus pin (gap 1). A signed-in machine is told
  its tool is missing, and nothing fails.

So: the branch's failure side is pinned; its "cannot swallow a readable answer" side is pinned only for a
reader that answers, not for the pin the CLI chooses. Gap 1 closes it.

## Other findings

- `runtime/celestia/apps/test_cli_app.py:1276` `assert "url" not in printed` cannot fail: `Response.to_dict`
  writes `data` only for `Status.OK` (`utils/response.py:44`), so no failure answer can carry a `url`.
  The real protection is M1's `response.data == {"state": "none"}`. Delete the line, or move it to a test
  of an OK response.
