# Review 1.21 — Edge Cases Hunter (round 2)

Reviewer: `review-edge-cases-hunter-r2-s1-21`; lens: Edge Cases Hunter.  
Target: commit `a304de72`, worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21`; product `e27a3b87`, base `fa90f02f`.  
Scope: read-only review of R1–R11 fixes and UAT case fixes. No product, test, UAT, design or record edit. No VM, push or merge. One read-only Python probe (no bytecode written) checked the shape table against an ASCII-whitespace mutant.

Counts: **High 0, Medium 1, Low 2.**

## Findings

### M1 — Medium — Shape table's non-ASCII whitespace rows are stripped to empty, so an ASCII-only whitespace rule passes

- Location: `runtime/celestia/shared/domain/rules/test_login_code_shape.py:24-26`; rule under test `runtime/celestia/shared/domain/rules/login_code_shape.py:17`.
- Code:
  - `test_login_code_shape.py:24-26`:
    ```python
    ("\u00a0", False),
    ("\u2028", False),
    ("\x85", False),
    ```
  - `login_code_shape.py:12,17`: `token = text.strip()` and `and not char.isspace()`.
- Scenario: `str.strip()` removes all three standalone characters (`"\u00a0".strip() == ""`, `"\u2028".strip() == ""`, `"\x85".strip() == ""`; categories are `Zs`, `Zl`, `Cc`). Each row therefore exercises only the empty-after-strip length check, never the internal non-whitespace branch. A regression replacing `char.isspace()` with an ASCII-only set (`char not in " \t\n\r\v\f"`) passes all 25 table rows; the helper then accepts a value like `"code\u00a0part"` as code-shaped (`login_code_shape` true under the mutant), trims only its outer ends, sends `"code\u00a0part"` through `control.login code`, and the login is rejected instead of printing `The clipboard value is not a code; still waiting.` and keeping the wait. This is the exact BH10/R6 regression the added rows were meant to pin.
- Required fix: Put the characters inside a token, e.g. rows `("co\u00a0de", False)`, `("co\u2028de", False)`, `("co\x85de", False)` (optionally also `"co\u3000de"`), so `strip()` cannot remove them. Keep the existing standalone blank row for the trim-length case.

### L1 — Low — The raw-baseline skip branch is untested for a non-code baseline that leaves and returns

- Location: `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:84`; tests `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py:340-354`, `:482-517`.
- Code:
  - `wait_for_login_code_usecase.py:84`: `if value is None or value == "" or value == last_seen or value == baseline:`
  - `test_wait_for_login_code_usecase.py:344`: `mock_clipboard = FakeClipboard(["old clipboard prose"])` then the fake returns `""` on every later read.
- Scenario: The new R2 tests use code-shaped baselines (`"old-code"`, `" old-code\n"`); for those, the `baseline_code` check on line 86 already skips the raw baseline, so line 84's `value == baseline` is never needed to pass them. The only non-code-baseline test reads the baseline once and never returns to it. Removing `or value == baseline` keeps all tests green; a prose baseline (`"old clipboard prose"`) followed by another non-code value and then a return to the baseline (clipboard manager restore/undo) then prints `The clipboard value is not a code; still waiting.` for the baseline, against R2's "do not print `NOT_A_CODE` for baseline".
- Required fix: Add a test with a non-code baseline, an intervening different non-code value, a return to the exact baseline, then a new code; assert `NOT_A_CODE` is reported only for the intervening value and the new code is the only code sent.

### L2 — Low — CF601 mid-wait mapping has no regression test; only startup CF601 is pinned

- Location: `runtime/celestia/apps/cli_app.py:523-527`; tests `runtime/celestia/apps/test_cli_app.py:2260-2310`.
- Code:
  - `cli_app.py:523-525`: `except FactoryError as error:` / `if error.error_code is ErrorCode.RUNNER_UNAVAILABLE:` / `return _runner_unavailable(error.message)`
  - `test_cli_app.py:2260`, `:2285`: both tests fail on the initial `control.login start` before any wait-loop status or code call.
- Scenario: The current catch wraps the whole `use_case.execute()`, so a CF601 raised from a tick-5 `status` poll or a `code` send mid-wait is mapped to the same `celestia start`/`celestia auth` guidance with exit 1. No test sends a slow/missing runner after a pending start, so a refactor that narrows the mapping to the startup call (or wraps only the first runner call) keeps the suite green and changes the User's mid-wait failure message.
- Required fix: Add a CLI (or use-case plus CLI) test where start answers pending, then the 5th-tick status call (and optionally a code call) raises CF601; assert exit 1, the exact guidance message, no `Sign in at` leak into JSON mode, and that no further clipboard reads/sends happen after the error.

## Handled checks (no finding)

- **Baseline retry/status cadence:** unreadable baseline sleeps 1 s per retry, checks status before the 5th retry read, opens URL and reports `WAITING` only after a readable baseline; status `none`/`verified` during retry returns without opening; empty baseline lets the first new code send. `pending` on the 5th retry continues (correct by inspection).
- **Empty vs unreadable vs invalid UTF-8:** `MacosClipboardApi` returns `""` on empty success, `None` on nonzero/OSError/SubprocessError/invalid UTF-8; strict decode returns `None` for `b"\xff\xfe"`; use case skips `None`/`""` in wait and retries `None` only for baseline.
- **Baseline raw/trimmed skip (code-shaped):** raw baseline and trimmed code-shaped baseline stay skipped after intervening values; tests cover away-and-back and whitespace variants.
- **URL print/open failure/open_browser false/`--json`:** `open_url` returns `False` on OSError/nonzero; CLI prints `Sign in at <url>` before `WAITING` when `open_browser=false` or open fails; `--json` suppresses progress and URL fallback as triage R1 requires; plain login still opens once and keeps its summary; verified/ended `--json` emit one object only.
- **CF601 startup:** missing runner and slow runner map to the existing `celestia start` / `celestia auth` guidance, exit 1, zero clipboard reads; refactor is shared with plain login.
- **Shape Unicode edge rows (other categories):** Cf rows (`\u200b`, `\ufeff`, `\u202e`), Cs lone surrogate, and `\ufffd` are not stripped and do exercise the category/explicit checks; 512/513 boundary, internal ASCII whitespace/control rows hold.
- **Default clipboard wiring/falsey:** `is not None` keeps a falsey injected clipboard; default `MacosClipboardApi` construction and `run is subprocess.run` are pinned; explicit fake path works.
- **`--cancel`/plain/`--code` isolation:** conflict check runs before `_runner_for`/clipboard; plain, `--code` and `--cancel` never build/read clipboard; existing login tests unchanged.
- **Redaction/log tests:** use case and clipboard implementation import no `logging`; parametrized caplog/CLI tests cover verified, not-a-code, ended, CF612 and non-CF612 error with secret absent from caplog, reports, stdout/stderr and exception text; mutation proof in verifier report.
- **UAT fail-closed commands:** TC-1.21-01..04 Then checks are executable (`test ! -s`, conditional `if grep ... then echo FAIL`), calls-log evidence is sanitized while raw scratch assertions prove trimmed code arrival, `auth-status` asserts `loggedIn is True` and stderr empty, no unconditional `echo ok` remains on fail-closed checks.
