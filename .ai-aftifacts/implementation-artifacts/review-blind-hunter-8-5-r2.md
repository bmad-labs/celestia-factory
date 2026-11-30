# Blind Hunter review — Story 8.5, round 2 (`282953c..4b81f62`)

Lens: Blind Hunter. Read the code as it stands at `4b81f62`, not the fix report's claims. Context read:
`f7dafd3..4b81f62`. No edit was made. No VM started. Recorded facts from round 1
(`review-blind-hunter-8-5-r1.md`) were checked, not trusted.

Gates re-run on the touched tests only:

- `ruff format --check` → `1134 files already formatted`
- `ruff check` → `All checks passed!`
- `pytest` on `apps/test_cli_app.py`, `modules/auth/usecases/test_read_auth_status_usecase.py`,
  `modules/auth/usecases/test_login_coordinator.py`, `shared/transports/cli/test_login_command.py`
  → `85 passed`

Probes on the host, all with a scratch `FACTORY_HOME` and the CLI run as a script:

| Probe | Answer |
| --- | --- |
| pinned `claude` missing | `CF607`, exit 3 |
| pinned `claude` present, not executable | `CF607`, exit 3 |
| pinned `claude` prints `not-json` | `CF607`, exit 3 |
| pinned `claude` prints `{}` (no `loggedIn`) | `CF607`, exit 3 |
| pinned `claude` sleeps 12 s (10 s bound) | `CF607`, exit 3, **10.2 s** |
| pinned `claude` prints `{"loggedIn": false, "authMethod": "none"}` | `CF612`, exit 3 |
| real `~/.celestia/tools/claude/2.1.308/claude` signed out, fresh `CLAUDE_CONFIG_DIR` | valid JSON `loggedIn:false`, **exit 1** → CLI answers `CF612`, not `CF607` |
| `login --code 123456`, `login`, `login --cancel`, no runner | `CF612` + "not logged in … `celestia start`", exit 3 |
| `celestia stop` with `FACTORY_HOME` set, from a cwd outside a repo | `CF101`, exit 2, stops nothing |

Count: **0 high, 1 medium, 5 low.**

## Findings

| # | Sev | Location | Quoted code | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `runtime/celestia/apps/cli_app.py:340` | `except FactoryError:` | The branch catches every reader fault and calls all of them `CF607` "run `celestia install-check` to install the pinned version". `ClaudeAuthProcessApi.status` raises the same `CF999` for four different facts (`claude_auth_api.py:73-85`): the binary cannot be spawned, the 10 s wait runs out, `claude` ran and answered nothing usable, and `claude` answered JSON without a `loggedIn` bool. Only the first is a missing tool. Probed: `not-json`, `{}` and a 12 s child all answer `CF607`, and `install-check` then reports the tool present and installs nothing — the User is sent in a circle, and the real message is dropped. A signed-out read does **not** match (2.1.308 prints valid JSON and exits 1), so the normal path is safe. Restrict the branch to the un-runnable binary — a `(home.claude_tools / pin / "claude").is_file()` guard, or a distinct code from the API for `FileNotFoundError`/`PermissionError` — and keep the API's own message for the other three |
| 2 | low | `tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md:52` (same `TC-8.5-02-…:52`) | `"$CELESTIA" stop > "$RUN_DIR/evidence/tc-8501-stop.txt" 2>&1 \|\| true` | The new line runs before any `cd "$PRODUCT_ROOT"` in that block, and `stop` builds `runner_label(repo())` (`cli_app.py:198` → `runner_commands.py:35`), which needs a product repo. Probed from a non-repo cwd with `FACTORY_HOME` set: `CF101`, exit 2, no runner stopped; `\|\| true` hides it. The line cannot make the "no runner" Given deterministic, so a leftover runner still fails the case it was added to protect. Put `cd "$PRODUCT_ROOT"` above it, as the When block already does |
| 3 | low | `tests/uat/testcases/TC-8.5-02-cf612-names-the-start.md:34` | `This SSH session reads no sign-in, so the local read has a false to report` | The check cannot fail: the guest keychain is locked to the SSH process, so `claude auth status` answers `loggedIn:false` over SSH even when the Factory is signed in (env note, `current-situation-epic-8.md:38`). The case therefore passes on a signed-in machine and proves the `CF612` branch, not the "no sign-in" Given it states. Either word the premise as "an SSH process reads false", or run the case in a GUI Terminal against a seeded signed-out config home |
| 4 | low | `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md:52` | `\| refused \| CF607 \| TOOL_CHECK_FAILED \| … install it with the printed `brew install` line … \| celestia install-check, installer \|` | `cli_app.py:341-344` now emits `CF607` from `celestia auth`, a command that row does not list, with a `celestia install-check` sentence and no `brew install` line. Code and design disagree; `AGENTS.md` says propose the design fix, never diverge silently. Propose the owner and remedy text change with `bmad-correct-course` |
| 5 | low | `runtime/celestia/apps/cli_app.py:314` | `message = auth_before_runner(LoginState.NONE)` | `login` reuses the `auth` sentence, which asserts "Claude Code is not logged in" although this path read no state. Probed: a signed-in User who pastes a code from an old page gets `CF612` "not logged in" and a code quietly dropped. Name only the missing runner for `login` ("The runner does not run; run `celestia start`, then `celestia login`"), and leave the sign-in claim to `auth` |
| 6 | low | `runtime/celestia/apps/test_cli_app.py:1309` | `auth = FakeAuth(error=FactoryError(ErrorCode.UNKNOWN, "claude auth status --json did not answer"))` | The one test of the Story's headline answer drives a hand-built `FactoryError`, and `shared/api/impl/test_claude_auth_api.py:57-72` covers a failed run, `not-json` and `no-loggedIn` but never a spawn failure. Nothing pins `except OSError` at `claude_auth_api.py:73`: delete that clause and every test stays green while the product regresses to the round-1 `CF999` dead end (probed missing binary answers `CF607` today only because of it). Add an `OSError` case to that parametrize (a `run` that raises), or make the CLI test build the real API over a scratch home |

## Questions asked, answered

- **`CF607` branch.** Catches `FactoryError` from the reader only: `pin_of` (`claude_pin.py:38-45`)
  answers `DEFAULT_PIN` on every failure, `login_state` raises nothing, so nothing else in the `try`
  reaches that clause. A signed-out read never matches it (real 2.1.308 prints valid JSON). A genuine
  bug **can** now be reported as "tool missing" — finding 1.
- **`login --code` with no runner.** Does not touch the runner path: the clause runs only on
  `RUNNER_UNAVAILABLE`, and a runner-side `FactoryError` arrives as a `result` with its own code
  (`runner_commands.py:88-92`), so a live runner answering `CF612`/`CF601` keeps its own message. A
  runner that starts between the two User calls is fine: `LOGIN_CODE_TIMEOUT = 30 s - 10 s`
  (`timings.py:120`) keeps the code answer inside the CLI's 30 s socket bound, so no accepted code is
  turned into `CF612` by a timeout. Only the message claim is wrong — finding 5.
- **`FakeAuth` that can raise.** No existing test depends on the new field: every call site is
  keyword-only in effect (`grep` over `runtime/` shows no fourth positional), `pins` is additive, and
  the raise matches the real API's `FactoryError`. The cost is the missing real-API coverage in
  finding 6.
- **The H2 test.** It asserts a stand-in recorder, not the class: `RecordingClaudeAuth.__init__(self,
  tools, config_folder)` only records the two positional values. That is still enough for the defect
  triage named, because the real class's parameter meaning is pinned by `test_claude_auth_api.py:53-54`
  (`/tools` → `/tools/2.1.308/claude`, `/config` → `CLAUDE_CONFIG_DIR`). Call-site order plus class
  semantics are both covered; no defect here.

## Round-1 claims now false

- Finding 3 (medium, no-runner `CF999` points at a runner log that does not exist): false — the path
  answers `CF607` with an `install-check` sentence.
- Finding 2 (medium, nothing pins the reader's `(home.claude_tools, home.claude_config)` pair): false —
  `test_cli_app.py:1323-1347` fails on the swapped pair (build report's mutation), and the API test
  pins the meaning of each argument.
- Finding 4 (medium, `TC-8.5-01` cannot tell the local read from `control.auth`): false — the case now
  asserts `"method" in data` is `False`.
- Finding 10 (low, preconditions run before `FACTORY_HOME` is exported, host commands mixed with guest
  ones): mostly false — an Environment block now precedes the preconditions in all three cases; the
  residue is finding 2 above.
- "Named, not fixed": "`celestia login` with no runner still answers `CF601`" is false — it answers
  `CF612`.
- Still true and unchanged: finding 5 (`FACTORY_HOME` exported by every case and unit test, so the
  User's own home resolution is untested), finding 6 (a silent listener costs 30 s), finding 7
  (`socket_path_fits` on a path that needs no socket), finding 8 (the CLI bypasses `AuthController`),
  finding 9 (`assert "url" not in printed` reads the top level), finding 11 (`tart-box: factory-lab is
  on` is not a line the wrapper prints), finding 12 (`test_module_map.py` matches four of five
  columns).
