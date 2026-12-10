# Edge Review 9.22 — r1

Reviewed range: `37b5ebaf...b961fdbf` (`b961fdbf`). Lens: forgotten corner cases (no refactor advice).
Read at a detached worktree under `$TMPDIR/celestia-review-edge-9-22/` (removed after the review). Probes
and output stay in `$TMPDIR/celestia-review-edge-9-22/`. No UAT, no VM, no planning edit.

Targeted suites at the reviewed commit: 237 passed (`test_display_names.py`,
`test_record_sent_message_usecase.py`, `test_open_pr_usecase.py`, `test_read_build_result_usecase.py`,
`test_build_result.py`).

**Verdict: FAIL.** 1 high, 1 medium, 0 low.

| Severity | Count |
| --- | --- |
| High | 1 |
| Medium | 1 |
| Low | 0 |
| Items handled | 11 of 13 |

## Findings

### E1 — High: the sender notice breaks on a space or a long address

Location: `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:141-148`

```python
item = notice(
    sender,
    f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}",
```

The raw `request.to` enters the `request_id`. The envelope schema binds `request_id` to
`requestId`: `maxLength: 128` and `pattern: ^[A-Za-z0-9:._/-]+$`
(`runtime/celestia/shared/files/repositories/schemas/06-data-modeling/_common.schema.json:47-52`,
referenced at `.../02-factory-records/_envelope.schema.json:13`).

Inputs that fail (probe output in `probe_edge.out`):

| Input | Result |
| --- | --- |
| `to="Domain 1 App Validator"` (a Term Set title, or a stale Lab title) | `FactoryError: inbox.item request_id ... does not match '^[A-Za-z0-9:._/-]+$'` |
| `to=" Nahida"` (leading whitespace) | same pattern failure |
| `to="x"*62` | `FactoryError: ... request_id ... is too long` |
| `to="x"*61` | ok |
| `to="a1f1fd86d406e0b51"` (the J1 value) | ok |

Failure: `_report_unnamed` writes the health problem first, then `_ring_sender` builds the invalid
record. `JsonlRecordRepository.append` validates and raises, so `execute` raises. No notice is
written. A retry repeats the same failure. The sender is never told to resend. This defeats AC 2 on
the exact class of value the notice exists for: a value that matches nothing. A display name with a
space is plausible; the Term Set names in the tests are `Domain Keeper` and
`Domain 1 App Validator`.

Fix: keep the address out of the key, or use a stable digest.

```python
key = f"runner:dm-recipient:{sender}:{request.session_id}:{hashlib.sha256(request.to.encode()).hexdigest()[:12]}"
```

Test: none. `test_should_ring_the_sender_once_when_to_matches_nothing` uses only the 17-hex value.

### E2 — Medium: an empty or dash-only address resolves to the sole session

Location: `runtime/celestia/shared/domain/rules/display_names.py:65-71`

```python
prefix = {
    session.agent_id
    for session in registered
    if session.agent_id.startswith(address)
    or session.session_id.startswith(address)
    or session.session_id.replace("-", "").startswith(address.replace("-", ""))
}
```

`to=""` makes every `startswith("")` true. `to="-"` normalizes to `""` and does the same. With one
registered session the set has one member and the rule answers that `agent_id`; the use case writes
a `channel.message` to it and opens no health problem. Probe:

```
recipient of '' with one session: lab-1-dev
recipient of '-' with one session: lab-1-dev
recipient of '-' with two sessions: None
```

Empty is blocked upstream by `RecordSentMessageRequest.from_params`
(`runtime/celestia/modules/observing/models/requests/record_sent_message_request.py:22-27`,
`INPUT_INVALID`). `to="-"` is non-empty and passes that guard, so it is reachable through
`hook.message-sent`. AC 2 says a value that matches nothing keeps one health problem; this value
silently delivers to one Agent.

Fix: reject an address that has no alphanumeric prefix before the prefix set, and guard the
normalized compare.

```python
if not address or not address.replace("-", ""):
    return None
...
or (normalized and session.session_id.replace("-", "").startswith(normalized))
```

Test: none. `test_should_answer_none_when_a_prefix_matches_two_sessions` uses `lab-1-`, which has
two matches.

## Hunt table

| # | Input | Verdict | Evidence | Test |
| --- | --- | --- | --- | --- |
| 1 | `in-review` result, PR at another head | Handled. `_pr_at_head` answers `PrProof(False)` when `state.head_sha != head`; the wait ends `blocked`, and `_write` adds `pr` only for `IN_REVIEW` (`read_build_result_usecase.py:616-618`, `:766-767`). No `pr`. | `test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another` (`:861`); blocked/no-pr guard at `:416`. No dedicated wait-expiry test; the guard covers it. |
| 2 | PR closed after the proof | Handled as a snapshot. `_pr_at_head` reads `OPEN` once; a close between the proof and `_write` leaves the proved fact in the record. No re-check. Low consequence: the merge gate reads the PR again. | `test_should_write_no_result_when_the_pr_is_closed_at_head` (`:873`) closes before the read, not after the proof. Test of the after-proof race: none. |
| 3 | `_await_pr` timing | Handled. First sighting is set before the proof; wait is awake time; `>= wait_min`; a read fault keeps the clock. | `test_should_start_the_clock_at_a_faulting_first_read...` (`:1016`), `..._a_logged_sleep_spans...` (`:939`), `..._awake_time_reaches...` (`:955`), new attempt/head at `:1103`, `:1131`, `:1159`. |
| 4 | `to` is a display name and a session prefix | Handled. The name map is read first and returns before the id branches (`display_names.py:51-53`). | `test_should_prefer_the_display_name_when_a_name_and_an_id_match` covers name vs `agent_id`; name vs session prefix has no dedicated test, same order. |
| 5 | `to` is a UUID with dashes / without dashes | Handled. Whole UUID matches `session_id` exactly (`:58-63`); the undashed 32-hex form matches the normalized prefix (`:70`). Probe: 32-hex resolves. | Whole with dashes: `test_should_resolve_a_session_id_when_it_is_given_whole`. Without dashes: `test_should_resolve_a_session_id_prefix_when_the_dashes_are_left_out` uses 12 chars, same predicate. |
| 6 | empty `to` | Blocked before the rule by `from_params` (`INPUT_INVALID`). The rule itself still resolves it (E2). | None. |
| 7 | `to` with whitespace | **FAIL — E1.** A leading/trailing space goes to the notice path, and the raw space in `request_id` makes the notice append raise. No channel message, no notice. | None. |
| 8 | two sessions sharing a prefix | Handled. The candidate set holds distinct `agent_id`s; two answers give `None` (`:72`). Two sessions of one Agent give one answer. | `test_should_answer_none_when_a_prefix_matches_two_sessions`. |
| 9 | unknown sender | Handled at the controller: the sender is `caller.agent_id`, bound to a Factory session; `hook_message_sent` refuses a session mismatch. The notice uses that id and `WakeAgentCommand`; a wake failure is caught (`record_sent_message_usecase.py:152-156`). | No test for an unregistered sender; the binding refuses it upstream. Wake-failure guard follows the existing `_ring` pattern. |
| 10 | sender in a dead session | Handled upstream. A dead session has no live socket, so the caller binding refuses. If the session dies before the wake, the wake raises and is caught; the notice stays in the log. | None. |
| 11 | blueprint PR opened by a Dev | Handled by AD-23: Blueprint authors are PO or Architect, so `may_open_kind` raises `ROLE_NOT_ALLOWED` before any GitHub call (`shared/domain/rules/github_writes.py:120-122`; `open_pr_usecase.py:78-81`). The AC's "any Role" is bounded by AD-23. | `test_should_refuse_cf201_...` uses PO/story; the Dev/blueprint pair has no dedicated test. |
| 12 | blueprint PR whose existing PR is another login's | Handled per spec: `find_pr` returns the open PR by branch with no author filter (`github_gh_api.py:100-104`), and `open_pr_usecase.py:100-102` returns before the assignee expression, so it is not re-assigned. AC 3 does not hold for that input; the spec accepts it ("it is not re-assigned"). | None. |
| 13 | notice key across a retry | Handled for a valid key: same sender, session and address give the same `request_id`; the store returns the first item and no second wake (`record_sent_message_usecase.py:145-147`). A space or long address never reaches the dedupe (E1). | `test_should_ring_the_sender_once_when_to_matches_nothing` calls twice and asserts one notice, one wake, one problem. |

## Notes

- `_ring_late` proves the live checkout's branch when the record names none
  (`read_build_result_usecase.py:646-648`). A worktree moved to another Story branch suppresses the
  late ring. This behavior predates 9.22; the diff only changed the boolean to `PrProof`.
- `_await_pr` computes `self._now()` eagerly inside `setdefault` on every read; no behavior change.
- The `pr` on the DM item is read from the record, not the outcome (`:796`), so `_ring_late` names a
  pre-9.22 record's missing `pr` as no PR. The plan records this as an accepted limit; no test.
