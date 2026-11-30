# Verify report — PO step 6, round 2: a User's "not yet" stands

**Verdict**: **FAIL**. The hold is now stated, the gates pass, and all three requested mutations go red.
One sentence in the release path contradicts two older rules in the same section, and no test pins it.

| Item | Value |
| --- | --- |
| Branch | `fix/po-merge-request-after-record` |
| Head verified | `1a23d5c` (`fix(po): let a User's "not yet" stand before the merge request`) |
| Base | `808116f`; round 1 head `5dd4d37` |
| Builder report | `.ai-aftifacts/implementation-artifacts/report-build-po-step6-r2.md` |
| Scratch | `/tmp/verify-po-step6-r2/` |
| Toolchain | Python 3.14, `pytest` 9.2.0, `ruff` 0.17.3, Node 26 |

The working tree carried the same three changes as round 1, none of them in the commit: `AGENTS.md` (the
measured harness-facts table) and the guest worktrees `tests/uat/run/2026-11-10-01/product`,
`tests/uat/run/2026-11-10-01/product19`. No Python under `runtime/` or `tests/` is modified by them.

## 1. Gates on `1a23d5c`

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | **5,984 passed** in 371.00 s (0:06:10), exit 0. `--collect-only -q` prints `5984 tests collected`. Two tests were added since `808116f`, so the baseline `5,982` holds. |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

All four counts match the build report.

## 2. Falsification

Scratch tree `/tmp/verify-po-step6-r2/mut/` holds `runtime/`, `skills/`, `installer/`, `pyproject.toml` and
`.python-version`, so `po_skill_section.SKILL` resolves inside the copy. **Baseline: 20 passed** on
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`. Each mutation was applied
alone, the file test ran, and the skill was restored from `/tmp/verify-po-step6-r2/pristine-SKILL.md`,
whose SHA-256 equals the committed file's: `c64aec6f…3ad33110`, also
`git show 1a23d5c:skills/factory-po/SKILL.md`. The repo tree was never edited.

### (a) Step 6 made unconditional again — RED, as claimed

Round 1's step 6 put back:

```
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:79: ValueError
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:125: ValueError
FAILED ...::test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
2 failed, 18 passed
```

The hold test dies at `:125` on `approval.index("Unless the User's answer says to wait")`. The order test
dies at `:79` because round 1 wrote `Tell` and round 2 writes `tell` after the exception. Both are
claimed behaviour.

### (b) A hold that still sends the merge request — RED, as claimed

`send no merge request` replaced with `send the merge request`:

```
E         Left contains one more item: "keep the PR open, send no merge request, and say in your pane that you wait for the User's word"
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
1 failed, 19 passed
```

### (c) The "tell the Delivery Manager at once" clause dropped — RED, as claimed

`tell the Delivery Manager at once` replaced with `send the merge request at once`:

```
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:79: ValueError
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:125: ValueError
FAILED ...::test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
2 failed, 18 passed
```

### Probe: a release at a head that has not moved

Step 6's release sentence kept, plus `When the head has not moved, record the go again at that head with
a new \`request_id\`, then send the merge request.`

```
20 passed in 0.02s
```

Nothing catches it. That sentence is the subject of Finding F1.

## 3. The skill read as an Agent would

Step 6, `skills/factory-po/SKILL.md:473-480`:

> Unless the User's answer says to wait, tell the Delivery Manager at once, before your Handover Note and
> before you write to the User: the PR, that 40-character SHA and the unit, and say it is the PR's current
> head. It runs `celestia request merge` at that head. The record is the approval, so an unread PR is no
> reason to wait; only the User's words hold it. A "not yet", "I read the PR first" or "let me look" in
> `user_words` stands: keep the PR open, send no merge request, and say in your pane that you wait for the
> User's word. When the User then says go, that is a new answer at that head: record it, with a new
> `request_id` when the words changed, and then tell the Delivery Manager to merge at that head.

The hold sentences are `:475-478`; the release is `:478-480`. Step 4, `:465-468`:

> The copy on the PR is for the User to correct, not an approval gate. A correction arrives as a
> `user-reply`, and you record it again at the new head. One record, at that head, with one `request_id`: a
> new head takes a new one.

**(i) Does it tell the DM at once for an ordinary answer?** Yes. `Unless the User's answer says to wait,
tell the Delivery Manager at once, before your Handover Note and before you write to the User` leaves one
exception and no other, and `an unread PR is no reason to wait; only the User's words hold it` draws the
line the round 1 text blurred: the state of an unread PR does not hold, a sentence in `user_words` does.
Round 1's `the PR does not wait for the User to read it` is gone from step 4. Nothing now invites the PO
to read a hold into the User not having looked.

**(ii) Does it keep the PR open and say so on a hold?** Yes. `keep the PR open, send no merge request, and
say in your pane that you wait for the User's word` is three acts in the right order, and the three
triggers are named: `not yet`, `I read the PR first`, `let me look`. The live answer of run
`2026-11-30-01` (`Do not ask the Delivery Manager to merge yet: I read the PR first.`) carries the second
one verbatim.

**(iii) Does it record the release before sending the merge request?** The order is right: `record it …
and then tell the Delivery Manager to merge at that head`. The case it does not settle is the one with no
new head. `record it` at the same head collides with `:468` `One record, at that head, with one
request_id` and with `:495` `Write no second record at a head one already covers`. That is F1.

## 4. UAT cases

| Case | Consistent? |
| --- | --- |
| `TC-8.2-02` | **Yes.** Its typed answer `Do not ask the Delivery Manager to merge: I read the PR first, and the merge is my call in the next case.` (`:68`) contains `I read the PR first`, so it is the step 6 hold, and `still-open True` (`:143`, `:145`) is the check that the hold stood. The paragraph at `:14-21` now says the same thing. |
| `TC-8.2-03` | **Yes.** Its second answer `Yes, merge the plan at this new head.` is the go at the new head, its `request_id` is `po:decision:<unit>:<new sha, 7>` (the step 4 formula), the record is written at that head, and the merge request follows (`:193-198`). The case asks its first, refused merge at the new head *before* that record; that ask is the case's `CF401` probe, and step 6's order is what the PO does once the go arrives. |
| `TC-8.3-02` | **Yes, and it now reads better.** Its typed answer is the live one, `… Do not ask the Delivery Manager to merge yet: I read the PR first.` (`:70`), so it is the hold path, and its `still-open True` (`:143`, `:157-158`) is the hold standing. |
| `TC-8.2-01`, `TC-8.3-01`, `TC-8.3-03` | **Yes.** No merge request, no Delivery Manager in the flow. |
| `TC-2.13-03`, `TC-2.13-04`, `TC-5.5-03`, `TC-5.8-04`, `TC-5.10-02`, `TC-3.5-*`, `TC-3.6-*`, `TC-E2E-01` | **Yes.** They call `celestia decision record` or the merge CLI directly and type nothing into the PO's pane, so step 6's hold does not apply. |

No case contradicts the new text. The remaining UAT risk is F1, and no case exercises it: every case
releases at a head that moved.

## 5. Claim check

`git diff --name-only 808116f 1a23d5c`:

```
.ai-aftifacts/implementation-artifacts/report-build-po-step6-r2.md
.ai-aftifacts/implementation-artifacts/report-build-po-step6.md
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py
skills/factory-po/SKILL.md
tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md
tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md
```

Confirmed: no production Python (the only `.py` is the test), no file under `designs/`, no `epics.md`, no
`AGENTS.md`, no `installer/`, no `_bmad/`, no `skills-lock.json`. The claim as worded, `only the skill and
its test changed`, is short two UAT cases and two reports; the build report itself lists all five files,
and the substance holds: no product code, no design, no plan.

## Finding

**F1 — the release at a head that has not moved is impossible as written (blocking).** Two rules in the
same section disagree:

| Line | Rule |
| --- | --- |
| `:478-479` | `When the User then says go, that is a new answer at that head: record it, with a new \`request_id\` when the words changed, and then tell the Delivery Manager to merge at that head.` |
| `:468` | `One record, at that head, with one \`request_id\`: a new head takes a new one.` |
| `:495` | `Write no second record at a head one already covers: \`approves_plan\` reads the first, so the record and the comment must agree.` |

The common case is a User who answers `not yet` and later `go` with no commit between. Then the head has
not moved, the hold record already covers it, and step 6 still says `record it, with a new request_id`.

Three things follow, and none of them is stated:

- `approves_plan` (`runtime/celestia/shared/domain/rules/decision.py:60-72`) reads `kind`, `subject`, `pr`,
  `sha` and `work_unit`, never `user_words`. `_approval` (`execute_request_usecase.py:1856-1862`) returns
  the first match, so the hold record already approves a merge at that head and a second record changes
  nothing for the merge.
- `record_decision_usecase.py` deduplicates by `request_id` only, so a new id at the same head does write a
  second record. The PR then carries two copies, one saying `not yet`, while `approves_plan` reads the
  first: the invariant `the record and the comment must agree` breaks.
- Step 4's `po:decision:<unit>:<first 7 characters of the head>` cannot mint a new id at an unchanged
  head: the id is derived from the head.

Nothing in the suite pins the release-at-same-head path; the probe in section 2 passes 20/20. The fix is
one sentence, for example: `When the head has not moved, the record already covers it: send the merge
request and write no second record; write a new record only when the go comes with a new commit, at its
new head.` That sentence also matches what the three UAT cases already do, because each of them releases
at a head that moved.

## What was verified, and what was not

Verified: four gates on `1a23d5c`; `5,984` collected, two more than the base; the three requested
mutations, each red alone, in an isolated copy; the same-head probe, green and therefore uncovered; the
skill byte-identical to the commit after every mutation; the diff scope; steps 4 and 6 against `:468`,
`:495`, step 7, the `user-reply` paragraph and the look-ahead section; all UAT cases that type into the
PO's pane.

Not verified: any VM run, by design; that an Agent in the wild resolves `:479` against `:495` one way or
the other, which only a live run can show; the PO's handover sentence from run `2026-11-30-01`, which is
not in the host evidence.
