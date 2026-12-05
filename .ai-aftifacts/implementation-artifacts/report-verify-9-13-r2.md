# Verify report — Story 9.13, round 2

Story 9.13 The runner runs the code it deployed (`epics.md:2506-2520`; CAP-13; AD-1).
Branch `feat/9-13-runner-runs-deployed`, head `10bd6851`, base `main` `11fa38ba`.
Round-1 fix `10bd6851`. Verifier: independent of the builder. Verdict: **PASS** on both ACs, with two
record defects and one reload-recovery defect that the User should accept before merge.

## Gates (own run)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest -q` | **6336 passed, 0 failed** (384.05 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Gate 3 count matches the record (`spec-9-13…:124`, `report-build-9-13.md:60-61`).

## Rows A-H

| Row | Code | Verdict |
| --- | --- | --- |
| A fresh home | `cli_app.py:224-226` takes the checkout path when `home.gate` is not a clone; `_install_checkout_runtime` (`:285-292`) installs `RUNTIME` under `tree_digest(RUNTIME)[:40]` and points the shims at it | OK — `test_should_deploy_the_checkout_runtime_when_the_home_has_no_gate` asserts the record and the plist program |
| B durable reload | `restart_runner_usecase.py:56-72`: `deployed()` is the only request; no in-memory ask remains; `_reloaded` is only the once-per-process guard | OK — `test_should_reload_a_tree_the_record_names_after_a_runner_restart` (`:145`) |
| C retry and health | `macos_launchd_api.py:82-98` five bootstrap attempts, then `$5` previous plist and `$7` marker; `write_plist` copies `.previous` before the write; `restart_runner_usecase.py:96-127` turns the marker into one `runtime-reload` row | OK for the failure path; see Finding 1 for the recovery path |
| D end-to-end | `test_runner_app.py:1566-1632` builds the old process with `launchd=FakeRunnerLaunchd`, fires `loop`, asserts plist program, one reload and the last entry, then builds the next process from the new tree and asserts `runtime_sha` plus the kept session | OK, no hand-built use case |
| E order | `_move_restart_last` (`runner_app.py:859-863`) called from the config-good hook (`:517`) and the build end (`:810`) | OK — both order tests assert the last entry |
| F first-start plist program | `test_runner_commands.py:142-147` asserts `program_arguments[3]`; `test_should_name_the_deployed_runtime…` asserts the full tuple | OK |
| G guards | gone tree redeploys (`runner_commands.py:134-136`); stop blocks (`restart_runner_usecase.py:66`); per-copy staging and archive (`file_runtime_repository.py:63-73`); prune keeps session trees (`:122-136`) | OK; see Finding 2 |
| H docs | report gate row measured; UAT case harness now FULL, sources `origin/main` and writes the session evidence; plan row unchanged and still `NOT RUN` | Partial; see Findings 3 and 4 |

## Mutations (own edits, each restored; `git status --short runtime/` empty)

| Mutation | Test | Result |
| --- | --- | --- |
| A: `deploy()` always gate-only (`cli_app.py:224`) | `test_cli_app.py -k home_has_no_gate` | **RED** — exit 3, CF604 "no .factory-runtime/ is deployed" |
| B: reload requires a memory request (`_requested != deployed.sha`) | `test_restart_runner_usecase.py` | **RED** — 9 failed, incl. `…reload_a_tree_the_record_names_after_a_runner_restart` |
| C: one bootstrap attempt, no retry | `test_macos_launchd_api.py` | **RED** — 2 bootstraps, expected 6 (`:239`) |
| D: drop the restart entry from the loop | `test_runner_app.py -k reload_the_running_runner_into_the_deployed_tree` | **RED** — `[job] = mock_launchd.jobs` gets 0 (`:1608`) |
| E: drop the hook reorder call (`runner_app.py:517`) | `test_runner_app.py -k "add_publishing_entries or register_publishing_entries"` | **RED** — the repaired-config test's last-entry assertion |
| G.4: `protected = {live, running}` | `test_file_runtime_repository.py -k session_still_runs` | **RED** — the session's tree was pruned |

## AC check

**AC1 PASS.** `cli_app.py:218-219` builds the job from the resolved root; `runner_commands.py:133-140` reads
the record, refuses a tree that is gone, deploys when none is recorded, and writes no plist on `CF604`.
A fresh home deploys the installer's own tree (`cli_app.py:224-226,285-292`), so the job names
`<home>/runtime/<sha>/celestia/apps/runner_app.py`, never the checkout.

**AC2 PASS.** `registry/runtime.json` is the durable request (`restart_runner_usecase.py:56-72`); the gate
waits for the last non-`DOWN` session on the old tree; one detached child stops the runner and bootstraps
the new plist with a fallback. The end-to-end test proves the next process answers the new `runtime_sha`
and keeps the registered session. Adoption is the first tick's existing behaviour
(`refresh_session_status_usecase.py` + the pre-existing live-agent test).

## Dependency

No change: `cli_app.py:3` still declares only `jsonschema==4.26.0`, already a `runner_app.py:3`
dependency; `pyproject.toml` holds none. The constraint holds.

## Findings

1. **Defect (medium-low).** After a failed reload the child bootstraps the previous plist and writes
   `registry/reload.json`. The next process runs that old tree and reports `runtime-reload`. Once the
   User does the thing the message says (`celestia start`), the runner runs the recorded tree, so
   `restart_runner_usecase.py:57-60` neither reports nor clears: the marker and the health problem stay
   until a newer deploy. Measured with the test fakes: marker `True`, problems
   `{'runtime-reload': 'the runner could not reload into runtime b7e2c9d0'}` after `execute()` with
   `running_sha == deployed.sha` and the marker naming that SHA. Fix: clear when
   `failed == deployed.sha == self._running_sha`.
2. **Defect (low).** Staging folders are now unique and dot-named (`file_runtime_repository.py:63-73`)
   and `_prune` skips dot names (`:130`). A runner killed mid-deploy leaves a full runtime copy that
   nothing removes; the old fixed name `.<sha>.tmp` was pruned by the next deploy.
3. **Record.** `report-build-9-13.md:9` still says "One commit on this branch"; there are two
   (`9beeca9c`, `10bd6851`).
4. **Record.** The UAT case now claims a FULL harness though it has never run, while `spec-9-13…:104`
   still says the GUI-domain child is unproven. The claim is reasonable for pid plus `runtime_sha`;
   say in the case that it is unmeasured until the run.
5. **Nit.** `cli_app.py:316` uses the 3.14 parenthesis-free `except` form; every other handler in the
   diff uses parentheses. Legal, ruff-clean, inconsistent.

## Smells in this diff

No Shotgun Surgery or Feature Envy. `RestartRunnerUseCase` now takes nine constructor arguments
(Long Parameter List): two of them (`stop`, `health`) serve one guard and one report each; accepted for
one caller, but a `RunnerFacts` value would be the natural tidy. `_move_restart_last` mutates a list in
place — the only shape that keeps the timer entries current, accepted.
