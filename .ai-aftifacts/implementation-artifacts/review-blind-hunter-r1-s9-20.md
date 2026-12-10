# Blind Hunter review — Story 9.20, round 1

Diff `42232b30...c92b45d7` on `feat/epic-9-reliability`. Files read at `c92b45d7`. Nothing edited.

Scope: obligation rule (`shared/domain/rules/obligations.py`), sweep, digest routing, refusal counter,
push record, `branch.pushed` design (Option A of the approved proposal), tests.

| Severity | Count |
| --- | --- |
| high | 3 |
| medium | 7 |
| low | 5 |

Blocking: H1, H2, H3.

---

## H1 — A runner-written notice or health item becomes its own obligation, so one ring breeds rings

`runtime/celestia/shared/domain/rules/obligations.py:144-156`

```python
        for item in records:
            if item.kind != ITEM:
                continue
            to = item.fields.get("to")
            ...
            if _item_settled(item, acked.get(item.id), to, all_records):
                continue
            deadline = opened_at + timedelta(minutes=settings.item_outcome_wait_min)
            rows.append(Obligation(f"item:{item.id}", to, item.id, opened_at, deadline))
```

Every `inbox.item` opens a row, including the `notice` the sweep itself writes (`_ring`,
`sweep_obligations_usecase.py:117`), the `health` items the digest writes, and every other module's
notice. A `notice` settles only on its ack (`obligations.py:168`).

What is wrong: when the owner is stalled — the exact case AD-26 exists for — nobody acks the ring item, so
10 minutes later `item:<ring id>` is overdue, the sweep rings that row (another notice), and each ring
notice opens one more row. Each generation rings twice, so the ledger and the inbox grow geometrically,
and each row eventually reaches `escalate_after_min` and opens its own Escalation. AC 2 says "raises one
`obligation-overdue` health problem ... then opens one Escalation"; here a single miss yields an unbounded
number of them, and the User is flooded rather than told once. The digest health item sent to the
Operations Director (`digest_items`) opens a row the same way.

Suggested fix: do not open a row for an item the runner wrote as an obligation reminder or a digest item.
Cheapest form: skip `inbox.item` records whose `request_id` starts with `OBLIGATION_KEY` or
`f"{RUNNER}:health-item:"`; or skip `notice`/`health` items whose `agent` is `runner`, and leave the
unacked re-wake to `RewakeInboxesUseCase` (D16). Add a test: ring once, never ack, run several loops, and
assert the count of ring items and rows stays bounded.

## H2 — The Operations Director item's request id can exceed the 128-character limit, and the refusal kills the whole digest

`runtime/celestia/shared/domain/rules/health_digest.py:450`

```python
        request_id = f"{OBLIGATION_KEY}{subject}:health-item:{digest.id}"
```

`requestId` is `minLength: 8, maxLength: 128` (`designs/06-data-modeling/_common.schema.json`). With
`OBLIGATION_KEY` = 18 characters, `:health-item:` = 13 and a UUIDv7 digest id = 36, the key `subject` may
be at most 61 characters. `run:todo-cli.1:validating:<uuid>` is 62, so the request id is 129 and
`JsonlRecordRepository._validate` raises `CF101`.

What is wrong: `_write_item` catches the refusal, returns `None`, and `RunHealthDigestUseCase._write`
returns before appending the digest (`run_health_digest_usecase.py:168-171`). `digest_due` stays true, so
the sweep runs every loop: the DM receives a fresh item each minute (its `ref` names a digest that was
never written, so `_held` never matches), the digest record never lands, and the OD never hears. The
reachable case is exactly the Story's own fixture, `todo-cli.1` (AC 5). The ring keys are near the same
limit for long quick-flow slugs (`runner:obligation:<key>:1` = 82 for `todo-cli.1`).

Suggested fix: keep the request id short — e.g. `f"{OBLIGATION_KEY}health-item:{digest.id}:{index}"` or a
fixed-length hash of the row key — or shorten `OBLIGATION_KEY` for items. Add a test with a quick-flow
story id of 10+ characters that asserts the item is appended and the digest follows.

## H3 — The escalation marker is written before the Escalation, so a failed open loses the Escalation forever

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:109-110`

```python
        self._write_overdue(row, action, now)
        self._escalate(row, action, now)
```

`overdue_actions` chooses every action from the `obligation.overdue` records already written
(`obligations.py:90-93`). `_write_overdue` appends `action: escalation` first; `_escalate` then sends
`OpenEscalationCommand`, which opens a GitHub issue.

What is wrong: if that command raises (GitHub unavailable, `CF…`), `execute` catches it per row
(`sweep_obligations_usecase.py:90-91`), but the marker stays. Every later loop sees the escalation record
and emits no escalation action, so AC 2's "then opens one Escalation" never happens for that row — a
permanent silent loss from a transient fault. This is the one effect with no recovery path: health is
re-added by `_maintain_health`, a ring item is re-checked by its own request id, but the escalation has
neither. The plan says "Check each key with `find_by_request_id` before the effect"; the code checks only
the marker.

Suggested fix: guard the escalation on the effect, not the marker — check
`find_by_request_id(ESCALATION_LOG, request_id)` (and/or an open Escalation naming the row) before writing
the marker, or write the marker after a successful `OpenEscalationCommand`. Add a test where the bus
raises once and the next loop opens the Escalation.

---

## M1 — The first escalation can claim rings that never happened

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:149-152`

```python
        context = (
            f"Opened by record {row.opened_by} at {deadline_text(row.opened_at)}. "
            f"The runner rang {row.owner} {action.attempt} time(s). "
```

`overdue_actions` emits the escalation independently of the ring count (`obligations.py:90-93`), with
`attempt = settings.rering_cap` (2 anything). A row that is already 30+ minutes past its deadline when the
sweep first sees it — the normal state of every open run when this Story ships, or after a pause — is
escalated on the first loop with zero rings sent.

What is wrong: the User-facing question and context (FR-17) and the recommendation
("Restart the owner's session: two rings got no outcome") state a fact that did not happen. The same false
count is written to the `obligation.overdue` record's `attempt`.

Suggested fix: gate the escalation on the health record or on at least one ring, and derive the number from
the `rering` records actually written (`len(rings)`), not from `rering_cap`.

## M2 — The push record names `HEAD`, not the branch that was pushed

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:53`

```python
        sha = self._git.ref_sha(worktree, "HEAD")
```

`git push` pushed `request.branch`, and `own_worktree_for_branch` already proved
`refs/heads/<branch>` exists (`own_branch.py:44-48`). A worktree whose `HEAD` is detached or on another
branch (a rebase in progress, a shared Agent's repository) records a SHA that was not pushed.

What is wrong: the building row opens on that SHA and looks for `run.build-result` at it
(`obligations.py:366`). No result will ever name it, so the row stays overdue and escalates a Dev who
pushed correctly, while the real head has no building row. Also, when `HEAD` is unreadable the code raises
`GITHUB_UNAVAILABLE` with "The worktree has no commit to push" *after* a successful push.

Suggested fix: `self._git.ref_sha(worktree, f"refs/heads/{request.branch}")`. Add a test where `HEAD`
differs from the pushed branch ref and assert the record's `sha` is the branch head.

## M3 — A refused record write after a successful push reports failure and loses the building trigger

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:58-76`

```python
        self._write_push(request, worktree, sha)
        return PushPresenter(request.branch, sha)
```

`_write_push` lets every `append` refusal through: `CF104` when the same `request_id` is retried with a
new head after a partial success, `CF101`, `CF301`, or `CF…` when `record_source("pushes")` answers `None`
(`:64-68`).

What is wrong: the push already happened, but the Agent sees an error — the exact "answering an error for
a move that happened would be a lie" rule the dispatch handler cites. The caller retries the push, which
now fails non-fast-forward, and no `branch.pushed` exists, so R21's building row cannot open for that push.
The `CF104` text also does not say the push succeeded.

Suggested fix: keep the success answer; log the append fault with the SHA so an operator can reconcile, or
retry the append through the write journal. Make the `CF104` message state "the push succeeded; use a new
`request_id` for a second push".

## M4 — `test_should_write_nothing_twice_when_the_loop_replays` never reaches the idempotency guard

`runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:370-385`

```python
    target.execute(SweepObligationsRequest())
    after_first = len(records.appended), len(_overdue_records(records))
    target.execute(SweepObligationsRequest())
```

The two calls share one `FakeClock` at `NOW`; the ring record's time is in no `awake_by_moment` entry, so
`_ring_spaced` answers `awake_since(last) = 0 < RUNNER_LOOP_INTERVAL` and no ring action is produced. The
`find_by_request_id` checks in `_ring` and `_write_overdue` are never consulted.

What is wrong: this is a false-pass test (the plan's own mutant "skip `find_by_request_id` — two records"
would stay green), so AC 2's replay guarantee is unverified.

Suggested fix: `clock.advance(60)` between the two executes (or between the writes) and assert one record
and one item; add a case that re-runs the same attempt with the guard removed and fails.

## M5 — `test_should_write_no_ring_after_a_late_outcome` tests supersession, not AC 3

`runtime/celestia/modules/clocks/usecases/test_sweep_obligations_usecase.py:424-442`

```python
    state[f"runs/{STORY}/state.jsonl"].append(
        _move("reviewing", NOW - timedelta(minutes=2), _record_id("49bd", 9), SHA)
    )
```

Appending a `reviewing` move makes it the newest `run.state-changed`, so the validating row never opens at
all (`obligations.py:190-215`). No ring is ever written, and the assertion only proves that a row which no
longer exists writes nothing.

What is wrong: AC 3's shape — a deadline passes, a ring is written, the settling record arrives late, then
no further ring — is not exercised at the use-case level. The rule test
`test_should_close_the_row_when_a_settling_record_comes_after_a_ring` covers only an `item:` row settled by
an outcome, not a `run:` row.

Suggested fix: seed one `obligation.overdue action: rering` record for `VALIDATING_KEY`, append the
settling `reviewing` move after it, then run two loops and assert no new `obligation.overdue` or item.

## M6 — `test_should_load_the_obligation_waits_when_timeouts_omits_them` does not load anything

`runtime/celestia/shared/domain/entities/test_config.py:323-341`

```python
    target = TimeoutSettings()

    # Act
    waits = (
        target.item_outcome_wait_min,
```

The test the AC 2 table names builds the dataclass directly and asserts its own field defaults. It never
passes a document through `load_config` (`load_config.py:241`) or the config schema, so "when timeouts omits
them" — the schema accepting an absent or partial `[timeouts]` table and the loader merging defaults — is
untested. Omitting a field from `TimeoutSettings` raises `AttributeError` here, but a schema or loader
regression would pass.

Suggested fix: call `load_config` on a mapping with no `[timeouts]` table and on one with only
`item_outcome_wait_min`, and assert all nine values.

## M7 — The Escalation names the owner by fixed id, not the display name the spec asks for

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:145-148`

```python
        question = (
            f"{row.story_id or row.key} has waited {awaited} min for {row.owner} to "
            f"{self._settles(row)}. How should the Factory go on?"
        )
```

The Story spec and FR-17 fix this field as "<Story> has waited <n> min for <owner display name> to <what
settles it>". The User reads `delivery-manager`/`lab-1-dev`, not the name the Term Set gives that Agent.
`_health_detail` and the ring summary have the same gap.

Suggested fix: resolve the display name through the Term Set (inject a name resolver into the use case, or
resolve in the module layer) and fall back to the id only when the name is absent.

---

## L1 — Two owner resolutions for a record the runner writes

`runtime/celestia/shared/domain/rules/obligations.py:183`

```python
    if record.agent != owner:
```

`_is_outcome` uses `record.agent`, while `_with_unsettled_turns` uses
`record.fields.get("agent_id") or record.agent` (`:390`). The design's `turn.ended` Writer row says
"runner, for the owner's `celestia turn done`" (`designs/02-factory-records/turn.ended.md:8`); the example
shows the caller as `agent`, but the two lines disagree. If 9.19 writes `celestia turn done` with
`agent: runner` and `agent_id: <owner>`, the `turn.ended` branch at `:185-186` is unreachable and
`celestia turn done` never settles an item row.

Suggested fix: use one helper, `owner_of(record) = record.fields.get("agent_id") or record.agent`, in both
places, and state in the docstring that `agent_id` wins.

## L2 — A `validating` run with no `lab_id` produces an invalid owner id

`runtime/celestia/shared/domain/rules/obligations.py:278` (and `:329`)

```python
    validator = f"{run.lab_id}-{Role.VALIDATOR.value}" if run.lab_id else Role.VALIDATOR.value
```

`"validator"` is not an `agentId` (`^(po|…|lab-[1-9][0-9]*-(dev|validator))$`). If such a row is ever
produced, the ring item and the `obligation.overdue` record are refused `CF101` on every loop, and the
owner cannot be woken.

Suggested fix: return `None` (no row) when `run.lab_id is None`, and log once, as `_building_rows:364`
already does for a missing Lab.

## L3 — `Obligation.settled_by` is dead

`runtime/celestia/shared/domain/entities/obligation.py:26`

```python
    settled_by: tuple[str, ...] = ()
```

Nothing sets or reads it (grep: this line only), while AC 1 names "its settling records". Either the field
is the intended home for that AC and is missing, or it is speculative.

Suggested fix: drop the field, or populate it from the row's settling record list and test it.

## L4 — A push with no run log is skipped silently

`runtime/celestia/shared/domain/rules/obligations.py:359-361`

```python
        state = states.get(story)
        if state is None:
            continue
```

The plan says: "A Story push with no run log opens none and logs a warning, because no Lab names the
owner." No warning is written, so an ownerless building row is invisible.

Suggested fix: `logger.warning("%s: a push has no state log; no building row", story)` before the skip.

## L5 — The `branch.pushed` design names the wrong writer

`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/branch.pushed.md:8`

```markdown
| Writer | runner, for the caller's `celestia push` (`agent.push`) |
```

The same document's example and the code set `agent` to the caller's id (`lab-1-dev`), and the envelope
says `agent` is "the writer … or runner". A reader implementing the row literally writes `agent: runner`
and loses the caller.

Suggested fix: say the caller's bound id writes it, appended by the runner for its call; keep the envelope
wording consistent.
