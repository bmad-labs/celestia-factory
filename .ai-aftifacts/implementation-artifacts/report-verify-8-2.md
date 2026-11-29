# Verify report — Story 8.2 The PO asks before the Plan PR opens

**Verifier**: independent subagent, `deepseek-v4.1-flash`, effort `medium`. No product code edited.
**Branch**: `feat/8-2-po-asks-first`, head `6fcce09`, base `81a3a61`.
**Scope checked**: `git diff 81a3a61..6fcce09` — 10 files, +621 −25.

## Verdict

**PASS**, with one named test gap that no acceptance criterion depends on (see "Gaps").

## 1. Four gates at `6fcce09`

Run from the repo root, on the pristine head, before any edit by this verifier.

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1131 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5883 passed in 333.86s (0:05:33)` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

Counts match the builder report: 5,878 before, 5,883 after, so five new tests.

## 2. Falsification

Work done on a copy at `/tmp/verify-8-2/repo` (rsync of the repo, no `.git`). Baseline in the copy:
`33 passed` for the three touched test files. The repo tree was never mutated for a mutation test.

### (a) Ask step moved after the PR step — RED, as required

Edit: swap steps 1 and 2 of `### The User's approval of the plan`, so "open the Plan PR" comes first.

```
_ test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section _
    >       assert asked < opened < recorded < merged
    E       assert 513 < 348
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:77: AssertionError
1 failed, 6 passed in 0.03s
```

### (b) `## Plan` sentence deleted — RED, as required

Edit: delete "Ask the split question before any Plan PR. … gives the order."

```
    >       assert skill.index("Ask the split question") < skill.index("`celestia pr open`")
    E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:78: ValueError
1 failed, 6 passed in 0.02s
```

### (c) `CF402` put back in the DM moved-head sentence — GREEN: GAP

Edit: `A record that covers another head answers `CF401` too:` → `… answers `CF402` too:`.

```
$ grep -n 'CF402` too' skills/factory-delivery-manager/SKILL.md
329:  another head answers `CF402` too: the PR head moved after the User answered, so the PO asks the User
15 passed in 0.01s
```

The new DM test does not fail. It asserts three phrases that survive the swap
(`the PR head moved after the User answered`, `asks the User again`, `` `CF402`: `staging` moved past the
branch point ``) and never names `CF401`.

Variant (c2), a full revert of the DM section to its pre-Story wording, is RED:

```
E       AssertionError: assert ['the PR head...e User again'] == []
E         Left contains 2 more items, first extra item: 'the PR head moved after the User answered'
1 failed, 14 passed in 0.02s
```

So the DM test catches "the sentence is gone", not "the sentence names the wrong code".

## 3. Acceptance criteria map

| AC | Criterion (`epics.md`) | Proof, `file:line` | New or re-run | Result |
| --- | --- | --- | --- | --- |
| 1 | Ask one question naming the units and Stories; open no Plan PR (`:2073-2075`) | `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:64` `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section`; also `test_po_skill_next_plan.py:33` (look-ahead wording, edited) | new / edited, both run | PASS |
| 2a | One `decision.recorded`, `subject: split`, User's `user_words`, `work_unit`, `copy_url` naming the PR (`:2077-2078`) | `runtime/celestia/modules/help/usecases/test_record_decision_usecase.py:237` `test_should_record_subject_split_with_the_plan_pr_as_copy_url_when_the_user_answers`; asserts the copy target is PR 11 and `copy_url == COMMENT.url` | new, run | PASS |
| 2b | The Plan PR head is the commit the record covers (`:2079`) | same test gives the record's `sha`; head equality is live only in `TC-8.2-02` (`sha-is-head`), which is NOT RUN | new unit test + UAT not run | PASS at unit level; live half unproven |
| 3 | Unanswered: no Plan PR, question in the pane, `celestia status` counts Escalations only (`:2081-2082`) | `test_po_skill_plan_approval.py:83`; status half by `runtime/celestia/modules/control/usecases/test_get_status_usecase.py:258` and `:270`, re-run; no code change, PO holds no `escalation open` (`agent-commands.md:44`) | new + re-run | PASS |
| 4 | Moved head: merge refuses `CF401`, PO asks again (`:2084-2085`) | `test_po_skill_plan_approval.py:101`; gate half by `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:611` `test_should_refuse_cf401_when_the_record_names_another_sha`, re-run | new + re-run | PASS |

No new vessel and no new count for criterion 3: the diff adds no production file, and
`GetStatusUseCase` is untouched. The question stays in the pane by contract.

## 4. UAT cases

Files: `tests/uat/testcases/TC-8.2-01-no-plan-pr-before-the-answer.md`,
`TC-8.2-02-one-record-at-the-approved-head.md`, `TC-8.2-03-a-moved-head-is-refused.md`.
Index rows `test-plan.md:510-512`, status `NOT RUN`. No VM run in this phase.

### Both required greps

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

Both empty. Every GWT line ends with two spaces, and no machine path appears.

### Case review

| Check | 8.2-01 | 8.2-02 | 8.2-03 |
| --- | --- | --- | --- |
| One scenario per case | 1 `### TC-` heading | 1 | 1 |
| `$PROJECT_ROOT` / `$RUN_DIR` only | yes | yes | yes |
| No machine path | yes | yes | yes |
| Cleanup present | stated no-op, hands the court to 8.2-02 | stated no-op, hands the court to 8.2-03 | yes, stop + worktree + state |
| No `kill-server` | yes (`kill-session` only) | n/a | yes (`kill-session` only) |
| `tmux send-keys -l` for typed text | line 96 `-l` | line 58 `-l` | line 102 `-l` |
| Flags exist in `_api.json` | n/a | n/a | `--request-id --action --pr --sha --work-unit` all present |
| Refusal is synchronous, so `code` is `CF401` | n/a | n/a | yes, `_approval` raises `GRADE_BLOCKS_MERGE` |

### Case defects fixed in place

1. `TC-8.2-03` precondition read `pr["state"]` from `tc-8202-pr.json`, but `TC-8.2-02` fetched that file
   with `--json number,headRefOid,baseRefName,url` and no `state`, so the check raised `KeyError`. Fixed
   in `TC-8.2-02` by adding `state` to that one `gh pr view`. The precondition now prints `OPEN True`
   (checked with a sample file).
2. `TC-8.2-01` checked `plan_prs == []` against all GitHub PRs. A `plan/*` PR from an earlier run stays
   open — and `TC-8.2-03` deliberately leaves one open — so the case would fail on every run after the
   first. Fixed: the check now compares against the `tc-8201-prs-before.json` baseline it already
   captured, so only a PR absent from the baseline is the defect. Re-checked with a sample evidence
   folder holding an inherited open plan PR: `no-plan-pr True`.

No product defect found in the cases. Both edits are Markdown, so the four gates are unaffected.

## 5. Claim check

### Touched files

- Python files in the diff: four, all `test_*.py`. Non-test Python: none.
- Design files: none. `epics.md`: none.
- Everything else: two `skills/*/SKILL.md`, three `TC-8.2-*.md`, `tests/uat/test-plan.md`.

### PO skill order — ask → answer → PR → record → merge

`skills/factory-po/SKILL.md:401-436`:

```text
The plan merges only after the User answered your question, except a change inside a work unit the User
already approved: that one merges after the Review Lead's `approve` verdict, and this section does not
apply. The loop for a new unit or a first split:

1. Ask first. Finish the split, then write one question in your own pane that names every work unit and
   Story you will write, and stop. Open no Plan PR, send the Delivery Manager nothing and record nothing
   until the User answers in plain words. …
2. When the answer comes, write and push the plan, then open the Plan PR as `### The Plan PR` says. Its
   head is the commit the record covers. …
3. Run `celestia decision record` with `subject: split` for the first split or `new-epic` for a new
   unit, … One record, at that head.
4. Tell the Delivery Manager the PR, the SHA and the unit. It runs `celestia request merge`.
5. A refusal comes back as `request.refused`. `CF401` … `CF402` means `staging` moved: …
```

The order is ask (1) → answer (2) → PR (2) → record (3) → merge (4). `## Plan:68-69` and
`### The Plan PR:370-371` both state the ask comes first, and `### The next unit's plan:440-442` says
"the Plan PR opens after the User answers".

### DM sentence

`skills/factory-delivery-manager/SKILL.md:327-332`:

```text
  parked. The PR changes nothing else, so no grade and no Review Cycle is spent. A record that covers
  another head answers `CF401` too: the PR head moved after the User answered, so the PO asks the User
  again and records the answer at the new head.
- `CF304`: the Review Lead has not approved this SHA. Ask the Review Lead to review the head.
- `CF402`: `staging` moved past the branch point. The PO rebases and asks again at the new head.
```

`CF401` for a moved head: yes. `CF402` for `staging` only: yes. The claim holds as text.

## Gaps

| Item | Evidence | Effect |
| --- | --- | --- |
| No test pins `CF401` on the DM moved-head sentence | mutation (c): swap `CF401`→`CF402` in `SKILL.md:329`; `test_delivery_manager_skill_plan.py:75` still `15 passed` | A future edit could send the PO to `CF402` and no gate would catch it. Not an acceptance criterion: AC 4 is proven by `test_po_skill_plan_approval.py:101` and `test_execute_request_usecase.py:611` |
| AC 2's "head is the commit the record covers" is live-only | `TC-8.2-02` `sha-is-head`, NOT RUN | A unit test cannot see a real PR head; recorded, not a defect of the code |
| `TC-8.2-01`/`-02` defer cleanup to the next case | stated in each case | Accepted: one `start` serves all three, per the plan |

Suggested follow-up, outside this verifier's resources: add `` `CF401` `` as a phrase the DM test asserts
inside the moved-head sentence, so mutation (c) fails.
