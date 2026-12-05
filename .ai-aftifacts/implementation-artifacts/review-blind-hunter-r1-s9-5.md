# Review — Blind Hunter, round 1, Story 9.5

Object: `git diff c1b09141..8bd64c25` on `feat/9-5-no-work-waits` (19 files, +959/−17).
Scope: `epics.md:2324-2350`, CAP-5, AD-3, AD-12. Only this lens. No edits.
Finding floor: 70 kB diff → floor(sqrt(70) + 1) = floor(9.37) = 9. Found 14.

## Findings

### F1 — HIGH — the `waiting` row can never fire; the registry never stores `waiting`

`runtime/celestia/shared/domain/rules/health_digest.py:121`

```python
        if session.status is SessionStatus.WAITING:
```

`RefreshSessionStatusUseCase` maps every Claude `waiting` status to BLOCKED before it writes the registry:

`runtime/celestia/shared/domain/rules/session_health.py:55-56`
```python
    if status == WAITING:
        return SessionStatus.BLOCKED
```

So a live court's `registry/sessions.json` holds `blocked`, never `waiting` (`launch_session_handler.py:335` writes STARTING, and `_follow` is the only status writer). AC6 ("an Agent session is `waiting`") therefore has no reachable input. The unit test passes only because it builds a `Session` object directly with `status=SessionStatus.WAITING` (`test_health_digest.py:244`) — the same false premise sits in `plan-9-5.md` ("reuse `WAITING`"). A wrong implementation passes all tests and ships a dead row.

Smallest fix: test `SessionStatus.BLOCKED` (keep `WAITING` too, for an old registry), and add one use-case test whose seeded session is BLOCKED.

### F2 — HIGH — an acked problem is re-reported every loop without re-checking, and it starves the 15-minute pass

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:115`

```python
            problems = dedupe((*problems_in(previous), *agents))
```

`_write` then calls `new_problems(previous, problems, self._held(digests))`, and `new_problems` marks a problem new when its key is `not in still_held` (`health_digest.py:311-314`). Once the Delivery Manager acks an item, every problem carried by `problems_in(previous)` is new again. This path does not run `_runs`, `_staging` or `_recorded`, so a `staging-failing` or `health-problem` row that healed is re-asserted from the old digest, unverified, 60 seconds later. Each write also resets `digest_due` (`:118` → `:147`), so while the DM keeps acking, the due pass never runs and the stale row repeats forever. At the old 15-minute cadence this was 4 reports/hour; on the loop it is 60.

Smallest fix: on a non-due pass, decide the item and wake only for keys absent from every earlier digest (not "not still held"); never let an ack alone make a carried row new.

### F3 — HIGH — the PO waits on a `verdict` inbox item that it can never receive

`skills/factory-po/SKILL.md:366-367`

```markdown
   missing one answers `CF401`. Ask the Review Lead to review that head, then wait on its `verdict`
   inbox item; never recheck on a timer. Ask the Delivery Manager for the merge after that verdict lands.
```

The verdict item is written to the Delivery Manager only — `submit_verdict_usecase.py:303` sets `"to": DM` and `:309` appends to `inbox_log(DM)`. Nothing writes a `verdict` item to `po`. The added instruction therefore produces exactly the silent wait this Story exists to remove: the PO holds the Plan PR turn with no wake source, and the new test locks the wrong text in (`test_plan_review_request.py:25` asserts "`verdict` inbox item").

Smallest fix: say the Review Lead's `verdict` item goes to the Delivery Manager, and the PO ends its turn after the request; or make `_ring` also notify the requester. Then change the pinning test.

### F4 — MEDIUM — two help requests to one missing helper collapse to one, and the second never wakes the DM

`runtime/celestia/shared/domain/rules/health_digest.py:136`

```python
        Problem(HEALTH_PROBLEM, helper, f"help request {request.id} has no live session")
```

The problem key is `(health-problem, helper)`. Two open requests to the same helper dedupe to one row naming only the first request id. Worse, when the first closes, the key stays the same and `new_problems` reports nothing, so request 2 is never reported. AC2 says the problem names the request.

Smallest fix: subject the request (`request.id`), and put the helper in the detail.

### F5 — MEDIUM — the stranded-validator row and the stalled-Dev row share one key, so one hides the other

`runtime/celestia/shared/domain/rules/health_digest.py:113-115`

```python
                Problem(
                    STUCK_LAB,
                    run.story_id,
```

`stuck_labs` already emits `Problem(STUCK_LAB, run.story_id, ...)` for a stalled Dev (`:83`). Both conditions can hold at once, and `execute` puts `*agents` before `*self._runs()`, so `dedupe` keeps the validator detail and silently drops the Dev stall. If only the Dev stall survives, its key matches the earlier digest, so no new item — the DM never learns the Lab also stopped moving.

Smallest fix: give the new row its own check value, or make the subject carry the owner (`f"{story}:{owner}"`).

### F6 — MEDIUM — a contacts write that fails is never retried, though the docstring says it is

`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1619` (fresh path) and `:1580`/`:1589` (replay)

```python
        self._add_lab_contacts(config, lab_id, names, now)
```

`_add_lab_contacts` swallows the failure and logs "the next `lab-create` retries" (`:1630-1631`). But a retried `lab-create` finds `opened is not None`, calls `_ensure_validator`, and returns — it never reaches `:1619`. AC5's grant can therefore stay missing for the Lab's life. The test only covers the fresh path.

Smallest fix: call `_add_lab_contacts` on the replay branch too.

### F7 — MEDIUM — every early digest resets the 15-minute clock, so the scheduled checks can be deferred

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:114-118`

```python
        if not digest_due(previous, self._clock):
            problems = dedupe((*problems_in(previous), *agents))
            if not new_problems(previous, problems, self._held(digests)):
                return ClockResponse(())
            return self._write(previous, problems, digests, now)
```

`digest_due` reads the newest `health.digest` (`health_digest.py:342-350`), and the early write appends one (`:147`). Agent-row churn — a new help request id, a busy row that clears and returns — postpones `staging-failing`, `dependency-changed` and `stale-claim` indefinitely. The docstring claims the 15-minute cadence "stay[s] as [it is]".

Smallest fix: gate the early write on a separate record kind or a stored "last scheduled pass" time, so carrying agent rows forward does not move the scheduled clock.

### F8 — LOW — "an idle court costs nothing here" is false, and the reads repeat on a due pass

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:190-191`

```python
        The registry, the Lab log and the help log are read once. A `busy` Agent's inbox, transcript and
        oldest child are read only for that Agent, so an idle court costs nothing here. Nothing is
```

`_agent_rows` reads `labs.jsonl`, `registry/sessions.json`, every live Lab's run log, and `help/requests.jsonl` on every 60 s loop, and re-parses each run log with `Run.from_records` twice per active log. On a due pass `_runs()` repeats all of it. The 15-minute gate existed to keep this cost off the loop.

Smallest fix: correct the docstring, or pass the already-read `labs`/`sessions` into `_runs()`.

### F9 — MEDIUM — UAT Scenario 1 cannot build its Given, and Scenario 2 cannot exist

`tests/uat/testcases/TC-9.5-01-a-silent-wait-becomes-one-health-problem.md:54`

```bash
WINDOW="$(jq -r --arg agent "$LAB_ID-validator" '.[] | select(.agent_id == $agent) | .window_id' \
```

`registry/sessions.json` is `{"sessions": [...], "updated_at": ...}` (`json_registry_repository.py:44`). `.[]` yields the array and the timestamp string; `select(.agent_id)` on an array raises, `WINDOW` is empty, and `kill-pane -t ""` never stops the Validator. Line 79 then asks for a registry `status` of `waiting`, which the runner never writes (F1), so Scenario 2 has no setup. Line 58 also greps for any `stuck-lab` digest in the whole file, including one written before the kill, so it does not prove "within one loop".

Smallest fix: `.sessions[]`, seed `blocked` (or fix F1 first), and compare the digest count before and after the kill.

### F10 — LOW — the skill-text test pins a phrase and misses the contract

`runtime/celestia/shared/files/repositories/test_plan_review_request.py:25`

```python
        "`verdict` inbox item",
```

The test checks three phrases in one section. It passes for text that names a recipient which does not exist (F3), and it does not check that a verdict with no `story_id` is accepted or that the DM receives the item. The subject is `skills/`, but the file lives under `shared/files/repositories/`; `parents[5]` silently walks up to the repo root.

Smallest fix: drop the "inbox item" phrase, assert the DM is the recipient, and move the test beside the skill-text helper.

### F11 — LOW — `lab_lists` takes three names and a Term Set and ignores all of them

`runtime/celestia/shared/domain/rules/contacts_seed.py:5`

```python
def lab_lists(term_set: TermSet, lab_id: str, dev_name: str, validator_name: str) -> dict[str, list[str]]:
```

The body builds `f"{lab_id}-{Role.DEV.value}"` and never reads `term_set`, `dev_name` or `validator_name`; the test proves they are ignored (`test_contacts_seed.py:965`). A caller reads this as "names matter", and a later change to display-name ids would need a signature change anyway.

Smallest fix: take `(lab_id)` only.

### F12 — LOW — the "oldest child command" is the first child that has a command

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:236-243`

```python
    def _oldest_child(self, session: Session) -> str | None:
        """The command of the oldest child of the Agent's process, or None when it has none."""
```

`ProcessApi.children` is a flat `ps` list with no age; the loop returns the first non-empty `command_of`. AC3 says "its oldest child command". Today `ps` is pid-ascending so it lands close, but nothing in the code or interface guarantees it.

Smallest fix: say "first child command" in the detail and docstring, or sort by pid explicitly.

### F13 — LOW — an unrelated one-line `CF610` change rides in this Story

`runtime/celestia/utils/error_codes.py:232`

```python
            "whose id or unit does not match its flow, a setup slug another Story holds, an ambiguous "
```

The build report calls this "a pre-existing `main` break" and says `feat/9-4` already holds the change. It is not Story 9.5, it will conflict with that branch, and it is unverified against the design row in this diff.

Smallest fix: drop it here and let `feat/9-4` carry it.

### F14 — LOW — the `blocked-session` row ignores liveness, so a stale entry is a permanent problem

`runtime/celestia/shared/domain/rules/health_digest.py:121-122`

```python
        if session.status is SessionStatus.WAITING:
            found.append(Problem(BLOCKED_SESSION, session.agent_id, "waiting for the User"))
```

No `is_live` call. A registry entry left `waiting`/`blocked` by a session that died stays a health problem until the tick removes it, and the DM is told an Agent waits when none runs. Every other row in this file checks liveness first.

Smallest fix: require `is_live(session, locks, process)`.

## Counts

- High: 3 (F1, F2, F3)
- Medium: 5 (F4, F5, F6, F7, F9)
- Low: 6 (F8, F10, F11, F12, F13, F14)
- Total: 14

## Not verified

- The 60 s loop timing, a real transcript mtime, and a live DM ack cycle: unit tests only.
- Whether `PHASE`/`_held` ack behaviour of the real DM matches the test fixtures.
