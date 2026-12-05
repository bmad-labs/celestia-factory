# Build report — Story 9.13

Story: 9.13 The runner runs the code it deployed (`epics.md:2506-2520`; CAP-13; AD-1).
Plan: `plan-9-13.md`. Branch `feat/9-13-runner-runs-deployed`, from `main` at
`11fa38ba3ddab014b56915498295548ac10a2544`.

## Commit

One commit on this branch: `feat(9-13): run the deployed runtime and reload the runner`.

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
| 3 `pytest` | FILLED_AFTER_PYTEST |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Blockers

None. UAT `TC-9.13-01` is `NOT RUN` (drivable, unscheduled); no VM and no `tests/uat/run/` folder was
used. The real launchd child under the GUI domain and a live court's restart timing remain unproven.
