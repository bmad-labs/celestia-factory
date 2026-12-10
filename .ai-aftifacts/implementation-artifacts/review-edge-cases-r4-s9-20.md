# Story 9.20 — Edge Cases Hunter review, round 4 (final patch)

- Reviewer: Edge Cases Hunter (fresh context, deepseek-v4.1-flash, effort high)
- Branch: `feat/epic-9-reliability`, read at `e4f0d245`
- Patch: `7eba9369...e4f0d245`; product commit `e4f0d245` (6 files, 264 insertions, 10 deletions). Product
  tree at `e4f0d245` is identical to `43aa1e63`.
- Scope: triage rows R3-1 … R3-5 (`triage-9-20-r3.md`). R3-6 and R3-7 are accepted/no-code; R3-8 is the
  leader's fixture edit. None of those is a finding here.
- Method: path enumeration over the two changed use cases, their callees (`digest_items`, `new_problems`,
  `addressed_to_operations`, `unacked`, `_validating_owner`, `_item_settled`, `JsonlRecordRepository.append`)
  and the new tests. One probe in `/tmp/s920-r4-probe`, removed. Nothing edited, nothing committed.

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 1 |
| low | 1 |

Blocking: M1. Verdict: **FAIL**.

---

## M1 — A refused Delivery Manager item still consumes its problem, so a dependency-change report is lost for good

- Location: `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:179-194` (the new
  `wrote` loop), `:184`, `:197-217` (`_consume`)
- Quoted:
  ```python
              for item in items:
                  written = self._write_item(item)
                  if written is None:
                      # One refused inbox must not hold the other items or the digest: the next pass retries.
                      continue
                  wrote = True
  ```
  ```python
          self._records.append(HEALTH, digest)
          if new:
              self._consume(new)
  ```
- Corner: the DM item write is refused (`_write_item` returns `None`) while an OD item in the same pass
  succeeds, so `wrote` is true, the digest lands, and `_consume(new)` runs over **every** new problem — not
  only the ones whose item was written. `_consume` then removes the `plan:depends-on:` key from
  `registry/health.json`, so the `dependency-changed` problem no longer exists on the next pass. That problem
  rode the refused DM item, so the Delivery Manager never got an item or a wake for it.
- Measured with the shipped `_case` fakes (probe, `/tmp/s920-r4-probe/test_probe.py`): a DM-owned
  `obligation-overdue` problem plus `plan:depends-on:9-1:abc`, DM read and append both broken:
  ```text
  HEALTH AFTER: ['runner:obligation:run:1-2:validating:rec-1']
  APPENDED: [('agents/operations-director/inbox.jsonl', 'inbox.item'), ('health.jsonl', 'health.digest')]
  WOKEN: [WakeAgentCommand(agent_id='operations-director', item='health', message=None)]
  ```
  The dependency key is gone from the store and no DM item exists. Before this patch the same pass returned at
  `:181-182` without writing the digest and without `_consume`, so the next pass retried it.
- Consequence: `_consume`'s own docstring says it removes "the dependency key this digest **wrote an item
  for**"; here no item was written. FR-27 and `designs/01-project-structure/modules.md:127` ("on a problem
  `WakeAgentCommand` to the DM") are silently unmet: the DM neither wakes nor ever reads it. The new comment
  "the next pass retries" is false for this problem kind. Only `dependency-changed` is lost; an
  `obligation-overdue` problem is re-raised each loop by `_maintain_health`, and the recomputed rows return.
- Suggested fix: consume only what was delivered, or skip the consume when any item was refused (a duplicate
  report is the tolerated failure mode per the docstring):
  ```python
  delivered_subjects = {problem.subject for item in ... if written for item}
  self._consume(tuple(problem for problem in new if problem.subject in delivered_subjects))
  ```
- No test covers a digest that mixes a dependency problem with a DM-owned obligation problem on the DM-fault
  path; the R3-1 test has one DM-owned problem, so its item list is OD-only and `_consume` is a no-op.

## L1 — A whitespace-only item summary leaves a stray separator in the ring

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:265-271`;
  `runtime/celestia/shared/domain/rules/obligations.py:183`
- Quoted:
  ```python
          text = row.summary or self._settles(row)
          return summary(f"{head}{text[: max(SUMMARY_LIMIT - len(head) - len(tail), 0)]}{tail}")
  ```
- Corner: `row.summary` is `"   "`, which is truthy and schema-valid (`P_INBOX_ITEM.schema.json` `summary`
  has `minLength: 1`, no whitespace rule). `post_inbox_item_request.py:20` writes the caller's summary
  verbatim. The ring then reads `Overdue for Domain Keeper: ; decide the next step`.
- Consequence: cosmetic only; owner and ask still read. `text.strip()` would fall through to `_settles`.

---

## Corners checked with no finding

| Corner | Why it is handled |
| --- | --- |
| DM fault with a DM-owned problem | test asserts one OD item, no DM item, the digest and the OD wake; probe agrees. |
| OD fault with a healthy DM | `test_should_write_the_dm_item_when_the_operations_director_inbox_is_unreadable`; `to_operations` empty, no OD item. |
| both inboxes unreadable | probe 2: `held=None`, OD items built, both appends fail, `items and not wrote` returns before the digest; both health keys stay and the next pass retries. |
| a DM-owned problem with no DM item and the OD item undeliverable | `delivered` is empty, so `items` is the OD item alone; its refusal makes `wrote` false and nothing is written or consumed. |
| a notice row whose `summary` is empty | `row.summary or self._settles(row)` → `read and ack the notice` (`item_kind` from `obligations.py:184`). |
| a validating row that flips owner between read and act | `open_obligations` snapshots the row per loop; `_settles` reads that row's `owner`, and the next loop rebuilds both owner and key from the same state. |
| a validating row with no holdout result | validator phrase tested; DM phrase tested once a result exists and the validator is idle. |
| a ring at the 200-char cap | `head` + cut text + `tail` is exactly `SUMMARY_LIMIT`; `summary()` can only shorten; the R2-8 200-`x` test stays green. |
| an owner name long enough to exhaust the budget | `max(…, 0)` drops only the summary text; term-set names are short and have no schema cap. |
| a replay where the fake dedupes / does not dedupe | `FakeRecords` (dedupes) keeps `test_should_write_nothing_twice_when_the_loop_replays` green; `OverlappingRecords` (no dedupe) is the R3-5 barrier test. |
| `_write_overdue` with the record already in the store | `find_by_request_id` reads the in-memory index, filled from the live file and archives on first use; loop 2 of the new test returns before the append. |
| two DM-owned problems in one digest | one OD item per distinct subject (`dict.fromkeys`); `woken` can list `operations-director` twice, but that shape predates the patch and the timer ignores the response. |
| an OD item written but the DM item failing | digest lands, OD wake sent, no DM append — the M1 path; the delivery itself is correct. |
| a fault that clears on the next pass (DM) | pass 1 writes the OD item and digest 1; pass 2's `_held` finds digest 1 through that item, so the problem is not new and no second item appears (OD case has a test). |
| R3-5 mutant | with the `find_by_request_id` guard removed, loop 2 appends a second marker because `done` is empty on the held view and both loops compute attempt 1 — red, as the builder reports. |
| R3-2 / R3-3 / R3-4 exact text | both validating owners, building, item, notice and both ring forms assert the literal strings from the triage. |

## Out of scope, not counted

The r3 edge-case M1 (a run-row ring names no Story; `designs/09-story-pipeline/obligations.md` "The sweep"
step 1 says the item "names the row") was not in any triage row — R3-2 cites "EC M1" but prescribes the
validating phrase. The new R3-4 tests lock the Story-less text for run rows. Not re-filed here; the next Story
that touches the ring should add the `story_id`.

## Verification

- `pytest` on `test_sweep_obligations_usecase.py`, `test_run_health_digest_usecase.py`,
  `test_obligations.py`: `103 passed in 19.28s`.
- Probe: `/tmp/s920-r4-probe/test_probe.py`, 2 passed, then removed. Case 1 is M1; case 2 is the both-inboxes
  corner.
- Not run: the four gates, the design renders, the UAT. The builder's and verifier's reports hold those.

## Verdict

**FAIL.** R3-2, R3-3, R3-4 and R3-5 are fixed and tested. R3-1 routes correctly, but the new shared-failure
loop consumes a dependency-change problem whose DM item was refused, so the report is dropped instead of
retried. One medium, one low.
