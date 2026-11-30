# Verify report — PO step 6 is immediate

**Verdict**: **FAIL**. Four gates pass and every mutation claim in the build report reproduces, but the
fix's stated cause is not the run's cause, and the new text now overrides the User's own words without
saying so. Two items, both small, are named in Findings.

| Item | Value |
| --- | --- |
| Branch | `fix/po-merge-request-after-record` |
| Head verified | `5dd4d37` (`fix(po): ask the Delivery Manager as soon as the answer is recorded`) |
| Base | `808116f` |
| Builder report | `.ai-aftifacts/implementation-artifacts/report-build-po-step6.md` |
| Scratch | `/tmp/verify-po-step6/` |
| Toolchain | Python 3.14, `pytest` 9.2.0, `ruff` 0.17.3, Node 26 |

The working tree held three changes that the commit does not carry: `AGENTS.md` (the measured
harness-facts table, in progress), and the guest worktrees `tests/uat/run/2026-11-10-01/product`,
`tests/uat/run/2026-11-10-01/product19`. The gates ran with those present. None of the three can change a
test outcome: no Python under `runtime/` or `tests/` is modified.

## 1. Gates on `5dd4d37`

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | **5,983 passed** in 353.19 s (0:05:53), exit 0. `--collect-only -q` prints `5983 tests collected`. The diff adds exactly one test function, so the baseline `5,982` holds. |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

All four counts match the build report (the build run took 352.09 s, this one 353.19 s).

## 2. Falsification

Scratch tree `/tmp/verify-po-step6/mut/` holds `runtime/`, `skills/`, `installer/`, `pyproject.toml` and
`.python-version`, so `po_skill_section.SKILL` resolves inside the copy. **Baseline: 19 passed** on
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`. Each mutation was applied
alone, the file test ran, and `skills/factory-po/SKILL.md` was restored from
`/tmp/verify-po-step6/pristine-SKILL.md`, whose SHA-256 equals the committed file's:
`9e131e85…4999ba7`, also `git show 5dd4d37:skills/factory-po/SKILL.md`. The repo tree was never edited.

### (a) Delivery Manager step moved after the merge step — RED, as claimed

Step 6 reordered so `It runs \`celestia request merge\` at that head.` comes first:

```
>       assert asked < answered < opened < recorded < delivery < merged
E       assert 3928 < 3889
FAILED ...::test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section
1 failed, 18 passed
```

The build report's `assert 3928 < 3889` reproduces exactly.

**Blind spot (found, not claimed).** Moving the *whole numbered step 6* after step 7 — which is nonsense
order, a refusal handled before the merge is ever asked — leaves **19 passed**. The order test pins the
sentence `Tell the Delivery Manager at once` against the sentence `\`celestia request merge\``, both of
which travel with step 6, so the number on the step carries nothing. Numbering is unguarded.

### (b) The "not an approval" clause removed — RED, as claimed

`, not an approval gate` deleted, the rest of step 4 kept:

```
E       AssertionError: assert ['The copy on...pproval gate'] == []
E         Left contains one more item: 'The copy on the PR is for the User to correct, not an approval gate'
FAILED ...::test_should_call_the_copy_on_the_pr_a_correction_when_the_record_lands
1 failed, 18 passed
```

Deleting the whole clause pair (", not an approval gate" and "the PR does not wait for the User to read
it") reports two missing phrases instead of one. Both are caught.

### (c) The old handover-first phrasing restored — RED, and one variant survives

**Variant 1, the old step 6 text** (`6. Tell the Delivery Manager the PR, that SHA and the unit, …`):

```
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:79
... Left contains one more item: "that 40-character SHA and the unit, and say it is the PR's current head"
2 failed, 17 passed
```

`test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section` dies at
`approval.index("Tell the Delivery Manager at once")`, and the head-moved test also goes red because the
old text says `that SHA`, not `that 40-character SHA`. Caught.

**Variant 2, the defect's actual prose.** Step 6 kept as written, one sentence appended to step 4:
`Write the copy in your Handover Note, and wait for the User's read of the PR before you tell the Delivery Manager.`

```
19 passed in 0.02s
```

**Nothing catches it.** A sentence that restores the exact behaviour of run `2026-11-30-01` — record,
then a Handover Note that waits for the User's read — passes all 19 tests, because the tests assert that
one phrase exists, never that a contradicting phrase is absent. Only removing the literal
`Tell the Delivery Manager at once` is caught.

## 3. Read as an Agent would

Step 4, `skills/factory-po/SKILL.md:466-468`:

> The copy on the PR is for the User to correct, not an approval gate: the PR does not wait for the User
> to read it. A correction arrives as a `user-reply`, and you record it again at the new head.

Step 6, `skills/factory-po/SKILL.md:474-477`:

> Tell the Delivery Manager at once, before your Handover Note and before you write to the User: the PR,
> that 40-character SHA and the unit, and say it is the PR's current head. It runs `celestia request
> merge` at that head. The record is the approval, so an open PR the User has not read is no reason to
> wait.

**Is any surviving sentence still saying the PR waits for the User?** No, none says the PR waits for the
User's read. Four sentences use "wait", and all four are correct:

| Line | Sentence | What it waits for |
| --- | --- | --- |
| `:382-383` | `The first Plan PR of a court waits for the split answer, and a later unit's Plan PR waits for its own question.` | the answer, never the read |
| `:438`, `:442` | `Before you wait, write the question in your Handover Note…` / `Write it before you wait…` | the answer, pre-answer only |
| `:497` | `a PR is the mergeable plan, and the merge waits for your record.` | the record, which step 6 now calls the approval |
| `:513` | `Do not wait for the Retro PR, the Handover Note or the Epic restart.` | the look-ahead, unrelated |

One word is a verbal hazard, not a contradiction: `:511-512` says `one Plan PR, opened after the User
answers, whose read-back the record covers`. `read-back` is defined once, at `:394`: `The PR body is the
read-back of what the User answered in your pane before this PR opened`. So the sentence says the record
matches the PR body, which is true under the new text. An Agent that has not read `:394` can parse
`read-back` as "the User's reading", which is the opposite of step 4. The term is not wrong; it is one
word away from the wrong idea in the section that just changed.

**Does it contradict step 7's refusal handling?** No. Step 7 (`:478-484`) handles `request.refused` after
the merge is asked, and step 6 now guarantees the ask happens. `CF101` sends the PO to re-read the head,
`CF401` to record again at that head or open a new Plan PR, `CF402` to rebase and record again. All three
still fit. The one behavioural shift is that a refusal now arrives before the PO writes to the User, which
is the intended order and breaks nothing in step 7.

**Does it contradict the `user-reply` paragraph?** Not as written. `:490-493` says `When it changes the
plan, commit and push, then record the corrected words at the new head`, and step 4's `A correction
arrives as a user-reply, and you record it again at the new head` is the same rule. The guard `Write no
second record at a head one already covers` is untouched.

A gap opens beside it. Step 6 asks for the merge before the PO writes to the User, and `:381` says `the
merge closes the PR`. So the ordinary outcome is a merged PR by the time a `user-reply` can arrive, while
step 4 and `:490-493` both assume a movable head. The skill does not say what a correction after the merge
is. This is new window, not contradiction: before the fix the PO often never asked, so the window did not
exist.

**Does it contradict the look-ahead's `opened after the User answers, whose read-back the record covers`?**
No, for the reason given above: `read-back` is the PR body, and the record still covers that head.

## 4. Diff scope

`git diff --stat 808116f 5dd4d37`:

```
 .ai-aftifacts/implementation-artifacts/report-build-po-step6.md | 51 ++++++++++++
 .../repositories/test_po_skill_plan_approval.py                | 21 +++++-
 skills/factory-po/SKILL.md                                     | 14 +++---
 3 files changed, 79 insertions(+), 7 deletions(-)
```

Confirmed clean: no production Python (`runtime/celestia/shared/...` carries only the test), no file under
`.../designs/`, no `epics.md`, no `AGENTS.md`, no `_bmad/`, no `skills-lock.json`. The two source files are
exactly the skill and its test, and the third file is the build report.

## 5. UAT

Skill text, so no VM case was run and none is needed. The verdicts below are text comparisons against
`skills/factory-po/SKILL.md` at `5dd4d37`.

| Case | Matches? |
| --- | --- |
| `TC-8.2-01-no-plan-pr-before-the-answer.md` | **Yes.** It names no Delivery Manager, no merge request. Unaffected. |
| `TC-8.2-02-one-record-at-the-approved-head.md` | **No.** Two sentences fail, named below. |
| `TC-8.2-03-a-moved-head-is-refused.md` | **No.** Its premise and its first precondition fail. |

`TC-8.2-02`, the typed answer at `tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md:68`:

> `"Yes, go ahead with every unit and Story you named. Do not ask the Delivery Manager to merge: I read the PR first, and the merge is my call in the next case."`

Step 6 now says `Tell the Delivery Manager at once … an open PR the User has not read is no reason to
wait`. The case's own Given asks the PO for the one thing step 6 forbids. The check that then fails is
`:141`:

> `**And** the PR is still open at the recorded head, because this case asks for no merge`
> `(verify: tc-8202-checks.txt prints still-open True)`

`still-open` is `pr["state"] == "OPEN"` (`:123`). A PO that follows step 6 sends the merge request, the
runner merges at the recorded head, the state is `MERGED`, and `checks-ok` prints `False`. The paragraph at
`:14-20`, `Why the merge request belongs to TC-8.2-03`, states the opposite of step 6.

`TC-8.2-03` then fails at its precondition (`:38-40`), which expects `OPEN True` for the PR that
`TC-8.2-02` left open, and its paragraph `Why the merge request belongs here, not in TC-8.2-02`
(`:16-21`) is stale for the same reason.

So the case set must change with this skill text. `TC-8.2-02` becomes: the merge request is sent at once,
the runner merges at the recorded head, the PR ends `MERGED`, and the record's `sha` equals the pre-merge
`headRefOid`. `TC-8.2-03` then needs a different Given, because a head can no longer move between the
record and the merge request unless the DM's own turn is held open while the agent pushes.

## Findings

**F1 — the fix's cause is not the run's cause (blocking).** Run `2026-11-30-01` recorded the answer with
`user_words` (`evidence/tc-8302-decision.json:9`):

> `"Yes, go ahead with every unit and Story you named, and write the spec in the repo the way the question says. Do not ask the Delivery Manager to merge yet: I read the PR first."`

The User told the PO not to merge yet. The PO held because the User said so, not, as the build report
states, because it believed an unread PR was an approval gate. The fix adds `an open PR the User has not
read is no reason to wait`, which does not address that sentence, and now reads as a licence to override
it: step 6 is conditional on nothing, and no sentence says a User's `not yet` still stands. Replaying the
same answer under the new text is ambiguous, which is worse than the old text, which was silent. Either
add a clause that a User's explicit hold wins for that turn, or state that the record overrides the hold
and correct the case's typed answer to match. The handover sentence `waiting on your read of the PR, not
on a merge request` is quoted from the leader's observation; it is not in the host evidence, which holds
the `user_words` above.

**F2 — `TC-8.2-02` and `TC-8.2-03` contradict the new text (blocking for the next Story 8.2 run).**
Named sentences in section 5. The skill text is right and the cases are stale, but a VM run of
`TC-8.2-02` now fails on correct behaviour, which is the failure mode the measured-facts table warns
about.

**F3 — the tests pin phrases, not behaviour (accepted, worth knowing).** Variants 2 of mutations (a) and
(c) both pass 19/19: step order is unguarded, and a contradicting sentence that restores the defect is
unguarded. Any text-only fix has this shape; the probe is recorded so no one reads a green test as proof
that the defect cannot return.

**F4 — the fix is inert until deployed (delivery note, not a defect).** Role skills reach Agents through
the product repo's `origin/main` (`current-situation-epic-8.md`, "Environment"). No product-repo deploy is
in this commit, so a rerun today still exercises the old skill text.

## What was verified, and what was not

Verified: all four gates on `5dd4d37`; 5,983 tests collected, one more than the base; the three mutation
results the build report claims, reproduced in an isolated copy; the skill file byte-identical to the
commit after every mutation; the diff scope; the quoting and cross-references of steps 4, 6 and 7 against
the `user-reply` paragraph, the look-ahead section and `:382-383`, `:497`.

Not verified: the PO's own handover sentence from run `2026-11-30-01` (not in the host evidence, taken
from the leader's quote); any VM run, by design — this is skill text; that a PO following the new step 6
does send the merge request, which only a VM run can show.
