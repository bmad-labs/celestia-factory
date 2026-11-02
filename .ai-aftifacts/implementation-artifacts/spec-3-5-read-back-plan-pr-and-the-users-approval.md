---
title: 'Story 3.5 — Read-back, Plan PR and the User''s approval'
type: 'feature'
created: '2026-11-02'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
baseline_commit: '723d5eb'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The PO can write a plan, but nothing shows it back to the User in plain words and nothing
gates the merge on the User's answer. `celestia request merge` has no Plan PR branch: `agent.request`
makes `story_id` mandatory for `merge`, the merge path looks for a `grade.pr`, and a Plan PR has neither
a Story id nor, in Epic 3, a grade. No rule proves a Plan PR carries Ticket Tree files only, the GitHub
watch names no Plan PR, and nothing writes `approved_by` on a work unit.

**Approach:** Build AD-16's Plan PR merge branch, the read-back the `pr open` call composes, the
`plan_pr_only` path rule with `CF412`, the widened `done_diff_only` over the one `approved_by:` line,
the `plan_prs` watch cursor that wakes the PO on a User comment, and the `delivery` controller that
serves `agent.request`. The plan merges only with a `decision.recorded` at the PR's head SHA.

## Boundaries & Constraints

**Always:** AD-16 §4.0's eight steps define the merge; the runner executes, no Agent merges; the PR kind
fixes the base, never the Agent; the Decision Record replaces the grade on this branch; one writer for
`approved_by` (the runner, one commit, the merge's own stamp); `factory/graded` on the new head before
the squash merge; the four gates pass; every AC has a test named in `AC coverage`.

**Never:** add a Story id to a Plan PR; write `CF403` on a Plan PR; text-merge `sprint-status.yaml`;
let the PO or the DM merge; build Story 3.6's `SyncBoardCommand` call, Story 3.7's Blueprint PRs,
Epic 5's lighter approval rule, or the Epic 6 Retro branch; edit `_bmad/`, `.claude/skills/bmad-*`,
`_input/` or any document under `.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| PLAN_MERGE | open Plan PR, base `staging`, head `plan/x`, Decision Record at the head SHA naming the unit, every path a Plan glob | one `approved_by` commit, `factory/graded` on it, squash merge, `request.done` | N/A |
| NO_RECORD | open Plan PR, no `decision.recorded` for that PR and SHA | nothing merges, `request.refused` | `CF401` |
| RECORD_OTHER_SHA | the record names another SHA, or another `work_unit` | nothing merges, `request.refused` | `CF401` |
| CODE_PATH | the PR diff holds `src/auth/login.py` | nothing merges, the message names that path | `CF412` |
| NOT_A_PLAN_PR | base `main`, head `story/1-2-x`, or head SHA ≠ the request SHA | nothing merges, the message names the branch and the base | `CF101` |
| STAGING_MOVED | `staging` moved since the PR's branch point by anything but `done` status lines or the wiki path | nothing merges, the message names the branch point and the next step | `CF402` |
| STAGING_MOVED_HARMLESS | `staging` moved only by `done` status lines, or only under `factory_wiki_path` | the merge goes on to the path check | N/A |
| NO_BRANCH_POINT | `staging` and the head share no commit | nothing merges | `CF402` |
| HEAD_MOVED | GitHub refuses the merge because the head moved | nothing merges, `request.refused` | `CF402` |
| MERGE_REFUSED | GitHub refuses for a conflict on `sprint-status.yaml` | nothing merges, `request.refused` | `CF401` |
| MERGED_ALREADY | the PR shows `mergedAt` | `request.done`, no second commit and no second merge | N/A |
| UNIT_ABSENT | the plan has no work unit the record names | nothing merges | `CF401` |
| USER_YES | the User comments on a waiting Plan PR | one `inbox.item` `user-reply` to `po`, cursor moves, second loop writes nothing | N/A |
| PLAN_PR_CLOSED | a registered Plan PR is not in the open list | the cursor drops it, no item is written | N/A |
| DISCOVERY_DOWN | `gh pr list` fails | the escalations still read, the plan cursor is kept | the failure is raised when nothing read |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/github_writes.py:27` — `PR_BASES`, `PR_KIND_ROLES`; `body_for`
  wraps the text the read-back rule composes.
- `runtime/celestia/shared/domain/rules/protected_path.py:35` — `WRITABLE[Role.PO]` holds the Plan globs
  the path rule restates; `BLUEPRINT` and `IMPLEMENTATION` are the roots.
- `runtime/celestia/shared/domain/rules/github_watch.py:45` — `watch_document` writes the snapshot;
  `reply_item` is the escalation shape the plan item follows.
- `runtime/celestia/shared/domain/rules/decision.py:28` — `decision_fields` already carries `pr`, `sha`
  and `work_unit`; the record needs a plan-approval predicate beside it.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:57` — the loop that grows the
  plan PR half.
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:48` — where the plan body is
  composed.
- `runtime/celestia/shared/domain/apis/github_api.py:54` — `read_pr` widens to the head and base branch;
  the merge, the check run, the open PR list and the PR comments join it.
- `runtime/celestia/shared/api/impl/github_gh_api.py:175` — the `gh` calls behind those methods.
- `runtime/celestia/shared/domain/apis/git_api.py:30` — `GitApi` needs one diff read.
- `runtime/celestia/apps/runner_app.py:323,502,530` — the one worker thread, the `OpenPrUseCase` wiring
  and the RPC map the new controller joins.
- `runtime/celestia/modules/help/usecases/record_decision_usecase.py:63` — the copy target and the
  record; no change needed, the test proves the plan fields survive.
- `skills/factory-po/SKILL.md:305` — `### The Plan PR` says the path check "arrives with Story 3.5".

## Tasks & Acceptance

**Execution:**

- [x] `runtime/celestia/shared/domain/rules/read_back.py` — `read_back(summary, gaps, always_review)` returns
  the three sections: what was understood, one gap list, the always-review areas or the none-note — FR-5
  names exactly these three parts, and the body shape must not depend on the PO's wording.
- [x] `runtime/celestia/shared/domain/rules/test_read_back.py` — table over a full list, an empty list, a
  multi-line gap list and a summary with blank lines — a pure rule is proven by rows.
- [x] `runtime/celestia/shared/domain/rules/plan_pr_only.py` — `plan_pr_only(paths, roots)` → `None` or the
  first path that is not a Plan path; `PLAN_INDEX` names `factory-plan.yaml` for the approval commit — the
  AD-23 Plan row needs one home that the merge and its test share.
- [x] `runtime/celestia/shared/domain/rules/test_plan_pr_only.py` — every allowed glob passes, one code
  path refuses with that path named, a mixed diff names the first offender, an empty diff passes.
- [x] `runtime/celestia/shared/domain/rules/approved_by.py` — `with_approved_by(text, work_unit, decision_id)`
  inserts or replaces the one `approved_by:` line without touching another byte; `done_diff_only(before,
  after, work_unit)` proves that line is the only change — the commit must leave the rest of the plan
  identical, and the diff check is the rule the design widens.
- [x] `runtime/celestia/shared/domain/rules/test_approved_by.py` — the shipped
  `factory-plan.example.yaml` gains one line, an existing `approved_by` is replaced, a unit absent answers
  `None`, a second plan line fails `done_diff_only`, a reordered key fails it, a re-indented line fails it.
- [x] `runtime/celestia/shared/domain/rules/decision.py` — `approves_plan(record, pr, sha, work_unit)` — the
  merge's step 2 is a pure decision over one record.
- [x] `runtime/celestia/shared/domain/rules/test_decision.py` — a matching `split`, a matching `new-epic`,
  another SHA, another PR, another unit, `silver-pr` and an `escalation` subject all answer as designed.
- [x] `runtime/celestia/shared/domain/rules/staging_move.py` — `staging_move_harmless(diff_text, wiki_path)`
  answers true when every changed path is under the wiki path, or when a `sprint-status.yaml` or spec
  change holds only `done` status lines — AD-16 step 3 keeps its meaning on the Plan branch, read from the
  branch point instead of a grade.
- [x] `runtime/celestia/shared/domain/rules/test_staging_move.py` — table over a wiki-only diff, a
  status-only `sprint-status.yaml` diff, a spec `status:` diff, a rewritten plan, a changed source file
  and an empty diff.
- [x] `runtime/celestia/shared/domain/rules/github_watch.py` — `plan_cursor(document)`,
  `plan_reply_item(pr, comment, now)` and `watch_document(..., plan_prs)` — the snapshot gains the third
  cursor the amended schema requires, and the plan item names the PR.
- [x] `runtime/celestia/shared/domain/rules/test_github_watch.py` — the plan cursor reads and writes, a
  merged PR leaves it, the item's request id names the comment, the item goes to `po`.
- [x] `runtime/celestia/shared/domain/types/github_objects.py` — `PullRequestState` gains `head_branch` and
  `base_branch`; `OpenPull(number, branch)` — the merge picks its branch by the head name.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` — `read_pr` reads the two branches;
  `open_pulls`, `pull_comments`, `post_check_run`, `merge_pr` join the port — the amended egress rows.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` — the five `gh` calls, bodies on stdin, the
  `--match-head-commit` merge — one adapter, no third-party import.
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` — each new call's argv and JSON, a `gh`
  refusal mapping to the Factory code, the widened `read_pr` fields.
- [x] `runtime/celestia/shared/domain/apis/git_api.py`, `runtime/celestia/shared/api/impl/git_cli_api.py`
  — `merge_base(path, base, head)` runs `git merge-base <base> <head>`, `changed_paths(path, base, head)`
  runs `git diff --name-only <base>...<head>`, and `diff(path, base, head)` runs `git diff -U0` — step 3
  needs the branch point and the text of what moved, step 4 needs the paths.
- [x] `runtime/celestia/shared/api/impl/test_git_cli_api.py` — a two-commit repo answers the branch point,
  the changed paths and the diff; a rename answers both names; an empty diff answers nothing; an unrelated
  history answers no branch point.
- [x] `runtime/celestia/utils/error_codes.py` — `CF412 PLAN_PATH_REFUSED` — the catalogue row exists, the
  code does not.
- [x] `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` — a `plan` body is
  `read_back(summary, body, config.factory.always_review)` — the AC's first line is a rule, not the PO's
  prose.
- [x] `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` — the plan body opens with
  the understood section, then the gaps, then the areas; an empty config writes the none-note; a Story PR
  body stays unchanged.
- [x] `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` — discover open `plan/*` PRs,
  read their comments, write one `user-reply` item to `po`, move the plan cursor, drop closed PRs — AC 2.
- [x] `runtime/celestia/modules/observing/usecases/test_watch_github_usecase.py` — a User comment writes
  one item and wakes `po`, a second loop writes nothing, a merged PR leaves the cursor, a discovery failure
  keeps every cursor, an Agent's own comment is no answer.
- [x] `runtime/celestia/modules/observing/usecases/fakes.py` — the fake GitHub answers the two new reads.
- [x] `runtime/celestia/modules/delivery/models/requests/execute_request_request.py` — the `agent.request`
  params with the conditional rules the amended schema holds — the controller stays thin.
- [x] `runtime/celestia/modules/delivery/models/presenters/request_presenter.py` —
  `{request_record_id, state, outcome?, code?}` — the answer shape of `agent.request`.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` — DM check, `request.submitted`
  then `accepted`, the Plan PR branch of AD-16 §4.0 steps 1–8 (step 3 read from the PR's merge-base),
  `request.done` or `request.refused`, then one `request-outcome` item and one wake to the DM; an unbuilt
  action answers `CF611` naming it.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` — the matrix above, one
  test per row, plus a retry with the same request id that changes nothing.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` — the merge's GitHub,
  snapshot and token fakes live in the test, because no other test reads them; the git is the real
  `GitCliApi` over a local bare origin, so the commit, the push and the diff are the ones the runner makes.
- [x] `runtime/celestia/modules/delivery/delivery_controller.py`, `delivery_module.py` — `agent.request`
  on the socket — `delivery` has no controller yet.
- [x] `runtime/celestia/modules/delivery/test_delivery_controller.py`, `test_delivery_module.py` — the
  method map and the presenter's `data`.
- [x] `runtime/celestia/modules/delivery/usecases/__init__.py` — `USE_CASES` exports the new class.
- [x] `runtime/celestia/shared/domain/constants/branches.py` — `APPROVE_WORKTREE = "approve"`, the gate
  worktree the one `approved_by` commit is made in — the runner never commits in an Agent's worktree.
- [x] `runtime/celestia/apps/runner_app.py` — build the `DeliveryController`, register `agent.request`,
  pass the config to `OpenPrUseCase`, pass the gate clone, the token and the identity to the use case.
- [x] `runtime/celestia/apps/test_runner_app.py` — a bound DM's `agent.request` answers `accepted` and
  writes `request.submitted`; a non-DM caller is refused `CF201` before any record.
- [x] `skills/factory-po/SKILL.md` — `### The Plan PR` carries the read-back's two inputs, the approval
  loop (`decision record` with `pr`, `sha`, `work_unit`; the DM requests the merge), and the runner's path
  check instead of "arrives with Story 3.5".
- [x] `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` — the section names the
  three body parts, the record fields, the DM request and `CF412`; the generated command block stays the
  renderer's.
- [x] `tests/uat/testcases/TC-3.5-0{1,2,3,4}-*.md`, `tests/uat/test-plan.md` §5 — four cases and their rows.

**Acceptance Criteria:**

- Given the PO finished a split, when it runs `celestia pr open` for `plan/<slug>`, then the PR targets
  `staging` and its body opens with the read-back: what it understood, one gap list, the always-review
  areas or the note that none are named.
- Given a Plan PR waits for approval, when the User comments on it, then the watch writes one
  `inbox.item` (`user-reply`) for the PO, moves the `plan_prs` cursor, and a second loop writes nothing.
- Given a Decision Record approves the Plan PR at its head SHA, when the DM runs `celestia request merge`,
  then the runner answers `accepted`, writes `request.submitted`, checks the record and every changed
  path, adds the one `approved_by:` commit, posts `factory/graded` on the new head, squash-merges, writes
  `request.done` with `merge:<pr>:<sha>`, and sets `approved_by` on the work unit.
- Given a Plan PR with no Decision Record, or one that changes another path, when the DM asks for the
  merge, then nothing merges and `request.refused` carries `CF401`, or `CF412` naming the path.
- Given two Plan PRs, then they merge one at a time, and a `sprint-status.yaml` conflict leaves the PR
  open with `request.refused` `CF401` so the PO re-runs its BMAD step.

**AC coverage:**

- AC1 → `rules/test_read_back.py`, `modules/github_writes/usecases/test_open_pr_usecase.py`
  (`test_should_open_a_plan_pr_on_staging_with_the_summary_first_when_the_po_asks`,
  `test_should_name_the_gaps_and_the_always_review_areas_when_the_po_opens_a_plan_pr`,
  `test_should_say_that_no_area_is_named_when_the_config_sets_none`), TC-3.5-01. The "Ticket Tree
  files only" half is enforced at the merge, not at the open, so its proof is AC4's `plan_pr_only`.
- AC2 → `rules/test_github_watch.py`, `modules/observing/usecases/test_watch_github_usecase.py`
  (`test_should_write_one_user_reply_item_for_the_po_when_the_user_comments_on_a_waiting_plan_pr`,
  `…_move_the_plan_cursor_when_the_user_comments`, `…_write_no_second_plan_item_when_the_loop_runs_again`,
  `…_drop_a_merged_plan_pr_when_the_open_list_no_longer_has_it`,
  `…_keep_the_plan_cursor_when_the_open_list_fails`), TC-3.5-02. The record half is already proven by
  `modules/help/usecases/test_record_decision_usecase.py`; this Story adds the plan fields to TC-3.5-02.
- AC3 → `rules/test_plan_pr_only.py`, `rules/test_approved_by.py`, `rules/test_decision.py`,
  `modules/delivery/usecases/test_execute_request_usecase.py` (twenty-four tests, one per matrix row),
  `shared/api/impl/test_github_gh_api.py`, `shared/api/impl/test_git_cli_api.py`,
  `modules/delivery/test_delivery_controller.py`, `apps/test_runner_app.py`, TC-3.5-03.
- AC4 → `rules/test_staging_move.py`, `modules/delivery/usecases/test_execute_request_usecase.py`
  (`test_should_refuse_cf402_when_staging_moved_since_the_branch_point`,
  `test_should_merge_when_staging_moved_only_by_done_status_lines`,
  `test_should_refuse_cf401_and_leave_the_pr_open_when_github_refuses_the_merge`; the "one at a time"
  half is the runner's single worker thread at `apps/runner_app.py:323`, unchanged by this Story and
  load-bearing for every merge, so no new test asserts it), TC-3.5-03's second part, TC-3.5-04.

## Implementation Notes

- **The schemas shipped stale.** `runtime/celestia/shared/files/repositories/schemas/02-factory-records/`
  held the pre-proposal `P_REQUEST_SUBMITTED` (a `merge` still required `story_id`) and `P_DECISION`. Both
  were copied from the design package; `test_schemas.py` compares every copy byte for byte, so the copy is
  how a design change reaches the runner. `P_DECISION` had to follow for the same reason.
- **The command catalog shipped stale too.** `shared/domain/rules/agent_command_catalog.py` is generated
  from `_api.json`; without `tools/render_agent_commands.py` the RPC refused a Plan merge with
  `'story_id' is a required property`. The renderer now reports no diff.
- **`ErrorCode.GRADE_BLOCKS_MERGE` follows the catalogue's amended sentence** (a Plan PR with a Decision
  Record is mergeable), because `test_error_codes.py` holds the two equal.
- **The Story half of `merge` answers `CF611`.** A `merge` that names `story_id` is a Story PR merge: it
  needs a `grade.pr`, AD-6's status lines and the Epic 5 path. Refusing it before any record keeps a
  `request.submitted` from claiming work nobody did.
- **A retried request never merges twice.** `_outcome_of` finds the `request.done` or `request.refused`
  that names the submitted record and answers it again, so the DM's retry after a lost answer costs no
  second push and no second merge.
- **`git_test_repos.push_change` takes `start=`.** A Plan PR branches from `staging`, not from `main`; the
  test helper now says which commit a new branch starts at, and the default stays `main`.
- **The stand-in `gh` is the run harness.** The four UAT cases use the Story 2.11/2.13 stand-in and a local
  bare `origin`; no keychain, no real GitHub, no product repo.
- **A merge that landed answers done, not refused.** `gh pr merge` can succeed and lose its answer; the
  failure path re-reads the PR, and `merged_at` set means step 8 writes `request.done`. Without that, a
  lost answer would have frozen the plan as refused for good (review H1).
- **A first-sight read failure re-reads from the start.** The PR is left out of `plan_prs` until one
  comment read succeeds; the comment's request id still keeps the retry idempotent (review M1).
- **The AD-6 roots have one home.** `PLANNING_ARTIFACTS` and `IMPLEMENTATION_ARTIFACTS` sit in
  `shared/domain/constants/branches.py`; `plan_pr_only` takes them as inputs and the merge passes them, as
  the design row says (review M3).

## Spec Change Log

## Review Triage Log

Independent review of 2026-11-02. One row per finding; `fixed` names the test that proves it.

| Id | Severity | Finding | Verdict | Proof or reason |
| --- | --- | --- | --- | --- |
| H1 | High | A lost merge answer became a permanent `request.refused`: `_merge_pr` compared the head SHA without asking whether the PR had merged | fixed | `_merge_pr` now re-reads the PR and returns when `merged_at` is set; `test_should_answer_done_when_the_merge_landed_and_its_answer_was_lost` proves one `request.done`, no `request.refused`, one merge, one approval commit, and the same outcome on a retry |
| M1 | Medium | A failed first comment read recorded `now`, so the PR's comments were never read | fixed | the PR stays out of `plan_prs` when it has no cursor yet; `test_should_deliver_the_comment_when_the_first_sight_read_failed` |
| M2 | Medium | The `NO_BRANCH_POINT` matrix row had no test | fixed | `test_should_refuse_cf402_when_the_plan_head_shares_no_history_with_staging` |
| M3 | Medium | `plan_pr_only` took roots nobody passed, so the AD-6 layout had two homes | fixed | `PLANNING_ARTIFACTS` and `IMPLEMENTATION_ARTIFACTS` live in `constants/branches.py` and the use case passes both; `test_should_pass_the_bmad_roots_it_read_when_the_plan_paths_are_checked`; `test_plan_pr_only.py` keeps the default and the explicit-root rows |
| L6 | Low | `gh pr list` asked for two fields where `github.md` names three | fixed | `headRefOid` joins the argv; `test_should_list_the_open_pulls_by_number_and_head_branch_when_the_watch_discovers_them` |
| L7 | Low | Two local `plan/` prefixes and a re-spelled `origin/staging` | fixed | `PLAN_BRANCH_PREFIX` and `REMOTE_STAGING_BRANCH` in `constants/branches.py`; `github_writes.BRANCH_PREFIXES` and both use cases import them |
| L8 | Low | The Plan reply item repeats the Escalation helper | accepted | the copy keeps both halves the same shape; changing both is a refactor outside this Story |
| L9 | Low | Watch helpers take seven parameters | accepted | the Escalation half already has that shape; the refactor is the same one as L8 |
| L10 | Low | Two `_append_*_item` wrappers differ only in the log they write | accepted | same reason as L8; one shared helper would change the Escalation path too |
| L11 | Low | A controller test assigned a private attribute and asserted a stub | fixed | `test_should_answer_the_refusal_code_when_the_runner_refused_the_action` builds `DeliveryController(StubRequest(presenter))` and asserts the answer |
| L12 | Low | Check and merge lived in two lists, so AD-16 step 7's order was invisible | fixed | one ordered `events` list; `test_should_accept_then_merge_when_the_decision_record_approves_the_plan` asserts `["check", "merge"]` |
| L13 | Low | The `merge` conditional requires `pr` and `sha` but not `work_unit` | waits for correct-course | see below |
| L14 | Low | `git_test_repos.push_change` had no annotation on `start` | fixed | `start: str = "main"` |

## Waits for a correct-course pass

These need a planning-document change, which this Story may not make (Policy, `AGENTS.md`). Recorded with
`file:line` so nothing is lost.

- **L13 — a Plan merge names no `work_unit` in the contract.** `_api.json:3136-3144` and
  `03-ingress-api/rpc/agent.request.md:36` require `pr` and `sha` only, so a Plan merge without a unit
  reaches the runner and is refused `CF101` there
  (`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:153`). AD-16 step 2 needs the
  unit to find the Decision Record, so the ingress contract should require it for a Plan merge.
- **`CF402`'s catalogue message names a grade a Plan PR does not have.**
  `designs/01-project-structure/error-codes.md:30` reads "`staging` moved since the grade". The Factory's
  own message names the branch point instead
  (`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:214-228`), so the refusal is
  clear; the catalogue row is the one-line fix.
- **AC1 says the body "starts with" the read-back.** `epics.md:1127` meets the header rule that every
  Agent body opens with `**[<display name> · <Role>]**` (`designs/04-egress-api/github.md:21`). The
  read-back starts on the second block; the wording is the fix, and the runner follows the header rule.

## Design Notes

- **Step 3 reads the PR's branch point, not a grade.** `staging_move_harmless` needs a base SHA; a Plan PR
  has no grade. The base is `git merge-base origin/staging <head>` — the commit the PR branched from — so
  the rule keeps its meaning: a `staging` that moved only by `done` status lines, or only under
  `factory_wiki_path`, passes; any other move refuses `CF402`. Two consequences are correct and not
  defects. First, after another Plan PR merges, this one is refused `CF402` and goes back to the PO, which
  rebases and re-runs its BMAD step (AD-6 "On a conflict, the PR goes back to its author"). Second, a
  rebase changes the head SHA, so AD-16 step 2 needs a fresh Decision Record at the new head — the User's
  approval is bound to the SHA the User read, and FR-18 makes that binding, not a re-approval of the same
  words.
- **`CF402`'s catalogue message names "the grade".** On a Plan PR there is no grade; the message reads
  oddly. The code stays `CF402` — a second code for the same situation would split one refusal in two. The
  Factory's own message names the branch point instead, and a catalogue message that names the branch point
  is a one-line design fix for a later pass; `error-codes.md` is not edited here.
- **The squash subject falls back to GitHub's default.** The design's `--subject` shape is
  `<Story id>: <PR title> (#<n>)`; a Plan PR has no Story id. `gh pr merge --squash` then uses the PR
  title and number, which is the Plan equivalent. No new field is read.
- **`always_review` comes from `factory.toml`, not the Blueprint prose.** FR-5 says "the Blueprint
  names"; AD-22 puts the list in `factory.toml` and the spine wins. Review finding N19 names the same
  two homes; this Story reads the one machine-readable list and says "none named; you can add some" when
  it is empty.
- **The watch reads comments, not reviews.** The egress row names `reviews,comments` for "PRs that wait
  for the User (Silver, Plan)"; a Plan approval is a comment (AC 2, flow 7.3 step 4). The `reviews` half
  belongs to Silver PRs and arrives with Epic 5.
- **`factory/graded` is DQ-1.** The check-run name is still an assumption; this Story posts it with
  conclusion `success` and the outside key `merge:<pr>:<sha>`, as `github.md` fixes.
- **The approval commit is textual.** `with_approved_by` inserts one line next to the unit's `id:` and
  copies every other byte, because a YAML round-trip would rewrite comments and key order and make
  `done_diff_only` prove nothing.
- **A Plan PR merges one at a time by the runner's single worker**, and step 3 makes a second Plan PR wait
  for a rebase rather than a lock. That is AD-6's send-back rule, not a queue.

## Known limitations of this Story

- `CF402`'s catalogue message speaks of the grade; the Factory's own message names the branch point (a
  one-line design fix for a later pass).
- Two Plan PRs are serialised by the runner, not by a per-PR lock; a second request waits for the first.
- The `approved_by` text edit assumes the plan keeps BMAD's list shape (`- id:` then sibling keys). A
  plan written in flow style (one line per unit) is refused `CF401` rather than rewritten.

## Deferred items this Story closes

From `epic-3-context.md` §10, and the proposal's items:

- **G4** — one writer and one moment for `approved_by`: closed by the approval commit (rule + test).
- **G5** — the Plan PR merge branch: closed by `ExecuteRequestUseCase` and its eleven tests.
- **G6** — the Plan-path rule: closed by `plan_pr_only` and `CF412`.
- **G10** — the watch names Plan PRs: closed by `plan_prs` and the watch tests.
- **G11** — `request.submitted` writer and module: the proposal already fixed the documents; the code
  writes it in `delivery` as `runner`, proven by the use case test.
- The PO skill's "the path check arrives with Story 3.5" sentence: replaced by the runner's check.

## Seams left open (named, not built)

- **Story 3.6** — after a Plan merge the design says `SyncBoardCommand` only. The command does not exist
  yet, so this Story writes `request.done` and stops. 3.6 adds the call, and the use case gains one line.
- **Story 3.6** — the board cache write and the ready-readiness re-grade.
- **Story 3.7** — Blueprint Change PRs and the `main` → `staging` sync after a `main` change.
- **Epic 5** — the Review Lead verdict as a second precondition on the same merge branch, and the Story
  half of `done_diff_only` (AD-6 status lines).
- **Epic 6** — the Retro PR branch, which has the same "no Story id, no grade" shape.
- **Epic 3 close-out** — `epic-3-context.md` predates the approved proposal, so its Gap G4–G6, G10 rows
  are stale. Refreshed before Story 3.6, not here; this Story reads the spine and the design package as
  primary.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` — expected: every file formatted.
- `uv run --no-project --with ruff==0.17.3 ruff check` — expected: `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
  expected: the baseline 2604 plus this Story's tests, all passed.
- `node --test "installer/**/test_*.mjs"` — expected: `36 pass`, `0 fail`.
- `uv run --no-project tools/render_agent_commands.py --check` — expected: exit `0`, no output.

**UAT:** TC-3.5-01 to TC-3.5-04 run on `factory-lab` by the verifier, with `tart-box start` before the
run and `tart-box stop` before the summary.

**Results (2026-11-02):**
- `ruff format --check`: 879 files already formatted.
- `ruff check`: all checks passed.
- `pytest -q`: 2688 passed (baseline 2604, so 84 tests added; the review added four).
- `node --test "installer/**/test_*.mjs"`: 36 pass, 0 fail.
- `tools/render_agent_commands.py --check`: exit 0, no output.
- `tools/render_record_catalog.py --check`: exit 0, no output.
- TC-3.5-01 to TC-3.5-04: PASS, run `tests/uat/run/2026-11-02-09/` on `factory-lab`, VM stopped after
  the run. TC-3.5-04 passed every assertion except "the PO can rebase and record a new answer", which
  the harness did not drive. TC-3.5-02 did not assert the PO wake: the registered shell had exited.
- Falsified after the review: H1 (lost merge answer) and M1 (first-sight cursor) each fail their named
  test when the guard is removed, and pass again when restored.
