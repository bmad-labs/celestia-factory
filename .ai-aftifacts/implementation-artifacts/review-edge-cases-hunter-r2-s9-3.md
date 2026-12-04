# Edge Cases Hunter — Story 9.3, round 2

Lens: edge-case hunter only. Base `074e9df`, head `e638799` (`feat/9-3-build-result-waits`).
Scope: the hook/loop split in `read_build_result_usecase.py`, `rules/build_result.py`,
`rules/session_end.py`, `confirm_final_save_usecase.py`, and their tests.
Round-1 rows read from `triage-9-3-r1.md`; a row is not repeated unless its fix is wrong or incomplete.

Verification run: `pytest` on the three touched test modules — 103 passed. Behaviour below is traced from
code, not inferred from a green suite.

## Coverage of the hunted edges

| Hunted edge | Verdict |
| --- | --- |
| Hook returns `None` while the loop is busy | Handled: the loop reads every `building` run, live or not, so a missed hook is recovered within one pass; a 120 s fetch delays, does not lose (E7). |
| Hook returns `None` while the runner is paused | Handled: on resume the loop reads the same `building` run and proves the PR. |
| Spec flips back to `in-progress` after the hook | Finding E1 (the wait key survives a return to the same head). |
| Two `in-review` turns in one loop | Handled: one `_read` per run log per pass; the head key plus `lab_loop` in `_write` prevents a duplicate record. |
| Wait key after a branch rename | Finding E6. |
| Fetch succeeds, `read_pr` fails | Handled locally (E2 is the unbounded-wait consequence). |
| PR closes after the proof, before the write | Finding E10. |
| Result written while the Dev pushes again | Finding E10. |
| Retry stop when the Dev is already ending | Handled by `StopSessionUseCase._join`; the residual hole is E5. |
| Evidence memory across a runner restart | Finding E4. |
| `_first_seen` growth (unbounded dict) | Finding E9. |
| 2 s hook budget with a slow local `git status` | Finding E7. |

## Findings

### E1 — the wait key survives a re-dispatch at the same head and kills the new attempt

- Severity: **medium**. Real.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:230`
  `        first_seen = self._first_seen.setdefault((story_id, head), now)`
- Also `:200-201` (the no-verdict return never reaches `_forget_wait`) and `:247-252`.
- Failing scenario: the Dev dies while its `in-review` head waits (no PR). The reconcile re-dispatches the
  Story; the new claim's baseline is the same commit, so the worktree HEAD is unchanged. `_first_seen`
  still holds the old sighting. The new Dev flips the spec to `in-review` without a PR; the next loop pass
  computes `now - first_seen >= build_pr_wait_min` and writes `blocked` "no PR at <head>", ending a healthy
  session. The T3 fix (triage row) covers a *new* head only; the same head inherits the old wait.
- Smallest fix: key the wait by the attempt — `(story_id, head, run.lab_loop)` — and drop the entry in the
  `outcome is None` return at `:200`, so a turn with no verdict cannot leave a live wait behind.

### E2 — a permanent read fault means the wait never ends

- Severity: **medium**. Real (the T7 deferral names "keep waiting" but not the unbounded case).
- `read_build_result_usecase.py:232-234`
  `        if proof is None:` / `            return None`
- And `runtime/celestia/shared/domain/rules/build_result.py:112` — the timeout is checked only after a
  successful proof.
- Failing scenario: the App keychain item is missing or `gh`/the network is down for the whole wait. Every
  pass returns `None` before `pr_wait_outcome`, so `build_pr_wait_min` never produces the `blocked` verdict.
  The Dev session stays alive, no result and no DM item is written, and the Story waits until a human reads
  the `stuck-lab` health row (30 min, `health_digest.py:251`) and fixes the environment.
- Smallest fix: count consecutive `None` proofs per `(story, head)`; once `build_pr_wait_min` of faults has
  passed, write `blocked` with a reason that names the read fault (distinct from `no PR at <head>`), so the
  DM learns the cause. A separate health row is the fuller fix.

### E3 — the loop now reads a live Dev session, against its own docstring

- Severity: **medium**. Real, narrow window.
- `read_build_result_usecase.py:159-162`
  `        live = live_dev_session(sessions, run.story_id, agent_id, self._locks, self._process) is not None` / `        outcome = self._read(run.story_id, records, prove=True, live=live)` / `        if outcome is not None:` / `            self._bus.execute(StopSessionCommand(agent_id, STORY_END))`
- The docstring it contradicts, `:139-140`: ``        A run whose session still lives is left alone: its `Stop` hook is the reader, and its build may not``
  / ``        be finished yet.``
- Failing scenario: the loop reaches `_keep_evidence` (`:185`) for a live build every 60 s and can move a
  `*.patch` or `bmad-build-auto-result-*.md` the Dev is still writing. A live turn whose committed HEAD
  already carries a `blocked` verdict (a second spec, a committed evidence file, a ticket-tree file) is
  written and the Dev is stopped mid-turn, where the hook would have waited for the turn to end. The
  live read itself is needed for AC2 (the hook does no network), so the skip must not simply return.
- Smallest fix: with `live` true, write only an `in-review` verdict whose PR is proved; leave a `blocked`
  verdict to the `Stop` hook, and move evidence only when `not live`. Correct the docstring either way.

### E4 — evidence moved at an earlier head, or before a restart, never reaches the result

- Severity: **medium**. Real (conditional: evidence present at an earlier head, or a runner restart).
- `read_build_result_usecase.py:341-345`
  `        key = self._evidence_key(story_id, head)` / `        if moved:` / `            kept = self._evidence.setdefault(key, [])`
- Failing scenario: the hook moves a patch at head H1 (a background-subagent turn that leaves the spec at
  `in-progress`), the Dev commits H2, and the loop writes the result at H2 with
  `self._kept_evidence(story_id, head, [])` (`:209`) → `[]`. The result names no evidence while the files
  sit in `.factory/runs/<story>/`. A runner restart between the hook and the loop loses the same list even
  at one head, because the memory is in-process (`:109`).
- Smallest fix: key the moved paths by `story_id` (one attempt per Story), not by head, and clear the
  entry only when the result is written. That also makes the restart case recoverable if the list is read
  from `runs/<story>/` at write time.

### E5 — the T2 retry stop fires only while the run is still `building`

- Severity: **medium**. Real, narrow.
- `read_build_result_usecase.py:156`
  `        if run.state is not RunState.BUILDING or run.lab_id is None:` / `            return`
  versus `:182-183` `            if prove and live:` / `                self._bus.execute(StopSessionCommand(f"{run.lab_id}-{DEV_AGENT}", STORY_END))`
- Failing scenario: the loop writes the result, the lost-stop retry is the only stop, and the DM claims
  the Story (moving the run to `validating`) before the next loop pass. `_pass` then returns at `:156` and
  the live Dev is never stopped; `DispatchStoryUseCase` answers `CF602` for the next attempt until the
  health path intervenes. T2's required fix says "when a result already exists at HEAD and the Dev session
  is still live", which does not restrict the run state.
- Smallest fix: before the `run.state` return, when a live Dev for `run.lab_id`/`story_id` exists and the
  worktree HEAD has a result (`result_for_head`), issue the idempotent `StopSessionCommand` again.

### E6 — a branch rename or a detached HEAD becomes a false `no PR` after the wait

- Severity: **low**. Real (the branch name is the contract, so narrow).
- `read_build_result_usecase.py:262-264`
  `        branch = self._git.current_branch(worktree)` / `        if not branch_is_ours(story_id, branch):` / `            return False`
- Failing scenario: the Dev renames the Story branch, or is mid-rebase (`rev-parse --abbrev-ref HEAD`
  answers `HEAD`, so `current_branch` is `None`), while the head is in `in-review`. `_pr_at_head` answers
  `False`, not `None`, so after `build_pr_wait_min` the result is `blocked` "no PR at <head>" although a PR
  exists under another branch, and the session ends. The wait key `(story, head)` never notices the branch.
- Smallest fix: answer `None` (not proved) when `current_branch` is `None` unless HEAD is a detached read
  the worktree cannot explain; or include the branch in the wait key so a rename restarts the wait.

### E7 — the 2 s Stop budget is still exposed to a slow local git and to the loop's fetch

- Severity: **low**. Real.
- `read_build_result_usecase.py:208`
  `        dirty = True if head is None else bool(self._git.status(worktree))`
- `runtime/celestia/shared/api/impl/git_cli_api.py:299` sets a 120 s timeout on every git call.
- Failing scenario: on a large worktree `git status --untracked-files=all`, `ls-tree`, or the evidence
  move exceed the hook's 2 s runner-call answer limit (`hooks.md:14`), so the hook reports a failure. The
  server-side write usually still lands, but the missed call is only recovered by the next loop pass.
  The loop's `git fetch` (up to 120 s) shares the one worker (`timers.py:54`), so it can make any Stop
  call in that window fail the same way.
- Smallest fix: give the proof fetch a short per-call timeout (the proof is retried next pass), and keep
  the hook to the cheapest local reads; state in the plan that a hook timeout is recovered, not fatal.

### E8 — AC5's late ring is only reachable while the run is still `building`

- Severity: **low**. Theoretical for the production path.
- `read_build_result_usecase.py:178-181` `        if has_result(records, head):` … `                self._ring_late(story_id, run.lab_id, records, worktree, head)`, reached only through `_pass`, which returns at `:156` for any other run state.
- Failing scenario: a result exists for a head, the DM reads its item and moves the run off `building`
  before the PR appears; the loop never calls `_ring_late` again, so AC5's "open PR appears later" is not
  rung. Under the new rule an `in-review` result is only written after the proof, so this state is mostly
  a migration/legacy one.
- Smallest fix: if the late ring must hold for legacy results, run the check over runs whose latest result
  is `in-review` at HEAD regardless of run state, or record the observation reason in the plan.

### E9 — `_first_seen` and `_evidence` keep entries whose run left the read path

- Severity: **low**. Theoretical growth, bounded by Story and head count.
- `read_build_result_usecase.py:107-109`
  `        self._first_seen: dict[tuple[str, str], datetime] = {}` / `        self._evidence: dict[tuple[str, str], list[str]] = {}`
- Failing scenario: a waiting Story is parked or force-moved while its wait runs (`_pass` returns at
  `:156`), or its run ends without a result. The entries are deleted only by `_forget_wait` from a later
  `_read` of the same Story, which never comes. One entry per such Story/head stays for the runner's life.
- Smallest fix: prune in `execute_loop` for every Story key not seen in this pass, or cap the dicts.

### E10 — the proof is a point-in-time read; the write and ring are not re-checked

- Severity: **low**. Real, narrow.
- `read_build_result_usecase.py:276`
  `        return state.state == OPEN and state.head_sha == head`
  and the write at `:208-215`.
- Failing scenario: the PR is closed (not merged) between `read_pr` and the write; the result is written
  `in-review` and the Validator is rung for a PR that accepts no validation. Or the Dev pushes H2 between
  the `ref_sha` read (`:177`) and `_write`: two results and two Validator items exist (H1, then H2 on the
  next pass) and the DM may act on the superseded H1. Both are documented as "read again", but neither
  prevents the earlier ring.
- Smallest fix: include the PR number and its state in the DM/Validator item so a superseded or closed
  head is visible; or re-read the PR state once just before the write when the proof is older than one
  loop interval.

## Rows from round 1 checked and not repeated

T1, T2, T3, T4, T5, T6, T7, T8, T9, T10 hold as implemented; T1's local-read carve-out is E7, T2's
run-state gate is E5, T3's same-head case is E1, T7's unbounded wait is E2, T8's per-head key is E4.
T11–T18 stay accepted/owned as the triage records.

## Counts

10 findings: 0 high, 5 medium (E1–E5), 5 low (E6–E10).
Highest: E1 — the wait key is not the attempt, so a re-dispatch at the same head can be `blocked` on its
first read.
