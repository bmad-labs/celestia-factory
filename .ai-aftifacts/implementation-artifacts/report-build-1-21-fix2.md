# Build fix report: Story 1.21 review round 2 (R2-1–R2-6)

Branch `feat/1-21-login-clipboard`, base `a304de72`. Fixed builder rows R2-1–R2-6 from
`triage-1-21-r2.md`. Did not edit `tests/uat/`, `designs/`, planning docs, spec or other worktrees.
No VM, UAT, merge or push.

## Rows fixed

| Row | Fix | Tests |
| --- | --- | --- |
| R2-1 | Use distinct baseline marker `baseline-secret-BASE` in use-case and CLI verified/rejected/not-a-code/ended tests. Assert baseline and secret absent from `caplog.text`, stdout, stderr, reports, opens, child input and exception strings. Add unreadable-then-readable baseline row in use case and a CLI unreadable-baseline test. | `test_should_keep_the_secret_and_baseline_out_of_reports_errors_and_logs_when_the_helper_finishes` (5 ids), `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_retry_an_unreadable_baseline_and_keep_the_secret_out_of_output_and_logs`, `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code`, `test_should_print_not_a_code_and_keep_the_secret_out_of_output_and_logs`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end` |
| R2-2 | Assert authorize URL absent from `caplog.text` in use-case redaction tests and CLI caplog tests for `open_browser=false`, open failure, `--json` success/rejected/ended and mid-wait CF601. Assert URL absent from use-case reports and exception/presenter strings; CLI JSON output still excludes URL; default `open_browser=false` keeps the URL only in the allowed `Sign in at` line. | Use-case parametrized redaction test, `test_should_print_the_sign_in_url_and_open_nothing_when_open_browser_is_false`, `test_should_print_the_sign_in_url_and_wait_when_open_fails`, `test_should_print_only_the_response_object_when_login_clipboard_runs_with_json`, `test_should_print_only_one_json_object_with_no_progress_when_a_code_rejection_uses_json`, `test_should_print_only_one_json_object_with_no_progress_when_the_login_ends_with_json` |
| R2-3 | Replace standalone whitespace shape rows with internal-token rows `co\u00a0de`, `co\u2028de`, `co\x85de`, `co\u3000de`; keep ASCII blank row. | `test_should_answer_whether_the_value_has_login_code_shape_when_checked` (29 rows) |
| R2-4 | Add non-code baseline returning later test: `old prose baseline`, `new prose`, `old prose baseline`, `new-code`; assert reports `[WAITING, NOT_A_CODE]` and only `new-code` sent. | `test_should_report_not_a_code_and_ignore_a_non_code_baseline_when_it_returns_later` |
| R2-5 | Add CLI mid-wait CF601 tests: start pending then 5th-tick status raises CF601 with stopped/slow guidance. Assert exit 1, exact `celestia start` / `celestia auth` guidance, no further reads/sends, no URL/secret leak in default and JSON output, no queued runner answer left. | `test_should_exit_one_and_stop_the_wait_when_the_runner_is_lost_on_the_fifth_tick[runner-stopped]`, `[runner-slow]`, `test_should_not_leak_the_url_or_secret_in_json_when_the_runner_is_lost_on_the_fifth_tick` |
| R2-6 | `MacosClipboardApi` `Run` type now `CompletedProcess[bytes]`. `run_fakes.Answer` accepts `bytes | str`; `FakeRun.__call__` returns `CompletedProcess[bytes] | CompletedProcess[str]`. | Existing bytes clipboard tests and text fake-run callers pass unchanged |

## Changed files (5 code/test files + this report)

- `runtime/celestia/apps/test_cli_app.py` — R2-1, R2-2, R2-5; `_ScriptedRunner` raises scripted exceptions.
- `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py` — R2-1, R2-2, R2-4.
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py` — R2-6 `Run` bytes annotation.
- `runtime/celestia/shared/api/impl/run_fakes.py` — R2-6 bytes-compatible annotations.
- `runtime/celestia/shared/domain/rules/test_login_code_shape.py` — R2-3 internal-token rows.

## Gates (final tree, AGENTS section 9 order, from worktree `1-21`)

| Command | Result |
| --- | --- |
| `ruff format --check` | exit 0, `1197 files already formatted` |
| `ruff check` | exit 0, `All checks passed!` |
| `pytest -q` | exit 0, `7746 passed in 557.48s (0:09:17)` |
| `node --test "installer/**/test_*.mjs"` | exit 0, `tests 37, pass 37, fail 0` |

Net new pytest cases: 7 (`7739` -> `7746`): use case +2 (unreadable-baseline redaction row, non-code baseline returning later), CLI +4 (unreadable-baseline redaction, 2 mid-wait CF601 guidance rows, JSON mid-wait CF601), shape table +1 (`co\u3000de`).

## Mutation check (scratch copy under temp, worktree untouched)

| Row | Mutant | Result |
| --- | --- | --- |
| R2-1 | Log final baseline in `WaitForLoginCodeUseCase.execute` | use-case redaction `5 failed` |
| R2-2 | Log authorize URL in `WaitForLoginCodeUseCase.execute` | use-case redaction `5 failed`, CLI caplog selection `11 failed, 2 passed` |
| R2-2 | Log authorize URL in `cli_app._login_clipboard.open_authorize_url` | CLI caplog selection `12 failed, 2 passed` |
| R2-3 | Replace `char.isspace()` with ASCII-only whitespace set | shape table `3 failed, 23 passed` (`nbsp-in-token`, `line-separator-in-token`, `ideographic-space-in-token`) |
| R2-4 | Delete `or value == baseline` | new non-code baseline test `1 failed` |

No blockers. No deviation from the triage rows.
