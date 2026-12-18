# Review 1.21 — Blind Hunter, round 1

Reviewer: `review-blind-hunter-r1-s1-21`. Lens: Blind Hunter only. Target: commit `56322244` in worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21` (product commit `fa2473fb`, base `fa90f02f`). Read-only review; no product, test, UAT or record edits; no VM.

Diff inspected: product diff `fa90f02f..fa2473fb` (12 code/test files plus builder report), target UAT/spec/verifier files at `56322244`.

Counts: **High 1 · Medium 3 · Low 9**.

## Findings

### 1. BH1 — High — The helper hides the authorize URL when `open_browser` is false or `open` fails

- Location: `runtime/celestia/apps/cli_app.py:505`, `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:61-63`, `runtime/celestia/shared/transports/cli/login_command.py:34-39`
- Quote:
  - `cli_app.py:505`: `open_authorize_url=lambda url: open_url(url) if open_browser(config_directory) else None,`
  - `wait_for_login_code_usecase.py:61-63`: `if isinstance(url, str) and url: self._open_authorize_url(url)` then `self._report(WAITING)`
- Failure scenario: The User sets `open_browser = false` and runs `celestia login --clipboard`. `control.login start` returns a pending URL. The callback does nothing, and the helper prints only `Waiting for you to click Copy code…`; it never prints the URL and never opens it. The User has no page to sign in to and waits until `login_timeout_min` ends. The same dead end occurs with `open_browser = true` when `open_url` swallows an `OSError` (for example `open` is missing or refused): plain `celestia login` still prints the URL through `login_summary`, but the helper always hides it. This violates AC 1 ("opens the URL once (as `celestia login` does; `open_browser` applies)") and `designs/01-project-structure/configuration.md:28` ("`false` leaves it for the User").
- Required fix: When the URL is not opened, print it (or fail fast with an actionable instruction to use `celestia login --code <code>`). The frozen five-sentence list excludes the URL, so resolve that spec conflict through `bmad-correct-course` or change the helper to emit the URL in the non-open path. Add a CLI test for `open_browser = false` and for a failing `open_url` that proves a usable URL reaches the User.

### 2. BH2 — Medium — The baseline code can be sent after the clipboard changes away and back, or with a whitespace variation

- Location: `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:60`, `:73-84`
- Quote:
  - `:60`: `last_seen = self._clipboard.read()`
  - `:74-76`: `if value is None or value == last_seen: continue` / `last_seen = value`
  - `:80-84`: `code = value.strip()` / `if code in sent: continue` / `sent.add(code)` / `outcome = self._send_code(code)`
- Failure scenario: Clipboard holds the baseline code `old-code` when the helper starts. The User copies prose (`value = "prose"`, prints `NOT_A_CODE`, sets `last_seen = "prose"`), then the clipboard returns to `old-code` (clipboard manager restore, undo, or User copies the old value again). `old-code` differs from `last_seen` and is not in `sent`, so the helper sends the baseline code through `control.login code`; the runner can reject it (`CF612`) and the helper stops with `code rejected` before the User copies the new code. Simpler variant: baseline is `old-code` and the clipboard later becomes ` old-code\n`; raw comparison differs, shape check passes, `code = "old-code"` is sent. `designs/04-egress-api/macos-host.md:60` says the baseline is ignored and "the first code-shaped value that differs from the baseline is sent once". The current code only skips the immediately previous raw value.
- Required fix: Keep the baseline separately (raw and trimmed code-shaped baseline) and skip it permanently; add unit tests for `old-code -> prose -> old-code -> new-code` and a whitespace variant of the baseline.

### 3. BH3 — Medium — An unreadable initial clipboard loses the baseline, so a later stale pre-existing code is treated as new

- Location: `runtime/celestia/shared/api/impl/macos_clipboard_api.py:26-30`, `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:60`, `:73-79`
- Quote:
  - `macos_clipboard_api.py:28-30`: `if completed.returncode != 0: return None` / `return completed.stdout or None`
  - `wait_for_login_code_usecase.py:60`: `last_seen = self._clipboard.read()`
- Failure scenario: `pbpaste` times out, is missing, or exits nonzero on the baseline read (returns `None`, indistinguishable from an empty clipboard). While polling, `pbpaste` recovers and returns an old code-shaped value that was already on the clipboard before the helper started. `last_seen` is `None`, so the value is treated as new and sent; the runner rejects it (`CF612`) and the helper stops with `The code was rejected` even though the User never clicked Copy code. This breaks the baseline-ignore rule and the "reads a new clipboard value once" AC.
- Required fix: Distinguish "empty" from "unreadable" in `ClipboardApi`/`MacosClipboardApi`, or keep a baseline-pending state and treat the first successful read after an unreadable baseline as the baseline (or retry baseline capture until readable). Add a test with `None` baseline followed by a stale code-shaped value.

### 4. BH4 — Medium — UAT Then checks leave secret and stderr assertions as prose, so failing behaviour can still pass the case

- Location: `tests/uat/testcases/TC-1.21-02-non-code-and-login-ended.md:78,92,94,140,142`; `tests/uat/testcases/TC-1.21-03-rejected-code-agent-refusal-and-code-path.md:79,95,147,151,193,208`; `tests/uat/testcases/TC-1.21-04-live-copy-code.md:74,78`; `tests/uat/testcases/TC-1.21-01-click-once-login.md:94`
- Quote:
  - `TC-1.21-02:92`: `... stderr is empty` (no `test ! -s` command in the verify expression)
  - `TC-1.21-02:78`: `` `grep -q '^auth login code=' ...` finds nothing and `echo no-code-sent-ok` prints `no-code-sent-ok` `` (unconditional echo; no `if grep ...; then echo FAIL`)
  - `TC-1.21-03:79`, `:147`, `:193` and `TC-1.21-04:74`: `stderr is empty` is prose only.
- Failure scenario: Have the helper write any warning or clipboard text to stderr (for example print the non-code clipboard value on the `NOT_A_CODE` path). TC-1.21-02 Part A/Part B and TC-1.21-04 state "stderr is empty" but run no `test ! -s` command; their stdout, exit and code-absence checks pass while the stderr evidence file is non-empty and holds the value. The hardcoded secret greps in TC-1.21-01/03 Parts A/C do not cover the non-code clipboard value in TC-1.21-02 or any extra diagnostic line, so AC 6 can fail and the case still passes. Likewise `grep ... finds nothing` lines are prose/unconditional rather than fail-closed checks. These are false-pass tests for AC 6.
- Required fix: Make every Then check executable and fail-closed: add `test ! -s "$RUN_DIR/evidence/...err"` to each stderr assertion, wrap every `grep ... finds nothing` in `if grep -q ...; then echo FAIL; else echo ...; fi` (or `! grep -q ... && echo ...`), and restrict `pgrep -f "claude auth login"` to the run-owned scratch path.

### 5. BH5 — Low — Truthiness check ignores a valid falsey injected `ClipboardApi`

- Location: `runtime/celestia/apps/cli_app.py:504`
- Quote: `clipboard or MacosClipboardApi(),`
- Failure scenario: A valid `ClipboardApi` implementation that is falsey (for example a fake wrapping an empty list and defining `__len__`) is passed to `main(..., clipboard=...)`; `_login_clipboard` discards it and constructs the real `MacosClipboardApi`, so tests or callers touch the host pasteboard. Dependency injection must use `is None`.
- Required fix: Use `clipboard if clipboard is not None else MacosClipboardApi()` and add a falsey fake test.

### 6. BH6 — Low — `monotonic` constructor parameter is dead code

- Location: `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:41`, `:44-48`
- Quote: `monotonic: Callable[[], float] = time.monotonic,`; the value is never stored or read anywhere in the class.
- Failure scenario: Tests inject `clock.monotonic`, but the loop never calls it; the parameter suggests a local timeout or clock bound that does not exist (the only bound is the runner's `login_timeout_min`). A future caller trusting the parameter for cancellation or testing a timeout gets no effect. This is Dead Code / Speculative Generality under AGENTS.md §10.
- Required fix: Remove the parameter from the use case and update the plan/spec signature, or actually use it for the documented timeout and add a test. If the approved signature must stay, document explicitly that it is reserved and why; do not leave a misleading no-op hook.

### 7. BH7 — Low — UAT evidence copies unredacted stand-in `calls.log` containing the code

- Location: `tests/uat/testcases/TC-1.21-01-click-once-login.md:66`; `tests/uat/testcases/TC-1.21-03-rejected-code-agent-refusal-and-code-path.md:76,89,188,259`
- Quote:
  - `TC-1.21-03:76`: `cp "$CFUAT19_STATE/calls.log" "$RUN_DIR/evidence/tc-1.21-03-calls.log"`
  - `TC-1.21-03:259`: `log(f"auth login code={code}")`
- Failure scenario: The test cases state that evidence is redacted, and the live case forbids saving the code. A synthetic value is currently used, but reusing the stand-in with a real value would write the code verbatim to the run evidence directory and contradict the Story's secret-handling discipline. `TC-1.21-01:66` has the same copy with `example-code-21`.
- Required fix: Copy only a redacted observation or record a non-secret property (for example `code_received=yes`, length, or a hash); never copy the raw code value into `evidence/`.

### 8. BH8 — Low — CLI test does not cover `--cancel` leaving the clipboard untouched

- Location: `runtime/celestia/apps/test_cli_app.py:2173-2204`; boundary in `.ai-aftifacts/implementation-artifacts/spec-1-21-login-clipboard.md:46`
- Quote: `test_should_leave_plain_and_code_login_untouched...` runs only `["login"]` and `["login", "--code", "example-code"]`.
- Failure scenario: The spec boundary says "Plain `login`, `--code` and `--cancel` never build or read the clipboard." A later refactor that builds `MacosClipboardApi` for `--cancel` would not be caught by this test; the test name and AC 7 coverage claim are wider than the exercised paths.
- Required fix: Add a `["login", "--cancel"]` call with the same fake clipboard and assert `clipboard.reads == 0` and no `pbpaste` invocation.

### 9. BH9 — Low — `--json` tests cover only the verified success path, not progress suppression on rejection or ended

- Location: `runtime/celestia/apps/test_cli_app.py:2028-2057`
- Quote: The only `--json` clipboard test asserts one JSON line and `printed["data"] == {"state": "verified"}`.
- Failure scenario: A regression that emits `WAITING` or `NOT_A_CODE` to stdout on `CF612` rejection or `none` under `--json` would not be caught; AC/spec says with `--json` progress lines are suppressed and stdout holds only the final response object for all outcomes.
- Required fix: Add rejected and login-ended `--json` CLI tests asserting exactly one JSON object on stdout and no progress sentences.

### 10. BH10 — Low — Shape table misses the C1/Unicode whitespace and control branches

- Location: `runtime/celestia/shared/domain/rules/test_login_code_shape.py:6-25`
- Quote: Rows cover `nul`, `escape`, `del`, ASCII tab/newline/space, but no `\x80`–`\x9f` C1 control, no non-ASCII whitespace such as `\u00a0`, and no non-ASCII `Cc` character.
- Failure scenario: The table covers only ASCII whitespace (` `, `\t`, `\n`) and one ASCII control (`\x7f`). A regression that replaces `char.isspace()` with an ASCII-only set, or narrows the C1 range above `\x7f` so `\x85` is accepted, still passes every row in this table; non-ASCII whitespace or C1 input would then pass as code-shaped and be sent. The rule claims 1–512 characters with no whitespace and no control character, not ASCII only.
- Required fix: Add fixture rows for `"\u00a0"`, `"\u2028"` and `"\x85"` asserting `False`.

### 11. BH11 — Low — Spec claims no `tests/uat/` change and names the wrong commit for the UAT cases

- Location: `.ai-aftifacts/implementation-artifacts/spec-1-21-login-clipboard.md:103`, `:183`
- Quote:
  - `:103`: `all \`designs/\` files, \`tests/uat/\`.` (under `No change:`)
  - `:183`: `**UAT cases (verifier T5, 2026-12-17, commit \`b1c1d820\`):**`
- Failure scenario: The target tree adds four `tests/uat/testcases/TC-1.21-*` files and updates `tests/uat/test-plan.md`; those were added in `79f9d1b7`, while `b1c1d820` added only the spec. A future reader following the spec cannot reconcile the file change or the commit provenance.
- Required fix: Update the non-frozen Code Map/Verification section to say UAT cases and test-plan changed and cite `79f9d1b7` (or the actual verifier commit); keep the frozen intent text untouched.

### 12. BH12 — Low — `--clipboard` no-runner error is less actionable than plain `celestia login`

- Location: `runtime/celestia/apps/cli_app.py:456-465` and `:476-482`; `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py:51-53`; `runtime/celestia/apps/test_cli_app.py:2167-2168`
- Quote:
  - Plain path `:481-482`: `message = "The Factory runner is not running; run \`celestia start\`, then run \`celestia login\` again."`
  - Clipboard test `:2168`: `assert captured.out == "The Factory runner is not running; run the command again in a minute\n"`
- Failure scenario: With no runner, plain `celestia login` tells the User to run `celestia start`; `celestia login --clipboard` propagates the generic CF601 from `RunnerRpcApi` directly through `WaitForLoginCodeUseCase`, so the User sees only "run the command again in a minute" and has no recovery step. This is an error-path regression relative to the existing login path.
- Required fix: Normalize CF601 in `_auth_command` for the clipboard path with the same `celestia start` guidance (or accept the generic message explicitly in spec and remove the inconsistency).

### 13. BH13 — Low — Verifier report has stale "Remaining" text and an overstated no-harness-defect claim

- Location: `.ai-aftifacts/implementation-artifacts/report-verify-1-21.md:124`, `:134-135`, `:139-158`
- Quote:
  - `:134-135`: `**Remaining:** T7 UAT Runner run ...`
  - `:147-153`: `No other case or harness defect found; no intended assertion changed.`
- Failure scenario: The addendum at `:137-158` itself records UAT run `2026-12-17-04` and a case fix, while the earlier Remaining paragraph still says T7 must run; and the addendum's "no other case or harness defect" claim is contradicted by the unexecuted stderr/grep assertions in BH4. A reader treats the report as verified evidence for case behavior that is not actually checked.
- Required fix: Remove or mark the stale Remaining paragraph as superseded, and list the missing executable assertions (or state they were fixed) in the addendum.

## Categories with no findings

- No high-severity product secret-leak path found in the helper, use case, `MacosClipboardApi`, CLI, or runner-log handling: the helper never logs, never puts the value in an exception, and the runner's `control.login code` path replaces `CF612` messages with fixed text. The only secret-handling issue found is UAT evidence hygiene (BH7).
- No high-severity contract break found in the normal success/verified/rejected/ended paths when `open_browser = true`, `open` succeeds, and the clipboard is readable with a stable baseline.
- No product defect found in the `_login_clipboard` mapping of verified/ended responses, the five-sentence constants, or the `--clipboard`/`--code`/`--cancel` conflict rejection.
