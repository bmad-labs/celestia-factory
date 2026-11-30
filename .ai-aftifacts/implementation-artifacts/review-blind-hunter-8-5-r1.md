# Blind Hunter review — Story 8.5, round 1 (`f7dafd3..282953c`)

Lens: Blind Hunter. Read the code at `282953c`, not the plan's claims. No edit was made.
Branch: `feat/8-5-auth-before-first-start`.

Gates re-run:

- `ruff format --check` → `1134 files already formatted`
- `ruff check` → `All checks passed!`
- `pytest` on the four touched test files → `67 passed`
- Runtime probes on the host: stale socket, silent listener, cwd outside a repo, no config,
  missing pinned binary, and the real `ClaudeAuthProcessApi` over a stand-in `claude`

No VM run and no full suite.

Count: **0 high, 5 medium, 7 low.**

## Findings

| # | Sev | Location | Quoted code | Fix |
| --- | --- | --- | --- | --- |
| 1 | medium | `runtime/celestia/apps/cli_app.py:295` | `runner = _runner_for(environment)` | The home is resolved before the message is answered, so `celestia auth` outside a product repo answers `CF101` and exits 2, not the state. Probed at `282953c` from `/tmp` with no `FACTORY_HOME`: `{"code":"CF101","message":"Run celestia inside the product repo: its origin remote must be a github.com repo"}`, exit 2. AC 1 is written without a `cwd`, so this breaks it for a User who types the command from their home folder. The local read needs no socket, only `home.claude_config`. Either have the shim export `FACTORY_HOME` (`installer/install.mjs:210` writes `exec <uv> … cli_app.py "$@"` with no such variable), or narrow AC 1 and the case to the product-repo `cwd` |
| 2 | medium | `runtime/celestia/apps/cli_app.py:334` | `reader = auth or ClaudeAuthProcessApi(home.claude_tools, home.claude_config)` | No test pins this pair. Every new test injects `auth`, and the one runner test injects it too, so swapping the two arguments, or passing `claude_tools(CELESTIA_ROOT)`, keeps `67 passed`. The pair is correct today: it matches the runner at `runner_app.py:372`. Add one test that builds the real API over a stand-in `claude` on a temp home; the host probe returned `CF000` / `verified` with exactly that setup |
| 3 | medium | `runtime/celestia/shared/api/impl/claude_auth_api.py:75` | `ErrorCode.UNKNOWN, "claude auth status --json did not answer; the runner log has the detail"` | On the no-runner path this message points at a log that does not exist. Probed: a `FACTORY_HOME` with no `tools/claude/2.1.308/claude` answers `{"code":"CF999","message":"claude auth status --json did not answer; the runner log has the detail"}`, exit 1, and no runner log exists to read. This is the first command on a fresh machine. `_auth_without_runner` should translate `CF999` on this path to a message naming the binary path and `celestia install-check` (a design note for `error-codes.md`'s `CF999` row, which is written for the runner) |
| 4 | medium | `tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md:64` | `print(d["code"], d["data"]["state"])` prints `CF000 verified` | The case cannot tell the local read from `control.auth`: with a runner up, `control.auth` also answers `CF000`, `verified`, exit 0, and no `CF601`. The case passes while the path it exists to prove never ran. Add `print("method" in d["data"])` → `False`; `AuthPresenter.to_data` adds `method` (`auth_presenter.py:15`) and `LoginPresenter.to_data` does not |
| 5 | medium | `tests/uat/testcases/TC-8.5-01-the-sign-in-reads-before-the-first-start.md:53` (same in `TC-8.5-02:58`, `TC-8.5-03:54`) and `runtime/celestia/apps/test_cli_app.py:198` | `export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/…}"` | Every When block exports `FACTORY_HOME`, and every unit test sets `ENVIRONMENT = {"FACTORY_HOME": "h"}`. That variable exists only inside an Agent session (`runner_commands.py:47-48`), so the User's own home resolution (`product_repo` → `git remote get-url origin` → slug) is exercised by no test and no case. Run one `celestia auth --json` with `FACTORY_HOME` unset, as the User does |
| 6 | low | `runtime/celestia/apps/cli_app.py:296` | `response = call_runner(runner, "control.auth", {})` | A runner that accepts the connection but never answers costs the full 30 s (`timings.py:74`, `RUNNER_ANSWER_TIMEOUT`) before the fallback runs. Probed with a listening socket that never replies: `30.386 s total`, then `CF612`. A crash-looping runner under launchd gives the same wait. Give `auth` a short client, as `stop` does (`cli_app.py:201`), or the first command after a crash feels hung |
| 7 | low | `runtime/celestia/apps/cli_app.py:333` → `runtime/celestia/shared/transports/cli/runner_commands.py:53` | `if not home.socket_path_fits:` | The local read needs no socket, but a longer-than-103-byte socket path answers `CF101` "The runner socket path … is longer than 103 bytes" before the status is read. `_auth_without_runner` should not require `socket_path_fits` |
| 8 | low | `runtime/celestia/apps/cli_app.py:21` | `from celestia.modules.auth.usecases.read_auth_status_usecase import ReadAuthStatusUseCase` | This is the only module use case the CLI calls directly, so the entry bypasses `AuthController`, while `modules.md:63` lists `auth.status` as one of `AuthController`'s entries and `AGENTS.md` says one controller holds every transport entry of the module. Add `AuthController.status(...)` (it needs only the use case) or record the exception in the design |
| 9 | low | `runtime/celestia/apps/test_cli_app.py:1276` | `assert "url" not in printed` | The assertion reads the top-level object; a `url` inside `data` passes, and the UAT checks `data` instead (`TC-8.5-02:70`). Say `assert "url" not in (printed.get("data") or {})`, and assert `"data" not in printed` for the refused answer |
| 10 | low | `tests/uat/testcases/TC-8.5-02-cf612-names-the-start.md:22` (same `TC-8.5-03:22`) | `pgrep -f "runner_app.py --home $FACTORY_HOME"` prints nothing | The precondition runs before any block exports `FACTORY_HOME`, and the case's own Host line mixes host commands (`tart-box`) with guest commands. Run on the host, `pgrep` cannot see the guest's runner, so "no runner serves the home" is never proved — the premise the whole case rests on. Export the three variables in the precondition and say it runs in the guest |
| 11 | low | `tests/uat/testcases/TC-8.5-01-…:22`, `TC-8.5-02-…:21`, `TC-8.5-03-…:21` | `tart-box status` prints `tart-box: factory-lab is on` | The wrapper never prints that. `~/bin/tart-box:269` prints `tart-box: $VM is running (pid …) at …`. 142 case files carry the same stale line, and run summaries `tests/uat/run/2026-11-05-09/summary.md:143` and `…2026-11-09-02/summary.md:46` already recorded it and waved it through. This is pre-existing and repo-wide; if it is fixed, fix all 142, not three |
| 12 | low | `runtime/celestia/apps/test_module_map.py:11` | `_ROW = re.compile(r"^\| ...` with four cells for a five-column table | The docstring says "as its four cells", but the table has five columns (`designs/01-project-structure/README.md:145`). The last group swallows "Controller entries \| Talks to", so the test asserts the App cell and a substring of two merged cells. Match five cells and assert `rows[0][4]` for the App cell and `rows[0][5]` for the entries, or the next column edit passes silently |

## Probes cleared

- **Dead or half-started runner.** `RunnerRpcApi.call` raises `CF601` for a missing socket, a refused
  connection, a connect timeout, a 30 s answer timeout, a cut answer, a non-JSON answer, and an answer
  longer than 1 MiB (`runner_rpc_api.py:41-57,72-92`); a runner-side `FactoryError` comes back as a
  `result` with its own code (`rpc_server.py:165-172`), so a runner that answers `CF601` also falls
  back. Probed a stale socket file and a silent listener: both answered the local read, never `CF601`.
  Only a JSON-RPC protocol `error` maps to `CF999` and skips the fallback, which is correct.
- **`pin_of`.** No config, an unreadable config and a bad `claude_code_version` all return
  `DEFAULT_PIN` (`claude_pin.py:24-45`); no crash and no `CF601`. Only a `cwd` outside a product repo
  fails, as finding 1.
- **Exit 0.** `Response.ok` → `ErrorCode.OK` → `Status.OK` → `0`; `write_line` swallows `OSError` and
  `ValueError`. Probed the real path with a stand-in `claude` that prints `loggedIn: true`:
  `{"status":"ok","code":"CF000",…,"data":{"state":"verified"}}`, exit 0.
- **`data` leak.** `Response.to_dict` adds `data` only when the status is OK (`response.py:38-44`), so
  `CF612` carries none. Probed with a seeded `registry/login.json`: `CF612`, exit 3, no `data`, no
  `http` and no `--code` in the message, and the seeded file was byte-equal after the call.
- **Stale session.** `ReadAuthStatusUseCase` passes `None` (`read_auth_status_usecase.py:30`), so
  `login_state` can only answer `verified` or `none` (`login_state.py:8-16`). The runner cannot answer
  `pending` from a dead child either: `LoginCoordinator._live` clears a session whose child this
  process did not start (`login_coordinator.py:166`). A live pending login is the only divergence
  (`pending` vs `none`), and the CLI's advice ("run `celestia start`") is then still correct, because a
  restarted runner must start a new child.
- **Injection.** `main(auth=…)` reaches `_auth_without_runner` (`cli_app.py:411,299,334`); the real
  path builds `ClaudeAuthProcessApi(home.claude_tools, home.claude_config)`, the same pair the runner
  builds (`runner_app.py:372`), and `home.claude_tools` is the shared `~/.celestia/tools/claude`.
- **UAT commands.** `celestia auth --help`, `celestia start`, `celestia stop`, `wait_until.sh 90 2 --`
  and the pinned binary path all exist and answer as the cases say; `wait_until.sh:57` prints
  `met after <n>s (attempt k): …`. Only the `tart-box` string is wrong (finding 11).

## Named, not fixed

- The `celestia login` with no runner still answers `CF601` "run the command again in a minute"; a
  runner never appears by waiting. AC 2 sends the User to `start`, so this is out of scope, but the
  message is wrong for `login` and predates this Story.
- `FACTORY_HOME` outside `~/.celestia` also moves the Claude tools folder (`FactoryHome.claude_tools`
  uses `root.parent`), so a scratch home under `/tmp` cannot read the shared install. The runner has
  the same rule, so this is a design limit, not this diff's.
- `tests/uat/run/2026-11-10-01/product/` and `product19/` are untracked in the host tree; the layout
  note says `tests/uat/run/` exists only in the guest. They are not in the diff; keep them out of the
  commit.
