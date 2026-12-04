# Blind Hunter review — Round 2, Story 9.3

Object: `git diff 074e9df..e638799`, branch `feat/9-3-build-result-waits`. Round-1 fix is `e638799`.
Lens: Blind Hunter only. Session `review-blind-hunter-r2-s9-3`.

Round-1 rows not re-reported: T1, T2, T6, T7, T9, T10, T12, T14, T15, T18. I read each fix and
agree with it, except where a finding below names the hole the fix leaves. Focus: what the
`execute` / `execute_loop`+`_pass` split broke — a result that never lands, a session that never
stops, a wait that never starts.

Findings: 0 high, 3 medium, 2 low.

---

## 1. MEDIUM — the wait is keyed by head only, so a re-dispatched attempt inherits the dead attempt's clock

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:230`

```python
        first_seen = self._first_seen.setdefault((story_id, head), now)
```

The wait is an attempt's timer, but the key is `(story_id, head)`. Reconcile re-dispatches a
`building` run with no result and no live Dev session (`reconcile_runs_usecase.py:95-105`), and that
dispatch **reuses the same worktree and branch, so it keeps the same HEAD**
(`dispatch_story_usecase.py:94-96`: `reuse = branch_is_ours(command.story_id, branch)`). So:

1. Dev A flips to `in-review`, no PR yet; loop pass sets `_first_seen[(S,H)] = t0`.
2. Dev A's window closes. In the same loop tick `_read` returns `None` (waiting, nothing written),
   then `delivery.reconcile` re-dispatches the Story at head `H` and Dev B starts.
3. Dev B inherits `t0`. At `t0 + build_pr_wait_min` `_await_pr` returns `blocked` and `_pass`
   executes `StopSessionCommand("lab-1-dev", "story-end")` — stopping **Dev B**, a live session that
   was never given its own `build_pr_wait_min`.

`_write` already keys by `lab_loop` for exactly this reason (`:384`: `runner:build:{story_id}:{head_sha[:12]}:{lab_loop}`),
and the wait key dropped it.

The two docstrings that justify the loop order now assert the opposite of the code:
`reconcile_runs_usecase.py:52` "`ReadBuildResultUseCase` writes that result at the `Stop` hook, before
this pass reads the same log ... the read pass that runs before this one has already recorded the new
HEAD", and `delivery_controller.py:54` "Read the build result of every `building` Story whose Dev Agent
session is gone". After the split the read pass can leave a run unsettled and reads live sessions.

Smallest fix: key `_first_seen` by the attempt — `(story_id, run.lab_loop)` (pass `lab_loop` into
`_read`/`_await_pr`) — and drop a Story's wait in `_pass` when `live` is false and no result exists.
Correct the two docstrings with it.

## 2. MEDIUM — evidence moved at one head is lost when the result lands at the next head

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:332-345`

```python
    def _evidence_key(self, story_id: str, head: str | None) -> tuple[str, str]:
        return story_id, head or UNKNOWN_COMMIT
```

```python
        key = self._evidence_key(story_id, head)
        if moved:
            kept = self._evidence.setdefault(key, [])
            kept.extend(path for path in moved if path not in kept)
```

T8's fix carries the moved paths to the later read that writes the result, but only while `head`
stays the same. `_keep_evidence` (`:318-330`) uses `shutil.move`, so it moves the files once. A hook
pass that ends a turn before the final commit (the spec still `draft`/`in-progress` at head `H0`, a
`.patch` or `bmad-build-auto-result-*.md` already written) stores the paths under `H0`; the Dev then
commits the flip at `H1`, and `_read` at `:209` reads `_kept_evidence(story_id, H1, [])` → `[]`. The
`in-review` record is written with no `evidence` field and the `H0` entry is never popped (only
`:211` pops the current head), so it leaks for the life of the runner.

Evidence belongs to the attempt, not to the commit, which is why the hook may move it before the
verdict at all.

Smallest fix: key `_evidence` by `(story_id, lab_loop)` and pass `run.lab_loop` beside `head`; the
attempt's entry is popped once when the result is written.

## 3. MEDIUM — a proof fault still runs the wait clock, so an outage becomes `blocked: no PR at <head>`

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:229-234`

```python
        now = self._now()
        first_seen = self._first_seen.setdefault((story_id, head), now)
        proof = self._pr_at_head(worktree, story_id, head)
        if proof is None:
            # A read fault is not "no PR": no evidence writes nothing and the wait keeps running (T7).
            return None
```

T7's fix stops the *immediate* false `no PR`, but `first_seen` is set before the proof and is not
moved when the proof faults (`:230`). A `git fetch`/`gh` fault that lasts longer than
`build_pr_wait_min` (a GitHub outage, an expired token until renewal, a locked keychain) leaves
`now - first_seen >= wait_min` already true; the first read that then succeeds and answers `False`
lands on `build_result.py:112-113`:

```python
    if first_seen_at is not None and now - first_seen_at >= timedelta(minutes=wait_min):
        return BuildOutcome(BLOCKED, f"no PR at {head[:12]}")
```

So the outcome is again "no PR at `<head>`" for a PR that was never observed to be absent — the very
misreading T7 named, delayed instead of removed — and the Dev session is stopped with that reason in
the DM item.

Smallest fix: on a fault, move the clock instead of leaving it — `self._first_seen[(story_id, head)] = now`
when `proof is None` (set it after the fault check on the first pass) — so only time in which the
absence could be read counts.

## 4. LOW — the stop retry lives inside a `building`-only pass, so a live Dev can outlive its run

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:156`

```python
        if run.state is not RunState.BUILDING or run.lab_id is None:
            return
```

T2's retry is in `_read`'s `has_result` branch (`:182-183`), and `_read` is only reached through
`_pass`, which returns here for a run that left `building`. A Dev session that stays live after its
result (a stop that finds a finished stop record, `stop_session_usecase.py:50-53`, returns without
touching it) is never re-stopped once the App Validator or the DM moves the run on, and it keeps the
Story wedged for re-dispatch (`CF602`). Narrow trigger, but it is the only place the code cannot
recover.

Smallest fix: run the `has_result` + `live` stop check before the run-state gate (read the result
log for any run with a live Dev and a recorded result), or move `story-end` retry into the
reconcile pass.

## 5. LOW — a worktree on the wrong branch waits out the clock and blames the PR

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:262-264`

```python
        branch = self._git.current_branch(worktree)
        if not branch_is_ours(story_id, branch):
            return False
```

A detached worktree (`current_branch` answers `None`) or a Story built on a branch that is not
`story/<id>-*` answers `False`, so the read waits the full `build_pr_wait_min` and then writes
`blocked` with the reason `no PR at <head>`. The DM item names the wrong fault: no PR was looked for;
there was no Story branch to have one. Nothing in the reason tells the next Agent to check the
branch.

Smallest fix: return a distinct outcome for this case (for example `blocked` with
`the worktree is not on a Story branch: <branch or "detached">`) instead of letting it fall into the
wait.
