# Verification-gap review — Story 8.5, round 1

- Lens: Verification Gap Finder. Model `deepseek-v4.1-flash`, effort `medium`.
- Target: `git diff f7dafd3..282953c` on `feat/8-5-auth-before-first-start` (commit `282953c`).
- Method: mutation runs in `/tmp/verify-gap-8-5/repo` (host tree copied, never the repo tree). Each mutation changed one place, ran
  `pytest runtime/celestia/apps/test_cli_app.py runtime/celestia/apps/test_module_map.py runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py runtime/celestia/shared/transports/cli/test_login_command.py`,
  then restored the file. Baseline: 67 passed.
- Normal path: `pytest runtime/celestia/apps runtime/celestia/modules/auth runtime/celestia/shared/transports/cli` → 308 passed, so the new tests run in the gate.

## Criterion results

| Criterion | Question asked | Mutation | Result |
| --- | --- | --- | --- |
| 1: no runner, signed in → exit 0, state local, never `CF601` | Is absence of `CF601` pinned, or only presence of `CF000`? | Delete the `RUNNER_UNAVAILABLE` fallback in `_auth_command`, so `CF601` returns. | RED: `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner`, `test_should_answer_cf612_…`. Pinned: `CF601` is `Status.FAILED` (`error_codes.py:164`, exit 1), the test asserts exit 0 and `CF000`. Also pinned: `auth.statuses == 1` at `test_cli_app.py:1249` proves the local read happened. |
| 2: no runner, no sign-in → `CF612`, names `celestia start`, no URL, no `--code` | Does a test assert exit code, and that `registry/login.json` was not read? | Make the local path read `registry/login.json` and use its `url` as an `EXPIRED` state (`cli_app.py:335`). | GREEN (67 passed). Exit code 3, `CF612`, message text and no-write are pinned (`test_cli_app.py:1271-1279`); the **read** is not. Gap 3. |
| 3: runner running → answer from `control.auth`, no local read | Counter or prose? | Call `_auth_without_runner` before `call_runner` on a running runner. | RED: `test_should_answer_from_the_runner_and_read_no_status_locally_when_a_runner_runs`, whose `local_auth.statuses == 0` (`test_cli_app.py:1300`) is the counter. Verified. |
| 4: design file | Real file? Fails if row goes runner-only? | Change `designs/01-project-structure/README.md` auth row to `runner`. | RED: `test_should_list_auth_as_a_runner_and_cli_module_when_the_module_map_is_read`. Reads the real repo file through `parents[3]` (`test_module_map.py:7-11`). Verified. |

## Gaps

| # | Gap | Evidence | Mutation that stays green | Fix |
| --- | --- | --- | --- | --- |
| 1 | The real reader is never built by a test, so the production wiring is unprotected. | `runtime/celestia/apps/cli_app.py:334` `reader = auth or ClaudeAuthProcessApi(home.claude_tools, home.claude_config)`; every new test injects `FakeAuth` (`test_cli_app.py:1236, 1263, 1291`). `ClaudeAuthProcessApi` is covered only in `shared/api/impl/test_claude_auth_api.py:40`, which constructs its own pair. | Swap the two constructor arguments at `cli_app.py:334` → 67 passed. Product would run `claude auth status` from the config folder and answer `CF999` on every pre-start `auth`; suite fully green. | Add one test to `test_cli_app.py` that calls `main(["auth", "--json"])` with `auth=None` and monkeypatches `cli_app.ClaudeAuthProcessApi` with a fake that records `(tools, config)`; assert it got `HOME.claude_tools`/`HOME.claude_config` and that `status` was called once. |
| 2 | `FakeAuth` cannot report a failure, so the reader's `CF999` path is unpinned. | `runtime/celestia/modules/auth/usecases/fakes.py:43-45` returns `AuthStatus(self.logged_in, …)` and never raises; `ClaudeAuthApi.status` documents `FactoryError CF999` on failure (`shared/domain/apis/claude_auth_api.py:52-55`). No test in the changed files raises from a reader. | Catch `FactoryError` in `_auth_without_runner` and answer `CF612` (`cli_app.py:335`) → 67 passed. A missing/broken pinned binary would tell the User "not logged in, run `celestia start`" instead of `CF999`. | Give `FakeAuth` a `fails: bool` (or `error`) that raises `FactoryError(CF999)`; add one test asserting `celestia auth --json` with no runner and a failing reader answers `CF999` with exit 1. |
| 3 | "Reads no `registry/login.json`" is asserted only as "wrote nothing". | `runtime/celestia/apps/cli_app.py:335`; docstring claim at `modules/auth/usecases/read_auth_status_usecase.py:8-12`. Test checks `login_file.read_bytes() == stale` (`test_cli_app.py:1277`), which pins no write. `assert "url" not in printed` (`test_cli_app.py:1276`) is vacuous: `Response.to_dict` omits `data` unless OK (`utils/response.py:44`), so it cannot fail. | Read the stale file and set state `EXPIRED` with its `url` → 67 passed. | Inject a fake/counting registry read for the login file into the local path (or monkeypatch `Path.read_bytes`/`read_text` to raise) and assert it is never touched; drop or move the `url not in printed` line where `data` exists. |
| 4 | The pin argument is not observable through `FakeAuth`, so pin plumbing is unpinned. | `runtime/celestia/modules/auth/usecases/read_auth_status_usecase.py:29` `status = self._auth.status(self._pin)`; `FakeAuth.status` (`fakes.py:43`) ignores `pin`. Test passes `PIN` (`test_read_auth_status_usecase.py`) but nothing checks it. | Change line 29 to `self._auth.status("9.9.9")` → 67 passed. A wrong pin finds no binary and answers `CF999`. | Record pins in `FakeAuth` (`self.pins.append(pin)`) and assert `auth.pins == [PIN]` in `test_read_auth_status_usecase.py`, plus the config-derived pin once in `test_cli_app.py`. |

## Other findings

- `test_cli_app.py:1276` `assert "url" not in printed` cannot fail for the response shape it inspects; the real protection is the exit code and code assertion. Listed under gap 3.
- `test_module_map.py:7-11` resolves the design path with `parents[3]`, i.e. a source checkout. It is correct for this repo's gate; it would fail, not skip, in a tree without `.ai-aftifacts`, which is the intended contract for a design-row test.
