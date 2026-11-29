# Verify report — Story 8.2, round 4 (closing)

**Verifier**: same independent subagent session, `deepseek-v4.1-flash`, effort `medium`. No product code
edited.
**Branch**: `feat/8-2-po-asks-first`, head `201d8e7`, base `81a3a61`.
**Rounds read**: `triage-8-2-r3.md`, `report-build-8-2-r4.md`.
**Scope checked**: `git diff 81a3a61..201d8e7` — 10 files, +875 −40.

## Verdict

**PASS**. F1 and F2 are fixed and pinned. No high or medium finding is open in the changed files. Two
observations are recorded, neither blocking. The unrun list is at the end.

## 1. Four gates at `201d8e7`

| Gate | Result | Baseline |
| --- | --- | --- |
| `ruff format --check` | `1131 files already formatted` | same |
| `ruff check` | `All checks passed!` | same |
| `pytest` | `5893 passed in 359.70s (0:05:59)` | 5,893 |
| `node --test "installer/**/test_*.mjs"` | `pass 36 / fail 0` | 36 |

Both counts match the baseline. Three new tests over round 3's 5,890.

## 2. Falsification

All work in `/tmp/verify-8-2-r4/repo`, an rsync copy with no `.git`. Copy baseline:
`17 passed` for `test_po_skill_plan_approval.py`. Each mutation was applied alone and restored; `diff -q`
against the source confirmed the restore.

### F1 — "plan only the units the User agreed to" put back, one PR for several units — RED

Mutation: the unit rule in step 2 replaced by `Plan only the units the User agreed to, in one Plan PR.`

```
    >       assert missing == []
E       AssertionError: assert ['a unit the ...t is planned'] == []
E         Left contains 2 more items, first extra item: 'a unit the answer refused is not committed and does not enter any PR'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:172: AssertionError
FAILED …::test_should_open_one_plan_pr_per_work_unit_when_the_answer_agrees_to_one_unit
FAILED …::test_should_leave_the_refused_units_stories_out_of_the_plan_when_the_answer_refuses_a_unit
2 failed, 15 passed in 0.04s
```

### F2 — `--record decisions` changed back to `decision` — RED

```
    >       assert missing == []
E       AssertionError: assert ['`celestia r...ions --n 20`'] == []
E         Left contains one more item: '`celestia records tail --record decisions --n 20`'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:192: AssertionError
FAILED …::test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit
1 failed, 16 passed in 0.04s
```

The plural is the name the tail call accepts: `record_catalog.py:60-63` holds `"name": "decisions"`.

### F7 — the order test with the `answered` step removed — the anchor is load-bearing

Two runs, because F7's fix is a test. First the skill swap with the test as committed:

```
        asked = approval.index("Ask first")
        answered = approval.index("Read the answer against the question")
        opened = approval.index("open its Plan PR")
    >       assert asked < answered < opened < recorded < merged
E       assert 915 < 868
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:81: AssertionError
FAILED …::test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section
1 failed, 16 passed in 0.03s
```

Then, with the same swapped skill and the `answered` anchor plus its term removed from the test, the
mutation is invisible:

```
17 passed in 0.04s
```

So the answer step is caught by the new anchor and by nothing else. F7 is closed.

### F8 — the Boot re-ask clause moved after `## Plan` — RED

Mutation: step 7 cut from `## Boot` and re-inserted at the top of `## Plan`.

```
>       after_the_reads = boot.index("Re-ask a split question") > boot.index("Answer your interview questions")
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:188: ValueError
FAILED …::test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit
1 failed, 16 passed in 0.03s
```

A second variant, the clause kept in `## Boot` but moved above the interview step, fails on the ordering
assert itself:

```
    >       assert after_the_reads is True
E       assert False is True
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:193: AssertionError
FAILED …::test_should_reask_the_unit_question_after_the_boot_reads_when_no_record_names_the_unit
1 failed, 16 passed in 0.02s
```

Observation, not blocking: `before_the_split` (`skill.index("Re-ask a split question") < skill.index("## Plan")`)
can never be the failing line, because a clause outside `## Boot` already fails the phrase list on the two
lines above it. It is a weaker duplicate of that check. No regression passes because of it.

## 3. Acceptance criteria at `201d8e7`

| AC | Criterion | Proof, `file:line` | Result |
| --- | --- | --- | --- |
| 1 | One question naming the units and Stories before any Plan PR (`:2073-2075`) | `test_po_skill_plan_approval.py:66` — order `asked < answered < opened < recorded < merged`, plus `## Plan` "Ask the split question before any Plan PR", `### The Plan PR` "only after it holds the answer it needs", the inside-unit scoping, and the look-ahead clause | PASS |
| 2a | One `decision.recorded`: `subject: split`, `user_words`, `work_unit`, `copy_url` on the PR (`:2077-2078`) | `test_record_decision_usecase.py:237` — the copy goes to PR 11, the fields are unchanged, `copy_url == COMMENT.url` | PASS |
| 2b | The PR head is the commit the record covers; "opens, or is updated" (`:2079`) | `:66` "Its head is the commit the record covers"; `:213` the existing-PR comment with its four fields; `:244` the 40-character SHA | PASS as text; the live head equality is `TC-8.2-02` (NOT RUN) |
| 3 | Unanswered: no Plan PR, question in the pane, status counts Escalations (`:2081-2082`) | `:92` (pane, "Open no Plan PR", "record nothing", "and stop", the status sentence); `:175` and `:197` the boot re-ask and the checkpoint note; status half re-run: `test_get_status_usecase.py:258`, `:270` | PASS |
| 4 | A moved head refuses `CF401`, the PO asks again (`:2084-2085`) | `:112` — `CF401` at the new head, `CF101` at the old, "ask the User again", "Record the answer again at"; gate half re-run: `test_execute_request_usecase.py:611` | PASS |

Every round-3 row is pinned and was mutated: F1 `:136`, F5 `:159`, F2/F3/F8 `:175`, F2 `:197`, F4 `:213`,
F6 `:230`, F7 `:66`. DM text pinned by `test_delivery_manager_skill_plan.py:75`; look-ahead by
`test_po_skill_next_plan.py:33`.

Checked against the code, not the report:

- One record, one unit: `decision.py:60-72` `approves_plan` matches `pr`, `sha` **and** `work_unit`;
  `_approve` (`execute_request_usecase.py:1923-1931`) stamps one unit; the merge closes the PR. One unit
  per Plan PR is what the gate can honour.
- `_merge_inside` (`:737-743`, via `stay_refusal`) is the inside-unit path that needs no record, so the
  scoped sentences in `## Plan` and `### The Plan PR` are true.
- `agent.handover.write` requires `request_id`, `scope`, `text`, and `scope` allows `checkpoint`.
- `agent.comment` requires `request_id`, `target`, `number`, `text` — the four fields F4 names.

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

Both empty. `kill-server` appears 0 times in all three files.

### The cases against the final skill

| Final skill rule | Case | Match |
| --- | --- | --- |
| Ask in the pane; no Plan PR before the answer | `TC-8.2-01:96-146` | yes |
| One work unit, one Plan PR, one record | `TC-8.2-02:110-115` `one-record` counts the `split` records and `sha-is-head` compares the single PR head | yes for the one-unit court the case runs |
| A unit is planned only when the answer names it | `TC-8.2-02:58` — **fixed this round**, see below | yes |
| Record call at the full 40-character head | `TC-8.2-02:112` compares `record.sha` with `headRefOid` | yes |
| `--record decisions` (Boot re-ask) | no case runs a `records tail`; the cases read `decisions.jsonl` directly, so no catalog name is at stake | not driven |
| `celestia comment` fields on an existing PR | no case drives it; `copy-names-pr` would accept either | text-pinned only |
| DM asks at the current head | `TC-8.2-03:102` asks at `$NEW_SHA` read from `headRefOid` | yes |

### Case defect fixed in place

`TC-8.2-02` typed `Yes, go ahead with those Stories.` The final skill plans a unit only when the answer
names it, so that sentence is exactly the partial answer step 2 now sends back. The line is now
`Yes, go ahead with every unit and Story you named.`, and the `user_words` verify line greps the same
string. Nothing else changed.

## 5. Claim check

- Python: four files, all `test_*.py`. Non-test Python: none.
- Design files: none. `epics.md`: none.
- Rest: two `skills/*/SKILL.md`, three `TC-8.2-*.md`, `tests/uat/test-plan.md`.
- The two case files committed from round 1 (`TC-8.2-01` baseline check, `TC-8.2-02` `--json state`) are
  intact.

## Observations, not findings

| Item | Effect |
| --- | --- |
| The checkpoint sentence names `--scope checkpoint` and `text` but not `request_id`, which `agent.handover.write` requires | An Agent that copies the flags literally gets `CF101` once and retries from `--help`. `SKILL.md:34`, the pre-existing handover sentence, omits it too, so the new line follows the file's convention. Medium at most, and not an AC |
| `before_the_split` cannot fail on its own (see F8) | Redundant with the Boot phrase check; no regression passes |

## Unrun list

| Item | State | Why |
| --- | --- | --- |
| `TC-8.2-01`, `TC-8.2-02`, `TC-8.2-03` | NOT RUN | No VM in this phase. One `celestia start` and real Claude budget |
| AC 2b's live head equality (`sha-is-head`) | unproven live | settled only by `TC-8.2-02` |
| One unit per Plan PR, live | unproven live | `:136` pins the text; a two-unit court would show the second merge refusing `CF413` |
| D1's refusing or partial answer | text-pinned only | `TC-8.2-02` now types a full yes after this round's edit |
| D2 / F8's boot re-ask after a restart | text-pinned only | needs a second `start` |
| D3 / F4's existing-PR comment path | text-pinned only | no case drives it |
| F6's same-head retry, D5's `request_id` shape | text-pinned only | a live record's `request_id` is not asserted by a case |
| D7's `CF101` / `CF104` record refusals | text-pinned only | no case calls `decision record` with bad input |
| AC 4's live re-ask by the PO | evidence only in `TC-8.2-03` | the case records the refusal, not the re-ask |
