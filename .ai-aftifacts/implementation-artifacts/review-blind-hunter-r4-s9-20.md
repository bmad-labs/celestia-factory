# Blind Hunter review — Story 9.20, round 4 (final patch)

Diff `7eba9369...e4f0d245` on `feat/epic-9-reliability`, product and tests read at `e4f0d245`
(the fix commit `e4f0d245`, six files, 17.9 kB). Scope: the five fixes in `triage-9-20-r3.md`
(R3-1 to R3-5). R3-6, R3-7 and the deferred rows are not findings. Nothing edited, nothing
committed. Probes ran in exported copies under `/tmp` and were removed.

Round-1 and round-2 defects were re-checked where this patch touches them. None is reopened.
The six pre-existing `validate_json` example failures are not re-reported.

Finding floor N = min(floor(sqrt(17.9) + 1), 10) = **5**. Found 2 new that survive the "fix is
wrong or incomplete" filter; the rest of the floor is the accepted and deferred rows R3-6 and R3-7.

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 2 |
| low | 2 |

Blocking: M1, M2. Verdict: **FAIL**.

---

## M1 — A refused Delivery Manager item now consumes the dependency report it never delivered

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:181-194`, `:197-218`

```python
            for item in items:
                written = self._write_item(item)
                if written is None:
                    # One refused inbox must not hold the other items or the digest: the next pass retries.
                    continue
                wrote = True
```
```python
        if new:
            self._consume(new)
```
```python
    def _consume(self, problems: tuple[Problem, ...]) -> None:
        """Remove each dependency key this digest wrote an item for, so one change is one report.
```

`_consume` removes every `plan:depends-on:` key named by `new`, whether or not the item that
carried it was written. R3-1 changes the item loop from "one refusal stops the pass" to "skip the
refused item and land the digest", so a pass can now land with the Delivery Manager item refused.
When the refused item is the only carrier of a dependency change, the key is deleted from
`registry/health.json` and the DM never learns of the change. `execute_request_usecase.py:1030`
adds that key only when a Plan PR changes the dependency, so nothing re-opens it: the report is
lost for good. The docstring's own rule ("each dependency key this digest **wrote an item for**")
is now false.

Measured (fake store, DM inbox read **and** append broken, one `plan:depends-on:6-6:...` problem,
one DM-owned overdue obligation so the OD item is built):

```text
at e4f0d245  assert dependency_key not in [problem.key for problem in health.open]  -> PASS
             (the key is gone; no DM item was appended)
at 7eba9369  the same assert                                                        -> FAIL
             (the key stays; the pass wrote no digest and retried)
```

The pre-patch pass returned before `append(HEALTH, digest)` and before `_consume`, so the key
survived and the next pass reported it. The patch turns a retry into a silent loss. This is the
exact DM-fault case R3-1 exists for: a broken DM inbox plus a DM-owned obligation.

Fix: consume only the dependency problems whose item was written, or skip `_consume` when any item
in `items` was refused. Add the case above as a test; the current R3-1 test cannot see it because
its DM item is the `stale-claim` item, not the dependency item.

## M2 — A refused Operations Director item is never retried while the DM item holds the digest

`run_health_digest_usecase.py:183-191`, `:407-415`

The new comment promises "the next pass retries". For an OD item refusal that promise is false as
long as the DM item written in the same pass is unacked:

```python
        by_id = {record.id: record for record in digests}
        held: list[Record] = []
        for item in items:
            if item.fields.get("item") != HEALTH_ITEM:
                continue
            digest = by_id.get(item.fields.get("ref"))
```
```python
                held.append(digest)
```

`_held` holds a whole **digest**, not a problem. The written DM item references the digest, so
`_held` returns that digest and `new_problems` treats every problem in it as held, including the
`obligation-overdue` problem the DM item does not name (it went to the OD). Result: the failed OD
item is not rebuilt on the next pass, and the DM item names `stale-claim` only. Nobody is told of
the obligation problem until the DM acks an item that never mentions it, or the Escalation opens.

Measured (OD append fails in pass 1, error cleared before pass 2):

```text
at e4f0d245  appends to operations-director after the fault clears: []
at 7eba9369  appends to operations-director after the fault clears: one item
```

This is not the accepted R3-6 limit. R3-6 accepts "the DM item carries the obligation problem" on
an OD **read** fault; here the OD inbox reads, the DM item does not carry the problem, and the
pre-patch pass retried on its own. Only a per-path write fault triggers it (a full disk fails the
DM item too and the all-refused rule still returns without a digest), but the digest's contract is
to survive a file fault per recipient, and the code comment states the wrong behaviour.

Fix: treat a refused item as unheld, or retry refused items on the next pass independently of
`_held`. Add the two-pass test above.

## L1 — The ring for a DM-owned validating row repeats the ask

`sweep_obligations_usecase.py:265-271`, `:279-282`

```python
        head = f"Overdue for {owner}: "
        tail = "; decide the next step"
        text = row.summary or self._settles(row)
```
```python
            if row.owner == DELIVERY_MANAGER:
                return "decide the next step after the holdout results"
```

R3-2 gives the DM "decide the next step after the holdout results"; R3-4 always appends
"; decide the next step". A run row has no summary, so the ring for the exact row R3-2 fixed reads:

```text
Overdue for delivery-manager: decide the next step after the holdout results; decide the next step
```

Measured by rendering the R3-2 row with the shipped sweep (probe, removed). The escalation question
is correct; only the ring duplicates the ask. R3-4's tests cover a building row and a summary item
row, so this run-row combination is untested. No AC is broken; fix by making the tail part of the
ask, or by dropping the tail when `_settles` already asks that step.

## L2 — The `health` branch of the item phrase is unreachable (note, no action)

`sweep_obligations_usecase.py:275-278`; `obligations.py:164`, `:190-192`

No health item can open an item row: every health item's request id starts with
`runner:health-item:` or `runner:obligation:`, and `_runner_reminder` skips both. So
`row.item_kind in (NOTICE, HEALTH_ITEM)` can only match `NOTICE` today. The triage asked for both
kinds, so this is harmless and needs no change in this patch; keep it for the day a health item
with another id exists, or drop the branch with R3-7's next-Story table work.

---

## Checked and found sound

| Fix | Evidence |
| --- | --- |
| R3-1 flags | DM fault returns `(None, True)` (`:402`), OD fault sets `operations_reachable = False` (`:406`); only the OD read fault suppresses `to_operations` (`:176-178`). Both existing tests pass, plus the new DM-fault test: one OD item, no DM append, digest lands. |
| R3-1 write order | `continue` at `:185` is real: replacing it with `return ClockResponse(())` turns `test_should_write_the_operations_director_item_when_the_delivery_manager_inbox_is_unreadable` red (two items exist in that case, the `stale-claim` DM item and the OD obligation item). All-refused still writes no digest (`test_should_write_no_record_when_the_item_write_fails`, `:795-808`). |
| R3-2 phrase | Owner-aware for both owners; other states keep their verb. State-only mutant turns both validating tests red. |
| R3-3 notice text | `item_kind` is set from the item record (`obligations.py:184`); removing the notice branch turns the `runner:help-escalation:` test red. Work items keep "record an outcome for the item"; `_item_settled` (`obligations.py:202-203`) agrees. |
| R3-4 ring text | Exact form and punctuation match the triage; both new tests fail on the old `Overdue for X: decide the next step. <text>` wording. The 200-char cap holds with the tail intact (`head` 25 + 153 + `tail` 22 = 200), so R2-8 stays green. |
| R3-5 guard | `OverlappingRecords` folds no repeat and holds one `obligations.jsonl` view for both loops; removing the `find_by_request_id` guard in `_write_overdue` turns the new test red (two marker appends). The one-loop ring-guard wake assertion stays green. |
| No reopened defect | R2-8 long summary keeps owner and ask; R2-3 building/item questions unchanged; R2-10 one registry read; R2-9 dead `ref` stays gone; R3-5 keeps the ring-guard test; R3-3/R3-4 do not weaken any existing text test. |

## Verification

- `pytest` on the two touched test files at `e4f0d245`, clean export: `75 passed`.
- Mutants run in the same export and reverted: R3-1 write order (red), R3-2 state-only phrase
  (2 red), R3-3 notice branch removed (red), R3-4 old ring text (2 red), R3-5 `_write_overdue`
  guard removed (red).
- M1 and M2 probes: same test source run at `e4f0d245` and at `7eba9369`; patch fails, base
  passes as quoted above. `os`/`pathlib` untouched in the repo.
- Not run: the four gates and the UAT. The builder's report holds the gate counts; the UAT is the
  verifier's.
