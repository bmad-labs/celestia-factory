# Verify — Story 8.5: the sign-in reads before the first start

**Verdict: FAIL.** Gate 1 (`epics.md:2137-2139`) does not hold on the machine the Story names: a
fresh machine with no Factory-owned Claude Code answers `CF999` "the runner log has the detail",
exit 1. Gate 2, 3 and 4 hold. The four required mutations all go red. The three UAT cases are fixed
and parse; they are NOT RUN (no VM in this phase).

| Item | Value |
| --- | --- |
| Branch | `feat/8-5-auth-before-first-start` |
| Head | `282953c` |
| Base | `f7dafd3` |
| Story | `epics.md:2129-2150` |
| Reviewer | verifier subagent, independent of the builder. No product code edited |
| Scratch copy | `/tmp/verify-8-5/base`, `/tmp/verify-8-5/work` |

## 1. Four gates at `282953c`

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1134 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` | `5901 passed in 366.45s` (baseline 5,901) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` (baseline 36) |

## 2. Falsification in `/tmp/verify-8-5/`

The tree was copied with `rsync -a` (no `.git`, `_input`, caches, `tests/uat/run`). Each mutation went
to the copy, ran the named test, then the original file was restored. The repo tree was never
mutated.

| # | Mutation | Test | Result |
| --- | --- | --- | --- |
| a | Delete the fallback branch `if response.error_code is ErrorCode.RUNNER_UNAVAILABLE: return _auth_without_runner(...)` in `_auth_command` | `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner` | **RED** `test_cli_app.py:1246: assert 1 == 0` (`CF601` exit 1) |
| b | Make the fallback read `registry/login.json` and answer its stale URL with the runner sentence, status OK | `test_should_answer_cf612_naming_celestia_start_and_no_url_when_auth_runs_with_no_runner_and_no_sign_in` | **RED** `test_cli_app.py:1271: assert 0 == 3` (the run would also fail `"http" not in message`) |
| c | Make the fallback read the local status even when the runner answered | `test_should_answer_from_the_runner_and_read_no_status_locally_when_a_runner_runs` | **RED** `test_cli_app.py:1298: assert 3 == 0` (`local_auth.statuses` would be 1) |
| d | Restore the design row `| `auth` | business | runner | ...` (drop `, CLI`, the `auth.status` entry) | `test_should_list_auth_as_a_runner_and_cli_module_when_the_module_map_is_read` | **RED** `test_module_map.py:35: AssertionError: assert 'runner' == 'runner, CLI'` |

Baseline before the mutations: the same four tests `4 passed in 17.46s`.

### 2.1 Mutation b, first form: a URL in a failure's `data` is not observable

A URL attached only to the refused response's `data` (`Response(CF612, message, {"url": ...})`) left
the test **green**. Cause: `runtime/celestia/utils/response.py:38-46` adds `data` to the printed
object only when the status is OK:

```python
if self.status is Status.OK:
    result["data"] = self.data
```

So the only observable leak is the message, and mutation b used the message. The test's
`assert "url" not in printed` cannot fail on its own; the `"http" not in printed["message"]` line is
what catches a leak.

### 2.2 Extra probes (not in the four required)

| Probe | Command | Result |
| --- | --- | --- |
| Reader wiring is untested | Swap `ClaudeAuthProcessApi(home.claude_tools, home.claude_config)` to `(home.claude_config, home.claude_tools)` and run `pytest test_cli_app.py -k "auth or login"` | **6 passed** — a swapped-argument defect ships green |
| Fresh machine, no pinned `claude` | `ClaudeAuthProcessApi(<missing tools>, <missing config>).status("2.1.308")` | `FactoryError CF999 exit 1 | claude auth status --json did not answer; the runner log has the detail` |
| Same, through the real CLI | `celestia auth --json` in a scratch product repo with an empty `$HOME/.celestia` | `{"status": "failed", "code": "CF999", "message": "claude auth status --json did not answer; the runner log has the detail"}`, `exit=1` |
| `login --code` with no runner | `celestia login --code 123 --json` in the same scratch repo | `{"code": "CF601", "message": "The Factory runner is not running; run the command again in a minute"}`, `exit=1` |

## 3. Acceptance criteria map

| AC | Criterion | Proof | Kind | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `epics.md:2137-2139` — no runner: reads the state, exits 0, never `CF601` | `runtime/celestia/apps/test_cli_app.py:1232` (new) | new test | **GAP** |
| 2 | `epics.md:2141-2142` — no runner, no sign-in: `CF612`, names `celestia start`, no URL, no `--code` | `runtime/celestia/apps/test_cli_app.py:1253` (new); `runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py:20`; `runtime/celestia/shared/transports/cli/test_login_command.py:104` | new tests | PASS |
| 3 | `epics.md:2144-2145` — a runner answers `control.auth`; both paths agree | `runtime/celestia/apps/test_cli_app.py:1281` (new) | new test + existing test re-run | PASS |
| 4 | `epics.md:2147-2148` — the design no longer lists `auth` as runner-only | `runtime/celestia/apps/test_module_map.py:26` (new) | new test | PASS |

- **AC1 GAP.** The new test injects `FakeAuth`, so it proves the code path and not the real reader.
  The real CLI on a machine with no `~/.celestia/tools/claude/<pin>/claude` answers `CF999`, exit 1,
  and names a log that does not exist (section 2.2). The Factory installs its pinned Claude Code
  during `control.start` (`prepare_claude_code_usecase.py:47-63`), so "before the first start" on a
  fresh machine is exactly this case. `error-codes.md:52` already defines `CF607` for a missing tool
  whose remedy is `celestia install-check`.
- **AC2 PASS.** The test seeds a stale `registry/login.json`, asserts `CF612`, exit 3, `celestia
  start` in the message, no `http`, no `--code`, no `url`, the file byte-equal, and `starts == 0`.
  It cannot see a URL hidden in a refusal's `data` (section 2.1), and no such URL would be printed.
- **AC3 PASS.** The new test asserts the runner answered (`state verified` through `control.auth`) and
  the local reader ran zero times; `runtime/celestia/shared/transports/cli/test_login_command.py:93`
  proves the local sentence. The two paths share `home.claude_tools`, `home.claude_config` and
  `login_state`, so agreement follows by construction. The live agreement is UAT `TC-8.5-03`, NOT RUN.
  The existing test `test_should_print_the_login_state_when_the_user_runs_auth`
  (`test_cli_app.py:1217`) was re-run in the 5,901.
- **AC4 PASS.** `test_module_map.py` reads the design's module map and requires one `auth` row with
  `runner, CLI` and `auth.status`. The design change came in `a41289c` ("record the contract
  corrections the live run forced", clause C2), before the build, so the `bmad-correct-course` gate
  the criterion names is met.

## 4. UAT cases

| File | Scenarios | GWT two-space grep | `/Users/` `/home/` grep | `bash -n` | Cleanup |
| --- | --- | --- | --- | --- | --- |
| `TC-8.5-01-the-sign-in-reads-before-the-first-start.md` | 1 | empty, exit 1 | empty, exit 1 | 4 blocks OK | yes |
| `TC-8.5-02-cf612-names-the-start.md` | 1 | empty, exit 1 | empty, exit 1 | 4 blocks OK | yes |
| `TC-8.5-03-both-paths-agree.md` | 1 | empty, exit 1 | empty, exit 1 | 4 blocks OK | yes |

Commands run:

```sh
grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.5-*.md | grep -v '  $'   # empty
grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.5-*.md                                          # empty
grep -n 'kill-server\|send-keys' tests/uat/testcases/TC-8.5-*.md                                  # empty
```

`bash -n` ran on every fenced block (4 per file: environment, given, when, cleanup). The two
`python3 -c` checks in `TC-8.5-03` were also executed on stand-in JSON: they print `CF000 verified
True False` and `CF000 verified False False`.

### Case defects fixed in place

| Case | Defect | Fix |
| --- | --- | --- |
| 01 | Preconditions used `$CELESTIA` and `$FACTORY_HOME`, which the run exports nowhere | Added `## Environment` (bounded `$PROJECT_ROOT`, `$RUN_DIR`, `$HOME` defaults) before the preconditions |
| 01 | The Given assumed no runner instead of establishing it | The Given now runs `celestia stop` and records `pgrep` |
| 01 | "The installed runtime carries this Story" was checked with `auth --help`, which any build answers | Checks `grep -c auth_before_runner "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py"` — the file the shim runs (`installer/install.mjs:20,26`) |
| 01 | The case could pass on `control.auth` (same `CF000 verified`, exit 0, no `CF601`) | Added a Then: `"method" in data` is `False`; the runner's `AuthPresenter` carries `method`, the CLI's does not |
| 02 | The same undefined-variable and assume-no-runner defects | Same Environment block; the Given runs `celestia stop` and records `pgrep` |
| 02 | Precondition "No login waits yet" contradicts the Given, which seeds one | Replaced with the precondition the case needs: this SSH session reads `"loggedIn": false` |
| 02 | "The CLI read no login file" was checked with `cmp`, which proves no write | Reworded to "the stale login file is byte-identical after the call" |
| 02 | Cleanup read `$FACTORY_HOME` with no export, so a fresh shell sorted `/registry/login.json` | Cleanup exports the two variables |
| 03 | Same undefined-variable defect | Environment block added |
| 03 | `cat start.txt` was expected to hold `CF604`, but `plain_summary` prints only the message (`runner_commands.py:151-154`) | Runs `start --json`, keeps stderr apart, and reads `code` from the object |
| 03 | `2>&1` merged stderr into the files the case parses as JSON | Separate `*-err.txt` files for both `auth` calls |
| 03 | Shape assertions were re-checked against the real presenters | Runner `control.auth` (`AuthPresenter`, `state`, `method`, no `url`) and CLI `auth.status` (`LoginPresenter`, `state`, no `method`, no `url`) — confirmed at `modules/auth/models/presenters/auth_presenter.py:17-21` and `login_presenter.py` |

No product defect was fixed in a case. The only product defect found is F1 below; no case claims it.

## 5. Claim check

| Claim | Evidence | Verdict |
| --- | --- | --- |
| No design file changed | `git show --name-only 282953c` lists no path under `designs/` | TRUE |
| No new error code | The commit does not touch `error_codes.py`; the fallback reuses `LOGIN_REQUIRED` (`CF612`) | TRUE |
| `CF612` enum text unchanged | `diff` of `LOGIN_REQUIRED` between `f7dafd3` and `282953c` is empty: `"Claude Code is not logged in; open the printed sign-in URL, then run `celestia login --code <code>`"` | TRUE |
| `cli_app` imports no third-party module | `# dependencies = []` at `cli_app.py:3`; AST import scan gives `argparse, celestia, collections, functools, json, os, pathlib, shutil, sys, traceback, typing, uuid` — every non-`celestia` name is in `sys.stdlib_module_names` | TRUE |
| No new config key | The commit touches no config file or schema; the fallback uses existing `pin_of` (`claude_code_version`) and reads no key of its own | TRUE |
| Criterion 4 evidence | `designs/01-project-structure/README.md:141` — "`auth` (`auth.status` only, when no runner answers)"; `:148` — "`auth` | business | runner, CLI | ... CLI entry `auth.status`, which reads `ClaudeAuthApi.status` and no `registry/login.json`" | TRUE |

## 6. Findings

| id | Severity | Location | Finding |
| --- | --- | --- | --- |
| F1 | high | `runtime/celestia/apps/cli_app.py:334` | On a machine with no pinned `claude`, the local read raises `FactoryError(CF999)` and `auth` answers "the runner log has the detail", exit 1. That is Gate 1 and the Story's own premise. Answer `CF607` with `celestia install-check` (`error-codes.md:52`), and test the code and the exit status |
| F2 | high | `runtime/celestia/apps/cli_app.py:334` | Every test injects `FakeAuth`, so `ClaudeAuthProcessApi(home.claude_tools, home.claude_config)` is untested wiring: swapping the two arguments keeps 6 auth tests green |
| F3 | medium | `runtime/celestia/apps/test_cli_app.py:1253` | The "no URL" clause cannot fail through a refusal's `data` (section 2.1). A test that reads `registry/login.json` and keeps the `CF612` sentence is invisible. Prove the read from the response object or the use case, not the printed refusal |
| F4 | medium | `runtime/celestia/shared/transports/cli/login_command.py` | `celestia login --code` with no runner answers `CF601` "run the command again in a minute" and never names `celestia start`. Gate 2 says no `--code` exists before a runner |
| F5 | process | `.ai-aftifacts/implementation-artifacts/` | The plan (`spec-8-5-auth-before-first-start.md`) and the build report (`report-build-8-5.md`) do not exist. The criteria-to-test map above is therefore mine, not read from a plan |
| F6 | low | `designs/01-project-structure/modules.md:56` | The table says `LoginCoordinator` returns `LoginPresenter (state, url?)`; the code returns `AuthPresenter`, which adds `method`. Pre-existing divergence, not this Story's |

## 7. Not verified

- No VM run. `TC-8.5-01`, `-02` and `-03` are NOT RUN; this phase is gates, mutation and case review.
- The guest's real `claude auth status` output, the real `control.auth` answer, and the real
  `start` refusal are unobserved.
- The fresh-machine `CF999` was proved on this host in `/tmp/verify-8-5/`, not on the guest.

The working tree carries the three edited UAT cases; this report is the only other file written.
Nothing was committed and nothing is left running. The scratch copy under `/tmp/verify-8-5/work` has
its two mutated files restored.
