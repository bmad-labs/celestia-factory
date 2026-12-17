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
  `strip()`, 1–512 characters, no whitespace, no control char (`ord < 0x20`, `0x7f..0x9f` or Unicode `Cc`);
  standard library only (`unicodedata`).
- `runtime/celestia/shared/domain/apis/clipboard_api.py` — `ClipboardApi` port: `read() -> str | None`.
- `runtime/celestia/shared/api/impl/macos_clipboard_api.py` — `MacosClipboardApi(run=subprocess.run)`:
  `pbpaste`, 2 s timeout (`CLIPBOARD_READ_TIMEOUT`), returns text unchanged or `None` on empty, nonzero,
  `OSError` or `SubprocessError`; no logs.
- `runtime/celestia/shared/domain/constants/timings.py` — `CLIPBOARD_READ_TIMEOUT` (2 s),
  `LOGIN_CLIPBOARD_POLL` (1 s), `LOGIN_STATUS_POLL` (5 s).
- `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py` —
  `WaitForLoginCodeUseCase(runner, clipboard, open_authorize_url=no-op, report=no-op,
  monotonic=time.monotonic, sleep=time.sleep)` and the five sentence constants; calls `control.login`
  `start`, `status`, `code` through `RunnerApi`.
- `runtime/celestia/modules/auth/usecases/__init__.py` — `USE_CASES = [ReadAuthStatusUseCase,
  WaitForLoginCodeUseCase]`.
- `runtime/celestia/apps/cli_app.py` — `login --clipboard` parser flag and help; `CF101` conflict check
  before `_runner_for`; `_login_clipboard` builds the use case with `_runner_for(environment)` and
  `MacosClipboardApi`, opener applying `open_browser`, `report` writing progress to stdout or `None` with
  `--json`; presenter mapped to `Response` and `login_summary(response, "clipboard")`; `main(...,
  clipboard=None)`.
- Tests beside subjects: `test_login_code_shape.py`, `test_macos_clipboard_api.py`,
  `test_wait_for_login_code_usecase.py`, `test_cli_app.py`, `test_timings.py`.

No change: `modules/auth/auth_controller.py`, `auth_module.py`, auth models/presenters,
`apps/runner_app.py`, `RunnerApi` / `RunnerRpcApi`, `shared/transports/cli/login_command.py`, config
schema and `runtime/config/factory.toml`, `designs/03-ingress-api/_api.json`, `control.login` schemas,
all `designs/` files, `tests/uat/`.

## Tasks & Acceptance

**Execution:**
- [x] T1 `shared/domain/rules/login_code_shape.py` + table tests (16 rows)
- [x] T2 timing constants + `ClipboardApi` + `MacosClipboardApi` + tests (7 cases) + timing rows (3)
- [x] T3 `WaitForLoginCodeUseCase` + auth use-case `__init__.py` export + unit tests (20 cases)
- [x] T4 CLI `login --clipboard` wiring, conflict `CF101`, `open_browser`, report/`--json`, exit codes,
      `CF201`/`CF601`; CLI tests (12 cases); plain/`--code` untouched proven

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
  On `pending`, `url = data.get("url")`, baseline `read()` stored as `last_seen`, opener called once when
  `url` is non-empty, then `report(WAITING)`, then the loop.
- Loop order is exact: sleep `LOGIN_CLIPBOARD_POLL`, increment tick; every 5th tick
  (`STATUS_EVERY_TICKS = int(LOGIN_STATUS_POLL // LOGIN_CLIPBOARD_POLL)`) call status before the clipboard
  read; `verified` returns `LOGGED_IN`, any other non-`pending` state returns `NONE`/`LOGIN_ENDED`; non-OK
  status raises. Then read clipboard: `None` or equal to `last_seen` ignored; a new value updates
  `last_seen`, prints `NOT_A_CODE` once and sends nothing when `login_code_shape` is false; otherwise
  `code = value.strip()`, local `sent` set prevents a resend, `control.login code` is called once.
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
- `WaitForLoginCodeUseCase.__init__` accepts `monotonic` per the approved signature but the wait loop has
  no local timeout: the runner's `login_timeout_min` is the only bound, observed through status `none`.
- Builder wrote no UAT cases, did not edit `tests/uat/test-plan.md`, ran no VM and made no independent
  verification. Verifier T5–T8 own the four `TC-1.21-*` cases, independent gate/mutant run, VM UAT and
  recording; `TC-1.21-04` (live Copy code on the User's Mac) stays BLOCKED for the User.
- Build report: `.ai-aftifacts/implementation-artifacts/report-build-1-21.md`.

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

**UAT:** not run and not written by builder. Verifier T5 writes `TC-1.21-01..04` and the 1.21 rows in
`tests/uat/test-plan.md`; UAT Runner T7 runs the runnable cases on VM `factory-lab`; T8 records results.
`TC-1.21-04` is the live Copy code case for the User and remains BLOCKED for the agent. No UAT PASS is
claimed here.

**Independent verification:** not yet run; verifier T6 owns the independent gate run, §6 mutant checks and
AC→test audit.
