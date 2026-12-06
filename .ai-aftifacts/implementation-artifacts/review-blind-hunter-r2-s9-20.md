# Blind Hunter review — Story 9.20, round 2

Diff `c92b45d7...fa2b561f` on `feat/epic-9-reliability`. Files read at `fa2b561f` with `git show`.
Nothing edited, nothing committed. Round-1 findings repeated only where the fix is wrong or incomplete.
The six pre-existing `validate_json` failures are not re-reported.

Diff size 64,873 bytes = 63.4 kB. Finding floor N = min(floor(sqrt(63.4) + 1), 10) = **8**.
Found 16.

| Severity | Count |
| --- | --- |
| high | 1 |
| medium | 1 |
| low | 14 |

Blocking: H1.

---

## H1 — The push record now names the branch's local ref, not the commit that was pushed

`runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:56`

```python
        sha = self._git.ref_sha(worktree, f"refs/heads/{request.branch}")
```

The push itself is `HEAD` to the branch. `runtime/celestia/shared/api/impl/git_cli_api.py:197-198`:

```python
    def push(self, worktree: Path, branch: str, token: str) -> None:
        self._network(worktree, ["push", "origin", f"HEAD:refs/heads/{branch}"], token)
```

`git push` moves the remote branch to **HEAD** and never moves the local `refs/heads/<branch>`. Measured in a
scratch repo (`HEAD=79c97ad…`, `refs/heads/b=9df8ae0…`, then `git push ../remote.git HEAD:refs/heads/b`):
`remote b=79c97ad…`, `local refs/heads/b=9df8ae0…`. So after the push the new line names the **stale local
branch**, and the old line (`ref_sha(worktree, "HEAD")`) was the commit that was actually pushed. R1-5 was a
wrong finding; its fix makes the record wrong in exactly the case it targets (HEAD detached or on another ref).

What breaks:

1. `branch.pushed.sha` no longer names the pushed head (the catalog: "the runner has the head SHA").
2. The building row looks for a result at that sha (`obligations.py:424`), but the build result's `head` is
   read from HEAD (`read_build_result_usecase.py:204`: `self._git.ref_sha(story_worktree(...), HEAD)`). The
   two can never meet when HEAD differs from the branch ref, so the row rings and escalates a Dev who pushed
   correctly.
3. Worse: if the stale branch ref already has a `run.build-result` in the state log, `obligations.py:424`
   skips the row **entirely** for the new push. No ring, no health, no Escalation: R21 comes back silently.

The new test certifies the defect. `test_push_own_branch_usecase.py:342` seeds `{"HEAD": "other",
"refs/heads/story/1-2-login": "c9"}` and `:352` asserts `("c9", "c9")`. The repository's own `FakeGit.push`
models the opposite: `modules/publishing/usecases/fakes.py:180` sets `self.refs[REMOTE_REF] = self.refs["HEAD"]`,
so the fake says the pushed commit is `"other"`. The assertion contradicts the fake, the real `git push`, and
`read_build_result`. Revert to `HEAD`, or read the remote ref the push updates, and assert the value the push
actually sent.

---

## M1 — The escalation question and the health detail now read as broken English

`runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:248-252`

```python
    def _settles(self, row: Obligation) -> str:
        what = " or ".join(row.settled_by) if row.settled_by else "an outcome"
        if row.story_id:
            return f"{what} for {row.story_id}"
        return what
```

`obligations.py:45-55` fills `SETTLED_BY` with noun phrases: `"a run.build-result at its sha"`,
`"a newer branch.pushed of the same Story"`, `"the owner's outcome after its ack"`. `_escalate:151-154` puts
them after "to":

```python
            f"{row.story_id or row.key} has waited {awaited} min for {owner} to "
            f"{self._settles(row)}. How should the Factory go on?"
```

Rendered for a building row: "1-2 has waited 20 min for Albedo to a run.build-result at its sha or a newer
branch.pushed of the same Story for 1-2. How should the Factory go on?" For an item row: "... for Albedo to
the owner's outcome after its ack." This is the FR-17 `question` field the User reads in the GitHub issue, and
`_health_detail:255` carries the same phrase. R1-13 turned the old verb phrases ("a build result") into noun
phrases without changing the sentence that consumes them, and `_settles` appends "for <story>" a second time
inside a clause that already ends with "of the same Story". Keep `settled_by` for the ledger and give
`_settles` a verb form, or rewrite the question as "waiting on <phrase>".

---

## L1 — The reminder skip is wider than the geometric ring it fixes

`runtime/celestia/shared/domain/rules/obligations.py:190-194`

```python
def _runner_reminder(item: Record) -> bool:
    if item.request_id.startswith(OBLIGATION_KEY) or item.request_id.startswith(f"{RUNNER}:health-item:"):
        return True
    return item.agent == RUNNER and item.fields.get("item") in (NOTICE, HEALTH_ITEM)
```

The second clause skips **every** runner-written `notice`, not only the ring and health reminders the ring
breeds (R1-1). `notice()` always writes `agent: runner` (`rules/inbox.py:40`), so stop, pause, budget, shutdown,
epic-restart, release, retro, board-sync and staging-sync notices stop opening a row. Their only remaining
watch is `RewakeInboxesUseCase`, which rings an **idle** agent once per tick (`rewake_inboxes_usecase.py:38-50`);
a busy agent that never acks a stop notice now has no deadline, no health record and no Escalation. The triage
prescribes this wording, so this is a scope risk, not a code slip: restricting the clause to the two reminder
prefixes would fix the ring explosion with no loss.

## L2 — The naive-time test cannot see what it claims, and the docstring state the why is missing

`obligations.py:567-574` now coerces a naive stamp to UTC (`moment.replace(tzinfo=UTC)`) instead of the
triage's "skip a row whose time is naive, or wrap the rule call with one warning". The new test
(`test_sweep_obligations_usecase.py:660-679`) seeds `time="2026-12-06T02:00:00"`, `NOW=02:51`, and asserts only
that the good row was swept; the naive row is coerced to 02:00 UTC and is ringed too, and the test still passes.
The test name says "a good row when another is naive" but it does not assert the naive row's fate, so a
regression that rings it (or one that skips it) stays green. A comment stating why UTC is the right guess (every
writer stamps an offset: `rewake_inboxes_usecase.py:73-78`) would meet the tuned-behaviour rule.

## L3 — A long item summary cuts the owner name and the action out of the ring

`sweep_obligations_usecase.py:242-246` builds `f"Overdue: {row.summary}; {owner}, decide the next step"`, and
`inbox.summary` caps the text at 200 (`rules/inbox.py:14-16`). An item summary at the schema's own 200 limit
makes the ring text ~240 chars, so `summary()` keeps only "Overdue: " plus the item text and drops the owner
name and "decide the next step" — the exact addition R1-22 and R1-10 made. Put the owner and the action first.

## L4 — `Obligation.ref` is dead

`shared/domain/entities/obligation.py:27` adds `ref: str = ""`; `obligations.py:183` sets it from the opening
item, and nothing reads it (grep: only the assignment). R1-22 named "the item's `summary`/`ref`"; only
`summary` reached the ring. Delete the field, or use it in the escalation question so the User can find the
item (an item row without a Story is named only by `item:<uuid>`). Dead Code / Speculative Generality.

## L5 — A state log with a build result but no move re-opens a building row

`obligations.py:409-413`

```python
        state = states.get(story)
        newest = _newest_move(state)
        if newest is None:
            logger.warning("%s: a branch.pushed record has no run state; the row uses the push agent", story)
            owner = push.agent
```

When the log exists and holds a `run.build-result` but no `run.state-changed` (a rotated or truncated state
log), this branch skips the result check at `:424` and opens a building row even though the result for that
shah exists — it rings a Dev who already delivered. The warning text is also wrong: the run state **does**
exist; it holds no move. Move the result check above the branch and say "holds no move".

## L6 — The display-name read sits outside the per-row guard and re-reads the registry per write

`sweep_obligations_usecase.py:257-258` reads `self._registry.sessions()` on every ring, escalation and health
detail. `_maintain_health` (called at `execute`'s end, not wrapped by the per-row `try`) calls
`_health_detail` once per open row with a health record, so one `OSError`/`JSONDecodeError` from
`JsonRegistryRepository._entries` (`json_registry_repository.py:67-72`) aborts the sweep after its actions, and
`N` rows cost `N` whole-file reads per loop. `open_obligations` already received the session tuple at
`execute:91`; pass a name map to the use case instead of reading per action.

## L7 — The retry test does not pin the idempotent request id, and a partial open records a different ask

`test_sweep_obligations_usecase.py:550-609` asserts two bus calls and one marker, but not that the second
`OpenEscalationCommand.request_id` equals the first. The retry is safe only because the id is reused (AD-16);
a regression to a fresh id passes this test and duplicates the GitHub issue after a partial open. Related
product gap: when the first attempt created the issue but the record write failed, `OpenEscalationUseCase`
finds the issue by key and appends `opened_record(ask, ...)` with the **new** ask (the awaited minutes and the
recommendation changed), so the ledger's `question`/`context` no longer match the issue the User reads
(`open_escalation_usecase.py:58-71`). Assert `commands[0].request_id == commands[1].request_id`.

## L8 — The TTL skip removes the last backstop for an obligation problem

`archive_stale_health_usecase.py:41-43` keeps every `runner:obligation:` problem forever, on the premise that
the sweep removes it (`_maintain_health`). If the sweep stops running (`execute:88-91` returns on a config
fault; `open_obligations` can raise before `_maintain_health`), the problem neither archives nor routes:
`recorded_problems` excludes obligation keys (`health_digest.py:310-322`), so the digest never names it. It
sits in `registry/health.json` silently forever. Keep a longer TTL for obligation keys, or log once when a
problem outlives the sweep.

## L9 — `request_key`'s "never longer than 128" does not hold for a long suffix

`health_digest.py:457-467` promises `never longer than the schema's 128 characters`, but the fallback is
`f"{OBLIGATION_KEY}{sha256(key)[:16]}:{suffix}"` = 35 + `len(suffix)`. All current suffixes are short
(`health-item:<uuid>` = 47 → 82; attempts; `escalation`), so no live failure, but a caller with a longer suffix
(hash of a longer id, a digests list) silently exceeds 128 and the same `CF101` abort H2 fixed returns. Hash
the suffix too, or assert the invariant in the helper.

## L10 — An unreadable OD inbox now duplicates its items instead of suppressing them

`run_health_digest_usecase.py:376-382` skips the Operations Director fault and continues. `_held` then cannot
see the OD's unacked items, so the DM-owned problems are "new" again and `digest_items:428-455` writes another
OD item for each, keyed by the **new** digest id. While the fault lasts, every 15-minute digest adds one item
per DM-owned obligation. This is the triage's chosen trade (the DM item must still land), but it turns a read
fault into an append flood in the other inbox; suppress only the DM's problems instead of returning `None`,
and skip the OD items for the pass.

## L11 — The dispatch refusal count treats a `done` spec as a refusal, and the docstring is stale

`dispatch_story_handler.py:41-44` counts `not answer.dispatched` as a refusal. `DispatchStoryUseCase:102-103`
and `:129-130` answer `False` when the Story's spec is `done` (AD-6) or already done — a state the DM cannot
clear by dispatching. The claimed row then rings, raises health and opens an Escalation about a Story the
Factory will never dispatch. `answer is None` is unreachable (the use case always returns a `DispatchPresenter`),
and the class docstring (`:17-21`) still says "None is the answer for a refused dispatch, so the caller that
retries (`ReconcileRunsUseCase`) never counts it as dispatched" — the handler now counts it itself. Keep the
refusal for a real refusal, and name the `done` answer for what it is.

## L12 — `>=` settles on an outcome written before the ack in the same millisecond

`obligations.py:209-212` replaced `_at > acked_at` with `_at >= acked_at`. With millisecond stamps, an outcome
record written **before** the ack in the same millisecond now settles the item; the triage offered "or by
record order within the same millisecond", which `>=` does not provide (it has no order). Compare records by
their position in the log for the equal case, or compare whole milliseconds and keep `>`.

## L13 — The replay test removes the record it should find

`test_sweep_obligations_usecase.py:393-406` deletes the `obligation.overdue` record before the second loop, so
the second loop must write it again; the assertion `len(_overdue_records) == 1` cannot see the
`_write_overdue` guard (`sweep:133-135`). The mutant that removes that guard stays green. The guard is
redundant with `JsonlRecordRepository.append`'s own request-id check, so no product risk — but the test's claim
"writes nothing twice" covers only the ring-item guard. Keep the record and assert the appended count on both
loops.

## L14 — The shared-agent building test passes at an earlier filter

`test_obligations.py:653-661` (`test_should_open_no_building_row_when_a_shared_agent_pushes`) passes because
`_building_rows:400-403` drops any push without a `story_id` **before** the R1-15 state gate and fallback run.
It proves the filter, not the fallback owner, and would not catch a regression that attributes a story-less
push to a run. A case that reaches the fallback with a Story push whose state log is missing already exists
(`:615-627`); this one adds little.

---

## Checked and found sound

- Escalation retry order: the guard checks `ESCALATIONS` before the open, the marker is written after success,
  and a retry reuses the truncated/readable id (`sweep:147-180`); `opened_record` stores the command's request
  id (`open_escalation_usecase.py:58-71`), so the guard finds it.
- `request_key` truncation keeps `obligation` full (`sweep:135-145`), stays 82 chars for the real
  `todo-cli.1` key and a 70-char Story id, and is deterministic.
- The building gate: a real R21 push in `claimed` opens a row, and a fix-loop push arrives in `claimed` or
  `building` (the only states a Dev writes between; `run.py:20-41`), so no real push is skipped.
- The same-ms and `owner_of` changes: `guard.alert` and `hold.draft-cleared` carry `agent_id` of the subject
  with `agent: runner`, but neither log is read by the sweep (`sweep:43-50`, `OUTCOMES`/`CHANNELS` only), so
  they cannot settle an item today.
- `archive`/`_maintain_health` agree on the `runner:obligation:` key, and `recorded_problems` already excludes
  it, so no duplicate routing.
- The design wording `branch.pushed` (R1-16) matches `Record.create(request.agent_id, ...)`.
