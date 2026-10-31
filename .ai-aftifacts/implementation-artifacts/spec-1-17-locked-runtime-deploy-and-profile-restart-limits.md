---
title: 'Story 1.17: Locked runtime deploy and Profile restart limits'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '97c0686a65e3609b9ac0a5107d9b7dac704f86ee'
deferred:
  - summary: >-
      The runner records a repeated runtime mismatch as a health problem, not as the `guard.alert` record the
      Story's acceptance criterion names.
    evidence: |-
      `02-factory-records/P_ALERT.schema.json` closes `rule` to `protected-path`, `holdout-read`, `gh-write` and
      `not-factory-session`, and requires an `agent_id` (`^(po|architect|…)$`) and a `session_id` (UUID). A
      runner-side deploy alert has no Agent and no session, so no `guard.alert` can express it. The runner opens
      health problem `runtime` instead; `celestia status` prints its count. A `bmad-correct-course` pass should
      add a `runtime-mismatch` rule and make `agent_id`/`session_id` optional for it, or add a `runner.alert` kind.
    location: >-
      runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py
    severity: medium
  - summary: >-
      A session stores its whole Profile in the registry entry; `registry-sessions.schema.json` closes its entry
      shape and does not name a `profile` field.
    evidence: |-
      AD-1 says "A session's Profile never changes while it runs; a Profile change takes effect at the next
      restart", and the Story's fourth acceptance criterion asks for exactly that. The launch Profile is the only
      record of what a running session was started with, so `Session.profile` carries it into
      `registry/sessions.json`. The design schema needs the field, or the rule needs another vessel.
    location: >-
      runtime/celestia/shared/domain/entities/session.py
    severity: medium
  - summary: >-
      The restart steps of a non-stop restart live in `registry/stop.json`, the file Story 1.14 added for the
      factory stop.
    evidence: |-
      `Shutdown` gained `mode` (`stop` or `restart`) and each step gained `end_reason` and `relaunch`, so the one
      shutdown order of AD-1 runs a restart too. AD-1 still names no file for it; the same `bmad-correct-course`
      pass that Story 1.14 asked for should name `registry/stop.json` and its two modes.
    location: >-
      runtime/celestia/shared/domain/entities/shutdown.py
    severity: medium
  - summary: >-
      The runner installs a new runtime but keeps running the code it started with; nothing restarts the runner
      process itself.
    evidence: |-
      AD-9 puts the runner in the locked deploy; a process cannot replace its own code. Sessions, the CLI, the
      hooks and the shims move to `runtime/<sha>/` at once, so the next `launchctl` start runs the new runner.
      `deferred-work.md` already holds this item from Story 1.6 (`celestia start` does not notice an older
      runner); a `control.status` field naming the runner's own SHA is the fix.
    location: >-
      runtime/celestia/apps/runner_app.py
    severity: low
  - summary: >-
      Deployed runtime folders are never removed, so `~/.celestia/<repo>/runtime/` grows by one tree per runtime
      change.
    evidence: |-
      A session that still runs an old SHA needs its tree for its shims, so a removal rule must wait for the last
      session on that SHA and for the `celestia` calls already in flight. The runtime is about 1 MB; a GC belongs
      with the upgrade Story (1.18) that also prunes `~/.celestia/tools/claude/<version>/`.
    location: >-
      runtime/celestia/shared/files/repositories/file_runtime_repository.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/registry-sessions.jsonc'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** every session, hook and `celestia` call runs `.factory-runtime/` from the product repo's working
tree, which no one deploys and anyone can leave half-changed; a long session grows its context, its memory and
its age with no limit, and a Profile edit silently changes what a running session is.

**Approach:** the runner reads the SHA of `.factory-runtime/` at `origin/main`, copies that tree read-only to
`~/.celestia/<repo>/runtime/<sha>/`, and points the CLI, the hook, the status-line and the settings rendering at
it. Every session then runs a merged version. A tick entry restarts a session at its idle safe point through the
one shutdown order of Story 1.14 when its runtime SHA is not the deployed one (`runtime-update`) or when its own
launch Profile's `max_compactions`, `max_rss_mb` or `max_age_hours` is reached (`signal-restart`), and then
launches it again with the new arguments.

## Boundaries & Constraints

**Always:** D18 layers; `shared/domain/` standard library only; every outside call behind a `shared/domain/apis/`
interface or a `shared/files/` repository, faked in unit tests. The deploy is read-only to sessions and is
validated (`config/`) before the runner records it; a failed deploy leaves the old SHA running and opens health
problem `runtime`. The hash check and the deploy run on the 60 s `loop`; a restarted session waits for `idle`
(AD-12 safe point) and goes through the Story 1.14 order: notice, final save, SIGTERM, SIGKILL, `session.ended`,
then the one launch function. `session.ended` carries `runtime-update` or `signal-restart`. A session's Profile is
the one it launched with; `PreCompact` reports are counted per session in the registry.

**Never:** a fetch or a tree copy on the 5 s `tick`; a second shutdown path beside `AdvanceStopUseCase`; a launch
that skips `LaunchSessionCommand`; reading GitHub over HTTPS for the tree (git only); a Profile read from
`config/` for a session that already runs; a hand-edited `_bmad/`, `epics.md`, `sprint-status.yaml` or design
file; deleting a deployed tree a session may still use.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| New runtime on `main` | `origin/main:.factory-runtime` tree SHA `X`, deployed `Y` | `runtime/X/` is a read-only copy, the deploy record holds `X` and its digest, the shims point at `runtime/X/`, the next launch renders settings from it | — |
| Same runtime, next loop | deployed `X`, main `X`, digest equal | no copy, no shim write, no health problem | — |
| Deployed tree changed on disk | deployed `X`, digest differs from the record | the runner redeploys `X` from `main`; the record's digest is refreshed | one warning |
| Deploy does not converge | main `X` differs from the deployed `Y` on 3 loops in a row | health problem `runtime` names `X` and the last error; `Y` keeps running | `git`/`OSError` swallowed into the problem |
| Deployed config invalid | `runtime/X/config` fails the schema load | the copy is discarded, the record keeps `Y`, `control.start` refuses `CF608` | `FactoryError` raised at start, problem on the loop |
| No `.factory-runtime/` on `main` | `tree_sha` answers None | nothing is copied; health problem `runtime` says so | `CF604` at start |
| No gate clone yet | `gate` is not a repository | the entry returns without a problem; the next loop retries | — |
| Session on an older SHA, idle | registry `runtime_sha` `Y`, deployed `X` | one restart step `runtime-update`; the session ends through the shutdown order and relaunches on `X` | a launch refusal retries on the next tick |
| Session on an older SHA, busy | status `busy` | no step yet; the next idle tick enqueues it | — |
| Compactions reached | `compactions` 3, Profile `max_compactions` 3 | restart step `signal-restart` | — |
| RSS reached | `ps` answers 6200 MB, `max_rss_mb` 6144 | restart step `signal-restart` | a `ps` that answers nothing skips the RSS check |
| Age reached | `started_at` 169 h ago, `max_age_hours` 168 | restart step `signal-restart` | — |
| Age limit absent | `profile == None` in the entry (a pre-1.17 entry) | no limit check for that entry | one warning |
| A factory stop runs | `stop.json` `mode: stop`, `stopping: true` | no restart is enqueued and no step is advanced by the restart entry | — |
| Restart step done | phase `done`, `relaunch` set | `LaunchSessionCommand` resumes the transcript, a new registry entry on the deployed SHA; the step is dropped | a refusal is logged, retried next tick |
| `PreCompact auto` | hook report `trigger: auto` | `compactions` +1 and `compactions_unplanned` +1 | — |
| `PreCompact manual` | hook report `trigger: manual` | `compactions` +1 only | — |
| Profile changed mid-session | registry entry holds Profile A, `config/` now holds B | the entry keeps A and A's limits decide; B applies at the next launch | — |

</frozen-after-approval>

## Code Map

**Domain — new**
- `shared/domain/entities/runtime_deploy.py` — new: `RuntimeDeploy(sha, digest, deployed_at, root)`, the deployed tree.
- `shared/domain/repositories/runtime_repository.py` — new: `deployed()`, `install(sha, export, check)`, `digest(sha)`.
- `shared/domain/repositories/runtime_shims_repository.py` — new: `install(runtime_root)`, the four shims of one runtime.
- `shared/domain/rules/restart_limits.py` — new: `restart_reason(entry, deployed_sha, rss_mb, now)` → `runtime-update`, `signal-restart` or None; the three limits and the safe-point order.
- `shared/domain/rules/runtime_root.py` — new: `factory_exec(root)` → `[sys.executable, root/celestia/apps/factory_exec.py]`; one place names the app a launch runs.

**Domain — changed**
- `shared/domain/entities/config.py` — `Profile.to_document()` / `Profile.from_document()`; the registry needs the launch Profile.
- `shared/domain/entities/session.py` — new `profile: Profile | None = None`.
- `shared/domain/entities/shutdown.py` — `ShutdownMode` (`stop`, `restart`), `Shutdown.mode`, `SessionShutdown.end_reason` (`str`, default `stop`), `SessionShutdown.relaunch: Relaunch | None` with `Relaunch(role, session_id)`; read/write both.
- `shared/domain/types/session_verdict.py` — `EndReason` gains `runtime-update` and `signal-restart`.
- `shared/domain/apis/git_api.py` — new `tree_sha(path, spec)` (a tree, not a commit) and `archive(path, spec, output)`.
- `shared/domain/apis/process_api.py` — new `rss_mb(pid) -> int | None`.

**Files — new**
- `shared/files/repositories/file_runtime_repository.py` — new: extract the archive, clear the write bits of files and folders, run `check`, rename into `runtime/<sha>/`, digest it, write `registry/runtime.json`.
- `shared/files/repositories/file_runtime_shims_repository.py` — new: `celestia`, `celestia-hook`, `celestia-statusline`, `celestia-guard` for one runtime root.
- `shared/api/impl/` — `PosixProcessApi.rss_mb`, `GitCliApi.tree_sha`/`archive`.

**Modules**
- `modules/control/usecases/deploy_runtime_usecase.py` — new: fetch, compare SHA and digest, deploy, shims, health problem `runtime`.
- `modules/control/usecases/start_factory_usecase.py` — deploys before the first launch; drops the two shim parameters.
- `modules/control/control_controller.py`, `control_module.py` — the `loop` entry `control.deploy-runtime`.
- `modules/sessions/usecases/restart_on_signal_usecase.py` — new: `tick`, the safe point, the step, the relaunch.
- `modules/sessions/usecases/relaunch.py` — new: `relaunch_command(entry, home, claude_config)` and `RelaunchSession`.
- `modules/sessions/usecases/advance_stop_usecase.py` — records `step.end_reason`; a `restart` record is left for the restart entry.
- `modules/sessions/usecases/count_compaction_usecase.py` — new: `hook.pre-compact` increments the entry.
- `modules/sessions/usecases/register_session_start_usecase.py` — unchanged.
- `modules/sessions/commands/handlers/launch_session_handler.py` — one `Callable[[], RuntimeDeploy]` replaces the settings repository, the `factory_exec` argv and the SHA callable.
- `modules/sessions/sessions_controller.py`, `sessions_module.py` — `hook.pre-compact` and the `tick` entry `sessions.restart-on-signal`.
- `modules/guarding/usecases/report_pre_compact_usecase.py` — new: `PreCompact` → `hook.pre-compact`.
- `modules/guarding/guarding_controller.py`, `guarding_module.py` — `pre_compact`.
- `apps/hook_app.py` — the `pre-compact` event.
- `apps/runner_app.py` — `runtime` repository, the deploy use case, the shims by deployed root, the launch runtime callable, the restart entry.
- `settings/*.json` — a `PreCompact` hook in each of the five Role files.

**Reuse:** `AdvanceStopUseCase` (the one shutdown order), `LaunchSessionCommand` (the one launch function), `send_notice` shape, `PosixFilePermissionsApi`, `with_token`, `TomlConfigRepository`, `FileCliPresenter` shims, `Shutdown.from_document`/`to_document`, `FakeGit` in `modules/publishing/usecases/fakes.py`.

**Read-only:** `designs/**`, `epics.md`, `sprint-status.yaml`, `_bmad/**`, `_input/**`.

## Tasks & Acceptance

**Execution:**
- domain: `runtime_deploy.py`, `runtime_repository.py`, `runtime_shims_repository.py`, `restart_limits.py` + `test_restart_limits.py`, `runtime_root.py`, `Profile` document methods + `test_config.py`, `Session.profile`, `Shutdown` mode/step fields + `test_shutdown.py`
- APIs: `git_api.tree_sha`/`archive` + `test_git_cli_api.py`; `process_api.rss_mb` + `test_posix_process_api.py`
- files: `file_runtime_repository.py` + `test_file_runtime_repository.py`, `file_runtime_shims_repository.py` + `test_file_runtime_shims_repository.py`
- control: `deploy_runtime_usecase.py` + `test_deploy_runtime_usecase.py`; `start_factory_usecase` wiring and its test; controller/module entry
- sessions: `restart_on_signal_usecase.py` + `test_restart_on_signal_usecase.py`; `relaunch.py` + test; `advance_stop_usecase` end reason; `count_compaction_usecase.py` + test; launch handler runtime; controller/module tests
- guarding and hook: `report_pre_compact_usecase.py` + test; controller/module tests; `hook_app` event test; the five settings files
- runner wiring: `runner_app.py` build + `test_runner_app.py`
- `tests/uat/testcases/TC-1.17-*.md`, `tests/uat/test-plan.md`, `tests/uat/run/2026-11-01-06/`

**Acceptance Criteria:**
- Given a new SHA of `.factory-runtime/` on `main`, when the runner sees it, then it deploys a read-only copy to `~/.celestia/<repo>/runtime/<sha>/`, points the shims and settings rendering at it, and restarts every session at its next safe point with `end_reason: runtime-update`.
- Given the runtime hash differs from the deployed SHA in a loop, then the runner records a guard alert and redeploys from `main`.
- Given a session passes its Profile `max_compactions`, `max_rss_mb` or `max_age_hours`, then it is restarted at a safe point (`signal-restart`) through the normal shutdown order, and `PreCompact` reports are counted per session for this check.
- Given a Profile changes, then a running session keeps its Profile and the new one applies at its next restart.

## Design Notes

**The tree SHA, not the commit.** `git rev-parse origin/main:.factory-runtime` names the folder's content, so a
commit that touches only `celestia/` or `docs/` deploys nothing. This is the "SHA of `.factory-runtime/`" the
Story asks for, and it is what `session.started.runtime_sha` records.

**Digest, then record.** The copy is extracted to `runtime/.<sha>.tmp/`, its files and folders lose their write
bits, the deployed `config/` is loaded, and only then is it renamed to `runtime/<sha>/` and recorded with a
digest of its paths and contents. A later loop recomputes that digest: a session that wrote into the tree (same
OS user) is found, the tree is replaced from `main`, and health problem `runtime` says so after three loops.

**One shutdown order, two records.** `Shutdown` keeps the Story 1.14 steps and gains a mode. A `stop` record is
the factory stop, `control.status` reads it as stopping and then stopped, and it finishes with `finished_at`. A
`restart` record is a list of per-session steps: it is `stopping` while it has a step, so the session refresh
leaves every status alone, and it is deleted once the last step relaunched. `control.stop` replaces it, which is
right: those sessions are stopping anyway.

**Why the relaunch waits for the next tick.** `LaunchSessionHandler._check_free` refuses a session id that
`claude agents --json` still lists, and the SIGKILL of this tick can still be listed on the next. The step keeps
`relaunch` and what the launch needs, the restart entry sends `LaunchSessionCommand` after `AdvanceStopUseCase`
marked the step done, and a refusal is retried on the next tick instead of losing the session.

**`>=`, not `>`.** A `max_compactions` of 2 restarts at the second compaction, and `max_age_hours` of 168 at the
168th hour: the Profile value is the cap, and the matrix pins both.

**`ps` through the process API.** `ps -o rss= -p <pid>` answers kilobytes; `PosixProcessApi.rss_mb` converts and
answers None when the process is gone, so a dead pid skips the RSS check instead of failing the tick. The
`agents` cache of `claude agents --json` is not used: the Design gives RSS to the registry `pid` (06-data-modeling).

**Where the deploy lives.** No design page names a module for the runtime deploy. It sits in `control`, the
module that owns start and stop and the one whose use cases already reach git and the shims, as the loop entry
`control.deploy-runtime`; `control.start` calls the same use case first, so a Factory started in the first
minute has a runtime to launch from. That is the one place a use case calls another inside a module, the same
way `control` already calls `sessions` by command.

**The alert the design cannot carry.** The Story asks the runner to record a guard alert for a runtime that
does not converge. `P_ALERT` closes `rule` to four values and requires an `agent_id` and a `session_id`, so a
runner-side alert has no shape it may write. The runner opens health problem `runtime` instead: it is the
surface `celestia status` prints, it survives a runner restart, and it closes on the first good deploy. The
gap and its fix are in `deferred-work.md`.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-1.17-*.md`, run folder `tests/uat/run/2026-11-01-06`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 491 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1577 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-06`):**
- TC-1.17-01 PASS: `main`'s `.factory-runtime` at `474cb8ea…` deployed to `runtime/474cb8ea…/` at 04:10:59 —
  590 files, 0 writable files, 0 writable folders, folder mode `dr-xr-xr-x`, `diff -r` against `git archive`
  identical, the record naming the SHA and its digest, all four shims naming it. The next commit
  (`111e3e78…`, `VERSION 0.1.1-uat`) deployed at 04:13:01 and the shims moved, with the first tree kept.
- TC-1.17-02 PASS: a `tampered = true` line added to the deploy's `factory.toml` came back at its 18
  committed lines with mode `-r--r--r--` on the next loop, which logged a second deploy of `474cb8ea…`.
- TC-1.17-03 PASS: `main`'s runtime with an empty `budget_usd_per_day` was refused `CF604` on three loops;
  the record and the two good trees stayed, and health problem `runtime` read "main's runtime c9369875 did
  not deploy in 3 loops: CF604 … The Agents keep the runtime they run.". `celestia status` printed
  `Budget used today: 0 %. 2 health problems.`
- TC-1.17-04 PASS: `po` launched with `max_compactions = 2` while the file on disk said 9; at 2 compactions
  the tick wrote one step (`mode restart`, `('po', 'signal-restart')`) with a `relaunch`, and `architect`
  (launched with 9, at 2 compactions) got none. The notice item named `runtime/111e3e78…`.
- TC-1.17-05 PASS: the deployed `celestia-hook pre-compact` with `trigger: auto`, run as a child of the
  session's pid, exited 0 and took `po` to `compactions 1, compactions_unplanned 1`; a second report made 2.
- TC-1.17-06 BLOCKED: the shutdown half ran for real — no final save, so SIGTERM after 180 s, SIGKILL after
  the 10 s grace, `session.ended` with `end_reason: signal-restart`, `final_save: false`, the entry removed.
  The relaunch was refused three times because the User's own Factory holds the display name `Nahida` on the
  private tmux server; the step was dropped and health problem `restart` opened. The relaunch on the
  deployed runtime needs a Mac with no Factory running.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 7 findings — high 0, medium 2, low 4, false 1, maybe-false 0
- findings:
  - `[medium]` `[defer]` A repeated runtime mismatch is a health problem, not the `guard.alert` record the
    acceptance criterion names: `P_ALERT` cannot express a runner-side alert. Recorded in `deferred-work.md`.
  - `[medium]` `[defer]` `Session.profile` and `Shutdown.mode` / `end_reason` / `relaunch` are fields the
    closed design schemas of `registry-sessions` and `stop.json` do not name. Recorded for a
    `bmad-correct-course` pass, as Story 1.14 recorded `stop.json` itself.
  - `[low]` `[patch]` The relaunch attempt counter kept its count for an Agent after a give-up, so a later
    restart would be dropped on its first refusal — it is cleared now, with a test.
  - `[low]` `[patch]` A `ps` that hangs or fails raised out of the RSS check; it now answers None, so the check
    is skipped and the tick goes on.
  - `[low]` `[patch]` A shim deleted by hand stayed missing when the deploy was already current; the loop
    rewrites the four shims on every entry, which is four small files a minute.
  - `[low]` `[reject]` `RestartOnSignalUseCase` takes eight collaborators: each is one outside call (registry,
  stop record, deploy, `ps`, launch command, records, bus, health) and the design's own `RefreshSessionStatusUseCase`
  takes ten the same way.
  - `[low]` `[reject]` The relaunch is attempted by the restart entry rather than by the stop entry: after a
  SIGKILL, `claude agents --json` can still list the dead pid, and `LaunchSessionHandler` would refuse the
  session id. Waiting one tick makes the one launch function work every time.

## Auto Run Result

Status: in-review. The change is uncommitted: this run's instructions forbid the agent to commit, so the
leader reviews the diff and commits.

Summary: the runner now reads the tree SHA of `.factory-runtime/` on `origin/main`, copies that tree read-only
to `~/.celestia/<repo>/runtime/<sha>/`, checks its `config/` before recording it, points the four shims and
every launch at it, and redeploys a copy that changed on disk. A `tick` entry restarts an idle session
through the Story 1.14 shutdown order when its runtime SHA is not the deployed one (`runtime-update`) or when
the Profile it launched with reaches `max_compactions`, `max_rss_mb` or `max_age_hours` (`signal-restart`), and
launches it again. `PreCompact` reports are counted per session.

Files changed:
- `shared/domain/entities/runtime_deploy.py` — new: the deploy a session runs.
- `shared/domain/repositories/runtime_repository.py`, `runtime_shims_repository.py` — new interfaces.
- `shared/domain/rules/restart_limits.py`, `runtime_root.py` — new: the restart cause, the launch argv prefix.
- `shared/domain/entities/config.py` — `Profile.to_document` / `from_document`.
- `shared/domain/entities/session.py` — `profile`.
- `shared/domain/entities/shutdown.py` — `mode`, `end_reason`, `relaunch`, `without_session`.
- `shared/domain/types/session_verdict.py` — the eight `EndReason` values.
- `shared/domain/apis/git_api.py` — `tree_sha`, `archive`; `process_api.py` — `rss_mb`.
- `shared/domain/rules/inbox.py` — `notice()`.
- `shared/domain/rules/render_settings.py` — `PreCompact` is a pinned hook.
- `shared/domain/types/factory_home.py` — `runtime`, `runtime_record`.
- `shared/api/impl/git_cli_api.py`, `posix_process_api.py` — the two implementations.
- `shared/files/repositories/file_runtime_repository.py` — new: copy, modes, digest, record.
- `shared/files/repositories/file_runtime_shims_repository.py` — new: the four shims of one runtime.
- `shared/files/repositories/json_registry_repository.py` — the entry's Profile.
- `modules/control/usecases/deploy_runtime_usecase.py` — new: the deploy.
- `modules/control/usecases/start_factory_usecase.py` — deploys before the first launch.
- `modules/control/control_controller.py`, `control_module.py` — the `control.deploy-runtime` entry.
- `modules/sessions/usecases/restart_on_signal_usecase.py` — new: the safe point, the step, the relaunch.
- `modules/sessions/usecases/relaunch.py` — new: the one relaunch command.
- `modules/sessions/usecases/count_compaction_usecase.py` — new: `hook.pre-compact`.
- `modules/sessions/usecases/advance_stop_usecase.py` — the step's end reason, the restart record.
- `modules/sessions/usecases/refresh_session_status_usecase.py` — reuses the relaunch command.
- `modules/sessions/commands/handlers/launch_session_handler.py` — one runtime callable for settings, argv, SHA.
- `modules/sessions/sessions_controller.py`, `sessions_module.py` — `hook.pre-compact`, `sessions.restart-on-signal`.
- `modules/guarding/usecases/report_pre_compact_usecase.py` — new; `guarding_controller.py`, `guarding_module.py`.
- `apps/hook_app.py` — the `pre-compact` event.
- `apps/runner_app.py` — the runtime repository, the deploy use case, the shims, the launch runtime.
- `settings/*.json` — a `PreCompact` hook in each of the five Role files.
- Tests: `test_restart_limits.py` (15), `test_file_runtime_repository.py` (5),
  `test_file_runtime_shims_repository.py` (2), `test_deploy_runtime_usecase.py` (11),
  `test_restart_on_signal_usecase.py` (18), `test_count_compaction_usecase.py` (8), `test_relaunch.py` (3),
  `test_report_pre_compact_usecase.py` (5), plus the changed suite files (1577 tests in all).
- `tests/uat/` — six cases, the test-plan rows, the run in `2026-11-01-06`.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the five gaps of this Story.

Review findings: no review subagent was available in this harness, so the pass is a self-review over the
diff. Patches applied: three (low). Deferred: two (medium). Rejected: two low. Follow-up review recommended:
false.

Residual risks: the runner keeps running the code it started with until launchd starts it again; deployed
trees are never removed; a restart makes `control.status` read `stopping` for its few seconds, which is true
but not the word `restarting`.
