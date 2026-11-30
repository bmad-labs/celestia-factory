# Spec 8.5 — The sign-in can be read before the first start

**Story** (`epics.md:2129-2148`, FR-44 `epics.md:104`)

As the User,
I want `celestia auth` to answer on a fresh machine,
So that I can fix the sign-in before my first `start` instead of reading a refusal.

**Acceptance criteria**

1. `epics.md:2137-2139` — **Given** no runner is running **When** `celestia auth` runs **Then** it
   answers the sign-in state from the Factory's own `claude auth status`, exits 0, and never answers
   `CF601`.
2. `epics.md:2141-2142` — **Given** no runner and no sign-in **Then** it answers `CF612` naming
   `celestia start` as the next step, which starts the runner and prints the authorize URL; no URL and
   no `--code` exist before a runner does.
3. `epics.md:2144-2145` — **Given** a runner is running **Then** it answers from `control.auth` as it
   does today, and the two paths agree on the same machine.
4. `epics.md:2147-2148` — **Given** the design change is approved by `bmad-correct-course` **Then**
   `designs/01-project-structure/README.md` no longer lists `auth` as a runner-only method.

Defect: D1 in `tests/uat/run/2026-11-10-04/summary.md:32`. Today the answer is
`The Factory runner is not running; run the command again in a minute`.

---

## Implementation Notes

### What the code does today

| Where | Code | Effect |
| --- | --- | --- |
| `runtime/celestia/apps/cli_app.py:288-290` | `response = call_runner(runner, "control.auth", {})` then `auth_summary(response)` | The only path. No fallback. |
| `runtime/celestia/shared/transports/cli/runner_commands.py:88-92` | `call_runner` catches `FactoryError` and returns `Response.failure(error.error_code, error.message)` | A dead socket becomes `CF601` (exit 1). |
| `runtime/celestia/shared/api/impl/runner_rpc_api.py:42-43`, `:69-73` | `FactoryError(ErrorCode.RUNNER_UNAVAILABLE, …)` on connect, timeout, cut answer | The `CF601` source on this path. |
| `runtime/celestia/shared/transports/cli/login_command.py:36-46` | `auth_summary` builds the sentence from `state`, `method`, `url` | Runner-shape answer only. |
| `runtime/celestia/modules/auth/usecases/login_coordinator.py:58-63` | `read()` loads the whole config, reads `registry/login.json`, returns `AuthPresenter` | Runner-only: needs a runner and a valid config. |

### Every `CF601` producer, and how the new path avoids each

| Producer | On the `auth` path? | Avoided by |
| --- | --- | --- |
| `runner_rpc_api.py:43`, `:71` raising `RUNNER_UNAVAILABLE` | Yes, through `call_runner` | `_auth_command` tests `response.error_code is ErrorCode.RUNNER_UNAVAILABLE` and replaces that answer with the local read. No `CF601` response reaches `write_line`. |
| `runner_commands.py:238` (`stop` limit message) | No | `auth` never calls `stop`. |
| `runner_commands.py:350` (`_wait_until_running`) | No | `auth` never calls `start` or launchd. |
| `macos_launchd_api.py:62`, `:71`, `:82`, `:99` | No | `auth` never touches launchd. |
| `modules/observing/usecases/record_alert_usecase.py:55` | No | Runner side; no CLI call. |
| `modules/guarding/usecases/fakes.py:50` | No | Test fake. |

The local read calls `ClaudeAuthApi.status` only (`shared/api/impl/claude_auth_api.py:62-87`), which raises
`CF999` at worst. So `auth --json` can answer `CF000`, `CF612` or `CF999`, never `CF601`.

### Decisions

- **Reuse `CF601` and `CF612`. No new code.** `CF612` keeps its `REFUSED` status, so the exit code is 3
  (`utils/error_codes.py:226-230`, `:11-16`).
- **The `CF612` message is overridden on the CLI path.** The enum message
  (`error_codes.py:229`) names a printed URL and `celestia login --code`; neither exists without a runner.
  `designs/01-project-structure/error-codes.md:57` already rules this: "`celestia auth` with no runner,
  whose message names `celestia start` because the URL exists only while the runner holds a login
  child". `test_error_codes.py` pins the enum text, unchanged.
- **The local read returns `LoginPresenter`**, not `AuthPresenter`. `designs/01-project-structure/modules.md:71`
  names it: "`ReadAuthStatusUseCase` … returns no `url` | `LoginPresenter` (`state`, `url?`)". So the local
  data is `{"state": …}`. "The two paths agree" is the login state on the same machine; `method` stays a
  runner-only field because the design's CLI shape has no slot for it. A reviewer who reads "agree" as
  "identical `data`" must reopen C2, not 8.5.
- **The fallback triggers on the transport code, not on `is_running()`.** One call covers a stopped
  runner, a stale socket file and a runner that dropped the call; a runner that answers `control.auth`
  with any other code is returned as it stands.
- **No `--code`, no URL, no login file.** The use case has no login-file dependency and starts no child;
  the answer carries no `url` key, so criterion 2 holds by structure as well as by text.

### Files and the code each touches

| File | Change |
| --- | --- |
| `runtime/celestia/modules/auth/usecases/read_auth_status_usecase.py` | **New.** `ReadAuthStatusUseCase(auth: ClaudeAuthApi, pin: str, now: Callable[[], datetime] = lambda: datetime.now(UTC))`: `execute() -> LoginPresenter`. Calls `self._auth.status(self._pin)` and maps it through `shared/domain/rules/login_state.py:login_state(status.logged_in, None, self._now())`: `VERIFIED` when signed in, else `NONE` (with no session the `now` value never decides). Reads no `registry/login.json`; starts no child; returns no `url`. The pin is a value because `ConfigRepository.load()` raises `CF604`/`CF608` on a machine that has no config yet; `celestia start` is not required for this read. |
| `runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py` | **New.** Two tests with `FakeAuth` (`modules/auth/usecases/fakes.py:27-64`). |
| `runtime/celestia/shared/transports/cli/login_command.py` | Add `AUTH_LOGGED_IN`, `AUTH_START_FOR_URL`, and `auth_before_runner(state: LoginState) -> str` below `auth_summary:36-46`. Imports `LoginState` only. `AUTH_LOGGED_IN` is "Claude Code is logged in." `AUTH_START_FOR_URL` is "Claude Code is not logged in. Run `celestia start`: it starts the runner and prints the authorize URL to open." — it names `celestia start`, holds no `http` and no `--code`. |
| `runtime/celestia/shared/transports/cli/test_login_command.py` | Two tests for `auth_before_runner`. |
| `runtime/celestia/apps/cli_app.py` | Split `_factory_home(environment)` out of `_runner_for:315-319`; `_runner_for` keeps its behaviour. `_auth_command:279-312`: on `arguments.command == "auth"`, call `control.auth`; when the answer is `RUNNER_UNAVAILABLE`, call the new `_auth_without_runner(environment, config_directory, auth)`. New `_auth_without_runner`: `_factory_home`, `auth or ClaudeAuthProcessApi(home.claude_tools, home.claude_config)`, `ReadAuthStatusUseCase(reader, pin_of(Path.cwd(), config_directory))`, then `auth_before_runner(presenter.state)`: `Response.ok(message, presenter.to_data())` on `VERIFIED`, else `Response.failure(ErrorCode.LOGIN_REQUIRED, message)`. `main:336-347` gains `auth: ClaudeAuthApi | None = None` and passes it down. New imports: `ClaudeAuthProcessApi`, `ClaudeAuthApi`, `LoginState`, `ReadAuthStatusUseCase`, `auth_before_runner`. |
| `runtime/celestia/apps/test_cli_app.py` | Three tests: criteria 1, 2 and 3. `FakeAuth` is imported at `:20`; `running_runner(config, auth)` at `:207-243`; `_login_config` at `:1210-1214`. |
| `runtime/celestia/apps/test_module_map.py` | **New.** One test: criterion 4. Reads `designs/01-project-structure/README.md` from the repo root, as `runtime/celestia/utils/test_error_codes.py:6-16` reads the error-code table. |
| `tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md` | **New.** Criterion 1. |
| `tests/uat/testcases/TC-8.5-02-cf612-names-the-start.md` | **New.** Criterion 2. |
| `tests/uat/testcases/TC-8.5-03-both-paths-agree.md` | **New.** Criterion 3. |
| `tests/uat/test-plan.md` | Three rows in section 5, after the `TC-8.3-*` rows. |

No third-party import appears, so `runtime/celestia/apps/test_app_dependencies.py` stays green with
`cli_app`'s `dependencies = []`.

### Tasks, in order

1. Branch `feat/8-5-auth-before-first-start` from `main` at `e62c732`. Leave the Story 8.3 residue alone.
   Verify: `git status --short` shows only the 8.3 files.
2. Add `ReadAuthStatusUseCase` and its tests.
   Verify: `pytest runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py`.
3. Add `auth_before_runner` and its tests.
   Verify: `pytest runtime/celestia/shared/transports/cli/test_login_command.py`.
4. Wire `cli_app` (`_factory_home`, `_auth_without_runner`, `_auth_command`, `main(auth=…)`).
   Verify: `pytest runtime/celestia/apps/test_cli_app.py -k auth`.
5. Add the module-map guard test.
   Verify: `pytest runtime/celestia/apps/test_module_map.py`.
6. Write the three UAT cases and the three test-plan rows.
7. Run the four gates below.
8. Run the UAT on the VM (§"UAT on the VM"), then record the result in a `## Verification` section at the
   end of this spec: case id, PASS/FAIL/BLOCKED, run folder. Stop the VM before the summary.
9. Run the smell check on the diff; fix what the diff created, name the rest in the build report.

### Tests, one per criterion

| Criterion | Test | File | What it pins mechanically |
| --- | --- | --- | --- |
| 1 | `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner` | `runtime/celestia/apps/test_cli_app.py` | No socket exists; `FakeAuth(logged_in=True)` injected; exit 0; `code == "CF000"`; `data["state"] == "verified"`; `auth.statuses == 1` (the fallback really read the status); `auth.starts == 0` (no child). |
| 2 | `test_should_answer_cf612_naming_celestia_start_and_no_url_when_auth_runs_with_no_runner_and_no_sign_in` | `runtime/celestia/apps/test_cli_app.py` | No socket; a stale `registry/login.json` holding a URL is seeded; `FakeAuth(logged_in=False)`; exit 3; `code == "CF612"`; `"celestia start" in message`; `"http" not in message`; `"--code" not in message`; `"url" not in printed`; the seeded file is byte-equal after the call (the login file was not read); `auth.starts == 0`. |
| 3 | `test_should_answer_from_the_runner_and_read_no_status_locally_when_a_runner_runs` | `runtime/celestia/apps/test_cli_app.py` | `running_runner(config, FakeAuth(logged_in=True))` with a local `FakeAuth(logged_in=False)` injected; the answer is `verified` and exit 0; `local_auth.statuses == 0` (the runner answer wins and no local read happens). The existing `test_should_print_the_login_state_when_the_user_runs_auth:1217-1229` keeps the runner sentence. |
| 4 | `test_should_list_auth_as_a_runner_and_cli_module_when_the_module_map_is_read` | `runtime/celestia/apps/test_module_map.py` | Exactly one row whose first cell is the `auth` module; that row's app cell is `runner, CLI` and its entries name `auth.status`. It fails if the C2 row reverts. |

Supporting unit tests:

- `test_should_answer_verified_when_claude_code_reports_a_login` and
  `test_should_answer_none_and_start_no_child_when_claude_code_reports_no_login`
  (`modules/auth/usecases/test_read_auth_status_usecase.py`): the presenter state, `auth.starts == 0`,
  no `url` in `to_data()`.
- `test_should_say_logged_in_when_the_cli_read_is_signed_in` and
  `test_should_name_celestia_start_with_no_url_or_code_when_the_cli_read_is_signed_out`
  (`shared/transports/cli/test_login_command.py`).

### Gates

From the repo root, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

No `designs/` file changes in this build, so the design render and `check_data.py` do not run. The
criteria-4 grep is recorded in the verification.

### UAT on the VM

**Harness gate.** Drive YES, observe YES for all three cases: the agent runs the real `celestia` shim,
writes `--json` output to `$RUN_DIR/evidence/`, and reads it. Cases 01 and 03 need a **GUI** session,
because the guest's Claude credential sits in the login keychain: `celestia` over SSH reports
`loggedIn: false` while the GUI session reports true (`current-situation-epic-8.md:38`). Boot with
`tart-box gui`, and type the commands in a guest Terminal through `cua-vm`; a headless
`tart-box start` cannot prove case 01.

**Preconditions.** This Story's `runtime/celestia/` and `VERSION` are on the product repo's
`origin/main`, so the `celestia` shim runs the new code. No runner:
`pgrep -f "runner_app.py --home $FACTORY_HOME"` prints nothing. `$RUN_DIR/evidence/` exists.

| Case | Command | Evidence | Proves |
| --- | --- | --- | --- |
| TC-8.5-01 | GUI Terminal: `"$CELESTIA" auth --json > "$RUN_DIR/evidence/tc-8501-auth.json"; echo $? > "$RUN_DIR/evidence/tc-8501-exit.txt"`; then `"$CELESTIA" auth > …/tc-8501-auth.txt`; premise `CLAUDE_CONFIG_DIR="$FACTORY_HOME/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" auth status --json > …/tc-8501-status.json`; `cua-vm` screenshot | `tc-8501-auth.json` (`data.state` `verified`, `code` `CF000`), `tc-8501-exit.txt` (`0`), `tc-8501-status.json` (`loggedIn true`), `tc-8501-screen.png` (the GUI session) | AC 1. Never `CF601`. |
| TC-8.5-02 | No runner, over SSH — the one guest session where the Factory credential does not read, so the same binary reports `loggedIn: false`. Seed a stale file `printf '{"url":"https://claude.com/cai/oauth/authorize?state=stale"}' > "$FACTORY_HOME/registry/login.json"; chmod 600 …`. Run `"$CELESTIA" auth --json > …/tc-8502-auth.json; echo $? > …/tc-8502-exit.txt`; `cp "$FACTORY_HOME/registry/login.json" …/tc-8502-login-file.txt`; premise `… claude auth status --json > …/tc-8502-status.json` | `tc-8502-auth.json` (`code` `CF612`, message names `celestia start`, no `http`, no `--code`, no `data`), `tc-8502-exit.txt` (`3`), `tc-8502-login-file.txt` (the stale URL is still there, so the CLI read no login file), `tc-8502-status.json` (`loggedIn false`) | AC 2. Cleanup: delete the seeded file. |
| TC-8.5-03 | GUI. Bring a runner up **without a court**: `mkdir -p "$PRODUCT_ROOT/uat-empty-blueprint"`, then `"$CELESTIA" start "$PRODUCT_ROOT/uat-empty-blueprint"` — `StartFactoryUseCase.execute:123` refuses `CF604` on the Blueprint **before** `RequireLoginCommand:128`, and the runner stays listening. Then `"$CELESTIA" auth --json > …/tc-8503-runner.json`; `"$CELESTIA" stop > …/tc-8503-stop.txt 2>&1`; `"$CELESTIA" auth --json > …/tc-8503-local.json`; compare `data.state` into `…/tc-8503-compare.txt` (`states-agree True`) | `tc-8503-runner.json` (`data.state` and `data.method` — the `control.auth` shape), `tc-8503-local.json` (`data.state`, no `method`), `tc-8503-compare.txt`, `tc-8503-stop.txt` | AC 3. The `method` key is the observable that separates the two paths. |
| AC 4 | `grep -n "runner, CLI" "$PROJECT_ROOT/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/README.md" > "$RUN_DIR/evidence/tc-8504-module-map.txt"` | `tc-8504-module-map.txt` prints line 148, which holds `runner, CLI` and `auth.status` | No UAT case: the design file is not on the VM product's runtime path, and the guard test plus this grep settle it. |

Run 02 and 03 before 01 when the guest is signed out: both are cheap, and 01 waits for the User to
restore the Factory sign-in. If the sign-in is absent, 01 is BLOCKED (environment), as in run
`2026-11-29-08`. Restore the guest to its state before the run, and stop the VM before the summary.

### Open questions

1. **E3 — the second criterion demanded a URL and `login --code` with no runner.** Answered by the
   contract, not by 8.5: `epics.md:2142` now reads `CF612` naming `celestia start`, and
   `error-codes.md:57` says the CLI message names `celestia start` because the URL exists only while the
   runner holds a login child. Evidence: both lines. Build to that; print no URL.
2. **Is C2 applied, so criterion 4 holds before any build?** Yes. Commit `a41289c` applied C2:
   `designs/01-project-structure/README.md:141` (CLI row names `auth` (`auth.status` only)),
   `:148` (`auth` row: `runner, CLI`), `modules.md:56`, `:63`, `:71`, `03-ingress-api/user-control.md:16`,
   `:22`, `error-codes.md:57`. Criterion 4 therefore needs no new design edit. The leader writes
   `.ai-aftifacts/implementation-artifacts/correct-course-8-5-auth-cli-entry.md` as the detail-tier record:
   the AC lines (`epics.md:2147-2148`) as the boundary, the applied clause and its commit, the
   `LoginPresenter` decision (question 3), and the AD-25 sentence scope (question 5). That file is the
   leader's; the build does not edit `designs/`.
3. **`LoginPresenter` or `AuthPresenter` for the local read?** `LoginPresenter`, per `modules.md:71`.
   Agreement is `state`; `method` is runner-only. A change to that cell is a design edit and is not this
   Story's.
4. **Which guest session can read the credential?** The GUI one (`current-situation-epic-8.md:38`).
   Cases 01 and 03 use `tart-box gui` and `cua-vm`; case 02 can use SSH, where the same binary reports
   `loggedIn: false`.
5. **An Agent can run `celestia auth` with no runner and get the state.** No caller binding exists
   without the socket, and the answer holds no secret: `state` only, no URL, no token. `modules.md:58`
   says "The User's shell is the only caller: an Agent gets `CF201`" — that sentence governs the login
   protocol (`control.auth`, `control.login`), which still refuses an Agent at
   `modules/auth/test_auth_socket.py:73`. The optional clarification belongs in the leader's proposal
   file; it blocks nothing.
6. **What if the Factory's `claude` binary is missing or prints no state?** `ClaudeAuthApi.status` raises
   `CF999` with "the runner log has the detail" (`claude_auth_api.py:73-87`). No runner means no such log.
   No AC covers this; see Deferred.

---

## Deferred

- The `CF999` sentence on the CLI path names a runner log that does not exist. A later Story should name
  `celestia install-check` for a missing Factory Claude Code. Reason: no AC in 8.5, and the message is
  shared with the runner's own answer.
- `celestia auth` waits up to `CLAUDE_AUTH_STATUS_TIMEOUT` (10 s, `timings.py:104`) with no progress line,
  under NFR-7's 5 s rule. Both paths share the wait today; 8.5 changes neither. Reason: pre-existing, and
  out of this Story's ACs.

## Verification

Gates at `37f0447`: `ruff format --check` 1134 files already formatted, `ruff check` all checks passed,
`pytest` **5909 passed**, `node --test` **36 pass, 0 fail** (`report-verify-8-5-final.md`).

UAT on `factory-lab` with the window up (`tart-box gui`), run `tests/uat/run/2026-11-30-03/`. Each case ran
in a GUI Terminal, because only that security session can open the login keychain:

| Case | Result | The observation |
| --- | --- | --- |
| `TC-8.5-01` | PASS | no runner: `CF000`, `data.state` `verified`, exit 0, plain line "Claude Code is logged in.", no `CF601`, no `method` key |
| `TC-8.5-02` | PASS | scratch home with the pinned binary and an empty config: `CF612`, exit 3, "…Run `celestia start`: it starts the runner and prints the authorize URL to open.", no URL, no `--code`, and the stale `registry/login.json` byte-equal after the call |
| `TC-8.5-03` | PASS | runner `control.auth` and the CLI read both `verified`; the runner shape carries `method`, the local shape does not; `states-agree True` |

Not observed live: the `CF607` branch (the guest always holds the pinned binary), `start`'s own install step,
and any machine without a signed-in Factory. All three are pinned by unit tests.

The deploy that ran this Story is the product's `origin/main` at `26ab0dd`, which also dropped the last
tracked `.pyc` from the deployed runtime.
