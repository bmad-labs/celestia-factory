# Blind Hunter review, round 1 — Story 9.11

Lens: Blind Hunter only. Object: `git diff b1c6633..1057388`, context `git diff 6d9e69c..1057388`, branch
`feat/9-11-user-words`. Story `epics.md:2461-2480`, CAP-11.

Finding floor: diff is 114943 B = 112.25 kB; N = min(floor(sqrt(112.25) + 1), 10) = min(floor(10.59 + 1), 10) = **10**.
Findings below: 13 (2 high, 5 medium, 6 low).

---

## 1. A User edit after the first item wedges the whole GitHub watch — HIGH

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:336`
```python
written = self._records.append(inbox_log(opener), item)
```
Same pattern at `:342` (Plan reply) and `:347` (Silver). `:245` shows the guard the issue path has and these three lack:
```python
if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:
```

What is wrong: the cursor is stored at whole seconds (`_text`), and `new_comments`/`new_reviews` compare
`>= since` (`github_watch.py:148`), so a comment or review is re-listed on **every** later poll. Before this
Story the rebuilt item carried the same content, so `JsonlRecordRepository.append` returned the stored record
(`jsonl_record_repository.py:76-78`). Now `text` is part of the content: if the User edits the body, the rebuilt
item differs and `append` raises `CF104` (`jsonl_record_repository.py:79-82`). The raise escapes `execute`
before `_watch_silver`, `_watch_plans`, `_watch_issues` and `_save` run, so the cursor never moves and the next
poll fails the same way. The watch is stuck until the record files are edited by hand.

Reproduced with this branch's own fakes: first pass ok; change the comment body, second pass raises
`FactoryError ErrorCode.REQUEST_ID_REUSED … request id runner:user-reply:1003 was used with different input`.

This also falsifies the spec's deferral: `spec-9-11-…md` says "a re-read writes no second item and the Agent
sees the words the first watch read". A re-read after an edit writes nothing and raises.

Smallest fix: in `_append_item`, `_append_plan_item` and `_report_silver`, return `None` when
`find_by_request_id(...)` already names the item (mirror `_watch_issues:245`), or catch
`ErrorCode.REQUEST_ID_REUSED` there and return `None`. Add the mirror of
`test_should_write_no_second_item_when_the_user_edited_the_issue` for the reply, plan and silver paths.

## 2. The draft Plan PR can never merge, so the new split flow dead-ends — HIGH

`runtime/celestia/shared/api/impl/github_gh_api.py:315`
```python
arguments = ["pr", "merge", str(number), "--squash", "--match-head-commit", sha]
```
No `gh pr ready` exists anywhere in the tree (`grep "pr.*ready"` finds nothing), and `:119` now adds
`--draft`. AC 9.11-3 makes the first Plan PR a draft, and the merge path still calls `gh pr merge` alone:
GitHub refuses a merge while the PR is a draft, so the first split's Plan PR is unmergeable and the court stops
at the first unit.

The build report and spec list this as "deferred". It is not a deferral: it is the Story's own journey
(`open draft → User answers → DM merges`) that cannot complete. A wrong implementation passes because every
unit test stops at `pr create`.

Smallest fix: add `ready_pr(number)` (`gh pr ready <n>`) to `GitHubApi`/`GitHubGhApi` and call it in the merge
path when the PR is a draft, with the egress row in `designs/04-egress-api/github.md`. If the egress table may
not change in this Story, do not open the PR as a draft until it does.

## 3. `draft` and `assignee` are accepted for every PR kind, and `draft` needs no assignee — MEDIUM

`runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:57`
```python
draft=bool(params.get("draft", False)),
```
Nothing ties `draft` to `kind: plan` or to `assignee`. Two failures follow:

- Any Role can open a Story or Setup PR as a draft. Combined with finding 2, that PR can never merge, and
  nothing warns the Agent.
- `draft: true` with no `assignee` yields a draft nobody is notified about — the exact silent question the
  Story removes (J8). The PO skill asks for both, but the API accepts half.

Smallest fix: in `from_params`, refuse `CF101` when `draft` is set and `kind != "plan"`, and refuse `CF101`
when `draft` is true and `assignee` is empty.

## 4. The PO skill still says to ask before any Plan PR, and a test pins that sentence — MEDIUM

`skills/factory-po/SKILL.md:73`
```markdown
Ask the split question before any Plan PR that adds a work unit or changes one the User has not approved.
```
The next paragraph (`:74-78`) now says "open one draft Plan PR whose read-back and top carry the question".
The two rules contradict: one says ask before any Plan PR, the other says the PR carries the question.
`runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py:87` asserts the stale sentence, so
the test locks the contradiction in place. A PO model reading the first line hesitates, and the pane path is
now denied `CF208`.

Smallest fix: reword `:73` to "Ask the split question in the draft Plan PR that adds a work unit or changes one
the User has not approved" and update the assertion at `test_po_skill_plan_approval.py:87`.

## 5. `CF208` tells the PO to run a command the PO cannot call — MEDIUM

`runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:56`
```python
return HookDecisionResponse.denied(ErrorCode.PANE_QUESTION_DENIED)
```
`ErrorCode.PANE_QUESTION_DENIED.message` (`runtime/celestia/utils/error_codes.py:74-75`) reads "Ask the User on
GitHub: `celestia escalation open`, or the Plan PR for the split". `agent_command_catalog.py:636-638` lists
`agent.escalation.open` roles as `delivery-manager`, `review-lead`, `operations-director` — no `po`. The PO is
the Agent most likely to hit `AskUserQuestion`, and the only guidance it gets names a command that answers
`CF403`.

Smallest fix: make the reason role-aware, or word it so the plan path comes first and the escalation is
conditional: "the Plan PR for a split; `celestia escalation open` when your Role may open one".

## 6. The Delivery Manager skill still sends the DM to GitHub and to the excerpt — MEDIUM

`skills/factory-delivery-manager/SKILL.md:264`
```markdown
A `user-review` inbox item means the User wrote on the PR. Read the review or the comment at the item's
```
and `:441` / `:444`
```markdown
1. Read the item. It names the issue number and title, carries the head of the body, and its `ref` is the
   URL and the body excerpt. Ask for the Story in the current work unit, titled
```
The item now carries `text`, but the DM skill is unchanged. For a review item `ref` is the PR link
(`github_watch.review_item`), not the review, so "read the review at the item's ref" cannot be done from the
item. For a `user-issue` the DM is told to pass the 200-char excerpt to the PO while the full body sits unused
in `text`. A wrong implementation passes because the PO skill was updated and the DM skill was not tested for
`text`.

Smallest fix: one line at `:264` ("read `text`; `ref` is the PR"), and at `:441`/`:444` pass the item's `text`
as the issue body.

## 7. A User's inline review comment on a Silver PR still reaches nobody — MEDIUM

`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:182-183`
```python
comments = self._github.pull_comments(pr)
reviews = self._github.pull_reviews(pr)
```
`gh pr view --json comments` returns conversation comments only. Inline review comments live behind
`review_comments(n, review_id)` (`github_gh_api.py:380`), which the watch never calls — although the Factory
itself posts into those threads (`SubmitVerdictUseCase`). AC 1 says "the User comments on … a Silver PR"; a
comment on the diff is a comment on that PR, and it is lost. The design's watch row names only the two reads,
so the contract has the same hole.

Smallest fix: for each parked Silver PR, also read `review_comments(n, review_id)` for each User review and
build the `user-review` item from that body, or state in the design that inline comments are out of scope.

## 8. The 4000-character cut is silent — MEDIUM

`runtime/celestia/shared/domain/rules/github_watch.py:295`
```python
return body.strip()[:WORDS_LIMIT]
```
A User answer longer than 4000 characters is cut mid-sentence with no marker. The Agent cannot tell the words
are partial and may act on half an instruction ("… then run the migration" dropped). `quoted()` in
`silver_review.py` appends `ELLIPSIS` for exactly this reason; the words path does not. Every unit test uses
`"x" * 4001`, so a wrong implementation that returns the whole body, or one that shows no marker, passes
equally.

Smallest fix: when `len(body) > WORDS_LIMIT`, cut to `WORDS_LIMIT - 1` and append `ELLIPSIS`; assert the
marker in the cap test.

## 9. The design package's own settings example still lacks `AskUserQuestion` — LOW

`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/settings/dev.settings.json:62`
```json
"matcher": "Bash|Read|Edit|Write|MultiEdit|NotebookEdit|Grep|Glob",
```
`hooks.md:33` requires the tool, and the seven shipped templates now have it. A reader who copies the design
example gets a guard that never fires for the question. Policy says a code/design disagreement is a finding to
correct, not a note; the build report files it as "tier-detail drift" and moves on.

Smallest fix: update the example in the same change (the file holds no generated marker), or open the
correct-course clause before the Story closes.

## 10. Two constants for one SHA width — LOW

`runtime/celestia/shared/domain/rules/silver_review.py:23`
```python
SHA_CHARS = 12
```
`execute_request_usecase.GRADE_SHORT_SHA = 12` already exists (`:165`) and the escalation header was written to
match it. Two owners for one display rule; a later change to one shows two widths in one Escalation.

Smallest fix: one constant in `shared/domain/constants/` and import it in both places.

## 11. The inbox record schema still says it never copies content — LOW

`…/designs/02-factory-records/P_INBOX_ITEM.schema.json:5`
```json
"description": "Work or a notice waiting for one Agent (D10). Points to the record; never copies it",
```
The same schema now carries `text` (up to 4000 chars) and `detail`. The description contradicts the properties
the Story relies on, and it is the first line a reader or a schema checker trusts.

Smallest fix: reword to "Points at the record; may carry the User's words in `text` (CAP-11)".

## 12. The UAT case checks `assignees` wrongly — LOW

`tests/uat/testcases/TC-9.11-01-the-users-words-reach-the-agent.md:112` and `:116`
```bash
gh pr view "${PLAN_PR:?…}" --json isDraft,assignees,title,body \
(verify: `isDraft` is `true` and `assignees` holds `$USER_LOGIN`)
```
`assignees` is a list of objects; the saved JSON has no login string at the top level, so the check either
fails or passes by accident on a substring. The case is the only proof of AC 3's "assigned to the User".

Smallest fix: save `--jq '{isDraft, assignees: [.assignees[].login]}'` and check the login in that list.

## 13. Holdout paths in a User comment are copied to the DM's inbox unfiltered — LOW

`runtime/celestia/shared/domain/rules/github_watch.py:295` (same line as finding 8)
```python
return body.strip()[:WORDS_LIMIT]
```
The runner refuses a holdout path in any RPC parameter (`rpc_server.py:229`, `first_holdout`), but it now copies
arbitrary GitHub text into `inbox.item.text`, which the DM reads. A User who pastes a holdout scenario, or a
quoted `tests/holdouts/…` line, hands the DM what the guard exists to keep out of Agent context.

Smallest fix: run the same `first_holdout` check on the words and, when it matches, omit `text` and keep the
`ref` (the pointer D10 already defines). Confirm with the DM's item test.

---

## What a wrong implementation could still pass

- The watch could raise on every edited comment (finding 1) and all 6107 tests pass: the only edit test is
  `test_should_write_no_second_item_when_the_user_edited_the_issue`, which exercises the one path that has the
  guard.
- `pr.open` could accept `draft` for a Story PR, or a draft with no assignee (finding 3), and pass: no test
  names either refusal.
- The PO skill could keep both "ask before any Plan PR" and "the PR carries the question" (finding 4) and pass:
  the test asserts the stale sentence.
- The DM could keep reading GitHub (finding 6) and pass: no test reads the DM skill for `text`.
- The watch could ignore inline review comments (finding 7) and pass: no AC test names a review-thread comment.
- The words could be cut with no marker (finding 8) and pass: `assert len(item.fields["text"]) <= 4000` at
  `test_github_watch.py:182` passes for any short string, and the 4001 test only checks the length.
- The draft PR could be unmergeable (finding 2) and pass: the AC test stops at the open.
