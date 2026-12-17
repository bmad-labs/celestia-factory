# Build plan: Story 1.21 — `celestia login --clipboard`

Planner report, 2026-12-17, branch `chore/close-epic-1` @ `b7bad6c4`. Plan only; no code changed.
Source: `epics.md:858-886` (7 ACs), spine AD-25 bullet `ARCHITECTURE-SPINE.md:610`, approved
correct-course `sprint-change-proposal-2026-12-17-epic-1-login-helper.md` Option 2 applied at `fad8d4d3`,
decisions 10–12 in `epic-1-close-decisions.md`. Design package is authoritative as applied:
`designs/README.md:155`, `01-project-structure/{README:145,modules:63,72,shared-domain:70,152,configuration:28}`,
`04-egress-api/macos-host.md:53-62`. No new config key, no RPC/schema change, no design edit.
No open questions. DQ-L1 (real code shape) and DQ-L2 (wrong-code child end) are live observations only.

## 1. Fixed behaviour

CLI entry: `celestia login --clipboard`. It runs where `celestia` runs. `--clipboard` with `--code` or
`--cancel` is `CF101` (exit 2). Plain `login`, `--code` and `--cancel` keep today's path; they never build or
read the clipboard.

Use case `WaitForLoginCodeUseCase` (modules/auth/usecases/wait_for_login_code_usecase.py):

1. Call `control.login {"action":"start"}` first, before any clipboard read. This is idempotent: pending
   returns the same URL; logged in returns `verified`.
   - Non-OK response raises `FactoryError(response.error_code, response.message)` (CF201 from an Agent
     stops here; `ClipboardApi.read` is never called).
   - State `verified`: return `LoginPresenter(VERIFIED, message=LOGGED_IN)`; stop; zero clipboard reads.
   - State `pending`: `url = data.get("url")`; read **baseline** once (`ClipboardApi.read()`), ignored and
     kept as `last_seen`; call injected `open_authorize_url(url)` once when `url` is non-empty (CLI callback
     applies `open_browser`); `report(WAITING)` once; enter wait.
2. Wait loop, exact order: sleep `LOGIN_CLIPBOARD_POLL` (1 s); increment tick. On every 5th tick call
   `control.login {"action":"status"}` **before** reading the clipboard:
   - `verified` → return `LoginPresenter(VERIFIED, message=LOGGED_IN)`; stop.
   - not `pending` (contract `none`, expired or cancelled) → return
     `LoginPresenter(NONE, message=LOGIN_ENDED)`; stop.
   - `pending` → continue.
   Then read `ClipboardApi.read()`:
   - `None` or equal to `last_seen` → ignore; keep waiting.
   - New value: set `last_seen`; if `login_code_shape(value)` is false → `report(NOT_A_CODE)` once for this
     value; keep waiting. Send nothing.
   - New code-shaped value: `code = value.strip()`; if `code` is in the local `sent` set → ignore (same
     value never sent twice). Add to `sent`; call `control.login {"action":"code","code":code}` once.
     - OK `verified` → return `LoginPresenter(VERIFIED, message=LOGGED_IN)`; stop. OK `pending` → keep
       waiting (`sent` prevents a repeat). OK any other state → return `LoginPresenter(NONE, LOGIN_ENDED)`.
     - `CF612` (`LOGIN_REQUIRED`, including `No login waits` / child gone) → raise
       `FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REJECTED)`; stop. Do not print the runner's message.
     - Any other non-OK response → raise `FactoryError(response.error_code, response.message)`. CF601 from
       `RunnerRpcApi.call` propagates as raised.
3. The registry is untouched by the helper. No code or clipboard value is logged, stored, or put in an
   exception message, report line, stdout, stderr, `registry/login.json` or any record. No `logging` use in
   the use case or clipboard implementation.

Exact sentences (only these five; constants in the use case):

| Constant | Text | When | Exit |
| --- | --- | --- | --- |
| `WAITING` | `Waiting for you to click Copy code…` | once when pending wait begins (progress) | — |
| `NOT_A_CODE` | `The clipboard value is not a code; still waiting.` | once per new non-code value (progress) | — |
| `LOGGED_IN` | `Claude Code is logged in.` | verified, from start or status/code | 0 |
| `CODE_REJECTED` | `The code was rejected; run \`celestia login --clipboard\` again.` | CF612 on code | 3 |
| `LOGIN_ENDED` | `The login ended.` | status state none | 3 (CF612 refused) |

Progress lines go to stdout via injected `report` (`write_line(sys.stdout, line)` in CLI); with `--json`
`report` is a no-op so stdout holds only the final response object, existing `--json` contract. Terminal
line: CLI maps VERIFIED presenter to `Response.ok(message, presenter.to_data())`; NONE presenter to
`Response(ErrorCode.LOGIN_REQUIRED, message)`; summary via existing `login_summary(response, "clipboard")`
(returns `response.message`). Raised `FactoryError` uses existing main catch: CF201 exit 3, CF601 exit 1,
CF612 exit 3, CF999 exit 1.

## 2. Files

Add:

| File | Content |
| --- | --- |
| `runtime/celestia/shared/domain/rules/login_code_shape.py` | pure rule `login_code_shape(text: str \| None) -> bool`: after `strip()`, 1–512 chars and no whitespace and no control char (`ord < 0x20`, `0x7f..0x9f`, or `unicodedata` Cc; stdlib only) |
| `runtime/celestia/shared/domain/rules/test_login_code_shape.py` | table tests: None/empty/blank, trimmed single token, 1 and 512 true, 513 false, internal space/newline/tab false, NUL/ESC/DEL false, non-code prose false |
| `runtime/celestia/shared/domain/apis/clipboard_api.py` | `ClipboardApi(Protocol)`: `read() -> str \| None` (None: empty or unreadable; never logged/stored) |
| `runtime/celestia/shared/api/impl/macos_clipboard_api.py` | `MacosClipboardApi(run=subprocess.run)`: `pbpaste`, 2 s timeout, returns None on failure/timeout/nonzero/empty, returns text unchanged; no logs |
| `runtime/celestia/shared/api/impl/test_macos_clipboard_api.py` | argv `["pbpaste"]`, timeout 2.0, text returned unchanged, empty/nonzero/OSError/TimeoutExpired → None, value not in caplog/capsys, no value stored/logged |
| `runtime/celestia/modules/auth/usecases/wait_for_login_code_usecase.py` | `WaitForLoginCodeUseCase(runner, clipboard, open_authorize_url=no-op, report=no-op, monotonic=time.monotonic, sleep=time.sleep)` + five sentence constants; §1 algorithm |
| `runtime/celestia/modules/auth/usecases/test_wait_for_login_code_usecase.py` | fake `RunnerApi` (records methods/params, scripted responses), fake `ClipboardApi` (scripted reads + read count), fake clock (`sleep` advances `monotonic`), opener/report recorders; all behaviour and secret tests |
| `tests/uat/testcases/TC-1.21-01-click-once-login.md` | VM runnable, Critical |
| `tests/uat/testcases/TC-1.21-02-non-code-and-login-ended.md` | VM runnable, High |
| `tests/uat/testcases/TC-1.21-03-rejected-code-agent-refusal-and-code-path.md` | VM runnable, High |
| `tests/uat/testcases/TC-1.21-04-live-copy-code.md` | live User case, BLOCKED for agent |

Edit:

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/constants/timings.py` | add `CLIPBOARD_READ_TIMEOUT = timedelta(seconds=2)`, `LOGIN_CLIPBOARD_POLL = timedelta(seconds=1)`, `LOGIN_STATUS_POLL = timedelta(seconds=5)` |
| `runtime/celestia/shared/domain/constants/test_timings.py` | add the three rows |
| `runtime/celestia/modules/auth/usecases/__init__.py` | export `USE_CASES = [ReadAuthStatusUseCase, WaitForLoginCodeUseCase]` (file is empty today; matches design tree and task convention) |
| `runtime/celestia/apps/cli_app.py` | login parser `--clipboard` (`action="store_true"`) + help; `--clipboard` conflicts with `--code`/`--cancel` → `CF101`; `main(..., clipboard: ClipboardApi | None = None)`; `_auth_command` / `_login_clipboard` branch: build `WaitForLoginCodeUseCase` with `_runner_for(environment)`, `clipboard or MacosClipboardApi()`, opener `lambda url: open_url(url) if open_browser(config_directory) else None`, `report=None if as_object else lambda line: write_line(sys.stdout, line)`; map presenter to response and `login_summary(response, "clipboard")`; pass `clipboard` only in this branch |
| `runtime/celestia/apps/test_cli_app.py` | CLI tests §4; fake clock via monkeypatching `cli_app.WaitForLoginCodeUseCase` with a factory injecting fake monotonic/sleep (real body), like `_stop_with_fake_clock`; monkeypatch `cli_app.open_url` to record opens (never run real `open`) |
| `tests/uat/test-plan.md` | add 1.21 harness-gate row and four index rows; run verdict only after execution |

No change: `modules/auth/auth_controller.py`, `auth_module.py`, auth models/presenters, `apps/runner_app.py`,
`shared/domain/apis/runner_api.py`, `shared/api/impl/runner_rpc_api.py`, `shared/transports/cli/login_command.py`,
config schema/`runtime/config/factory.toml`, `designs/03-ingress-api/_api.json`, `control.login` schemas,
all `designs/` files. As `auth.status`/`ReadAuthStatusUseCase` (`cli_app.py:477-506`), the CLI app composes
the use case directly; no controller method is added.

## 3. Tasks, roles and dependencies

### Builder (owns T1–T4 only)

| Task | Work | Depends on | Verify |
| --- | --- | --- | --- |
| T1 | Add `login_code_shape` + tests | — | new rule tests pass |
| T2 | Add timings constants + `ClipboardApi` + `MacosClipboardApi` + tests | — | new impl/timings tests pass; domain import rule passes |
| T3 | Add `WaitForLoginCodeUseCase` + exports + unit tests | T1, T2 | new use-case tests pass |
| T4 | Wire CLI `--clipboard`, conflicts, opener/`open_browser`, report/`--json`, exit codes, CF201; CLI tests; prove plain/`--code` untouched | T2, T3 | new CLI tests pass; existing login tests unchanged |

Builder scope and final verify:

- Builder edits only product code and beside-subject unit/CLI tests in §2 (rule, port/impl, timings, use case,
  `cli_app.py`, their tests) and the auth use-case `__init__.py` export.
- Builder runs its own local gate set: `ruff format --check`, `ruff check`, `pytest`, `node --test
  "installer/**/test_*.mjs"`. All four exit 0 is the builder's final verification target. Builder also does
  its own smell check on the diff and reports changed files, test names and gate outputs to the leader.
- Builder never edits `tests/uat/testcases/TC-1.21-*`, `tests/uat/test-plan.md`, any `tests/uat/run/` folder,
  any Story spec, or planning/design files. Builder runs no VM (`tart-box`), no UAT, and no commit, merge,
  push or branch operation. The leader dispatches the verifier and the UAT Runner session after handoff.

### Verifier / UAT Runner (after leader plan approval and builder handoff)

| Task | Owner | Work | Depends on | Verify |
| --- | --- | --- | --- | --- |
| T5 | Verifier | Write `TC-1.21-01..04` and the 1.21 rows in `tests/uat/test-plan.md` from the AC/design; check harness readiness; never edit product code | Builder handoff | cases have Given/When/Then, priority, Design Ref, `$PROJECT_ROOT`/`$RUN_DIR`, preconditions, cleanup; harness gate row states runnable vs BLOCKED |
| T6 | Verifier | Independent gate run (four commands in AGENTS §9 order); independent red-first mutation checks against §6; check AC→test map; record pre-UAT verification in Story spec `## Verification`; never edit product code | T5 | four gates exit 0; §6 mutants caught; spec records checks without claiming UAT PASS |
| T7 | Fresh UAT Runner session (dispatched by leader) | Run runnable `TC-1.21-01..03` on VM in `tests/uat/run/2026-12-17-04/` (or next free checked at run time) with `evidence/`; leave `TC-1.21-04` BLOCKED for User; never edit product code | T6 | VM start/stop done; evidence retained/redacted; observed verdicts PASS/FAIL/BLOCKED returned |
| T8 | Verifier | Record UAT results in Story spec `## Verification` (case id, PASS/FAIL/BLOCKED, run folder), case headers and `test-plan.md` verdict rows; final report; never edit product code; no commit/merge/push without leader approval | T7 | spec, test-plan and case headers match observed evidence; live case stays BLOCKED |

## 4. AC → task/test map

Tests live beside each file; names `test_should_<expected>_when_<condition>`, Arrange/Act/Assert, `target`,
`mock_<name>`. `mock_runner` / `mock_clipboard` are fakes.

| AC (`epics.md`) | Tasks | Concrete tests / files |
| --- | --- | --- |
| 1. `--clipboard`, not logged in: starts or reads login, opens URL once (`open_browser` applies), waits | T3, T4 | use-case: start pending URL → opener called once with URL, `report == [WAITING]`, later status polls open nothing; existing pending start returns same URL (idempotent read); CLI: `open_browser=false` config → monkeypatched `open_url` calls `[]`; `open_browser=true` → `[URL]` once; `--clipboard` pending prints `WAITING` and waits |
| 2. Click Copy code: reads a new clipboard value once, code-shaped sent through `control.login code`, `claude auth status` verifies, reports logged in | T3, T4 | use-case: baseline `old-code`, new `"  example-code\n"` (trimmed) → runner methods `["control.login","control.login"]`, params actions `start`, `code` with `code="example-code"`, presenter `VERIFIED` with message `LOGGED_IN`; repeated polls of same value send once. CLI with `running_runner(config, FakeAuth(logged_in=False))` + fake clipboard baseline then `example-code`: `auth.child.written == ["example-code"]`, `auth.statuses` read after code, exit 0, stdout `WAITING` line + `Claude Code is logged in.` |
| 3. Not code-shaped: sends nothing, keeps waiting, says so in plain words | T3, T4 | use-case: baseline `old`; new `not a code` → no code call, `report == [WAITING, NOT_A_CODE]`, repeated same value prints once, next code-shaped value then completes (keeps waiting); baseline code-shaped value never sent and prints nothing; `login_code_shape` table |
| 4. Claude Code rejects code (`CF612`): stops, says run `celestia login --clipboard` again | T3, T4 | use-case: fake runner returns refused `CF612` on `code` → raises `FactoryError(LOGIN_REQUIRED)` message exactly `CODE_REJECTED`, no further polls/sleeps; CLI running_runner with child refusing code → exit 3, stdout exactly `WAITING` line + `CODE_REJECTED` line, no code in stdout/stderr/caplog |
| 5. Login ends (state `none` or `verified`): helper stops | T3, T4 | use-case: start returns `verified` → presenter `LOGGED_IN`, zero clipboard reads, opener not called; status poll returns `verified` → presenter `LOGGED_IN`, stops; status poll returns `none` → presenter `NONE` message `LOGIN_ENDED`, stops; CLI verified exit 0; CLI ended exit 3 stdout `The login ended.` |
| 6. Any run: stdout/stderr/exit message/logs never hold clipboard value or code; starter learns only four outcomes; Factory Agent gets `CF201` | T3, T4, T7 | use case never logs; fake secret `clipboard-secret-CODE` absent from all report lines, exception messages, `caplog.text`; CLI code absent from `capsys.out/err`, runner logs, `registry/login.json`, no records written; exact five sentences tested; Agent caller: existing `modules/auth/test_auth_socket.py::test_should_refuse_cf201_when_an_agent_calls_the_login`; use-case fake runner start response `CF201` → raises `ROLE_NOT_ALLOWED`, clipboard reads 0; CLI fake runner `CF201` → exit 3, message `Your Role cannot use this command`, no code/value; UAT TC-1.21-01/-03 secret scans + Agent refusal |
| 7. `--clipboard` unused, or VM/container: `celestia login --code <code>` works without clipboard or file | T4, T7 | CLI test `login --code example-code` and plain `login` with fake clipboard that fails on read → clipboard reads 0, success unchanged, no file; existing 1.19 tests `test_should_verify_and_clear_the_login_when_the_user_pastes_the_code` etc. stay green; UAT TC-1.21-03 Part C runs `--code` with no `pbpaste` on PATH and no file |

## 5. Error handling and outside calls

- `ClipboardApi.read`: `None` for empty or unreadable (nonzero exit, OSError, `subprocess.TimeoutExpired`,
  other `SubprocessError`); never raises for these; value never printed, logged or stored. `pbpaste` uses
  `capture_output=True, encoding="utf-8", errors="replace", timeout=2.0, check=False`; read is only called
  by `celestia login --clipboard`, never by the runner or an Agent, and only after a pending start.
- `RunnerApi`: existing `call(method, params)` only. Methods/params: `control.login` with
  `{"action":"start"}`, `{"action":"status"}`, `{"action":"code","code":code}` (stripped token). No new RPC
  method; `_api.json`, `openrpc.json`, `control.login.schema.json`, `control.login.md` unchanged.
  Responses go through `Response.from_dict`; non-OK becomes `FactoryError(code, message)`; CF612 on code is
  replaced by fixed `CODE_REJECTED`; CF612/CF201/CF601/CF999 never echo a code or clipboard value.
- `open_authorize_url`: CLI callback calls existing `open_url(url)` only when `open_browser(config_directory)`
  is true; once per run, on pending `start` response URL; `open_url` already swallows `OSError`.
- CLI: `FactoryError` / `InputError` handled by existing `main` catches; `--clipboard` + `--code`/`--cancel`
  is `CF101` exit 2 before any runner call. `--json` suppresses progress lines; default prints only the five
  sentences plus existing error messages from refused/failed responses.
- Status `none` maps to `CF612` refused (exit 3), no new error code; rejected CF612 stays refused (exit 3);
  verified is `CF000` exit 0.

## 6. Red-first mutations (tests must catch)

1. Drop baseline ignore → baseline code-shaped test fails.
2. Drop `last_seen`/`sent` dedupe → repeated same value sent twice test fails.
3. Call opener on every status poll or before start → open-once/verified-no-open tests fail.
4. Ignore `open_browser=false` → CLI no-open test fails.
5. Print runner message / code in rejection or error → exact-sentence and secret-absence tests fail.
6. Skip status-first on 5 s tick or stop on `none` → ended test / cancel-race test fails.
7. Send raw value without trim/shape rule (`not a code`) → non-code and trimmed-code tests fail.
8. Off-by-one 512/513 or accept internal whitespace/control → table tests fail.
9. Drop `timeout=2.0` or raise on nonzero/empty → `MacosClipboardApi` tests fail.
10. Read clipboard before start or on CF201 → Agent refusal test (reads 0) fails.

## 7. Gates and UAT ownership

Gate commands (builder local gate run before handoff; Verifier T6 reruns independently; in order, from repo
root):

```
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

Design checks: none — no `_api.json`, schema, config or generated design file changes, so no renderer and no
`tools/` check required; do not edit `designs/` during build.

UAT (Verifier T5 writes cases and rows; fresh UAT Runner T7 runs VM cases; Verifier T8 records results):
Verifier updates `tests/uat/test-plan.md` harness gate (1.21 row) and index with 4 cases. Builder does not
write UAT cases, edit `test-plan.md`, create a run folder, or run VM UAT. Fresh run folder
`tests/uat/run/2026-12-17-04/` (or next free checked at run time) with `evidence/`, run scripts and
stand-ins. VM `factory-lab` via `tart-box start`, `tart-box stop` at end; never host except live User case.
Runnable cases use scratch runtime copy, run-owned `$FACTORY_HOME`, stand-in `claude` (same behaviour as
`2026-11-10-02/standin-02-claude.py`), stand-in `pbpaste` (scripted value sequence) and stand-in `open`
(logs argv) first on PATH; redact authorize URL before `tee`, never copy `registry/login.json` raw.

| Case | Scope | Verdict target |
| --- | --- | --- |
| `TC-1.21-01-click-once-login.md` | VM runnable: `--clipboard` starts pending, prints `WAITING`, opens URL once with `open_browser=true` (stand-in `open` log), baseline code-shaped ignored, new code sent once, `auth status` true, prints `Claude Code is logged in.`, exit 0, `login.json` gone, no code/clipboard value in stdout/stderr/runner log/records | run by UAT Runner T7 on VM; PASS/FAIL recorded then |
| `TC-1.21-02-non-code-and-login-ended.md` | VM runnable: Part A new non-code value prints `The clipboard value is not a code; still waiting.` once, sends no code, keeps waiting; repeated same value no second line. Part B pending login, no code, cancel or lowered `login_timeout_min` → helper exits nonzero with `The login ended.`, child gone | same |
| `TC-1.21-03-rejected-code-agent-refusal-and-code-path.md` | VM runnable: Part A stand-in refuses/ends on wrong code → helper stops, exact `The code was rejected; run \`celestia login --clipboard\` again.`, exit nonzero, no retry, code absent from logs/records; Part B Factory Agent caller gets `CF201`, no clipboard read; Part C `celestia login --code <code>` works with no `pbpaste` on PATH and no file | same |
| `TC-1.21-04-live-copy-code.md` | Live on User's Mac: real Claude Code 2.1.308, real browser, real clipboard, scratch `$FACTORY_HOME`; User runs `celestia login --clipboard`, opens page, clicks Copy code; helper reports `Claude Code is logged in.` exit 0; User records real code shape (DQ-L1) and wrong-code child behaviour (DQ-L2); no code in output | **BLOCKED** for User: needs User's real Claude sign-in, host browser and clipboard; not run in VM. Never claim PASS in plan |

## 8. Verification criteria

- Every AC in §4 maps to at least one red-first unit/CLI test and listed UAT check; new rule/impl/use-case/CLI
  tests named per conventions.
- No code or clipboard value in stdout, stderr, exception message, logs, `registry/login.json` or records
  (asserted by tests and UAT scans); only the five sentences print in default mode.
- Four gate commands pass; node tests unchanged count + pass.
- UAT cases exist with priority/design ref/preconditions/cleanup `$PROJECT_ROOT`/`$RUN_DIR`; runnable cases
  run on VM run `2026-12-17-04` after gates; live case BLOCKED for User; results recorded only from observed
  evidence.
- No design, schema, config key or RPC contract change; no commit/merge by planner. Report states what ran
  and what remains for the User.
