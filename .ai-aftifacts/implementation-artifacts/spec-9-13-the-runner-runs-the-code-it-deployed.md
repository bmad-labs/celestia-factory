---
id: '9.13'
title: 'The runner runs the code it deployed'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '11fa38ba3ddab014b56915498295548ac10a2544'
---

# 9.13 The runner runs the code it deployed

Source: `epics.md:2506-2520`. Requirements: FR-25. Capability: CAP-13
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:168-173`). Decisions: AD-1, G1-G3.

As the User,
I want a runner fix I merge to take effect without starting the Factory again,
So that a Proposal changes the Factory it is about (FR-25, AD-1).

## Story

`celestia start` wrote the launchd job from `cli_app.RUNTIME`, the User's checkout, because no deploy
existed when the job was written. The runner then kept its own code until launchd reloaded it, and the
deploy installed after the first job never moved the runner. A merged runner fix stayed on the old tree
until the User started the Factory again (J7, J26).

Now `start` resolves `registry/runtime.json`; when it names none, `start` runs the deploy first and writes
no plist if `main` holds no runtime (`CF604`). The job always runs
`<home>/runtime/<sha>/celestia/apps/runner_app.py`. A deploy asks `RestartRunnerUseCase` for one reload of
its SHA; the loop's last entry waits until no live session records the old tree, then one detached child
tells the runner to stop, waits for it to exit, and boots the job out and back in from the new plist.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | the first `celestia start` after an install | the launchd job names the deployed runtime, never the User's checkout | `epics.md:2512-2513` |
| 2 | a merge to `main` that changes the runner, after the deploy's sessions restarted | the runner restarts from the new runtime, adopts the live sessions, and the next request runs the new code | `epics.md:2515-2520` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `shared/transports/cli/test_runner_commands.py` — `test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job`; `test_should_refuse_cf604_and_write_no_plist_when_no_runtime_can_be_deployed`; `test_should_restart_the_job_when_a_checkout_runner_answers_no_runtime`; `apps/test_cli_app.py` — `test_should_write_plist_start_runner_and_send_start_when_runner_is_down` reads the real plist |
| 2 | `modules/control/usecases/test_restart_runner_usecase.py` — `test_should_reload_the_job_for_the_new_runtime_when_every_session_restarted`; `test_should_wait_for_the_last_live_session_to_restart`; `test_should_reload_once_when_a_second_request_names_the_same_deployed_sha`; `modules/control/usecases/test_deploy_runtime_usecase.py` — `test_should_ask_for_one_reload_when_a_new_runtime_is_installed`; `apps/test_runner_app.py` — `test_should_adopt_a_live_session_on_the_first_tick_when_the_registry_holds_it` asserts `control.status.runtime_sha` is the new tree |
| both | `shared/api/impl/test_macos_launchd_api.py` — `test_should_leave_one_detached_child_to_reload_after_the_runner_exits` proves no inline `launchctl` call |

## Implementation Notes

- **First job (G1).** `cli_app` passes `runtime.deployed` and a `deploy` callable that runs
  `DeployRuntimeUseCase.execute_for_start` only when no record exists. `start` reads the record, and only
  when the runner is down, answers another SHA, or no record exists does it obtain a tree, build the job
  from `deployed.root`, and call `launchd.restart`. A refused deploy returns `CF604` and writes no plist.
- **Deploy.** `DeployRuntimeUseCase` calls `request_restart(installed.sha)` after a new install and the
  shim install. It stops no Agent; `RestartOnSignalUseCase` keeps its `runtime-update` path.
- **Restart.** `RestartRunnerUseCase.request(sha)` records the SHA. `execute` reloads only for the
  requested deployed SHA, only when it differs from `_running_runtime_sha`, only once per SHA, and only
  when no registered session still records the old SHA. A registry that does not read keeps the old tree.
- **Reload (G2).** `LaunchdApi.reload_after_exit` spawns one detached `sh -c` with
  `start_new_session=True`; the child sends `SIGTERM`, waits for the pid, then `launchctl bootout` and
  `bootstrap` from the plist. The call returns at once and the runner writes nothing after it.
- **Loop order.** `control.restart-runner` is appended last, after `publishing.loop` committed the state.
- **Dependency.** `cli_app`'s PEP 723 block now declares `jsonschema==4.26.0`, which its deploy's config
  check imports; `test_app_dependencies.py` requires the declaration.

## Verification

Branch `feat/9-13-runner-runs-deployed`, from `main` at `11fa38ba`.

**Red before the fix.** The first test failed at the missing parameter:

```text
TypeError: start() got an unexpected keyword argument 'deployed'
FAILED test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job
```

**Commands (after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | **6322 passed, 0 failed** (6 min 36 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.13-1 | PASS — the job's program is `<home>/runtime/<sha>/celestia/apps/runner_app.py`; a refused deploy writes no plist |
| 9.13-2 | PASS — a deploy asks for one reload; the gate waits for the last live session; the new process answers the new `runtime_sha` and keeps the registered session |

**UAT:** `TC-9.13-01` is `NOT RUN` (drivable, unscheduled). No court was started for this Story, and no
`tests/uat/run/` folder was written.

**Not proven:** a real launchd child under the GUI domain, and a live court's session restart timing.
