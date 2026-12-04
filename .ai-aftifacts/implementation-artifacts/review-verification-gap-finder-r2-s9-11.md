# Verification-gap review — Story 9.11 (round 2)

- Lens: Verification Gap Finder only.
- Object: `git diff 1057388..1848f05` on `feat/9-11-user-words`; context `git diff 6d9e69c..1848f05`.
- Story: `epics.md:2461-2480`; record `spec-9-11-the-users-words-reach-the-agent.md`.
- Round-1 triage: `triage-9-11-r1.md` (present at `a42baed`, not at `1848f05`).

## Commands run

- `git archive 1848f05` into a scratch tree, then
  `pytest -q` → **6130 passed in 421.39s**. The record's `6130` matches this head.
- Mutation runs below were made in that scratch copy and restored; the repo was not edited.
- `--collect-only` shows **7** cases for the deny test and **7** for the render test
  (`architect, delivery-manager, dev, operations-director, po, review-lead, validator`).

## Round-1 test checks

| Check | Result |
| --- | --- |
| Reply edit guard | Proves one item, no `CF104`, cursor kept. Removing the guard (`watch_github_usecase.py:344`) fails it with `CF104`. |
| Plan/Silver edit guard | **Does not reach the guard.** Both tests pass with `:355` and `:366` deleted. See F1. |
| Draft-ready sequence | The fake refuses a merge while `is_draft` (`test_execute_request_usecase.py:158`) and `ready_pr` clears it (`:155`); the test asserts `ready` before `merge` (`:630`). Proven on the plan-merge path only. See F4. |
| Cap at 4000 / 4001 | Exact 4000 kept whole (`test_github_watch.py:220`); 4001 → 4000 ending `…` (`:206`). Proven at the rule; no test appends a 4001 body through the record schema. |
| Seven-template deny | All 7 templates render, the matcher names `AskUserQuestion`, and the guard answers the `CF208` deny; the single-role test also asserts `(runner.calls, spool.reports) == ([], [])`. |
| Two-flag Silver | Both paths appear (`pyproject.toml`, `uv.lock`), both quote strings appear, and the recommendation appears twice in `escalation.fields["context"]`. |
| Inline comment | `text == "Approved with one note.\n\nRename this flag."` proves the inline body is folded. The failure branch is F2. |
| DM skill test | Meaningful: it asserts the new `text` read **and** the absence of the exact old `ref` read (`test_delivery_manager_skill_silver.py:46-52`; `test_delivery_manager_skill_user_issue.py:50-57`). Exact-string only, but it would catch the T7 revert. |
| AC proof | No AC is wholly unproven. AC3's "question at the top" and the `user_github_login` source stay text-only, per accepted T13. |
| Record `## Verification` | `6130` matches the run. T12/T13 are recorded at `spec:181-182`. The separate triage file lands in `a42baed`, not at the reviewed head. |

## Findings

### F1 — The Plan and Silver edit tests never execute the guards they claim to prove

- **Severity**: high
- **Changed surface**: `watch_github_usecase.py:355`
  `        if self._records.find_by_request_id(inbox_log(PO), item.request_id) is not None:` and
  `:366` `        if self._records.find_by_request_id(inbox_log(DM), item.request_id) is not None:`
- **Impacted consumer or site**: the watch loop for an open Plan PR (`_watch_plans`) and a parked Silver
  PR (`_watch_silver`). A re-read of an edited body reaches `append`, which raises `CF104` and escapes
  `execute` before `_save`.
- **Existing test evidence**: `test_watch_github_usecase.py:1302` (Plan) and `:1326` (Silver) claim
  "advance the cursor". The first poll stores the **poll time**, not the comment time:
  `:301` `            plan_moved[pull.number] = last_seen(fresh, since or now)` and
  `:199` `            silver_moved[pr] = silver_last_seen(fresh_comments, fresh_reviews, since or now)`.
  `_text` truncates to seconds (`:312`), so the stored cursor is `09:00` while the fixture comment is
  `08:30` (`test:1309` `    first = _comment(2003, body="Unit one is fine")`; expected cursor at
  `test:1324` is `"2026-11-02T09:00:00Z"`). On the second poll `new_comments` sees no fresh comment, so
  the guard is never called.
- **Missing verification**: the second poll must hand the same edited comment to the guard.
- **Demonstration**: I deleted both guard blocks in the scratch tree and ran the watch module:
  **59 passed**. Deleting only the reply guard fails `test_should_keep_one_item_and_advance_the_cursor_when_the_user_edits_the_comment`
  with `CF104` — proving the mutations were effective and only that site is protected.
- **Consequence**: a regression that drops either guard ships undetected; the watch then re-lists a
  same-second comment, `CF104` escapes, and the whole poll (all items, the cursor) stops — the T1 defect,
  now on the Plan and Silver paths.
- **Disposition**: `patch`. In `test_should_keep_one_plan_item_and_advance_the_cursor_when_the_user_edits_the_comment`
  create the fixture at `NOW`
  (`_comment(2003, created_at=NOW, ...)`, edited the same) so the stored cursor equals the comment second
  and the next poll re-reads it; assert `recorded == 0`, one item, and `seen_until == NOW`. Do the same
  in the Silver test with `_review("1000", submitted_at=NOW, ...)`. Then removing `:355` / `:366` must
  fail.

### F2 — The inline-comment failure branch is untested; a refused inline read can stop the whole watch

- **Severity**: medium
- **Changed surface**: `watch_github_usecase.py:383`
  `        except (FactoryError, ValueError) as error:`
- **Impacted consumer or site**: `_watch_silver`, after the `try` that only wraps `pull_comments` and
  `pull_reviews` (`:177`). One `gh api .../reviews/<id>/comments` 404 or rate-limit raises `FactoryError`
  from `GitHubGhApi.review_comments`.
- **Existing test evidence**: `FakeGitHub.review_comments` (`observing/usecases/fakes.py:162`) has no
  error knob — it only returns `review_inline.get(review_id, ())`. The single test
  (`test_watch_github_usecase.py:1350`) is the happy path. `grep review_inline` finds one line.
- **Missing verification**: a test where the inline read raises.
- **Demonstration**: I narrowed the handler to `except ValueError as error:` in the scratch tree and ran
  the module: **59 passed**. The `ValueError` half is exercised (legacy `"PRR_..."` ids in other tests);
  the `FactoryError` half is not. Removing the catch entirely fails 5 tests only through `ValueError`.
- **Consequence**: a real refused inline read escapes `_watch_silver`, so no item is written and the
  cursor is not saved; every poll repeats the same failure while the review's own words are lost. The
  docstring's "a refused read ... never stops the poll" is unpinned.
- **Disposition**: `patch`. Add `review_error: FactoryError | None` to the fake's `review_comments`
  (raise when set), then a test: set it, a review with `body="Approved."`, assert one `user-review` item
  whose `text == "Approved."` and `recorded == 1`.

### F3 — The PO skill's new "read `text`, never a pane" instruction is unpinned

- **Severity**: medium
- **Changed surface**: `skills/factory-po/SKILL.md:459`
  `   User's words and whose \`ref\` is the comment; read that text, never a pane. Read the answer against`
- **Impacted consumer or site**: the PO's seven-step approval loop, the Agent that records the User's
  answer (`### The User's approval of the plan`).
- **Existing test evidence**: `grep -rn "never a pane|read that text" runtime/celestia --include=test_*.py`
  → no match. `test_po_skill_plan_approval.py:22` `APPROVAL_STEPS` lists `user-reply`,
  `celestia decision record`, `draft`, `**The question**` and others, but not the `text` read. The DM got
  exactly this test for both item kinds; the PO did not.
- **Missing verification**: the phrase (and the absence of the old `ref`/pane read) in the approval
  section.
- **Demonstration**: revert line 459 to "`celestia inbox` shows it. Read the comment at the item's
  `ref`"; every test stays green. The PO then asks the User in the pane again — J5, the defect the Story
  closed.
- **Consequence**: the PO-side half of T7 can regress with no signal; the DM side cannot.
- **Disposition**: `patch`. Add `"read that text, never a pane"` to `APPROVAL_STEPS` and assert the old
  "read the comment" wording is absent from `_prose(APPROVAL)`, mirroring
  `test_delivery_manager_skill_silver.py:46-52`.

### F4 — "Ready before merge" is proven on one call site; the Story-merge and wiki-publish calls are untested

- **Severity**: low
- **Changed surface**: `execute_request_usecase.py:1447` `        self._ensure_ready(current)` and
  `publish_wiki_handler.py:128` `        if pr.is_draft:`
- **Impacted consumer or site**: `_merge_story_pr` (the Story PR merge after a grade) and
  `PublishWikiHandler._finish` (the resumed wiki publish merge).
- **Existing test evidence**: the only test that sets a draft is
  `test_execute_request_usecase.py:622`, which uses `_request(sha=...)` — the Plan merge, so it exercises
  `_merge_pr` (`:1967`), not `:1447`. `grep is_draft` in the delivery tests returns only `:155`, `:158`,
  `:622`. In publishing, `FakeGitHub` (`test_publish_wiki_handler.py:80`) has no `ready_pr`, so `:129`
  can never run.
- **Missing verification**: a Story merge and a wiki merge with `is_draft=True`.
- **Demonstration**: deleting `:1447` or disabling `:128` changes no test result. Today no input produces
  a draft Story or wiki PR, so no live failure ships — the lines pin intent only.
- **Consequence**: if Story or wiki PRs ever open as drafts, the merge dead-ends and no test fails.
- **Disposition**: `defer`, with one sentence of why: the branch is unreachable with current inputs.
  If it is kept, mirror `test_should_mark_a_draft_pr_ready_before_the_merge_when_a_plan_pr_merges` in
  the story-merge world and add `ready_pr` to the publishing fake.

## Other findings

- The spec's T1 row (`spec:170`) says the Plan and Silver edit tests "advance the cursor"; they assert
  the first poll's cursor, which the second poll leaves unchanged. F1 carries the substance.
- The spec cites `triage-9-11-r1.md` (`spec:149`) but that file is added in `a42baed`, not present at
  `1848f05`.
- The 4000 cap and `P_INBOX_ITEM.schema.json` `"maxLength": 4000` remain two constants with no test that
  appends a 4001-character body through `JsonlRecordRepository` (round-1 F6, still open, low).

## Files read

`spec-9-11-…md`, `report-build-9-11.md`, `triage-9-11-r1.md`, `review-verification-gap-finder-r1-s9-11.md`,
`watch_github_usecase.py` and its tests/fakes, `github_watch.py` and tests, `check_tool_use_usecase.py`
and tests, `test_render_settings.py`, `execute_request_usecase.py` and tests, `github_gh_api.py` and
tests, `open_pull_request_request.py`, `open_pr_usecase.py`, `silver_review.py` and tests,
`publish_wiki_handler.py` and tests, `factory-po`/`factory-delivery-manager` skills and their tests.
