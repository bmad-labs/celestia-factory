---
title: '1.21 The host helper completes the login without a file'
type: 'feature'
created: '2026-12-17'
status: 'in-review'
route: 'dispatch'
baseline_commit: 'fa90f02fc7e24aedabdfdb20c61ebefca87e0289'
review_loop_iteration: 0
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/macos-host.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-17-epic-1-login-helper.md'
  - '{project-root}/.ai-aftifacts/implementation-artifacts/plan-1-21.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `celestia login` prints the authorize URL and prints the pending URL again, but the User must
paste the code into `celestia login --code <code>`. The page has one "Copy code" button; a host-side helper
should wait for that code on the clipboard and finish the same login with no file to edit, while never
showing the code to a Factory Agent.

**Approach:** add `celestia login --clipboard` on top of the 1.19 login protocol. The CLI calls the
idempotent `control.login start`, reads the clipboard baseline once and ignores it, opens the URL once when
`open_browser` is true, then polls the clipboard every 1 s and `control.login status` every 5th tick. A new
code-shaped value is trimmed and sent once through `control.login code`; a new non-code value prints one
plain progress line and sends nothing. The helper stops on verified, on state none or expired, and on
`CF612` for a rejected code. `--clipboard` with `--code` or `--cancel` is `CF101` (exit 2).

## Boundaries & Constraints

**Always:** `control.login start` runs before any clipboard read, so an Agent caller gets `CF201` with zero
clipboard reads. Only the User or the User's own assistant session runs the helper. The clipboard value and
the code never reach stdout, stderr, an exit message, a log line, `registry/login.json` or any Factory
record. The helper prints only the five approved sentences: `Waiting for you to click Copy code…`,
`The clipboard value is not a code; still waiting.`, `Claude Code is logged in.`,
`The code was rejected; run \`celestia login --clipboard\` again.`, and `The login ended.`. With `--json`,
progress lines are suppressed and stdout holds only the final response object. Plain `login`, `--code` and
`--cancel` never build or read the clipboard. `open_browser` applies to the one URL open.

**Never:** no new config key, RPC method, schema, record kind, error code or design edit; no clipboard read
by the runner or an Agent; no `logging` use in the use case or clipboard implementation; no code or
clipboard value stored in an exception message or report line; no change to `registry/login.json`;
no retry after `CF612` for a rejected code; no send of a raw untrimmed value or a non-code-shaped value;
no `--clipboard` behaviour in the runner; no change to `--code` or plain login path.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Start pending | `login --clipboard`, `control.login start` -> `pending` with URL | baseline read ignored; URL opened once when `open_browser`; `Waiting for you to click Copy code…` once; wait loop | N/A |
| Start verified | `control.login start` -> `verified` | `Claude Code is logged in.`, exit 0 | zero clipboard reads, no URL open, no progress line |
| Copy code new | clipboard changes from baseline to `"  example-code\n"` | trimmed code sent once with `control.login code`; status verifies; `Claude Code is logged in.`, exit 0 | same value or same trimmed code never sent again |
| Not code-shaped | new clipboard value has space, newline, tab, control char, prose or is >512 chars | no `control.login code`; `The clipboard value is not a code; still waiting.` once per new value; still waits | 1–512 chars after trim; whitespace and control chars false |
| Baseline ignored | clipboard starts with a code-shaped or prose value | no send and no progress line for the baseline | N/A |
| Rejected code | `control.login code` answers `CF612` | stop with `The code was rejected; run \`celestia login --clipboard\` again.`, exit 3 | no retry; runner message not printed; code hidden |
| Login ends | status poll answers `none` or `expired`, or code call answers non-pending state | `The login ended.`, exit 3 (`CF612` refused) | stops; no further clipboard reads or sends |
| Status poll pending | 5th tick, status `pending` | continue reading clipboard | N/A |
| Agent caller | Agent invokes helper; runner refuses `control.login` with `CF201` | exit 3, `Your Role cannot use this command` | zero clipboard reads, zero URL opens |
| Runner absent | no runner socket | `CF601`, exit 1 | zero clipboard reads |
| Flag conflict | `--clipboard` with `--code` or `--cancel` | `CF101`, exit 2 | before any runner call or clipboard read |
| Clipboard unreadable | `pbpaste` empty, nonzero, missing, timeout | `None`; no log, no stored value | 2 s timeout; wait continues |
| No `--clipboard` | plain `login`, `--code`, `--cancel` | existing path unchanged | clipboard never built or read; no file needed |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/login_code_shape.py` — pure rule `login_code_shape(text)`: after
  `strip()`, 1–512 characters, no whitespace, no control/format/surrogate character (Unicode `Cc`, `Cf`,
  `Cs`; `ord < 0x20`; `0x7f..0x9f`) and no `U+FFFD`; standard library only (`unicodedata`).
- `runtime/celestia/shared/domain/apis/clipboard_api.py` — `ClipboardApi` port: `read() -> str | None`
  (`""` empty clipboard, `None` unreadable).
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py` — `MacosClipboardApi(run=subprocess.run)`:
  `pbpaste`, 2 s timeout (`CLIPBOARD_READ_TIMEOUT`), strict UTF-8 decode; returns text unchanged
  (including `""` when empty) or `None` on nonzero exit, `OSError`, `SubprocessError` or invalid UTF-8
  bytes; no logs.
- `runtime/celestia/shared/domain/constants/timings.py` — `CLIPBOARD_READ_TIMEOUT` (2 s),
  `LOGIN_CLIPBOARD_POLL` (1 s), `LOGIN_STATUS_POLL` (5 s).
- `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py` —
  `WaitForLoginCodeUseCase(runner, clipboard, open_authorize_url=no-op, report=no-op, sleep=time.sleep)`
  and the five sentence constants; calls `control.login` `start`, `status`, `code` through `RunnerApi`.
  While the baseline read is `None` it sleeps one poll and retries the baseline every 1 s, checks
  `control.login status` every 5th retry and opens the URL only after a readable baseline; it keeps the
  raw baseline and its trimmed code-shaped form skipped permanently.
- `runtime/celestia/modules/auth/usecases/__init__.py` — `USE_CASES = [ReadAuthStatusUseCase,
  WaitForLoginCodeUseCase]`.
- `runtime/celestia/shared/transports/cli/login_command.py` — `open_url(url, run)` returns `True` only
  when `open` exits 0 and `False` on `OSError` or nonzero exit.
- `runtime/celestia/apps/cli_app.py` — `login --clipboard` parser flag and help; `CF101` conflict check
  before `_runner_for`; `_login_clipboard` builds the use case with `_runner_for(environment)` and
  `clipboard if clipboard is not None else MacosClipboardApi()`, opener applying `open_browser` and
  printing `Sign in at <url>` before waiting when `open_browser` is false or the open fails (suppressed
  with `--json`), `report` writing progress to stdout or `None` with `--json`, and the shared
  `_runner_unavailable` CF601 guidance (missing runner: run `celestia start`; slow runner: run
  `celestia auth` suffix); presenter mapped to `Response` and `login_summary(response, "clipboard")`;
  `main(..., clipboard=None)`.
- Tests beside subjects: `test_login_code_shape.py`, `test_macos_clipboard_api.py`,
  `test_wait_for_login_code_usecase.py`, `test_cli_app.py`, `test_login_command.py`, `test_timings.py`.

No change: `modules/auth/auth_controller.py`, `auth_module.py`, auth models/presenters,
`apps/runner_app.py`, `RunnerApi` / `RunnerRpcApi`, config schema and `runtime/config/factory.toml`,
`designs/03-ingress-api/_api.json`, `control.login` schemas and all `designs/` files. The builder changed
no `tests/uat/` file; the verifier owns the UAT cases and plan rows (`TC-1.21-*` and `tests/uat/test-plan.md`,
added in `79f9d1b7`, path correction `56322244`, review-round-1 case fixes in the verifier commit after
`24f471c5`).

## Tasks & Acceptance

**Execution:**
- [x] T1 `shared/domain/rules/login_code_shape.py` + 25-row table tests
- [x] T2 timing constants + `ClipboardApi` + `MacosClipboardApi` + tests + timing rows (3)
- [x] T3 `WaitForLoginCodeUseCase` + auth use-case `__init__.py` export + unit tests
- [x] T4 CLI `login --clipboard` wiring, conflict `CF101`, `open_browser`/URL fallback, report/`--json`,
      exit codes, `CF201`/`CF601` guidance; CLI tests; plain/`--code`/`--cancel` untouched proven

**Acceptance Criteria:**
- Given `celestia login --clipboard` and Claude Code is not logged in, then it starts or reads the login,
  opens the URL once (as `celestia login` does; `open_browser` applies), and waits.
- Given the User clicks Copy code, then the helper reads a new clipboard value once, sends a code-shaped
  value through `control.login code`, verifies `claude auth status`, and reports logged in.
- Given a clipboard value that is not code-shaped, then the helper sends nothing, keeps waiting, and says
  so in plain words.
- Given Claude Code rejects the code (`CF612`), then the helper stops and says: run
  `celestia login --clipboard` again.
- Given the login ends (state `none` or `verified`), then the helper stops.
- Given any run of the helper, by the User or by the User's assistant session in the background, then its
  stdout, stderr, exit message and logs never hold the clipboard value or the code, and the starter learns
  only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`);
  and a Factory Agent that calls it gets `CF201`.
- Given `--clipboard` is not used, or the Factory runs in a VM or container, then
  `celestia login --code <code>` works without a clipboard and without a file.

## Implementation Notes

- `WaitForLoginCodeUseCase` calls `control.login start` first. Non-OK raises
  `FactoryError(response.error_code, response.message)`; `verified` returns `LoginPresenter(VERIFIED,
  message=LOGGED_IN)` with zero clipboard reads; other non-pending states return `NONE` with `LOGIN_ENDED`.
  On `pending`, `url = data.get("url")`; while the baseline `read()` is `None` (unreadable), the loop
  sleeps `LOGIN_CLIPBOARD_POLL`, retries the baseline, and checks `control.login status` every 5th retry
  before the retry read; a readable baseline (`""` empty or text) ends the retry. The raw baseline and its
  trimmed code-shaped form are skipped permanently (with no `NOT_A_CODE` for it). Only after a readable
  baseline, opener is called once when `url` is non-empty, then `report(WAITING)`, then the loop.
- Loop order is exact: sleep `LOGIN_CLIPBOARD_POLL`, increment tick; every 5th tick
  (`STATUS_EVERY_TICKS = int(LOGIN_STATUS_POLL // LOGIN_CLIPBOARD_POLL)`) call status before the clipboard
  read; `verified` returns `LOGGED_IN`, any other non-`pending` state returns `NONE`/`LOGIN_ENDED`; non-OK
  status raises. Then read clipboard: `None`, `""`, the baseline, equal to `last_seen`, or a whitespace/raw
  variant of the baseline code is ignored; a new value updates `last_seen`, prints `NOT_A_CODE` once and
  sends nothing when `login_code_shape` is false; otherwise `code = value.strip()`, local `sent` set
  prevents a resend, `control.login code` is called once.
- Code response: OK `verified` returns `LOGGED_IN`; OK `pending` waits; OK other state returns
  `NONE`/`LOGIN_ENDED`; `CF612` raises `FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REJECTED)` (runner
  message is replaced, never printed); any other non-OK raises `FactoryError(response.error_code,
  response.message)`; `CF601` from `RunnerApi.call` propagates.
- CLI `_login_clipboard` maps a `VERIFIED` presenter to `Response.ok(presenter.message,
  presenter.to_data())` and a `NONE` presenter to `Response(ErrorCode.LOGIN_REQUIRED, presenter.message)`,
  then uses `login_summary(response, "clipboard")`. Existing `main` catches map `InputError` -> `CF101`
  exit 2, `FactoryError` `CF201` exit 3, `CF601` exit 1, `CF612` exit 3, `CF999` exit 1.
- The use case and clipboard implementation import no `logging`; values are held only in locals (`last_seen`,
  `code`, `sent`) and never in presenter messages, reports, exceptions or files.
- `WaitForLoginCodeUseCase.__init__` takes `sleep` only; the dead `monotonic` parameter was removed in
  review round 1. The wait loop has no local timeout: the runner's `login_timeout_min` is the only bound,
  observed through status `none`.
- `ClipboardApi.read` returns `""` for an empty clipboard and `None` when unreadable; `MacosClipboardApi`
  decodes strict UTF-8 and maps invalid bytes to `None`. `login_code_shape` rejects `U+FFFD` and Unicode
  `Cc`, `Cf`, `Cs` characters.
- `_login_clipboard` prints `Sign in at <url>` before `Waiting for you to click Copy code…` when
  `open_browser` is false or `open_url` returns `False`; `--json` suppresses it. The URL is not the
  clipboard value or the code and never reaches a log or record. CF601 uses the same missing-runner
  `celestia start` message and slow-runner `celestia auth` suffix as plain login.
- Builder wrote no UAT cases and did not edit `tests/uat/test-plan.md`; it ran no VM and made no
  independent verification. Verifier T5–T8 own the four `TC-1.21-*` cases, independent gate/mutant run, VM
  UAT and recording; `TC-1.21-04` (live Copy code on the User's Mac) stays BLOCKED for the User. Original
  cases are in `79f9d1b7`, path correction in `56322244`; review-round-1 case updates (new `Sign in at`
  contract, redacted URLs, sanitized calls logs, fail-closed stderr/grep checks) are in the verifier commit
  after `24f471c5`.
- Build reports: `.ai-aftifacts/implementation-artifacts/report-build-1-21.md` and
  `report-build-1-21-fix1.md`.

## Verification

**Commands (AGENTS section 9 order, from repo root):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` — expected: clean
- `uv run --no-project --with ruff==0.17.3 ruff check` — expected: clean
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
  expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**Results (builder local run, 2026-12-17, commit `fa2473fb`):**
- `ruff format --check`: exit 0, `1197 files already formatted`.
- `ruff check`: exit 0, `All checks passed!`.
- `pytest`: exit 0, `7708 passed in 580.68s (0:09:40)`; 58 new pytest cases added.
- `node --test "installer/**/test_*.mjs"`: exit 0, `tests 37, pass 37, fail 0`.

**Builder mutation check (plan §6, all reverted; tree clean afterwards):** all listed mutants failed their
targeted tests — baseline ignore dropped; `last_seen` and `sent` dedupe each dropped; opener called per
poll; `open_browser=false` ignored; runner rejection message printed; status after clipboard read; stop only
on `expired`; shape rule/trim dropped; 512 bound off-by-one; whitespace/control accepted; `pbpaste` timeout
dropped; empty/nonzero output returned; clipboard read before `start`/on `CF201`. Detail in
`report-build-1-21.md`.

**UAT cases (verifier T5/T8, 2026-12-17; original cases `79f9d1b7`, path fix `56322244`, round 1 updates in the verifier commit after `24f471c5`):**
`tests/uat/testcases/TC-1.21-01-click-once-login.md`,
`TC-1.21-02-non-code-and-login-ended.md` and
`TC-1.21-03-rejected-code-agent-refusal-and-code-path.md` are VM runnable and PASS 2026-12-17 in
`tests/uat/run/2026-12-17-07/` (tested tree `db1d1bd5`, product `309eb44a`); `TC-1.21-04-live-copy-code.md`
is the live User case and BLOCKED for the agent (live run, DQ-L1/DQ-L2). The 1.21 harness-gate row and
four index rows are in `tests/uat/test-plan.md`.

Case contract after review round 1 (decisions #20/#21, design clauses C1–C6): `open_browser = false`
cases `TC-1.21-02`/`03` expect `Sign in at <url>` (redacted in evidence) before `Waiting for you to click
Copy code…`; `TC-1.21-01` (`open_browser = true`, open succeeds) and `TC-1.21-04` keep the two-line
stdout. Every stderr check is `test ! -s`; secret and no-code checks are fail-closed `if grep ...; then
echo FAIL; else echo ...-ok; fi` scans over stdout, stderr, sanitized calls log, runner log and records;
`TC-1.21-02` uses distinct non-code clipboard fixtures; evidence `calls.log` copies are sanitized to
`auth login code=<redacted>` while a raw scratch `calls.log` assertion proves the trimmed code reached
the stand-in; `TC-1.21-04` asserts `loggedIn is True` and stderr is empty. Earlier runs
`2026-12-17-04/05/06` predate the round 2 case contract (evidence query scan for `client_id=` and
`code_challenge=`, trapping `pbpaste` marker check for Part C's second `--code` call, `claude`
exit-status capture in `TC-1.21-04`, and fail-closed live clipboard scan); `-04` stopped on the
TC-1.21-02 case defect (fixed before `-05`), `-05`/`-06` passed on the prior product/case text, and
final run `2026-12-17-07` passed TC-1.21-01..03 on the revised cases and product `309eb44a`.

### Fix round 1 verification (2026-12-17, product `e27a3b87`, branch head `24f471c5`)

**Gates on the clean `verify-1-21` tree (AGENTS section 9 order):**
- `ruff format --check`: exit 0, `1197 files already formatted`.
- `ruff check`: exit 0, `All checks passed!`.
- `pytest` (`jsonschema==4.26.0`, `pyyaml==6.0.2`): exit 0, `7739 passed in 570.08s (0:09:30)`.
- `node --test "installer/**/test_*.mjs"`: exit 0, `tests 37, pass 37, fail 0`.

**Independent mutants (fresh `git archive 24f471c5` export under the verifier temp folder, never the
verify tree; restored after each, removed after the run): 21 attempted, 20 caught, 1 non-behavioral
survivor.** Caught by triage row: R1 3/3 (drop `Sign in at` fallback 4 failed; `open_url` nonzero exit 1;
ignore `open_browser=false` 3); R2 1/1 (drop permanent baseline skip 2); R3 3/3 (no unreadable-baseline
retry 2; drop 5th-retry status 1; empty treated as unreadable 1); R4 2/2 (drop CF601 mapping 2; drop
slow-runner suffix 1); R5 1/1 (`errors="replace"` 1 invalid-utf8); R6 3/3 (allow `Cf` 3; allow `Cs` 1;
allow `U+FFFD` 1); R7 2/2 (falsey clipboard dropped 1; default `run` not `subprocess.run` 1); R9 1/1
(open before baseline read 3); R10 2/2 (log code on send 6; log value on not-a-code 3); R11 2/2
(`--json` progress not suppressed 3; `--cancel` reads clipboard 1). Survivor: R8 re-add the dead
`monotonic` parameter — 53 passed, because no test asserts its absence and the parameter is dead code;
source inspection confirms `WaitForLoginCodeUseCase.__init__` takes `sleep` only and no `monotonic`
parameter, so this is non-behavioral and not a product defect. Named failure lists are in
`report-verify-1-21.md`.

**AC → test and UAT map (fix-round product; no product defect found):**

| AC | Named unit/CLI tests | UAT cases |
| --- | --- | --- |
| 1 | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url`, `test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser`, `test_should_print_the_sign_in_url_and_open_nothing_when_open_browser_is_false`, `test_should_print_the_sign_in_url_and_wait_when_open_fails`, `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`, `test_should_open_the_url_once_and_print_it_when_plain_login_runs_with_open_browser` | `TC-1.21-01`, `TC-1.21-04` |
| 2 | `test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies`, `test_should_send_the_code_once_when_the_same_clipboard_value_stays`, `test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code`, `test_should_never_send_the_baseline_code_again_when_the_clipboard_changes_away_and_back`, `test_should_never_send_a_whitespace_variant_of_the_baseline_code_when_the_clipboard_changes`, CLI `test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` | `TC-1.21-01`, `TC-1.21-04` |
| 3 | `test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped`, `test_should_report_not_a_code_once_for_each_new_non_code_value_when_the_value_changes`, baseline tests, shape table `test_should_answer_whether_the_value_has_login_code_shape_when_checked` (25 rows) | `TC-1.21-02` |
| 4 | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`, CLI `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code` | `TC-1.21-03` |
| 5 | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`, `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login` (`none`, `expired`), `test_should_stop_with_login_ended_when_the_code_call_answers_none`, `test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends`, CLI already-logged-in/ended/JSON-ended tests | `TC-1.21-01`, `TC-1.21-02` |
| 6 | `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`, `test_should_keep_the_secret_out_of_reports_errors_and_logs_when_the_helper_finishes` (4 ids), CLI caplog/output-log/refused/`CF101`/Agent `CF201`/no-runner/JSON tests, existing `test_should_refuse_cf201_when_an_agent_calls_the_login`, `test_should_use_the_five_plain_sentences_when_the_helper_reports` | `TC-1.21-01`, `TC-1.21-02`, `TC-1.21-03`, `TC-1.21-04` |
| 7 | `test_should_leave_plain_code_and_cancel_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` (plain, `--code`, `--cancel`), existing 1.19 login tests unchanged | `TC-1.21-03` Part C |

Triage regression risks checked against the fixed product: R1 URL fallback with `--json` suppressed and
plain login URL summary unchanged; R2 new code after skipped baseline still sends once; R3 empty `""`
baseline lets the first new code send, unreadable baseline never opens the URL before readable, invalid
UTF-8 never sent; R4 CF201/CF612 messages unchanged; R5 valid non-ASCII code still trimmed; R6 512/513
and ASCII boundaries unchanged; R7 explicit clipboard and non-clipboard paths untouched; R9 opener still
called once; R10 deliberate log mutation caught on four outcomes and not-a-code; R11 rejected/ended
JSON emit one object. No product edit made by the verifier. `TC-1.21-04` stays BLOCKED. Run
`2026-12-17-06` later passed on the prior case text (`report-uat-1-21-r3.md`); after the round 2 case
fixes it is historical evidence only. Final run `2026-12-17-07` passed TC-1.21-01..03 on product
`309eb44a` (see "Final UAT record" below).

### Independent verifier round 0 (2026-12-17, commit `b1c1d820`)

**Gates on the clean tree (AGENTS section 9 order):**
- `ruff format --check`: exit 0, `1197 files already formatted`.
- `ruff check`: exit 0, `All checks passed!`.
- `pytest`: exit 0, `7708 passed in 604.17s`.
- `node --test "installer/**/test_*.mjs"`: exit 0, `tests 37, pass 37, fail 0`.

**Gate break in an exported copy (`git archive b1c1d820`):** an appended unused import and unformatted
line gave `ruff format --check` exit 1 (`1 file would be reformatted, 1196 files already formatted`)
and `ruff check` exit 1 (`Found 2 errors`: `I001`, `F401`); appending invalid JS to `installer/cli.mjs`
gave `node --test` exit 1 (`fail 3`). Restored, all returned exit 0.

**Independent mutants (fresh exported copy of `b1c1d820`; 16 of 16 caught, no survivor):** baseline
ignore dropped 13 failed; `last_seen` dedupe dropped 2 failed; `sent` dedupe dropped 1 failed
(`test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code`); opener every tick 5
failed; `open_browser=false` ignored 1 CLI failed
(`test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code`); status after read 6
failed; stop only on `expired` 3 failed; shape/trim dropped 4 failed; 513 boundary 1 failed
(`[513-chars]`); accept whitespace/control 8 failed; `pbpaste` timeout dropped 1 failed; empty/nonzero
returned 2 failed (`[empty]`, `[nonzero]`); `pbpaste` `OSError`/timeout catch dropped 2 failed
(`[missing]`, `[timeout]`); clipboard read before `start` 3 failed (including the `CF201` and `CF601`
zero-read tests); rejection echoes the runner message 2 failed (including
`test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`); code printed in a
report 7 failed. Exact failures: `report-verify-1-21.md`.

**AC → test and UAT map (inspected assertions; `fa90f02f..fa2473fb` matches the design; no product
defect found):**

| AC | Named unit/CLI tests | UAT cases |
| --- | --- | --- |
| 1 | `test_should_open_the_url_once_and_wait_when_start_returns_pending`, `test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url`, `test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser`, `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` (`open_browser=false`) | `TC-1.21-01`, `TC-1.21-04` |
| 2 | `test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies`, `test_should_send_the_code_once_when_the_same_clipboard_value_stays`, `test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code`, CLI `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` | `TC-1.21-01`, `TC-1.21-04` |
| 3 | `test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped`, `test_should_report_not_a_code_once_for_each_new_non_code_value_when_the_value_changes`, baseline tests, shape table `test_should_answer_whether_the_value_has_login_code_shape_when_checked` (16 rows) | `TC-1.21-02` |
| 4 | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`, CLI `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code` | `TC-1.21-03` |
| 5 | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`, `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login` (`none`, `expired`), `test_should_stop_with_login_ended_when_the_code_call_answers_none`, CLI already-logged-in and ended tests | `TC-1.21-01`, `TC-1.21-02` |
| 6 | `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`, `test_should_refuse_role_and_read_no_clipboard_when_start_returns_cf201`, `test_should_refuse_role_and_stop_when_the_status_poll_returns_cf201`, CLI JSON/refused/`CF101` conflict/Agent `CF201`/no-runner/secret tests, existing `test_should_refuse_cf201_when_an_agent_calls_the_login`, `test_should_use_the_five_plain_sentences_when_the_helper_reports` | `TC-1.21-01`, `TC-1.21-02`, `TC-1.21-03`, `TC-1.21-04` |
| 7 | `test_should_leave_plain_and_code_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used`; existing 1.19 login tests unchanged | `TC-1.21-03` |

**Not verified in this round:** the fresh VM run (`TC-1.21-01..03`, run `2026-12-17-07`) and the live
User run (`TC-1.21-04`, DQ-L1/DQ-L2). Final record below: TC-1.21-01..03 PASS in run `-07`; `TC-1.21-04`
stays BLOCKED. Full verifier report and fix-round addendum: `report-verify-1-21.md`.

### Fix round 2 verification (2026-12-17, branch head `309eb44a`, product diff `a304de72..309eb44a`)

Branch `verify/1-21` fast-forwarded `a304de72..309eb44a` (`git merge --ff-only`); builder report
`report-build-1-21-fix2.md`; triage `triage-1-21-r2.md`. Verifier edits only `tests/uat/` cases,
`tests/uat/test-plan.md`, this spec and `report-verify-1-21.md`; no product code edit, VM start, UAT
run, push or merge.

**Gates on the clean `verify-1-21` tree at `309eb44a` (AGENTS section 9 order):**
- `ruff format --check`: exit 0, `1197 files already formatted`.
- `ruff check`: exit 0, `All checks passed!`.
- `pytest` (`jsonschema==4.26.0`, `pyyaml==6.0.2`): 7746 passed in 571.83s (0:09:31).
- `node --test "installer/**/test_*.mjs"`: exit 0, `tests 37, pass 37, fail 0`.

**Independent mutants (fresh `git archive 309eb44a` export under the verifier temp folder, never the
verify tree; restored after each, removed after the run): 6 attempted, 6 caught, 0 survived.**
- R2-1 baseline log: `logging.getLogger(...).debug("baseline=%s", baseline)` after the baseline read in
  `WaitForLoginCodeUseCase.execute` — caught: use-case redaction test 5 failed (`verified`,
  `unreadable-baseline`, `not-a-code`, `ended`, `non-cf612-error`); CLI clipboard selection 5 failed
  (`...login_clipboard_reads_a_new_code`, `...child_refuses_the_code`,
  `...login_clipboard_sees_the_login_end`, `...login_clipboard_runs_with_json`,
  `...print_not_a_code_and_keep_the_secret_out_of_output_and_logs`).
- R2-2 URL log in use case: `logging.getLogger(...).warning("sign in %s", url)` before
  `_open_authorize_url` — caught: use-case redaction test 5 failed; CLI selection 5 failed (same names).
- R2-2 URL log in CLI: `logging.getLogger(...).warning("sign in %s", url)` in
  `_login_clipboard.open_authorize_url` — caught: CLI selection 5 failed (same names).
- R2-3 ASCII-only whitespace shape: replace `not char.isspace()` with `char not in " \t\n\r\v\f"` in
  `login_code_shape` — caught: 3 failed (`[nbsp-in-token]`, `[line-separator-in-token]`,
  `[ideographic-space-in-token]`); 23 passed.
- R2-4 deleted raw baseline skip: remove `or value == baseline` in the wait-loop guard — caught: 1
  failed (`test_should_report_not_a_code_and_ignore_a_non_code_baseline_when_it_returns_later`); 30
  passed.
- R2-5 CF601 mid-wait unmapped: in `_status_outcome`, translate `RUNNER_UNAVAILABLE` to `UNKNOWN` so
  only startup CF601 keeps the `celestia start`/`celestia auth` guidance — caught: 3 failed
  (`test_should_exit_one_and_stop_the_wait_when_the_runner_is_lost_on_the_fifth_tick[runner-stopped]`,
  `[runner-slow]`, `test_should_not_leak_the_url_or_secret_in_json_when_the_runner_is_lost_on_the_fifth_tick`);
  8 passed including the startup CF601 tests.
- R2-6 type contract checked by source inspection: `type Run = Callable[..., subprocess.CompletedProcess[bytes]]`
  (`macos_clipboard_api.py:6`); `type Answer = tuple[int, bytes | str, bytes | str] | BaseException`
  and `FakeRun.__call__` returning `CompletedProcess[bytes] | CompletedProcess[str]` (`run_fakes.py:6,21-23`).

**Triage rows R2-1..R2-6 and AC map:** R2-1 baseline redaction (`baseline-secret-BASE`, unreadable then
readable baseline) pinned; R2-2 authorize URL excluded from logs and records (default `open_browser=false`
stdout still prints the required `Sign in at` line); R2-3 internal-token Unicode whitespace rows pin the
shape rule; R2-4 non-code baseline returning later ignored; R2-5 mid-wait CF601 guidance and no further
reads/sends pinned; R2-6 bytes annotation fixed. AC 1–7 unchanged and covered by the same tests plus
these cases; no product defect found. Full failure names are in `report-verify-1-21.md`.

**V2 case fixes (V2-1..V2-3):**
- V2-1 `TC-1.21-04`: prose secret scan replaced by a fail-closed in-memory check that reads live
  `pbpaste`, never writes the value to evidence, scans `$RUN_DIR/evidence/tc-1.21-04-*` and Factory
  records, and prints `secret-absent-ok` only when absent; empty clipboard prints `FAIL`. Case stays
  BLOCKED for the User.
- V2-2: `code_challenge=` scan folded into committed case verify commands for `TC-1.21-01..04`
  (`url-query-absent-ok`, fail-closed); `TC-1.21-03` Part C keeps the empty-bin `--code` VM path and adds
  a second pending login with trapping `pbpaste` first on `PATH` (`trap-pbpaste-absent-ok`, marker
  absent); `TC-1.21-04` captures `claude auth status --json` stdout to a scratch file and asserts its
  exit 0 before redacting and checking `loggedIn: true`; `tests/uat/test-plan.md` wording aligned.
- V2-3: case text and docs updated before the fresh rerun `tests/uat/run/2026-12-17-07/`; run
  `2026-12-17-06` is historical evidence for the prior case text only. Final PASS recorded in the
  "Final UAT record" below: `TC-1.21-01..03` PASS in run `-07`, `TC-1.21-04` BLOCKED for the User. Case
  syntax checked (`sh -n` all bash blocks, GWT two-space breaks) and the `TC-1.21-04` check tested against
  fake `pbpaste` (absent, present-in-evidence, present-in-record, empty).

### Final UAT record (2026-12-17, tested tree `db1d1bd5`, product `309eb44a`)

Run folder `tests/uat/run/2026-12-17-07/` on VM `factory-lab` (headless); report
`.ai-aftifacts/implementation-artifacts/report-uat-1-21-r4.md`.

| Case | Observed verdict |
| --- | --- |
| `TC-1.21-01` | PASS (VM run `2026-12-17-07/`) |
| `TC-1.21-02` | PASS (VM run `2026-12-17-07/`) |
| `TC-1.21-03` | PASS (VM run `2026-12-17-07/`) |
| `TC-1.21-04` | PASS 2026-12-18 live on the User's Mac (run `2026-12-18-01/`; DQ-L1/DQ-L2 recorded in `evidence/tc-1.21-04-shape-notes.md`: code 65–512 ASCII chars, no whitespace; wrong code leaves child running with `CF612` and pending state) |

Final gates on the clean `verify-1-21` tree at `db1d1bd5` / product `309eb44a`: `ruff format --check`
and `ruff check` exit 0; pytest `7746 passed`; `node --test "installer/**/test_*.mjs"` `37 passed`.
Independent mutants: round 2 6 of 6 caught (0 survived); round 1 20 of 21 caught (1 non-behavioral
survivor: dead `monotonic` parameter re-add). V2-1..V2-3 fixed and recorded in `report-verify-1-21.md`.

History: run `2026-12-17-04` stopped on the TC-1.21-02 case defect (`pbpaste/calls` path; fixed); run
`2026-12-17-05` passed TC-1.21-02/03 on product `fa2473fb`; run `2026-12-17-06` passed TC-1.21-01..03 on
product `e27a3b87` before review-round-2 product fix `309eb44a` and the final case text. Evidence
redaction check: no `client_id=`/`code_challenge=` query in any evidence file; URLs/codes redacted only.
