# Edge Cases Hunter — Story 9.3, round 4

Lens: edge-case hunter only. Session `review-edge-cases-hunter-r4-s9-3`.
Object: `git diff 079ffba..c0fd9e3` on `feat/9-3-build-result-waits` (HEAD `c0fd9e3`), context
`git diff 074e9df..c0fd9e3`. Round-3 rows read from `triage-9-3-r3.md`; G1–G8 are not repeated. R3-3,
R3-4, R3-5 were never entered in the triage, so their state is checked, not assumed.

Method: traced the new code against its callers and against the writer of the record it now reads:
`LaunchSessionHandler._record_start` (`launch_session_handler.py:233-251`), `ReconcileRunsUseCase.execute`,
`Timer`/`RpcServer` threading, and `ClockApi`. Not traced against the green suite.

The single-worker premise holds and closes three hunt items at once: `runner_app.py:422`
`executor = ThreadPoolExecutor(max_workers=1, ...)` is the one executor for both `Timer.fire`
(`timers.py:56`) and every mutating RPC (`rpc_server.py:46-47,143-145`). So nothing reads a half-written
log, and nothing resets a wait while a proof runs.

## Findings

### R4-1 — the wait is wall time, so a Mac sleep expires every `in-review` build at once

- Severity: **medium**. Real. Production path only: `runner_app.py:727-740` builds the use case with no
  `now` and no clock, so `:97` `now: Callable[[], datetime] = lambda: datetime.now(UTC)` is in force.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:278`
  `        first_seen = self._first_seen.setdefault(key, now)`
  `runtime/celestia/shared/domain/rules/build_result.py:112`
  `    if first_seen_at is not None and now - first_seen_at >= timedelta(minutes=wait_min):`
- AD-12 (`ARCHITECTURE-SPINE.md:364`): "The gap over 60 seconds is a sleep; ... **Clocks skip logged
  sleep intervals**." The codebase already obeys this for every other wait: `compact_session_usecase.py:59`
  "Every wait is awake time (`ClockApi.awake_since`), so a Mac sleep never expires" it. This wait is the
  only one on raw wall clock.
- Failing scenario: a Dev flips the spec to `in-review` at 10:00 and pushes at 10:14; the User closes the
  lid at 10:02. The runner logs the sleep and wakes at 10:30. The first loop read after wake computes
  `now - first_seen = 30 min`, writes `blocked: no PR at <head>`, rings the DM and runs
  `StopSessionCommand(..., STORY_END)` (`:173-174`) — killing a Dev that lost 28 of its 15 minutes. Every
  Story mid-wait at the sleep is hit together.
- Smallest fix: take the `ClockApi` the runner already holds (`outside.clock(records)`), and make the
  wait measure awake time: pass `clock.awake_since(first_seen)` into `pr_wait_outcome` (replace its
  `now`/`first_seen_at` pair with a `waited: timedelta`) and compare it with `wait_min * 60`. Test: two
  reads 15 wall minutes apart with a 10-minute `runner.sleep` record between them write nothing.

### R4-2 — a chain of crashed attempts never expires: each re-dispatch starts a fresh window and nothing counts the chain

- Severity: **medium**. Real.
- `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:194`
  `            attempt = self._attempt(run.lab_id, run.lab_loop)`
  `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:105`
  `                answer = self._bus.execute(DispatchStoryCommand(run.story_id, run.lab_id))`
- The reconcile re-dispatches a `building` run whose Dev is gone, and writes no move, so `lab_loop` does
  not move either (`:93-113`; its own docstring `:54-55` now says "the new attempt waits its own
  `build_pr_wait_min`"). Before G1 the shared `(story, lab_loop)` key made that next attempt inherit the
  dead one's clock, so the Story reached `blocked` once. G1 removed that inheritance and put nothing in
  its place: `can_claim`'s cap reads `lab_loop`, which this path never increments, and
  `refresh_session_status`'s crash-loop rule only refuses a *resume* of the same session id — a fresh
  dispatch is a new id.
- Failing scenario: Dev A flips to `in-review`, commits, and dies (auth, pane kill, sleep) at 4 minutes.
  Tick: no result, no live Dev → dispatch B, new session id, clock restarts at 0. B boots onto the already
  flipped spec, dies at 4 minutes. Tick: dispatch C. No Dev lives 15 minutes, so no read ever writes a
  verdict, the DM never receives an item, and the Story re-dispatches every loop for the life of the
  runner, spending a session per minute. The only signal is the `stuck-lab` health row, which reports and
  does not stop.
- Smallest fix: bound the chain per head. Count this Story's `session.started` records at the current head
  (the reader already opens that log) and, past a small constant (2–3), write `blocked` with a reason such
  as `the Dev session ended <n> times at <head[:12]>`. Test: two re-dispatches below the window each, then
  the third read writes `blocked`.

### R4-3 — `_attempt` ignores `story_id`, so another Story's Dev launch can own this Story's wait

- Severity: **low**. Real gap; the trigger needs a Lab reused while a run is still `building`.
- `read_build_result_usecase.py:244-251`
  `        path = record_source(SESSIONS, agent_id=f"{lab_id}-{DEV_AGENT}")` … `            if record.kind
  == SESSION_STARTED and record.fields.get(SESSION_ID)` … `        return started[-1] if started else
  f"loop:{lab_loop}"`
- The schema says the field is exact: `P_SESSION_STARTED.schema.json` — `story_id` is "Dev Agent sessions
  only: the one Story of the session". The reader takes the newest record of the Lab's Dev Agent whatever
  Story it names.
- Failing scenario: Story X is `building` in lab-1, its Dev is dead, and a dispatch puts Story Y in lab-1
  before X's reconcile pass (a DM `dispatch` RPC with lab-1, or a second `building` run left by a refused
  re-dispatch). The newest `session.started` is Y's. Every read of X is now keyed by Y's session: X's
  window restarts each time Y is re-dispatched, so X can wait indefinitely, and X's `_forget_wait` can pop
  a key that belongs to Y's attempt.
- Smallest fix: pass `story_id` into `_attempt` and keep only
  `record.fields.get("story_id") in (None, story_id)` (mirroring `live_dev_session`'s unknown-is-ours
  rule), so no record of another Story can name this attempt. Test: two launches for two Stories in one Lab
  log; X's wait keys on the record whose `story_id` is X.

### R4-4 — per-attempt keys leak: an attempt that leaves `building` without a write is never forgotten

- Severity: **low**. Real.
- `read_build_result_usecase.py:291-293`
  `    def _forget_wait(self, story_id: str, attempt: str) -> None:` … `        self._first_seen.pop((story_id,
  attempt), None)`
  The same shape at `:381-385` for `_evidence` (`pop` only on write, `:231`).
- Round 3's accepted E9 justified the dict as "at most one entry per live attempt" because
  `_forget_wait(story_id)` swept every key of the Story. It now pops one key, and the only paths that call
  it are reads of that same key. A Story that leaves `building` (parked, killed, moved on) or whose session
  is superseded leaves `(story, dead_session)` behind forever.
- Failing scenario: a long Epic, dozens of blocked/killed attempts on one Story, each leaving a datetime
  and an evidence list. Memory only, but the E9 invariant that the design accepted is gone and the next
  reader of that dict will trust a comment that no longer holds. (`_evidence` can also pin paths from an
  attempt whose files were later overwritten in `runs/<story>/`.)
- Smallest fix: in `_pass`, when `run.state is not RunState.BUILDING` (`:170`), drop every key of that
  Story in both dicts before returning; keep the per-attempt pop for the write path. Test: read an
  `in-review` wait, move the run to `validating`, one loop pass, dict holds no key for the Story.

### R4-5 — one attempt still has one window across heads (R3-4, never triaged, still present)

- Severity: **low**. Real.
- `read_build_result_usecase.py:272-278`
  `        key = (story_id, attempt)` … `        first_seen = self._first_seen.setdefault(key, now)`
- The key got a better attempt id but still no `head`, so every commit the Dev makes inside one session
  shares the first sighting. R3-4 named this; it is absent from `triage-9-3-r3.md` and unchanged here.
- Failing scenario: wait starts at `t0` at head `H1`; at `t0+14 min` the Dev pushes a fix and commits `H2`
  (a live session is read, and push-then-PR routinely commits twice). At `t0+15 min` the read writes
  `blocked: no PR at <H2>` — a reason naming a one-minute-old commit — and stops the Dev mid-push. Cost:
  one false `blocked`, one Lab loop.
- Smallest fix: store `(first_seen_at, head)` per key and reset the time (not the attempt) when the head
  changes, so AC3's window measures the absence of a PR at the head being judged.

## Hunted edges with no new finding

| Edge | Verdict |
| --- | --- |
| Resume keeps its id, so a resume looks like the same attempt | Intended and correct: the resume continues one conversation on one worktree, so the wait and the moved evidence belong to it. The wall-clock consequence is R4-1. A `_flagged_resume` (`launch_session_handler.py:184-199`) starts a *new* id for a holdout-flagged Dev: the window restarts (safe) but the paths that attempt moved are dropped from its result — theoretical, a Dev is not expected to be flagged. |
| `session.started` with no `session_id` | Unreachable from the writer: the schema requires `session_id`; the reader's `fields.get(SESSION_ID)` guard is defensive only. |
| Two `session.started` in the same second | Handled: `records()` returns line order across archives-then-current (`jsonl_record_repository.py:179-187`), archive names are fixed-width microseconds (`factory_files.py:10`), so `started[-1]` is the newest append. |
| The loop reading the log while the launch writes it | Not reachable: one worker thread runs every timer entry and every mutating RPC (`runner_app.py:422`, `timers.py:56`, `rpc_server.py:46-47`); `_record_start` finishes inside the launch call, before any read. A torn line would be skipped anyway (`jsonl_record_repository.py:220-229`) and would only fall back to the previous session, which R4-3 bounds. |
| A fault alternating with a clean read at the window edge | Handled by G2: a fault returns before `setdefault` (`:274-277`), so it neither starts nor resets the clock; a later clean read with no PR applies `>=` and writes `blocked`. Both new tests pass on this reading. |
| A clean read with no PR exactly at `wait_min` | Handled and intended: `>=` (`build_result.py:112`) matches "waits this long ... then blocked" (`configuration.md:99`); the 2-minute and 15-minute tests depend on it. |
| A session id reused by a different Lab | Not reachable: the log is per Agent dir (`record_files.agent_dir`, `labs/lab-N/agents/lab-N-dev/sessions.jsonl`), and `_check_free` refuses a live id or a live display name (`launch_session_handler.py:259-268`). |
| Entries for a Story that left `building` | R4-4. |
| No launch record at all (the `loop:{lab_loop}` fallback) | Documented fallback (`:237-251`). It silently restores the G1 defect when the log is absent, but only for a Story whose Dev was launched before its Agent dir existed; the next launch writes the record. No new finding. |
| R3-3 (lost-stop retry cannot see a result after a claim) | Still open, unchanged (`:167`), not in the triage; not re-argued here. |
| Deletion check | The removed story-wide `_forget_wait` sweep is R4-4; the removed fault reset was retired on purpose by G2. Nothing else was removed. |

## Counts

5 findings: 0 high, 2 medium (R4-1, R4-2), 3 low (R4-3, R4-4, R4-5).

Highest: **R4-1** — the build wait is measured on the wall clock with a plain `datetime.now`, so a Mac
sleep longer than `build_pr_wait_min` (15 min default) makes the first read after wake write `blocked` and
stop every Dev that was waiting for its PR, against AD-12's "clocks skip logged sleep intervals" and the
pattern `compact_session_usecase` already follows.
