# Code review — Story 9.13, Round 2, lens Blind Hunter

Object: `git diff 9beeca9c..10bd6851` on `feat/9-13-runner-runs-deployed`; context `11fa38ba..10bd6851`.
Story: `epics.md:2506-2520`; CAP-13; AD-1.
Session `review-blind-hunter-r2-s9-13`, model deepseek-v4.1-flash, effort high. No file was edited.
Round 1 read: `review-blind-hunter-r1-s9-13.md`, `review-edge-cases-hunter-r1-s9-13.md`,
`review-verification-gap-finder-r1-s9-13.md`, `report-verify-9-13-r1.md`.

Method: path walk over every changed hunk, then each round-1 row the fix claims. The question for each
fix: **what does it break, and what does it leave reachable?** The changed tests were run: 90 pass in the
five use-case/API/repository files; the new loop, order and checkout-install tests pass.

## Counts

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 7 |
| low | 4 |
| **total** | **12** |

## Highest

**H1 (high): the new liveness test can never be true in production.** `_live_on_old_tree` excludes
`SessionStatus.DOWN`, but nothing in production writes `DOWN` to a registry entry. A dead or ended
session keeps `idle`, so it still blocks the reload forever.

---

## Findings

### H1 — HIGH — the dead-session exclusion tests a status production never writes

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:91`

```python
        return any(
            entry.runtime_sha == self._running_sha and entry.status is not SessionStatus.DOWN
            for entry in sessions
        )
```

What is wrong: `SessionStatus.DOWN` has no writer outside tests. `grep -rn "SessionStatus.DOWN"` over
`runtime/celestia` (non-test) returns only this line, `status_summary.py:40`, and a `control.status`
view (`get_status_usecase.py:127`, which writes no registry entry). A session ends in
`refresh_session_status_usecase.py:189` `_end`: it appends `session.ended` and **does not change the
entry's status**; `_follow` saves only `idle`/`busy`/`blocked` (`:186`, `session_health.py:15`). So the
entry keeps `idle`. Two real paths keep a dead entry at the old SHA: a DEV session
(`refresh_session_status_usecase.py:143` `continue`s without resume until the reconcile dispatches a new
one) and any session whose crash budget is spent (`verdict_for` → `keep`, `:126`). For those,
`_live_on_old_tree()` stays `True`, `execute` returns at `:66`, and the runner never adopts the deploy
until the User starts it — the exact defect the Story removes.

`test_should_keep_the_tree_when_a_dead_session_still_records_the_old_one`
(`test_restart_runner_usecase.py:187`) writes `status=SessionStatus.DOWN` by hand, so it proves a branch
production cannot take.

Smallest fix: save `status=SessionStatus.DOWN` when `_end` records the end (the resume replaces it on
relaunch), or test liveness from the pid/window set. Add a test that ends an entry the way
`refresh_session_status` does, then reloads.

### M1 — MEDIUM — a recovered reload leaves `runtime-reload` on `celestia status` forever

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:58`

```python
        if deployed is None or deployed.sha == self._running_sha or deployed.sha == self._reloaded:
            # A failure of a tree that no longer is the deploy is stale: the next deploy may retry.
            if failed is not None and (deployed is None or failed != deployed.sha):
                self._clear_failure()
            return
```

What is wrong: `_clear_failure` (`:117`) is the only caller of `health.remove(RELOAD_PROBLEM)`. On a
**successful** reload the child deletes the marker (`macos_launchd_api.py:101` `rm -f "$7"`), so in the
next process `failed is None` and the early branch takes no clear. The runner now answers the deploy, but
the `runtime-reload` row the failed attempt wrote stays in `registry/health.json` for good; every later
`celestia status` reports one health problem that is false. Demonstrated against the real use case with a
stub health store: an `execute()` where `deployed.sha == running_sha` and no marker returns with
`{"runtime-reload": ...}` intact.

Smallest fix: in that early branch, call `_clear_failure()` when the running tree is the deploy or the
marker names another SHA — `if failed is None or failed != deployed.sha: self._clear_failure()`.
Add a test: marker gone, running == deployed, a pre-seeded health row, one `execute`, row removed.

### M2 — MEDIUM — the previous-plist fallback can point at the tree that just failed

`runtime/celestia/shared/api/impl/macos_launchd_api.py:60`

```python
        if plist.exists():
            shutil.copy2(plist, _previous(plist))
```

What is wrong: `.previous` is refreshed from the plist **file**, not from the tree the job runs. A failed
reload leaves the file naming the failed tree B (it was written before the spawn) while the child boots
`.previous` (A). The next deploy C calls `write_plist(C)` and copies **B** over `.previous`, so the
fallback for C is the tree B that already failed. The docstring's promise ("the Factory stays up on the
tree it ran") is false on the second failure; `macos_launchd_api.py:100`
`if [ -f "$5" ]; then launchctl bootstrap "$3" "$5"; fi` then bootstraps a known-bad plist, with the
marker naming C, and the Factory stays down.
`test_should_keep_the_loaded_plist_when_a_new_one_is_written` pins the first step (previous = A) and so
locks this in.

Smallest fix: write the fallback from the running tree at reload time (the use case knows
`self._running_sha`; pass `home.runtime / running_sha` into `build_runner`'s `job`) instead of copying
the current file, or have the child bootstrap the plist that `launchctl print` says is loaded.

### M3 — MEDIUM — the failure message tells the User to take a working Factory down

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:108`

```python
        message = (
            f"the runner could not reload into runtime {sha[:8]}; it kept the tree it runs. "
            "Run `celestia start` to load the deploy again."
        )
```

What is wrong: `celestia start` with a live runner and a record calls `runner_commands.start:142`
`launchd.restart(...)`. `MacosLaunchdApi.restart` (`:67-84`) **boots the working job out first**, then
bootstraps the plist that just failed, with no `.previous` fallback. The only thing on screen is the
advice that removes the fallback tree from service; a persistent bootstrap failure then leaves the
Factory down with the record still naming the bad tree, and `start` never redeploys because the record's
`root.is_dir()` is true (`runner_commands.py:138`), so main's fixed runtime is not deployed either.

Smallest fix: name the safe action (change `main`; the loop reloads), and give `restart` the same
previous-plist fallback the child has, or make `start` treat a record named by `registry/reload.json` as
absent so `deploy()` runs.

### M4 — MEDIUM — the stop gate is checked once; the child never re-checks it

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:66`

```python
        if self._stopping() or self._live_on_old_tree() or not deployed.root.is_dir():
```

What is wrong: `_stopping()` runs on the loop, but the child waits for the runner to exit (up to 60 s at
`macos_launchd_api.py:90` plus five bootstrap retries) and then `bootstraps` without reading
`registry/stop.json`. A `celestia stop` issued after this check — a normal thing to do during that
minute — still ends with the child loading the job again. Round-1 F-5 is narrowed, not closed, and its
row G says "a stop blocks the reload". `test_should_not_reload_after_a_factory_stop` seeds the record
**before** `execute`, so the race is invisible.

Smallest fix: pass the stop file to the child (`$8`) and test `mode == stop` immediately before
`launchctl bootstrap`; a stop record present skips the bootstrap.

### M5 — MEDIUM — the new end-to-end test still proves no new code and no adoption

`runtime/celestia/apps/test_runner_app.py:1575`

```python
    new_tree.mkdir()
    marker = new_tree / "RELOAD_MARKER"
```

What is wrong: the "deployed" tree is an empty folder plus a marker file; no `celestia/` exists, so
`job.program_arguments[3]` (`:1600`) names a script that is not there and nothing from the new tree ever
runs. The "next process" is another in-process `build_runner` after
`monkeypatch.setattr(runner_app, "RUNTIME", new_tree)` (`:1614`); `runtime_sha` therefore echoes the
monkeypatch (`runner_app.py:412`) exactly as the old test did. No tick fires (`_call_while_serving` calls
`control.status` only, `:245-256`), so "adopts the live sessions" is untouched: a tick that ends and
relaunches the live session passes, as the round-1 verifier measured. The spec's AC-2 PASS row
(`spec-…:98`) and report row D claim this test covers the loop flow and the next process.

Smallest fix: make `new_tree` a real minimal runtime (copy `RUNTIME`, add the marker flag the status line
prints), fire `tick` after the loop, and assert `pid`/`session_id` unchanged and the marker reachable from
the second runner's `control.status`.

### M6 — MEDIUM — the marker path from `build_runner` to launchd is never asserted

`runtime/celestia/apps/test_runner_app.py:106`

```python
def _no_real_launchd(monkeypatch):
    """A runner built by a test must never spawn the real reload child, which signals this process."""
    monkeypatch.setattr(runner_app, "MacosLaunchdApi", lambda *arguments, **options: FakeRunnerLaunchd())
```

What is wrong: the autouse fake replaces the class for every test and discards its arguments, so nothing
checks `runner_app.py:469`
`MacosLaunchdApi(Path.home() / "Library" / "LaunchAgents", reload_file=home.reload_file)`. Drop
`reload_file=` (or pass another path) and every test passes while the child gets `marker=""`
(`macos_launchd_api.py:87`), never writes the marker, and the new health row never appears in
production. This is the only wiring that makes the durability protocol observable.

Smallest fix: have the fixture record `(args, kwargs)` and assert `reload_file == home.reload_file` in the
loop test; the fake's `write_plist`/`reload_after_exit` already keep the spawn away.

### M7 — MEDIUM — the UAT case's precondition and marker tree disagree with the deploy source

`tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:33`

```markdown
- [ ] The product's `origin/main` holds this runtime (verify: `git -C "$PRODUCT_ROOT" show origin/main:runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`)  
```

and `:75`

```markdown
**Given** ... a Proposal PR that changes the runner with a marker line in `runtime/celestia/` merged to `main`  
```

What is wrong: the deploy reads `origin/main:.factory-runtime/` (`deploy_runtime_usecase.py:22`
`RUNTIME_FOLDER = ".factory-runtime"`), which `:83` now greps correctly. The installer copies the repo
`runtime/` to the product's `.factory-runtime/` (`installer/install.mjs:15`), so the product repo has no
`runtime/VERSION` and the precondition fails. The Given still puts the marker in the **Factory** repo's
`runtime/celestia/`, which no deploy fetches, so `:84` reads `0` and the When at `:86` waits for a deploy
that the merge never triggers.

Smallest fix: use `.factory-runtime/VERSION` at `:33`, and state the Proposal PR against
`$PRODUCT_ROOT` changing `.factory-runtime/celestia/apps/runner_app.py`, or say who copies the marker
there.

### M8 — MEDIUM — the case and plan claim FULL control and observation, and the case is still NOT RUN

`tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:13`

```markdown
**Harness gate**: Control FULL — the agent can start the VM, a court on the scratch repo, a real
`celestia start`, and merge a Proposal PR on the scratch repo. Observation FULL — ...
```

What is wrong: `AGENTS.md` section 9 says every Story ends with its UAT run when the harness can run it,
and section 15 says only the VM run is evidence. The fix upgraded the gate from PARTIAL/partial to
FULL/FULL without running anything: `:8` still says `NOT RUN — drivable on factory-lab, not scheduled`,
`tests/uat/test-plan.md:635` still says `NOT RUN (drivable, unscheduled)`, and the spec/report keep the
same label. A FULL gate plus an unrun case is now a contradiction; before the fix it was an admitted
gap. The central AC (a real launchd reload under the GUI domain) is still supported only by fakes.

Smallest fix: run `TC-9.13-01` on `factory-lab` before the Story leaves `in-review`, or keep the gate
PARTIAL and mark the case BLOCKED naming the two unobservable steps.

### L1 — LOW — a killed deploy's staging folder and archive are never pruned

`runtime/celestia/shared/files/repositories/file_runtime_repository.py:130`

```python
                if path.is_dir() and not path.name.startswith(".")
```

What is wrong: `install` now names staging `.{sha}.<rand>.tmp` and the archive `.{sha}.<rand>.tmp.tar`
(`:70-71`). `_prune` skips every dot name, so a deploy killed between `mkdtemp` and the `finally` (SIGKILL,
reboot) leaves a full read-only copy of the runtime plus its tar forever; the previous code put staging in
the prune scan. Nothing else removes them. Disk grows by one runtime per hard kill.

Smallest fix: in `install`, before creating a new staging folder, discard `.tmp` entries older than one
loop interval; or name staging by pid and clean entries whose pid is gone.

### L2 — LOW — a finished stop counts as an active stop

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:82`

```python
        return record is not None and record.mode is ShutdownMode.STOP
```

What is wrong: `advance_stop_usecase.py:190` finishes a stop with `replace(stopping=False, finished_at=now)`
and keeps `mode=STOP`; the record is deleted only by a later `control.start`
(`start_factory_usecase.py:144`). Every runner alive between those two moments sees `_stopping() is True`
and never reloads. Reachable when `control.start` refuses after the job was bootstrapped (it clears the
record at `:144`, after the deploy and the readiness checks at `:118-142`), and in the window before it.
The test seeds `stopping=True` only.

Smallest fix: `record is not None and record.stopping and record.mode is ShutdownMode.STOP`; add a
finished-record test.

### L3 — LOW — the design package does not name the durable reload state

`designs/01-project-structure/shared-domain.md:145` (the `LaunchdApi` row) still says only that one
detached child "boots the job out and back in with the plist that names the deployed runtime", and the
`FactoryHome` row (`:38`) lists no `reload_file`. The code now adds `registry/reload.json`
(`factory_home.py:83`), health key `runtime-reload` (`restart_runner_usecase.py:15`), the stop gate, the
five retries and the previous-plist fallback. Round-1 L5 asked for this and the fix grew the divergence.

Smallest fix: propose the update with `bmad-correct-course` (FactoryHome path, health key, reload rule)
before the Story closes.

### L4 — LOW — a failed checkout install leaves the CLI's response shape

`runtime/celestia/apps/cli_app.py:285`

```python
def _install_checkout_runtime(home: FactoryHome, runtime: FileRuntimeRepository) -> RuntimeDeploy:
```

What is wrong: `runtime.install` and `_check_config` can raise `OSError` (disk full, `runtime/` not
writable, a bad tar), and the caller `start` catches only `FactoryError`
(`runner_commands.py:144`). The gate path maps the same failures to `CF604` or a health row
(`deploy_runtime_usecase.py:92-96`); the fresh-home path prints a traceback instead of a `CF<NNN>`
response.

Smallest fix: wrap `_install_checkout_runtime` in the same `FactoryError` mapping `execute_for_start`
uses, with a message naming `main` and the disk.

---

## What the fixes leave reachable

| Reachable state | Finding |
| --- | --- |
| A court with a DEV or crash-spent session stops adopting deploys until the User restarts | H1 |
| A false health problem stays on `celestia status` after the reload succeeds | M1 |
| Two reload failures boot a plist that is neither the deploy nor the running tree | M2 |
| The health message's remedy removes the only running job and cannot redeploy | M3 |
| A stop that starts during the reload wait still ends with the job loaded | M4 |
| `reload_file` omitted in `build_runner` passes every test, and the marker never appears | M6 |

## Verified, not findings

- H1 and H1's second loss (a restart between deploy and reload) are gone: the request is
  `registry/runtime.json`, not a process field, and `execute` re-derives it (`restart_runner_usecase.py:55-73`).
  `test_should_reload_a_tree_the_record_names_after_a_runner_restart` fails if the record is ignored.
- M1 of round 1 is gone: `_move_restart_last` runs in `config_is_good` too
  (`runner_app.py:513`) and both order tests assert the last entry; the timer holds the same list
  object, and the `[:]` rebuild keeps the reference valid.
- The script now runs for real: `test_should_fall_back_to_the_previous_plist_and_write_the_marker…` executes
  `/bin/sh -c` with a fake `launchctl`, asserts bootout-before-bootstrap, six attempts, the fallback and
  the marker text.
- M3 of round 1 is gone: `test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down:146`
  asserts `program_arguments[3]`, the deploy branch that AC-1 names.
- The fresh-home path works as traced: `_install_checkout_runtime` installs `RUNTIME`
  (`cli_app.py:285-292`), the shims move with it, the record carries a 40-char tree digest, and
  `runner_commands.py:134` redeploys a record whose tree is gone. `test_should_deploy_the_checkout_runtime…`
  reads the real plist and the real record.
- Round-1 M4 is fixed (`tc-91302-sessions-before.json` is written at `:81`); L1 is fixed
  (`_reported_sha` deleted); L2 is fixed (report row 3 has a measured count).
