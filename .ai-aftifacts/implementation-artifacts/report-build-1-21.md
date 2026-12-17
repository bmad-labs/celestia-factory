# Build report: Story 1.21 — `celestia login --clipboard`

Branch `feat/1-21-login-clipboard`, base `fa90f02f`. Tasks T1–T4 from `plan-1-21.md`. No UAT case,
`tests/uat/test-plan.md`, design, schema, config key, RPC contract, VM or push change.

## Changed files (12 code/test files + this report)

Modified:
- `runtime/celestia/apps/cli_app.py` — `login --clipboard`, conflict `CF101`, `_login_clipboard`, `main(..., clipboard=...)`
- `runtime/celestia/apps/test_cli_app.py` — 12 CLI test cases for `--clipboard` and untouched plain/`--code` path
- `runtime/celestia/modules/auth/usecases/__init__.py` — `USE_CASES = [ReadAuthStatusUseCase, WaitForLoginCodeUseCase]`
- `runtime/celestia/shared/domain/constants/timings.py` — `CLIPBOARD_READ_TIMEOUT`, `LOGIN_CLIPBOARD_POLL`, `LOGIN_STATUS_POLL`
- `runtime/celestia/shared/domain/constants/test_timings.py` — three timing rows

Added:
- `runtime/celestia/shared/domain/rules/login_code_shape.py` + `test_login_code_shape.py`
- `runtime/celestia/shared/domain/apis/clipboard_api.py` (`ClipboardApi`)
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py` + `test_macos_clipboard_api.py` (`MacosClipboardApi`)
- `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py` + `test_wait_for_login_code_usecase.py`

## Gates (final tree, AGENTS section 9 order)

| Command | Result |
| --- | --- |
| `ruff format --check` | exit 0, `1197 files already formatted` |
| `ruff check` | exit 0, `All checks passed!` |
| `pytest` | exit 0, `7708 passed in 580.68s` |
| `node --test "installer/**/test_*.mjs"` | exit 0, `tests 37, pass 37, fail 0` |

New pytest cases: 58 (43 in the three new test files, 12 CLI, 3 timing rows).

## AC → test map

| AC | Tests |
| --- | --- |
| 1 start/read login, open URL once, `open_browser` applies, wait | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url`, `test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser`, `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` (`open_browser=false` → no open) |
| 2 Copy code reads new value once, trimmed code sent, `auth status` verifies, logged in | `test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies`, `test_should_send_the_code_once_when_the_same_clipboard_value_stays`, `test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code`, CLI `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` (`auth.child.written`, `auth.statuses == 2`) |
| 3 not code-shaped: send nothing, keep waiting, say so | `test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped`, `test_should_report_not_a_code_once_for_each_new_non_code_value_when_the_value_changes`, `test_should_ignore_a_code_shaped_baseline_and_report_nothing_when_the_login_waits`, `test_should_ignore_a_non_code_baseline_and_report_nothing_when_the_login_waits`, shape table (`test_should_answer_whether_the_value_has_login_code_shape_when_checked`, 16 rows) |
| 4 rejected code `CF612`: stop, say run again | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`, CLI `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code` (stdout exact two lines, exit 3, code hidden) |
| 5 login ends `none`/`verified`: stop | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`, `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login` (`none`, `expired`), `test_should_stop_with_login_ended_when_the_code_call_answers_none`, CLI `test_should_exit_zero_and_read_no_clipboard_when_login_clipboard_runs_already_logged_in`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end` |
| 6 no code/value in stdout/stderr/exit/logs/records; only four outcomes; Agent gets `CF201` | `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`, `test_should_refuse_role_and_read_no_clipboard_when_start_returns_cf201`, `test_should_refuse_role_and_stop_when_the_status_poll_returns_cf201`, CLI `test_should_exit_three_with_role_refusal_and_read_no_clipboard_when_a_factory_agent_calls_login`, `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code`, `test_should_print_only_the_response_object_when_login_clipboard_runs_with_json`, `test_should_keep_the_clipboard_value_out_of_logs_and_captured_output_when_read`, `test_should_use_the_five_plain_sentences_when_the_helper_reports`, existing `test_should_refuse_cf201_when_an_agent_calls_the_login` |
| 7 `--clipboard` unused works without clipboard/file | CLI `test_should_leave_plain_and_code_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` (plain and `--code`, reads 0, `login.json` gone), existing 1.19 CLI tests unchanged/green |

Other new tests: `test_should_propagate_cf601_and_read_no_clipboard_when_the_runner_does_not_answer`, `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login`, `test_should_raise_the_runner_error_and_stop_when_the_code_call_is_refused_for_another_cause`, `test_should_exit_one_with_cf601_and_read_no_clipboard_when_login_clipboard_runs_with_no_runner`, `test_should_refuse_cf101_before_any_clipboard_read_when_clipboard_is_combined_with_code_or_cancel` (2 ids), `test_should_name_the_clipboard_flag_in_the_login_help`, `test_should_run_pbpaste_with_a_two_second_timeout_when_the_clipboard_is_read`, `test_should_return_the_clipboard_text_unchanged_when_pbpaste_answers`, `test_should_return_none_when_the_clipboard_is_empty_or_unreadable` (4 ids).

## Red-first mutations (`plan-1-21.md` §6, all reverted)

| Mutant | Test that failed |
| --- | --- |
| 1 drop baseline ignore (`last_seen = None`) | `..._ignore_a_code_shaped_baseline_...` (sent `old-code`) |
| 2a drop `last_seen` compare | `..._report_not_a_code_once_...` (printed twice) |
| 2b drop `sent` check | `..._trims_to_an_already_sent_code` (second code call) |
| 3 open URL every tick | `..._open_the_url_once_...` (6 opens) |
| 4 ignore `open_browser=false` | CLI `..._login_clipboard_reads_a_new_code` (`opens == [URL]`) |
| 5 return runner rejection message | 3 tests: use-case rejection, secret-absence, CLI rejection (exact sentence wrong) |
| 6a status after clipboard read on 5th tick | `..._status_poll_ends_the_login` (`reads 6 != 5`) |
| 6b stop only on `expired`, not `none` | `..._status_poll_ends_the_login[none]` (ran on to an unscripted call) |
| 7 drop shape rule and trim | not-code and trimmed-code tests |
| 8a `<= 513` | shape table `[513-chars]` |
| 8b accept whitespace/control | shape table 8 rows (space/newline/tab/NUL/ESC/DEL/prose/non-code) |
| 9a drop `timeout=2.0` | `..._two_second_timeout_...` |
| 9b return empty/nonzero output | clipboard `[empty]`, `[nonzero]` |
| 10 read clipboard before `start` | start `verified` and `CF201` tests (`reads 1 != 0`) |

## Smell check (AGENTS §10, on own diff)

Fixed: Duplicated Code in `WaitForLoginCodeUseCase` (`_outcome` now maps `verified`/non-`pending` for status and code responses).
Accepted:
- Long Parameter List at `WaitForLoginCodeUseCase.__init__` — six parameters fixed by approved plan signature.
- Speculative Generality / unused `monotonic` parameter at `WaitForLoginCodeUseCase.__init__` — approved constructor requires it for the injected fake clock; the loop has no local timeout because runner `login_timeout_min` is the only bound.
- Primitive Obsession — `action`/`state` strings follow the existing `control.login` contract; no new type.
No other guide word found a defect in the diff.

## Deviations / notes

- Plan §2 lists UAT cases and `tests/uat/test-plan.md`; builder brief and plan §3 exclude them (verifier T5 owns). Not touched.
- Plan §3 says builder makes no commit; the builder brief instructs a commit after all four gates pass. Committed on `feat/1-21-login-clipboard` only, no push/merge.
- No VM, no UAT, no design/schema/config/RPC file changes. `TC-1.21-04` stays User-owned and BLOCKED.
