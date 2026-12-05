# Build report — Story 9.13

Story: 9.13 The runner runs the code it deployed (`epics.md:2506-2520`; CAP-13; AD-1).
Plan: `plan-9-13.md`. Branch `feat/9-13-runner-runs-deployed`, from `main` at
`11fa38ba3ddab014b56915498295548ac10a2544`.

## Commit

Three commits on this branch: `9beeca9c` (the Story), `10bd6851` (fix round 1) and the fix-round-2 commit.

## Files

- `runtime/celestia/apps/cli_app.py` — resolves `runtime.json`; a deploy runs before the first plist;
  the job names `deployed.root`; PEP 723 gains `jsonschema==4.26.0` for the config check.
- `runtime/celestia/shared/transports/cli/runner_commands.py` — `start` takes the recorded deploy, a
  deploy callable and a job builder that takes the runtime root; `CF604` writes no plist.
- `runtime/celestia/shared/domain/apis/launchd_api.py` — `reload_after_exit(label, plist)`.
- `runtime/celestia/shared/api/impl/macos_launchd_api.py` — one detached `/bin/sh` child signals the
  runner, waits for its pid, bootouts and bootstraps the new plist.
- `runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py` — asks for a reload after a new
  install.
- `runtime/celestia/modules/control/usecases/restart_runner_usecase.py` — new; one reload per deployed
  SHA, waits for the last live session on the old tree.
- `runtime/celestia/apps/runner_app.py` — wires the restart use case and appends
  `control.restart-runner` as the loop's last entry.
- Tests: `test_cli_app.py`, `test_runner_commands.py`, `test_deploy_runtime_usecase.py`,
  `test_restart_runner_usecase.py` (new), `test_runner_app.py`, `test_macos_launchd_api.py`.
- `spec-9-13-the-runner-runs-the-code-it-deployed.md`, `TC-9.13-01-…md`, one `test-plan.md` row.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | 6322 passed, 0 failed (6 min 36 s) in round 0; see Fix round 1 |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers

None. UAT `TC-9.13-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was
used. The real launchd child under the GUI domain and a live court's restart timing remain unproven.


## Fix round 1

Round-1 findings A-H, all fixed on top of `9beeca9c`.

| Row | Fix | Test |
| --- | --- | --- |
| A | `cli_app` deploys its own `RUNTIME` tree when `home.gate` is not a clone, so a fresh home starts | `test_cli_app.py::test_should_deploy_the_checkout_runtime_when_the_home_has_no_gate` |
| B | the reload request is the durable `registry/runtime.json` SHA against the running SHA; no memory state | `test_restart_runner_usecase.py::test_should_reload_a_tree_the_record_names_after_a_runner_restart` |
| C | the child retries bootstrap five times, falls back to the previous plist and writes `registry/reload.json`; the loop opens one `runtime-reload` health problem | `test_macos_launchd_api.py` (script executed) and `test_restart_runner_usecase.py::test_should_report_one_health_problem_when_the_reload_child_failed` |
| D | one end-to-end loop test builds the old process, fires the loop, asserts the plist and reload, then builds the next process from the new tree | `test_runner_app.py::test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends` |
| E | `_move_restart_last` keeps the reload last after a repaired config registers `publishing.loop` | both entry-order tests assert the last entry |
| F | the deploy branch asserts the plist's program path | `test_runner_commands.py::test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down` |
| G | a gone `runtime/<sha>` redeploys or keeps the tree; a stop blocks the reload; staging and archives are per-copy; `_prune` keeps every session tree | `test_runner_commands.py`, `test_restart_runner_usecase.py`, `test_file_runtime_repository.py` |
| H | the report row is measured; the UAT case writes its session evidence, greps the product `main` tree and states a FULL harness | the case and this report |

Gates in Fix round 1: `ruff format --check` 1141 files; `ruff check` passed; `pytest` **6336 passed,
0 failed** (6 min 31 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail. Reverted red: A, E, G.2,
G.3, G.4. UAT `TC-9.13-01` stays `NOT RUN` (drivable, unscheduled).


## Fix round 2

The final targeted rows are fixed: H1 liveness from the session records and the pid, a success clears
`registry/reload.json` and the `runtime-reload` row, the prune fails closed on an unreadable registry and
sweeps stale hidden copies, the reload child re-reads the stop record, a failed redeploy writes no plist,
the previous plist is restored after a failed new bootstrap, the end-to-end test uses a real tree and one
tick, and the report/UAT text names the commits and the unmeasured gate.

Gates in round 2: `ruff format --check` 1141 files; `ruff check` passed; `pytest` **6347 passed,
0 failed** (6 min 36 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail. The suite grew by 11
(6336 to 6347). UAT `TC-9.13-01` stays `NOT RUN`; its FULL gate is recorded as unmeasured.
