# Review: Story 1.21 — Verification Gap Finder (r2)

Target: worktree `verify-1-21` at `a304de72` (product `e27a3b87`, base `fa90f02f`). Lens:
Verification Gap Finder only. Read-only: no product, test, UAT, record or VM edit. I read the product
diff and all changed test files and UAT cases; I did not rerun pytest or a VM run.

## Coverage checked

AC 1-7 and R1-R11 have named tests whose assertions fail on the direct regressions I traced: default
`MacosClipboardApi` construction and default `run` (R7), baseline-read-before-open/report order (R9),
empty vs unreadable baseline and strict UTF-8 (R3/R5), 5th-retry status cadence (`reads == 5` pins
status before the retry read), CF601 missing/slow runner (R4), `--json` and `--cancel` (R11), and the
25-row shape table including `Cf`/`Cs`/`U+FFFD` (R6). Remaining gaps are below.

## Findings

### F1 — Medium: baseline clipboard value is never checked for redaction (AC 6, R10)

- **File:line / code:** `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:59`
  `baseline = self._clipboard.read()`, `:69-70` `baseline_code = ...; last_seen = baseline`;
  `runtime/celestia/apps/cli_app.py:517` passes the clipboard into the use case.
- **Gap:** every redaction test uses a generic baseline (`"old"`, `"old-code"`, `""`) and asserts only
  the new secret is absent. `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py:597-629`
  (`secret = "clipboard-secret-CODE"`, clipboard `["old", secret]`; asserts `secret` only);
  `runtime/celestia/apps/test_cli_app.py:1954-1972` (baseline `"old-code"`, asserts `secret` only);
  same at `:2091-2107`, `:2495-2510`, CLI caplog tests `:2059-2079`, `:2424-2451`, `:2519-2548`.
  `test_macos_clipboard_api.py:74-89` covers only the read port. No test puts a distinctive marker in
  the baseline and asserts it absent from `caplog.text`, stdout, stderr, reports or exception strings.
- **Required fix/test:** use a distinct baseline marker such as `baseline-secret-BASE` in the
  parametrized use-case redaction test and the CLI verified/rejected/not-a-code/ended tests; assert
  `baseline not in caplog.text`, `not in captured.out + captured.err`, `not in reports/opens`, and not
  in `str(raised.value)`. Add the unreadable-then-readable baseline path too. Mutation proof: add
  `logger.debug("baseline=%s", baseline)` in `execute`; all current pytest tests still pass because
  every caplog assertion checks only the new secret (`secret`), while the CLI logs the user's
  clipboard baseline, violating AC 6 ("logs never hold the clipboard value or the code").

### F2 — Medium: authorize-URL exclusion from logs is unpinned (design C3/C5, R1)

- **File:line / code:** `runtime/celestia/apps/cli_app.py:509-513`
  `report(f"Sign in at {url}")`; `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:71-72`
  `self._open_authorize_url(url)`. Design C3/C5: "the authorize URL ... never reaches a log or a
  record".
- **Gap:** CLI caplog test `runtime/celestia/apps/test_cli_app.py:1946-1972` runs with
  `caplog.set_level(logging.DEBUG)` and `open_browser=False` (URL printed) but line `:1972` asserts
  only `secret not in captured.out + captured.err + caplog.text`. The JSON tests `:2141-2143`,
  `:2448-2450`, `:2481-2483` assert `auth.url not in captured.out` only. Unit redaction tests
  `test_wait_for_login_code_usecase.py:627-629` assert `secret` absent from `caplog.text`, reports and
  opens, never `URL not in caplog.text`. Search for `url not in` shows only `captured.out` checks.
- **Required fix/test:** assert `auth.url not in caplog.text` in the CLI caplog tests (including the
  open-fails and `--json` paths) and `URL not in caplog.text` in the use-case param test. Mutation
  proof: add `logger.warning("sign in %s", url)` in `open_authorize_url` or before
  `_open_authorize_url`; every pytest test still passes (stdout unchanged, caplog only checks
  `secret`), while the authorize URL lands in the process log.

### F3 — Low: raw non-code baseline returning later is untested (R2)

- **File:line / code:** `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:84`
  `if value is None or value == "" or value == last_seen or value == baseline: continue`; `:86`
  `if baseline_code is not None and value.strip() == baseline_code: continue`.
- **Gap:** the R2 baseline-skip tests both use code-shaped baselines
  (`test_wait_for_login_code_usecase.py:482` `"old-code"`, `:501` `" old-code\n"`), so they exercise
  the `:86` `baseline_code` branch. The only non-code baseline test `:340-344`
  (`FakeClipboard(["old clipboard prose"])`) gets `""` on later reads (`FakeClipboard.read` at `:58`
  pops then returns `""`), never the baseline again. No test covers non-code baseline -> another
  value -> baseline returns.
- **Required fix/test:** add a test with clipboard `["old prose baseline", "new prose",
  "old prose baseline", "new-code"]` asserting `reports == [WAITING, NOT_A_CODE]` and
  `params[1] == {"action": "code", "code": "new-code"}`. Demonstration: deleting `or value == baseline`
  at `:84` passes every current test (code-shaped baselines are caught by `:86`), yet a returning
  non-code baseline prints `NOT_A_CODE` at `:89-90`, contrary to "the baseline is ignored" and R2's
  "do not print `NOT_A_CODE` for baseline".

### F4 — Low: `TC-1.21-04` secret scan is still prose, not a fail-closed check

- **File:line / code:** `tests/uat/testcases/TC-1.21-04-live-copy-code.md:77-78`
  `"— verify: the User scans ... for any part of the code: grep must find nothing; record
  secret-absent-ok only after that scan; grep -l 'client_id=' ... | wc -l prints 0"`.
- **Gap:** unlike `TC-1.21-01:98`, `TC-1.21-02:101,150`, `TC-1.21-03:99,153,213`, the secret scan has
  no executable command and `secret-absent-ok` is not produced by any command; it relies on prose.
  The `grep -l 'client_id='` part is executable, the code/clipboard absence part is not.
- **Required fix/test:** give the User a runnable fail-closed check (for example a command that reads
  the live value from `pbpaste` inside the check without writing it to evidence, or hash/compare
  the value, with a printed `secret-absent-ok` marker on success and `FAIL` otherwise), or record
  explicitly in the report that the live scan is human-only and not a command result. Keep the case
  BLOCKED for the User.

### F5 — Low: post-fix UAT report cites ad hoc checks absent from committed cases; spec/plan not updated

- **File:line / code:** `.ai-aftifacts/implementation-artifacts/report-uat-1-21-r3.md:21,27,29`
  claims `"code_challenge=" count 0` and `grep -rlE "client_id=|code_challenge="`; the executed
  script `tests/uat/run/2026-12-17-06/tc-1.21-01.sh:111-112` contains
  `grep -l 'client_id=' ... | wc -l` and `grep -l 'code_challenge=' ... | wc -l`.
- **Gap:** committed cases at `a304de72` contain only the `client_id=` scan
  (`TC-1.21-01:100`, `TC-1.21-02:152`, `TC-1.21-03:215`); `grep -n code_challenge` over
  `TC-1.21-*.md` returns nothing. `summary.md` says the run scripts "are the executed case blocks",
  but they add the `code_challenge=` check (and extra echo/exit captures) not in the case text, so a
  rerun of the committed cases prints one `0` per case, not the reported two. In addition, the
  verify tree at `a304de72` still records `TC-1.21-01..03` as `NOT RUN` in `tests/uat/test-plan.md:76,663-665`
  and `spec-1-21-login-clipboard.md:213-225,268,309` ("run `2026-12-17-06` is pending; no UAT PASS is
  claimed"), while `report-uat-1-21-r3.md` claims PASS for run `2026-12-17-06`.
- **Required fix/test:** fold the `code_challenge=` scan into the committed case commands (or drop
  the claim from the report), and update the spec `## Verification` and `test-plan.md` rows in the
  verifier commit to the observed run `2026-12-17-06` results; keep report claims tied to markers
  that the committed case text produces.
