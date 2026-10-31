---
title: 'Story 1.10: Guards that keep Agents inside their lane'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '4bea5c9ea02621a335add5259f173b97a1a24a34'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Agents run with permissions that allow `Bash`, `Write` and `Edit` everywhere. Nothing stops a Role from editing the Blueprint, the guards themselves, or writing to GitHub with `gh` in place of the runner. The `guarding` module, the hook app and the two guard binaries do not exist.

**Approach:** Ships a hook app that answers two Claude Code events from local data: `SessionStart` ends a session without the Factory marker (`CF207`), and `PreToolUse` denies a Protected write (`CF202`) or a `gh` write (`CF204`) and reports a `guard.alert`. The runner records alerts through `hook.alert` and drains `spool/hooks.jsonl` at start. Role settings register the two hooks; the runner writes `bin/celestia-hook` and `~/.celestia/bin/celestia-guard`; the installer adds the guard entry to the product repo's `.claude/settings.json`.

## Boundaries & Constraints

**Always:** D18 layers. `shared/domain/` decides, `shared/transports/hooks/` parses stdin and prints, `modules/guarding` holds the use cases. Path and command rules are pure functions in `shared/domain/rules/`. Fail closed: any error in a deny hook becomes the deny answer, never an exit that lets the tool run. Hooks never write `.factory/` and never wait long: a runner call uses 1 s connect / 2 s answer.

**Decisions (2026-10-31):**
- Role rows at `PreToolUse` use the Role only; no PR kind exists yet. PO: Plan row plus Blueprint `intent/`, `prds/`, `holdouts/`; Architect: Blueprint `architecture/`, `design/`; Delivery Manager: Retro row; Review Lead and App Validator: no Protected write; Operations Director: Proposal row; Dev: Story row with no own-spec exception (Epic 4 supplies the Story id). `factory_wiki_path` is denied to every Role.
- `gh_write_command` denies `gh pr|issue|release|repo|label|workflow` subcommands that write, and `gh api` with `-X`/`--method` other than GET. `gh pr view`, `gh issue list`, `gh api` GET stay allowed; the runner owns writes (D12).
- `SessionStart` decides locally: deny when `FACTORY_SETTINGS_MARKER` is empty, or when the registry holds this session id with another marker. A session id not yet registered is allowed, because the launch writes the registry after the window opens.
- A hook that raises prints the `CF202` deny for `PreToolUse` and `continue:false` `CF207` for `SessionStart`. Claude Code's own timeout kill is `[ASSUMPTION]`, proved by the Story 1.18 smoke test.
- Settings register only `SessionStart` (timeout 10) and `PreToolUse` (timeout 5); the other six events arrive with Stories 1.11–1.15. `SessionStart` allows with no stdout; `watchPaths` arrives with the doorbell in Story 1.12.
- The installer merges the guard entry into an existing `.claude/settings.json` and never drops a key the User has; a second install does not duplicate the entry.
- Spool line: one JSON object `{"method": "hook.alert", "params": {...}}`; the runner replays it through `RecordAlertUseCase`, then truncates the drained lines.
- Design deltas go in `sprint-change-proposal-2026-10-31-guard-contract.md`.

**Never:** Lab Agents, holdout reads (`CF203`, Story 4.6), doorbell, compaction, wake, `Stop`/`PostToolUse` events, sandbox profiles, a guard on the `celestia` CLI, real `claude`, tmux or iTerm2 in a test.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Protected write | `po` writes `epics.md` in its worktree | allow, no stdout | N/A |
| Protected write outside the row | `review-lead` writes `.github/workflows/ci.yml` | deny + alert | `CF202` |
| Wiki path | any Role writes `factory_wiki_path` | deny + alert | `CF202` |
| User Priorities | `dev` writes `user_priorities_path` | deny + alert | `CF202` |
| Guard file | any Role writes `.claude/settings*.json` | deny + alert | `CF202` |
| Proposal row | `operations-director` writes `.factory-runtime/**` | allow | N/A |
| Plain source | `architect` writes `src/auth/lock.py` | allow | N/A |
| `gh` write | `Bash`: `gh pr merge 42 --squash` | deny + alert | `CF204` |
| `gh` write via api | `Bash`: `gh api -X POST repos/o/r/issues` | deny + alert | `CF204` |
| `gh` read | `Bash`: `gh pr view 42` | allow | N/A |
| Hook raises | rule module raises | deny; `CF202` message | printed |
| Session with marker | marker matches registry | allow, no stdout | N/A |
| Session, no marker | env marker absent | `continue:false` | `CF207` |
| Session, wrong marker | registry holds another marker | `continue:false` | `CF207` |
| Session, unregistered id | marker present, no registry entry | allow | N/A |
| User session | cwd outside `~/.celestia/*/work/` | `celestia-guard` allows, no output | N/A |
| Runner down | socket refuses | deny decided locally; alert appended to spool | N/A |
| Drain | runner start with two spool lines | two `guard.alert` records; spool empty | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/protected_path.py` -- new; `may_write(role, worktree, path, priorities, wiki) -> bool`; `PurePosixPath.full_match` on the path relative to the worktree
- `shared/domain/rules/gh_write_command.py` -- new; `is_gh_write(command: str) -> bool`; `shlex.split`, then the subcommand table
- `shared/domain/rules/session_marker.py` -- new; `marker_allows(env_marker, session_entry) -> bool`
- `shared/domain/apis/spool_api.py`, `shared/api/impl/spool_file_api.py` -- new; `append(report)`, `drain() -> list[dict]`; `flock` like `jsonl_record_repository.py:134`
- `shared/transports/hooks/hook_io.py` -- new; read one JSON object from stdin, write the answer, map a raise to the deny answer
- `modules/guarding/` -- new module: `guarding_controller.py`, `guarding_module.py`, use cases `check_session_start_usecase.py`, `check_tool_use_usecase.py`, requests/responses, `USE_CASES`
- `apps/hook_app.py` -- new; `hook_app.py <event>`, mirrors `apps/factory_exec.py` bootstrap (`sys.path.insert` of `parents[2]`) and resolves `FACTORY_HOME` like `shared/transports/cli/runner_commands.py:33`
- `modules/observing/` -- new module: `observing_controller.py` (`hook.alert`), `usecases/record_alert_usecase.py`, `usecases/drain_spool_usecase.py`, presenters
- `shared/domain/entities/record.py`, `shared/files/repositories/jsonl_record_repository.py` -- reuse; append `guard.alert` to `alerts.jsonl`
- `apps/runner_app.py` -- merge `observing_module.rpc_methods(observing)` into the `RpcServer` method map (`:213`); drain the spool at build; write the two shims
- `shared/files/repositories/file_cli_shim_repository.py` -- add `celestia-hook`; new `file_guard_shim_repository.py` for `~/.celestia/bin/celestia-guard`
- `runtime/settings/{po,architect,delivery-manager,review-lead,operations-director}.json` -- add the `hooks` block with `{{home}}/bin/celestia-hook`
- `installer/install.mjs` -- merge the `SessionStart` guard entry into `.claude/settings.json`; `installer/test_install.mjs` covers absent, present-with-keys, and re-install
- `shared/domain/constants/timings.py` -- `HOOK_ANSWER_TIMEOUT` 2 s (connect reuses `RUNNER_CONNECT_TIMEOUT`)
- Do not touch: `StartFactoryUseCase`, `LaunchSessionHandler` launch flow, `render_settings` pins, the CLI.

## Tasks & Acceptance

**Execution:**
- [x] `shared/domain/rules/{protected_path,gh_write_command,session_marker}.py` + tests -- table fixtures per Role and per `gh` form
- [x] `shared/domain/apis/spool_api.py`, `shared/api/impl/spool_file_api.py` + test -- append under `flock`, drain truncates only drained lines
- [x] `shared/transports/hooks/hook_io.py` + test -- stdin object, answer written, raise becomes the deny answer
- [x] `modules/guarding/**` + tests -- both use cases, runner-up and runner-down, spool and `hook.alert` paths
- [x] `apps/hook_app.py` + test -- argv per event, exit code 0, `FACTORY_HOME` resolution, no real socket or `claude`
- [x] `modules/observing/**` + tests -- `hook.alert` appends `guard.alert`; drain replays then truncates
- [x] `apps/runner_app.py` + test -- methods include `hook.alert`; start drains the spool; shims written
- [x] `shared/files/repositories/{file_cli_shim_repository,file_guard_shim_repository}.py` + tests -- exact bytes and modes
- [x] `runtime/settings/*.json` + `shared/domain/rules/test_render_settings.py` -- the two hooks render with the launch home
- [x] `installer/install.mjs` + `installer/test_install.mjs` -- merge, keep User keys, idempotent
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-guard-contract.md`

**Acceptance Criteria:**
- Given the hook app with a fake runner and a worktree, when a `PreToolUse` input writes `.github/workflows/ci.yml` as `review-lead`, then stdout is the `PreToolUse` deny object with `CF202`, the exit code is 0, and one `hook.alert` reached the runner with `rule: protected-path`.
- Given the runner socket refuses, when the same input arrives, then the deny answer is unchanged and one line is appended to `spool/hooks.jsonl`.
- Given a `SessionStart` input with no `FACTORY_SETTINGS_MARKER`, when the hook answers, then stdout is `{"continue": false, "stopReason": "CF207 …"}` and the exit code is 0.
- Given two lines in the spool, when the runner starts, then `alerts.jsonl` holds two `guard.alert` records and the spool is empty.
- Given the Role settings are rendered, when the marker is compared, then `hooks.SessionStart` runs `{{home}}/bin/celestia-hook session-start` with timeout 10 and `hooks.PreToolUse` runs `pre-tool-use` with timeout 5.

## Implementation Notes

- `GUARD_FILES = (".claude/settings*.json",)` in `protected_path.py`: the file a live session runs at once. The User confirmed on 2026-10-31 that `.factory-runtime/**` stays with the Operations Director.
- `may_write` works on the case-folded path relative to the worktree, because APFS ignores case: `.Claude/settings.json` is the guard file. A path outside the worktree is refused, and a write tool that names no path raises, so the hook denies it.
- The `gh` rule looks only at a `gh` word in command position: the first word, after a `;`/`&&`/`|`, or after `NAME=value`. So `git commit -m "gh pr merge"` stays allowed. A command `shlex` cannot read is denied. Known holes: `bash -c "gh pr merge"`, `xargs gh …`, and `gh api -f`/`--input` with no method flag (proposal §1.9).
- `CheckToolUse` spools the alert when the runner raises (socket down) or answers a failure (a busy record file), so a drain retries it; the hook's `request_id` makes the retry one record.
- The hook reads `user_priorities_path` and `factory_wiki_path` with `tomllib`, not through `TomlConfigRepository`: a broken `quality.toml`, Profile or Term Set must not deny every write. A `factory.toml` it cannot read denies (CF608).
- The project guard is `shared/transports/hooks/project_guard.py`, not a `GuardingController` method: its process has no `FACTORY_HOME`, so it cannot build the Role use cases. `celestia-guard` runs `hook_app.py guard-session-start`.
- The runner keeps the spool when `gate/state/` is absent: a `guard.alert` append would create `gate/state/.factory/`, and a non-empty `gate/` stops the first `git clone` of `PrepareStateUseCase`. A pre-gate spool waits for the next start.
- The runner drains at build only; `modules.md` also lists the `loop` timer, which no acceptance criterion needs yet.
- The guard file is `.claude/settings*.json`, refused to every Role. `.factory-runtime/**` stays inside the Operations Director's Proposal row (AD-23): the runtime a session runs lives in `~/.celestia/<repo>/runtime/<sha>/`, so a worktree copy cannot switch a live guard off.
- Smells accepted: Long Parameter List, `hook_app.main` (5 parameters, like `cli_app.main`; test seams for the environment and the streams). Data Clumps, the three `FACTORY_*` environment values read per hook: they arrive together from one launch, and a type for them would serve one caller. None found for the other guide words.

- Review round 1 (2026-10-31): one journal per runner, so an alert survives a state commit; `hook.alert` refuses with `CF601` until `gate/state/` exists, so the hook spools; the drain re-appends what did not record and drops a report of an unknown method; `broken_pins` pins both hook commands; `gh` is read in every command position, wrappers and glued separators included, and an unknown group writes; `may_write` requires the two config paths and case-folds their globs; alert rules and the 300-character limit live in `shared/domain/constants/alerts.py`; the alert binds the caller's session id; `hook_app` usage errors exit 1; a failed shim or drain no longer stops the runner.

## Spec Change Log

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| BH-1 | blind, edge | Only the first `gh` in command position is read, so `gh pr view 42 && gh pr merge 43` passes | medium | patch (G1) | Measured: `is_gh_write("gh pr view 42 && gh pr merge 43") == False`; `_gh_command_word` returns the first match |
| BH-2 | blind, edge | Glued separators and prefix words hide `gh`: `cd x&&gh pr merge`, `sudo gh pr merge` | medium | patch (G1) | Measured False for both; `shlex.split` keeps `x&&gh` as one word, and `sudo` is not a separator |
| BH-3 | blind | The observing store and the commit use two `FileWriteJournal` objects, each caching its own set | high | patch (G2) | `file_write_journal.py:43-50` caches `_paths`; after `CommitStateUseCase` clears the journal, the next `alerts.jsonl` append is never noted, and `runner_wrote` rejects it |
| BH-4 | blind, edge | `hook.alert` writes a record before `gate/state/` exists, which stops the first gate clone | medium | patch (G3) | `_drain_spool` guards the same hazard (`runner_app.py:339`); `RecordAlertUseCase` does not |
| BH-5 | blind, edge | The drain truncates before replay and drops a failed report | medium | patch (G4) | `spool_file_api.py:55-58` rewrites the file before it returns the reports; `drain_spool_usecase.py:43` logs and drops a `FactoryError` |
| BH-6 | blind | `broken_pins` does not pin the two guards, so a rendered file without `hooks` passes `CF608` | medium | patch (G5) | `render_settings.py:26-35` checks three pins, the mode and the marker only |
| BH-7 | blind | `SessionStart` allows with no stdout while the design schema requires `watchPaths`; the proposal omits the delta | low | patch (G6) | `hook-io.schema.json:94-115` requires `stdout` for every `SessionStart`; `hooks.md` gives `watchPaths` from Story 1.12 |
| BH-8 | blind | `SessionStart` reports no alert, so `not-factory-session` and `holdout-read` have no writer | low | reject | The epic AC for 1.10 asks only for `CF207`; wiring a report is new behaviour no story asks for yet |
| BH-9 | blind | `hook_app` returns exit 2 for a usage error, and exit 2 is the doorbell form | low | patch | `hook_app.py:38` with `hook_io.py:44-45`; one line, and a wrong event must not block a tool call |
| BH-10 | blind, edge | A spool lock timeout or an unwritable `bin/` aborts the runner start | medium | patch (G7) | `runner_app.py:180,221` call `_install_hook_shims` and `_drain_spool` inside `build_runner`, which `main` does not guard |
| BH-11 | blind | `may_write` defaults the two security paths to `""`, which disables both checks | low | patch | `protected_path.py:71`; one caller, so making them required is a direct correction |
| BH-12 | blind | Config path globs are not case-folded while the path is, so a mixed-case path is never refused | medium | patch (G8) | Measured: `may_write(DEV, w, w/"Docs/priorities.md", "Docs/priorities.md", "Docs/Wiki/") == True` |
| BH-13 | blind | The 300-character alert limit is duplicated, and `rule` is never checked against the enum | low | patch | `check_tool_use_usecase.py:17` copies `P_ALERT`'s `maxLength`; an unknown rule fails the append and the drain then drops it |
| BH-14 | blind, edge | The alert keeps the input `session_id`; the drain records the spooled `agent_id` | low | reject | The live route rebinds `agent_id` (`observing_controller.py:24`); the drain has no peer to bind. The fix is a new registry check, not a direct correction |
| BH-15 | blind | The Delivery Manager may rewrite the whole `sprint-status.yaml`, where AD-23 says "retro keys" | low | patch (G9) | A glob cannot express one key; the proposal must record the widening |
| BH-16 | blind | `mergeGuardHook` writes without `mkdir`, temp-and-rename, or a test for an existing `SessionStart` entry | low | patch | `install.mjs:163`; `.claude/` always exists after the tree copy, and a write error reaches `cli.mjs`'s `CF999` |
| BH-17 | blind | `celestia-guard` ignores `"$@"`; the shared shim follows the last runner to start | low | reject | The settings word `session-start` matches the guard event by design, and the proposal records the last-writer rule |
| BH-18 | blind | A complete JSON line with no trailing newline stays in the spool forever | low | reject | `append` always writes the newline; only a hand-edited file reaches this state |
| BH-19 | blind | No test asserts that a hook never writes `.factory/` | low | patch | One assertion in `test_hook_app.py` pins an intent rule |
| EH-1 | edge | Same as BH-1 | medium | patch (G1) | Same root cause |
| EH-2 | edge | An unknown `gh` group is allowed before its subcommand is read (`gh secret set`) | medium | patch (G10) | Measured `is_gh_write("gh secret set FOO") == False`; `gh_write_command.py:59` returns False outside the table |
| EH-3 | edge | `Bash` redirects and `tee` never reach `protected_path` | false | reject | The epic AC names `Write`, `Edit`, `MultiEdit` and `NotebookEdit`; AD-9 gives the `Bash` cover to a `[POST-MVP]` sandbox |
| EH-4 | edge | Same as BH-10 | medium | patch (G7) | Same root cause |
| EH-5 | edge | A missing `uv` leaves the shims calling bare `uv` | low | reject | The installer refuses a Mac without `uv`, and Story 1.8's `bin/celestia` has the same fallback |
| EH-6 | edge | A symlink inside the worktree escapes the lexical check | low | reject | Catching it needs `realpath`, which adds file I/O to a pure rule; the post-MVP sandbox covers this class |
| EH-7 | edge | `hook.alert` keeps the input `session_id` instead of the bound caller's | low | patch | `observing_controller.py:24` binds `agent_id` only, and `caller.session_id` is at hand |
| EH-8 | edge | A cwd in a subfolder denies the Agent its own sibling writes | low | reject | PreToolUse carries the session cwd, and the answer is fail-closed, as AD-9 requires |
| EH-9 | edge | The installer's `celestia-guard` command exits 0 when the binary is missing | false | reject | `hooks.md:48` states this case: the guard binary is missing means allow |
| EH-10 | edge | The spool waits for `gate/state/` | medium | patch (G3) | Same root cause as BH-4 |
| VG-1 | verification-gap | `hook_app`'s default `RUNTIME / "config"` is never observed by a test | medium | patch | Pre-verified: a wrong default leaves every test green and denies every write |
| VG-2 | verification-gap | The 2 s `HOOK_ANSWER_TIMEOUT` wiring is never observed | medium | patch | Pre-verified: dropping the argument falls back to 30 s with every test green |
| VG-3 | verification-gap | The `SessionStart` branch of `guarding_module.refused` never runs | medium | patch | Pre-verified: swapping the branches leaves every test green |
| VG-4 | verification gap (other) | The `hook.alert` params add `agent_id` and `request_id`, and `data` is not empty; the proposal omits `03-ingress-api` | medium | patch (G11) | `designs/03-ingress-api/rpc/hook.alert.schema.json` is `additionalProperties: false` on four fields |
| VG-5 | verification gap (other) | Same as BH-5, plus an uncaught `OSError` from the record store | medium | patch (G4) | `JsonlRecordRepository.append` can raise a raw `OSError` from `mkdir`/`open` |
| VG-6 | verification gap (other) | A test name promises ordering that it does not assert | low | patch | `test_spool_file_api.py:36` asserts the line count only |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass

**Observed (2026-10-31, after review round 1):**
- `uv run --no-project --with ruff ruff format --check`: `288 files already formatted`.
- `uv run --no-project --with ruff ruff check`: `All checks passed!`.
- `uv run --no-project --with pytest --with jsonschema pytest`: `946 passed`.
- `node --test "installer/**/test_*.mjs"`: `25 pass`.
- A real `uv run --no-project runtime/celestia/apps/hook_app.py pre-tool-use` with `FACTORY_HOME` set and no runner: exit 0, the `CF202` deny object on stdout, and one `hook.alert` line in `spool/hooks.jsonl`. The same app with `session-start` and no marker prints `{"continue": false, "stopReason": "CF207 …"}`; with the matching marker it prints nothing.
