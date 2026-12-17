# Verifier report: Story 1.21 — `celestia login --clipboard`

Verifier: verifier-1-21. Date: 2026-12-17. Worktree `verify-1-21`, branch `verify/1-21`, starting
commit `b1c1d820` (product `fa2473fb`, spec `b1c1d820`), product diff `fa90f02f..fa2473fb`.
Scope: T5 (four UAT cases and `tests/uat/test-plan.md` rows) and T6 (independent gates, mutation
checks, AC audit, spec verification record). No product code, design, schema, config or VM UAT run.
No product defect found; T7 VM UAT and the live User case remain.

## 1. Gates on the clean tree

Commands in AGENTS section 9 order, from the clean `verify-1-21` tree at `b1c1d820`:

| Command | Exit | Result |
| --- | --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | 0 | `1197 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | 0 | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | 0 | `7708 passed in 604.17s (0:10:04)` |
| `node --test "installer/**/test_*.mjs"` | 0 | `tests 37, pass 37, fail 0` |

The full pytest was rerun after the independent mutant work; the node run was repeated after pytest
finished and again gave `tests 37, pass 37, fail 0`.

## 2. Gate break in an exported copy

Exported with `git archive b1c1d820` under
`/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/opencode/verify-1-21-export` (never the
verify tree), then restored:

- `runtime/celestia/apps/cli_app.py` appended with `import math` and `x=  1`:
  `ruff format --check` exit 1, `1 file would be reformatted, 1196 files already formatted`;
  `ruff check` exit 1, `Found 2 errors` (`I001`, `F401`). Restored: format exit 0 (`1197 files already
  formatted`), lint exit 0 (`All checks passed!`).
- `installer/cli.mjs` appended with `syntax error here`: `node --test "installer/**/test_*.mjs"` exit 1,
  `fail 3`. Restored: exit 0, `tests 37, pass 37, fail 0`.
- Pytest gate exits 1 under every mutant below (targeted `pytest -q -rf` runs).

The scratch export was removed after the checks.

## 3. Independent mutants (`plan-1-21.md` §6)

Every mutant applied to the exported copy only, always restored from the saved bytes; the verify tree
never held a mutant. 16 of 16 caught, 0 survived. Test files:
`test_wait_for_login_code_usecase.py` (U), `test_cli_app.py -k 'clipboard or login_clipboard'` (C),
`test_login_code_shape.py` (S), `test_macos_clipboard_api.py` (M).

| # | Mutant (file) | Plan | Suite | Failed | Named failures |
| --- | --- | --- | --- | --- | --- |
| 1 | baseline ignore dropped (`last_seen = None`; use case) | 6.1 | U | 13 | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `...send_the_trimmed_new_code_once...`, `...send_the_code_once_when_the_same_clipboard_value_stays`, `...send_the_code_once_when_a_new_value_trims_to_an_already_sent_code`, `...report_not_a_code_once_and_keep_waiting...`, `...report_not_a_code_once_for_each_new_non_code_value...`, `...ignore_a_code_shaped_baseline...`, `...ignore_a_non_code_baseline...`, `...status_poll_ends_the_login[none]`, `[expired]`, `...code_call_answers_none`, `...raise_code_rejected...`, `...status_poll_returns_cf201` |
| 2a | `last_seen` dedupe dropped (use case) | 6.2 | U | 2 | `test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped`, `test_should_ignore_a_code_shaped_baseline_and_report_nothing_when_the_login_waits` |
| 2b | `sent` dedupe dropped (use case) | 6.2 | U | 1 | `test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code` |
| 3 | opener called every tick (use case) | 6.3 | U | 5 | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `...send_the_trimmed_new_code_once...`, `...status_poll_ends_the_login[none]`, `[expired]`, `...raise_code_rejected...` |
| 4 | `open_browser=false` ignored (`open_authorize_url=open_url`; CLI) | 6.4 | C | 1 | `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` |
| 6a | status poll after clipboard read (use case) | 6.6 | U | 6 | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `...same_clipboard_value_stays`, `...trims_to_an_already_sent_code`, `...status_poll_ends_the_login[none]`, `[expired]`, `...status_poll_returns_cf201` |
| 6b | stop only on `expired`, not `none` (use case) | 6.6 | U | 3 | `test_should_ignore_a_non_code_baseline_and_report_nothing_when_the_login_waits`, `...status_poll_ends_the_login[none]`, `...code_call_answers_none` |
| 7 | shape rule and trim dropped (`code = value`; use case) | 6.7 | U | 4 | `...send_the_trimmed_new_code_once...`, `...trims_to_an_already_sent_code`, `...report_not_a_code_once_and_keep_waiting...`, `...report_not_a_code_once_for_each_new_non_code_value...` |
| 8a | 512 bound off-by-one (`<= 513`; shape) | 6.8 | S | 1 | `test_should_answer_whether_the_value_has_login_code_shape_when_checked[513-chars]` |
| 8b | whitespace/control accepted (`return True`; shape) | 6.8 | S | 8 | `...when_checked[internal-space]`, `[internal-newline]`, `[internal-tab]`, `[nul]`, `[escape]`, `[del]`, `[prose]`, `[non-code-text]` |
| 9a | `pbpaste` timeout dropped (clipboard impl) | 6.9 | M | 1 | `test_should_run_pbpaste_with_a_two_second_timeout_when_the_clipboard_is_read` |
| 9b | empty/nonzero returned (`return completed.stdout`; impl) | 6.9 | M | 2 | `test_should_return_none_when_the_clipboard_is_empty_or_unreadable[empty]`, `[nonzero]` |
| 9c | `OSError`/timeout catch dropped (impl) | 6.9 | M | 2 | `test_should_return_none_when_the_clipboard_is_empty_or_unreadable[missing]`, `[timeout]` |
| 10 | clipboard read before `start` and removed from pending branch (use case) | 6.10 | U | 3 | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`, `test_should_refuse_role_and_read_no_clipboard_when_start_returns_cf201`, `test_should_propagate_cf601_and_read_no_clipboard_when_the_runner_does_not_answer` |
| 11 | rejection echoes runner message (`response.message`; use case) | 6.5 | U | 2 | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`, `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected` |
| 12 | code printed in a report (`self._report(f"code={code}")`; use case) | 6.5 | U | 7 | `...send_the_trimmed_new_code_once...`, `...report_not_a_code_once_and_keep_waiting...`, `...report_not_a_code_once_for_each_new_non_code_value...`, `...ignore_a_code_shaped_baseline...`, `...code_call_answers_none`, `...raise_code_rejected...`, `...keep_the_code_out_of_reports_errors_and_logs...` |

Counts: 16 mutants, 16 caught, 0 survived. Tested against the exported product at `fa2473fb`.

## 4. AC audit and diff check

Diff `fa90f02f..fa2473fb` touches 12 code/test files plus the builder report:
`cli_app.py` (`--clipboard` parser/help, `CF101` conflict before `_runner_for`, `_login_clipboard`,
`main(..., clipboard=None)`), `test_cli_app.py`, auth use-case `__init__.py` export,
`wait_for_login_code_usecase.py` + test, `login_code_shape.py` + test, `clipboard_api.py`,
`macos_clipboard_api.py` + test, `timings.py`, `test_timings.py`. No change to `auth_controller.py`,
`auth_module.py`, `runner_app.py`, `RunnerApi`, `login_command.py`, config schema/`factory.toml`,
`designs/` or `tests/uat/`. Domain rule imports only `unicodedata`; the use case and clipboard
implementation import no `logging`. Sentences match the five approved strings exactly. `login_code_shape`
checks 1–512 after `strip()`, no whitespace and no control/`Cc` character; `MacosClipboardApi` runs
`pbpaste` with 2 s timeout and returns `None` on empty/nonzero/`OSError`/`SubprocessError`. The design
rules and `plan-1-21.md` §1 match the code.

| AC | Named unit/CLI tests inspected | UAT cases |
| --- | --- | --- |
| 1 start/read login, open URL once, `open_browser` applies, waits | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url`, CLI `test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser`, `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` (`opens == []`) | `TC-1.21-01`, `TC-1.21-04` |
| 2 Copy code: new value once, trimmed code sent, `auth status` verifies, logged in | `test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies`, `...same_clipboard_value_stays`, `...trims_to_an_already_sent_code`, CLI `...reads_a_new_code` (`child.written`, `statuses == 2`) | `TC-1.21-01`, `TC-1.21-04` |
| 3 not code-shaped: sends nothing, waits, says so | `test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped`, `...for_each_new_non_code_value...`, baseline tests, shape table 16 rows | `TC-1.21-02` |
| 4 rejected code `CF612`: stops, says run again | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`, CLI `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code` | `TC-1.21-03` |
| 5 login ends (`none` or `verified`): stops | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`, `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login[none/expired]`, `...code_call_answers_none`, CLI already-logged-in + ended tests | `TC-1.21-01`, `TC-1.21-02` |
| 6 no code/clipboard in outputs/logs/records; four outcomes; Agent `CF201` | `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`, `test_should_refuse_role_and_read_no_clipboard_when_start_returns_cf201`, `...status_poll_returns_cf201`, `test_should_use_the_five_plain_sentences_when_the_helper_reports`, CLI rejection/json/`CF101`/Agent/no-runner/secret tests, existing `test_should_refuse_cf201_when_an_agent_calls_the_login` | `TC-1.21-01`..`04` |
| 7 `--clipboard` unused or VM: `--code` works without clipboard/file | `test_should_leave_plain_and_code_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` (plain + `--code`, `reads == 0`), existing 1.19 login tests | `TC-1.21-03` Part C |

No gap found against AC 1–7. Observations, not defects: `WaitForLoginCodeUseCase.__init__` accepts the
approved `monotonic` parameter but the loop has no local timeout and never uses it (spec §Implementation
notes records this; plan §1 fixes the runner's `login_timeout_min` as the only bound); six-parameter
constructor and string `action`/`state` values are plan-fixed / existing contract. No product edit made.

## 5. UAT cases and test-plan (T5)

Written under `tests/uat/testcases/`:

- `TC-1.21-01-click-once-login.md` — Critical, VM runnable, NOT RUN: baseline `old-code` ignored, one
  new `"  example-code-21\n"` sent once trimmed through `control.login code`, `open_browser = true`
  opens once through stand-in `open`, exact two-sentence stdout `Waiting for you to click Copy code…` /
  `Claude Code is logged in.`, exit 0, `login.json` gone, secret absent from outputs/logs/records, URL
  redacted in evidence.
- `TC-1.21-02-non-code-and-login-ended.md` — High, VM runnable, NOT RUN. Part A: repeated `not a code`
  value prints `The clipboard value is not a code; still waiting.` once, sends no code, cancels to
  `The login ended.` exit 3. Part B: lowered `login_timeout_min = 1`, no code, expires, exact two lines
  `Waiting for you to click Copy code…` / `The login ended.`, exit 3, child and login file gone.
- `TC-1.21-03-rejected-code-agent-refusal-and-code-path.md` — High, VM runnable, NOT RUN. Part A:
  rejecting stand-in `claude` (same four behaviours plus refusal) with `wrong-code-21` → stop once, exit
  3, exact `Waiting for you to click Copy code…` / ``The code was rejected; run `celestia login
  --clipboard` again.``, no runner message, code hidden. Part B: registered `lab-1-dev`/`dev` session pid
  is the invoking shell → `CF201`, exit 3, `Your Role cannot use this command`, zero clipboard reads, no
  open, no login file. Part C: plain `login` pending then `login --code paste-code-21 --json` with
  `PATH` set to an empty directory (no `pbpaste`), exit 0, verified, no clipboard read, no login file.
- `TC-1.21-04-live-copy-code.md` — High, live for the User, BLOCKED: real Claude Code 2.1.308, real host
  browser opened by `open_browser = true`, real `pbpaste`, run-owned `$HOME/.celestia/uat-cf21`; User
  clicks Copy code once, records DQ-L1 (code shape properties only) and DQ-L2 (wrong-code child
  behaviour) without recording the code; never copied to evidence.

`tests/uat/test-plan.md`: added the 1.21 harness-gate row (runnable 01–03 with stand-ins and seeded
registered shell; BLOCKED for 04), four index rows (01–03 `NOT RUN`, 04 BLOCKED for the User) and the
1.21 notes bullet. All four cases use `$PROJECT_ROOT`/`$RUN_DIR` (no machine paths), two-space GWT hard
breaks, redacted evidence, and `sh -n` syntax checks passed on every bash block. Host tool check only;
no VM started and no UAT run made.

## 6. Spec and commit

Story spec `.ai-aftifacts/implementation-artifacts/spec-1-21-login-clipboard.md` `## Verification` now
records the independent gates, gate break, 16 mutants, AC→test table and the NOT RUN/BLOCKED UAT state;
it claims no UAT PASS. Verifier commit on `verify/1-21` includes the four cases, `test-plan.md`, spec
verification and this report; no product file changed. No push or merge.

## Addendum 2026-12-17: case fix after UAT run 2026-12-17-04

UAT run `tests/uat/run/2026-12-17-04/` (report `.ai-aftifacts/implementation-artifacts/report-uat-1-21.md`)
stopped on a case defect, not a product defect:

- `TC-1.21-02-non-code-and-login-ended.md` line 76 asserted
  `cat "$CFUAT19_STATE/pbpaste/calls"`, while the case's own `pbpaste` stand-in writes
  `$CFUAT19_STATE/pbpaste.calls` (line 181). Fixed line 76 to
  `$CFUAT19_STATE/pbpaste.calls`; the threshold (`>= 4` reads) and the waiting-output assertion (2 lines)
  are unchanged.
- Reviewed all runnable cases `TC-1.21-01/02/03`: no other `pbpaste/calls` path; `pbpaste/count` reads in
  `TC-1.21-01` line 77, `TC-1.21-02` line 68 and `TC-1.21-03` line 95 match the stand-in's
  `$STATE/pbpaste/count`; every `$CFUAT19_STATE`, `$CELESTIA_ROOT`, `$FACTORY_HOME`, `$RUNTIME_DIR`,
  `$RUN_DIR` and `$PROJECT_ROOT` reference is defined in Setup or the plan; the stand-in state files
  (`pbpaste.calls`, `pbpaste/count`, `calls.log`, `open.log`, `raw.out`, `raw.err`, `exit`, `logged-in`,
  `agent-caller.txt`, `agent_caller.sh`) match their writers and readers. No other case or harness defect
  found; no intended assertion changed.
- `sh -n` on all bash blocks: `TC-1.21-01` 3 blocks, `TC-1.21-02` 7 blocks, `TC-1.21-03` 8 blocks,
  `TC-1.21-04` 3 blocks, 0 syntax errors; GWT two-space breaks intact.
- No VM start and no UAT run made during this fix; no product edit. `test-plan.md` index rows stay
  NOT RUN for `TC-1.21-01..03` and BLOCKED for `TC-1.21-04` before the fresh rerun in
  `tests/uat/run/2026-12-17-05/`; no UAT PASS is recorded here. (Corrected by the review-round-1 addendum
  below: this review missed the unexecuted stderr/grep assertions found as BH4/F4/F5.)

## Addendum 2026-12-17: review round 1 fix verification (product `e27a3b87`, branch head `24f471c5`)

Verifier: verifier-1-21 fix round (fresh session; took over `verify-1-21`). Branch `verify/1-21`
fast-forwarded `56322244..24f471c5` with `git merge --ff-only feat/1-21-login-clipboard`. Product fix is
`e27a3b87`; `24f471c5` changes only `report-build-1-21-fix1.md`, and product code equals `e27a3b87`.
Verifier edits only docs/UAT cases; no product code edit, VM use, UAT run, push or merge. Leader applied
design clauses C1–C6 for decisions #20/#21; no product defect found against them.

### Gates on the clean `verify-1-21` tree (AGENTS section 9 order)

| Command | Exit | Result |
| --- | --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | 0 | `1197 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | 0 | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | 0 | `7739 passed in 570.08s (0:09:30)` |
| `node --test "installer/**/test_*.mjs"` | 0 | `tests 37, pass 37, fail 0` |

### Independent mutants (`git archive 24f471c5` export, never the verify tree)

Each mutant ran against targeted pytest tests in the exported copy only, was restored from saved bytes,
and the scratch export was removed. **21 attempted, 20 caught, 1 non-behavioral survivor.** Test-file keys:
`U` = `test_wait_for_login_code_usecase.py`, `C` = `test_cli_app.py`, `S` = `test_login_code_shape.py`,
`M` = `test_macos_clipboard_api.py`, `L` = `test_login_command.py`.

| Row | Mutant | Result | Named failures |
| --- | --- | --- | --- |
| R1 | drop `Sign in at` fallback print (C) | caught, 4 failed | `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end`, `test_should_read_the_clipboard_through_the_default_macos_api_when_no_clipboard_is_passed`, `test_should_use_a_falsey_injected_clipboard_when_one_is_passed` |
| R1 | `open_url` ignores nonzero exit (L) | caught, 1 failed | `test_should_answer_false_when_open_exits_nonzero` |
| R1 | ignore `open_browser=false` (C) | caught, 3 failed | `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_print_the_sign_in_url_and_open_nothing_when_open_browser_is_false`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end` |
| R2 | drop permanent baseline skip (U) | caught, 2 failed | `test_should_never_send_the_baseline_code_again_when_the_clipboard_changes_away_and_back`, `test_should_never_send_a_whitespace_variant_of_the_baseline_code_when_the_clipboard_changes` |
| R3 | no unreadable-baseline retry (U) | caught, 2 failed | `test_should_retry_an_unreadable_baseline_and_ignore_the_first_readable_value_as_baseline`, `test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends` |
| R3 | drop 5th baseline-retry status check (U) | caught, 1 failed | `test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends` |
| R3 | empty treated as unreadable `None` (M) | caught, 1 failed | `test_should_return_empty_text_when_pbpaste_answers_empty` |
| R4 | drop CF601 mapping in clipboard path (C) | caught, 2 failed | `test_should_exit_one_with_cf601_and_read_no_clipboard_when_login_clipboard_runs_with_no_runner`, `test_should_exit_one_with_cf601_auth_guidance_and_read_no_clipboard_when_the_clipboard_runner_is_slow` |
| R4 | drop slow-runner `celestia auth` suffix (C) | caught, 1 failed | `test_should_exit_one_with_cf601_auth_guidance_and_read_no_clipboard_when_the_clipboard_runner_is_slow` |
| R5 | lenient UTF-8 decode `errors="replace"` (M) | caught, 1 failed | `test_should_return_none_when_the_clipboard_is_unreadable[invalid-utf8]` |
| R6 | allow Unicode `Cf` (S) | caught, 3 failed | `test_should_answer_whether_the_value_has_login_code_shape_when_checked[zero-width-space]`, `[bom]`, `[bidi-override]` |
| R6 | allow Unicode `Cs` (S) | caught, 1 failed | `test_should_answer_whether_the_value_has_login_code_shape_when_checked[lone-surrogate]` |
| R6 | allow `U+FFFD` (S) | caught, 1 failed | `test_should_answer_whether_the_value_has_login_code_shape_when_checked[replacement-char]` |
| R7 | truthiness drops falsey clipboard (C) | caught, 1 failed | `test_should_use_a_falsey_injected_clipboard_when_one_is_passed` |
| R7 | default `run` not `subprocess.run` (M) | caught, 1 failed | `test_should_default_to_subprocess_run_when_no_run_is_passed` |
| R8 | re-add dead `monotonic` parameter (U/C) | survived, 53 passed | none — dead parameter has no behavior; source inspection confirms constructor takes `sleep` only and no `monotonic` |
| R9 | open URL before baseline read (U) | caught, 3 failed | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_retry_an_unreadable_baseline_and_ignore_the_first_readable_value_as_baseline`, `test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends` |
| R10 | log code on send (U/C) | caught, 6 failed | `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`, `test_should_keep_the_secret_out_of_reports_errors_and_logs_when_the_helper_finishes[verified]`, `[ended]`, `[non-cf612-error]`, `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_exit_one_and_keep_the_secret_out_of_output_and_logs_when_the_code_call_errors` |
| R10 | log value on not-a-code (U/C) | caught, 3 failed | `test_should_keep_the_secret_out_of_reports_errors_and_logs_when_the_helper_finishes[not-a-code]`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end`, `test_should_print_not_a_code_and_keep_the_secret_out_of_output_and_logs` |
| R11 | `--json` progress not suppressed (C) | caught, 3 failed | `test_should_print_only_the_response_object_when_login_clipboard_runs_with_json`, `test_should_print_only_one_json_object_with_no_progress_when_a_code_rejection_uses_json`, `test_should_print_only_one_json_object_with_no_progress_when_the_login_ends_with_json` |
| R11 | `--cancel` reads clipboard (C) | caught, 1 failed | `test_should_leave_plain_code_and_cancel_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` |

### Triage and AC map check

- R1–R11 fixed by `e27a3b87`, with tests whose assertions fail under the mutants above. R8 survivor is a
  dead-code re-add (non-behavioral; signature source inspected); R13 remains deferred per triage. R12
  evidence sanitization is fixed in the verifier cases below. V1–V5 fixed in this addendum's commit.
- AC 1–7 map checked against new tests and updated UAT cases; no missing AC and no product defect found.
  Design clauses C1–C6 match the fixed code: `""` vs `None` read contract, strict UTF-8, baseline retry
  with status every 5th retry before open, `Sign in at <url>` before waiting when not opened (suppressed
  with `--json`), and `open_browser` row behavior. Full current table is in the spec `## Verification`.

### UAT case fixes (V1–V4) and status

- `TC-1.21-01-click-once-login.md`: `open_browser = true` success keeps the exact two-line stdout;
  evidence `calls.log` copy sanitized with `auth login code=<redacted>`; raw scratch `calls.log` proves
  the trimmed code reached the stand-in once; secret scan includes sanitized calls log; scoped fail-closed
  `no-child-ok`; all Then checks executable.
- `TC-1.21-02-non-code-and-login-ended.md`: `open_browser = false` now expects the redacted
  `Sign in at <url>` line before `Waiting for you to click Copy code…` (Part A 3 lines while waiting, 4
  after cancel; Part B 3 lines). Distinct fixtures `baseline-21-old` / `prose-21-marker with words` /
  `baseline-21-timeout`; executable `test ! -s` stderr checks (`stderr-empty-ok`, `ended-stderr-empty-ok`);
  conditional grep scans for no sent code, no `NOT_A_CODE` on timeout, and marker absence over out, err,
  calls log, runner log and records; calls log evidence sanitized; scoped `no-child-ok`; exact line count
  checked.
- `TC-1.21-03-rejected-code-agent-refusal-and-code-path.md`: Part A expects redacted `Sign in at <url>`
  before the two plain sentences, empty stderr command, sanitized calls log plus raw trimmed-code
  assertion; Part B adds executable `agent-stderr-empty-ok` and conditional grep over agent out/err, runner
  log and records; Part C adds `empty-bin-ok`, `code-stderr-empty-ok`, sanitized calls log with raw
  `paste-code-21` assertion, scoped `no-child-ok`, and includes sanitized calls log in the secret scan.
- `TC-1.21-04-live-copy-code.md`: adds `live-stderr-empty-ok`, asserts saved `auth status --json` has
  `loggedIn is True` with its own stderr empty (`live-auth-ok`, `live-auth-stderr-empty-ok`), and scopes
  the child check; still BLOCKED for the User.
- `tests/uat/test-plan.md`: 1.21 harness-gate row, four index rows and notes updated for the new
  `Sign in at` contract, sanitized calls logs, and fresh run `2026-12-17-06/`. `TC-1.21-01..03` remain
  NOT RUN and `TC-1.21-04` BLOCKED; no UAT PASS is claimed. All bash blocks pass `sh -n`
  (`01` 3, `02` 7, `03` 8, `04` 3 blocks, 0 errors) and GWT two-space breaks are intact.
- V4 spec `spec-1-21-login-clipboard.md` updated non-frozen Code Map/Implementation Notes/Verification:
  provenance `79f9d1b7` + `56322244` + this verifier commit, removed stale `tests/uat/` no-change claim and
  `monotonic` constructor mentions, added C1–C6 contract and fix-round gates/mutants/AC table. Frozen
  intent block untouched.
- Stale `Remaining` paragraph above removed (superseded by the final UAT record); prior addendum's
  overstated "no other case or harness defect" claim corrected below. No VM start, UAT run, push or
  merge made.

## Addendum 2026-12-17: review round 2 fix verification (branch head `309eb44a`)

Verifier: verifier-1-21-fix2 (fresh session, same `verify-1-21` worktree). Branch `verify/1-21`
fast-forwarded `a304de72..309eb44a` (`git merge --ff-only feat/1-21-login-clipboard`). `309eb44a`
contains builder report `report-build-1-21-fix2.md` and the R2-1..R2-6 fixes; design clauses C1–C6
already applied in main. Verifier edits only UAT cases, `test-plan.md`, spec and this report; no
product code edit, VM use, UAT run, push or merge.

### Gates on the clean `verify-1-21` tree at `309eb44a` (AGENTS section 9 order)

| Command | Exit | Result |
| --- | --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | 0 | `1197 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | 0 | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | 0 | 7746 passed in 571.83s (0:09:31) |
| `node --test "installer/**/test_*.mjs"` | 0 | `tests 37, pass 37, fail 0` |

### Independent mutants (`git archive 309eb44a` export, never the verify tree)

Applied to `/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/opencode/verify-1-21-fix2-export`,
restored from saved bytes after each run, scratch removed after the run. **6 attempted, 6 caught,
0 survived.**

| Row | Mutant | Result | Named failures |
| --- | --- | --- | --- |
| R2-1 | log final baseline in `WaitForLoginCodeUseCase.execute` | caught | use-case redaction 5 failed (`verified`, `unreadable-baseline`, `not-a-code`, `ended`, `non-cf612-error`); CLI selection 5 failed (`test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code`, `test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end`, `test_should_print_only_the_response_object_when_login_clipboard_runs_with_json`, `test_should_print_not_a_code_and_keep_the_secret_out_of_output_and_logs`) |
| R2-2 | log authorize URL in `WaitForLoginCodeUseCase.execute` | caught | use-case redaction 5 failed (same ids); CLI selection 5 failed (same names) |
| R2-2 | log authorize URL in `cli_app._login_clipboard.open_authorize_url` | caught | CLI selection 5 failed (same names) |
| R2-3 | replace `char.isspace()` with ASCII-only set in `login_code_shape` | caught | `test_should_answer_whether_the_value_has_login_code_shape_when_checked[nbsp-in-token]`, `[line-separator-in-token]`, `[ideographic-space-in-token]` (3 failed, 23 passed) |
| R2-4 | delete `or value == baseline` in wait-loop guard | caught | `test_should_report_not_a_code_and_ignore_a_non_code_baseline_when_it_returns_later` (1 failed, 30 passed) |
| R2-5 | narrow CF601 mapping so mid-wait `_status_outcome` raises `UNKNOWN` instead of `RUNNER_UNAVAILABLE` | caught | `test_should_exit_one_and_stop_the_wait_when_the_runner_is_lost_on_the_fifth_tick[runner-stopped]`, `[runner-slow]`, `test_should_not_leak_the_url_or_secret_in_json_when_the_runner_is_lost_on_the_fifth_tick` (3 failed, 8 passed including startup CF601 tests) |

R2-6 checked by source inspection: `macos_clipboard_api.py:6` declares
`type Run = Callable[..., subprocess.CompletedProcess[bytes]]`; `run_fakes.py:6` declares
`type Answer = tuple[int, bytes | str, bytes | str] | BaseException`; `FakeRun.__call__` returns
`CompletedProcess[bytes] | CompletedProcess[str]`. `git diff --name-only a304de72..309eb44a` lists only
the six builder report/test/annotation files, no product logic outside tests and annotations.

### Verifier case fixes (V2-1..V2-3)

- V2-1 `TC-1.21-04-live-copy-code.md`: prose secret scan replaced with a runnable fail-closed command
  that reads live `pbpaste` into memory (never written to evidence), scans
  `$RUN_DIR/evidence/tc-1.21-04-*` and `$FACTORY_HOME/gate/state/.factory`, prints `secret-absent-ok`
  only when the value is absent, and prints `FAIL` on an empty clipboard or a hit. Tested with a fake
  `pbpaste`: absent -> `secret-absent-ok`; code in evidence -> `FAIL`; code in record -> `FAIL`; empty
  clipboard -> `FAIL`. Case stays BLOCKED for the User.
- V2-2: `code_challenge=` scan folded into committed verify commands for `TC-1.21-01..04` as a
  fail-closed `grep -lrE 'client_id=|code_challenge='` count check (`url-query-absent-ok`).
  `TC-1.21-03` Part C keeps the empty-bin `--code` VM path and adds a second pending login whose
  `--code` call runs with a trapping `pbpaste` first on `PATH`; output is checked verified/exit 0/empty
  stderr and `trap-pbpaste-absent-ok` proves the marker absent. `TC-1.21-04` captures
  `claude auth status --json` stdout to `$FACTORY_HOME/auth-status.out`, records `$?`, then asserts
  exit 0 before redacting and checking `loggedIn: true` and empty stderr (tested with a fake failing
  exit 1 + valid JSON: pipeline fails, no `live-auth-ok`). `test-plan.md` harness-gate row, four index
  rows and notes aligned with the commands.
- V2-3: spec `## Verification`, `test-plan.md` and this report updated before the fresh UAT rerun in
  `tests/uat/run/2026-12-17-07/`. Run `tests/uat/run/2026-12-17-06/` (`report-uat-1-21-r3.md`) is
  historical evidence for the prior case text only. Final PASS recorded in the final UAT addendum
  below. Case syntax checks: `sh -n` all bash blocks (`TC-1.21-01` 3, `02` 7, `03` 9, `04` 3 blocks, 0
  errors), GWT two-space breaks intact, no machine paths. No VM start, UAT run, push or merge made.

## Addendum 2026-12-17: final UAT record and verification status (tested tree `db1d1bd5`, product `309eb44a`)

Verifier final recording session. Branch `verify/1-21` at `db1d1bd5` (product `309eb44a`). No product
code edit, VM use, UAT run, push or merge.

**Status: COMPLETE for verifier scope.** Gates and independent mutants pass; final UAT run
`tests/uat/run/2026-12-17-07/` observed TC-1.21-01 PASS, TC-1.21-02 PASS, TC-1.21-03 PASS, and
TC-1.21-04 BLOCKED for the User (live run, DQ-L1/DQ-L2). No remaining verifier work item; the only open
item is the User's live run of `TC-1.21-04`.

### Final UAT run `2026-12-17-07`

Report `.ai-aftifacts/implementation-artifacts/report-uat-1-21-r4.md`; evidence and scripts in
`tests/uat/run/2026-12-17-07/`; earlier folders `-04`, `-05`, `-06` and reports `report-uat-1-21*.md`
committed unchanged.

| Case | Observed verdict | Run folder |
| --- | --- | --- |
| `TC-1.21-01` | PASS | `tests/uat/run/2026-12-17-07/` |
| `TC-1.21-02` | PASS | `tests/uat/run/2026-12-17-07/` |
| `TC-1.21-03` | PASS | `tests/uat/run/2026-12-17-07/` |
| `TC-1.21-04` | BLOCKED for the User (not run; live Claude Code, browser, clipboard) | — |

Evidence redaction checked: no `client_id=`/`code_challenge=` query string in any evidence file of runs
`-04..-07`; hits exist only in case scripts/summaries as synthetic grep assertions and the stand-in
`client_id=cfuat-standin` test URL. Evidence kept intact.

### Final gates and mutants

Gates on clean `verify-1-21` tree at `db1d1bd5` / product `309eb44a` (same product as the round 2 gate
run): `ruff format --check` exit 0, `ruff check` exit 0, pytest **7746 passed**, `node --test
"installer/**/test_*.mjs"` **37 passed**. Independent mutants: round 2 **6/6 caught**; round 1 **20/21
caught** with 1 non-behavioral survivor (dead `monotonic` parameter re-add).

### Records updated and V2 rows fixed

- `TC-1.21-01/02/03` **Status** set to PASS 2026-12-17 (VM run `tests/uat/run/2026-12-17-07/`, tested
  tree `db1d1bd5`, product `309eb44a`); `TC-1.21-04` remains BLOCKED for the User.
- `tests/uat/test-plan.md`: 1.21 harness row and four index rows updated (01–03 PASS 2026-12-17 run
  `2026-12-17-07`; 04 BLOCKED), concise earlier-run history in the notes.
- `spec-1-21-login-clipboard.md` `## Verification` (non-frozen): final UAT record added, stale NOT
  RUN/pending claims for the final case text replaced; frozen intent block untouched.
- V2-1, V2-2, V2-3 fixed: V2-1 fail-closed in-memory live-clipboard check in `TC-1.21-04` (fake
  `pbpaste` tested: absent, present-in-evidence, present-in-record, empty); V2-2 `client_id=`/
  `code_challenge=` fail-closed scan in `TC-1.21-01..04`, trapping-`pbpaste` marker check for Part C's
  second `--code` call, `claude` exit-status capture in `TC-1.21-04`; V2-3 final UAT recorded in spec,
  plan, cases and this report.
