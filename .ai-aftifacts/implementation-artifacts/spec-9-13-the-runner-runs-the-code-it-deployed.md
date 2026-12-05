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
| 2 | `apps/test_runner_app.py` — `test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends` builds the old process with `launchd=FakeRunnerLaunchd`, fires the loop, asserts the plist names the new tree and one reload, then builds the next process from that tree and asserts its `control.status.runtime_sha` plus the live session; `modules/control/usecases/test_restart_runner_usecase.py` — the gate, the restart recovery, once-per-tree and dead/down cases; `shared/api/impl/test_macos_launchd_api.py` — the child script executed with a fake `launchctl`, its fallback and marker |
| both | `shared/api/impl/test_macos_launchd_api.py` — `test_should_leave_one_detached_child_to_reload_after_the_runner_exits` proves no inline `launchctl` call |

## Implementation Notes

- **First job (G1).** `cli_app` passes `runtime.deployed` and a `deploy` callable that runs
  `DeployRuntimeUseCase.execute_for_start` only when no record exists. `start` reads the record, and only
  when the runner is down, answers another SHA, or no record exists does it obtain a tree, build the job
  from `deployed.root`, and call `launchd.restart`. A refused deploy returns `CF604` and writes no plist.
- **Deploy.** `DeployRuntimeUseCase` calls `request_restart(installed.sha)` after a new install and the
  shim install. It stops no Agent; `RestartOnSignalUseCase` keeps its `runtime-update` path.
- **Restart.** `registry/runtime.json` is the durable request: `RestartRunnerUseCase.execute` reloads
  whenever the record names another tree than `_running_runtime_sha`, once per SHA, and only when no
  live registered session still records the old tree. A runner restarted between the deploy and the
  reload therefore resumes the reload. A `stop` record, a registry that does not read and a recorded
  tree whose folder is gone all keep the running tree.
- **Reload (G2).** `LaunchdApi.reload_after_exit` spawns one detached `/bin/sh -c` with
  `start_new_session=True`; the child sends `SIGTERM`, waits for the pid (then `SIGKILL` after 60 s),
  then `launchctl bootout` and `bootstrap` from the plist. A failed bootstrap retries five times, then
  bootstraps the previous plist and writes `registry/reload.json`; the next loop turns that marker into
  one `runtime-reload` health problem. The call returns at once and the runner writes nothing after it.
- **Loop order.** `_move_restart_last` keeps `control.restart-runner` last, also when a repaired config
  registers `publishing.loop` after the build, so the reload always follows the state commit.
- **First start (A).** A fresh home has no gate clone; `cli_app` installs its own `RUNTIME` tree (the
  installer's source) under a content SHA and writes the job from it. A recorded tree whose folder is
  gone is redeployed, and a CLI or runner deploy uses a unique staging folder and archive. The prune
  keeps every tree a registered session still runs.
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
| 9.13-2 | PASS — the durable record names one reload; the gate waits for the last live session; the next process started from the new tree answers the new `runtime_sha` and keeps the registered session |

**UAT:** `TC-9.13-01` is `NOT RUN` (drivable, unscheduled). No court was started for this Story, and no
`tests/uat/run/` folder was written.

**Not proven:** a real launchd child under the GUI domain, and a live court's session restart timing.


## Fix round 1

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| A | a fresh home deploys the CLI's own tree when no gate clone exists | `test_should_deploy_the_checkout_runtime_when_the_home_has_no_gate` |
| B | the durable `registry/runtime.json` SHA is the reload request; no in-memory ask | `test_should_reload_a_tree_the_record_names_after_a_runner_restart` |
| C | five bootstrap retries, previous-plist fallback, `registry/reload.json`, one `runtime-reload` row | the executed child script test and `test_should_report_one_health_problem_when_the_reload_child_failed` |
| D | the old process fires the loop, the plist and reload are asserted, the next process answers from the new tree | `test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends` |
| E | the reload is last after a repaired config | the repaired-config test's last-entry assertion |
| F | the deploy branch asserts the plist program | `test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down` |
| G | gone tree, stop, per-copy staging, session-tree prune | `test_should_deploy_again_when_the_record_names_a_tree_that_is_gone`, `test_should_not_reload_after_a_factory_stop`, `test_should_use_a_separate_staging_folder_and_archive_when_two_installs_run`, `test_should_keep_the_tree_a_session_still_runs_when_another_deploys` |
| H | the report's gate row, the UAT evidence file, marker tree and harness label | the case and report |

Reverted and re-run red: A, E, G.2, G.3, G.4 (the named tests above). B, C and D are guarded by the
new tests rather than a one-line reversion.

**Gates (round 1):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6336 passed, 0 failed** (6 min 31 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

**New tests:** 19 added, 5 replaced; the suite grew by 14 (6322 to 6336). The added tests cover A, B, C,
D, every G sub-case and the UAT-shaped loop flow.


## Fix round 2

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| H1 | a session holds the old tree only while its newest record is not `session.ended` and its pid has an RSS reading; `DOWN` is kept as a second guard | `test_should_reload_when_a_session_really_ended_at_the_old_tree`; `test_should_reload_when_a_session_at_the_old_tree_has_no_process`; `test_should_wait_while_a_live_session_still_runs_the_old_tree` |
| Clear on success | the loop clears `registry/reload.json` and the `runtime-reload` row when the running tree is the deploy | `test_should_clear_the_reload_record_and_row_when_the_runner_runs_the_deploy` |
| Prune | an unreadable registry prunes nothing (`keep=None` skips the prune); a hidden copy older than 10 minutes is swept, a fresh one kept | `test_should_fail_closed_and_prune_nothing_when_the_registry_does_not_read`; `test_should_keep_every_tree_when_the_registry_did_not_read`; `test_should_remove_a_stale_hidden_copy_a_killed_deploy_left`; `test_should_keep_a_fresh_hidden_copy_of_a_deploy_in_flight` |
| Stop in the child | the child re-reads `registry/stop.json` before the signal and before the bootstrap and exits on a stopped record | `test_should_skip_the_bootstrap_when_a_stop_is_recorded`; a finished stop still reloads |
| Gone tree | a redeploy that still leaves no tree writes no plist and names the deploy | `test_should_write_no_plist_when_a_gone_tree_cannot_be_redeployed` |
| Previous plist | on a failed new bootstrap the child restores the previous plist over the job file after the fallback, and a stale copy is dropped when no plist is loaded | `test_should_fall_back_to_the_previous_plist_and_write_the_marker_when_every_bootstrap_fails`; `test_should_drop_a_stale_previous_plist_when_no_plist_is_loaded` |
| AC2 e2e | the new tree holds `celestia/apps/runner_app.py`, the job's program exists, one tick runs and a BUSY session becomes IDLE while the second process answers the new `runtime_sha` | `test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends` |
| Text | the report names every commit; the UAT case says the gate is unmeasured, the precondition reads `.factory-runtime/VERSION`, and the marker is copied into the product tree | the report and the case |

**Gates (round 2):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6347 passed, 0 failed** (6 min 36 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

**New tests:** 13 added, 2 replaced; the suite grew by 11 (6336 to 6347). Reverted and re-run red: H1
(both ended and absent), the previous-plist restore and the gone-tree refusal; the stop-in-child, prune and
clear-on-success tests assert their branch directly.


## Fix round 3

| Row | Fix | Test that fails when reverted |
| --- | --- | --- |
| M1 | `pid_alive` separates gone from a `ps` fault; a fault keeps the tree and retries | `test_should_keep_the_tree_when_ps_cannot_answer`; the three `PosixProcessApi` cases |
| M2 | the end record is read from `agent_dir(agent_id)` | `test_should_read_the_end_record_of_a_lab_agent` |
| M3 | the end-to-end entry starts on the old SHA with a live pid; the first loop reloads nothing, the ended record makes the next one reload | `test_should_reload_the_running_runner_into_the_deployed_tree_when_the_loop_ends` |
| L1 | a stop after the spawn clears `_reloaded` | `test_should_retry_the_reload_when_a_stop_lands_after_the_check` |
| L2 | the child tests save the real stop document; a finished stop bootstraps | `test_should_skip_the_bootstrap_when_a_stop_is_recorded`, `test_should_bootstrap_when_the_stop_record_is_finished` |
| L3 | `keep: Iterable[str] | None` in the protocol and the caller | the fail-closed prune tests |
| L4 | `.previous` is deleted only when the label is not loaded | `test_should_keep_the_previous_plist_when_the_label_is_still_loaded` |
| L5 | the report names every commit | the report |

**Gates (round 3):** `ruff format --check` 1141 files already formatted; `ruff check` All checks passed!;
`pytest` **6356 passed, 0 failed** (6 min 17 s); `node --test "installer/**/test_*.mjs"` 36 pass, 0 fail.

**New tests:** nine added; the suite grew by nine (6347 to 6356). Reverted and re-run red: the AC2 gate
deletion and the finished-stop shape. M1, M2, L1-L4 assert their branch directly.
