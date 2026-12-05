# Code review — Story 9.13, Round 3, lens Blind Hunter

Object: `git diff 10bd6851..4bcc7043` on `feat/9-13-runner-runs-deployed`; context `git diff 11fa38ba..4bcc7043`.
Story: `epics.md:2506-2520`; CAP-13; AD-1.
Session `review-blind-hunter-r3-s9-13`, model deepseek-v4.1-flash, effort high. No file was edited.
Round-2 rows read: `review-blind-hunter-r2-s9-13.md`, `report-verify-9-13-r2.md`.

Method: read every changed hunk, then each round-2 row the fix claims, and asked **what the fix breaks and
what it leaves reachable**. Ran: `ruff format --check` (1141 files), `ruff check` (passed), the five touched
test modules (100 passed), and the two `test_runner_app` reload tests (2 passed). No full-suite run; gate 3
is the verifier's row, not this lens.

## Counts

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 3 |
| low | 5 |
| **total** | **8** |

## Highest

**M1 (medium): the live-pid check fails open.** `restart_runner_usecase.py:110` treats a `ps` that cannot
answer as "the process is gone", so one failed `ps` (5 s timeout, `OSError`) lets the loop reload and the
launchd child SIGTERM a live Agent. Every other guard in this use case fails closed.

---

## Findings

### M1 — MEDIUM — a `ps` failure reads as a dead session, and the reload kills it

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:110`

```python
            and self._process.rss_mb(entry.pid) is not None
```

What is wrong: `PosixProcessApi.rss_mb` (`posix_process_api.py:49-64`) answers `None` for two different
facts: the pid is gone, and `ps` itself failed (`except SubprocessError, OSError: return None`, a non-zero
return code, or non-digit output). The new gate reads both as "not live", so `_live_on_old_tree` returns
`False` and `execute` calls `reload_after_exit`; the child SIGTERMs and then SIGKILLs the runner, and every
Agent on the old tree loses its turn. The loop's other two reads fail the opposite way — an unreadable
registry returns `True` (`:104`) and an unreadable session log returns `not ended` (`:119`) — so this line is
the only fail-open probe in the use case. Reachable on a loaded Mac, where `ps -p` can exceed
`PS_TIMEOUT_SECONDS` 5 s, and the outcome is data loss in an Agent's transcript.

Smallest fix: answer the two facts differently. In `_live_on_old_tree`, wrap the probe so an error keeps the
tree, and give the API a way to raise: `rss_mb` raises `FactoryError` when `ps` fails and keeps `None` for a
gone pid, or add `pid_alive(pid) -> bool | None` and block on `True` and on `None`. A `FactoryError` that
escapes `execute` is already caught by `Timer._fire_entry` (`timers.py:64`), which opens a health row and
does not reload.

### M2 — MEDIUM — the `session.ended` read uses a path that is wrong for every Lab Agent

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:117`

```python
            records = self._records.tail(f"agents/{entry.agent_id}/sessions.jsonl", 50)
```

What is wrong: the one writer of that record uses `agent_dir` (`refresh_session_status_usecase.py:196`,
`advance_stop_usecase.py:159`, `confirm_final_save_usecase.py:92`). For a Lab Agent `agent_dir` answers
`labs/lab-<n>/agents/<id>` (`record_files.py:74-77`, `LAB_AGENT = ^lab-(\d+)-(dev|validator)$`). The read
above builds `agents/lab-1-dev/sessions.jsonl`, which does not exist; `tail` answers `[]`
(`jsonl_record_repository.py:182-187`), and `_ended` answers `False` with no warning. A Lab session
therefore rests on the pid probe alone, and the exact case the `_ended` check exists for — a pid reused by
another process after the session ended — blocks the reload forever. The round-2 test proves only the shared
path (`test_restart_runner_usecase.py:240`, `FakeRecords({"agents/po/sessions.jsonl": [record]})`).

Smallest fix: `f"{agent_dir(entry.agent_id)}/sessions.jsonl"` (`from celestia.shared.domain.rules.record_files
import agent_dir`), plus one test with `agent_id="lab-1-dev"` and the record at the Lab path.

### M3 — MEDIUM — the AC2 end-to-end test never reaches the liveness gate

`runtime/celestia/apps/test_runner_app.py:1589-1650`

```python
            runtime_sha=new_sha,
```

and

```python
        _outside(run=FakeRun(LiveSessionAnswer(4242, "s-live"))),
```

What is wrong: the registered session carries `runtime_sha=new_sha` while this process runs `old_sha`
(`RUNTIME` is `h/runtime/old_sha`, so `_running_runtime_sha` answers `old_sha`), and the default
`_outside(...)` process is `celestia.modules.sessions.usecases.fakes.FakeProcess`, whose `rss_mb` answers
`128` only for a pid in `commands` — `commands` is empty, so pid 4242 reads as gone. Both disjuncts in
`_live_on_old_tree` (`:107`, `:110`) are `False` before the gate is consulted: delete the gate from `:76`
and this test still passes. The second runner's `runtime_sha` is `RUNTIME.name` after
`monkeypatch.setattr(runner_app, "RUNTIME", new_tree)` (`:1643`), so it echoes the patch, not the plist the
child booted. The spec row (`spec-…:140`) and the AC-2 PASS row (`:99`) claim this test covers the loop
flow and the next process; it covers neither the wait nor a launched process.

Smallest fix: seed the entry with `runtime_sha=old_sha` and `process=FakeProcess(commands={4242: "claude"})`,
assert the first `loop` fire reloads nothing, then write the `session.ended` record through
`session_end_fields` (as `test_restart_runner_usecase.py:231` does) or save the entry on `new_sha`, fire
`loop` again, and assert one reload and an unchanged `session.pid`.

### L1 — LOW — an aborted reload child still burns the once-per-process guard

`runtime/celestia/modules/control/usecases/restart_runner_usecase.py:82`

```python
        self._reloaded = deployed.sha
```

What is wrong: the child now decides to abort (`macos_launchd_api.py:96`, `:104`), but the loop sets
`_reloaded` as soon as the spawn returns. If a stop lands in the milliseconds between `_stopping()` (`:92`)
and the child's `grep`, the child exits without killing anything, and this runner never retries that deploy:
`:68` returns on `deployed.sha == self._reloaded`, and no marker exists for `:70` to clear. Reload waits for
a restart or the next deploy. Before this round the child never aborted, so this consequence is new.

Smallest fix: after the spawn, `if self._stopping(): self._reloaded = None` (the second read is cheap and
already exists); test it by making the stop record appear between the two reads.

### L2 — LOW — the child's stop-gate tests cannot fail on the two shapes that matter

`runtime/celestia/shared/api/impl/test_macos_launchd_api.py:253`

```python
    stop.write_text('{"stopping": true, "mode": "stop"}\n')
```

What is wrong: the fixture hand-writes the JSON, while the real writer is `JsonStopRepository.save`
(`json_stop_repository.py:28`, `json.dumps(..., indent=2)`) on `Shutdown.to_document`, which prints
`"mode": str(self.mode)` — the gate's `grep '"mode": "stop"'` depends on both that shape and the `StrEnum`
`str()` value. Change the document or the enum and this test stays green while the gate silently never
fires. The same gap hides the `"stopping": true` half: no child test writes a **finished** record
(`"stopping": false, "mode": "stop"`), so a regression that dropped the `stopping` grep to `[ -f "$1" ]`
still passes both tests, although the spec row promises "a finished stop still reloads" (`spec-…:137`).

Smallest fix: build the file with
`JsonStopRepository(stop).save(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.STOP))`, and add the
finished-record case asserting the bootstrap runs.

### L3 — LOW — the fail-closed prune travels through a `TypeError`

`runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:45`

```python
        keep_shas: Callable[[], Iterable[str]] = lambda: (),
```

What is wrong: `cli_app._session_shas` now answers `None` for an unreadable registry
(`cli_app.py:312-318`, the docstring says so), and line `:105` `return tuple(self._keep_shas())` turns that
`None` into `TypeError: 'NoneType' object is not iterable`. The `except (…, TypeError, …)` at `:106` catches
it, so the prune is skipped as intended, but the warning names a Python error instead of the registry, and a
genuine `TypeError` inside the registry read is now indistinguishable. `RuntimeRepository.install` still
declares `keep: Iterable[str] = ()` (`runtime_repository.py:24`) while `FileRuntimeRepository` and its caller
pass `None`.

Smallest fix: `Callable[[], Iterable[str] | None]`, `keep: Iterable[str] | None` in the Protocol, and
`shas = self._keep_shas(); return None if shas is None else tuple(shas)`.

### L4 — LOW — a missing plist file drops the fallback while the job is still loaded

`runtime/celestia/shared/api/impl/macos_launchd_api.py:65`

```python
            _previous(plist).unlink(missing_ok=True)
```

What is wrong: the branch assumes "no plist file" means "no job is loaded". launchd keeps a loaded job when
its file is removed (a cleanup tool, a hand `rm`, a restored `~/Library/LaunchAgents`). The next
`write_plist` then deletes the only fallback the child has (`:109`), and a failed bootstrap of the new plist
leaves the Factory down with the marker naming the new tree and no job at all. Before this round a stale
`.previous` at least booted something.

Smallest fix: delete `.previous` only when the label is not loaded — `self._launchctl("print",
f"gui/{self._uid}/{job.label}").returncode != 0` — or refuse the delete when the plist is absent and the
domain still knows the label.

### L5 — LOW — the build record still does not name the commit it counts

`.ai-aftifacts/implementation-artifacts/report-build-9-13.md:9`

```markdown
Three commits on this branch: `9beeca9c` (the Story), `10bd6851` (fix round 1) and the fix-round-2 commit.
```

What is wrong: round-2 finding 3 asked for the true count and the SHAs; the count is now right and the third
entry is still unnamed, so the record cannot be checked against `git log` (the commit is `4bcc7043`). The
same file reports the round-2 gates, which this lens did not re-measure.

Smallest fix: name `4bcc7043` (or `git log --oneline` as the evidence line).

---

## What the fixes leave reachable

| Reachable state | Finding |
| --- | --- |
| A live Agent is killed by the reload because `ps` could not answer | M1 |
| A Lab Agent's `session.ended` record is never read; a reused pid blocks the reload forever | M2 |
| The AC2 end-to-end test is green with the session gate deleted | M3 |
| A stop that lands after the loop's check aborts the child, and the deploy is not retried in that process | L1 |
| The child's stop gate is untested against the real record shape and against a finished stop | L2 |
| The fail-closed prune logs a `TypeError` and the interface does not admit `None` | L3 |
| A loaded job whose plist file is gone gets a reload with no fallback | L4 |

## Verified, not findings

- **H1 of round 2 is fixed for shared Agents, and fixed in the right place.** `_ended` reads the session's
  own records (`test_should_reload_when_a_session_really_ended_at_the_old_tree` writes them through
  `session_end_fields`/`session_end_request_id`) and the pid probe is the second signal; a dead entry no
  longer blocks. `DOWN` is now a redundant third guard, harmless.
- **The reload clear is right and it makes `celestia start` a working retry.** With `running == deployed`,
  `_clear_failure` (`:65-67`) removes the marker and the row; `JsonHealthProblemRepository.remove` writes
  only when the key exists (`json_health_problem_repository.py:44-48`), so the steady state costs one
  `unlink` per loop, no health rewrite. `test_should_clear_the_reload_record_and_row_when_the_runner_runs_the_deploy`
  fails if the clear is removed.
- **The health message now names an action that works.** A fix on `main` produces a new tree SHA, so
  `failed != deployed.sha` (`:70`) clears and the reload retries; the message no longer sends the User to
  `restart`, which still has no fallback.
- **The fail-closed prune is real.** `keep=None` skips `_prune` (`file_runtime_repository.py:89-90`) and both
  tests pin the difference, and `_sweep_stale` deletes only dot-named entries older than `STALE_COPY_SECONDS`
  and is called after `mkdir` and before `mkdtemp`.
- **The gone-tree refusal writes nothing.** `runner_commands.py:139-144` raises before `write_plist`, the
  test asserts `mock_launchd.steps == []` and `mock_runner.calls == []`, and the `recorded is not None and
  not recorded.root.is_dir()` branch above it still redeploys, so the gate only catches a `deploy()` that
  itself named a missing tree.
- **The previous-plist restore closes round-2 M2.** After the fallback the child copies the booted plist over
  the job file (`:109`), so the next `write_plist` copies the tree that is actually running into `.previous`;
  the test compares the two files byte for byte, and `cp` runs after the bootstrap, never before it.
- **M6 of round 2 is fixed.** `LAUNCHD_CALLS` now records the arguments and the new test asserts
  `reload_file == home.reload_file` and `stop_file == home.stop_file`; dropping either keyword is red.
- **The bash is still legal under the child's PATH.** Both stop checks are `grep`/`test` builtins or
  `/usr/bin/grep`, and the child test runs `/bin/sh` with `PATH=…:/usr/bin:/bin`, so the gate is exercised by
  a real shell, not by a string comparison.
- Still open from round 2 and not re-argued here: L3 (the design package does not name `reload.json`, the
  health key or the stop gate) and L4 (`_install_checkout_runtime` still lets `OSError` escape as a
  traceback). The UAT case is still `NOT RUN`, and its gate now says so.
