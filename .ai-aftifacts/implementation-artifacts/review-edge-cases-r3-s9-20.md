# Story 9.20 — Edge Cases Hunter review, round 3

- Reviewer: Edge Cases Hunter (fresh context, deepseek-v4.1-flash, effort high)
- Branch: `feat/epic-9-reliability`, read at `7eba9369`
- Fix diff: `fa2b561f...7eba9369` (product commit `7eba9369`); triage `triage-9-20-r2.md`
- Method: path enumeration over the diff, its callees (`digest_items`, `addressed_to_operations`,
  `_validating_owner`, `notice`, `read_build_result._head`, `WakeAgentHandler`) and the new tests. One probe
  in `/tmp/cf-probe-920-r3`, removed. Verdict: **FAIL** — one high finding.

## Findings

### HIGH

#### H1. A Delivery Manager inbox fault also drops the Operations Director routing, so a DM-owned obligation problem reaches only the stalled DM

- Location: `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:388-408` (the DM return is
  `:395`), `:176-178`
- Quoted:
  ```python
          operations_reachable = True
          for agent_id in (DELIVERY_MANAGER, OPERATIONS_DIRECTOR):
              try:
                  items.extend(unacked(self._records.records(inbox_log(agent_id))))
              except (FactoryError, OSError, KeyError, ValueError) as error:
                  if agent_id == DELIVERY_MANAGER:
                      ...
                      return None, False
  ```
  ```python
              to_operations = (
                  addressed_to_operations(obligation_records) if operations_reachable else frozenset()
              )
  ```
- Corner case: the DM inbox read fails on the digest pass that first names a **DM-owned** obligation
  problem (it is new, so it is in `new`). The DM fault returns `False`, so `to_operations` becomes empty and
  the item goes to the DM's own inbox, not the OD's. The old code (`fa2b561f:363-379`) returned only `None`
  and still computed `to_operations`, so the same pass wrote the OD item.
- Trace, from the probe (`review-edge-cases-r3`, probe 4):

  | pass | DM inbox | items to DM | items to OD |
  | --- | --- | --- | --- |
  | 1 | read fault | 1 | 0 |
  | 2 | read ok, DM item unacked | 1 | 0 |
  | 3 | read ok, DM item unacked | 1 | 0 |

  The pass-1 DM item names the obligation problem (`Health digest found obligation-overdue
  run:1-2:validating:rec-1; stale-claim 4-11`). On pass 2 `_held` finds that unacked item and names the
  digest as held, so the problem is not new again; it never reaches the OD while the DM does not ack.
- Consequence: AC 2 says the problem's item goes "to the Delivery Manager, **or to the Operations Director
  when the DM owns the obligation**". In this fault the OD — the Agent that exists for the case where the
  DM is the stalled owner — never sees the problem. The DM cannot acks its way out (it is the stalled
  owner), so the routing loss is permanent, not one pass. The fix's own docstring claims the opposite:
  `:382-384` "A DM fault keeps the old 'all held' answer" — the old answer also kept the OD routing.
- Suggested fix: keep the OD routing on a DM fault. `held = None` already means "every named problem is
  held", so the duplicate storm the fix targeted comes only from the OD fault:
  ```python
  return None, operations_reachable  # still True here: only the OD fault empties to_operations
  ```
  Add a test: DM inbox read fault on the pass a DM-owned problem is new; assert the OD item is written and
  no DM item for that subject; clear the fault and assert no second item.

### MEDIUM

#### M1. R2-8's new ring text names no Story for a run row, so the owner cannot tell which row it is

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:258-263`
- Quoted:
  ```python
      def _ring_summary(self, row: Obligation, names: Mapping[str, str]) -> str:
          owner = self._display_name(names, row.owner)
          return summary(f"Overdue for {owner}: decide the next step. {row.summary or self._settles(row)}")

      def _settles(self, row: Obligation) -> str:
          return SETTLES.get(_row_state(row.key), "record an outcome")
  ```
- Corner case: a run row (`claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`) has an
  empty `Obligation.summary`; `_settles` now returns a state verb phrase with no Story, and R2-9 deleted
  `Obligation.ref`. The ring's `ref` field is `row.opened_by`, a record UUID, and `notice()` writes no
  `story_id`, so nothing in the item names the row.
- Evidence, from the probe (`review-edge-cases-r3`, probe 3): a validating row for Story `4-11` rings the
  DM with
  ```
  Overdue for delivery-manager: decide the next step. record the holdout result and move the run on
  ref: 01a24939-546a-76a7-8299-9057865b81a1
  ```
  At `fa2b561f` the same ring read "…a holdout.result or a run.state-changed move … for 4-11; …".
- Consequence: the DM owns several run rows at once (a claimed row per Story, plus grading and parked), so
  several rings an hour say only "move the run on". `designs/09-story-pipeline/obligations.md` "The sweep"
  step 1 requires the ring to name the row. R2-8's test covers only an item row, so no test guards this.
  The new sentence also starts lowercase ("… decide the next step. get a build result …"), which R2-3's
  plain-English fix does not cover for this string.
- Suggested fix: put the row identity before the summary, and test a run row:
  ```python
  return summary(
      f"Overdue for {owner}: {row.story_id or row.key}; decide the next step. "
      f"{row.summary or self._settles(row)}"
  )
  ```
  Test: a `building` row ring names `4-11` and `get a build result`; the 200-char item-row test still names
  the owner and `decide the next step`.

### LOW

#### L1. The escalation question tells the DM to record a holdout result on a validating row the DM owns

- Location: `runtime/celestia/modules/clocks/usecases/sweep_obligations_usecase.py:51` (`SETTLES["validating"]`),
  `:165-168`
- Corner case: `_validating_owner` hands the row to the DM once the results are in and the validator is
  idle (`obligations.py:329-332`). The row keeps the `validating` state, so the question reads
  "…for Domain Keeper to record the holdout result and move the run on." The DM cannot write a
  `holdout.result`; its missing step is the run move.
- Consequence: a User-facing Escalation states the wrong missing action for that row. AC 2 requires the
  Escalation to name "what is missing".
- Suggested fix: key the verb phrase on `(state, owner)` or use "move the run on" when
  `row.owner == DELIVERY_MANAGER` and the state is `validating`; test the DM-owned validating row.

## Corners checked with no finding

| Corner | Why it is handled |
| --- | --- |
| a runner notice that must open a row (help escalation, stop, board, restart) | probe: `runner:help-escalation:`, `runner:notice:stop:`, `runner:notice:crash:`, `runner:board:` each open `item:<id>`; the two reminder prefixes open none. |
| a notice id that starts with `runner:obligation:` by coincidence | only `request_key` writes that prefix; each producer (`send_notice`, `notice`, digest, help ladder) uses a different prefix, so no real notice is skipped. |
| a push where HEAD is the branch ref | `ref_sha(worktree, "HEAD")` returns the pushed commit; the fake returns `other` for HEAD and `c9` for the branch, and the test asserts `other`. |
| a push after a rebase | the refspec sends HEAD, so the rebased HEAD is what GitHub receives and what the record names; a rejected push raises before any record. |
| a result at HEAD with a rotated state log | `records()` reads the archive segments then the live file, so a `run.build-result` in a rotated log is still found. |
| a state log with a result and no move | `_building_rows:411-413` logs one warning and opens no row; test covers it. |
| a missing state log | `:407-409` logs one warning and opens no row; test covers it. |
| a long story id with a 32-hex key | `request_key` returns `runner:obligation:<32hex>` (50 chars), stable, distinct per suffix; probe. |
| a long suffix | the same digest includes the suffix; the test's 200-char suffix is cut to 50 chars. |
| an OD inbox fault that persists two digests | probe 2: pass 1 one DM item, pass 2 no second item (held), pass 3 after ack one OD item. |
| a 200-char summary and the ring cap | owner and action come first, so the cut drops only summary text; test asserts both. |
| two rows owned by the DM at once | `digest_items` writes one DM item for the rest and one OD item per subject; `_held` dedupes by digest via a set of keys. |
| a registry fault during the name-map read | `execute:98-102` logs and returns; the pre-fix read was unguarded at the same point, so no regression. |
| a replay with one wake | the seeded ring item makes `_ring` skip the append (`append_calls == 0`) and the fake refuses a differing duplicate with `CF104`; one wake asserted. |
| a claimed row whose first deadline is the action time | test asserts the literal first deadline (`02:51:00Z`) and that every record reuses it; the `row.opened_at` mutant goes red. |
| a retry that reuses the id | `bus.commands[0].request_id == bus.commands[1].request_id`. |
| the TTL problem lifetime | deferred with a blocker in `deferred-work.md`, as R2-16 requires. |
| a result-before-gate reorder | for `reviewing`/`merged` states the result check `continue`s, and the state gate skips the same rows; no new row and no lost row. |
| the `Obligation.ref` deletion | no remaining reader or writer; ruff is clean and no test constructs the field. |

## Verification

- Ran the five touched test files: `163 passed in 0.34s` (`test_obligations.py`,
  `test_health_digest.py`, `test_sweep_obligations_usecase.py`, `test_run_health_digest_usecase.py`,
  `test_push_own_branch_usecase.py`).
- Probes in `/tmp/cf-probe-920-r3`, removed: reminder shapes, long key, OD fault over two digests, run-row
  ring text, DM fault over three passes. The DM-fault and ring-text probes are the evidence for H1 and M1.
- Not run: the four gates, the design renders, the UAT. The builder's and verifier's reports hold those.

## Verdict

**FAIL.** H1 breaks AC 2's OD routing in the fault case the routing exists for; M1 loses the row name from
every run-row ring and no test guards it. L1 is a wording defect in one Escalation.
