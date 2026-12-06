# Verification report — SendMessage inbox item fix

Branch `fix/epic-9-court-sweep`. Read head `81ffbb38` (the docs commit); the fix commit is
`046f098e` and the report commit is `81ffbb38`. `main` is `c204ce3f`, so the fix set is
`6924f915..HEAD` over the UAT record. No product file was changed by this verification; both
mutations were reverted.

## Verdict

| Item | Result |
| --- | --- |
| Four gates | PASS, `6748 passed` |
| Direct message writes one `message` item and one wake | PASS |
| Repeat with the same message id writes no second item | PASS |
| Channel post unchanged | PASS, no diff and 95 talk tests green |
| Widened `hung-session` still fires for a busy old child | PASS |
| Mutations | 2 of 2 red |

Safe to merge: yes. Safe to rerun the court: yes. This fix covers the shape the sweep recorded, an
idle DM with a direct message and no inbox item. The busy-child row stays as the backstop.

## 1. Four gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1151 files already formatted`, exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`, exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `6748 passed in 397.38s`, exit 0 |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 37`, `pass 37`, `fail 0`, exit 0 |

The fix report's count matches.

## 2. Behaviour

### Direct message to an idle Role — one item, one wake

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:81` appends the
`channel.message`, then `:82` calls `_ring`. `_ring` writes the item at `:101`:

```python
written = self._records.append(inbox_log(receiver), item)
if written.id != item.id:
    return
self._bus.execute(WakeAgentCommand(receiver, MESSAGE_ITEM))
```

The item fields at `:91` are `to` the receiver, `item: message`, `ref: message.id`, and a summary of
the sender and topic. The wake is the same command any inbox item uses.

Test: `test_should_write_one_message_item_and_wake_the_dm_when_a_direct_message_arrives`
(`test_record_sent_message_usecase.py:102`). It asserts one channel record, exactly one item with
`ref == channel.id`, and exactly one `WakeAgentCommand` with `agent_id == delivery-manager` and
`item == message`. The controller test
`test_should_write_the_dm_message_from_the_bound_sender_when_the_session_reports_a_send`
(`test_observing_controller.py:80`) also asserts the item beside the channel record.

### Repeat with the same message id — no second item, no second wake

The item request id at `:90` is `f"runner:dm-item:{message.id}:{receiver}"`. The record store at
`jsonl_record_repository.py:75` returns the first record when a request id repeats with the same
content, and `:102` then skips the wake.

Test: `test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again`
(`test_record_sent_message_usecase.py:127`). It runs `execute` twice with `new_request_id` fixed to
`"abc"`, so both calls resolve to the same channel message id. It asserts one channel record, one
item and `["WakeAgentCommand"]`.

Limit: the key is the channel message id, not the hook report. A repeated report with a fresh
`uuid4` makes a new channel message and a new item. The hook has no message id
(`RecordSentMessageRequest` carries `session_id`, `to`, `text`) and does not retry, so this is a
narrower guarantee than "a repeat writes no second item" without the "same message id" condition.

### Channel post unchanged

`git diff 6924f915..HEAD -- runtime/celestia/modules/talk` is empty. `PostToChannelUseCase` keeps
its own item and wake logic. `pytest runtime/celestia/modules/talk` → `95 passed`.

### Widened `hung-session` still fires

`test_should_report_a_busy_agent_with_no_unacked_item_when_its_oldest_child_outlasts_the_window`
(`test_health_digest.py:394`) still asserts one row for a 6-minute child at a 5-minute window. The
young-child test at `:419` still asserts `found == ()`. The observing, digest and controller set is
`116 passed`.

## 3. Mutations

| Removed | Edit | Failure |
| --- | --- | --- |
| inbox write | `written = item` in place of the `append` | `ValueError: not enough values to unpack (expected 1, got 0)` at `test_record_sent_message_usecase.py:112`; 1 failed, 15 deselected |
| idempotency key | item request id changed to `uuid.uuid4().hex` | `ValueError: too many values to unpack (expected 1, got 2)` at `test_record_sent_message_usecase.py:141`; 1 failed, 15 deselected |

After the reverts, `git diff HEAD -- runtime` is empty and the targeted tests pass.

## 4. Findings

1. **The repeated-report shape is still not idempotent.** The item id follows the channel message id,
   but the channel id is `uuid4` per call. The stated test passes because `new_request_id` is fixed.
   A hook that reports the same `SendMessage` twice writes two messages, two items and two wakes.
   This is outside the stated requirement; it is a limit of the fix.
2. **A crash between the channel append and the item append loses the item.** The hook is
   report-only and does not retry (`ReportMessageSentUseCase`), so the wake never happens for that
   message. The write order is channel then item; the window is small and no test covers it.
3. **The wake failure is swallowed on purpose.** `_ring` catches `Exception`, logs it, and keeps the
   item; `RewakeInboxesUseCase` can ring the idle Agent later. This matches D16 and the code comment.
4. **The read head is the docs commit.** Head `81ffbb38` contains fix `046f098e`; the prompt's
   "head `046f098e`; report `81ffbb38`" reads as the fix and its report. No other commit exists
   between them.

## Limits

- No UAT run and no VM start. The direct-message path was verified by unit and controller tests, not
  by a live court.
- The controller wiring was checked at `runtime/celestia/apps/runner_app.py:1163`, where the bus is
  now passed to `RecordSentMessageUseCase`. The full runner boot is covered by the suite, not by a
  live process.
