# Verify report — Story 8.2, final

**Verifier**: same independent subagent session, `deepseek-v4.1-flash`, effort `medium`. No product code
edited, and no file edited at all this round.
**Branch**: `feat/8-2-po-asks-first`, head `7157c04`, base `81a3a61`.
**Rounds read**: `triage-8-2-r4.md`, `report-build-8-2-r5.md`.
**Scope checked**: `git diff 81a3a61..7157c04` — 10 files, +891 −40.

## Verdict

**PASS**. G1–G6 are fixed and pinned. No high or medium finding is open in the changed files. The exact
unrun list is at the end.

## 1. Four gates at `7157c04`

| Gate | Result | Baseline |
| --- | --- | --- |
| `ruff format --check` | `1131 files already formatted` | same |
| `ruff check` | `All checks passed!` | same |
| `pytest` | `5893 passed in 351.15s (0:05:51)` | 5,893 |
| `node --test "installer/**/test_*.mjs"` | `pass 36 / fail 0` | 36 |

Both counts match the baseline. This round rewrites assertions in existing tests and adds none, so the
count is unchanged from `201d8e7`.

## 2. Falsification

All work in `/tmp/verify-8-2-final/repo`, an rsync copy with no `.git`. Copy baseline:
`17 passed` for `test_po_skill_plan_approval.py`. Each mutation was applied alone then restored; `diff -q`
against the source confirmed both restores.

### G1 — the partial-yes branch restates before the record — RED

Mutation: the partial-yes clause returns to the round-3 wording, "plan the unit the User agreed to, open
its Plan PR, then restate the question for the rest".

```
    >       assert missing == []
E       AssertionError: assert ['run steps 3...for the rest'] == []
E         Left contains one more item: 'run steps 3 to 6 for the unit the User agreed to — open its Plan PR, record the answer at its head, then ask the Delivery Manager to merge — and only then restate the question for the rest'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:163: AssertionError
FAILED …::test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit
1 failed, 16 passed in 0.04s
```

### G2 — `--scope story` back to `checkpoint` — RED

```
    >       assert missing == []
E       AssertionError: assert ['`--scope st...first Story)'] == []
E         Left contains one more item: '`--scope story`, `--work-unit` and `--story-id` (the unit and its first Story)'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:221: AssertionError
FAILED …::test_should_write_the_question_in_a_story_note_when_the_po_waits
1 failed, 16 passed in 0.03s
```

### G4 — the re-ask keyed on the unit only — RED

```
    >       assert missing == []
E       AssertionError: assert ['look for on... at any head'] == []
E         Left contains one more item: 'look for one `decision.recorded` that names that work unit and that question, at any head'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:200: AssertionError
FAILED …::test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit
1 failed, 16 passed in 0.03s
```

### G5 — `opened` anchored on the restatement again

G5's fix is in the test, so this was run in both directions.

First the defect the anchor must catch, with the committed anchor in place: step 3's real open moved after
the record step. RED:

```
        opened = approval.index("then open its Plan PR as `### The Plan PR` says")
    >       assert asked < answered < opened < recorded < merged
E       assert 2973 < 2430
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:81: AssertionError
FAILED …::test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section
1 failed, 16 passed in 0.03s
```

Then the triage's own mutation, `opened = approval.index("open its Plan PR")` again, against the same
defective skill. GREEN, which is the gap round 4 named:

```
17 passed in 0.03s
```

The re-anchored `opened` is what catches the swap; the restatement phrase does not.

Restores confirmed: `skills/factory-po/SKILL.md` and
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` are byte-identical to the
branch head.

## 3. Acceptance criteria at `7157c04`

| AC | Criterion | Proof, `file:line` | Result |
| --- | --- | --- | --- |
| 1 | One question naming the units and Stories before any Plan PR (`:2073-2075`) | `test_po_skill_plan_approval.py:66` — `asked < answered < opened < recorded < merged`, `opened` anchored on step 3's real open; plus `## Plan` "Ask the split question before any Plan PR", `### The Plan PR` "only after it holds the answer it needs", the inside-unit scoping, the look-ahead clause | PASS |
| 2a | One `decision.recorded`: `subject: split`, `user_words`, `work_unit`, `copy_url` on the PR (`:2077-2078`) | `test_record_decision_usecase.py:237` — the copy goes to PR 11, the fields are unchanged, `copy_url == COMMENT.url` | PASS |
| 2b | The PR head is the commit the record covers; "opens, or is updated" (`:2079`) | `:66` "Its head is the commit the record covers"; `:224` the existing-PR comment with its four fields; `:255` the 40-character SHA; `:140` one unit, one PR, one record, and the agreed unit merges before the rest is restated | PASS as text; the live head equality is `TC-8.2-02` (NOT RUN) |
| 3 | Unanswered: no Plan PR, question in the pane, status counts Escalations (`:2081-2082`) | `:92` (pane, "Open no Plan PR", "record nothing", "and stop", the status sentence); `:205` the `--scope story` note with `--request-id`, `--work-unit`, `--story-id`; `:183` the boot re-ask keyed on unit and question; status half re-run: `test_get_status_usecase.py:258`, `:270` | PASS |
| 4 | A moved head refuses `CF401`, the PO asks again (`:2084-2085`) | `:112` — the whole moved-head sentence, `Never reuse the old record for a new commit.`, "Record the answer again at"; gate half re-run: `test_execute_request_usecase.py:611` | PASS |

Every round-4 row is pinned and was mutated: G1 `:140`, G2/G3 `:205`, G4 `:183`, G5 `:66`, G6 `:112`.
The rest of the loop is pinned at `:167` refused units, `:241` the same-head retry, `:271` the per-head
`request_id`, `:287` one question at a time, `:302` the record refusals. DM text:
`test_delivery_manager_skill_plan.py:75`. Look-ahead: `test_po_skill_next_plan.py:33`.

Checked against the contract, not the report:

- `agent.handover.write` requires `request_id`, `scope`, `text`; `scope: story` requires `story_id`, and
  `work_unit` is an optional property, so the note the skill writes is accepted. `scope: checkpoint` is
  described as "your state before an active compaction (D23)".
- `compact_session_usecase.py:325-331` reads `compaction.latest_checkpoint`, so a question-only
  `checkpoint` note would be consumed as the PO's state. `--scope story` is the right choice.
- `decision.recorded` carries `question` (`record_decision_usecase.py:57-59`), so the re-ask can key on
  the unit **and** the question text.
- `approves_plan` (`decision.py:60-72`) matches `pr`, `sha` and `work_unit`; `_approve`
  (`execute_request_usecase.py:1923-1931`) stamps one unit, so one record cannot cover two units.

## 4. UAT cases

### Both greps

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.2-*.md | grep -v '  $'
$ echo EXIT:$?
EXIT:1
```

```
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.2-*.md
$ echo EXIT:$?
EXIT:1
```

Both empty.

### Bash syntax check

Every ```` ```bash ```` block extracted and run through `bash -n`:

```
TC-8.2-01-no-plan-pr-before-the-answer.md: 2 bash blocks
  block 1: OK
  block 2: OK
TC-8.2-02-one-record-at-the-approved-head.md: 2 bash blocks
  block 1: OK
  block 2: OK
TC-8.2-03-a-moved-head-is-refused.md: 3 bash blocks
  block 1: OK
  block 2: OK
  block 3: OK
blocks checked: 7
```

### `TC-8.2-02`'s answer names the units

The round-4 verifier edit is in the head commit:

```
tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md:59:tmux -L celestia send-keys -l -t "$PO_PANE" "Yes, go ahead with every unit and Story you named."
tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md:128:(verify: `grep -c "Yes, go ahead with every unit and Story you named." "$RUN_DIR/evidence/tc-8202-decision.json"` prints `1`)
```

The typed answer and the `user_words` check carry the same string, and the answer names the units the
question listed, so it satisfies the skill's "a unit is not planned until the answer names it".

### The cases against the final skill

| Final skill rule | Case | Match |
| --- | --- | --- |
| Ask in the pane; no Plan PR before the answer | `TC-8.2-01:96-146` | yes |
| One work unit, one Plan PR, one record | `TC-8.2-02:110-115` `one-record` and `sha-is-head` read the single PR | yes for the one-unit court |
| The answer names the units | `TC-8.2-02:59` | yes, after the round-4 fix |
| Record at the full 40-character head | `TC-8.2-02:112` | yes |
| Waiting note is `--scope story` | no case reads the Handover Note | not driven |
| `--record decisions` in the boot re-ask | no case runs a `records tail`; the cases read `decisions.jsonl` | not driven |
| `celestia comment` fields on an existing PR | no case drives it; `copy-names-pr` accepts either | text-pinned only |
| DM asks at the current head | `TC-8.2-03:102` asks at `$NEW_SHA` from `headRefOid` | yes |

No case contradicts the final skill, and no case names a step number, so the seven-step loop is safe.

## 5. Claim check

- Python: four files, all `test_*.py`. Non-test Python: none.
- Design files: none. `epics.md`: none.
- Rest: two `skills/*/SKILL.md`, three `TC-8.2-*.md`, `tests/uat/test-plan.md`.
- The verifier's earlier case edits (`TC-8.2-01` baseline check, `TC-8.2-02` `--json state` and the
  answer that names the units) are all in the branch and unchanged.

## Unrun list

| # | Item | State | Why |
| --- | --- | --- | --- |
| 1 | `TC-8.2-01`, `TC-8.2-02`, `TC-8.2-03` | NOT RUN | No VM in this phase. One `celestia start` and real Claude budget |
| 2 | AC 2b's live head equality (`sha-is-head`) | unproven live | settled only by `TC-8.2-02` |
| 3 | One unit per Plan PR, live | unproven live | `:140` pins the text; a two-unit court would show a second merge refusing `CF413` |
| 4 | The partial yes, live (G1) | text-pinned only | no case drives a partial answer |
| 5 | The boot re-ask after a restart and its `--scope story` note (G4, G2) | text-pinned only | needs a second `start` |
| 6 | The existing-PR comment path (F4) | text-pinned only | no case drives it |
| 7 | Same-head retry (F6) and the live `request_id` shape (D5) | text-pinned only | a case reads the record but asserts no `request_id` |
| 8 | Record refusals `CF101` / `CF104` (D7) | text-pinned only | no case calls `decision record` with bad input |
| 9 | AC 4's live re-ask by the PO | evidence only in `TC-8.2-03` | the case records the refusal, not the re-ask |

Items 3–8 are residue for the epic-close sweep, per `triage-8-2-r4.md`'s round rule. None blocks an
acceptance criterion: each is either proven by a test or is a live branch no case claims to cover.
