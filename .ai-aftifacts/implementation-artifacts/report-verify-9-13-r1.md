# Verify report — Story 9.13, round 1

Story 9.13 The runner runs the code it deployed (`epics.md:2506-2520`; CAP-13; AD-1).
Branch `feat/9-13-runner-runs-deployed`, head `9beeca9c`, base `main` `11fa38ba`.
Verifier: independent of the builder. Verdict: **PASS**, with one record defect and one test-strength note.

## Gates (own run)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest -q` | **6322 passed, 0 failed** (393.59 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Gate 3 count matches the Story record (`spec-9-13…:82`).

## Mutation export (own edits, each restored with `git diff --stat` empty)

| Mutation | Test run | Result |
| --- | --- | --- |
| `cli_app.py:216` `runner_job(…, root, …)` → `RUNTIME` (name the checkout) | `test_cli_app.py -k write_plist_start_runner` | **RED** — plist path is the checkout (`test_cli_app.py:377`) |
| `runner_commands.py:135` deploy skipped, `Response.failure(TOOL_CHECK_FAILED)` when no record | `test_runner_commands.py` | **RED** — 3 failed (`…cf604_and_write_no_plist`, `…write_plist_restart_job…`, `…cf601_naming_the_log…`) |
| `restart_runner_usecase.py:51` `reload_after_exit` → inline `restart` | `test_restart_runner_usecase.py` | **RED** — 4 failed, all on `FakeLaunchd.restart` raising "a reload must not use the inline restart" |
| Tick ends + relaunches a live session instead of adopting it (`refresh_session_status_usecase.py:123`) | `test_runner_app.py -k adopt_a_live_session` | **GREEN** — the Story's adoption test does not catch it. `test_refresh_session_status_usecase.py -k follow_a_live_idle_agent` goes **RED**, so the behaviour is guarded by the pre-existing tick test |

## AC check

**AC1 — the first `start` names the deployed runtime.** PASS.
`cli_app.py:216` builds the job from `root`; `runner_commands.py:133-137` reads the record and only deploys
when none exists, then `job(target.root)`. Tests: `test_runner_commands.py::…name_the_deployed_runtime…`
(asserts full `program_arguments`), `::…refuse_cf604_and_write_no_plist…` (`steps == []`, no runner call),
`::…checkout_runner_answers_no_runtime…` (null `runtime_sha` reloads), `test_cli_app.py:354` reads the real
plist and asserts `ProgramArguments[3]` under `<home>/runtime/<sha>/`.

**AC2 — reload from the new tree, adopt, next request runs the new code.** PASS.
Deploy asks once: `deploy_runtime_usecase.py:89` `self._request_restart(installed.sha)`, guarded by
`_is_current` returning earlier. Gate: `restart_runner_usecase.py:44-47` (deployed, differs from
`_running_sha`, requested, not reloaded, no live session on the old tree), job built from
`deployed.root` (`:48`), one reload (`:51`). Adoption + new code: `test_runner_app.py:1535` asserts the
registered session keeps sid/pid/status and `control.status.runtime_sha == new_sha`.

**Spot check — detached child.** `macos_launchd_api.py:71-104`: one `Popen(["/bin/sh","-c",script,…])`
with `$1`=runner pid, `$2`=`gui/<uid>/<label>`, `$3`=domain, `$4`=plist; `SIGTERM`, wait on `kill -0`,
`bootout`, wait on `launchctl print`, `bootstrap`; `start_new_session=True`, `close_fds=True`, stdio to
`DEVNULL`. The call returns at once; the test asserts `mock_run.calls == []` (`test_macos_launchd_api.py:117`).

**Spot check — loop order.** `runner_app.py:805` appends `control.restart-runner` last, after
`publishing.loop` (`:511`) and every other module entry; `test_runner_app.py:351-383` pins the whole list.

## Dependency

`jsonschema==4.26.0` is **not** a new runtime dependency. `runner_app.py:3` already declared it; the CLI now
imports `JsonschemaValidator` through `TomlConfigRepository` (`cli_app.py:29,212`), so its PEP 723 block
must name it (`cli_app.py:3`). Same pinned version as the runner; `pyproject.toml` has no dependency list;
`test_app_dependencies.py` proves the declaration. Constraint holds.

## UAT and record

`TC-9.13-01-the-runner-runs-its-deployed-code.md` exists, plan row `tests/uat/test-plan.md:635`, label
`NOT RUN (drivable, unscheduled)` — matches the spec (`:92`). The case states the harness gate as PARTIAL.

## Defects and findings

1. **Defect (record).** `report-build-9-13.md:36` still holds the placeholder `FILLED_AFTER_PYTEST` in gate 3.
   The spec table has the true count. Fix the report line.
2. **Note (test strength).** The Story's adoption test stays green when the tick ends and relaunches a live
   session; it compares the registry against the values it seeded. The clause is guarded by
   `test_refresh_session_status_usecase.py:131`. Not a blocker.
3. **Not proven, as the spec says.** A real detached child under the GUI domain, and a live court's session
   restart timing. Both need the `factory-lab` UAT.

## Smells in this diff

No Shotgun Surgery, Feature Envy, or Long Parameter List beyond the existing constructor shape.
`RestartRunnerUseCase` holds three callables (job, runtime, registry) — accepted, one caller each.
No new abstraction for a single caller.
