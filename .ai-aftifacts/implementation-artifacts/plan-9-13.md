# Plan — Story 9.13: The runner runs the code it deployed

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A runner fix merged through a Proposal takes effect without the User starting the Factory again
(CAP-13, `SPEC.md:168-173`; `epics.md:2506-2520`; J7, J26; AD-1).

**Done.** Both criteria have a test that fails before the change; the four gates pass; two tier-detail
clauses (G1, G2) are confirmed. Both criteria are provable without a VM through fakes.

## Current state

- `deploy_runtime_usecase.py:59-97` fetches, reads `.factory-runtime` on `main`, installs
  `home.runtime/<sha>/`, installs the shims and returns. It restarts nothing and ends nothing.
- Sessions already restart on a deploy: `restart_on_signal_usecase.py:127-160` asks
  `restart_reason(entry, deployed_sha, …)` (`restart_limits.py:10-20`) and ends an **idle** session
  `runtime-update` at its safe point.
- The runner never restarts itself. `runner_app.py:402-408` answers the tree it started from
  (`RUNTIME.name` when `RUNTIME.parent == home.runtime`, else `None`), and `control.status.runtime_sha`
  reports it; `runner_commands.py:139-149` reloads the job only when the runner answers another SHA.
- The first job can still name the User's checkout: the installer writes `bin/celestia` pointing at
  `<product>/runtime/celestia/apps/cli_app.py` (`installer/install.mjs:192-213`, `:267`), so
  `cli_app.py:18 RUNTIME = parents[2]` is the product checkout, and `:210`
  `runner_job(repo(), home, RUNTIME, uv)` writes that path into the plist. `start` writes the plist before
  `control.start` runs, so no deploy exists yet (`runner_commands.py:106-133`).
- 2026-12-05 evidence: after a start, `bin/celestia` and the runner both ran the deployed tree
  (`2026-12-05-01/summary.md` Setup; `2026-12-05-03/summary.md` Deploy), and a runner restart at 20:57 was
  an operator action, not the runner's own.

## Gaps (flag, do not invent)

**G1 — nobody deploys before the first job is written.** AD-1 (`ARCHITECTURE-SPINE.md:110-130`) says the
launchd job "always names the deployed runtime and never the User's checkout", but `start` writes the job
before any deploy exists, so the only path available is the checkout. Recommendation: `celestia start` runs
`DeployRuntimeUseCase` itself (it is already a composition root, `cli_app.py`), then writes the job naming
`home.runtime/<sha>/celestia/apps/runner_app.py`; a deploy failure refuses `CF604` instead of writing a
checkout job. Tier detail: one sentence in `designs/01-project-structure/README.md` "Layout on the User's
Mac" naming the order. **Confirm before code.**

**G2 — the restart mechanism is not in the API.** `LaunchdApi` (`shared/domain/apis/launchd_api.py:19-30`)
offers `write_plist`, `restart` (bootout then bootstrap) and `bootout`; calling `restart` from the runner
boots out the very process making the call, and launchd may then start the new job before the old pid
exits. Recommendation: add `reload_after_exit(label, plist)` that spawns one detached `sh -c` doing
`launchctl bootout …; launchctl bootstrap …` after the caller returns, plus its row in
`01-project-structure/shared-domain.md`. Tier detail. **Confirm before code.**

**G3 — the restart's gate is unwritten.** AD-1 says the runner restarts "after the sessions of a deploy have
restarted"; a session that stays `busy` forever would hold the runner on the old tree for ever. Rule for
this Story: restart when no live session still records the old `runtime_sha`; a session stuck past
`busy_no_progress_min` is 9.5's health row, never a kill. No doc change beyond G1's sentence.

## Files

| File | Change |
| --- | --- |
| `apps/cli_app.py` | Resolve the deployed root from `FileRuntimeRepository(home.runtime, home.runtime_record, …).deployed()`; when none, run the deploy first (G1) and refuse `CF604` on failure. `:210` passes that root to `runner_job`. |
| `modules/control/usecases/deploy_runtime_usecase.py` | After a new install, ask the restart use case instead of only logging (`:85-87`); no session is stopped here. |
| `modules/control/usecases/restart_runner_usecase.py` | New: gate on no live session holding the old sha, build the job for the new root, `launchd.reload_after_exit`; idempotent by the deployed sha (one reload per sha). |
| `shared/domain/apis/launchd_api.py` + `shared/api/impl/macos_launchd_api.py` | `reload_after_exit(label, plist)` (G2). |
| `shared/transports/cli/runner_commands.py` | `runner_job` keeps its shape; `start` reads the deploy before building the job, and a runner that answers `runtime_sha: null` (a checkout process) counts as "reload needed". |
| `apps/runner_app.py` | Wire the restart use case with the launchd api, the label, the home and the registry; keep `_running_runtime_sha` as the proof of the tree (`:402-408`). |
| Tests | `test_runner_commands.py`, `test_deploy_runtime_usecase.py`, `test_restart_runner_usecase.py` (new), `test_runner_app.py`, `test_macos_launchd_api.py`. |

No new dependency; no design edit before G1 and G2 are approved.

## First failing test

`runtime/celestia/shared/transports/cli/test_runner_commands.py`:

`test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job`

Arrange: a `home` with `runtime/<sha>/` installed and `registry/runtime.json` naming it, a `LaunchdApi`
fake that records the `LaunchdJob`, a runner that answers nothing (first start). Act: `start(...)`. Assert:
the plist's `program_arguments` hold `<home>/runtime/<sha>/celestia/apps/runner_app.py` and no path under
the product checkout. It fails today because `runner_job` receives `RUNTIME` (`cli_app.py:18,210`).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 the first `start` after an install names the deployed runtime, never the checkout | first test, with the `deploy` fake answering a `RuntimeDeploy` for a fake sha; a second case proves a deploy failure refuses `CF604` and writes no plist |
| 2 after a `main` merge, the runner restarts from the new runtime, adopts the live sessions, and the next request runs the new code | `test_should_reload_the_job_for_the_new_runtime_when_every_session_restarted` and `test_should_wait_for_the_last_live_session_to_restart` in `test_restart_runner_usecase.py`; `test_should_adopt_a_live_session_on_the_first_tick_when_the_registry_holds_it` in `test_runner_app.py`; the new-code proof is `control.status.runtime_sha == <sha>` plus an assertion that the plist path names that tree |

## Behaviour

- **First job.** `start` resolves `runtime.json`; absent, it deploys (gate clone, App token, config check)
  and only then writes the plist. The job's program is `<home>/runtime/<sha>/celestia/apps/runner_app.py`,
  the same tree `celestia` itself runs from after `_install_shims` (`runner_app.py:459`).
- **Deploy.** A new install schedules one reload for that sha. A redeploy of the same sha schedules none.
  No Agent is stopped by the deploy; `restart_on_signal` keeps its `runtime-update` path.
- **Restart.** When no live session records the old sha, the runner asks `reload_after_exit`; the child
  waits for the old pid to go, bootstraps the job, and the new process reads `registry/sessions.json`.
  Adoption means: the first tick issues no launch, keeps each live session, and answers its own
  `runtime_sha`.
- **Proof.** `control.status` already names the tree (`get_status_usecase.py:76`); the test asserts it flips
  from the old sha to the new one, and that a request handled after the reload answers the new sha.

## Risks

- **The launchd reload.** Bootout ends the caller; a `restart` called inline can leave no runner. G2's
  detached child, plus a test that the use case returns before any launchctl call, guards it.
- **An interrupted deploy.** `FileRuntimeRepository` already stages under `.tmp` and renames
  (`file_runtime_repository.py:20-23,55-`); the restart must read `runtime.json` **after** the install, never
  before, so a half deploy reloads nothing.
- **A runner restart mid-tick.** Reload only from the loop's end, after `commit_state`; a reload requested
  during a tick is held for the next one. Test that a second request in the same tick does not reload twice.
- **A runner that answers no sha.** A process started from a checkout answers `runtime_sha: null`; treat it
  as a reload, or the first job is written once and never corrected.
- **Two runners.** The registry lock (`factory_home.runner_lock`, `:31-34`) still admits one; the new process
  waits for the old to release it, so adoption cannot double-launch.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"` — the installer shim text stays as it is; a change there is
   outside this Story.

UAT: the honest case is a Proposal PR that changes the runner, merged to `main` on `factory-lab`, with the
next `celestia status` naming the new tree and the live Agents undisturbed. BLOCKED until a court exists;
the product's report is never the observation.
