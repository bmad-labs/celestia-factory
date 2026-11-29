# Review — Blind Hunter — Story 8.2, round 3 (closing)

**Lens:** `blind-hunter`. Judge the diff as the instruction an Agent follows at run time.
**Target:** `git diff 81a3a61..a1d7d24`; last fix batch `git diff c4e3c2f..a1d7d24` read in detail.
**Head:** `a1d7d24` — `fix(po): read the answer against the question before the plan opens`.
**Rounds read:** `review-blind-hunter-8-2-r1.md`, `triage-8-2-r1.md`, `triage-8-2-r2.md`,
`report-build-8-2-r3.md`, `spec-8-2-po-asks-before-the-plan-pr.md`.
**Environment:** `current-situation-epic-8.md`. Host macOS, repo working tree. VM not started.

**Verified by me:** `pytest` on `test_po_skill_plan_approval.py` and `test_delivery_manager_skill_plan.py`
→ `29 passed in 0.05s`. Read `decision.py:60-72`, `execute_request_usecase.py:719-760`, `:1822-1834`,
`:1847-1866`, `plan_change.py:30-53`, `record_decision_usecase.py:52-100`, `open_pr_usecase.py:64-73`,
`agent_command_catalog.py:135-180`, `:727-787`, `:1193-1230`, `:1298-1328`, `delivery-manager.json`,
`session_environment.py:49-51`, AD-16 `:456-470`, `epics.md:2065-2085`.

## Counts

| Severity | Count |
| --- | --- |
| High | 2 |
| Medium | 4 |
| Low | 3 |

## Findings

### High

- **H1** `skills/factory-po/SKILL.md:19-22` — "When the note records a split question, run
  `celestia records tail --record decision --n 5`: if no record covers that unit at the head the note
  names, ask the question again" — the branch cannot fire, because the note it tests may never exist and
  the head it tests has no value: the waiting step (`:419-420`) says "Repeat the question in your Handover
  Note" with no command and no scope, `:33-34` writes `--scope checkpoint` only "when the runner asks",
  the note schema has no head field (`agent_command_catalog.py:141-172`), and at that moment the PO has
  opened no Plan PR and pushed nothing (`:417`). Fix: `:419-420` → "Before you stop, run
  `celestia handover write --scope checkpoint` with the question and the unit"; `:21-22` → "when no
  record with `subject: split` or `new-epic` names that unit, ask the question again in your pane", with
  the head clause only when the note names one. The D2 test pins the unusable sentence
  (`test_po_skill_plan_approval.py:158`).
- **H2** `skills/factory-po/SKILL.md:421-424`, `:431-436`, `:457` — "Plan only the units the User agreed
  to … the Plan PR", "One record, at that head, with one `request_id`", "Write no second record at a head
  one already covers" — a User answer that agrees to two units has no defined mapping to the gate: the
  merge takes one `work_unit` (`execute_request_usecase.py:719-722`), `approves_plan` matches it exactly
  (`decision.py:60-72`), `_approve` stamps one `approved_by:` and `done_diff_only` allows that one unit
  (`:745`, `:753`, `shared-domain.md:57`), and a second merge of the same PR returns "already merged"
  (`:722-726`). So the second agreed unit never holds `approved_by:` and its Stories answer `CF413` at
  `claimed` (`error-codes.md:41`), with no instruction here; `:476` already says "one Plan PR". Fix: "One
  Plan PR per work unit: when the User agreed to more than one unit, open one Plan PR for each, and record
  that unit's answer at that PR's head with its own `request_id`."

### Medium

- **M1** `skills/factory-po/SKILL.md:387-389` vs `:426-428` and `:455-456` — "The PR body is the
  read-back … the record's `user_words` must match it" stays true only for a new PR: `celestia pr open`
  returns an existing PR unchanged (`open_pr_usecase.py:70-73`), step 3 then puts the new read-back in a
  comment, and the `user-reply` correction path posts no read-back at all. No reader on the merge path
  reads the body — the DM uses the record and `gh pr view --json headRefOid`
  (`factory-delivery-manager/SKILL.md:313-322`) — so the comment reaches the User only and the "must
  match" duty is unchecked. Fix: `:387-389` → "The body is the read-back the PR opens with; after an
  update the comment step 3 posts is the read-back, and the record's `user_words` must match the latest
  one"; add the same read-back comment to the `user-reply` path.
- **M2** `skills/factory-delivery-manager/SKILL.md:326-328` — "`CF101`: the `sha` you sent is not the PR's
  current head, because a commit moved it. Read the head again … and ask at that head" — `CF101` is also
  `_check_plan_pr`'s answer for a PR that is not open, a base that is not `staging`, or a head that is not
  `plan/<slug>` (`execute_request_usecase.py:1822-1834`), and that check runs before `_check_pr`
  (`:729-730`). The DM re-reads the head and asks again for the same refusal, forever. Fix: "`CF101` also
  answers a closed PR, a base other than `staging`, or a head that is not `plan/<slug>`; the message
  names it — fix the PR shape instead of re-reading the head."
- **M3** `skills/factory-po/SKILL.md:429` — "Read the head of the branch you pushed: `git rev-parse HEAD`
  in your worktree" — that reads the local head, and `_check_pr` compares the PR's head to the request's
  `sha` (`execute_request_usecase.py:1848-1855`). One commit the push did not carry writes a Decision
  Record at a sha no PR holds: the DM gets `CF101` from `_check_pr` and then `CF401` from `_approval`,
  two rounds for one stale read. Fix: "read the PR's head with `gh pr view <n> --json headRefOid`, the
  DM's read, and pass that."
- **M4** `skills/factory-po/SKILL.md:21` — "run `celestia records tail --record decision --n 5`" — the
  decision log also holds every `silver-pr` record (`decision.py:23`, `:75-93`), so the split
  record can sit outside the last five and Boot asks again an answered question. Fix: "search it:
  `celestia records search --record decision --query <unit>`" (`agent_command_catalog.py:1298-1322`).

### Low

- **L1** `skills/factory-po/SKILL.md:437-439` — "When `celestia decision record` refuses, read the answer
  first … fix it, read the head again, and call again with the same `request_id`" — "the answer" is the
  User's answer everywhere else (`:417`, `:422`, `:434`), and reading the head again can give a new head,
  which `:429-431` says needs a new `request_id`. Fix: "read the refusal message; keep that head and that
  `request_id` and call again; a moved head is a new record with a new one."
- **L2** `skills/factory-po/SKILL.md:433-434` — "`where` (your session id and the turn …, or the GitHub
  link)" — no session id is in the PO's environment (`session_environment.py:49-51` sets
  `FACTORY_AGENT_ID`, `FACTORY_ROLE`, `FACTORY_HOME`), and a pane answer has no GitHub link. Fix: "your
  agent id and the turn in your pane", or name where the session id is read.
- **L3** `skills/factory-po/SKILL.md:450-452` — "a merge at the old head refuses `CF101`, because the PR
  is not there" — the PR is there, at another head. Fix: "because the PR is no longer at that head".

## The five questions

1. **Contradiction in rounds 2-3, or with a surviving sentence?** Yes: H1 (a Boot test on a note the
   skill never writes and a head that does not exist), H2 (one record vs one `approved_by:` per merge),
   M1 (`:387` body/record match vs step 3's comment), L1 (`:429` id names the head vs `:437` keep the old
   id), and `:457` "no second record at a head one already covers" vs the per-unit record a multi-unit
   answer needs.
2. **The new read-back comment — does it reach the DM, or does the DM read the old body?** The DM reads
   neither: it asks at the head and the runner reads the record (`execute_request_usecase.py:1848-1866`).
   So a stale body cannot block a merge, and the comment reaches the User only. What is false is
   `:387-389`, which still calls the body the read-back and makes `user_words` match it (M1).
3. **Unit-by-unit answer — is the record ambiguous when the User agrees to some units?** Yes (H2). "Plan
   only the units the User agreed to" plus one Plan PR and one record leaves the `work_unit` of the record
   and of the DM's merge undefined, and the gate approves one unit per PR merge.
4. **Is the Boot re-ask reachable, and in which order?** The order is right: Boot step 1 reads the
   Handover Note "first, before anything else" and the re-ask is that same step's first branch. The
   content is not: no note carries the question and no head exists yet (H1). Bound: `--n 5` skips the
   record (M4).
5. **Any sentence that still says the User answers on the PR?** No. `:455` is the correction channel D21
   gives a Plan PR, and `:546` ("on the issue or typed in your tab") is the general answer rule. Clean on
   this question.

## Smell check on this diff

- **Duplicated Code** — two read-back rules (`:387-389`, `:426-428`) and two retry rules (`:429-431`,
  `:437-439`) now disagree (M1, L1).
- **Divergent Change** — the approval section states two approval shapes: one record per head (`:435`,
  `:457`) and one record per unit (the gate's), with no rule to choose (H2).
- No Dead Code, no Speculative Generality. No production Python changed.

## Verification and limits

- Verified: the two skill test files pass (29 tests); every cited line and every cited code path read.
- Not verified: full suite, ruff, node, UAT, any VM state. `H2` and `M2` were reasoned from the cited
  code, not exercised in a live court.
- Nothing left running: no VM start, no background process.
