# Verify — Story 8.5, final round

**Verdict: PASS.** All four gates pass, all four mutants go red, all four acceptance criteria hold,
and the three cases I own are fixed and parse. The case edits sit in the working tree, uncommitted,
for the leader to commit with the Story.

| Item | Value |
| --- | --- |
| Branch | `feat/8-5-auth-before-first-start` |
| Head | `37f0447` (`test(auth): pin the version the CLI reads the sign-in with`) |
| Branch commits | `282953c`, `4b81f62`, `e950830`, `37f0447`, on base `f7dafd3` |
| Inputs | `triage-8-5-r3.md`, `report-build-8-5-r3.md`, `report-build-8-5-r4.md` |
| Reviewer | same verifier subagent. No product code edited. P2, P3 and P4 fixed in the cases only |
| Scratch | `/tmp/verify-8-5-final/base`, `/tmp/verify-8-5-final/work`, `/tmp/verify-8-5-final/product` |

## 1. Four gates at `37f0447`

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1134 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` | `5909 passed in 353.99s` (baseline 5,909) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` (baseline 36) |

## 2. Falsification in `/tmp/verify-8-5-final/`

The tree was copied with `rsync -a` (no `.git`, `_input`, caches, `tests/uat/run`). Each mutation went
to the copy; the original `cli_app.py` was restored after each run. Baseline before the mutations:
the four target tests (seven parametrized cases) `7 passed in 2.14s`.

| id | Mutation | Test | Result |
| --- | --- | --- | --- |
| N1 | Put `celestia install-check` back in the `CF607` sentence | `test_should_answer_cf607_naming_celestia_start_when_auth_runs_with_no_runner_and_no_claude` | **RED** `test_cli_app.py:1322: assert 'celestia start' in "The Factory's Claude Code is not installed; run `celestia install-check` to install the pinned version."` |
| N2 | Map any `FactoryError` to `CF607` (existence no longer decides) | `test_should_answer_cf999_naming_celestia_start_when_a_present_claude_does_not_answer` | **RED** `[bad-json]` and `[timeout]`: `test_cli_app.py:1347: assert 3 == 1` |
| N3 | `login --code` answers `auth_before_runner(LoginState.NONE)` with no runner, claiming "not logged in" | `test_should_refuse_cf601_naming_celestia_start_when_login_runs_with_no_runner` | **RED** all three cases `[login] [code] [cancel]`: `test_cli_app.py:1418: assert 'not logged in' not in 'Claude Code is not logged in. Run `celestia start`…'` |
| P1 | `ReadAuthStatusUseCase(reader, pin)` → `ReadAuthStatusUseCase(reader, "9.9.9")` | `test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner` | **RED** `test_cli_app.py:1253: assert ['9.9.9'] == ['2.1.307']` |

## 3. Real CLI answers at `37f0447`

The real `cli_app.py` ran in a scratch product repo (`origin git@github.com:acme/probe.git`) with a
stand-in `~/.celestia/tools/claude/2.1.308/claude`:

| Machine | Command | Answer | Exit |
| --- | --- | --- | --- |
| Signed in | `celestia auth --json` | `CF000`, `data.state` `verified`, "Claude Code is logged in." | 0 |
| Signed out | `celestia auth --json` | `CF612`, "… Run `celestia start`: it starts the runner and prints the authorize URL to open." | 3 |
| Claude present, does not answer | `celestia auth --json` | `CF999`, "The Factory's Claude Code did not answer; run `celestia start` and read its log." | 1 |
| No Factory Claude Code | `celestia auth --json` | `CF607`, "The Factory's Claude Code is not installed; run `celestia start`: it installs the pinned version and prints the sign-in step." | 3 |
| No runner, `login --code 123456` | `celestia login --code 123456 --json` | `CF601`, "The Factory runner is not running; run `celestia start`, then run `celestia login` again."; the code is not echoed | 1 |

## 4. Acceptance criteria map at `37f0447`

| AC | Criterion | Proof | Verdict |
| --- | --- | --- | --- |
| 1 | `epics.md:2137-2139` — no runner: reads the state, exits 0, never `CF601` | `test_cli_app.py:1233` (signed-in, pin `2.1.307`, exit 0); `:1307` (`CF607`, no `install-check`); `:1327` (`CF999` for a broken present binary); `:1353` (reader's two paths) | PASS |
| 2 | `epics.md:2141-2142` — no runner, no sign-in: `CF612`, names `celestia start`, no URL, no `--code` | `test_cli_app.py:1257`; `:1383` (stale login file, `data == {"state": "none"}`); `:1402` (`login --code`, never "not logged in"); `modules/auth/usecases/test_read_auth_status_usecase.py:20`; `test_login_command.py:104` | PASS |
| 3 | `epics.md:2144-2145` — a runner answers `control.auth`; both paths agree | `test_cli_app.py:1285`; `test_login_command.py:93`; existing runner test `test_cli_app.py:1218` re-run in the 5,909 | PASS |
| 4 | `epics.md:2147-2148` — the design no longer lists `auth` as runner-only | `test_module_map.py:26`; design change in `a41289c` (clause C2), `README.md:141`, `:148` | PASS |

**AC1's "exits 0" clause.** Satisfied on a signed-in machine: `CF000 verified`, exit 0 (section 3).
The signed-out machine answers `CF612` naming `start`, exit 3, which is AC2. The tool-missing machine
answers `CF607` naming `start`, exit 3: it has no sign-in to report, and `start` installs the pinned
Claude Code before it asks for one (`prepare_claude_code_usecase.py:55-63`). A present but broken
binary answers `CF999` naming `start` and its log, exit 1. No machine answers `CF601` on `auth`.

## 5. Case fixes I own (P2, P3, P4)

| id | Defect | Fix |
| --- | --- | --- |
| P2 | All three cases counted `grep -c auth_before_runner` in `cli_app.py` and expected `1`; the file holds the import and the call (2 lines), so each case stopped at its precondition | Each precondition now counts the definitions: `grep -c "^def _auth_without_runner" …/apps/cli_app.py` prints `1`, and `grep -c "^def auth_before_runner" …/shared/transports/cli/login_command.py` prints `1`. Both commands were run against the repo files and print `1` |
| P3 | `celestia stop` ran from the run folder, not a product repo, so it answered `CF101` and stopped nothing | `cd "$PRODUCT_ROOT"` now precedes the stop in `TC-8.5-01`'s Given, `TC-8.5-02`'s Given and `TC-8.5-03`'s Cleanup |
| P4 | `TC-8.5-02`'s SSH premise ("this SSH session reads no sign-in") cannot fail, because an SSH session reads `loggedIn: false` by design | The line is dropped. The case's own Given records `tc-8502-status.json` and its Then asserts `"loggedIn": false`, which can fail |

Checks after the edits:

| File | Scenarios | GWT two-space grep | `/Users/` `/home/` grep | `bash -n` | Cleanup |
| --- | --- | --- | --- | --- | --- |
| `TC-8.5-01-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-02-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-03-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |

```sh
grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.5-*.md | grep -v '  $'   # empty
grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.5-*.md                                          # empty
grep -n 'kill-server\|send-keys' tests/uat/testcases/TC-8.5-*.md                                  # empty
```

The three case files are modified in the working tree and not yet committed.

## 6. Claim check

| Claim | Evidence | Verdict |
| --- | --- | --- |
| No design edit | `git diff --name-only f7dafd3..37f0447` holds no path under `designs/` | TRUE |
| No new error code | `error_codes.py` is in no branch commit; the code reuses `TOOL_CHECK_FAILED` (`CF607`), `LOGIN_REQUIRED` (`CF612`), `RUNNER_UNAVAILABLE` (`CF601`) and `UNKNOWN` (`CF999`) | TRUE |
| `CF612` enum text unchanged | `diff` of `LOGIN_REQUIRED` between `f7dafd3` and `37f0447` is empty: `"Claude Code is not logged in; open the printed sign-in URL, then run `celestia login --code <code>`"` | TRUE |
| `dependencies = []` | `runtime/celestia/apps/cli_app.py:3` | TRUE |
| No config key | No config file or schema in the branch diff; the new branches read `claude_code_version` only (P1's test seeds it) | TRUE |
| `AGENTS.md` in no branch commit | `git log f7dafd3..37f0447 -- AGENTS.md` is empty; the working tree still carries the leader's uncommitted edit | TRUE |

The whole branch touches 12 files: eight Python files, `tests/uat/test-plan.md` and the three cases.

## 7. Carried findings (not this Story's blockers)

| Finding | State |
| --- | --- |
| `error-codes.md:52` lists `CF607`'s users as `celestia install-check` and the installer; the CLI's `auth` path now emits `CF607` with a `start` remedy | Deferred by `triage-8-5-r3.md` to the epic-close correct-course batch |
| `install-check` judges the pin by `--version` only | Deferred: own Story; `start`'s smoke test catches a broken pin |
| A second `start` during an install can remove the live staging folder | Deferred: own Story with a lock |
| `modules.md:56` says `LoginPresenter`; the runner returns `AuthPresenter` with `method` | Pre-existing; the Story's "agree" means the state |
| No implementation spec for 8.5 | Open process gap; the two build reports exist |

## 8. Exact unrun list

1. `TC-8.5-01`, `TC-8.5-02`, `TC-8.5-03`: **NOT RUN**. They need the `factory-lab` VM, a GUI
   Terminal, `cua-vm`, and the guest's login keychain. The leader runs them.
2. The guest's real `claude auth status` output, the live `control.auth` answer, and the live `start`
   refusal with an empty Blueprint: unobserved.
3. `celestia start`'s install-then-sign-in step on a fresh machine: unobserved; only the CLI's `CF607`
   answer was observed on this host.
4. `TC-8.5-01`'s screenshot of the GUI session: not captured.

No VM was started. Nothing is left running. The scratch copy's mutated `cli_app.py` is restored.
