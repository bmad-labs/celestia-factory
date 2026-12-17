# Build fix report: Story 1.21 review round 1 (R1–R11)

Branch `feat/1-21-login-clipboard`, base `56322244`. Fixed all builder rows R1–R11 from
`triage-1-21-r1.md`. Did not edit `tests/uat/`, `designs/`, planning docs, spec or other worktrees.
No VM, UAT, merge or push.

## Rows fixed

| Row | Fix | Tests |
| --- | --- | --- |
| R1 | `open_url` returns `bool` (False on `OSError` or nonzero exit). `_login_clipboard` prints `Sign in at <url>` to stdout before `WAITING` when `open_browser=false` or open fails; `--json` suppresses it. Plain `login` still opens once and prints summary. | `test_should_open_the_url_with_the_macos_open_command`, `test_should_answer_false_and_not_fail_the_command_when_the_browser_cannot_open`, `test_should_answer_false_when_open_exits_nonzero`, `test_should_print_the_sign_in_url_and_open_nothing_when_open_browser_is_false`, `test_should_print_the_sign_in_url_and_wait_when_open_fails`, `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_open_the_url_once_and_print_it_when_plain_login_runs_with_open_browser` |
| R2 | Baseline and its trimmed code-shaped form stay in a permanent skip; baseline never prints `NOT_A_CODE`. New code still sends. | `test_should_never_send_the_baseline_code_again_when_the_clipboard_changes_away_and_back`, `test_should_never_send_a_whitespace_variant_of_the_baseline_code_when_the_clipboard_changes` |
| R3 | `ClipboardApi.read` returns `""` empty and `None` unreadable. `MacosClipboardApi` returns `""` on empty success and `None` on failure/timeout/nonzero. Use case retries unreadable baseline with one poll sleep per retry; every 5th retry checks `control.login status` before the retry read and before URL open/report. Empty baseline lets the next code send. | `test_should_return_empty_text_when_pbpaste_answers_empty`, `test_should_return_none_when_the_clipboard_is_unreadable`, `test_should_retry_an_unreadable_baseline_and_ignore_the_first_readable_value_as_baseline`, `test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends`, `test_should_send_the_first_new_code_when_the_baseline_is_empty` |
| R4 | `_runner_unavailable` shared by `_auth_command` and `_login_clipboard`. `_login_clipboard` maps `FactoryError` `RUNNER_UNAVAILABLE`: missing runner prints `celestia start` guidance; slow runner appends `celestia auth` suffix. Exit 1, zero reads. | `test_should_exit_one_with_cf601_and_read_no_clipboard_when_login_clipboard_runs_with_no_runner`, `test_should_exit_one_with_cf601_auth_guidance_and_read_no_clipboard_when_the_clipboard_runner_is_slow` |
| R5 | Strict UTF-8 decode in `MacosClipboardApi`; invalid bytes return `None`, never sent. | `test_should_return_none_when_the_clipboard_is_unreadable[invalid-utf8]`, `test_should_return_the_clipboard_text_unchanged_when_pbpaste_answers` |
| R6 | Shape rule rejects U+FFFD and Unicode `Cc`, `Cf`, `Cs`; table adds non-ASCII valid code, NBSP, U+2028, C1, zero-width, BOM, bidi override, lone surrogate, replacement char. | `test_should_answer_whether_the_value_has_login_code_shape_when_checked` (25 rows) |
| R7 | Use `clipboard if clipboard is not None else MacosClipboardApi()`. Added default CLI clipboard test, default `run is subprocess.run` test, falsey fake test, and `--cancel` untouched/no-build assertion. | `test_should_read_the_clipboard_through_the_default_macos_api_when_no_clipboard_is_passed`, `test_should_default_to_subprocess_run_when_no_run_is_passed`, `test_should_use_a_falsey_injected_clipboard_when_one_is_passed`, `test_should_leave_plain_code_and_cancel_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` |
| R8 | Removed dead `monotonic` parameter from `WaitForLoginCodeUseCase.__init__` and test helpers. Injected `sleep` stays. | All use-case cadence tests unchanged/green |
| R9 | Shared event list in fake clipboard/opener/report asserts baseline read precedes `open(url)` and `WAITING` report. | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_retry_an_unreadable_baseline_and_ignore_the_first_readable_value_as_baseline` |
| R10 | Parametrized caplog tests cover verified, not-a-code, ended and non-CF612 error; CLI caplog tests cover verified, not-a-code, ended, rejection and non-CF612 error. Secret absent from `caplog.text`, reports, exception strings, stdout, stderr. | `test_should_keep_the_secret_out_of_reports_errors_and_logs_when_the_helper_finishes` (4 ids), `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_print_not_a_code_and_keep_the_secret_out_of_output_and_logs`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end`, `test_should_exit_one_and_keep_the_secret_out_of_output_and_logs_when_the_code_call_errors`, `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code` |
| R11 | `--cancel` added to untouched test with zero reads and no default clipboard build. Added `--json` rejected and ended tests: one JSON object on stdout, no progress lines, no URL. | `test_should_leave_plain_code_and_cancel_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used`, `test_should_print_only_one_json_object_with_no_progress_when_a_code_rejection_uses_json`, `test_should_print_only_one_json_object_with_no_progress_when_the_login_ends_with_json` |

## Changed files (11 code/test files + this report)

- `runtime/celestia/apps/cli_app.py` — URL fallback print, CF601 mapping shared helper, `is not None` clipboard.
- `runtime/celestia/apps/test_cli_app.py` — changed/added CLI tests for R1, R4, R7, R10, R11.
- `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py` — permanent baseline skip, unreadable baseline retry, remove `monotonic`.
- `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py` — R2, R3, R8, R9, R10 tests.
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py` — strict UTF-8 decode, empty `""`.
- `runtime/celestia/shared/api/impl/test_macos_clipboard_api.py` — empty/unreadable split, invalid UTF-8, default run test.
- `runtime/celestia/shared/domain/apis/clipboard_api.py` — doc: empty `""`, unreadable `None`.
- `runtime/celestia/shared/domain/rules/login_code_shape.py` — reject U+FFFD, `Cf`, `Cs`.
- `runtime/celestia/shared/domain/rules/test_login_code_shape.py` — 9 new table rows.
- `runtime/celestia/shared/transports/cli/login_command.py` — `open_url -> bool`.
- `runtime/celestia/shared/transports/cli/test_login_command.py` — bool results and nonzero exit tests.

## Gates (final tree, AGENTS section 9 order, from worktree `1-21`)

| Command | Result |
| --- | --- |
| `ruff format --check` | exit 0, `1197 files already formatted` |
| `ruff check` | exit 0, `All checks passed!` |
| `pytest` | exit 0, `7739 passed in 654.51s (0:10:54)` |
| `node --test "installer/**/test_*.mjs"` | exit 0, `tests 37, pass 37, fail 0` |

Net new pytest cases: 31 (`7708` -> `7739`): CLI +10, use case +9, clipboard API +2, shape table
+9, login command +1.

## Mutation check (temp copy, tree untouched; 9 of 9 failed their targeted tests)

| Mutant | Result |
| --- | --- |
| R10: log the code in `_send_code` | 5 failed, 2 passed, 93 deselected |
| R1: drop `Sign in at` fallback print | 3 failed, 1 passed, 92 deselected |
| R2: drop permanent `baseline_code` skip | 1 failed |
| R4: drop CF601 mapping in `_login_clipboard` | 2 failed |
| R5: decode UTF-8 with `errors="replace"` | 1 failed, 3 passed |
| R6: allow Unicode `Cf` | 1 failed |
| R7: use `clipboard or MacosClipboardApi()` | 1 failed |
| R1: `open_url` ignores nonzero exit | 1 failed |
| R3: drop 5th baseline-retry status check | 1 failed |

## Deviations and notes

- R8: no spec or design edit per brief. Spec `spec-1-21-login-clipboard.md` Code Map and
  Implementation Notes still name `monotonic` in the old constructor; verifier V4 owns spec text.
- R13 (clipboard byte cap) stays deferred per triage.
- Builder did not edit UAT cases (R12/V1–V3/V5 verifier-owned).
- No other deviation from triage or decisions #20/#21.
