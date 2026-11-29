# Review — Blind Hunter — Story 8.2, round 4 (closing)

**Lens:** `blind-hunter`. Judge the diff as the instruction an Agent follows at run time.
**Target:** `git diff a1d7d24..201d8e7`; context `git diff 81a3a61..201d8e7`.
**Head:** `201d8e7` — `fix(po): one unit, one plan PR, one record`.
**Read:** `review-blind-hunter-8-2-r1.md`, `-r3.md`, `triage-8-2-r1.md`, `-r2.md`, `-r3.md`,
`report-build-8-2-r4.md`, `spec-8-2-po-asks-before-the-plan-pr.md`.
**Environment:** `current-situation-epic-8.md`. Host macOS, repo working tree. VM not started.

**Verified by me:** the three skill test files → `36 passed in 0.05s`. Read `record_catalog.py:59-64`,
`agent_command_catalog.py:135-180`, `:1265-1296`, `write_handover_request.py:19-28`,
`write_handover_usecase.py:29-42`, `compaction.py:15-100`, `note_checkpoint_due_usecase.py:11-28`,
`compact_session_usecase.py:143-240`, `:325-331`, `decision.py:19-72`, `plan_change.py:30-70`,
`execute_request_usecase.py:704-866`, `record_decision_usecase.py:45-115`, `handover.written.md:11-26`,
`compaction.md:15-52`. Ran the order test's index logic against three mutants (below).

## Counts

| Severity | Count |
| --- | --- |
| High | 2 |
| Medium | 4 |
| Low | 3 |

## Findings

### High

- **H1** `skills/factory-po/SKILL.md:426-429` — "With a partial yes, plan the unit the User agreed to,
  open its Plan PR, then restate the question for the rest in your pane" puts the next question before
  steps 4-7, so the agreed unit never gets its record: the branch ends at "restate … and wait", step 4
  (`:438-443`, `celestia decision record`) and step 6 (the merge request) run for the *next* unit only,
  and that unit's merge then answers `CF401` because no record covers it
  (`decision.py:60-72`). Fix: "With a partial yes, plan the unit the User agreed to and take it through
  steps 3 to 7; then restate the question for the rest in your pane."

- **H2** `skills/factory-po/SKILL.md:421-423` and `:35` — "run `celestia handover write --scope
  checkpoint` with its `text` naming the work unit and the question" writes the D23 *state checkpoint*,
  which is not a mailbox: `compaction.latest_checkpoint` (`compaction.py:81-95`) adopts the newest
  `scope: checkpoint` note as the session's state, `_normal` then sets `checkpoint_due = … and
  checkpoint is None` and goes straight to `_send_compact` at the idle or context trigger
  (`compact_session_usecase.py:153-178`), so the waiting PO is compacted on a note that holds one
  question and no state (`compaction.md:31-52`: "The full state is in checkpoint <record id>"). `:35`
  also still says `--scope checkpoint` is written "when the runner asks", which this step contradicts.
  Fix: write the full FR-35 state in that note with the open question inside it, and change `:35` to
  "`--scope checkpoint` when the runner asks, and before you wait on the User's answer".

### Medium

- **M1** `skills/factory-po/SKILL.md:421-422` — the command names `--scope checkpoint` and `text` but not
  `request_id`, which the schema requires (`agent_command_catalog.py:167`: `'required': ['request_id',
  'scope', 'text']`), so the call as written answers `CF101`; the same defect triage F4 fixed for
  `celestia comment`. Fix: add "with a new `request_id`".

- **M2** `skills/factory-po/SKILL.md:30-32` — "look for one `decision.recorded` that names that work
  unit, at any head" makes the unit the only key, so an earlier answer about that unit suppresses the
  re-ask for the open question: the record stores `question` (`decision.py:32-47`) and a second question
  for the same unit is a normal step (`:454-455`, `:459-460` "ask the User again when the new commit
  holds more than the User read"). Fix: "look for one `decision.recorded` with subject `split` or
  `new-epic` that names that work unit and whose `question` is the question the note holds".

- **M3** `skills/factory-po/SKILL.md:425` vs `:457-460` — "One work unit, one Plan PR, one record"
  contradicts the same section's "a merge at the new head refuses `CF401` … record the answer again at
  it", because a moved head needs a second record for the same unit (`approves_plan` matches `sha`,
  `decision.py:66-72`). Fix: "One work unit, one Plan PR, and one record at the head that PR covers".

- **M4** `skills/factory-po/SKILL.md:520-522` — "open one Plan PR for the Stories the change affects"
  after a `main` → `staging` notice can span units, and `_story_refusal` refuses such a PR with `CF401`
  even on the verdict path (`plan_change.py:56-70`, `execute_request_usecase.py:734-740`), so the sync
  PR cannot merge. Fix: "open one Plan PR per work unit whose affected Stories it changes".

### Low

- **L1** `skills/factory-po/SKILL.md:30` — "`celestia records tail --record decisions --n 20`" fixes a
  window of 20 on a log that holds one record per unit decision and one per Silver approval
  (`decision.py:13-23`); the call accepts up to 200 (`agent_command_catalog.py:1286`) and an older
  record then reads as unanswered. Fix: `--n 200`, or `celestia records search --record decisions
  --query <unit>`.

- **L2** `skills/factory-po/SKILL.md:426-427` — "plan the unit the User agreed to" is singular, but a
  partial yes can agree to two of three units, and the sentence then names no unit. Fix: "plan each unit
  the answer named".

- **L3** `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:76` — `opened =
  approval.index("open its Plan PR")` lands on step 2 (`:427`), not step 3 (`:430`), contrary to
  `report-build-8-2-r4.md`; a mutant that moves step 3's open after step 4 still passes (ran it: PASS).
  Fix: anchor on "then open its Plan PR as".

## The five questions

1. **Unit-per-PR: does the question still name every unit, and does a partial yes leave a coherent
   state?** The question does (`:418-419`). The partial yes does not: H1, because the branch restates the
   question before steps 4-7 and the agreed unit's record never happens. L2 is the agree-to-two gap.
2. **Boot step 7: is the call the code answers, and is the unit the only key it needs?** The call is
   right: `decisions` is the catalog name (`record_catalog.py:59-64`), the root is `factory` so no
   `agent_id` is needed, and `n` takes 1..200 (`agent_command_catalog.py:1286`). The key is wrong: M2,
   because the record also holds the question and the unit alone reads an older answer as this one.
3. **Handover Note in step 1: does `celestia handover write --scope checkpoint` accept naming a
   question?** The schema accepts any `text` (`agent_command_catalog.py:162-166`), but `request_id` is
   missing (M1) and the scope is the state note the runner compacts on (H2), so the call both fails as
   written and stores the wrong thing when fixed only for `request_id`.
4. **Does any surviving sentence contradict "one unit, one PR, one record"?** Yes: M3 (the moved head
   needs a second record for the same unit) and M4 (the sync PR can span units).
5. **Does the order test now fail if "read the answer" moves after the push?** Yes. Ran three mutants on
   the real section text: whole step 2 after step 3 → FAIL; only the read sentence after step 3's open →
   FAIL; read sentence after the push with step 2's open kept → FAIL. F7 is closed. L3 is the residue.

## Smell check on this diff

- **Duplicated Code** — the PR-opening order is stated twice (step 2 `:426-427`, step 3 `:430`), and the
  two copies now disagree on what happens next (H1).
- **Divergent Change** — `--scope checkpoint` carries two meanings in one skill: the D23 state note
  (`:35`) and the waiting note (`:421`) (H2).
- No Dead Code, no Speculative Generality. No production Python changed.

## Verification and limits

- Verified: the three skill test files pass (36 tests); the order test's mutants were evaluated on the
  real section text with a throw-away script outside the repo; every cited line and code path read.
- Not verified: full suite, ruff, node, UAT, any VM state. H1, H2 and M4 are reasoned from the cited
  code, not exercised in a live court.
- Nothing left running: no VM start, no background process. Probe scripts removed.
