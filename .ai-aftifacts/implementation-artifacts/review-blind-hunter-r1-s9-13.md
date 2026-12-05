# Code review — Story 9.13, Round 1, lens Blind Hunter

Object: `git diff 11fa38ba..9beeca9c` on `feat/9-13-runner-runs-deployed`.
Story: `epics.md:2506-2520`; CAP-13; AD-1.
Design contract: `designs/01-project-structure/shared-domain.md:145`, `designs/04-egress-api/macos-host.md:9`.
Mode: review only. No code was edited.

The question behind every finding: **what wrong implementation would still pass these tests?**

## Findings

### H1 — HIGH — the reload request is memory-only; a runner restart loses it for good

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:44`

```python
        if deployed is None or deployed.sha == self._running_sha or self._requested != deployed.sha:
```

`runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:70` and `:89`

```python
        if self._is_current(deployed, sha):
...
        self._request_restart(installed.sha)
```

What is wrong: `registry/runtime.json` is durable and says the new SHA. `_requested` is a process field with no initial value. The deploy loop asks for a reload only in the install branch. On the next loop the tree is current, so the `_is_current` branch returns and asks again for nothing.

Two reachable losses:

1. The runner dies or is restarted between `self._record(record)` (`file_runtime_repository.py:79`) and `_request_restart` (`:89`). launchd `KeepAlive` starts it again from the loaded old job. The new process has `_requested is None`, `deployed.sha` is NEW, `running_sha` is OLD, so `execute` returns at line 44 forever.
2. `self._shims.install(installed.root)` (`:85`) raises `OSError` after the record is written. The request never runs, and every later loop sees a current tree.

The runner then runs the old tree until `main` changes again. That is exactly the defect the Story removes, and no test covers a restart between deploy and reload.

Smallest fix: do not keep the request in memory. Reload whenever `deployed.sha != self._running_sha` and `_reloaded` does not hold it; or also call `self._request_restart(deployed.sha)` in the `_is_current` branch when `deployed.sha != self._running_sha()`. The gate and `_reloaded` already make a repeated request safe.

### H2 — HIGH — AC-2 is marked PASS on evidence that never starts a process

`.ai-aftifacts/implementation-artifacts/spec-9-13-the-runner-runs-the-code-it-deployed.md:90`

```markdown
| 9.13-2 | PASS — a deploy asks for one reload; the gate waits for the last live session; the new process answers the new `runtime_sha` and keeps the registered session |
```

Same file, `:95`

```markdown
**Not proven:** a real launchd child under the GUI domain, and a live court's session restart timing.
```

What is wrong: no test starts the second runner. `test_runner_app.py`'s `test_should_adopt_a_live_session_on_the_first_tick_when_the_registry_holds_it` simulates it with `monkeypatch.setattr(runner_app, "RUNTIME", live)` in the same process. The shell script that does the reload is never executed: `test_macos_launchd_api.py:129-133` only matches substrings of `argv[2]`, and `FakeSpawn` returns `object()`. A script with a wrong domain, a wrong `$n`, or a missing space passes every test. The spec row says "the new process answers", which no test shows, and the next line admits it.

Smallest fix: one test that runs the generated script with a stub `launchctl` on `PATH` and a real child pid, so the bootout/bootstrap argv and the wait are exercised; mark AC-2 PASS only after `TC-9.13-01` runs.

### M1 — MEDIUM — the reload is not last when the config was invalid at start

`runtime/celestia/apps/runner_app.py:805`

```python
    entries["loop"].append(TimerEntry("control.restart-runner", restart_runner.execute))
```

`runtime/celestia/apps/runner_app.py:511-513`

```python
        for timer, named in publishing_module.timer_entries(publishing).items():
            entries[timer] += [TimerEntry(name, run) for name, run in named.items()]
```

What is wrong: `config_is_good` appends `publishing.loop` (the state commit) after the process already appended `control.restart-runner`. When the config file is invalid at start and becomes valid later, the order becomes `… control.restart-runner, publishing.loop`. The reload entry then runs before the state commit, which `shared-domain.md:145` forbids: "the `loop` performs it at its end, after the state commit". `test_runner_app.py:486` asserts that wrong order, so the test locks the defect in.

Impact: the loop's writes from this loop are committed only by the next process. The journal is durable, so nothing is lost, but the stated invariant is false in a real start path.

Smallest fix: register `control.restart-runner` in `config_is_good` after the publishing entries, or re-append it at the end there; change the expected list in `test_runner_app.py:486`.

### M2 — MEDIUM — a failed bootstrap leaves the Factory down with no retry and no health problem

`runtime/celestia/shared/api/impl/macos_launchd_api.py:88-92`

```python
            'i=0; while ! launchctl bootstrap "$3" "$4" && [ "$i" -lt 5 ]; '
            "do sleep 0.5; i=$((i+1)); done"
```

What is wrong: the child kills the runner first, then retries `bootstrap` five times over 2.5 s. If every try fails, the child exits and the job stays booted out. The runner is dead, `stdout`/`stderr` are `DEVNULL`, and nothing writes a health problem, a record, or a marker. `restart_runner_usecase.py:52` has already set `_reloaded`. The next `loop` cannot retry because there is no next `loop`.

Smallest fix: keep a copy of the loaded plist before the bootout, and when the new bootstrap fails, bootstrap the copy so the Factory stays up on the old tree; write the attempt and its result to a file `celestia status` reads.

### M3 — MEDIUM — the first-start path's test never asserts the plist it writes

`runtime/celestia/shared/transports/cli/test_runner_commands.py:114` (`test_should_write_plist_restart_job_and_wait_for_socket_when_runner_is_down`) is the only test that reaches `deploy=`. It asserts steps, labels, the logs folder and `control.start`, but not `mock_launchd.jobs[0].program_arguments`. `FakeLaunchd.jobs` was added in this diff and is not read here.

What is wrong: the Story exists because the job named the checkout. An implementation that writes `job(RUNTIME)` (the checkout) in the deploy branch — `runner_commands.py:136` `launchd_job = job(target.root)` — passes this test. The new `test_should_name_the_deployed_runtime_when_start_writes_the_launchd_job` passes `deployed=…`, so it covers the record branch, not the deploy branch that AC-1 describes ("the first start after an install").

Smallest fix: in the down-runner test, assert `mock_launchd.jobs[0].program_arguments[3] == str(_deploy(tmp_path).root / "celestia" / "apps" / "runner_app.py")`.

### M4 — MEDIUM — the UAT adoption check reads a file the case never writes

`tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:109`

```markdown
still names every Agent that was live in `$RUN_DIR/evidence/tc-91302-sessions-before.json`)  
```

What is wrong: the Given block writes `tc-91302-before.txt` and `tc-91302-marker-source.txt` only (`:79-81`). `tc-91302-sessions-before.json` is never created, so this "And" cannot pass and cannot fail.

Smallest fix: add `jq -r '.sessions[] | [.agent_id, .session_id] | @tsv' "$FACTORY_HOME/registry/sessions.json" > "$RUN_DIR/evidence/tc-91302-sessions-before.json"` to the Given.

### M5 — MEDIUM — the UAT marker is grepped in the wrong tree

`tests/uat/testcases/TC-9.13-01-the-runner-runs-its-deployed-code.md:80`

```markdown
grep -c "MARKER_9_13" "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py" \
```

What is wrong: the deploy reads `origin/main:.factory-runtime/` of the product repo (`deploy_runtime_usecase.py:69-70`), so the deployed runner comes from `$PRODUCT_ROOT`'s `.factory-runtime/`, not from the Factory checkout `$PROJECT_ROOT/runtime/`. The precondition can print `1` while the deployed tree has no marker, and `:74` does not say how the Proposal puts the marker into `.factory-runtime/celestia/`. The Then at `:105` checks the right tree, so the case is inconsistent with itself.

Smallest fix: grep the source the deploy uses — `git -C "$PRODUCT_ROOT" show origin/main:.factory-runtime/celestia/apps/runner_app.py` — and state the marker path as `.factory-runtime/celestia/apps/runner_app.py`.

### M6 — MEDIUM — a drivable UAT was not run

`tests/uat/test-plan.md:635`

```markdown
| TC-9.13-01 | … | Critical | NOT RUN (drivable, unscheduled) — no court was started for this Story; the case is drivable on `factory-lab` | `TC-9.13-01-the-runner-runs-its-deployed-code.md` |
```

What is wrong: `AGENTS.md` section 9 says every Story ends with its UAT run on the VM when the harness can run it, and section 15 says a run on the host is not evidence. The case itself says "drivable on `factory-lab`". The central AC (a real launchd reload under the GUI domain) is therefore unproven, and the only support is the fake in H2.

Smallest fix: run `TC-9.13-01` on `factory-lab` before the Story leaves `in-review`; if it cannot run, say which harness fact blocks it and mark the case BLOCKED.

### L1 — LOW — `_reported_sha` can never return a SHA

`runtime/celestia/apps/cli_app.py:274` and `:278-283`

```python
        running_sha=lambda: _reported_sha(runner),
...
def _reported_sha(runner: RunnerRpcApi) -> str | None:
```

`runner_commands.py:155-156` returns `True` from `_runs_deployed` whenever `deployed is None`, so `start` calls `deploy()` only when `runner.is_running()` is false. The lambda then always returns `None`, so the prune never protects a running tree on the CLI path.

Smallest fix: pass no `running_sha` from the CLI (use the default) and delete the function.

### L2 — LOW — the build report keeps a placeholder

`.ai-aftifacts/implementation-artifacts/report-build-9-13.md:36`

```markdown
| 3 `pytest` | FILLED_AFTER_PYTEST |
```

Smallest fix: write the measured result, or remove the row.

### L3 — LOW — the gate opens on any registry change, not only on a restarted session

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:58`

```python
            return any(entry.runtime_sha == self._running_sha for entry in self._registry.sessions())
```

`test_restart_runner_usecase.py:111` proves the gate opens by doing `registry.registered = []`.

What is wrong: the condition is "no entry records the old tree", which also holds between an entry's removal (`advance_stop_usecase.py:129`) and its relaunch on a later tick. The stop record is durable, so the session survives, but the test never proves the intended condition (an entry moved to the new SHA). A wrong implementation that checks only "no session" passes.

Smallest fix: in the test, replace the entry with a session whose `runtime_sha` is NEW and keep the pid; optionally require `entry.status` to be live in the predicate.

### L4 — LOW — "the runner writes nothing after the call" is not enforced

`runtime/celestia/shared/api/impl/macos_launchd_api.py:19`

```python
RELOAD_POLL_SECONDS = 0.2
```

What is wrong: `reload_after_exit` returns at once, and the runner keeps serving the RPC socket until the child's `SIGTERM` arrives, at least one poll interval later. A `control.*` call or a hook write can land after the call, while `shared-domain.md:145` says the runner writes nothing after it. The loop's own ordering cannot stop a socket request.

Smallest fix: after the call, block new writes (a `stopping` flag the controller checks) or close the server before returning.

### L5 — LOW — the design package does not name the new use case or timer entry

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:13` and `runtime/celestia/apps/runner_app.py:805` add `RestartRunnerUseCase` and `control.restart-runner`. `designs/01-project-structure/modules.md` lists neither, and no design doc states the "one reload per deployed SHA, wait for the last live session" rule; only `reload_after_exit` is described (`shared-domain.md:145`).

Smallest fix: propose the design update with `bmad-correct-course` (module map, timer entry, gate rule) before the Story closes.

### L6 — LOW — `start` writes no plist when a runner is up and no deploy is recorded

`runtime/celestia/shared/transports/cli/runner_commands.py:155-156`

```python
    if deployed is None:
        return True
```

What is wrong: with no `registry/runtime.json` and a runner that answers (a checkout runner from a prior version, or a hand-run one), `start` takes the early return, so no job is written and the loaded job may still name the checkout — the AC-1 sentence "never the User's checkout". The docstring says `control.start` deploys one itself, but that deploy does not rewrite the plist.

Smallest fix: when no record exists, obtain a deploy and write the job even if the runner answers; compare the runner's reported `runtime_sha` (null) with the deployed SHA instead of returning `True`.

## Test the Story lacks (what a wrong implementation would still pass)

| Missing check | Wrong implementation that passes today |
| --- | --- |
| A restart between deploy and reload | `_requested` never re-derived (H1) |
| A real execution of the reload script | wrong `launchctl` target, wrong `$n`, no bootstrap (H2) |
| The deploy branch's plist program | `job(RUNTIME)` (checkout) (M3) |
| The normal order after config recovery | reload before the state commit (M1) |
| The gate opens only on a session moved to the new SHA | gate opens on any empty/edited registry (L3) |

## Verified, not findings

- `runner_job` names `<home>/runtime/<sha>/celestia/apps/runner_app.py` (`runner_commands.py:68-80`); `home` is absolutized in `build_runner` before the use case is built.
- `reload_after_exit` argv maps `$1`=pid, `$2`=`gui/<uid>/<label>`, `$3`=`gui/<uid>`, `$4`=plist, and the script uses each in that position (`macos_launchd_api.py:74-104`).
- `start_new_session=True` keeps the child alive when `bootout` signals the job's process group.
- `jsonschema==4.26.0` is now declared in `cli_app.py:3`, the shim runs `uv run --no-project <app>` (`file_cli_shim_repository.py:20`), and `test_app_dependencies.py` walks the import graph, so the declaration is checked.
- Session records carry a real deploy SHA (`launch_session_handler.py:166`), so the gate's comparison is meaningful for a deployed runner.
- The persisted write journal (`file_write_journal.py:18-32`) covers records written after `publishing.loop` commits and before the kill.
