# Blind Hunter review — Story 9.20, round 3

Diff `fa2b561f...7eba9369` on `feat/epic-9-reliability`, read at `7eba9369`. Files read with `git show`/`read`
at that commit, plus a probe of the DM-fault path and the row text in memory (removed). Nothing edited, nothing
committed. Round-1 and round-2 findings repeated only where the fix is wrong or incomplete. The six
pre-existing `validate_json` failures are not re-reported.

Diff size 135,940 bytes = 135.9 kB. Finding floor N = min(floor(sqrt(135.9) + 1), 10) = **10**. Found 7 that
survive the "fix is wrong or incomplete" filter; the rest of the floor is old accepted/deferred rows.

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 2 |
| low | 5 |

Blocking: M1, M2. Verdict: **FAIL**.

---

## M1 — A Delivery Manager inbox read fault now also suppresses the Operations Director route

`runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:391-395` and `:176-178`

```python
                if agent_id == DELIVERY_MANAGER:
                    ...
                    return None, False
```
```python
            to_operations = (
                addressed_to_operations(obligation_records) if operations_reachable else frozenset()
            )
```

R2-7 asked for the flag on the **Operations Director** fault only. The DM branch returns `False` too, so a DM
inbox fault sends every obligation problem to the DM item and routes none to the OD. The docstring one line
above says the opposite: "A DM fault keeps the old 'all held' answer" — only `held`, not the routing.

Measured with the shipped fakes (`WindowRecords.errors={inbox_log("delivery-manager"): OSError(...)}`, a new
DM-owned `obligation-overdue` problem, empty previous digest):

```text
DM items: ['Health digest found obligation-overdue run:1-2:validating:rec-1; stale-claim 4-11']
OD items: []
```

At `fa2b561f` the same pass computed `to_operations` from the obligations, so the OD item was built: the fake's
DM append succeeds, and in the real store the all-operations pass (no DM item) wrote the OD item without touching
the DM inbox. Two consequences now:

1. `AC 2`'s routing ("when the DM owns the obligation, the item goes to the Operations Director instead") is
   lost on this path. The OD route exists exactly for a DM that cannot act; a corrupt DM inbox is that case.
2. In the real store `append` calls `_index` → `_read_all`, so the DM item write fails too and `_write` returns
   at `:181-182` without the digest. Pre-fix, a pass whose new problems were **all** DM-owned wrote the OD item
   without touching the DM inbox and made progress; post-fix it is stuck until the DM file is repaired.

Fix: return `(None, True)` on the DM branch, or keep two flags (`held_unknown`, `operations_reachable`).

## M2 — The validating row's question names the wrong owner's action

`sweep_obligations_usecase.py:50`, `:262-263`; `obligations.py:294-333`

```python
    "validating": "record the holdout result and move the run on",
```
```python
    def _settles(self, row: Obligation) -> str:
        return SETTLES.get(_row_state(row.key), "record an outcome")
```

`_row_state` reads the **key segment** only. The validating key is one key for two owners: the App Validator
before the results are in, the Delivery Manager after (`_validating_owner`). Rendered by the shipped code
(probe, names from the registry):

```text
validating delivery-manager | todo-cli.1 has waited 30 min for Domain Keeper to record the holdout result and
                              move the run on. How should the Factory go on?
validating lab-1-validator | todo-cli.1 has waited 30 min for Albedo to record the holdout result and move the
                              run on. How should the Factory go on?
```

For the DM phase the holdout result is already in (that is why the DM owns the row), so half the instruction is
stale and one half is the Validator's job. For the Validator phase "move the run on" is the DM's job. This is
the FR-17 `question` the User reads in the GitHub issue and the R10 case itself. R2-3's fix is plain English but
incomplete: it derives one verb from the state, while this row has two owners and `settled_by` already lists the
three settling records (`obligations.py:49`). Only the building and item rows are tested
(`test_sweep_obligations_usecase.py:784-846`), so a wrong phrase ships unobserved.

Fix: make the phrase owner-aware (e.g. "move the run on" for the DM, "record the holdout result" for the
Validator), and add the validating-row question test.

## L1 — A notice item's question asks for an outcome, but the row settles on its ack

`sweep_obligations_usecase.py:48`; `obligations.py:202-203`

```python
    "item": "record an outcome for the item",
```
```python
    if item.fields.get("item") in (NOTICE, HEALTH_ITEM):
        return True
```

R2-2 now opens rows for runner notices (`runner:help-escalation:`, board, restart, stop). Their settlement is
the ack alone, but the escalation question and the health detail use `SETTLES["item"]` and tell the owner to
"record an outcome for the item". The owner can still act, so this is text only, but it is the wrong instruction
for every notice row R2-2 added.

## L2 — The ring text's second sentence starts lowercase for a row with no summary

`sweep_obligations_usecase.py:260`

```python
        return summary(f"Overdue for {owner}: decide the next step. {row.summary or self._settles(row)}")
```

`_settles` returns a lower-case verb phrase, so a run row or a note-less item row reads
"Overdue for Domain Keeper: decide the next step. record an outcome for the item". The triage's prescribed form
used a semicolon (`Overdue for <owner>: <summary or ref>; decide the next step`). Cosmetic, but this is the text
R2-8 changed.

## L3 — `SETTLES` duplicates `SETTLED_BY`, and the two have already drifted

`sweep_obligations_usecase.py:47-55` vs `obligations.py:45-53`

Two tables now encode the same knowledge in different words, and `_row_state` re-parses the run key that
`obligations.py` built (`f"run:{named}:{state}:{newest.id}"`). M2 is the drift: `SETTLED_BY["validating"]` names
"a holdout.result", "a run.state-changed move" and "an Escalation"; `SETTLES["validating"]` collapses them into
one phrase that fits neither owner. `settled_by` is now written only and read by tests; R2-3 prescribed keeping
it "for the ledger", so this is a note, not a separate defect. One table with an owner input would avoid the
next drift.

## L4 — The OD-fault pass resumes only after the DM acks

`run_health_digest_usecase.py:376-408`; `test_run_health_digest_usecase.py:1495-1513`

On an OD fault the DM item carries the obligation problem and references the digest, so `_held` treats the
digest as held until that DM item is acked. The test makes "the next good pass writes one" true by appending the
DM ack; with a stalled DM (the case the OD route exists for) the OD gets nothing after the fault until the
Escalation. The triage chose the DM item, so this is recorded as a limit, not re-filed.

## L5 — The replay test no longer exercises the second loop

`test_sweep_obligations_usecase.py:406-436`

The test now seeds the first loop's item and runs one pass. It kills the item-guard mutant (`append_calls` on the
inbox) and pins one wake, which is R2-11's point. It no longer asserts "the appended count on both loops", so
removing only the `_write_overdue` guard at `sweep:147` stays green. The r2 verification review judged that
guard redundant with the store's request-id check, so this is a test-shape note, not a false pass.

---

## Checked and found sound

| Fix | Evidence |
| --- | --- |
| R2-1 pushed HEAD | `push_own_branch_usecase.py:56` reads `HEAD`, the refspec `git_cli_api.py:198` sends; `test_push_own_branch_usecase.py:336-352` asserts `other`, the value the fake's `push` writes to the remote. |
| R2-2 reminder predicate | `obligations.py:189-191` keeps only `OBLIGATION_KEY` and `runner:health-item:`; both ring and digest ids carry one of them (`sweep:133`, `health_digest.py:425`, `:452`), so R1-1's cascade does not return. `test_should_open_a_row_for_a_runner_help_escalation_notice` opens one row; the reminder test stays green. |
| R2-4 result/no-state | `obligations.py:406-427`: missing log and no move open no row with one warning each; a result at the sha is checked before the state gate. Both tests present. |
| R2-5 naive time | `_moment` coerces to UTC with the why comment (`:571`); `StrictClock` now subtracts, so the reverted coercion raises in `AwakeDuration.between` and the test goes red. |
| R2-6 request key | `health_digest.py:457-470` hashes key+suffix to 32 hex and asserts the limit; `request_key` is the one writer for ring, overdue, escalation and OD item ids. |
| R2-8 long summary | Owner and action come first (`sweep:258-260`); a 200-char summary keeps both, asserted. |
| R2-9 dead `ref` | Field and assignment gone; no reader remains. |
| R2-10 name map | One registry read in `execute` (`:98-103`), passed to every action and `_maintain_health`; `calls == 1` asserted. |
| R2-12 claimed deadline | `claimed[0].fields["deadline"] == "2026-12-06T02:51:00Z"` (the loop-1 `clock.now()`), and the escalation record reuses it. |
| R2-13 retry id | `commands[0].request_id == commands[1].request_id` asserted. |
| R2-3 building/item grammar | Both exact questions match the shipped text; only the validating row is wrong (M2). |

No r1 defect is reopened: R1-1 still guarded, R1-2's limit holds, R1-5's reversal is corrected to the pushed
HEAD, R1-10 keeps the display names, R1-15's gate stays, R1-17 (OD fault writes the DM item) still holds, and
R1-22 still names the item summary.

## Verification

- `pytest` on the five touched files: `163 passed` (95 rules/git + 68 clocks).
- Probes: the DM-fault case above, and the row-text render for validating/building/claimed/reviewing. Both read
  the shipped modules; no repo file was changed and the probe scripts were removed.
- Not run: the four gates and the UAT. The builder's report holds the gate counts; the UAT is the verifier's.
