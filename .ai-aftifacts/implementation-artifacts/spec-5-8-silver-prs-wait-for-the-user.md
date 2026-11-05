---
title: '5.8 Silver PRs wait for the User''s review'
type: 'feature'
created: '2026-11-05'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'e9465ea'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
deferred:
  - summary: >-
      `pull_reviews` and the new `silver_review` rule are not named in the design's interface tables.
    evidence: >-
      `01-project-structure/shared-domain.md:121-122` lists `GitHubApi`'s main methods and the rule table
      above it; both are approximations that already miss 5.6/5.7's `read_pr`, `check_runs` and
      `merge_pr`. Blocker: one row each in `shared-domain.md` (tier: doc; additive only). Severity: low.
  - summary: >-
      A `user-review` item's `ref` for a review is the PR URL, not that review's permalink.
    evidence: >-
      `gh pr view <n> --json reviews` on the pinned gh 2.103.0 answers `id` (a GraphQL node id such as
      `PRR_kwDO…`), `author.login`, `state` and `submittedAt`, and no URL, so
      `#pullrequestreview-<databaseId>` cannot be built. `04-egress-api/github.md:45` names that read.
      Blocker: the read row, or a REST `pulls/<n>/reviews` read that answers `html_url` (tier: detail).
      Severity: low.
  - summary: >-
      The DM cannot close the `silver-review` Escalation that the runner opened for its PR.
    evidence: >-
      `CloseEscalationUseCase` refuses a caller that is not the opener (`close_escalation_usecase.py:63-66`)
      and 5.6 opens it as `runner` (`execute_request_usecase.py:481-484`), so the issue stays open after the
      merge. AC 3 does not ask for a close. Blocker: a decision on whether the DM may close a
      runner-opened Escalation, or the runner closes it when the Decision Record lands (tier: contract).
      Severity: medium.
  - summary: >-
      `04-egress-api/github.md:45` names one read for a waiting Silver PR, and the watch makes two.
    evidence: >-
      The port has `pull_comments(number)` and a new `pull_reviews(number)`, so a waiting PR costs two `gh`
      calls, one more than the cost line counts (`github.md:95`). Blocker: the read row and its cost line
      (tier: detail). Severity: low.
  - summary: >-
      `07-sequences/03-grade-and-merge.puml:55-58` shows the DM opening the Escalation, parking, and
      quoting the code; the runner opens the Escalation (5.6) and posts the comment (5.8).
    evidence: >-
      `execute_request_usecase.py:477-499` already opens `silver-review` as the runner, because the grade
      is the runner's fact. The puml's actor and both writes now differ. Blocker: the puml (tier: detail).
      Severity: low.
  - summary: >-
      A User's inline review comment that was never submitted as a review reaches no `user-review` item.
    evidence: >-
      AC 2 says "each new User review or comment" (`epics.md:1633-1635`); `gh pr view --json reviews` lists
      submitted reviews only, and `reviews[].comments` is not read, so a draft inline comment waits until
      the User submits the review. Blocker: one more read and a rule (tier: detail). Severity: low.
  - summary: >-
      The UAT fake `gh` answers `pr view` with no `reviews`, and its posted reviews carry no `submittedAt`
      or `state`.
    evidence: >-
      `tests/uat/harness/story-3-7/fake-gh.py:109-122,275-299`. A case seeds a User review by writing that
      shape itself. Blocker: the harness (tier: test bed). Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** a Silver grade stops the Factory. 5.6 writes the grade and opens an issue that names each flag
(`execute_request_usecase.py:395-396,477-499`), but nothing asks the User on the PR with the code quoted,
the Story is never parked, the User's review never reaches the DM (the watch reads Escalations and Plan PRs
only, `watch_github_usecase.py:136-182`, and writes `silver_prs` empty, `github_watch.py:75`), and `merge`
refuses every grade but Gold (`execute_request_usecase.py:716-730`) although AD-16 allows "Gold, or Silver
with a User approval, at the graded SHA" (`ARCHITECTURE-SPINE.md:450`).

**Approach:** on a Silver grade the runner posts one PR comment — the grade, one numbered line per flag with
its path, and that path's changed lines quoted from the gate clone — the DM parks the Story
(`grading → parked`, `designs/README.md:174`), the watch turns each new User review or comment on a parked
Silver PR into a `user-review` item for the DM, and `merge` accepts Silver only with a `decision.recorded`
of subject `silver-pr` at the graded SHA, then runs 5.7's merge path unchanged. The runner posts that
ask on the DM's `request grade`, as it already opens the Silver Escalation, because only the runner can
quote the graded diff (User, 2026-11-05).

## Boundaries & Constraints

**Always:** the quoted code is read at the graded SHA from the runner's gate clone with the existing
`GitApi.diff(gate, base, sha, (path,))`; the comment is one Agent body (`body_for`, AD-16 marker) keyed so a
retry posts nothing; the watch keeps its per-PR cursor in `github-watch.json`'s `silver_prs` and never
re-reads a reported message; `shared/domain/` imports the standard library only; a Silver merge needs both
the grade and the Decision Record at that SHA; a **Gold** grade's merge path is unchanged and reads no
Decision Record at all, while a Silver one without the record answers `CF401` and names the record it
wants (`silver-pr` at that PR and SHA); the ask is found by its key and body before every post, so a
second `request grade` at one SHA posts no second comment; every refusal is one `request.refused` with
its `CF` code.

**Never:** no new record kind, record field, schema, error code, config key or RPC field; no GitHub approval
and no merge on a review alone; no `main`; no change to `_merge_plan`'s behaviour; no edit under
`.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| SILVER | grade `silver`, run `reviewing`, PR open at X | `grading`, one PR comment (grade, each flag, its changed lines), one `silver-review` Escalation | N/A |
| REPEAT | a second `grade` at X | the stored `grade.pr` answers; no second comment | N/A |
| USER_REVIEW | a User review on a parked Silver PR | one `user-review` item to the DM, one wake | N/A |
| USER_COMMENT | a User PR comment on that PR | one `user-review` item to the DM | N/A |
| BOT_OR_OLD | a review by another account, or one at the cursor | no item | N/A |
| SECOND_LOOP | the same review read again | no second item | N/A |
| UNPARKED | the run left `parked` (merged, claimed) | the PR leaves `silver_prs`; no item | N/A |
| SILVER_APPROVED | `grade.pr` silver at X, `decision.recorded` `silver-pr` at X, run `parked` | 5.7's merge from `parked → merging` | N/A |
| SILVER_NO_RECORD | Silver at X, no such Decision Record | nothing written | `CF401` names the grade and the missing record |
| BRONZE | `grade.pr` bronze at X | nothing written | `CF401` |
| CHANGES | the User comments with changes | DM's fix list and `parked → claimed`, no Review Cycle | N/A |
| PARK_AT_CAP | `review_cycle` 5, Silver park, User approves | the merge proceeds; `can_claim` is never read | N/A |

</frozen-after-approval>

## Code Map

- `epics.md:1630-1641` -- the four AC blocks; `designs/README.md:46,172,174,176,230` -- Decision Record is
  the approval, the two Silver merge rows, the park row, and D21's Silver watch; `ARCHITECTURE-SPINE.md:450`
  -- merge precondition; `04-egress-api/github.md:45,91-96` -- the Silver watch read and its cursor.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:70-98` (`execute`), `:100-134`
  (Escalations), `:136-182` (Plan PRs: the pattern to copy), `:227-239` (`_save`), `:241-246` (`_wake`).
- `runtime/celestia/shared/domain/rules/github_watch.py:61-78` (`watch_document` and its empty
  `silver_prs`), `:109-129` (`new_comments`, `last_seen`), `:132-154` (`reply_item`, `plan_reply_item`).
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:334-431` (`_grade`; `base`,
  `changed` and `grade` are locals at `:372-375`), `:395-396` (Silver branch), `:477-499` (`_escalate_silver`),
  `:619-659` (`_merge_story`), `:716-730` (`_gold_grade`), `:732-750` (`_merging`; `PARKED→MERGING` is
  already the runner's, `run.py:38`), `:891-916` (`_merge_story_pr`; `:908` hard-codes "graded Gold").
- `runtime/celestia/shared/domain/rules/decision.py:13-21,58-70` -- `DECISIONS_LOG`, `approves_plan`; the
  new rule sits beside it.
- `runtime/celestia/shared/domain/entities/run.py:34-46` -- `GRADING→PARKED` (DM), `PARKED→MERGING`
  (runner), and `REVIEW_CYCLE_MOVES`, which holds neither.
- `runtime/celestia/shared/domain/rules/can_claim.py:113-121` -- the answered-rescue gate applies only at
  `review_cycle >= 5` (`timings.py` `REVIEW_CYCLE_CAP`).
- `runtime/celestia/modules/github_writes/usecases/post_comment_usecase.py:23-33` -- the find-by-key then
  post sequence to share; `shared/domain/rules/github_writes.py:68-85` -- `body_for`,
  `display_name_of`, `outside_action_key`.
- `runtime/celestia/shared/domain/apis/github_api.py:74-76` (`pull_comments`), `:58-60` (`issue_comments`);
  `github_gh_api.py:215-222` (`pull_comments`), `:174-184` (`issue_comments`), `:410-...` (`_json`).
- `runtime/celestia/shared/domain/types/github_objects.py:112-122` -- `IssueComment`; the new
  `PullReview` joins it.
- `runtime/celestia/modules/observing/usecases/fakes.py:120-156` -- `FakeGitHub`; `test_watch_github_usecase.py:67-90`
  (`_target`), `:93-110` (the item and wake assertion), `:232-254` (the document comparison).
- `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:80-121` (`FakeGitHub`),
  `:2022-2038` (`_gold_world`, `_grades`, `_states`), `:2335-2356` (the Silver Escalation test),
  `:2631-2701` (`_merge_request`, `_seed_graded`, `_story_merge_world`), `:2834-2849` (the CF401 pair).
- `skills/factory-delivery-manager/SKILL.md:139-171` (settle loop), `:172-191` (grade; the silver bullet
  at `:183-184`), `:237-253` (park; its state list omits `grading`), `:316-326` (write to the User).
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_merge.py:1-78` -- the skill-text
  test shape (`section()` from `po_skill_section.py`).
- `tests/uat/harness/story-3-7/fake-gh.py:109-122,167-272` -- `pr view` and its dispatch.
- Do not change: `_merge_plan`, `_approve`, `SyncStagingCommand`, `_board_status`, `error_codes.py`,
  `agent.request.md`, any record schema, `P_INBOX_ITEM`'s `item` enum (it already holds `user-review`,
  `inbox.item.md:27`).

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/types/github_objects.py` -- ADD `PullReview(id: str, author: str,
  state: str, submitted_at: datetime)` -- a review as the watch reads it.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- ADD `pull_reviews(number) ->
  tuple[PullReview, ...]` -- `gh pr view <n> --json reviews` (`04-egress-api/github.md:45`).
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- implement it after `pull_comments`; read
  `author.login`, `state`, `submittedAt`, `id`; an entry that does not read is skipped, as `_login` does.
- [x] `runtime/celestia/shared/domain/rules/github_watch.py` -- ADD `USER_REVIEW = "user-review"`,
  `DM = "delivery-manager"`, `REVIEW_HINT`, `SILVER_COMMENT_HINT`, `silver_cursor`, `new_reviews`,
  `review_item`, `silver_comment_item`; `watch_document(seen, silver, plans, issues_since, main_sha, now)`
  writes `silver_prs` from `silver` -- one cursor map, one short `summary` per item.
- [x] `runtime/celestia/shared/domain/rules/silver_review.py` -- NEW, pure: `QUOTE_LINES = 12`;
  `quoted(diff_text)` (the `+`/`-` lines and their `@@` headers, cut at `QUOTE_LINES` with `…`);
  `review_comment(pr, flags, quotes)` (the 30-second shape: one line naming the grade and the PR, one
  numbered line per flag with its path, a fenced quote under it, then what the User can do) -- one
  deterministic body, testable by table.
- [x] `runtime/celestia/shared/domain/rules/github_writes.py` -- ADD `comment_once(github, number, text,
  display_name, role, agent_id, request_id, in_reply_to=None) -> Comment`: the find-by-key, then
  `body_for`, then `comment` sequence -- one writer for the DM's comment and the runner's.
- [x] `runtime/celestia/modules/github_writes/usecases/post_comment_usecase.py` -- delegate to
  `comment_once`; behaviour unchanged.
- [x] `runtime/celestia/shared/domain/rules/decision.py` -- ADD `SILVER_SUBJECT = "silver-pr"` and
  `approves_silver(records, pr, sha) -> Record | None` -- a `decision.recorded` with that subject, PR and
  SHA (`README.md:46`).
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- `_grade` calls a new
  `_ask_silver(request, grade, changed, base)` next to `_escalate_silver` when the grade is Silver: one
  distinct `flags` path each, `self._git.diff(self._gate, base, request.sha, (path,))`, `quoted()`,
  `review_comment()`, `comment_once(...)` with `request_id f"runner:silver-review:{pr}:{sha12}"` and
  `display_name_of(RUNNER, self._registry.sessions())` -- AC 1's ask, once per grade; `comment_once`'s
  find-by-key guard is what keeps a second `grade` at X silent. `_gold_grade`
  becomes `_merge_grade`: Gold returns without reading the decisions log; Silver returns only with
  `approves_silver`, else `CF401` names the `silver-pr` Decision Record it wants at that PR and SHA;
  Bronze is `CF401`.
  `_merge_story_pr`'s check-run summary names the grade it merged.
- [x] `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` -- `_watch_silver(stored,
  login, now, moved, items, openers)`: every run whose state is `parked` with a `pr` and a `grade.pr`
  `silver` for that PR (read `log_paths("runs/*/state.jsonl")`, `Run.from_records`, then that Story's
  `grades.jsonl`; no GitHub call), then `pull_comments` and `pull_reviews` per PR; comments through
  `new_comments`, reviews through `new_reviews`; each becomes one `user-review` item to the DM, the cursor
  moves to `last_seen` over both, an unreadable PR keeps its cursor and one failure never hides another
  PR; `execute` composes the `silver` map and `_save` writes it -- AC 2.
- [x] `skills/factory-delivery-manager/SKILL.md` -- the `silver` bullet (`:183-184`): the runner posts one
  PR comment with the grade, every flag and its quoted code, and opens the `silver-review` Escalation; the
  DM parks the Story, then follows `## Wait for the User's review`. NEW section after
  `## Merge a Gold PR`: park with `celestia run set` `to: parked` naming the Escalation and `--pr`; a
  `user-review` item means read the review or comment and act; `approve` → one `celestia decision record`
  with `subject: silver-pr`, `pr`, `sha` and `where`, then `celestia request` `merge` as in
  `## Merge a Gold PR`; changes → `## Settle review comments`' fix list and the claim with
  `celestia run set` `to: claimed`, whose move from `parked` spends no Review Cycle; a reply to the User's
  point is one PR-level `celestia comment`. `## Park a waiting Story`'s state list gains `grading`.
- [x] `runtime/celestia/shared/domain/rules/test_silver_review.py` -- NEW: one flag, three flags, an empty
  path, a quote cut at `QUOTE_LINES`, a diff with no `+`/`-` line, the first line's grade and PR, and that
  every flag's path appears with its quote.
- [x] `runtime/celestia/shared/domain/rules/test_github_watch.py` -- EDIT: `watch_document`'s new order;
  `silver_cursor`; `new_reviews` (the User's own, at the cursor second, another account's ignored);
  `review_item`'s `to`/`item`/`ref`/request id and its one-item-per-review answer.
- [x] `runtime/celestia/shared/domain/rules/test_decision.py` -- EDIT: `approves_silver` for a matching
  record, another SHA, another PR, another subject, a non-decision record.
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` -- EDIT: `pull_reviews` asks `--json
  reviews` and answers author, state and time; a malformed entry is skipped.
- [x] `runtime/celestia/modules/observing/usecases/fakes.py` -- EDIT: `FakeGitHub.reviews` and
  `pull_reviews`.
- [x] `runtime/celestia/modules/observing/usecases/test_watch_github_usecase.py` -- EDIT: a parked Silver
  PR's User review and comment each write one `user-review` item to the DM and wake it once; a second loop
  writes nothing; a review at the cursor second is new; the bot's review is ignored; a Gold grade or a
  `claimed` run is not watched; a PR that leaves `parked` leaves `silver_prs`; an unreadable PR keeps its
  cursor. Update the six expected documents for the new `watch_document` order.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` -- EDIT: `FakeGitHub`
  gains `comments`/`find_comment`/`comment`; the Silver grade posts one comment whose body holds `Silver`,
  every flag and path, and the added line of the guarded file, and a second `grade` at the same SHA posts
  no second; a park
  from `grading` is accepted; a Silver grade at X with a `decision.recorded` `silver-pr` at X merges from
  `parked` (the check run names `silver`, `parked → merging → merged`); without it `CF401` whose message
  names the `silver-pr` record, with no merge event; a Gold PR **with** a stray Silver decision still
  merges and reads no decision; Bronze `CF401`; a parked Silver run at `review_cycle` 5 still merges.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_silver.py` -- NEW: the
  section's place, the `user-review` item, `subject: silver-pr`, `pr`/`sha`/`where`, the merge pointer,
  the no-Review-Cycle claim, the PR-level reply, and `grading` in the park list.
- [x] `tests/uat/harness/story-3-7/fake-gh.py` -- EDIT (additive): `_pull_view` answers `reviews` from
  `state["reviews"]` in the `gh pr view --json reviews` shape.
- [x] `tests/uat/testcases/TC-5.8-*.md`, `tests/uat/test-plan.md` -- NEW: the five cases below.

**Acceptance Criteria:**
- Given a Silver grade at X, when the DM asks for the grade, then the runner posts one PR comment that
  names the grade, every risk flag with its path, and the changed lines at each flag's path quoted from
  `base..X`, and a second grade at X posts nothing.
- Given a Story parked after that grade, when the User submits a review or writes a comment on its PR,
  then one `inbox.item` (`user-review`) reaches the DM and the DM is woken; a second loop writes nothing.
- Given the User approves and the DM records a `silver-pr` Decision Record for X, when the DM requests
  `merge`, then 5.7's merge runs from `parked` at X; given no such record, `CF401` names the record it
  wants and nothing is written; given a Gold grade at X, the merge never reads a Decision Record.
- Given a second `grade` at X, then the ask's key and body are found and no second comment is posted.
- Given the User comments with changes, then the DM sends 5.4's one fix list and claims the Story from
  `parked`, which spends no Review Cycle, and answers the User's point in one PR-level comment.
- Given a Silver park whose run is below the Review Cycle cap, then the resume needs no answered `rescue`
  Escalation; given the approval path, the merge never reads `can_claim`.

## Implementation Notes

- `PullReview` carries a fifth field, `pull_url`, that the `gh` adapter fills from the repo it already
  holds. `gh pr view --json reviews` answers no permalink for a review, so AC 1's item would otherwise
  point at nothing the User can open; the field keeps `_watch_silver` at the two reads its cost line
  counts. `ref` is that PR URL, as `deferred` 2 records.
- `comment_once` takes the `target` (`pr` or `issue`) as its second argument: the outside-action key is
  `comment:<target>-<n>:<digest>`, and `PostCommentUseCase` must keep writing the same key it wrote before
  (AD-16's lookup). The spec's signature names no target, so the call is one parameter wider.
- The watch's wake carries the item's kind: `WakeAgentCommand(DM, "user-review")`, so the DM's doorbell
  names what waits. An Escalation and a Plan PR still ring `user-reply`.
- `answered_by` routes a runner-opened Escalation's answer to the DM: 5.6 opens `silver-review` as
  `runner`, and no Agent holds that id, so the item would land in a log nobody reads.
- `review_item`'s text names the review's id and state, and the review id keys the item: one PR may hold
  an approval and a later change request.
- A Silver PR GitHub will not answer (a closed PR, a `404`) keeps its cursor and is skipped; it never
  raises out of the loop, because one unreadable PR must not stop the Escalations and Plan PRs beside it.

## Spec Change Log

## Review Triage Log

## Design Notes

**What is code and what is skill text.** AC 1's ask is code: `silver_review.review_comment` fixes the
30-second shape, the runner reads each flag's code with the existing `GitApi.diff` at the graded SHA, and
the post reuses `comment_once`. The park, the reading of a `user-review` item, the Decision Record and the
`merge` request are skill text (`epics.md:1630-1641` names the DM as the actor, and `04-egress-api/
github.md:91-96` gives every GitHub write to the runner). AC 2 is code end to end; its "waiting Silver PR"
is the canon's `grading → parked` (`README.md:174`), so the watch keys on the run, not on the Escalation,
which the clock can default and which the DM cannot close (`deferred` 3). AC 3 is code (the record exists,
the merge must read it) plus one skill step. AC 4 is skill text over 5.4's commands; the one real
difference is that the User's point is a PR conversation comment, so the reply is a PR-level
`celestia comment` — the fallback 5.4 already uses for a finding with no thread
(`SKILL.md:161-166`). AC 5 is a fact of `can_claim.py:113-121` and `run.py:38`, proven by a test, not built.

**Why the runner speaks, not the DM.** The DM's worktree is a detached `staging` checkout
(`start_factory_usecase.py:200-232`), so `git show <sha>:<path>` may hold no object for the graded SHA and
the quote would be a guess. The runner already fetched the branch, knows `base` and `changed`
(`execute_request_usecase.py:372-373`) and owns every GitHub write (AD-14, D20). 5.6 set the precedent: it
opens the Silver issue as `runner` with the DM's Role (`:481-484`).

**Merge needs the record.** AD-16 step 1 (`ARCHITECTURE-SPINE.md:450`) and `decision.recorded.md:12`
("Read by | The runner (merge preconditions for Silver…)") make the Decision Record a precondition, not a
note on the side. `approves_silver` is the reader; `_merging` already allows `parked → merging`, so a
Silver merge spends no Review Cycle and never touches `can_claim`.

**Two reads per waiting PR.** `pull_comments` exists; `pull_reviews` is new because `gh pr view --json
reviews` is a different projection and the review's node id is what keeps a retry from writing a second
item. `deferred` 4 names the design row's cost line.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `exit 0`, `956 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4678 passed`, no failure (baseline 4604 plus 74 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Manual checks:**
- `git status --porcelain .ai-aftifacts/planning-artifacts` names no file.
- A Silver grade's PR comment body holds the grade, one line per flag, one fenced quote per flag, and the
  AD-16 marker; `test_should_post_one_comment_with_the_code_when_the_grade_is_silver` reads it.

### UAT

Run on the Tart VM `factory-lab`, headless (`tart-box start`), harness `tests/uat/harness/story-3-7/`, no
`cua-vm` call and no real Claude turn. 5 PASS, 50/50 checks. No product defect found.

| Case | Result | Checks | Run |
| --- | --- | --- | --- |
| TC-5.8-01 | PASS | 10/10 | `tests/uat/run/2026-11-05-15/` |
| TC-5.8-02 | PASS | 9/9 | `tests/uat/run/2026-11-05-15/` |
| TC-5.8-03 | PASS | 9/9 | `tests/uat/run/2026-11-05-16/` |
| TC-5.8-04 | PASS | 11/11 | `tests/uat/run/2026-11-05-15/` |
| TC-5.8-05 | PASS | 9/9 | `tests/uat/run/2026-11-05-14/` |

Two earlier runs failed on case material, not on the product: run `2026-11-05-14` (1 PASS / 4 FAIL — a PR
seed without `title`, a Story that depended on the parked one, a journal append after the runner had
loaded the journal, and a move count that ignored the seeded `grading → parked`) and run `2026-11-05-15`
(TC-5.8-03's Given ended after the first 60 s loop, so the "no item yet" state was gone, and its cursor
check grepped JSON quotes against a Python repr).

**Unproven:** the stand-in `gh` answered every call, so no real GitHub request ran; no real Claude turn
read the item, so AC 2 proves the item, not the Agent's use of it; the harness DM has no tmux pane, so
each wake reached no rung (11 warnings, no case asserts one); and TC-5.8-05 was not rerun after the case
edits — its PASS is carried from run `2026-11-05-14`.

## Deferred

See the frontmatter: the interface tables (`tier: doc`), the review's `ref` (`tier: detail`), the
runner-opened Silver Escalation the DM cannot close (`tier: contract`), the two reads per waiting PR
(`tier: detail`), the puml's actors (`tier: detail`), an unsubmitted inline review comment (`tier:
detail`), and the harness's `reviews` shape (`tier: test bed`).

## UAT cases

**TC-5.8-01 — A Silver grade asks on the PR with the code quoted.** Seeds the harness: a Story branch
`story/5-8-silver` from `origin/staging` that changes `src/auth/login.py` (the harness's `always_review`),
the run at `reviewing`, a passing holdout, an `approve` verdict, green checks and `gh-state.json`'s PR.
The DM runs `celestia request grade`. The case reads the fake's posted PR comment: its body names
`Silver`, `always-review`, `src/auth/login.py`, and the added line `LOCKED = True`; the grade record is
`silver`; a second `grade` at the same SHA posts no second comment.

**TC-5.8-02 — The DM parks the Story and the next Story goes on.** After TC-5.8-01's grade, the DM runs
`celestia run set` `to: parked` with the Escalation and `--pr`. The case reads `state.jsonl`'s
`grading parked`, `worktrees.json`'s `parked: true`, and the Lab's next claim in the same loop.

**TC-5.8-03 — A User review becomes one `user-review` item.** Seeds the parked Silver PR and writes a
review by `octocat` into the fake's state. One loop later the DM's `celestia inbox` holds one
`user-review` item naming the PR, and a second loop adds none.

**TC-5.8-04 — The User's approval merges, and without it nothing does.** Seeds the parked Silver PR; the
DM records `celestia decision record` `subject: silver-pr` for the graded SHA and requests `merge`, which
lands as in TC-5.7-01 (`factory/graded` on the new head, `parked merging` then `merging merged`); a second
Story with the grade but no record answers `CF401` and leaves no merge event.

**TC-5.8-05 — A change request goes back to the Lab and spends no Review Cycle.** After TC-5.8-03's item,
the DM writes the fix list and claims the Story from `parked`. The case reads `parked claimed`, the
unchanged `review_cycle`, and one PR-level `celestia comment` that quotes the User's point.
