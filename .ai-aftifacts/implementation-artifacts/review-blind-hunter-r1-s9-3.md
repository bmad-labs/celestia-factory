# Blind Hunter review — Round 1, Story 9.3

Object: `git diff 074e9df..2d013e7`, branch `feat/9-3-build-result-waits`.
Lens: Blind Hunter only. Session `review-blind-hunter-r1-s9-3`.

**Finding floor:** diff is 126 328 bytes = 123.4 kB. `sqrt(123.4) ≈ 11.1`; `11.1 + 1 = 12.1`;
`min(12.1, 10) = 10`. N = 10. This review returns 14 findings.

Focus of the read: what a wrong implementation could still satisfy, and what is missing from the
change, not only what is wrong in it.

---

## 1. HIGH — the PR proof runs a network fetch and two `gh` calls inside the 2 s hook path

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:234`

```python
            self._git.fetch(worktree, self._app_token.current())
```

`_pr_at_head` is reached from `ReadBuildResultUseCase.execute`, which is the `hook.stop` handler
(`delivery_controller.py:45-50`). The hook's runner call has a 1 s connect and a 2 s answer limit
(`designs/05-claude-code-integration/hooks.md:14`; `hook_app.py:112` passes `HOOK_ANSWER_TIMEOUT`).
The calls it makes are bounded by `GIT_COMMAND_TIMEOUT = 120 s` and `GITHUB_CALL_TIMEOUT = 30 s`
(`timings.py:36-37`), and a rate-limited `gh` call may sleep inside the same call. So every Dev turn
end at `in-review` overruns the hook budget, `ReportStopUseCase` logs "the stop report was not
delivered" and answers allow, and a hung fetch blocks the runner's **one worker thread**
(`rpc_server.py:45-46`) for up to two minutes, which stalls every other Agent's `agent.request`.
The tests cannot see this: the fakes answer in microseconds.

Smallest fix: do the PR proof only on the loop path (`execute_loop`), and let `hook.stop` only mark
the attempt as waiting; or run the proof off the worker and answer the hook at once.

## 2. HIGH — the session stop is issued once, and never retried, so a run can wedge

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:127-128` and `:168-171`

```python
        if outcome is not None:
            self._bus.execute(StopSessionCommand(session.agent_id, STORY_END))
```

```python
        if has_result(records, head):
            # The head's result is written: only a PR that arrived late is news (AC5).
            self._ring_late(story_id, run.lab_id, records, worktree, head)
            return None
```

A result is written once per attempt and HEAD. If the `StopSessionCommand` fails, or the runner dies
between `_write` and the stop, every later `Stop` takes the `has_result` branch, returns `None`, and
does not stop. `_pass` skips the run while its Dev session is live (`:155`), and the reconcile refuses
`CF602` while a live Dev Agent holds the Story (`epics.md:1328-1329`). Nothing ever stops it. The
class docstring's claim "Every written result ends the session with `story-end`" (`:112-113`) is
only true on the first write.

Smallest fix: in the `has_result` branch, when the recorded status is `in-review` or `blocked` and the
caller session is still live, issue the same `StopSessionCommand` (verify the stop order is
idempotent for one launch first).

## 3. MEDIUM — the wait's first sighting leaks across heads and attempts

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:210` and `:219-220`

```python
        first_seen = self._first_seen.setdefault(story_id, now)
```

The key is the Story only, and the entry is popped only when `pr_wait_outcome` answers something
(`:219-220`). A read that returns `None` from `build_outcome` (spec back at `draft`,
`ready-for-dev` or `in-progress`, `build_result.py:22`) returns at `:186-187` before `_await_pr`, so
the timestamp survives. The next `in-review` read, at a new HEAD and a new attempt, is measured from
the stale sighting and answers `blocked` with `no PR at <head>` at once. The clock tests only move
forward inside one uninterrupted scenario, so they pass.

Smallest fix: key `_first_seen` by `(story_id, head)`, or clear it in `_read` whenever the outcome is
not `in-review`.

## 4. MEDIUM — evidence leaves the worktree before the result is known, and is dropped when none is written

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:172`

```python
        evidence = self._keep_evidence(worktree, story_id)
```

The move runs before `build_outcome` (`:176`) and before the PR wait (`:188`). When either returns
`None`, `_read` returns at `:186-190` and the `evidence` list is discarded: the files are gone from
the worktree and no `run.build-result` names them. The new `PRE_BUILD_STATUSES` rule makes this the
normal case for every Stop while a background subagent builds (AC4), so a long build loses
`bmad-build-auto-result-*.md` and `*.patch` on each turn end.

Smallest fix: move the evidence after the wait and the verdict, or write a record that names the
moved files even when no result is written.

## 5. MEDIUM — `final-save` matches the session by agent id, so it can end the wrong launch

`runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:73-76`

```python
                (session for session in self._registry.sessions() if session.agent_id == agent_id), None
```

`Caller` already carries `session_id` (`shared/domain/types/caller.py:12`), but
`ConfirmFinalSaveRequest.from_params` drops it and keeps only `caller.agent_id`. A Lab relaunches the
same agent id (`lab-1-dev`). A late `final-save` from a superseded process then records
`session.ended story-end final_save: true` for the **current** launch of that agent, and the tick
treats the new session as ended.

Smallest fix: carry `caller.session_id` in `ConfirmFinalSaveRequest` and match
`entry.session_id == request.session_id`.

## 6. MEDIUM — `final_save` is decided by writer order, and the record cannot be amended

`runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:80-85`
and `refresh_session_status_usecase.py:189`

```python
            if self._records.find_by_request_id(path, request_id) is not None:
                return
```

```python
        fields = session_end_fields(entry, end_reason, final_save=False)
```

Both writers use one request id (`session_end.py:23`), and the first record stands. The tick writes
`final_save: false`; the Agent's save writes `true`. When the tick wins, a save that already happened
is recorded as absent, and the second writer exits silently. The new test proves only that the store
refuses the second write, not which value a reader gets.

Smallest fix: let the save itself be the only source of `final_save: true` (write `false` only for
`crash` and `window-closed` after the window is gone), or log a warning when the save loses the race
so the missing fact is visible.

## 7. MEDIUM — `story-end` is recorded without ending the session

`runtime/celestia/modules/sessions/usecases/confirm_final_save_usecase.py:67-68`

```python
        self._end_dev_session(request.agent_id)
```

`_end_dev_session` writes `session.ended story-end` and returns; it issues no stop. The process, its
`factory-exec` lock and its tmux window stay alive, so `live_dev_session` still answers that the Dev
Agent holds the Story and the reconcile's dispatch answers `CF602`. AC6 says "its record keeps that
reason, and the reconcile pass may re-dispatch the Story" — with the lock held, it may not. The
record also says the session ended while the Agent is still running.

Smallest fix: issue the stop from here (the same `StopSessionCommand` the build-result path uses), or
state in the docstring that only the Agent's own turn end stops it and that the record is the reason
for the end that the Stop hook performs.

## 8. MEDIUM — two of the three new `[timeouts]` settings do nothing

`runtime/celestia/shared/domain/entities/config.py:35-37` and `load_config.py:192`

```python
    busy_no_progress_min: int = 5
    build_pr_wait_min: int = 15
    metric_reading_stale_min: int = 5
```

`build_pr_wait_min` is read at `read_build_result_usecase.py:216`. A repository-wide grep for the
other two finds only their definition and the loader. The schema publishes them with descriptions
(`shared/config/schemas/factory-config.schema.json`), so a User who writes
`busy_no_progress_min = 30` changes nothing, and no test notices because no test reads a value.

Smallest fix: wire the two readers now, or drop the two rows from the schema and the dataclass until
their owning Story lands. Do not ship a setting that cannot take effect.

## 9. MEDIUM — the PR head check is never exercised, so `read_pr` could be deleted

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:240`

```python
            return self._github.read_pr(pull.number).head_sha == head
```

`test_read_build_result_usecase.py:52` gives `FakeBuildGitHub` a `head` parameter, and no test ever
passes `FakeBuildGitHub(head=...)`: every call uses the default `HEAD`. The fake records `read`
(`:65`) and no test asserts it. An implementation that answered `True` as soon as `find_pr` returned
a PR therefore passes the whole suite, and AC2's "an open Story PR **has that head**" is untested.

Smallest fix: one case with `github=FakeBuildGitHub(head=BASELINE)` that expects no result, and
assert `github.read == [42]`.

## 10. MEDIUM — the remote-branch proof is never exercised, so `fetch` could be deleted

`test_read_build_result_usecase.py:173-181` builds the remote ref directly:

```python
    pushed = head if remote is None else remote
    refs = {"HEAD": head}
    if branch is not None and pushed is not None:
        refs[f"origin/{branch}"] = pushed
```

`FakeGit.calls` records `fetch` (`modules/publishing/usecases/fakes.py:79-80`) and no test in this
file reads `calls`. An implementation that dropped `self._git.fetch(...)` and compared whatever
`origin/<branch>` already held would pass every test, including the "remote branch lags" test, which
only varies the seeded ref.

Smallest fix: in the AC2 test, assert `("fetch", case.worktree, "token1") in git.calls` before the
`origin/<branch>` comparison is trusted.

## 11. LOW — the "late ring" is deduped on the Validator's log, so the DM ring depends on it

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:260`

```python
        if any(item.fields.get("ref") == record.id for item in self._records.records(inbox_log(validator))):
```

AC5 asks for one ring to the Delivery Manager **and** one to the App Validator. The marker lives only
in the Validator's inbox. If that item is present and the DM's is not (a store failure between the two
appends, an archived or restored DM log), the DM never hears about the late PR and no later pass can
repair it. Ordering makes this unlikely, but the dedupe is on the wrong log for the DM half.

Smallest fix: check the DM log for the DM item and the Validator log for the Validator item
independently, and write only the missing one.

## 12. LOW — a detached HEAD or a renamed branch ends as `no PR at <head>`

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:230-232`

```python
        branch = self._git.current_branch(worktree)
        if not branch_is_ours(story_id, branch):
            return False
```

`current_branch` answers `None` on a detached worktree, and `branch_is_ours` requires
`story/<id>-` (`story_worktree.py:51`). Both cases answer "not proven", so the wait runs its full
`build_pr_wait_min` and then writes `blocked` with the reason `no PR at <head>` — though the PR may
exist and the real cause is the branch. The hook and the DM both read a reason that misnames the fact,
and the Dev's work is discarded after 15 minutes.

Smallest fix: log the branch (or the detached state) once when the gate rejects it, and at minimum
check `current_branch` for `None` separately so the blocked reason can name it.

## 13. LOW — the wait reads the whole config on every in-review turn end

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:216`

```python
            self._config.load().factory.timeouts.build_pr_wait_min,
```

`TomlConfigRepository.load()` calls `load_config` with no cache
(`shared/config/toml_config_repository.py:16-20`), so every in-review read re-reads and
re-schema-validates factory.toml, the profiles, the Term Set and quality.toml. A User edit that is
invalid for one minute (CF608) makes every build result unreadable: the hook logs, the loop logs, no
result is written, no Dev session ends, and nothing retries with the RD-1 default the schema promises.

Smallest fix: read `build_pr_wait_min` once in the constructor, or catch `CF608` here and use
`TimeoutSettings().build_pr_wait_min`.

## 14. LOW — the shared end-key module shares the key but not the reason literal

`runtime/celestia/shared/domain/rules/session_end.py:22-23` is the one place for the key, yet
`"story-end"` is written again in `confirm_final_save_usecase.py:26` and
`read_build_result_usecase.py:57` (and `park_story_usecase.py:15`), while `EndReason` already names it
(`session_verdict.py:7`). `session_end_fields(entry, STORY_END, ...)` passes a bare `str` where the
type is `EndReason`, so a typo in one copy is not caught by any gate and would silently make the
writers disagree on the reason.

Smallest fix: export one `STORY_END` constant from `session_end.py` and use it in all three modules.

---

## Not a finding, checked and cleared

- `find_pr` filters `--state open` (`github_gh_api.py:100`), so `read_pr(...).state` need not be
  re-checked for AC2's "open PR"; the report's open question is answered by the adapter.
- The two `_ring` items share one request id but go to two different logs, and
  `JsonlRecordRepository.append` returns the first record when the content matches
  (`jsonl_record_repository.py:76-78`), so a retried ring is idempotent and cannot raise `CF104`.
- The `[timeouts]` schema and the design copy are byte-identical.
- `runner_app.py` passes the two use cases in the constructor order the classes declare.
