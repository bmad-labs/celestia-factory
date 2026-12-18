# Review: Story 1.21 — Verification Gap Finder (r1)

Target: commit `56322244` (product `fa2473fb`, base `fa90f02f`), worktree `verify-1-21`. Lens: Verification
Gap Finder only. Read-only: no product, test, UAT, or record edit. No VM.

## AC 1–7 coverage map

| AC | Named tests / UAT cases | Result |
| --- | --- | --- |
| 1 start/read login, open URL once, `open_browser`, wait | `test_should_open_the_url_once_and_wait_when_start_returns_pending`; `test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url`; CLI `test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser`; `test_should_print_waiting_and_logged_in_when_login_clipboard_reads_a_new_code` (`opens == []`); `TC-1.21-01`, `TC-1.21-04` | Covered, gaps F1, F2 |
| 2 new clipboard value once, trimmed code through `control.login code`, `auth status`, logged in | `test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies`; `...same_clipboard_value_stays`; `...trims_to_an_already_sent_code`; CLI reads-new-code (`auth.child.written`, `auth.statuses == 2`); `TC-1.21-01`, `TC-1.21-04` | Covered, gaps F1, F2, F3 |
| 3 non-code: send nothing, keep waiting, plain words | `test_should_report_not_a_code_once_and_keep_waiting...`; `...for_each_new_non_code_value...`; baseline tests; 16-row shape table; `TC-1.21-02` Part A | Covered in unit / UAT Part A; gaps F3, F4 |
| 4 rejected code `CF612`: stop, say run again | `test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612`; CLI `test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code`; `TC-1.21-03` Part A | Covered |
| 5 login ends (`none` or `verified`): stop | `test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified`; `test_should_stop_with_login_ended_when_the_status_poll_ends_the_login[none|expired]`; `...code_call_answers_none`; CLI already-logged-in and ended tests; `TC-1.21-02` Parts A/B | Covered, gap F3 |
| 6 no value/code in stdout/stderr/exit/logs/records; four outcomes; Agent `CF201` | Rejection secret test `test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected`; CLI rejection/json/`CF101`/Agent/`CF201`/no-runner tests; `test_macos_clipboard_api.py::test_should_keep_the_clipboard_value_out_of_logs_and_captured_output_when_read`; existing `test_auth_socket.py::test_should_refuse_cf201_when_an_agent_calls_the_login`; `TC-1.21-01..04` | Partial: gaps F1, F3, F4, F5 |
| 7 `--clipboard` unused / VM: `--code` works without clipboard or file | CLI `test_should_leave_plain_and_code_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used` (plain + `--code`, `clipboard.reads == 0`); existing 1.19 login tests; `TC-1.21-03` Part C | Covered |

## Findings

### F1 — CLI default clipboard construction is mocked away in every pytest test

- **Severity:** medium
- **Changed surface:** `runtime/celestia/apps/cli_app.py:504`:
  `clipboard or MacosClipboardApi(),`. The production path builds `MacosClipboardApi()` when `main(...,
  clipboard=None)`; `runtime/celestia/shared/api/impl/macos_clipboard_api.py:12` default is `run: Run =
  subprocess.run`.
- **Impacted consumer or site:** `celestia login --clipboard` in `main` → `_auth_command` →
  `_login_clipboard` (`cli_app.py:495-507`); `MacosClipboardApi()` default construction
  (`macos_clipboard_api.py:12`).
- **Existing test evidence:**
  - Every CLI test that reaches `_login_clipboard` passes an explicit `FakeClipboard`:
    `test_cli_app.py:1932` (`clipboard=clipboard`), `:1962`, `:1987`, `:2015`, `:2045`, `:2075`,
    `:2137`, `:2162`, `:2185`, `:2192`; fixtures at `:1923`, `:1953`, `:1980`, `:2008`, `:2035`,
    `:2067`, `:2127`, `:2157`, `:2180`. The `--clipboard` conflict test (`:2088`, `clipboard=clipboard`
    at `:2108`) raises before `_login_clipboard`. `test_should_name_the_clipboard_flag_in_the_login_help`
    only parses `--help`.
  - Search of the repo for `MacosClipboardApi`: only `macos_clipboard_api.py`, its own test, and the
    import/use at `cli_app.py:32`/`:504`. Every test in `test_macos_clipboard_api.py` constructs
    `MacosClipboardApi(mock_run)` / `MacosClipboardApi(FakeRun(...))`: `:13`, `:34`, `:55`, `:67`.
- **Missing verification:** a CLI test with `clipboard=None` that asserts `MacosClipboardApi` is
  constructed and used, and a test that pins the `run=subprocess.run` default or invokes the default.
- **Demonstration:** replace `clipboard or MacosClipboardApi()` with `clipboard` (or delete the
  `= subprocess.run` default so `MacosClipboardApi()` raises `TypeError`). All pytest tests above
  still pass because every one supplies `clipboard=FakeClipboard(...)` and every clipboard-api test
  supplies `run=...`. Real `celestia login --clipboard` then crashes or reads from `None` before the
  first poll. The VM UAT cases would catch it only when run manually; they are not in the pytest gate
  and `test-plan.md:76` still reads NOT RUN at this commit.
- **Consequence:** the default production wiring for the new feature can break while the full pytest
  suite and all 16 listed mutants stay green.
- **Disposition:** `patch` — add a CLI test that calls `main(["login", "--clipboard"], clipboard=None)`
  with `monkeypatch.setattr(cli_app, "MacosClipboardApi", lambda: fake_clipboard)` and drives
  pending → code → verified asserting the fake read count; add a unit check that
  `inspect.signature(MacosClipboardApi).parameters["run"].default is subprocess.run` (or invoke with a
  patched default) in `test_macos_clipboard_api.py`.

### F2 — Baseline clipboard read before URL open order is not pinned

- **Severity:** medium
- **Changed surface:** `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:60-63`:
  `last_seen = self._clipboard.read()` then `if isinstance(url, str) and url: self._open_authorize_url(url)`
  then `self._report(WAITING)`.
- **Impacted consumer or site:** pending start path of `WaitForLoginCodeUseCase.execute` used by
  `cli_app.py:502-507` (`open_authorize_url` calls `open_url`, `report` writes stdout).
- **Existing test evidence:** `test_wait_for_login_code_usecase.py:84-95` `_target` passes independent
  list recorders (`opens.append`, `reports.append`) and a separate `FakeClipboard`
  (`:46-55`) with no shared order log. Assertions at `:128-133`, `:226-236`, `:235`, `:358-366`,
  `:397-408` check membership/count (`opens == [URL]`, `reports == [WAITING]`, `reads == 5`), never
  that the baseline read happens before the open. CLI tests `test_cli_app.py:1916-1945`, `:1948-1965`
  likewise only observe `opens` after the run.
- **Missing verification:** an ordering assertion that the baseline `read()` finishes before
  `open_authorize_url` runs (and before the wait loop starts).
- **Demonstration:** swap lines 60 and 62 (open the browser before reading the baseline). All existing
  unit, CLI, and mutant tests still pass: read counts, open lists, reports, and runner call lists are
  unchanged. In real use, the browser opens first; if the User clicks Copy code before the baseline read
  runs, the new code becomes `last_seen` and is never sent; the helper waits until `login_timeout_min`.
- **Consequence:** a race that silently loses the code after a click ships with every test green.
- **Disposition:** `patch` — in `test_should_open_the_url_once_and_wait_when_start_returns_pending`
  make the fake clipboard and opener append to one shared `events` list (`read`, `open(url)`,
  `report(...)`) and assert `events[0] == "read"` and the open/report order from plan §1.

### F3 — Log redaction is asserted only on the `CF612` rejection path

- **Severity:** medium
- **Changed surface:** `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:50-114`
  holds the clipboard value and `code = value.strip()` (`:80`) and returns/reports/raises on verified,
  not-a-code, ended, and non-`CF612` error paths; `cli_app.py:504-506` passes the reporter into it.
- **Impacted consumer or site:** every helper outcome (`verified`, `NOT_A_CODE`, `LOGIN_ENDED`,
  non-`CF612` `FactoryError`, CLI success) and the CLI process logs/stderr.
- **Existing test evidence:**
  - `test_wait_for_login_code_usecase.py:449-469` sets `caplog.set_level(logging.DEBUG)` and asserts
    `secret not in caplog.text`, `secret not in str(raised.value)`, `secret not in reports/opens` — only
    for the `CF612` rejection (`_failure("CF612", f"refused {secret}")` at `:454`).
  - Verified-path test `:215-236`, not-a-code tests `:277-309`, login-ended `:347-366`, and non-`CF612`
    error `:411-427` take no `caplog` fixture and make no log assertion.
  - CLI success `test_cli_app.py:1916-1945` takes `capsys` but no `caplog`; `macos_clipboard_api.py`'s
    log test `test_macos_clipboard_api.py:64-79` only covers `read()` of the port, not the use case or
    CLI outcomes.
- **Missing verification:** log-exclusion assertions on the verified/success, not-a-code, login-ended,
  and generic-error paths (use case and CLI), using a code-shaped secret.
- **Demonstration:** add `logger.warning("sent %s", code)` inside `_send_code` (`:100-106`) or log
  `value` in the not-a-code branch. Pytest captures log records through its logging plugin rather than
  `capsys.err`, so the CLI success test's `captured.err == ""` (`test_cli_app.py:1939`) still passes; no
  success-path test has `caplog`. Every mutant in `report-verify-1-21.md` still survives unchanged
  except the rejection-specific ones. In a real CLI process a warning without configured handlers would
  print to stderr, but TC-1.21-02/03 do not check stderr (F4/F5).
- **Consequence:** AC 6's "logs never hold the code/clipboard value" is pinned only for one outcome.
- **Disposition:** `patch` — parametrize a redaction test over verified, not-a-code, ended, and
  non-`CF612` error answers with `caplog.set_level(logging.DEBUG)` and a code-shaped secret, asserting
  `secret not in caplog.text`, reports, exception strings, and CLI `captured.out + captured.err`.

### F4 — `TC-1.21-02` claims stderr-empty and does not check code/value absence at all

- **Severity:** medium
- **Changed surface / impacted site:** `tests/uat/testcases/TC-1.21-02-non-code-and-login-ended.md`
  Part A (non-code wait) and Part B (timeout end) — AC 3, 5, 6 observation commands.
- **Existing test evidence:**
  - Line 92 and line 140 end the verify clause with `; stderr is empty`, but no `test ! -s` command is
    in either verify block. The stderr evidence files are copied at lines 86-87
    (`tc-1.21-02-non-code.err`) and 132-133 (`tc-1.21-02-ended.err`) and never inspected.
  - Neither Part A nor Part B greps stdout, stderr, the runner log, or records for clipboard values.
    Contrast `TC-1.21-01:97` and `TC-1.21-03:97,210`, which have conditional `if grep ...; then echo
    FAIL` scans.
  - Line 78: `` `grep -q '^auth login code=' "$RUN_DIR/evidence/tc-1.21-02-waiting-calls.log"` finds
    nothing and `echo no-code-sent-ok` prints `no-code-sent-ok` `` — the only executable marker command
    is an unconditional `echo`; the "finds nothing" condition is prose, not encoded in a failing
    command (same pattern at line 142 for the timeout part).
- **Missing verification:** a runnable `test ! -s "$RUN_DIR/evidence/...err"` check for each Part, and
  a conditional `if grep ...; then echo FAIL; else echo ...; fi` scan over the Part A/B `.out`,
  `.err`, runner log, and records; plus distinct scripted clipboard values whose substring is not part
  of the fixed sentences (the current non-code value `not a code` is a substring of the expected
  sentence; the baseline `old` is not).
- **Demonstration:** a regression that prints the baseline or clipboard value to stderr on the
  non-code or timeout path, or sends a code from the non-code path while still printing the expected
  two stdout lines and leaving `calls.log` clean, passes every current `TC-1.21-02` verify line. The
  unconditional `echo no-code-sent-ok` prints its success marker regardless of the grep exit code.
- **Consequence:** AC 6 is unverified on the AC 3 and timeout-end UAT paths, and a leak to stderr is
  not caught by the case even though the Then says stderr is empty.
- **Disposition:** `patch` — add the stderr-empty checks and conditional secret scans matching
  `TC-1.21-01:97`; replace the loose `finds nothing ... echo` lines with a single conditional command
  that exits nonzero on a match; change the non-code clipboard fixture to a marker distinct from the
  sentence words so a plain `grep` can detect a leak.

### F5 — `TC-1.21-03` Part B Agent secret check is an unconditional echo and stderr-empty has no command

- **Severity:** medium
- **Changed surface / impacted site:** `tests/uat/testcases/TC-1.21-03-rejected-code-agent-refusal-and-code-path.md`
  lines 146-151 (Agent `CF201` path, AC 6).
- **Existing test evidence:**
  - Line 147 ends with `; stderr is empty` and no `test ! -s ...` command; `tc-1.21-03-agent.err`
    is copied at line 141-142 and never inspected.
  - Line 151 is the same shape as F4:
    `` `grep -q 'clipboard-secret-21' "$RUN_DIR/evidence/tc-1.21-03-agent.out" "$RUN_DIR/evidence/tc-1.21-03-agent.err" "$RUN_DIR/evidence/tc-1.21-03-runner.log"` finds nothing and `echo agent-secret-absent-ok` prints `agent-secret-absent-ok` ``.
    The exact stdout assertion at line 147 protects stdout only; the `.err` and `-runner.log` files
    have no failing command. Part A line 97 and Part C line 210 do contain the proper conditional
    `if grep ...; then echo FAIL ... else echo ...-ok; fi`.
- **Missing verification:** a conditional grep over `-agent.out`, `-agent.err`, `-runner.log` (plus
  record scan) and a `test ! -s` stderr check.
- **Demonstration:** if the Agent refusal path writes `clipboard-secret-21` to stderr or the runner
  logs the clipboard value during the refused call, stdout still equals the single refusal sentence and
  the case still prints `agent-secret-absent-ok`; `TC-1.21-03` passes.
- **Consequence:** the AC 6 Agent-caller path can leak to stderr/logs with the UAT failing to notice,
  while the Part A and Part C checks look equivalent in the report.
- **Disposition:** `patch` — replace line 151 with the `if grep ...; then echo FAIL; else echo
  agent-secret-absent-ok; fi` form and add `test ! -s "$RUN_DIR/evidence/tc-1.21-03-agent.err"`.

### F6 — `TC-1.21-04` auth-status verify command does not assert `loggedIn: true`

- **Severity:** low
- **Changed surface / impacted site:** `tests/uat/testcases/TC-1.21-04-live-copy-code.md:75-76`
  (live User case, BLOCKED).
- **Existing test evidence:** line 76 pipes the real `claude auth status --json` through `sed | tee
  "$RUN_DIR/evidence/tc-1.21-04-auth-status.json"` but has no assertion on the JSON (no `python3`
  `assert d["loggedIn"] is True`); line 74 also states `stderr is empty` with no `test ! -s` command.
  The rest of the branch is User-read/blocked by design.
- **Missing verification:** assert the saved auth-status JSON has `loggedIn: true` and stderr evidence
  is empty.
- **Demonstration:** the real `claude auth status` answering `loggedIn: false` still writes the
  evidence file and leaves the verdict to User reading; the committed verify command prints no failing
  marker.
- **Consequence:** a User-run live case could record a false PASS on the auth-status leg if read
  quickly; the helper's stdout check is still enforced.
- **Disposition:** `patch` — add `python3 -c 'import json,sys; d=json.load(open(sys.argv[1]));
  assert d.get("loggedIn") is True, d; print("live-auth-ok")' "$RUN_DIR/evidence/tc-1.21-04-auth-status.json"`
  and a `test ! -s ...err` check to line 74; keep the case BLOCKED for the User.

### F7 — Post-target UAT report cites check markers absent from the committed cases

- **Severity:** low (verification record reproducibility; not a code defect)
- **Changed surface / impacted site:** untracked main-worktree
  `.ai-aftifacts/implementation-artifacts/report-uat-1-21-r2.md` claims PASS for `TC-1.21-02` and
  `TC-1.21-03` at `56322244`, listing markers `stderr-empty-ok` (TC-02 lines 49), `no-child-ok`
  (49,63,80,100), `login-pending-ok` (62), `ended-stderr-empty-ok` (62), `agent-stderr-empty-ok` (91),
  `empty-bin-ok` (99), `code-stderr-empty-ok` (99).
- **Existing test evidence:** grep for those markers across the committed
  `tests/uat/testcases/TC-1.21-*.md` at `56322244` finds only `TC-1.21-01:73` `stderr-empty-ok`; the
  TC-02/TC-03 markers do not exist in any committed case command. `TC-1.21-03` and `TC-1.21-02` in the
  report also list checks (stderr-empty, child-gone via command) not in the case verify blocks.
- **Missing verification:** the report's checks were apparently run ad hoc and were not committed to
  the cases; a rerun of the committed case text cannot reproduce those markers.
- **Demonstration / consequence:** the UAT verdict cites checks that no committed script runs; the
  committed cases remain the weaker forms in F4/F5, so the PASS cannot be independently replayed from
  the repository.
- **Disposition:** `patch` — fold the ad hoc checks into the case files (F4/F5/F6) before recording the
  final PASS; keep the UAT verdict tied to the committed case content.

## Other findings

- `WaitForLoginCodeUseCase.__init__` accepts `monotonic` but never stores or uses it
  (`wait_for_login_code_usecase.py:36-46`); spec/plan already record this as intentional for the fixed
  constructor, not a verification gap.
- No high-severity finding: AC 1–5 and 7 each have at least one named test whose assertion would fail
  on the direct regression, and AC 6 has rejection-path coverage; the gaps above are weaker/absent
  assertions on production wiring, ordering, non-rejection logs, and UAT command shape.
