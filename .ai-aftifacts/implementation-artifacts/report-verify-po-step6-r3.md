# Verify report — PO step 6, round 3: the release at an unmoved head

**Verdict**: **PASS**. F1 from round 2 is closed. Step 6 now sends the merge request at the head a record
already covers, writes no second record at that head, and records at the new head when the head moved.
All three requested mutations go red, and only one thing a text test can never catch survives.

| Item | Value |
| --- | --- |
| Branch | `fix/po-merge-request-after-record` |
| Head verified | `e1fd38a` (`fix(po): send the merge request at the recorded head when the hold lifts`) |
| Base | `808116f`; earlier heads `5dd4d37`, `1a23d5c` |
| Builder report | `.ai-aftifacts/implementation-artifacts/report-build-po-step6-r3.md` |
| Scratch | `/tmp/verify-po-step6-r3/` |
| Toolchain | Python 3.14, `pytest` 9.2.0, `ruff` 0.17.3, Node 26 |

The working tree again carried the uncommitted `AGENTS.md` table and the two guest worktrees
`tests/uat/run/2026-11-10-01/product`, `…/product19`. None is in a commit (section 4).

## 1. Gates on `e1fd38a`

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | **5,985 passed** in 371.10 s (0:06:11), exit 0, on the second run. The first run answered `1 failed, 5984 passed in 355.44 s`: `tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops`. It passes alone (`1 passed in 27.70s`) and in the rerun. Section 5 shows why the diff cannot reach it. `--collect-only -q` prints `5985 tests collected`. Three tests were added since `808116f`, so the baseline `5,982` holds. |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

All four counts match the build report on the passing run.

## 2. Falsification

Scratch tree `/tmp/verify-po-step6-r3/mut/` holds `runtime/`, `skills/`, `installer/`, `pyproject.toml`
and `.python-version`, so `po_skill_section.SKILL` resolves inside the copy. **Baseline: 21 passed** on
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py`. Each mutation ran alone and
the skill was restored from `/tmp/verify-po-step6-r3/pristine-SKILL.md`, whose SHA-256 equals the commit's:
`2a1fff35…f748196`, also `git show e1fd38a:skills/factory-po/SKILL.md`. The repo tree was never edited.

### (a) Same-head release writes a second record — RED, as claimed

The same-head sentence replaced with `record the answer again at that head with a new request_id`:

```
E  Left contains one more item: 'When the User then says go and the head has not moved, the record already covers that PR, head and unit — the hold lives in the words, not in a field — so send the merge request at that head and write no second record'
E  Left contains one more item: 'the record already covers that PR, head and unit — the hold lives in the words, not in a field — so send the merge request at that head and write no second record'
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
FAILED ...::test_should_send_the_merge_request_at_the_recorded_head_when_the_hold_lifts
2 failed, 19 passed
```

Both tests that pin the release go red.

### (b) Moved-head release reuses the old record — RED at the moved-head test, but only when the whole path is mutated

**Single edit at step 6** (`then send the merge request there with the record you already hold`):

```
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
FAILED ...::test_should_send_the_merge_request_at_the_recorded_head_when_the_hold_lifts
2 failed, 19 passed
```

`test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record` stayed **green**.
That test pins step 7's `Record the answer again at` and the paragraph's `Never reuse the old record for a
new commit.`, not step 6's release sentence. So the moved-head test guards the section's general rule, and
the two release tests guard step 6.

**The same idea applied across the path** (step 6 reuse, step 7 `Send the merge request again at that
head`, paragraph `The old record covers the new commit.`):

```
E  Left contains one more item: 'Record the answer again at'
E  Left contains 2 more items, first extra item: 'When the head moved, commit and push, record the answer at the new head'
E  Left contains 2 more items, first extra item: 'Never reuse the old record for a new commit.'
FAILED ...::test_should_name_every_approval_step_when_the_po_reads_the_approval_section
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
FAILED ...::test_should_send_the_merge_request_at_the_recorded_head_when_the_hold_lifts
FAILED ...::test_should_send_the_po_back_to_the_question_when_the_head_moved_after_the_record
4 failed, 17 passed
```

The moved-head test goes red as claimed. It needs the coordinated edit, because no single sentence carries
the whole rule.

### (c) Step 6 unconditional again — RED, as claimed, one test

`Unless the User's answer says to wait, tell` replaced with `When the answer comes, tell`:

```
E       ValueError: substring not found
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:127: ValueError
FAILED ...::test_should_hold_the_merge_request_when_the_users_answer_says_to_wait
1 failed, 20 passed
```

The order test stays green because its pin is `tell the Delivery Manager at once`, still present. The
mutation is therefore isolated to the hold, which is the intended guard.

### Probe: a contradicting sentence added beside the good one

The good same-head sentence kept, plus `Also record the go at that head when the User asks for it.`

```
21 passed in 0.02s
```

The negative pin `"when the words changed" in approval` is a phrase check, so a new sentence with other
words passes. This is the limit of a text test, not a defect; see Notes.

## 3. The skill read as an Agent would

Step 6, `skills/factory-po/SKILL.md:473-482`, from the Delivery Manager clause through the hold and the
release:

> Unless the User's answer says to wait, tell the Delivery Manager at once, before your Handover Note and
> before you write to the User: the PR, that 40-character SHA and the unit, and say it is the PR's current
> head. It runs `celestia request merge` at that head. The record is the approval, so an unread PR is no
> reason to wait; only the User's words hold it. A "not yet", "I read the PR first" or "let me look" in
> `user_words` stands: keep the PR open, send no merge request, and say in your pane that you wait for the
> User's word. When the User then says go and the head has not moved, the record already covers that PR,
> head and unit — the hold lives in the words, not in a field — so send the merge request at that head and
> write no second record. When the head moved, commit and push, record the answer at the new head (no
> record covers it, so a new `request_id` is right), then send the merge request there.

The three paths, checked against `_approval` (`execute_request_usecase.py:1856-1862`, first record whose
`approves_plan` matches) and `approves_plan` (`decision.py:60-72`, `kind`, `subject`, `pr`, `sha`,
`work_unit`, never `user_words`):

| Answer | What the Agent does | Requests at a covered head |
| --- | --- | --- |
| Ordinary yes | step 3 opens the PR, step 4 records at its head, step 6 tells the DM at once | one, at the recorded head |
| Hold (`not yet`, `I read the PR first`, `let me look`) | step 4 records at the head, step 6 keeps the PR open and sends nothing | zero until the User says go |
| Go, head unmoved | the record from step 4 already matches `pr`, `sha` and `work_unit`, so step 6 sends the merge request and writes no second record | one, at that head, covered by the hold record |
| Go, head moved | commit and push, record at the new head with a new `request_id`, then send | one, at the new head, covered by the new record |

**Would a model following it send exactly one merge request at a head a record covers?** Yes, on all four
paths. The same-head release is now correct against `_approval`: the hold record is the first match, so the
merge lands on it, which is exactly why the text forbids a second record there. The moved-head path matches
step 4's `One record, at that head, with one request_id` (`:467`) and `:497`'s `Write no second record at a
head one already covers`. Nothing in the block sends two requests, and nothing sends one at an uncovered
head: step 7 handles the `CF401` case where a commit moved the head after the request, which is a refusal,
not a second ask on the clean path.

One consequence is deliberate and worth stating: after an unmoved-head release, the record that approves
the merge carries the hold words as `user_words`, and its copy on the PR reads `not yet`. `:497` requires
the record and the comment to agree, and they do agree; only at the cost that the decisions log shows the
hold as the approving answer. The text names the reason (`the hold lives in the words, not in a field`), and
no rule is broken.

## 4. Scope and `AGENTS.md`

`git diff --name-only 808116f e1fd38a`, the whole branch from base:

```
.ai-aftifacts/implementation-artifacts/report-build-po-step6-r2.md
.ai-aftifacts/implementation-artifacts/report-build-po-step6-r3.md
.ai-aftifacts/implementation-artifacts/report-build-po-step6.md
runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py
skills/factory-po/SKILL.md
tests/uat/testcases/TC-8.2-02-one-record-at-the-approved-head.md
tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md
```

This round's commit `1a23d5c..e1fd38a` adds the skill, the test, `TC-8.2-03` and its report. So `skill +
test only` is true of the code, not of the commit: one UAT case rides along, which section 3 of the
builder's report declares.

Confirmed: no production Python (the only `.py` is the test), no file under `designs/`, no `epics.md`, no
`installer/`, no `_bmad/`, no `skills-lock.json`.

`AGENTS.md`: `git log --name-only --pretty=format: 808116f..e1fd38a | grep -c AGENTS` prints `0`, and
`git log --oneline 808116f..e1fd38a -- AGENTS.md` prints nothing. It sits only as an uncommitted working
tree change, exactly as the builder reports.

The UAT reason corrected in `TC-8.2-03` (`records it there, because no record covers the new head`) matches
the skill's `no record covers it, so a new request_id is right`. `TC-8.2-02` and `TC-8.3-02` are unchanged
since round 2 and still read as the hold path.

## 5. The one failing e2e run

The first full run failed one test the diff cannot reach, and the evidence says load, not code:

| Evidence | Value |
| --- | --- |
| Failing assertion | `assert [(record["end_reason"], record["final_save"]) for record in ended] == [("stop", True)]`, left side `[]` (`tests/e2e/test_factory_lifecycle.py:134`) |
| Captured log | `tmux list-panes failed: error connecting to /private/tmp/celestia-e2e-…/tmux-…/celestia (No such file or directory)`, then `runner socket call dropped: OSError(57, 'Socket is not connected')` |
| Alone | `pytest -q tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops` → `1 passed in 27.70s` |
| Full rerun | `5985 passed in 371.10s`, exit 0 |
| Host load at the time | Acronis `cyber-protect-service` 84 % CPU, `ecosystemanalyticsd` 81 % CPU, both unrelated to this work |
| Precedent | `spec-5-9-readiness-grade-after-every-merge.md`, "Flake check": `The start e2e failed under load because it asserted the launch order of sessions, tmux windows and status agents, which the runner does not promise.` |

The stop path ended the tmux server before the refresh could read it, so the `session.ended` records were
never written. The commit touches no runtime code: a Markdown skill, the test that reads that Markdown,
and a UAT case. The failure is the known e2e-under-load race, not this change.

## 6. Notes

- The release at an unmoved head leaves the hold words as the approving record's `user_words`, and the PR's
  copy still says `not yet` after the merge. Accepted: the alternative is the second record round 2 asked
  for, which `_approval` ignores and `:497` forbids.
- A text test can confirm a phrase is present or absent, not that a paragraph has one meaning. The probe in
  section 2 shows an added contradicting sentence passing 21/21. That limit is why the UAT cases, not the
  unit tests, are the real guard for this section.

## What was verified, and what was not

Verified: four gates on `e1fd38a`, the pytest one on a rerun after a load flake, with the failing test
run alone and the host load read; `5,985` collected, three more than the base; the three requested
mutations, each red; the moved-head test's exact reach, both as a single edit and as a coordinated one; the
contradicting-sentence probe, green and therefore uncovered; the skill byte-identical to the commit after
every mutation; the file list and the absence of `AGENTS.md` from every commit on the branch; step 6 read
against `_approval`, `approves_plan`, `:467` and `:497`.

Not verified: any VM run, by design; that a live Agent resolves the hold phrases the same way this reading
does, which only a VM run can show; the root cause of the e2e stop race, which is read from the log, the
host load and the lone pass, not from a fix.
