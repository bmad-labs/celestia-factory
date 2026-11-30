# Verify — Story 8.5, round 2

**Verdict: PASS.** Gate 1 holds on the signed-in machine and no longer dead-ends on a machine with
no Factory Claude Code: that machine now answers `CF607` naming `celestia install-check`, exit 3. The
four triage mutants all go red. Gate 2, 3 and 4 still hold. The three UAT cases are unrun (no VM in
this phase).

| Item | Value |
| --- | --- |
| Branch | `feat/8-5-auth-before-first-start` |
| Head | `4b81f62` (`fix(auth): answer install-check when Claude Code is missing`) |
| Previous head | `282953c`; base `f7dafd3` |
| Inputs | `triage-8-5-r1.md`, `report-build-8-5-r2.md`, `report-verify-8-5.md` |
| Reviewer | same verifier subagent. No product code edited |
| Scratch | `/tmp/verify-8-5-r2/base`, `/tmp/verify-8-5-r2/work`, `/tmp/verify-8-5-r2/product` |

## 1. Four gates at `4b81f62`

| # | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1134 files already formatted` |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` | `5905 passed in 352.51s` (baseline 5,905) |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` (baseline 36) |

## 2. Falsification in `/tmp/verify-8-5-r2/`

The tree was copied with `rsync -a` (no `.git`, `_input`, caches, `tests/uat/run`). Each mutation went
to the copy; the original `cli_app.py` was restored after each run. Baseline before the mutations:
the four tests `4 passed in 17.21s`.

| id | Mutation | Test | Result |
| --- | --- | --- | --- |
| H1 | `except FactoryError` → `except ValueError`, so the missing-binary error escapes as `CF999` | `test_should_answer_cf607_naming_install_check_when_auth_runs_with_no_runner_and_no_claude` | **RED** `test_cli_app.py:1317: assert 1 == 3` |
| H2 | `ClaudeAuthProcessApi(home.claude_tools, home.claude_config)` → `(home.claude_config, home.claude_tools)` | `test_should_read_the_factory_claude_tools_and_config_folder_when_auth_runs_with_no_runner` | **RED** `test_cli_app.py:1347: assert [(…'h/claude'), (…'tools/claude')] == [(…'tools/claude'), (…'h/claude')]` |
| M1 | Let the local read consult `registry/login.json` and answer its URL (`data = {"state": "pending", "url": <stale>}`) | `test_should_answer_none_and_keep_the_stale_login_when_no_runner_reads_the_state` | **RED** `test_cli_app.py:1364: assert {'state': 'pending', 'url': 'https://claude.com/cai/oauth/authorize?state=stale'} == {'state': 'none'}` |
| M2 | Delete the `RUNNER_UNAVAILABLE` branch in the login path, so `call_runner`'s `CF601` answer returns | `test_should_refuse_cf612_naming_celestia_start_when_login_code_runs_with_no_runner` | **RED** `test_cli_app.py:1383: assert 1 == 3` |

The builder's own five mutations in `report-build-8-5-r2.md:23-29` match these four and add the pin
mutation; this report confirms four independently.

## 3. Real CLI answers (three machine states)

The real `cli_app.py` at `4b81f62` ran in a scratch product repo (`origin git@github.com:acme/probe.git`)
with a stand-in `~/.celestia/tools/claude/2.1.308/claude`:

| Machine | Command | Answer | Exit |
| --- | --- | --- | --- |
| Signed in | `celestia auth --json` | `{"status": "ok", "code": "CF000", "message": "Claude Code is logged in.", "data": {"state": "verified"}}` | 0 |
| Signed out | `celestia auth --json` | `{"status": "refused", "code": "CF612", "message": "Claude Code is not logged in. Run `celestia start`: it starts the runner and prints the authorize URL to open."}` | 3 |
| No Factory Claude Code | `celestia auth --json` | `{"status": "refused", "code": "CF607", "message": "The Factory's Claude Code did not answer; run `celestia install-check` to install the pinned version."}` | 3 |
| No runner, `login --code 123456` | `celestia login --code 123456 --json` | the same `CF612` sentence; the code is not echoed | 3 |
| No runner, `login` | `celestia login --json` | the same `CF612` sentence | 3 |

The `CF612` object carries no `data`, as before: `Response.to_dict` adds `data` only when the status
is OK (`utils/response.py:44-45`).

## 4. Acceptance criteria map at `4b81f62`

| AC | Criterion | Proof | Kind | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `epics.md:2137-2139` — no runner: reads the state, exits 0, never `CF601` | `runtime/celestia/apps/test_cli_app.py:1232` (signed-in, exits 0), `:1303` (CF607, new), `:1323` (reader's two paths, new) | new tests, re-run in the 5,905 | PASS |
| 2 | `epics.md:2141-2142` — no runner, no sign-in: `CF612`, names `celestia start`, no URL, no `--code` | `test_cli_app.py:1253`; `:1350` (stale login file, new); `:1368` (`login --code`, new); `modules/auth/usecases/test_read_auth_status_usecase.py:20`; `shared/transports/cli/test_login_command.py:104` | new tests | PASS |
| 3 | `epics.md:2144-2145` — a runner answers `control.auth`; both paths agree | `test_cli_app.py:1281`; `test_login_command.py:93`; the existing runner test `test_cli_app.py:1217` re-run | new + existing | PASS |
| 4 | `epics.md:2147-2148` — the design no longer lists `auth` as runner-only | `runtime/celestia/apps/test_module_map.py:26` | new test | PASS |

**AC1, the "exits 0" clause.** Satisfied on a signed-in machine: `CF000`, `data.state` `verified`,
exit 0 (section 3). The not-signed-in machine answers `CF612` with `celestia start`, exit 3, which is
AC2. The tool-missing machine answers `CF607` with `celestia install-check`, exit 3; it cannot read a
sign-in that does not exist, and `CF607` is the tool-check code (`error-codes.md:52`). No machine
answers `CF601` any more.

**AC2.** The local read answers `CF612` from `LoginState.NONE`, keeps the stale `registry/login.json`
byte-equal, and reads it not at all: the response object's `data` is exactly `{"state": "none"}`
(`test_cli_app.py:1350-1365`). `login --code` with no runner answers `CF612`, not `CF601`.

**AC3.** The runner path is unchanged (`AuthPresenter`: `state`, `method`, no `url`); the CLI path is
`LoginPresenter` (`state`, no `method`). Both read `home.claude_tools` and `home.claude_config`, now
pinned by `test_cli_app.py:1323`.

**AC4.** Unchanged from round 1: the design change came in `a41289c` (clause C2), and
`designs/01-project-structure/README.md:141` and `:148` name the CLI entry.

## 5. Cases

| File | Scenarios | GWT two-space grep | `/Users/` `/home/` grep | `bash -n` | Cleanup |
| --- | --- | --- | --- | --- | --- |
| `TC-8.5-01-the-sign-in-reads-before-the-first-start.md` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-02-cf612-names-the-start.md` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-03-both-paths-agree.md` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |

```sh
grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.5-*.md | grep -v '  $'   # empty
grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.5-*.md                                          # empty
grep -n 'kill-server\|send-keys' tests/uat/testcases/TC-8.5-*.md                                  # empty
```

**The three case edits are in the commit, not lost.** `git show --name-only 4b81f62` lists all three
`TC-8.5-*.md` files; `git show 4b81f62 -- tests/uat/testcases/` carries the Environment blocks, the
`celestia stop` in the Givens, the deployed-runtime precondition, the `method`-absent assertion in
`TC-8.5-01`, the `login`-file wording in `TC-8.5-02`, the `start --json` CF604 read and the split
stderr in `TC-8.5-03`. `git status --short tests/uat/testcases/` is empty, so the tree equals the
commit.

## 6. Claim check

| Claim | Evidence | Verdict |
| --- | --- | --- |
| No design edit | `git show --name-only 4b81f62` lists no path under `designs/` | TRUE |
| No new error code | `error_codes.py` is not in the commit; the fix reuses `TOOL_CHECK_FAILED` (`CF607`) and `LOGIN_REQUIRED` (`CF612`) | TRUE |
| `CF612` enum text unchanged | `diff` of `LOGIN_REQUIRED` between `f7dafd3` and `4b81f62` is empty: `"Claude Code is not logged in; open the printed sign-in URL, then run `celestia login --code <code>`"` | TRUE |
| `dependencies = []` | `runtime/celestia/apps/cli_app.py:3` | TRUE |
| No config key | The commit touches no config file or schema; the new branches read no key | TRUE |
| `AGENTS.md` not in the commit | `git show --name-only 4b81f62` has 0 matches for `AGENTS.md`; the working tree still carries the leader's uncommitted edit | TRUE |

## 7. Carried findings

| id | State | Note |
| --- | --- | --- |
| F2 in round 1 | fixed | H2's recorder test pins `(claude_tools, claude_config)`; swapping them is now red |
| F3 in round 1 | fixed | M1's test reads the response object's `data`, which the printed refusal cannot show |
| F4 in round 1 | fixed | `login --code` with no runner answers `CF612` naming `celestia start` |
| F5 in round 1 | open | No implementation spec for 8.5. The build report now exists (`report-build-8-5-r2.md`) |
| F6 in round 1 | open, accepted | `modules.md:56` says `LoginPresenter`; the runner returns `AuthPresenter` with `method` |
| New, low | open | The `CF607` catch covers a status timeout or bad JSON too, and its message says "run `celestia install-check`", which is not the remedy for a timeout. No test drives that branch |

## 8. Unrun list

- `TC-8.5-01`, `TC-8.5-02`, `TC-8.5-03`: NOT RUN. They need the `factory-lab` VM, a GUI Terminal and
  the guest's keychain; the leader runs them.
- The guest's real `claude auth status` output, the live `control.auth` answer and the live `start`
  refusal with an empty Blueprint: unobserved.
- No VM was started. Nothing is left running. The scratch copy's mutated `cli_app.py` is restored.
