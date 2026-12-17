# Build report: Story 1.21 review round 1 fixes

Branch `feat/1-21-login-clipboard`, base `56322244`. Builder rows R1–R11 from `triage-1-21-r1.md`.
R12, V1–V5 and R13 were not touched. No edit to `tests/uat/`, `designs/`, planning docs or the spec;
no VM, UAT, merge or push.

## Rows fixed

| Row | Change |
| --- | --- |
| R1 | `open_url` returns `bool` (false on `OSError` or nonzero `open` exit); `_login_clipboard` prints `Sign in at <url>` through the progress reporter before `Waiting for you to click Copy code…` when `open_browser=false` or opening fails; `--json` suppresses it. CLI/transport tests plus plain-login-open-true neighbour. |
| R2 | Use case keeps the raw baseline and its trimmed code-shaped form forever; skips both before shape/report checks; no `NOT_A_CODE` for baseline. Tests: `old-code -> prose -> old-code -> new-code` and whitespace baseline variant. |
| R3 | `ClipboardApi` and `MacosClipboardApi`: `""` for empty, `None` for failure/timeout/nonzero; use case retries an unreadable (`None`) baseline each poll before opening the URL, checking status every 5th retry and returning `LOGIN_ENDED`; empty `""` baseline waits for the first new code. Tests for unreadable baseline then old-code (event order), unreadable baseline then status none, empty baseline then new code. |
| R4 | `_runner_unavailable` shared by `_auth_command` and `_login_clipboard`: no runner names `celestia start`; slow runner appends ``Run `celestia auth` to see the login state.`` Wrapped execute raises to preserve exit 1 and zero clipboard reads. No-runner test updated; slow-runner clipboard test added. |
| R5 | `MacosClipboardApi` captures bytes and decodes UTF-8 strictly; invalid bytes return `None`, never `U+FFFD`. Tests updated to bytes; invalid-UTF-8 case added; non-ASCII valid text unchanged. |
| R6 | `login_code_shape` rejects Unicode `Cc`, `Cf`, `Cs` and `U+FFFD`; table rows added for NBSP, line separator, C1 NEL, zero-width space, BOM, bidi override, lone surrogate, replacement char, plus non-ASCII valid token. |
| R7 | `_login_clipboard` uses `clipboard if clipboard is not None else MacosClipboardApi()`; CLI tests for default construction with `clipboard=None`, falsey fake, explicit fake; `MacosClipboardApi` default `run is subprocess.run` test. |
| R8 | Removed unused `monotonic` from `WaitForLoginCodeUseCase.__init__` and test helpers; injected `sleep` kept. |
| R9 | Fake clipboard/opener/report share one `events` list; test asserts baseline `read`, then `open:URL`, then `report:WAITING`. |
| R10 | Use-case parametrized caplog test covers verified, not-a-code, ended and non-CF612 error with a code-shaped secret; CLI success, rejected, not-a-code, ended, non-CF612 error and rejected/ended JSON tests assert the secret is absent from stdout, stderr and `caplog.text`. Existing CF612 rejection redaction test kept. |
| R11 | `--cancel` added to the untouched login test with zero clipboard reads and zero constructions; `--json` rejected and ended tests assert one JSON object, exact code/message, no progress line and no URL/sign-in line. |

## Changed files (11 code/test files + this report)

- `runtime/celestia/shared/domain/rules/login_code_shape.py`, `test_login_code_shape.py`
- `runtime/celestia/shared/domain/apis/clipboard_api.py`
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py`, `test_macos_clipboard_api.py`
- `runtime/celestia/shared/transports/cli/login_command.py`, `test_login_command.py`
- `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py`, `test_wait_for_login_code_usecase.py`
- `runtime/celestia/apps/cli_app.py`, `test_cli_app.py`

New pytest cases: 31 (shape +9, clipboard API +2, transport `open_url` +1, use case +9, CLI +10).

## Gates (final tree, AGENTS section 9 order)

| Command | Result |
| --- | --- |
| `ruff format --check` | exit 0, `1197 files already formatted` |
| `ruff check` | exit 0, `All checks passed!` |
| `pytest` | exit 0, `7739 passed in 612.69s` |
| `node --test "installer/**/test_*.mjs"` | exit 0, `tests 37, pass 37, fail 0` |

Focused suite before full gates: 212 passed.

## Deliberate mutation / red-first proofs (all reverted; tree clean)

- R10: temporary warning logging of the clipboard `value` in the wait loop caused 8 redaction tests
  to fail (use-case rejection/parametrized outcomes and CLI rejection/not-a-code/error).
- R1/R7: temporary removal of the `Sign in at` print and changing `is not None` to `or` caused 5 CLI
  tests to fail (sign-in URL paths, default API, falsey fake).
- R2: temporary removal of baseline raw/trimmed skip caused both baseline tests to fail.

## Deviations / notes for verifier and leader

- No product scope beyond R1–R11. R12/V1–V5 verifier work and R13 defer untouched.
- R8 spec/plan follow-up: the non-frozen spec/plan references to the constructor still show
  `monotonic=time.monotonic`; code and tests now omit it (injected `sleep` only). Builder does not edit
  the verifier-owned spec.
- Decision #20 (print `Sign in at <url>` when not opened) and decision #21 (empty `""` vs unreadable
  `None`, retry baseline, status every 5th retry) are implemented in code and tests; leader updates
  design docs separately.
