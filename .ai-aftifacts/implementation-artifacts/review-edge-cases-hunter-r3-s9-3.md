# Edge Cases Hunter — Story 9.3, round 3

Lens: edge-case hunter only. Session `review-edge-cases-hunter-r3-s9-3`.
Object: `git diff 074e9df..079ffba` on `feat/9-3-build-result-waits` (HEAD `079ffba`).
Round-2 rows read from `triage-9-3-r2.md`. F1–F7 are not repeated unless the fix is wrong. This round
turns on F1/F2's new key: the attempt (`story_id`, `lab_loop`).

Method: traced the new code against its callers, not against the green suite. The decisive caller is
`ReconcileRunsUseCase.execute`, which re-dispatches through `DispatchStoryCommand`.

## Findings

### R3-1 — `lab_loop` is not the attempt: the reconcile re-dispatch writes no move, so the dead attempt's window is inherited

- Severity: **high**. Real.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:246`
  `        key = (story_id, lab_loop)`
- The F1 fix assumes every re-dispatch starts a new attempt with a new `lab_loop`. That is true only for the
  Delivery Manager's send-back (`Run.move` increments on `BUILDING → CLAIMED`, `run.py:45`). The other
  re-dispatch path writes **no** `run.state-changed` record at all:
  `ReconcileRunsUseCase.execute` (`reconcile_runs_usecase.py:104-113`) calls
  `DispatchStoryCommand(run.story_id, run.lab_id)` for a `building` run with no result and no live Dev, and
  `DispatchStoryUseCase` writes only `worktrees.json` — grep shows no `record_source`/`_records.append` on
  its run log. So `lab_loop` stays the same and the key is the same.
- Failing scenario:
  1. Dev A commits the `in-review` flip at head `H` and dies before the push or the PR.
  2. The loop reads: `in-review`, no PR → `_first_seen[(S,0)] = t0`. No result is written, so
     `ReconcileRunsUseCase` re-dispatches in the same tick on the same worktree and the same `H`.
  3. Dev B boots (the loop reads live sessions) and stays on `lab_loop 0`. The first loop read after
     `t0 + build_pr_wait_min` writes `blocked: no PR at <H>` and `_pass` stops **Dev B**
     (`:168-170`) — a fresh session that never had its own window. AC1 ("no result is written and the
     Dev session keeps running") is violated on the new attempt.
  Severity is high because it both kills a live session and spends a Lab loop; `can_claim`
  refuses after the cap, so repeated hits can wedge the Story.
- Why the added test misses it: `test_should_wait_again_when_a_new_attempt_starts_at_the_same_head`
  fabricates `_move("claimed", sha=BASELINE, lab_loop=1)`. No writer produces that record on this path.
- Smallest fix: a dead Dev's wait must not survive. In `_pass`:
  `outcome = self._read(run.story_id, records, prove=True)` / `if outcome is None and not live:` /
  `    self._forget_wait(run.story_id)`, and add a test whose second attempt appends **only**
  `_move("building")` (no claim) before the second pass at `t0 + 16 min`.

### R3-2 — a proof fault now resets the clock, so a persistent fault means the wait never expires

- Severity: **medium**. Real.
- `read_build_result_usecase.py:251`
  `            self._first_seen[key] = now`
- F3's fix is right for a fault that outlasts the window, and wrong at the other end: if **every** read
  faults (missing App keychain item, GitHub down for the session, `gh` unauth), each tick sets
  `first_seen = now`, so `now - first_seen >= wait_min` is never true (`build_result.py:112`).
- Failing scenario: the PR exists but cannot be read. The loop waits forever: no result, no DM item, no
  `story-end`, and the Dev session stays alive indefinitely. `busy_no_progress_min` has no reader yet
  (`spec-9-3` deferred list), so the only backstop is the 30-minute `stuck-lab` health row, which reports
  and does not stop. The deferred entry says "the read keeps waiting"; it does not say the window never
  closes.
- Smallest fix: keep F3's reset, and add an absolute bound per attempt — e.g. keep the first sighting of
  the attempt once, and when `now - attempt_start >= wait_min` with the last read still a fault, write
  `blocked` with a distinct reason (`the Story PR did not read for <n> min`), so the DM learns the cause.

### R3-3 — the lost-stop retry cannot see a result once a claim follows it

- Severity: **low**. Real, narrow.
- `read_build_result_usecase.py:163`
  `        if live and has_result(records, self._head(run)):`
- F4 moved the retry before the run-state gate, but it still asks `has_result`, which resets on every
  `claimed` record (`build_result.py:63-69`). A `blocked` result, a DM send-back (the claim), and a stop the
  session never took leave a live Dev with `has_result == False` for the whole new attempt.
- Failing scenario: the Dev ignores its `story-end` notice; the DM claims the Story back after the
  `blocked` result; the loop never retries the stop; `DispatchStoryUseCase` answers `CF602` for the new
  attempt until the health path intervenes. This is the exact wedge F4 was meant to remove.
- Smallest fix: ask `result_for_head(records, self._head(run)) is not None` (the rule already ignores the
  claim reset only in the sense that it returns the latest attempt's record), or read the last
  `run.build-result` at `HEAD` regardless of a claim after it, for the stop decision only.

### R3-4 — one attempt has one window across heads, so a new commit can be blamed instantly

- Severity: **low**. Real.
- `read_build_result_usecase.py:253`
  `        first_seen = self._first_seen.setdefault(key, now)`
- The key drops `head`, so the attempt's first sighting is shared by every head the Dev commits during the
  wait. T3's "a new head waits its own time" now holds only across attempts.
- Failing scenario: the `in-review` head `H1` waits from `t0`; at `t0 + 14 min` the Dev commits a fix at
  `H2` (a live session is read, and a normal push-then-PR flow commits more than once); the first read of
  `H2` is already inside the window, so at `t0 + 15 min` the result is `blocked: no PR at <H2>` — a reason
  naming a commit that is one minute old — and the Dev is stopped mid-push. Cost: a false `blocked` and one
  Lab loop.
- Smallest fix: store `(first_seen_at, head)` per attempt and reset the time (not the attempt) when the head
  changes, so AC3's window measures the absence of a PR at the head being judged.

### R3-5 — the evidence of an abandoned attempt is carried into the next attempt's result

- Severity: **low**. Real, and it becomes reachable through R3-1's same-key path.
- `read_build_result_usecase.py:357`
  `        key = (story_id, lab_loop)`
- `_evidence` is popped only when a record is written (`:222`). An attempt that ends with no write — killed
  Dev, parked Story, R3-1's re-dispatch — leaves its list, and the same `lab_loop` hands it to the next
  attempt.
- Failing scenario: attempt 0's hook moves `bmad-build-auto-result-1.md` and then the Dev dies before the
  flip. Attempt 1 writes an `in-review` result at a head that never held that file (it was moved), and the
  record names it as this attempt's evidence. A reader of the result, and the PR body built from it, sees
  evidence for work the result's head does not contain.
- Smallest fix: pop `_evidence` for an attempt that ends without a write (same place as R3-1's
  `_forget_wait`), and keep the paths only for a live attempt.

### R3-6 — a legacy `in-review` result at a closed or merged PR pays a fetch and two `gh` reads every tick, forever

- Severity: **low**. Theoretical for the post-9.3 path, real for a legacy log.
- `read_build_result_usecase.py:312`
  `        if not self._pr_at_head(worktree, story_id, head):`
- `_ring_late`'s only marker is the Validator inbox item (`:310`). When the proof answers `False` — a PR
  that is `CLOSED`/`MERGED`, or a branch rename — no item is written, so the next tick proves again
  (`git fetch` plus `find_pr`/`read_pr`).
- Failing scenario: a `building` run with a pre-9.3 `in-review` result at `HEAD` whose PR has since merged,
  and a DM that never moved the run. Every loop tick spends one authenticated fetch and two `gh` calls for
  that Story for the life of the runner.
- Smallest fix: on a `False` proof for a recorded head, write the DM item once with the reason (or a marker
  item) so the tick stops proving, and let the `True` case write the real ring.
- Not for this Story if the leader prefers to record it: no AC covers a legacy head whose PR closed.

## Hunted edges with no new finding

| Edge | Verdict |
| --- | --- |
| Retry stop when the session is already ending | Handled: `StopSessionUseCase._join` keeps the step, the notice's request id dedupes (`send_notice` → `same_content`, `time` is minted), and the wake handler's proof window suppresses a second rung. The leftover is R3-3. |
| `lab_loop` increments while the Dev still runs | Handled: the old key is orphaned and the new attempt starts fresh; the orphan is R3-5's leak. |
| Fault at exactly the window | Handled: `>=` gives one clean boundary; the fault case is R3-2. |
| A fault that alternates with a real read | Intended: each fault restarts the clock; the wait doubles, it never writes a false `no PR`. |
| A worktree deleted mid-await | Handled: `ref_sha` answers None, `build_outcome` writes "no HEAD"; the hook never calls the proof, and the loop's per-Story catch (`:149-153`) keeps the pass alive. |
| Branch renamed mid-await | Round-2 E6, unfixed and not in the triage list; the behaviour is unchanged (`branch_is_ours` False → waits, then blames the PR). Not re-argued here. |
| An attempt that ends without a write | R3-1 and R3-5 name the two consequences. |
| Dict growth over a long run | Round-2 E9, unfixed. The shape is unchanged except that `_forget_wait`'s full scan (`:268`) now also runs per `_read`, so a leaked entry costs on every tick. Recorded, not re-argued. |

## Counts

6 findings: 1 high (R3-1), 1 medium (R3-2), 4 low (R3-3 … R3-6).
Highest: R3-1 — `lab_loop` counts send-backs, not dispatches; a reconcile re-dispatch moves nothing, so a
new Dev inherits the dead attempt's `first_seen` and is written `blocked` and stopped on the first read
after the window.
