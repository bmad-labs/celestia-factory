# Verify report — Story 8.2, round 3

**Verifier**: same independent subagent session, `deepseek-v4.1-flash`, effort `medium`. No product code
edited. This round edited no file except this report.
**Branch**: `feat/8-2-po-asks-first`, head `a1d7d24`, base `81a3a61`.
**Rounds read**: `triage-8-2-r1.md`, `triage-8-2-r2.md`, `report-build-8-2-r2.md`,
`report-build-8-2-r3.md`.
**Scope checked**: `git diff 81a3a61..a1d7d24` — 10 files.

## Verdict

**PASS**. No high or medium finding is open in the changed files. The unrun list is at the end.

## 1. Four gates at `a1d7d24`

| Gate | Result | Baseline |
| --- | --- | --- |
| `ruff format --check` | `1131 files already formatted` | same |
| `ruff check` | `All checks passed!` | same |
| `pytest` | `5890 passed in 359.47s (0:05:59)` | 5,890 |
| `node --test "installer/**/test_*.mjs"` | `pass 36 / fail 0` | 36 |

Both counts match the baseline. The seven round-2 tests are in the 5,890.

## 2. Falsification

All work in `/tmp/verify-8-2-r3/repo`, an rsync copy with no `.git`. Copy baseline:
`29 passed` for the two skill test files. Every mutation was applied alone and restored; `diff -q` against
a backup confirmed each restore.

### D1 — the unit-by-unit answer reverted to a plain "until the User answers" — RED

Mutation: step 2 of the approval loop replaced by `2. When the User answers in plain words, plan the split
and go on.`

```
    >       assert missing == []
E       AssertionError: assert ['Read the an...d wait again'] == []
E         Left contains 4 more items, first extra item: 'Read the answer against the question, unit by unit'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:149: AssertionError
FAILED …::test_should_plan_only_the_units_the_user_agreed_to_when_the_answer_refuses_one
1 failed, 13 passed in 0.03s
```

### D2 — the Boot re-ask sentence deleted — RED

Mutation: Boot step 1 loses "When the note records a split question, … stop before any other step."

```
    >       assert missing == []
E       AssertionError: assert ['When the no...y other step'] == []
E         Left contains 4 more items, first extra item: 'When the note records a split question'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:166: AssertionError
FAILED …::test_should_ask_the_question_again_when_a_boot_finds_it_unanswered_in_the_note
1 failed, 13 passed in 0.02s
```

### D3 — the existing-PR update sentence deleted — RED

Mutation: the sentence "When `celestia pr open` answers a PR that already exists, …" removed from step 3.

```
    >       assert missing == []
E       AssertionError: assert ['When `celes...lier attempt'] == []
E         Left contains 3 more items, first extra item: 'When `celestia pr open` answers a PR that already exists'
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:182: AssertionError
FAILED …::test_should_post_the_new_read_back_when_the_plan_pr_already_exists
1 failed, 13 passed in 0.02s
```

### B1 — the recorded-SHA instruction put back — RED on both files

B1a, PO step 6: "Tell the Delivery Manager the PR, that SHA and the unit, and say it is the PR's current
head." → "Tell the Delivery Manager the PR, the recorded SHA and the unit."

```
    >       assert missing == []
E       assert ['that SHA an...current head'] == []
E         Left contains one more item: "that SHA and the unit, and say it is the PR's current head"
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:130: AssertionError
FAILED …::test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record
1 failed, 13 passed in 0.02s
```

B1b, DM inside-unit bullet: "the `pr`, the PR's current head `sha` and the `work_unit`" → "the `pr`, the
recorded `sha` and the `work_unit`."

```
    >       assert missing == []
E       assert ["the PR's cu...t head `sha`"] == []
E         Left contains one more item: "the PR's current head `sha`"
runtime/celestia/shared/files/repositories/test_delivery_manager_skill_plan.py:91: AssertionError
FAILED …::test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head
1 failed, 14 passed in 0.02s
```

The round-1 gap is closed: the DM test now names the full `CF401` bullet, so a swap to `CF402` or a
restored "or the head moved" fails.

## 3. Acceptance criteria at `a1d7d24`

| AC | Criterion | Proof, `file:line` | Result |
| --- | --- | --- | --- |
| 1 | One question naming the units and Stories before any Plan PR (`:2073-2075`) | `test_po_skill_plan_approval.py:66` — order `Ask first < open the Plan PR < decision record < request merge`, plus `## Plan` "Ask the split question before any Plan PR", `### The Plan PR` "only after it holds the answer it needs", and the inside-unit scoping sentence; `test_po_skill_next_plan.py:33` for the look-ahead | PASS |
| 2a | One `decision.recorded`: `subject: split`, `user_words`, `work_unit`, `copy_url` on the PR (`:2077-2078`) | `test_record_decision_usecase.py:237` — copy goes to PR 11, fields unchanged, `copy_url == COMMENT.url` | PASS |
| 2b | PR head is the commit the record covers; "opens, or is updated" (`:2079`) | `test_po_skill_plan_approval.py:66` "Its head is the commit the record covers"; `:169` the existing-PR comment path; `:185` the 40-character SHA | PASS as text; live head equality is `TC-8.2-02` (NOT RUN) |
| 3 | Unanswered: no Plan PR, question in the pane, status counts Escalations (`:2081-2082`) | `test_po_skill_plan_approval.py:91` ("in your own pane", "Open no Plan PR", "record nothing", "and stop", status sentence); status half re-run: `test_get_status_usecase.py:258`, `:270` | PASS |
| 4 | Moved head refuses `CF401`, PO asks again (`:2084-2085`) | `test_po_skill_plan_approval.py:111` — `CF401` at the new head, `CF101` at the old, "ask the User again", "Record the answer again at", no `CF412`, no "or the head moved"; gate half re-run: `test_execute_request_usecase.py:611` | PASS |

The round-2 rows are each pinned: `:135` D1, `:152` D2, `:169` D3, `:185` D4, `:201` D5, `:217` D6,
`:232` D7. Every one was mutated red above or by the builder's table, and this round re-ran them green.

## 4. UAT cases

Files unchanged since `c4e3c2f` except the round-1 `C4` annotation in `TC-8.2-03:7-10`.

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

Both empty. Also checked: `kill-server` appears 0 times in all three files.

### Do the cases still match the skill after rounds 2 and 3?

| Skill rule now | Case that drives it | Match |
| --- | --- | --- |
| Ask in the pane, open no PR (step 1) | `TC-8.2-01:96-146` waits on the `?` line, then checks no new `plan/*` PR and no `split` record | yes |
| Answer read unit by unit (step 2) | `TC-8.2-02:58` types "Yes, go ahead with those Stories." — an agreement with every unit, the happy path | yes, and the refusing branch is text-pinned only |
| PR opens at the recorded head (step 3) | `TC-8.2-02:111-114` `sha-is-head` | yes |
| Existing PR → `celestia comment` (step 3) | no case drives it; `TC-8.2-02`'s `copy-names-pr` matches any comment on the PR, so it would still pass | text-pinned only |
| Record call at the full 40-character head (step 4) | `TC-8.2-02:112` compares `record.sha` with `headRefOid`, which is 40 characters by definition | yes |
| `request_id` per head (step 4) | `TC-8.2-03:102` `--request-id uat:8.2:3`; the PO's own `po:decision:…` ids are not asserted by a case | partly; text-pinned by `:201` |
| Record refusals `CF101` / `CF104` (step 5) | no case drives it | text-pinned only |
| DM asks at the current head (step 6) | `TC-8.2-03:102-104` asks at `$NEW_SHA`, read from `gh pr view … headRefOid` | yes |
| `CF101` stale / `CF401` no record / `CF402` staging (step 7) | `TC-8.2-03` drives `CF401`, and its header `:7-10` states that a merge at the recorded SHA answers `CF101` and is not driven | yes |

No case contradicts the current skill, and no case names a step number, so the round-2 renumbering of the
loop from five steps to seven left them valid.

## 5. Claim check

### Files in the diff

- Python: four files, all `test_*.py`. Non-test Python: none.
- Design files: none. `epics.md`: none.
- Rest: two `skills/*/SKILL.md`, three `TC-8.2-*.md`, `tests/uat/test-plan.md`.

### Claims the new prose makes, checked against code

| Sentence | Evidence | Holds |
| --- | --- | --- |
| `celestia pr open` on an existing PR returns it without rewriting the body | `open_pr_usecase.py:70-72` `find_pr` → `return PullRequestPresenter(...)` | yes |
| No command edits a PR body | `_api.json` has no `agent.pr.edit`; `celestia comment` takes `target`/`number`/`text` and the PO holds `comment` (`agent-commands.md:44`) | yes |
| `CF101` is a missing or malformed field | `error_codes.py:22-25` = input does not match the schema | yes |
| `CF104` is a reused `request_id` with other input | `record_decision_usecase.py:92-93` raises `REQUEST_ID_REUSED` on a differing input | yes |
| A merge at the old head answers `CF101` | `_check_pr` compares `state.head_sha` to the request `sha`, `:1850-1855`, raising `INPUT_INVALID` = `CF101` | yes |
| A merge at the new head answers `CF401` | `_approval`, `:1857-1868` | yes |
| An inside-unit Plan PR merges on the verdict, with no record and no question | `execute_request_usecase.py:737-743` `stay_refusal` → `_merge_inside`; AD-16 Plan merge step 2 | yes |
| `CF402` is `staging` moving only | `_check_harmless`, `:1880-1889` | yes |
| `records tail --record decision --n 5` exists | `_api.json` `agent.records.tail` has `record` and `n` (max 200) | yes |

## Unrun list

| Item | State | Why |
| --- | --- | --- |
| `TC-8.2-01`, `TC-8.2-02`, `TC-8.2-03` | NOT RUN | No VM in this phase. They need one `celestia start` and real Claude budget |
| AC 2b's live head equality (`sha-is-head`) | unproven live | settled only by `TC-8.2-02` |
| AC 4's live re-ask by the PO | unproven live | `TC-8.2-03` records it as evidence, not a pass condition; the rule is text-pinned at `:111` |
| D1's refusing or partial answer | text-pinned only | no case drives a "no" or a partial answer |
| D2's boot re-ask after a restart | text-pinned only | a restart case would need a second `start` |
| D3's existing-PR comment path | text-pinned only | `TC-8.2-02` would pass with either a body or a comment |
| D5's `request_id` shape in a live record | text-pinned only | `TC-8.2-02` reads the record but asserts no `request_id` |
| D7's `CF101` / `CF104` record refusals | text-pinned only | no case calls `decision record` with bad input |
