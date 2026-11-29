# Edge Cases Hunter — Story 8.2, round 1

Lens: `edge-cases-hunter` (bmad-code-review). Model `deepseek-v4.1-flash`, effort high.
Scope: `git diff 81a3a61..6fcce09` on `feat/8-2-po-asks-first`. Read only, no edits.

## What I read

- `skills/factory-po/SKILL.md` lines 62-69, 368-455 whole.
- `skills/factory-delivery-manager/SKILL.md` lines 300-335.
- The code each new sentence reaches: `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:710-765` (`_merge_plan`), `:1848-1868` (`_check_pr`, `_approval`), `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:70-72`, `runtime/celestia/shared/domain/rules/decision.py:60-92`, `runtime/celestia/shared/domain/rules/agent_command_catalog.py` (`celestia decision record` schema), `runtime/celestia/shared/domain/rules/doorbell.py:38-55`.
- The three new UAT cases and the two new prose tests.

## The six corners

| Corner | New text answers it? | Sentence that decides |
| --- | --- | --- |
| Answers across two messages, or something other than yes | No | PO `:407-409` "record nothing until the User answers in plain words" |
| User answers, then the PO's own commit moves the head | Partly: names the wrong code | PO `:425` and DM `:328-330` name `CF401` |
| A second split in the same court | No | PO `:441-443` "so the Labs do not sit idle" |
| PO restarts mid-question | No | PO `:409-410` "Repeat the question in your Handover Note" |
| DM asks for a merge before the record exists | Handled for the refusal, not for a never-asked question | DM `:324-325` |
| PR already exists from an earlier attempt | No | PO `:411-412` "then open the Plan PR" |
| `decision record` fails | No | PO `:414-418` has no failure branch |

## Findings

### E1 — HIGH — any non-yes answer is read as consent

`skills/factory-po/SKILL.md:407-409`

> "write one question … that names every work unit and Story you will write, and stop. Open no Plan PR,
> send the Delivery Manager nothing and record nothing until the User answers in plain words."

The condition is *answers*, not *agrees*. A "no", a "wait", a "not epic-10", or a partial yes ("epic-9
yes, epic-10 is wrong") passes the gate, and step 2 (`:411`) writes, pushes and opens the PR. The
question is one call for *every* work unit, so a partial answer is the likely answer. Nothing reads the
answer against the question before acting.

Fix: after the answer, split it by work unit. Open the PR only for the units the User named as agreed;
restate the rest in the pane and wait again. Say the sentence: "An answer that refuses or changes a unit
is not an approval of that unit."

### E2 — HIGH — a moved head does not answer `CF401` when the DM asks at the recorded SHA

`skills/factory-po/SKILL.md:425`, `skills/factory-delivery-manager/SKILL.md:328-330`

> "When the PR head moves after the record, the merge refuses `CF401`."

Wrong code on the path both skills describe. DM `:314-317` tells it to ask with "the `pr`, that `sha`",
and PO `:419` names "the PR, the SHA and the unit" — that SHA is the recorded one. `_merge_plan` calls
`_check_pr` (`execute_request_usecase.py:730`) before `_approval` (`:743`):

```python
def _check_pr(self, state: PullRequestState, sha: str) -> None:
    if state.head_sha != sha:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"PR {state.number} is at … not at the approved …")
```

`INPUT_INVALID` is `CF101`. `CF401` appears only when the merge asks at the **new** head and the record
covers the **old** one, which is exactly what `tests/uat/testcases/TC-8.2-03-a-moved-head-is-refused.md`
does (`--sha "$NEW_SHA"`). So the delivered path answers `CF101`, and the DM's refusal list (`:324-332`)
has no `CF101` branch: it reads an input error and has no remedy.

Fix: name both codes and the SHA that causes each. "A merge asked at the recorded SHA when the head
moved answers `CF101`; re-read the PR head, then record again at it. A merge asked at a head the record
does not cover answers `CF401`." Add `CF101` to the DM list with "re-read the PR head and send the PO
back to its question".

### E3 — HIGH — the look-ahead cannot keep the Labs busy, and nothing covers the miss

`skills/factory-po/SKILL.md:441-443`

> "finish its plan and ask the split question before the current unit ends, so the Labs do not sit idle
> (AD-20); the Plan PR opens after the User answers."

The new gate makes the promise unreachable. The plan cannot merge before the User answers, and PO
`:453-454` says a `claimed` move answers `CF413` and names `approved_by:` until then. A slow User at
unit end leaves every Lab idle, and no sentence says what the PO or the DM does with that refusal. The
DM skill has no `CF413`-naming-`approved_by` branch either (its `CF413` hits are `review_cycle`,
parked-Story cap and lab loop).

Fix: state the fallback in both skills. PO: "If the unit ends before the answer, say in your pane that
the next unit waits and name the question again." DM: "A claim that answers `CF413` and names
`approved_by:` waits; do not rescue it, and do not open an Escalation."

### E4 — HIGH — a restart loses the question from the pane, and Boot does not look for it

`skills/factory-po/SKILL.md:409-410` and `:432-434`

> "Repeat the question in your Handover Note, because a restart ends the session that holds the pane."

Only the note gets the text. No sentence tells the resumed session to print the question in the new pane,
and Boot (`:17-20`) reads the note without a check for an unanswered question. `celestia status` shows
nothing (correct per `:432`), so after one restart the question is visible only in a JSONL record. The
same pane is also replaced by idle compaction (D27; the restore text at `doorbell.py:38-55` reads the
handover or checkpoint), and the text never says write the note *before* you stop waiting.

Fix: "Before you stop, write a `checkpoint` handover that holds the question and the head. At Boot, when
the newest note holds a question no record answers, print it in your pane and stop again."

### E5 — HIGH — the read-back is no longer read before the merge (deletion)

Removed at `skills/factory-po/SKILL.md:401-405`.

Old step 1: "The User reads the read-back and comments on the PR. The runner's watch sends you one
`user-reply` item". The new order asks in the pane, opens the PR after the answer, records, then tells
the DM to merge (`:419`). The PR body is still "the read-back the User approves" (`:379-380`), but
nothing waits for the User to read it, and the correction path (`:429-430`) lands after the merge. The
User approves a question, never the document.

Fix: keep the new order and add the missing wait: step 4 waits for the User's `user-reply` on the PR (or
an explicit second yes) before it asks the DM. Otherwise say in the plan section that the read-back is
for the record only, so no reader assumes FR-5 still holds.

### E6 — MEDIUM-HIGH — an existing Plan PR keeps its old body, so "or is updated" covers the head only

`skills/factory-po/SKILL.md:411-412` and criterion 2's "or is updated" (`epics.md:2079`)

> "write and push the plan, then open the Plan PR as `### The Plan PR` says"

`open_pr_usecase.py:70-72` returns the open PR for the branch and writes nothing:

```python
existing = self._github.find_pr(request.branch)
if existing is not None:
    return PullRequestPresenter(existing.number, existing.url, base)
```

The push moves the head; the title and body stay from the earlier attempt. There is no `celestia pr edit`
in the catalogue. After a restart mid-flight, or after the pre-answer PR the Story is retiring, the User
sees the old read-back while the head holds a different plan.

Fix: "When `celestia pr open` answers a PR that already exists, post the new read-back as a comment on
that PR before step 3, and say in the comment that the body is the earlier attempt."

### E7 — MEDIUM — two open questions in one court

`skills/factory-po/SKILL.md:441-445`

> "the next unit's plan is due now: finish its plan and ask the split question"

No sentence limits the PO to one open question. A second unit ringing while the first question waits
puts two questions in the pane, and the record's `question` field (`:415`) is the only thing that says
which unit the User's "yes" approved. `approves_plan` checks the unit, not the words, so a wrong
pairing merges the wrong unit.

Fix: "Hold one question at a time. Name each question with its unit id, and while one waits, the next
plan waits too."

### E8 — MEDIUM — a correction that changes the plan has two rules and no order

`skills/factory-po/SKILL.md:425-427` against `:429-430`

> "ask the User again when the new commit holds more than the User read" … "Read it, then record the
> corrected words at once, at the same head."

A `user-reply` that adds a Story needs a commit, so the head moves. Rule `:430` records at the old head,
which approves nothing; rule `:426` says ask again. The two sentences fire on the same input.

Fix: "When the corrected words change the plan, commit, push, ask again, then record at the new head.
When they change only the wording, record at once at the same head."

### E9 — MEDIUM — the record call has no failure branch, and "as shown on the PR" invites a short SHA

`skills/factory-po/SKILL.md:414-418`

> "`sha` (its head commit AS SHOWN ON THE PR)"

The schema wants 40 hex (`^[0-9a-f]{40}$`). GitHub's UI shows 7. A PO that copies what it sees answers
`CF101`. Two more holes sit on the same step: `pr` and `sha` are **not** required for `split` by the
schema (only `work_unit` is), so a record without `sha` is written and `approves_plan` can never match
it; and step 3 has no branch for a failed call (no copy target → `CF101` naming `post_on`, copy post
fails → `CF501`).

Fix: "Pass the 40-character head SHA (`headRefOid`), never the short form. Read the answer back: `pr`,
`sha` and `work_unit` must all be present. `CF101` means a field is missing or malformed; fix it and
call again with the same request id."

### E10 — MEDIUM — re-recording at a new head with the same request id answers `CF104`

`skills/factory-po/SKILL.md:421-427`

> "Record the answer again at the head the User approved" … "Never reuse the old record for a new commit."

`same_decision` (`decision.py:60-68`) compares every field, so the same request id with a new `sha`
raises `REQUEST_ID_REUSED`. The text says never reuse the *record*, not the *request id*, and the
catalogue calls the id an idempotency key, which invites the reuse.

Fix: "Use a new `request_id` for each record: `po:decision:<unit>:<sha7>`."

### E11 — MEDIUM — "the PO must record the User's answer" assumes a question was asked

`skills/factory-delivery-manager/SKILL.md:324-325`

> "'adds work unit …' or 'has no `approved_by:`' means the PO must record the User's answer."

A Plan PR that exists from an earlier attempt, or one opened before this Story's rule, can reach the DM
with no question ever asked. The instruction then asks the PO to record an answer that does not exist,
and the PO has no way to satisfy it without inventing words.

Fix: "means the PO has not recorded the User's answer. Ask the PO whether it asked; if it did not, it
asks the User first and records after."

### E12 — LOW — the new prose tests pin document order, not run order

`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:64-79` and `:101-117`

> `assert skill.index("Ask the split question") < skill.index("`celestia pr open`")`

`SKILL.md` puts `## Plan` before `### The Plan PR`, so the assertion cannot fail from a behaviour change.
`refuses_cf412 is False` and the phrase checks pin prose too, and both miss E2: no test asks a merge at
the recorded SHA and observes the code.

Fix: one runner test at `execute_request_usecase` level: seed a decision at head A, move the PR to head B,
ask the merge with the SHA the PO named (A) and assert `CF101`; ask with B and assert `CF401`.

## Deletion check

One deletion, E5. The removed step 1 carried the only pre-merge read of the Plan PR body. Nothing
re-establishes it.

## Claims check

- PO `:411` "Its head is the commit the record covers" — true only if no commit follows, which `:412`
  guards. Verified.
- PO `:417` "One record, at that head" — true at the record; `:425-427` adds the second. No conflict
  beyond E10.
- DM `:328-330` "A record that covers another head answers `CF401` too" — false for the SHA the DM is
  told to pass. E2.
- DM `:331-332` "`CF402`: `staging` moved past the branch point" — matches `_check_harmless`
  (`execute_request_usecase.py:1880-1889`) and `_merge_base` (`:1870-1878`). Verified.

## Not verified

- No run: the diff changes prose and tests only. Every finding here is a path trace, not an observation.
- Whether a real Agent copies the short SHA: E9 is a wording risk, not a measured defect.
- AC 2's "or is updated" against a PR that was closed, not open: `find_pr` lists `--state open` only, so
  a closed earlier PR lets `gh pr create` open a second one. I did not trace the branch-deleted case.
