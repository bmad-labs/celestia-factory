# Story 9.20 — Edge Cases Hunter review, round 2

- Reviewer: Edge Cases Hunter (fresh context, deepseek-v4.1-flash)
- Branch: `feat/epic-9-reliability`, read at `fa2b561f`
- Fix diff: `c92b45d7...fa2b561f` (product commit `1ad96b30`)
- Method: path enumeration over the rule, the sweep, the digest, the push path, the dispatch handler and the
  new tests. One rule-level probe in `/tmp`, removed. Verdict: **FAIL** — one high finding.

## Findings

### HIGH

#### H1. The runner-notice skip drops every non-obligation runner notice, so a stalled DM never answers a Help Request that ran out

- Location: `runtime/celestia/shared/domain/rules/obligations.py:190-194`
- Quoted:
  ```python
  def _runner_reminder(item: Record) -> bool:
      """True for a runner-written reminder, which opens no row: its wake is the tick's job (D16)."""
      if item.request_id.startswith(OBLIGATION_KEY) or item.request_id.startswith(f"{RUNNER}:health-item:"):
          return True
      return item.agent == RUNNER and item.fields.get("item") in (NOTICE, HEALTH_ITEM)
  ```
- Corner case: the runner writes a `notice` that asks its owner to act, with a request id outside the
  obligation prefix. `advance_help_clocks_usecase.py:91-99` writes exactly one: the DM gets
  `runner:help-escalation:<id>` — "A Help Request ran out at step higher: ask the User as one Escalation".
  `sync_board_handler.py:129-136` (create the board project), `refresh_session_status_usecase.py:255-262`
  (a crashed session) and `apply_escalation_deadlines_usecase.py:61-67` write the same shape.
- Consequence: no row opens for any of them. The DM is re-woken by the tick, but nothing rings it with a
  deadline, nothing raises the `obligation-overdue` problem, and nothing Escalates. The Help Request that
  ran out silently waits for the User. This is the stall class AD-26 exists to remove, and the design
  still says `item:<item id>` is opened by any `inbox.item` (`designs/09-story-pipeline/obligations.md:19`,
  AC 1 "inbox items and live run states"; `spec-9-20` "An `inbox.item` opens `item:<item id>`").
- Evidence: a probe over the shipped rule with the real help-escalation notice returned `[]` rows; the
  same probe over a non-runner `notice` and a `user-reply` returned one row each.
- Scope note: the first two conditions already cover every reminder the sweep and the digest write
  (ring ids use `runner:obligation:`, the DM digest item uses `runner:health-item:`). The third condition
  adds no coverage and is the only source of the loss. The R1-1 rule test
  (`test_obligations.py:480`) only seeds the two prefixed ids, so it stays green when the third condition
  is removed.
- Suggested fix: delete the `return item.agent == RUNNER ...` line, or restrict it to
  `item.fields.get("item") == HEALTH_ITEM and item.request_id.startswith(f"{RUNNER}:")` plus the documented
  notice kinds. If the broad skip is intended, it needs a correct-course on `obligations.md` and AC 1,
  not a silent code divergence.

### MEDIUM

#### M1. R1-5's fix records a commit that was not pushed, so the building row waits on the wrong sha

- Location: `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:56`
- Quoted:
  ```python
          sha = self._git.ref_sha(worktree, f"refs/heads/{request.branch}")
  ```
  ```python
          self._network(worktree, ["push", "origin", f"HEAD:refs/heads/{branch}"], token)
  ```
  (`git_cli_api.py:198`)
- Corner case: the worktree's `HEAD` is not on `refs/heads/<branch>` — the exact case the new test builds
  (`test_push_own_branch_usecase.py:336-353`, `refs={"HEAD": "other", "refs/heads/story/1-2-login": "c9"}`).
  The refspec sends `HEAD`, so GitHub receives `other`; the local branch stays at `c9` and the push does
  not move it.
- Consequence: the `branch.pushed` record and the presenter name `c9`, a commit that is not on the pushed
  branch. The building row then keys on `c9`; a `run.build-result` at `other` never settles it, and a
  result at the stale `c9` settles a row for a head nobody built — a false ring and a false Escalation
  (the R21/M5 class). The test asserts the wrong value and passes, so the AC "a build result at its sha"
  is not guarded.
- Suggested fix: read the pushed commit — `ref_sha(worktree, "HEAD")` (the base behaviour, exact for this
  refspec) or `refs/remotes/origin/<branch>` after the push — and change the test's expected sha to the
  one the refspec sends.

#### M2. R1-19's test cannot fail: the fake clock never subtracts a moment, so the naive-time guard is untested

- Location: `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:660-681`
- Quoted:
  ```python
      def awake_since(self, moment: datetime) -> AwakeDuration:
          return AwakeDuration(self.awake_by_moment.get(moment, timedelta(0)).total_seconds())
  ```
  (`:48-49`, the fixture)
- Corner case: the test seeds a naive `inbox.item` time and asserts that the good row is still swept. With
  `_moment` reverted to return the naive value (`obligations.py:567-574`), no exception is raised on this
  path: `_overdue` subtracts `row.deadline - row.opened_at` from the same naive record, and the fake
  clock's `awake_since` is a dict lookup that never compares or subtracts the moment. Only the real
  `AwakeDuration.between` (`awake_duration.py:17-22`) does `end - start` and raises `TypeError`.
- Consequence: the mutant that removes the fix stays green, so the regression can return unnoticed. The
  behaviour fix itself is correct; only its guard is missing.
- Suggested fix: assert the naive row is skipped or normalised through a clock that subtracts, e.g. seed
  the fake with `awake_by_moment[naive_utc]` and assert the naive row's action, or make the fake call
  `AwakeDuration.between(moment, self.wall, ())`.

### LOW

#### L1. A building row opened from a push with no state log can never settle, and R1-21 keeps its problem forever

- Location: `runtime/celestia/shared/domain/rules/obligations.py:411-414`, `:429-442`
- Quoted:
  ```python
          if newest is None:
              logger.warning("%s: a branch.pushed record has no run state; the row uses the push agent", story)
              owner = push.agent
              opened_at = _moment(push.time)
  ```
- Corner case: the Story's `state.jsonl` is missing, empty or holds no `run.state-changed`, so the settle
  test (`record.kind == BUILD_RESULT and record.fields.get("head") == sha`) is never reached, and no later
  push exists.
- Consequence: the row opens with `settled_by` naming records that cannot exist, rings, raises a health
  problem and Escalates; `ArchiveStaleHealthUseCase` now skips obligation keys, so the problem stays in
  every digest until the push record is removed.
- Suggested fix: settle the missing-state row on any later `branch.pushed` of the Story, or give it a
  retirement rule (e.g. drop it when the Story directory is gone).

#### L2. A 16-hex key digest can collide and wedge the second row's records

- Location: `runtime/celestia/shared/domain/rules/health_digest.py:464-467`
- Quoted:
  ```python
      return f"{OBLIGATION_KEY}{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}:{suffix}"
  ```
- Corner case: two live keys longer than the readable limit share a 64-bit digest prefix.
- Consequence: `_write_overdue` finds the first row's record for the shared id and returns, so the second
  row's `rering`/`health`/`escalation` records never exist; it rings every loop and never reaches the cap
  or the Escalation. Probability is negligible, the loop is not.
- Suggested fix: keep the readable id to the 128 limit with a longer digest (32 hex chars) or append a
  second digest of the key and suffix.

#### L3. The R1-1 sweep test advances 60 s per loop, so it cannot see the cascade it was written for

- Location: `runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:522-548`
- Quoted:
  ```python
      target.execute(SweepObligationsRequest())
      clock.advance(60)
  ```
- Corner case: with `_runner_reminder` removed, each ring item opens `item:<id>` with
  `deadline = item time + item_outcome_wait_min` (10 min). The test advances 60 s per loop, so
  `awake_since` never reaches the item deadline and the descendant rows never act.
- Consequence: the assertion `{obligation keys} == {item key}` passes with the mutant; only
  `test_should_open_no_row_for_a_runner_reminder_item` guards the fix.
- Suggested fix: advance `settings.item_outcome_wait_min * 60` between loops, and assert the same three
  actions.

#### L4. A `branch.pushed` whose `time` does not parse opens no row and logs nothing

- Location: `runtime/celestia/shared/domain/rules/obligations.py:426-430`
- Quoted:
  ```python
              opened_at = max(pushed_at, moved_at) if pushed_at and moved_at else pushed_at or moved_at
          if opened_at is None:
              continue
  ```
- Corner case: a hand-written or truncated `branch.pushed` line with a `time` that `_moment` rejects.
- Consequence: the same silent miss R1-14 removed for a missing state log, now for a bad time.
- Suggested fix: log one warning naming the Story before the `continue`.

#### L5. `Obligation.ref` is written and never read

- Location: `runtime/celestia/shared/domain/entities/obligation.py:27`, `obligations.py:183`
- Quoted:
  ```python
      ref: str = ""
  ```
- Corner case: none; the field is dead. The ring text reads `summary` only.
- Consequence: a reader believes a ring names the item's `ref`; `spec-9-20` "Name the item's
  `summary`/`ref`" is only half done.
- Suggested fix: use it in the ring text, or drop the field.

## Corners checked with no finding

| Corner | Why it is handled |
| --- | --- |
| an owner that acks a ring | the ring item is skipped as an opening item, so no row exists to settle; the ack still clears the tick re-wake. |
| a runner reminder with a different prefix | every prefix the sweep and the digest write (`runner:obligation:`, `runner:health-item:`) is covered by the first two conditions; H1 is the cost of the third. |
| a key long enough that the hash collides | see L2; same key, different suffix never collides (`:464-467`). |
| a full key in `obligation` vs the shortened request id | `_done_actions` groups by `obligation` (full key) while `find_by_request_id` uses the shortened id, so the ledger and the id agree; `_maintain_health` and `obligation_problems` use the full key. |
| an escalation that opens but the marker write fails | `_write_overdue` runs after `OpenEscalationCommand` (`sweep:160-180`); a failed marker leaves the earlier escalation record, and the next loop skips the open through `find_by_request_id` and writes the marker. `OpenEscalationUseCase:58` is idempotent on the same id. |
| two overdue rows owned by the DM in one digest | `digest_items` writes one OD item per unique subject (`health_digest:442-453`); `_held` dedupes digests. |
| a DM-owned problem plus a normal problem | the DM item names only the non-DM problem, the OD item only the obligation, both `ref` the digest; an ack of either item keeps the digest held for the other. |
| a claimed row after `claim` but before the first refusal | `_overdue` returns `refusals >= dispatch_refusal_loops`; `_action_deadline` then pins the first ring's time and every later record reuses it. |
| a push at the exact newest-move time | `max(pushed_at, moved_at)` returns that instant; the deadline is one wait after it. |
| a push while `validating` | the state gate (`:416`) opens no building row; the validating row owns the work. |
| a `merged` Story with a late push | the state gate skips it (R1-15's test). |
| a `building` push whose result lands in the same loop | the loop reads the logs once, so the result is seen next loop; one spurious ring is possible, never a missing row. |
| a display name missing from the registry | `display_name_of` falls back to the agent id (`github_writes.py:94-96`). |
| a Lab name vs a shared name | the registry match is on the exact agent id, and both forms are registered (`lab-1-dev`, `delivery-manager`). |
| an obligation problem older than 24 h | `ArchiveStaleHealthUseCase` keeps it (`:41-43`); `_maintain_health` retires it when the row closes. |
| an inbox file that disappears between glob and read | `_paths` swallows the listing fault, `_read` swallows the read fault, and both return `()`/`[]`. |
| a naive `deadline` for a claimed row | `_moment` normalises to UTC (`:574`) before `_action_deadline`, `_escalation_due` and `deadline_text`. |
| `rering_cap=1` with `escalate_after_min=1` | loop 1 rings, loop 2 writes health, loop 3 escalates with `attempt = 1`. |
| a `turn.ended` with `agent_id` absent | `owner_of` falls back to the envelope `agent`, as before. |
| a `notice` acked in the same millisecond as the ring record | ring items open no row; the `>=` compare (R1-18) covers the non-notice case. |
| a refused dispatch that reports `dispatched=False` | the handler calls `refused` before returning (`dispatch_story_handler.py:41-43`). |
| a push record append that fails | the caller still gets the success and one warning; the presenter keeps the sha. |

## Verification

- Probe: one script in `/tmp/cf-probe-920`, removed. It showed the help-escalation notice opens no row,
  and that a non-runner `notice` and a `user-reply` each open one.
- Not run: the four gates, the design renders and the UAT. The builder's report holds those counts; this
  review did not re-run them.

## Verdict

**FAIL.** H1 is blocking: code now diverges from the obligation table and AC 1 for every runner notice that
asks its owner to act. M1 records a commit that was not pushed; M2 leaves the naive-time guard untested.
