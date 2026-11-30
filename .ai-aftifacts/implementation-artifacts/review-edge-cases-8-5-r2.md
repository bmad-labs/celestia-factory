# Edge cases — Story 8.5, round 2

Lens: Edge Cases Hunter. Scope: `git diff 282953c..4b81f62` on `feat/8-5-auth-before-first-start`
(head `4b81f62`). Round 1: `review-edge-cases-8-5-r1.md`; triage `triage-8-5-r1.md`; fixes
`report-build-8-5-r2.md`.

Method: read the diff and the code it reaches (`cli_app.py`, `claude_auth_api.py`,
`read_auth_status_usecase.py`, `login_command.py`, `install_check.py`,
`npm_claude_install_api.py`, `prepare_claude_code_usecase.py`, `factory_home.py`). Then ran the real
CLI on a scratch home under `/tmp/cfrev` with `HOME` and `FACTORY_HOME` pointed at throwaway paths,
using fake `claude` binaries and the host's real pinned 2.1.308 binary. No runner, no VM, nothing
left running.

F2 (coarse `CF601` guard), F3 (`method` difference) and F5 (exit code) are accepted and not
re-raised.

## Corners asked

| Corner | Answer |
| --- | --- |
| `claude` present but not executable | Covered by `CF607`, exit 3. Verified: `chmod 644` on the pinned binary answers `CF607`. Remedy chain works: `install-check` reports "missing" and names `celestia start`, which reinstalls. The sentence's verb is wrong: `install-check` installs nothing (`install_check.py:66-74`) |
| Version the API rejects | `CF607`, but the named remedy is a dead end. Verified: a binary whose `--version` answers `2.1.308` and whose `auth status` fails gives `CF607`, `install-check` then reports "All 5 tools pass", exit 0. `start` also skips the install (`prepare_claude_code_usecase.py:55`). No product command repairs it (F1) |
| `auth` mid-install (partial file) | `CF607` while the target folder is absent and `.2.1.308.tmp` exists. `install-check` says "missing" and "Nothing was installed" during a live install. A second `celestia start` begins with `rmtree(staging)` (`npm_claude_install_api.py:51-52`), so it deletes the running install (F3) |
| `login --code`, no runner, not signed in | `CF612`, exit 3, names `celestia start`. Correct |
| `login --code`, no runner, signed in | Same `CF612` "Claude Code is not logged in." — false on that machine, and it contradicts `celestia auth` (CF000) run beside it (F2 below) |
| `CF607` exit status | Exit 3, same as `CF612`. `--json` separates them by `code`; a script keyed on exit 0 cannot. AC 1 (`epics.md:2139`) still says exit 0 with no exception (F6) |
| Two `auth` calls on a broken machine | No lasting state. Verified with a fake binary: the file tree is byte-identical before and after. With the real binary the first call creates `$FACTORY_HOME/claude/backups/`; `.claude.json` and its lock appear and are gone by the end of the run. Nothing that changes the next answer |

## Findings

Highest: F1. The `CF607` sentence names `celestia install-check`, but that command cannot install and
can report a pass on the install `auth` just rejected. The Story's first-run answer ends in a loop on
a machine whose pin is present but broken.

1. **F1 · high** — `runtime/celestia/apps/cli_app.py:341-344`: "run `celestia install-check` to install
   the pinned version". `install-check` never installs (`shared/transports/cli/install_check.py:70`:
   `lines.append("Nothing was installed. Run the install lines above, then run the check again.")`),
   and it judges the pin by `--version` only, so a binary that answers `--version` and fails
   `auth status` passes it. Verified: `{"code": "CF607"}` exit 3, then `All 5 tools pass.` exit 0.
   `celestia start` also skips a reinstal (`prepare_claude_code_usecase.py:55`:
   `if self._install.installed(pin): return`). Fix: carry the reader's own first line and name the
   repair that works, e.g. `f"The Factory's Claude Code at {binary} did not answer: {detail}; delete
   that folder and run `celestia start`"`.

2. **F2 · medium** — `runtime/celestia/apps/cli_app.py:313-316`: the login branch answers
   `auth_before_runner(LoginState.NONE)` on `RUNNER_UNAVAILABLE` without reading the state, so
   `celestia login`, `login --code` and `login --cancel` say "Claude Code is not logged in." on a
   machine where `celestia auth` answers `CF000` / "Claude Code is logged in." Verified both commands
   in one shell with a signed-in fake binary. Fix: call `_auth_without_runner` here and answer
   `AUTH_LOGGED_IN` when the local state is `VERIFIED`; keep `CF612` only for a signed-out machine.

3. **F3 · medium** — `runtime/celestia/apps/cli_app.py:340` with
   `runtime/celestia/shared/api/impl/npm_claude_install_api.py:51-52`: a run in the install window
   (staging folder present, target not yet renamed, or between `rmtree(target)` and `os.replace`)
   raises `FactoryError` and answers `CF607` "install the pinned version" while that install is
   already running. Verified with only `tools/claude/.2.1.308.tmp` present: `CF607`, exit 3. Fix:
   when `home.claude_tools / f".{pin}.tmp"` exists, answer "the pinned Claude Code is installing; run
   `celestia auth` again when `celestia start` finishes" and start no second install.

4. **F4 · medium** — `runtime/celestia/apps/cli_app.py:340` with
   `runtime/celestia/shared/api/impl/claude_auth_api.py:73-76`: `subprocess.TimeoutExpired` becomes
   one `FactoryError`, so a signed-in install slower than the 10 s bound now answers `CF607` "did not
   answer; run `celestia install-check` to install the pinned version". Verified with a 12 s fake:
   `CF607`, exit 3, after 10.1 s. Round 1 F7 was `CF999` ("the runner log has the detail"); the fix
   turned a vague failure into a wrong diagnosis. Fix: catch `TimeoutExpired` apart and answer "the
   status read timed out; run `celestia auth` again", or retry once at a longer bound.

5. **F5 · low** — `runtime/celestia/shared/domain/types/factory_home.py:185-187` against
   `runtime/celestia/apps/cli_app.py:90,250`: `auth` reads `$FACTORY_HOME/../tools/claude`, while
   `install-check` reads `$HOME/.celestia/tools/claude` (`CELESTIA_ROOT`). A `FACTORY_HOME` outside
   `~/.celestia` — the shorter home `CF101` itself advises — makes the two commands judge different
   trees. Verified: `auth` = `CF607` while `install-check` = "All 5 tools pass", exit 0. Fix: give the
   reader `claude_tools(CELESTIA_ROOT)`, the root `install-check` and `start` use.

6. **F6 · low** — `.ai-aftifacts/planning-artifacts/epics.md:2139`: "it answers the sign-in state …
   exits 0" has no exception for the new `CF607` path (`cli_app.py:345`, `TOOL_CHECK_FAILED` is
   `Status.REFUSED` → exit 3, `utils/error_codes.py:186-192`). A script that reads only `$?` cannot
   tell "signed out" (`CF612`) from "the install is broken" (`CF607`). Fix: through
   `bmad-correct-course`, note the refusal in AC 1 and say a script reads `code` from `--json`.

7. **F7 · low** — `tests/uat/testcases/`: no case covers `CF607`. The one path this fix added — the
   Story's own first-run answer on a host with no pinned install — has a unit test with `FakeAuth`
   only. Fix: add `TC-8.5-04` that moves `~/.celestia/tools/claude/<pin>` aside and asserts `CF607`,
   exit 3, and the command the message names.

## Deletion check

Removed: the `Response.failure(...)` constructor on the local refusal, replaced by
`Response(ErrorCode.LOGIN_REQUIRED, message, data)`. Output is unchanged, because `to_dict()` drops
`data` on a non-OK status (`utils/response.py:45-48`); the triage asked for the field on the response
object. No contract lost. No finding.

## Smell check

No new smell. F5 is a Message Chain on `home.root.parent`; it is the shape F1 also fails through.

## Not verified

- The VM UAT cases `TC-8.5-01..03` were not run; this review is static plus local scratch runs.
- `pytest`, `ruff` and `node --test` were not run, because the review changes nothing.
- A version the remote API rejects was not reproduced with the real service; it was modelled with a
  fake binary whose `--version` answers and whose `auth status` fails.
