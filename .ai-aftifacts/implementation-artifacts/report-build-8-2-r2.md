# Build report — Story 8.2, round 1 fixes

**Branch**: `feat/8-2-po-asks-first`, base `81a3a61`  
**Round 1 fix commit**: `c4e3c2fee9461a473ca0b7a1ed8a96b54fb794e9` —
`fix(po): tell the Delivery Manager which code a moved head answers`  
**Previous head**: `6fcce09`  
**Triage**: `.ai-aftifacts/implementation-artifacts/triage-8-2-r1.md`, rows A1-A4, B1-B2, C1-C4.

The verifier's two uncommitted case edits (`TC-8.2-01` baseline-aware open-PR check, `TC-8.2-02` `--json
state`) are in this commit, unchanged.

## Cluster A — text that still puts the PR first

| id | What I did | Where |
| --- | --- | --- |
| A1 | The look-ahead now says "one Plan PR, opened after the User answers, whose read-back the record covers." | `skills/factory-po/SKILL.md:462-463` |
| A2 | The read-back sentence now says the body records what the User answered in the pane before the PR opened, that the record's `user_words` must match it, and that a PR inside an approved unit has no record and reports its Story. This answers edge-case finding E5 by making the read-back the record of the answer, not a second approval: no second wait was added. | `skills/factory-po/SKILL.md:385-388` |
| A3 | Both order rules are scoped. `## Plan` says "before any Plan PR that adds a work unit or changes one the User has not approved", and `### The Plan PR` says the first Plan PR waits for the split answer, a later unit's PR waits for its own question, and a PR that stays inside an approved unit (a fix Story, the `main` → `staging` sync) opens on the Review Lead's `approve` verdict at its head, which AD-16's Plan merge takes in place of a Decision Record. | `skills/factory-po/SKILL.md:68-71`, `:372-376` |
| A4 | The `user-reply` paragraph now says: when the comment changes the plan, commit, push and record at the new head; write no second record at a head one already covers, because `approves_plan` reads the first. | `skills/factory-po/SKILL.md:441-444` |

## Cluster B — which code at which path

| id | What I did | Where |
| --- | --- | --- |
| B1 (PO) | Step 3 reads the head first (`git rev-parse HEAD`, all 40 characters) and records at it; step 4 names that SHA as the PR's current head; step 5 maps `CF101` (SHA is not the current head, read it again), `CF401` (PR is at this head, no record covers it), `CF402` (`staging` moved, rebase, record at the new head). The moved-head paragraph names both codes: `CF401` at the new head, `CF101` at the old one. | `skills/factory-po/SKILL.md:421-439` |
| B1 (DM) | The inside-unit bullet reads the PR's current head with `gh pr view <n> --json headRefOid` and asks at it; the new-unit bullet asks only after the PO recorded, at the head the PO recorded. The refusal list gains `CF101` (stale SHA, re-read the head) and rewrites `CF401` (PR is at this head, no record covers `pr`, `sha`, `work_unit` or the PR is not inside an approved unit); `CF402` keeps `staging` only. The false sentence "a record that covers another head answers `CF401` too" is gone. | `skills/factory-delivery-manager/SKILL.md:313-337` |
| B2 | The DM test asserts whole sentences (the `gh pr view` read, the current-head SHA, the `CF101`, `CF401` and `CF402` bullets byte for byte) and `assert "or the head moved" not in plan`. | `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py:75-92` |

## Cluster C — tests that cannot fail

| id | What I did | Where |
| --- | --- | --- |
| C1 | `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` reads `### The Plan PR` and asserts "only after it holds the answer it needs" and the inside-unit scoping sentence. | `test_po_skill_plan_approval.py:79-80` |
| C2 | The same test asserts the whole `## Plan` sentence, "Ask the split question before any Plan PR", so a reversal to "after" fails. | `test_po_skill_plan_approval.py:78` |
| C3 | Criterion 2's "And": the same test asserts "Its head is the commit the record covers". Criterion 3: the unanswered-state test now expects "until the User answers" and "and stop". | `test_po_skill_plan_approval.py:84`, `:96-97` |
| C4 | `TC-8.2-03` now says the case asks at the new head, the head the record does not cover, so it takes `CF401`'s path, and that a merge at the recorded SHA answers `CF101` and is not driven here. No new case. | `tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md:7-11` |

`TC-8.2-01` and `TC-8.2-02` carry the verifier's edits unchanged (`tests/uat/testcases/`, `git diff 6fcce09`).

## Mutations, one per changed behaviour

Each mutation was applied alone to the working tree, the named test was run, the file was restored, and
`diff -q` against the backup confirmed the restore.

| Pin | Mutation | Result |
| --- | --- | --- |
| B1, PO step 4 | "Tell the Delivery Manager the PR, that SHA and the unit, and say it is the PR's current head." → "Tell the Delivery Manager the PR, the recorded SHA and the unit." | FAILED |
| B1, DM inside-unit bullet | "the `pr`, the PR's current head `sha` and the `work_unit`" → "the `pr`, the recorded `sha` and the `work_unit`" | FAILED |
| B2 | restore "`CF402`: `staging` moved past the branch point, or the head moved." | FAILED |
| C1 | delete the whole `### The Plan PR` precondition paragraph | FAILED |
| C2 | "Ask the split question before any Plan PR" → "after any Plan PR" | FAILED |
| A1 | "one Plan PR, opened after the User answers" → "opened before the User answers" | FAILED after the full-clause assert was added; the first run passed, which exposed a weak assert, and the test now pins the whole clause |
| A2 | drop "the record's `user_words` must match it" from the read-back sentence | FAILED |
| A3 | delete the inside-unit scoping sentence from `### The Plan PR` | FAILED |
| A4 | restore "Read it, then record the corrected words at once, at the same head." | FAILED |
| C3, criterion 3 | delete " and stop" from step 1 | FAILED |
| C3, criterion 2 | delete " Its head is the commit the record covers." | FAILED |

## Gates, at `c4e3c2f`

```
uv run --no-project --with ruff==0.17.3 ruff format --check
1131 files already formatted

uv run --no-project --with ruff==0.17.3 ruff check
All checks passed!

uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
5883 passed in 348.93s (0:05:48)

node --test "installer/**/test_*.mjs"
tests 36 / pass 36 / fail 0
```

The pytest count is unchanged from `6fcce09`: this round changes assertions inside existing tests and adds
no test.

## Not fixed, with reason

These are reviewer findings the triage did not put in A1-A4, B1-B2 or C1-C4. None of them is in a sentence
this round added, and each needs a decision beyond the triaged scope.

| Finding | Reason |
| --- | --- |
| E1 (a "no" or a partial answer reads as consent) | Needs a new rule for splitting the answer per unit; triage did not schedule it. Leader decision. |
| E3 (a unit that ends before the answer leaves the Labs idle; `CF413` has no DM branch) | Product behaviour and a second skill's recovery text; outside the triage. |
| E4 / M6 (a restart loses the question; the note names no command or scope) | Needs a Boot rule and a `celestia handover write --scope checkpoint` instruction; not triaged. |
| E6 (an existing Plan PR keeps its old body) | Needs a `celestia comment` step or a `pr edit` command; not triaged. |
| E7 (two open questions in one court) | New rule; not triaged. |
| E9 (short SHA; no failure branch for `decision record`) | Step 3 now names `git rev-parse HEAD` and 40 characters, which closes the short-SHA risk; the failure branch is still absent and not triaged. |
| E10 (re-recording at a new head with the same request id answers `CF104`) | Needs a `request_id` naming rule; not triaged. |
| L1 (no command names the session id used for `where`) | Wording; not triaged. |
| L2 (`request_id` is never named for `decision record`) | Pre-existing; not triaged. |
| DM `## Merge a Gold PR:242` still says `CF402` covers "the PR head moved" | The same code-path error as B1, in the Story-PR section this Story did not change. Follow-up candidate for Story 5.7's skill text. |
| Criterion 4's live re-ask is observed by no case | The triage chose C4's annotation path; the re-ask stays text-pinned by the PO test, and the spec already states the live re-ask is not a pass condition. |

## Commit contents

`git diff 6fcce09..c4e3c2f`: seven files, 84 insertions and 41 deletions — `skills/factory-po/SKILL.md`,
`skills/factory-delivery-manager/SKILL.md`, `test_po_skill_plan_approval.py`,
`test_delivery_manager_skill_plan.py`, and the three `TC-8.2-*` case files. The spec, the plan report and
the review and triage files stay uncommitted for the leader.
