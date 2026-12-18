# Review 1.21 — Edge Cases Hunter (round 1)

Reviewer: `review-edge-cases-hunter-r1-s1-21`; lens: Edge Cases Hunter.  
Target: commit `56322244`, worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21`; product diff `fa90f02f..fa2473fb`.  
Scope: read-only review. No product code, test code, UAT case, design, or record touched. No VM, no push, no merge. One read-only Python probe imported `login_code_shape` from the target tree with `PYTHONDONTWRITEBYTECODE=1`.

Counts: **High 0, Medium 2, Low 3.**

## Findings

### E1 — Medium — `--clipboard` skips the existing `CF601` runner guidance

- Location: `runtime/celestia/apps/cli_app.py:464-465`, `cli_app.py:475-482`, `cli_app.py:508`; `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:51-53`.
- Code:
  - `cli_app.py:464-465`: `if arguments.clipboard:` / `return _login_clipboard(runner, config_directory, clipboard, as_object)`
  - Existing path `cli_app.py:475-482` catches `RUNNER_UNAVAILABLE` and returns `"The Factory runner is not running; run \`celestia start\`, then run \`celestia login\` again."` (or appends ``Run `celestia auth` to see the login state.`` for a slow runner).
  - Clipboard path `cli_app.py:508`: `presenter = use_case.execute()` has no equivalent catch. Use case calls `self._runner.call("control.login", params)` directly (`wait_for_login_code_usecase.py:92`) and raises `FactoryError` at `:51-53`.
- Scenario: User has a config but the runner is not started. `celestia login --clipboard` raises `CF601` from `RunnerRpcApi.call`; `main` catches it at `cli_app.py:637-639` and prints `"The Factory runner is not running; run the command again in a minute"`, exit 1. User is told to retry the command, not `celestia start`. A slow runner loses the existing ``Run `celestia auth` to see the login state.`` suffix. Plain `login`, `--code`, and `--cancel` keep the guidance, and existing test `runtime/celestia/apps/test_cli_app.py:1715-1733` requires `"celestia start" in printed["message"]`. New test `test_cli_app.py:2151-2170` locks the weaker clipboard message (`:2168`).
- Required fix: Use the same `RUNNER_UNAVAILABLE` mapping as `_auth_command:476-482` for the clipboard path (initial `start`, and preferably `status`/`code` mid-wait), preserving exit 1 and zero clipboard reads. Update `test_cli_app.py:2168` to assert `celestia start`, and add the slow-runner clipboard case asserting `celestia auth` guidance. This removes a false-pass CLI test for the existing login-flow contract.

### E2 — Medium — Invalid UTF-8 clipboard becomes `U+FFFD`, passes `login_code_shape`, and is sent as a code

- Location: `runtime/celestia/shared/api/impl/macos_clipboard_api.py:21-22`; `runtime/celestia/shared/domain/rules/login_code_shape.py:15-20`.
- Code:
  - `encoding="utf-8",`
  - `errors="replace",`
  - `login_code_shape`: `not char.isspace() and ord(char) >= 0x20 and not 0x7F <= ord(char) <= 0x9F and unicodedata.category(char) != "Cc"`
- Scenario: User copies binary or legacy-encoded text (`pbpaste` exits 0, stdout is invalid UTF-8). `subprocess.run` replaces invalid bytes with `U+FFFD` (`REPLACEMENT CHARACTER`, category `So`, not whitespace, not control). Read-only probe on target rule: `login_code_shape("\ufffd\ufffd")` returns `True`. The helper treats it as a new code-shaped value and sends it through `control.login code` instead of treating it as non-code/unreadable. Claude rejects it (`CF612`), so the helper stops with `The code was rejected; run ... again.` instead of sending nothing, keeping waiting, and reporting not-a-code. AC 3 is violated for this value class.
- Required fix: Treat undecodable clipboard bytes as unreadable: decode strictly and return `None` on `UnicodeDecodeError` (add that catch beside `SubprocessError, OSError`), or keep `errors="replace"` and reject `"\ufffd"` in `login_code_shape`. Update `runtime/celestia/shared/api/impl/test_macos_clipboard_api.py:21-27` (currently asserts `"errors": "replace"`) and add a rule/clipboard test for invalid encoding.

### E3 — Low — Hidden Unicode format and surrogate characters pass the code-shape rule

- Location: `runtime/celestia/shared/domain/rules/login_code_shape.py:15-20`.
- Code: `and unicodedata.category(char) != "Cc"` only rejects the `Cc` category; `ord` checks cover C0/C1 only.
- Scenario: Copying a visually valid code with a zero-width space (`U+200B`, category `Cf`), a BOM (`U+FEFF`, `Cf`), or bidi override (`U+202E`, `Cf`) passes shape (`login_code_shape("code\u200b") is True` on probe). The helper sends the hidden character, the child rejects it, and the login stops as rejected. `Cs` lone surrogates also pass the pure rule and would fail UTF-8 encoding later, though real `pbpaste` decoding cannot produce one. The approved design says only "no control character" and deliberately keeps the rule loose (`DQ-L1`), so this is low severity, not a plan violation.
- Required fix: Reject Unicode categories `Cf` and `Cs` (and `U+FFFD` if E2 is fixed in the rule) alongside `Cc`, then add table rows for zero-width, BOM, bidi override, and lone surrogate; tighten further only after `DQ-L1` records the real code shape.

### E4 — Low — Large clipboard values are fully captured and processed every second before the 512-character bound

- Location: `runtime/celestia/shared/api/impl/macos_clipboard_api.py:18-30`; `runtime/celestia/shared/domain/rules/login_code_shape.py:12-14`; `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:67-77`.
- Code:
  - MacosClipboardApi: `capture_output=True` then `return completed.stdout or None` with no size bound.
  - Rule: `token = text.strip()` runs before `if not 1 <= len(token) <= 512`.
  - Loop: `self._sleep(LOGIN_CLIPBOARD_POLL.total_seconds())` then `value = self._clipboard.read()` every tick.
- Scenario: Clipboard holds a 50–100 MB text document. Every second the helper spawns `pbpaste`, buffers and UTF-8 decodes the full value, calls `strip()` and compares it to `last_seen`; each read can also consume the 2 s timeout. The helper never sends the value (512 bound eventually rejects it), but CPU/memory churn is high for the whole login window, and 2 s `pbpaste` timeouts stretch the effective 1 s poll to about 3 s and the 5-tick status poll to about 15 s. `monotonic` is accepted by `WaitForLoginCodeUseCase` but never used (`wait_for_login_code_usecase.py:41`).
- Required fix: Bound clipboard capture (for example stream `Popen` and stop above a small byte cap, or return a sentinel/too-long value before full buffering), check length before copying, and if wall-clock cadence is required compute the next poll with the injected `monotonic` instead of counting sleeps. Add a large-value test.

### E5 — Low — Tests do not lock baseline-read-before-open ordering

- Location: `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py:115-133`.
- Code: `assert opens == [URL]` and `assert mock_clipboard.reads == 5`; no shared event log records whether the baseline `read()` happened before `open_authorize_url(url)`.
- Scenario: If a regression moves `self._open_authorize_url(url)` above `last_seen = self._clipboard.read()` (`wait_for_login_code_usecase.py:60-62`), all current tests still pass. The browser opens first; the User clicks Copy code immediately; the baseline read captures the new code as `last_seen` and ignores it for the rest of the wait (until login timeout). The current implementation order is correct; this is a missing test guard.
- Required fix: Have the fake clipboard and opener append to one shared event list and assert `read` (baseline) precedes `open` and `WAITING`; add this assertion to `test_should_open_the_url_once_and_wait_when_start_returns_pending`.

## Handled checks (no finding)

- Baseline/new/repeated/whitespace/512 boundary: code reads baseline once before loop and opener; repeated raw value and repeated trimmed code are deduped via `last_seen` and `sent`; white-space/control/empty/non-code values are tested; 1/512 true, 513 false.
- Status ordering/cadence: `STATUS_EVERY_TICKS = 5`; tick 5 calls `status` before clipboard read; tests count 5 reads on status-none/expired/CF201 and sleep `[1.0] * 5`.
- Stop paths: start/status/code `verified` -> exit 0; `none`/`expired`/non-pending -> `LOGIN_ENDED` exit 3; cancel/expiry stop via status; code `CF612` -> `CODE_REJECTED` exit 3 no retry; `CF201`/`CF601` on start stop before any clipboard read (message edge E1); status/code `CF201` propagates; `CF601` propagates.
- `open_browser`: opener called once on pending start URL only; no open on verified, pending-without-URL, or `open_browser=false`; CLI tests assert open open only with true and `[]` with false. Note: with `open_browser=false` or `open_url` failure, `--clipboard` prints no URL because only the five approved sentences are allowed; User must use `celestia auth`/plain `login` to see it. Accepted as spec-constrained.
- `--clipboard` conflicts/`--json`/`--code`/plain: conflict checked before `_runner_for` and clipboard; `--json` suppresses progress and prints one response object; plain/`--code` never construct or read clipboard; existing login tests unchanged.
- `pbpaste` missing/timeout/nonzero/empty: all return `None` with 2 s timeout; encoding gap is E2; invalid bytes gap is E2.
- Secrets: use case and clipboard impl import no logging; local values never enter report sentences, presenter data, exceptions (CF612 message replaced), stdout/stderr, or `registry/login.json`; existing CLI tests scan outputs, `caplog`, and login file. Non-CF612 code errors pass `response.message` verbatim (`wait_for_login_code_usecase.py:105`); current `LoginCoordinator._code` paths return fixed messages or sanitized `_said` and do not echo the code.
- Idempotent start/read: `control.login start` is called before any clipboard read and returns same pending URL or verified; already-logged-in start returns with zero clipboard reads, zero opens, zero starts; pending start opens once and waits.
- Existing login flow: plain/`--code` path unchanged; `CF612` status mapping and `CF101` conflict codes match plan; the CF601 guidance regression is E1.
