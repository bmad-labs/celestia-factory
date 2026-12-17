# Review 1.21 — Blind Hunter, round 2

Reviewer: `review-blind-hunter-r2-s1-21`. Lens: Blind Hunter only. Target: host worktree
`/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21` at commit `a304de72`
(product `e27a3b87`, base `fa90f02f`). Read-only review; no product, test, UAT or record edits;
no VM; no push or merge.

Scope inspected: fixes R1–R11 in product `fa2473fb..e27a3b87` (`cli_app.py`, use case, clipboard
API/impl, shape rule, rule tests, CLI tests, UAT cases), UAT case/plan/spec changes at `a304de72`,
decisions #20/#21, C1–C6 design rows as applied in main, and run `2026-12-17-06` evidence for
consistency. Repo gates were not rerun by this reviewer (read-only target); verifier report records
7739 passed and 20/21 independent mutants caught.

Counts: **High 0 · Medium 0 · Low 3**.

## Findings

### 1. BH-R2-1 — Low — `MacosClipboardApi` run type still declares `str` stdout while the fix decodes bytes

- Location: `runtime/celestia/shared/api/impl/macos_clipboard_api.py:6`, `:28-30`;
  `runtime/celestia/shared/api/impl/run_fakes.py:6`, `:21`
- Quote:
  - `macos_clipboard_api.py:6`: `type Run = Callable[..., subprocess.CompletedProcess[str]]`
  - `macos_clipboard_api.py:28-30`: `try:` / `return completed.stdout.decode("utf-8")` / `except UnicodeDecodeError:`
  - `run_fakes.py:6`: `type Answer = tuple[int, str, str] | BaseException`
- Failure scenario: The R5 fix removed `encoding="utf-8"` from `subprocess.run`, so the default run
  now returns `CompletedProcess[bytes]`, and the tests pass `bytes` tuples. The `Run` contract still
  says `CompletedProcess[str]`. A future test or alternate `run` that follows the declared type
  (`CompletedProcess[str]`, as `FakeRun` still annotates) makes `completed.stdout.decode("utf-8")`
  raise an uncaught `AttributeError`; that breaks `MacosClipboardApi.read`'s "never raises for
  unreadable" contract for that caller and misleads type-aware readers. The current `FakeRun` Answer
  annotation contradicts the bytes tuples the updated tests pass.
- Required fix: Change `Run` to `Callable[..., subprocess.CompletedProcess[bytes]]` (or handle both
  `bytes` and `str`), and update `run_fakes.Answer` / `FakeRun` annotations to match `bytes` output
  or a `bytes | str` union.

### 2. BH-R2-2 — Low — `TC-1.21-03` Part C `no-clipboard-ok` cannot detect a clipboard read under `--code`

- Location: `tests/uat/testcases/TC-1.21-03-rejected-code-agent-refusal-and-code-path.md:197-198`;
  `tests/uat/test-plan.md:665`
- Quote:
  - case `:197-198`: `**And** no clipboard program was on \`PATH\` for the \`--code\` call and the clipboard stand-in was never read` /
    `... \`test ! -e "$CFUAT19_STATE/pbpaste.calls" && echo no-clipboard-ok\` ...`
  - test-plan `:665`: `Part C: \`celestia login --code paste-code-21\` verifies with no \`pbpaste\` on \`PATH\`, empty stderr, no code file and no clipboard read`
- Failure scenario: If `--code` regresses to build `MacosClipboardApi` and call `read()`, the call
  runs with `PATH="$CELESTIA_ROOT/empty-bin"`, where `pbpaste` does not exist. `subprocess.run` raises
  `FileNotFoundError` (`OSError`), `MacosClipboardApi.read` swallows it and returns `None`, the login
  still succeeds, and `$CFUAT19_STATE/pbpaste.calls` is never created because the stand-in is not on
  that `PATH`. All Part C checks still pass, including `no-clipboard-ok`, while on a real host the
  product would have read the clipboard and violated the spec boundary that `--code` never builds or
  reads the clipboard. The pytest boundary test catches this now, but the UAT assertion and test-plan
  row claim a property the case cannot observe. The added `empty-bin-ok` check only proves the empty
  directory has no `pbpaste`.
- Required fix: Add a second `--code` invocation (or a separate check) with a trapping `pbpaste`
  script first on `PATH` that writes a marker and exits nonzero; assert the marker is absent. Keep
  the existing empty-bin invocation for the VM/container AC 7 path. Otherwise narrow the case and
  test-plan wording to "works with no `pbpaste` on `PATH`" and rely on the unit test for no-read.

### 3. BH-R2-3 — Low — `TC-1.21-04` auth-status verify ignores the `claude` exit status

- Location: `tests/uat/testcases/TC-1.21-04-live-copy-code.md:76`
- Quote: `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$CELESTIA_ROOT/tools/claude/2.1.308/claude" auth status --json 2> "$FACTORY_HOME/auth-status.err" | sed -E 's#(oauth/authorize)[^ "]*#\1?<redacted>#' > "$RUN_DIR/evidence/tc-1.21-04-auth-status.json" && python3 -c '... assert d.get("loggedIn") is True ...' ... && test ! -s "$FACTORY_HOME/auth-status.err" && echo live-auth-stderr-empty-ok`
- Failure scenario: The pipeline status is `sed`'s exit status, not `claude`'s. If the pinned
  `claude auth status --json` exits nonzero but writes valid JSON with `loggedIn: true` and empty
  stderr (for example a partial failure after printing the status), `sed`, the JSON assertion and
  `test ! -s` all pass and the live case prints `live-auth-ok` / `live-auth-stderr-empty-ok`. The
  Then says the pinned command "answers `loggedIn: true`" but not that it succeeded; a failing
  auth-status command can still record the positive markers. This line is new in `a304de72` and is
  not exercised because `TC-1.21-04` is BLOCKED for the User.
- Required fix: Preserve and assert the `claude` exit status (write its stdout to a scratch file,
  check `$?` or use `set -o pipefail` in the case shell) before redacting and asserting
  `loggedIn is True`; keep the stderr-empty check.

## Checked with no finding

- **R1 URL print:** `_login_clipboard` prints `Sign in at <url>` via `report` when `open_browser`
  is false or `open_url` returns false; `open_url` returns `False` on `OSError` or nonzero exit and
  `True` on zero. Ordering is `Sign in at` then `WAITING`; successful open or `open_browser=true`
  prints no URL line. Plain login summary is unchanged. `--json` suppresses the URL line as the
  approved frozen spec and plan state ("progress lines are suppressed and stdout holds only the final
  response object"); tests pin this, so it is accepted, not a defect.
- **R2 baseline skip:** raw baseline and trimmed code-shaped baseline are skipped permanently after
  intervening values and whitespace variants; new code still sends once. No `NOT_A_CODE` for the
  baseline.
- **R3 empty vs unreadable baseline:** `""` is readable baseline and allows the next code; `None`
  retries every 1 s, checks status on every 5th retry before opening URL, and never opens/reports
  before a readable baseline. Status `verified`/`none` stop paths during retry are correct.
- **R4 CF601 guidance:** `_runner_unavailable` matches plain login; missing runner prints
  `celestia start` guidance, slow runner appends `celestia auth` suffix; exit 1, zero reads on start
  failure, no secret in messages. Both raised `FactoryError` and returned CF601 responses map.
- **R5 strict UTF-8:** `MacosClipboardApi` decodes strict UTF-8; invalid bytes return `None`;
  valid non-ASCII text returns unchanged; invalid UTF-8 is never shaped or sent.
- **R6 shape rule:** rejects `U+FFFD`, Unicode `Cc`, `Cf`, `Cs`, C0/C1 controls and whitespace;
  25-row table covers 512/513, non-ASCII valid token, NBSP, U+2028, C1, zero-width, BOM, bidi,
  surrogate, replacement char. Rule is stdlib-only.
- **R7 default/falsey clipboard:** `clipboard if clipboard is not None else MacosClipboardApi()`
  uses a falsey injected clipboard and builds the default only when `None`; `MacosClipboardApi`
  default `run` is `subprocess.run`.
- **R8 `monotonic` removed:** constructor takes `runner`, `clipboard`, callback args, `sleep` only;
  no caller/test still passes `monotonic`; sleep cadence tests remain green in the recorded gate.
- **R9 ordering:** shared event log pins baseline read before `open(url)` and `report(WAITING)`, for
  both readable and retried baselines.
- **R10 secret redaction:** use case/CLI/clipboard impl import no logging; caplog/output scans cover
  verified, not-a-code, ended, CF612 rejection and non-CF612 error, plus Agent/CF101/no-runner/
  JSON paths. Rejected CF612 replaces runner message; non-CF612 messages come from fixed/sanitized
  coordinator paths. No secret path found.
- **R11 `--cancel`/`--json`:** plain, `--code`, `--cancel` never build or read clipboard; JSON
  rejection/ended emit one object, no progress/URL/secret, exit 3, empty stderr; JSON verified
  emits one object exit 0.
- **UAT case changes:** `Sign in at <url>` redaction expectations match stand-in URL and sed
  pattern; sanitized `calls.log` evidence copies keep exact redacted line while raw scratch checks
  still assert the trimmed code reached the stand-in; stderr, conditional secret scans, no-code
  checks and `no-child-ok` are executable and fail-closed; run `2026-12-17-06` evidence is consistent
  with the committed cases (no product defect claimed).
- **No high/medium defect found** against AC 1–7, C1–C6, R1–R11 or the changed UAT assertions.
