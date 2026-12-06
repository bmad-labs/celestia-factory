# Story 9.20 round 1: leader triage

Base: `c92b45d7`. Reports:
- `review-blind-hunter-r1-s9-20.md`
- `review-edge-cases-r1-s9-20.md`
- `review-verification-gap-r1-s9-20.md`
- `report-verify-9-20.md`

Every non-doc fix needs a test that fails first, or a mutant that the new test kills. Re-run the four gates
and the design renders after the fixes. The design wording row R1-16 is a detail clarification of the
approved proposal A1 (boundary: the `writer` field of the `branch.pushed` catalog entry); re-render, do not
hand-edit.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R1-1 | BH H1, EC H1 | A sweep ring notice or a digest health item opens its own `item:` row, so an unacked ring breeds rings, health problems and Escalations without bound (`obligations.py:144-156`, `:169-170`). | Skip an `inbox.item` whose `request_id` starts with the obligation prefix or the digest health-item prefix, or whose `agent` is the runner and whose `item` is `notice`/`health`. Leave its unacked re-wake to `RewakeInboxesUseCase`. Test: three loops, one constant time per loop, no ack → exactly `rering_cap` ring items, one health record, one Escalation. |
| R1-2 | BH H2 | The OD health item's request id reaches 129 chars for `run:todo-cli.1:validating:<uuid>` and fails the 128 limit with `CF101`, aborting every digest and flooding the DM (`health_digest.py:450`). | One deterministic `request_key(key, suffix)` helper: the record's `obligation` field keeps the full key; when the id would exceed 128, use `sha256(key)[:16]`. Apply to ring records, ring items, health items and Escalation command ids. Test: a 70-char Story id and the real `todo-cli.1` key both write the item and the digest that follows. |
| R1-3 | BH H3, EC M1 | The `escalation` marker is written before `OpenEscalationCommand`; a failed open is never retried (`sweep_obligations_usecase.py:109-110`). | Check `find_by_request_id(ESCALATION_LOG, request_key(key, "escalation"))` before the marker. Open the Escalation first; write the marker only on success. A retry reuses the same idempotent request id. Test: the bus raises once; the next loop opens the Escalation and writes one marker. |
| R1-4 | BH M1, EC M2 | An Escalation can open with zero rings and no health record, and its `attempt`/text claim rings that never happened (`obligations.py:85-93`; `sweep:149-152`). | Escalate only when `len(rings) >= rering_cap` and the health record exists, and `escalate_after_min` has passed. `attempt` = the number of real `rering` records. The context/recommendation names that number. Test: a stale row past `escalate_after_min` at first sight rings twice, raises health, then escalates, with attempts 1, 2, 2, 2. |
| R1-5 | BH M2 | The push record names `HEAD`, not the pushed branch (`push_own_branch_usecase.py:53`). | Read `self._git.ref_sha(worktree, f"refs/heads/{request.branch}")`. Test: `HEAD` on another ref; the record's `sha` is the branch head; no `GITHUB_UNAVAILABLE` after a successful push. |
| R1-6 | BH M3, EC M3 | A refused append after a successful push reports failure to the Agent and loses the building trigger. | Keep the push success authoritative: catch the append fault, log branch and SHA, return the presenter. The `CF104` message, when the store refuses, says the push succeeded and a new `request_id` is needed. Test: `append` raises; the caller still gets the success and one warning is logged. The missing health problem is R1-17 (deferred). |
| R1-7 | BH M4 | The replay test never reaches the idempotency guard because both loops share one clock (`test_sweep:370-385`). | Advance the clock one loop between the calls; assert one record and one item for the key. Add the mutant: remove `find_by_request_id`; the test goes red. |
| R1-8 | BH M5, VG 1 | `test_should_write_no_ring_after_a_late_outcome` appends the settling move before the first loop, so no row is ever open (`test_sweep:424-442`). | Seed one `rering` for the validating key, then append the settling `reviewing` move, then run two loops; assert the key's `obligation.overdue` count stays 1 and no health/escalation record exists. Rule twin: the row is open before the settle and gone after it. |
| R1-9 | BH M6, VG 7 | The config test builds `TimeoutSettings()` directly and never loads a document. | Call `load_config` on a document with no `[timeouts]` and on one with only `item_outcome_wait_min`; assert all nine values. |
| R1-10 | BH M7 | The Escalation, ring and health text name the owner by fixed id, not its display name (FR-17). | Resolve with `display_name_of(owner, sessions)` from the registry; fall back to the id. Test: a session named `Domain Keeper` appears in the question and the ring summary. |
| R1-11 | BH L1 | Outcome ownership uses `record.agent`, while the turn branch uses `agent_id or agent`. | One `owner_of(record)` helper used in both; `agent_id` wins. Test: a `turn.ended` with `agent: runner`, `agent_id: <owner>` settles the item. |
| R1-12 | BH L2 | A validating run with no `lab_id` produces owner `validator`, which is not an agent id. | Return no row and log once. Test: no row, no invalid owner. |
| R1-13 | BH L3, VG other | `Obligation.settled_by` is never set or read (AC 1 names "its settling records"). | Populate it with the settling record kinds of the row type and use it in `_settles`; test one row per kind. |
| R1-14 | BH L4 | A Story push with no state log is skipped with no log line. | Log one warning naming the Story. Covered by the R1-15 test. |
| R1-15 | EC M5, EC M6 | The building row has no state/time gate and no fallback owner: an old push opens an already-overdue row, and a push with no run log opens nothing. | Open the row only when the Story's newest state is `claimed` or `building`; deadline = `max(push.time, newest move time) + build_result_wait_min`. When the run log or `lab_id` is missing, use the push's `agent` as owner and log. Test: a push older than a `merged` move opens nothing; a push with no state log opens one row owned by the push agent with a warning. |
| R1-16 | BH L5 | The `branch.pushed` writer wording says the runner writes it, while the code sets `agent` to the caller. | Catalog source + re-render: "the caller's bound id, appended by the runner for its `celestia push`". Detail clarification of the approved A1. |
| R1-17 | EC M4 | One unreadable OD inbox makes `_held` return `None`, suppressing every DM item. | Treat only the DM inbox fault as "all held"; log and skip the OD inbox fault. Test: a broken OD inbox still writes and wakes the DM item. |
| R1-18 | EC L1 | An ack and its outcome in the same millisecond never settle the row. | Compare `>=`, or by record order within the same millisecond. Test: ack and outcome at the same `time` settle. |
| R1-19 | EC L2 | A naive record time makes `overdue_actions` raise outside the per-row guard and stops the whole sweep. | Skip a row whose `opened_at`/`deadline` is naive, or wrap the rule call with one warning. Test: one naive row, one good row; the good row is swept. |
| R1-20 | EC L3 | `DispatchPresenter(story_id, False)` is treated as a successful dispatch, clearing the refusal count. | Call `refused` when `not answer.dispatched`; `dispatched` only when true. Test both. |
| R1-21 | EC L4 | The 24-hour health TTL archives an open obligation problem and it returns with a new `since`. | `ArchiveStaleHealthUseCase` skips keys with the obligation prefix (the sweep owns their lifetime). Test: a 25-hour-old obligation problem is not archived. |
| R1-22 | EC L5 | A ring for an `item:` row says only "Overdue: an outcome". | Name the item's `summary`/`ref` from the opening item. Test: the ring text contains the item summary. |
| R1-23 | VG 2 | A shared Agent's push opens no building row has no test. | Add `test_should_open_no_building_row_when_a_shared_agent_pushes`. Mutant: fall back to the run's story id. |
| R1-24 | VG 3 | The digest routing test cannot see the DM side, so "instead" is unverified. | Two problems at once, one DM-owned and one not: the DM item names only the non-DM problem; the OD item names only the obligation; both `ref`s are the digest. Mutant: `delivered = list(problems)` goes red. |
| R1-25 | VG 4 | The AC 4 test cannot see the owner match. | Two owned rows and one foreign row; only the owned deadlines move and only they become actions. Mutant: drop `row.owner == agent`. |
| R1-26 | VG 5 | The claimed row's overdue `deadline` value is never asserted. | First record's `deadline` is `clock.now()`; after the cap and `escalate_after_min`, the escalation record reuses it. Mutant: unconditional `clock.now()` resets the clock and the escalation test goes red. |
| R1-27 | VG 6 | The restart-reset claimed test is absence-only. | Assert the positive twin first (count 3 → one ring), then the cleared case writes none. |
| R1-28 | VG 7 | `test_should_derive_the_same_keys_and_deadlines` passes with `()` twice. | `assert first` before the equality compare. |
| R1-29 | VG 8 | The OD `_held` branch has no test. | Seed an unacked OD item whose `ref` is the previous digest; the next digest writes no second OD item. |
| R1-30 | VG other | The R10 seed lacks the evidence path and the pass time source. | Add the source path and `tests/uat/run/2026-12-06-03/log.md:28` as comments. No behaviour change. |

## Not fixed, with the reason

- **A health problem for a lost `branch.pushed` append** (BH M3/EC M3's second half): a health check value
  is a new design contract. R1-6 fixes the lie and logs the fact. Deferred with blocker: a new
  `push-record-lost` health check needs a design change and the User's approval. Unblock: a correct-course
  after this Story. Record it in `deferred-work.md`.
- **A Story push before any run log opening no row** is fixed by R1-15 (fallback owner), not deferred.
- **The pre-existing 6 `validate_json` failures** (`obligation.overdue`/`turn.ended` examples validated
  against the payload schema) are not caused by 9.20; the verifier reproduced them at `42232b30`. Keep them
  as a pre-existing design-tooling finding; do not fix inside 9.20. Record with blocker "a design decision
  on payload vs full-record examples".

## After the fixes

- Re-run the four gates, the design renders and the two record checks. Paste counts.
- Re-run the two spot mutants (R1-2's long id, R1-4's attempt count) plus R1-23 and R1-24.
- Commit on the Story branch. The same verifier re-runs the gates; a new three-lens review follows because
  product code changed.
- The verifier patches TC-9.20-01 scenarios 3 and 4 in parallel; it owns that file.
