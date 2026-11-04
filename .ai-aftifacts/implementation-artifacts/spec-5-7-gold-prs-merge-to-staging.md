---
title: '5.7 Gold PRs merge to staging with no User action'
type: 'feature'
created: '2026-11-05'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: 'f222a08'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
deferred:
  - summary: >-
      `gh pr merge` needs the PR title for AC 1's subject, and `read_pr` does not ask GitHub for it.
    evidence: >-
      `epics.md:1606` fixes the subject as `<Factory Story id>: <PR title> (#<n>)`;
      `04-egress-api/github.md:30` reads `number,url,headRefOid,headRefName,state,mergedAt,baseRefName`,
      and `shared/domain/types/github_objects.py:26-38` has no `title`. The AC wins over the design
      subfolder, so this is a detail change: one additive field on the one row, with the AC clause as its
      boundary citation, written up in
      `.ai-aftifacts/implementation-artifacts/correct-course-5-7-github-read-pr-title.md` and approved by the
      Leader on 2026-11-05. Blocker: that proposal applied to `04-egress-api/github.md:30,68` (tier:
      detail; additive only). Severity: low.
  - summary: >-
      `04-egress-api/github.md:38` gives the merge a `--body <body>`, and no row names the text.
    evidence: >-
      The Field sources table (`github.md:51-69`) names `--match-head-commit` and `--subject` only, so the
      merge sends no body and GitHub composes one from the commits. Blocker: a field-source row for
      `--body`. Severity: low.
  - summary: >-
      `01-project-structure/modules.md:150` lists four commands after a Story merge (cost summary, readiness
      grade, Wiki publish, Epic restart) that belong to other Stories.
    evidence: >-
      `epics.md:1807-1810` gives `cost.summary` to Story 7.1; `epics.md:1651-1660` gives the readiness grade
      to Story 5.9; the Wiki publish is `epics.md:1920-1932` (Story 7.7) and the Epic restart is
      `epics.md:1717-1743` (Story 6.3). Story 5.7 sends none of them, and the ACs that own them add them.
      Blocker: Stories 5.9, 6.3 and 7.1/7.7. Severity: low.
  - summary: >-
      `07-sequences/03-grade-and-merge.puml:70-78` writes `grading→merging` after the `stale-base` check,
      which leaves the canon's `merging→claimed` row unreachable.
    evidence: >-
      `designs/README.md:178` gives `merging → claimed` to the DM "Merge refused `stale-base`; the Lab
      rebases (no Review Cycle)", and AD-16's closed list of two-step refusals (`ARCHITECTURE-SPINE.md:476`)
      refuses at `merging`. The code writes `grading→merging` before the stale check, so the DM's claim
      spends no Review Cycle. Blocker: the puml's step order (`bmad-correct-course`, tier: detail).
      Severity: medium.
  - summary: >-
      A quick-flow Story's `done` commit changes its spec's `status:` line only, because the flow keeps no
      second status copy.
    evidence: >-
      AD-6 (`ARCHITECTURE-SPINE.md:212-221`) mirrors status in `sprint-status.yaml` for the project flow only
      ("in the project flow, that Story's line"). `epics.md:1606` says the same. Blocker: none. Severity: low.
  - summary: >-
      The UAT harness's `pr merge` points `staging` at the merged head instead of making a squash commit, so
      a case cannot show the merged tree carrying `staging`'s earlier commits.
    evidence: >-
      `tests/uat/harness/story-3-7/fake-gh.py:195-212` sets `refs/heads/staging` to the head named in
      `--match-head-commit`. TC-5.7-02 therefore proves the harmless move by the absent `CF402`, not by the
      merged tree; the unit test covers the rule. A faithful stand-in would squash the PR tree onto
      `staging`. Blocker: the harness, tier: test bed. Severity: low.
  - summary: >-
      `01-project-structure/shared-domain.md:124` lists `commit(path, message, trailers)`, and the merge needs
      the trailer on `commit_all`, so the interface table names a method the code does not have.
    evidence: >-
      `git_api.py` carries `commit_all(worktree, message, author, trailers)`; no `commit` exists. The spec's
      Code Map said both `worktree_remove` and a trailer option were already named there. Blocker: one row of
      `shared-domain.md`, tier: doc. Severity: low.
  - summary: >-
      A GitHub refusal writes `merging → claimed`, a move the canon gives to the Delivery Manager, and the
      runner writes it as the refused request's last step.
    evidence: >-
      `designs/README.md:178` and `shared/domain/entities/run.py:40` give that move to the DM only. Without
      it a refused merge strands the Story at `merging`, where no allowed move reaches `grading` again.
      Blocker: one clause in `designs/README.md:178` and `ARCHITECTURE-SPINE.md` AD-16, tier: contract.
      Severity: low.
  - summary: >-
      `GitApi` gained `worktree_ignored(path)` and a `paths` argument on `diff`, and
      `01-project-structure/shared-domain.md:124` names neither.
    evidence: >-
      Both serve the `done` commit's two block checks and the fail-closed worktree removal. Blocker: one row
      of `shared-domain.md`, tier: doc. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** a graded PR cannot merge. `ExecuteRequestUseCase` refuses `merge` for a Story as unbuilt
(`execute_request_usecase.py:252-256`, `CF611`), `GitHubApi.merge_pr` cannot send a subject
(`github_api.py:82`), no rule checks a `done` commit, and `GitApi` cannot remove a worktree. So a Gold PR
waits for the User, which is what FR-12 and SM-4 forbid (`prd.md:270-272`).

**Approach:** one `merge` branch inside the existing use case, in AD-16's order — grade at the SHA, the one
status-line commit on top of it, `done_diff_only`, the `factory/graded` check run, the squash merge at that
head with `--match-head-commit` and the Story-id subject — plus the two run moves, one worktree removal, and
a replay of a cut request in `ReconcileRunsUseCase`.

## Boundaries & Constraints

**Always:** the merge is the runner's, for the Story named in the request, and only from `grading` (or a
crash's `merging`). The base is `staging`; a request whose PR resolves to `main` is refused before any write,
and no `push` or merge call in this path names `main`. The `done` commit changes the spec's
`status:` line and, in the project flow, this Story's `sprint-status.yaml` line plus its Epic's line when no
other Story of that Epic is unfinished — never `last_updated:` and never `## Auto Run Result`
(`ARCHITECTURE-SPINE.md:239`), and never a third path: a commit that also touches a source file is refused.
The merge names the head it merges, so a late push cannot ride in, and the `factory/graded` check run is
posted on that new head, not on X (`--match-head-commit`, AD-16 step 4). `shared/domain/` imports the
standard library only. Every refusal is one `request.refused` with its `CF` code; every success is one
`request.done` keyed `merge:<pr>:<sha>`.

**Never:** no Silver merge (Story 5.8), no readiness grade (5.9), no cost summary (7.1), no Wiki publish, no
Epic restart. No new record kind, schema, error code or config key. No `--body` invented. No GitHub approval
and no auto-merge. No edit under `.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| GOLD | `grade.pr` gold at X, PR open from `story/*` into `staging` at X, `staging` unmoved | `merging`, one status commit, `done_diff_only` passes, check run on the new head, squash merge with subject, `merged`, worktree removed | N/A |
| NO_GRADE | no `grade.pr` for this PR and SHA | no commit, run stays `grading` | `CF403` names the SHA |
| NOT_GOLD | a silver or bronze `grade.pr` at X | nothing written | `CF401` names the grade |
| STALE_BASE | `staging` gained a product file since the branch point | run moves to `merging`, then nothing | `CF402`; the DM claims, the Lab rebases |
| HARMLESS_MOVE | `staging` gained only other Stories' `done` lines or `factory_wiki_path` | the merge proceeds | N/A |
| HEAD_MOVED | the PR head is not X | nothing written | `CF402` names both SHAs |
| BAD_PR | closed PR, base not `staging`, or head branch not `story/<id>-` | nothing written | `CF101` names the branch and the base |
| MAIN_BASE | the PR's base resolves to `main` | no commit, no check run, no push, no merge event | `CF101` names `main` |
| BAD_DIFF | the spec has no `status:` line, or the commit changes a third path such as a source file | the commit is not pushed, nothing merges | `CF404` |
| NO_SPEC | the PR holds no spec, or two, for this Story | nothing written | `CF101` (R57) |
| REPLAY_MERGED | a replay after the merge landed | the answer is `request.done`, no second merge | N/A |
| REPLAY_COMMIT | a replay after the commit was pushed | no second commit; the same head merges | N/A |
| MERGE_REFUSED | GitHub refuses the merge | the PR is read again: a merged answer is done, a moved head is `CF402`, anything else is `CF401` | `CF402` / `CF401` |
| DIRTY_WORKTREE | the Story worktree holds uncommitted work | the merge lands, the worktree stays | logged |
| ALREADY_MERGED | `mergedAt` is set on the first read | `request.done`, no write | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:558-587` -- `_merge` is the Plan
  branch: read PR, `mergedAt` lookup, `_check_pr`, `_approval`, `_branch_point`, `_check_paths`, `_approve`,
  `done_diff_only`, `_merge_pr`. Rename it `_merge_plan` and keep it byte-identical; the new Story branch is
  its sibling. `:112-113` `BUILT_ACTIONS`; `:245-256` `_check_built` (drop the Story-merge refusal only);
  `:220-235` `_outcome` dispatch; `:974-980` `_open_worktree` (the gate's `approve/` worktree, reset by
  `reset_hard`); `:1009-1022` `_done`; `:1054-1067` `_state_fields` (reuse for both merge moves).
- `runtime/celestia/shared/domain/rules/staging_move.py:28-44,83-96` -- `_changes`, `_header_path`, `_path`
  parse a unified diff. Move the three into `diff_paths.py` as `changes()`; `staging_move` imports it, so
  one parser serves both checks.
- `runtime/celestia/shared/domain/rules/story_spec.py:95-115` -- `spec_status` and `_frontmatter`; export
  `frontmatter_lines` (rename `_frontmatter`) so the `done` edit reads the same block the status read does.
  `:57-69` `spec_paths(found, story_id)` finds the PR's spec by id — use it.
- `runtime/celestia/shared/domain/entities/run.py:34,39-40,45-46` -- `grading→merging` and
  `merging→merged` belong to the runner; `merging→claimed` counts no Review Cycle. `move` refuses
  `CF302`/`CF303`; never write a state record by hand.
- `runtime/celestia/shared/domain/rules/pr_grade.py:18-20` -- `GOLD`, `SILVER`, `BRONZE`.
- `runtime/celestia/shared/domain/rules/story_worktree.py:16-19,47-49` -- `story_worktree(work, lab_id,
  story_id)` and `branch_is_ours(story_id, branch)`; the merge's worktree removal and the `story/*` check.
- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:403-408` -- `_existing_grade` is the
  CF403 lookup; `:496-506` `_grade_base` is the merge-base shape.
- `runtime/celestia/shared/domain/apis/github_api.py:60,82` -- `read_pr` and `merge_pr(number, sha)`.
  `github_gh_api.py:186-205` builds `PullRequestState` positionally (the field joins at the end);
  `:241-243` is the merge call.
- `runtime/celestia/shared/domain/apis/git_api.py:50-78,89-131` -- `worktree_*`, `commit_all`, `push`,
  `ls_tree`, `diff`, `status`. Add `worktree_remove(path)` and `trailers` on `commit_all` (both are already
  named in `shared-domain.md:118`; `git.md:33,43` give the commands). `git_cli_api.py:102-111,145-158`.
- `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py:74-105` -- the loop pass; `:117`
  `_may_dispatch` gates a paused Factory. Add the replay after the dispatch loop.
- `runtime/celestia/apps/runner_app.py:596-606` -- the `ExecuteRequestUseCase` and `ReconcileRunsUseCase`
  wiring; `:364` the one worker thread; `modules/control/control_module.py:33` is the only read-only method.
- `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:75-137,215-330,1883-2030` --
  `FakeGitHub` (add `title`, `merge_pr(subject)`), `_world`, `_story_head` (a `story/*` branch on a real
  origin), `_seed_reviewing`, `_grades`, `_states`. Seed a `grade.pr` directly; do not run the grade.
- `skills/factory-delivery-manager/SKILL.md:172-191` -- `## Grade the PR` runs from `:172` to the
  `## Rescue a reviewed PR` heading at `:192`; the new `## Merge a Gold PR` goes between them, with a pointer
  in the `gold` bullet at `:182`.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_grade.py:1-122` -- the skill-text
  test shape (`section()` from `po_skill_section.py`).
- `tests/uat/harness/story-3-7/fake-gh.py:109-122,195-212,250-256` -- `pr view` passes a seeded `title`
  through, `pr merge` records its argv and moves `origin`'s `staging`, `check-runs` records the POST. No
  harness change is needed; the case seeds the PR, the grade record and the spec.
- `.ai-aftifacts/implementation-artifacts/correct-course-5-7-github-read-pr-title.md` -- NEW: the approved
  detail change that adds `title` to `04-egress-api/github.md:30,68`, with `epics.md:1606` as its boundary.
- Do not change: `_merge_plan`'s behaviour, `_approve`, `SyncStagingCommand`, `_board_status`,
  `error_codes.py`, any record schema, `agent.request.md`.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/diff_paths.py` -- NEW: `changes(diff_text) -> list[(path, lines)]`
  moved from `staging_move`. One diff parser.
- [x] `runtime/celestia/shared/domain/rules/staging_move.py` -- EDIT: import `changes`; delete the three
  moved helpers. Behaviour unchanged.
- [x] `runtime/celestia/shared/domain/rules/story_spec.py` -- EDIT: `_frontmatter` → `frontmatter_lines`.
- [x] `runtime/celestia/shared/domain/rules/done_commit.py` -- NEW, pure:
  `SPRINT_STATUS = f"{IMPLEMENTATION_ARTIFACTS}/sprint-status.yaml"`;
  `spec_status_done(text) -> str | None` (the frontmatter `status:` line → `'done'`, quoting kept; None when
  the line is absent or already `done` — the caller tells those apart with `story_spec.spec_status`);
  `sprint_status_done(text, story_id) -> tuple[str, tuple[str,...]] | None` (the one `development_status` key
  starting `<story_id>-` set to `done`, plus `epic-<n>` — `n` is the id before its first `-` — when every
  other key with that Epic's prefix is already `done`; a key already `done` is left alone; None when no key
  needs a change, which is also how a quick-flow Story with no such key answers); `done_diff_only(diff_text, spec_path, keys)`
  (every changed path is `spec_path` with a `status:` line moved to `done`, or `SPRINT_STATUS` with only
  `keys` moved to `done`; a path with no readable line, a rename or a mode change is refused).
- [x] `.ai-aftifacts/implementation-artifacts/correct-course-5-7-github-read-pr-title.md` -- NEW: the approved
  detail change that adds `title` to `04-egress-api/github.md:30,68`, boundary `epics.md:1606`; additive only.
- [x] `runtime/celestia/shared/domain/types/github_objects.py` -- EDIT: `PullRequestState.title: str`.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- EDIT: `read_pr` names `title`;
  `merge_pr(number, sha, subject=None)`.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- EDIT: `--json ...,title`; append
  `--subject <subject>` when one is given.
- [x] `runtime/celestia/shared/domain/apis/git_api.py` -- EDIT: `worktree_remove(path)`;
  `commit_all(worktree, message, author, trailers=None)`.
- [x] `runtime/celestia/shared/api/impl/git_cli_api.py` -- EDIT: `git worktree remove <path>` (no `--force`,
  so git refuses a tree it cannot prove clean); `worktree_ignored(path)`; `diff(..., paths)`; `--trailer
  <key>=<value>` per trailer.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- EDIT: `_check_built` stops
  refusing a `merge` that names a Story; `_outcome` sends it to `_merge_story` and every other merge to the
  renamed `_merge_plan`. `_merge_story` in AC 1's order: read the PR (a merged one answers done) → `_story_pr`
  (`CF101`: open, base `staging`, branch `story/<id>-`) → `_gold_grade` (`CF403` no record, `CF401` not gold)
  → head is not X (`CF402`) → append `grading→merging` (or keep `merging`) → `_done_commit` → `_merge_story_pr`
  (check run `factory/graded` at the new head with `external_id merge:<pr>:<head>` and `output.title` the
  grade, then `merge_pr` with the subject) → append `merging→merged` → `_remove_story_worktree` →
  `_done(..., f"merge:{pr}:{sha}")`. `_done_commit` opens the approve worktree at X, finds the spec with
  `spec_paths`, edits it and — in the project flow, when the PR holds `SPRINT_STATUS` — the sprint lines,
  commits `<story id>: done` with the `Factory-Agent: runner` trailer (`git.md:33`), reads
  `done_diff_only`, and pushes the branch (`CF404` before the push; no file written and no commit when both
  already read `done`). `_remove_story_worktree` finds `story_worktree(home.work, run.lab_id, story_id)` and
  removes it only when `git.status` and `git.worktree_ignored` are empty and no live Dev Agent session holds
  it (`CF`-free, logged otherwise). The two state records use
  `runner:merge-state:<pr>:<sha12>` and `runner:merged-state:<pr>:<sha12>`. A GitHub refusal re-reads the PR:
  merged → done, moved head → `CF402`, else `CF401` and `merging→claimed` so the Lab takes the Story back.
  The base is read again right before `merge_pr`. After a landed merge the Story's board column is written
  once, keyed on the `merged` record. `_moved_base(sha, remedy)` holds the
  fetch/merge-base/`staging_move_harmless` logic for both branches; `_branch_point` and the Story path pass
  their own remedy sentence.
- [x] `runtime/celestia/modules/delivery/usecases/reconcile_runs_usecase.py` -- EDIT: take the request use
  case; after the dispatch loop, replay every `request.submitted` in `requests.jsonl` that has no
  `request.done`/`request.refused` naming it, whose `action` is in `BUILT_ACTIONS`, by rebuilding
  `ExecuteRequestRequest` from the record (`agent` → `agent_id`, `request_id`, and the `action`, `story_id`,
  `pr`, `sha`, `lab_id`, `work_unit`, `names`, `board_status` fields) with `Role.DELIVERY_MANAGER` and
  calling `execute()` — the request id makes the second `request.submitted` a no-op
  (`jsonl_record_repository.py:70-80`). One `FactoryError` never stops the pass.
- [x] `runtime/celestia/apps/runner_app.py` -- EDIT: pass the delivery use case to `ReconcileRunsUseCase`.
- [x] `skills/factory-delivery-manager/SKILL.md` -- EDIT: `## Merge a Gold PR` between `## Grade the PR` and
  `## Rescue a reviewed PR`; the `gold` bullet points at it. The section names: merge only a `gold` grade at
  the SHA you asked about; the request with `action: merge`, `story_id`, `pr`, `sha` and `request_id`
  `delivery-manager:request:merge:<pr>:<sha12>`; read the answer in the inbox item; `CF402` → `celestia run
  set` `to: claimed` after the Lab rebases, which spends no Review Cycle and needs a new grade; `CF401` and
  `CF403` → ask for a grade at the head; `CF404` → raise an Escalation. Then, in the same section, the board
  column: `celestia board status` with the column `Merged` (D15, `board.jsonc:7`), after the `merged` answer.
  These two halves are the only model-driven clauses of the AC — AC 1's `And` (the board becomes done) and
  AC 2's recovery (the Lab rebases, no Review Cycle) — and both get skill-text tests.
- [x] `runtime/celestia/shared/domain/rules/test_done_commit.py` -- NEW: the spec edit (quoted, unquoted,
  already done, no status line, a `status:` line below the frontmatter untouched), the sprint edit (story
  line, last Story's Epic line, an Epic with one unfinished Story, no such key, indent and trailing comment
  kept, file ends without a newline), and `done_diff_only` (spec only, spec + story line, story + Epic,
  `last_updated:` touched, a product path, a second Story's line, an unasked Epic line, a rename, a mode
  change, an empty diff).
- [x] `runtime/celestia/shared/domain/rules/test_staging_move.py` -- EDIT: the `changes` extraction leaves
  every case as it is.
- [x] `runtime/celestia/shared/domain/rules/test_story_spec.py` -- EDIT: the renamed reader.
- [x] `runtime/celestia/shared/api/impl/test_git_cli_api.py` -- EDIT: `worktree_remove` removes the folder
  and the admin entry; `commit_all` writes the trailer.
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` -- EDIT: `read_pr` asks for `title` and
  answers it; `merge_pr` sends `--subject` when given and omits it otherwise; the recorded `pr merge` argv
  names no base, so the squash target is the PR's own base.
- [x] `runtime/celestia/shared/api/impl/test_main_untouched.py` -- NEW, structural over `runtime/celestia`,
  read by AST: the only call site of `merge_pr(` is `modules/delivery/usecases/execute_request_usecase.py`;
  inside that file no `push(` or `merge_pr(` argument expression names `MAIN_BRANCH`, `REMOTE_MAIN_BRANCH` or
  the literal `main`, and the only branch the merge sends is the PR's own head (`STAGING_BRANCH` is the
  target it was checked against). A new main-naming call fails the test.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` -- EDIT: drop the
  `story_id` row from `test_should_refuse_cf611_when_the_action_is_not_built`; then GOLD end to end, `CF403`
  for no grade and for a grade at another SHA, `CF401` for silver and bronze, `CF101` for a closed PR, a
  `main` base and another Story's branch, `CF402` for a moved head, `CF402` for a product move of `staging`
  with the run ending at `merging`, the harmless move (another Story's `done` line + a wiki path), the commit's
  two lines read back with `git show --unified=0`, `CF404` for a spec with no status line, `CF404` when the
  commit also carries a source file (a stray `src/stray.py` in the approve worktree, which `commit_all` stages
  and `done_diff_only` must refuse, with no push and no merge event), `CF101` for a PR with no spec, `CF101`
  with no merge event for a PR whose base is `main`, the subject, the check run posted to the NEW head (the
  test reads the posted `head_sha`, asserts it is the commit the runner made and not X, and reads
  `external_id merge:<pr>:<head>`), `grading→merging` then `merging→merged`, the worktree removed when clean
  and kept when dirty, a replayed request after the commit pushed that writes no second commit, an
  already-merged PR, and a GitHub refusal that answers `CF401`.
- [x] `runtime/celestia/modules/delivery/usecases/test_reconcile_runs_usecase.py` -- EDIT: a submitted record
  with no outcome reaches the replay; one with an outcome does not; an unbuilt action does not; a paused
  Factory replays nothing; one raising action does not stop the pass.
- [x] `runtime/celestia/apps/test_runner_app.py` -- EDIT: a bound DM's Story `merge` answers `CF403`, not
  `CF611`; the runner's executor is one worker and `READ_ONLY_METHODS` holds `control.status` only.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_merge.py` -- NEW: the section's
  place, its request fields and request-id shape (against the use case's own constant), the four codes, the
  no-Review-Cycle claim, the `gold` bullet's pointer, and the board column `Merged`.
- [x] `tests/uat/testcases/TC-5.7-*.md`, `tests/uat/test-plan.md` -- NEW: the five cases below.

**Acceptance Criteria:**
- Given a Gold grade at X and an open Story PR into `staging` at X, when the DM requests `merge`, then one
  commit lands on X that changes only the spec status line and, in the project flow, the Story's and the last
  Story's Epic line in `sprint-status.yaml`.
- Given that merge, then `factory/graded` is posted with `head_sha` = the new head (never X), the squash
  merge names `--match-head-commit <new head>` and the subject `<Story id>: <PR title> (#<n>)` into the PR's
  base, and the state log reads `grading → merging` then `merging → merged` at that SHA and PR.
- Given a commit the runner would make that also touches a source file, then `done_diff_only` refuses it,
  nothing is pushed and nothing merges (`CF404`).
- Given no grade at X, when the DM requests `merge`, then the answer is `CF403`; given a silver or bronze
  grade at X, `CF401`; neither writes a commit.
- Given `staging` moved by a product file, then `CF402` and the run stays at `merging` so the DM's claim
  spends no Review Cycle; given only other Stories' `done` lines or `factory_wiki_path`, the merge proceeds.
- Given a merge request cut after the commit but before the merge, then the next loop's replay merges once,
  with no second commit and no second merge.
- Given any merge request, then it runs on the runner's one worker thread, a PR whose base resolves to `main`
  is refused with `CF101` and no merge event, the squash target is the PR's own base (checked to be
  `staging`), and no `push` or `merge` argument in the path names `main`.
- Given a merged Story whose worktree has no uncommitted work, then the worktree is removed; given
  uncommitted work, it stays.

## Implementation Notes

**A `merging` run proceeds at the graded SHA, or at the runner's own `done` commit.** The canon order is
the PR's shape, the grade, then the head. The head may be X; or, when `merged_at` is set, the `done` commit
the merge already landed; or a head whose parent is X and whose diff is only the status lines
`done_diff_only` allows (`status_lines_only`), which is exactly what a cut after the push leaves. Anything
else is a move: `CF402`, and the DM grades the new head. That keeps AC 3's replay honest and still refuses an
arbitrary push past X.

**A merged PR still writes `merged` and removes a clean worktree.** The `merged_at` branch runs the same two
steps before it answers, so a crash between `merge_pr` and the `merged` record cannot leave the run at
`merging` for ever, with its worktree on disk. `_merged` answers whether this call wrote the record, and the
board write keys on that answer: once per landed merge, never on a later replay.

**The base is read twice.** `_story_pr` checks it before the grade, and it is checked again right before
`gh pr merge`, because `merge_pr` merges into whatever base the PR names at that moment; a retarget to `main`
answers `CF101` and no merge event.

**The `done` commit is proven per file.** A stray file in the approve worktree is caught by the changed-path
set, and each block is read against the base that makes it a status-only move: the spec against X, the
`sprint-status.yaml` block against `staging`, because the file is read there as it will stand after this
merge. Two Stories of one Epic merged in the same window then see each other's `done` line, and the Epic
line flips with the last of them.

**A refused merge hands the Story back.** A GitHub refusal that is neither "already merged" nor "head moved"
writes `merging → claimed` and answers `CF401`, so the next loop re-dispatches the Story and no retry is
stranded at `merging`, where no allowed move reaches `grading` again. The canon gives that move to the
Delivery Manager, whose request this is; the runner writes it as the request's last step.

**Worktree removal fails closed.** No `--force`: git itself refuses a tree it is not sure of. The check
before it counts ignored files (`worktree_ignored`) and a live Dev Agent session, both of which keep the
worktree, and any error keeps it too.

**A spec with no `status:` line is `CF404`, not "already done".** `spec_status_done` answers None both for a
missing line and for `status: done`, so `_done_commit` tells them apart with `story_spec.spec_status`: a
missing line is the BAD_DIFF row, an existing `done` is a replay. A `sprint-status.yaml` with no line for
the Story is `CF404` too, so the commit never leaves the Story line stale.

**`sprint_status_done` answers the edited text and the keys it moved.** The caller needs the text to write
and `done_diff_only` needs the keys, so one read serves both and the edit is computed once.

## Spec Change Log

- 2026-11-05, fix round 1 (review):
  - `merged_at` also writes `merged` and removes a clean worktree before it answers.
  - The head guard refuses `CF402` for any head past X; only a merged PR is exempt.
  - The base is re-read right before `merge_pr`; a retarget to `main` answers `CF101`.
  - The merge writes the board column `Merged` once, keyed on the `merged` record.
  - `worktree_remove` drops `--force`; `worktree_ignored` and a live Dev Agent session keep the tree.
  - The sprint edit reads `staging`'s copy, and each block is diffed from the base that makes it status-only.
  - A non-stale GitHub refusal writes `merging → claimed` and answers `CF401`.
  - A `sprint-status.yaml` with no line for the Story answers `CF404`.
- 2026-11-05, fix round 2 (review):
  - The head guard accepts a head whose parent is X and whose diff is only the status lines
    (`status_lines_only`), so AC 3's cut-after-push replay merges once; an arbitrary push still answers
    `CF402`. The Implementation Notes and this log now say what the code does, and the matrix row stands.
  - `## Verification`'s UAT table is NOT RUN, matching `tests/uat/test-plan.md`.
  - The five UAT cases fix run `2026-11-05-11`'s defects: the real `celestia inbox`, TC-02's record folder,
    TC-03's `src/` and plan entry, TC-04/05's restart after the seed, and TC-05's computed `dirty` flag.

## Review Triage Log

## Design Notes

**`merging` is written before the stale-base check, against the puml.** `designs/README.md:178` gives the
DM `merging → claimed` for "Merge refused `stale-base`; the Lab rebases (no Review Cycle)", and
`run.py:46` keeps that row out of `REVIEW_CYCLE_MOVES`. A refusal at `grading` would have no legal way back
to the Lab except `grading → claimed`, which spends one. So the order is: grade check (`CF403`/`CF401`) →
`grading → merging` → stale-base (`CF402`) → the commit. The puml (`03-grade-and-merge.puml:70-78`) shows
the check first; the canon table wins on run states, and this is reported as a detail change.

**`CF403` versus `CF401`.** `CF403` is "this SHA has no grade": no `grade.pr` names this PR and SHA, or the
grade names another SHA — the fix is to grade. `CF401` is "the grade does not allow a merge": a grade exists
at X and is not `gold` (a Silver PR is Story 5.8, a Bronze one goes back to the Lab).

**The check order.** The PR's own shape comes first (`CF101`: open, base `staging`, this Story's branch),
because a request that names another PR's branch or base is not about a grade; then the grade at X
(`CF403`/`CF401`); then the head (`CF402`: X is no longer the head); then `merging`; then the base move
(`CF402`). The Plan branch sets the same precedent (`_check_pr` before `_approval`).

**The board's word is `Merged`.** AC 1 says "the board status becomes done"; `board.jsonc:7` and
`03-grade-and-merge.puml:110` name the column `Merged`, and `_board_status` refuses a column the board does
not hold (`CF101`). The merge writes the column itself, once per landed merge, from the same `board.json`
cache the sync writes, so AC 1's `And` does not wait for the DM's turn; the DM's `celestia board status` in
the skill is the retry when the cache had no item.

**What `done_diff_only` proves.** The runner builds the commit itself, so the diff check is not a guess about
someone else's work: it proves the commit it just made holds no third change — a `last_updated:` touch, an
Epic line moved too early, a source file the approve worktree carried (`commit_all` stages everything under
the worktree, so the check is what stops it). It reads `git diff -U0 X..head`, the
same command `git.md:32` gives. A path whose content the diff cannot show is refused, as
`staging_move.py:21-23` already decides for a base move.

**Idempotency without a key on the commit.** A push is not one of AD-16's keyed outside actions (PR, issue,
comment, merge). The merge's key is `merge:<pr>:<sha>` in `request.done`, and `mergedAt` is the lookup before
any merge (`github.md:38`). A `merging` run whose head is X writes the commit; one whose head has moved past X
is `CF402`, so an ungraded head never rides in through a crash. `_done_commit` still reads the two files
before it writes, so the rare subtree that already says `done` answers its head and commits nothing.

**The subject needs the PR title.** AC 1 fixes `<Story id>: <PR title> (#<n>)`; `read_pr` reads no title
today. The AC wins over the design subfolder, so `title` joins that one row as an additive **detail** change,
written up with the AC clause as its boundary in
`.ai-aftifacts/implementation-artifacts/correct-course-5-7-github-read-pr-title.md` (deferred entry 1). The
plan's Story title would avoid the change but can drift from a retitled PR, and the retrospective matches
commits by id prefix either way.

**One merge at a time, and no `main`.** `apps/runner_app.py:364` gives the runner one worker thread, and
`rpc_server.py:143` sends every method but `control.status` there, so two merge requests serialize; the
second finds `mergedAt` set. `merge_pr` takes a number and a head and nothing else, so it merges into the
PR's own base — the base check before it is the whole guard, and it is proven, not asserted: `_story_pr`
refuses a base that is not `staging` (`CF101`, no merge event), `merge_pr` is called from this one place in
the runtime, and `test_main_untouched.py` reads the merge path's AST to show that no `push` or `merge`
argument names `main` (`MAIN_BRANCH`/`REMOTE_MAIN_BRANCH` occur only in reads such as `main_sha`). AD-7's
ruleset is the second layer, and it is POST-MVP.

**Worktree removal.** `git.md:43` allows it "after `git status --porcelain` is empty or the work is pushed".
AC 5 is narrower — only when there is no uncommitted work, no ignored file and no live Dev Agent session — so
a dirty worktree stays, the removal is logged, and `RefreshWorktreesUseCase` keeps showing it `dirty` until
the Lab commits or the DM parks the Story. The command carries no `--force`, so git is the second refusal.
The removal runs after the `merged` record and never fails the merge.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `953 files already formatted`, exit 0.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4604 passed` (baseline 4498, plus 106 of this Story's tests).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Manual checks:**
- `git status --porcelain .ai-aftifacts/planning-artifacts` names `04-egress-api/github.md` only: the
  approved detail change of `correct-course-5-7-github-read-pr-title.md`, applied before this Story. No
  other design file was edited.
- The state log of a real merge reads `grading merging` then `merging merged`, and its two records carry the
  same SHA and PR: `test_should_move_grading_to_merging_to_merged_when_the_merge_lands` reads exactly that.

### UAT

Run on the Tart VM `factory-lab` with `tart-box start` (headless), `tart-box stop` after. The harness is
`tests/uat/harness/story-3-7/`, unchanged. Story 5.7: 5 PASS, 0 FAIL, 0 BLOCKED; 35 of 35 checks passed. No
product defect. No real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.7-01 | PASS | `tests/uat/run/2026-11-05-12/` | One `pr merge` argv held `--squash --match-head-commit 43422e01ac1e` and `--subject "5-7: Gold PRs merge to staging (#51)"`, `factory/graded` landed on the new head, the state log read `grading merging` then `merging merged`, the clean worktree was gone, and the DM inbox held one `request-outcome` `merged` (9/9) |
| TC-5.7-02 | PASS | `tests/uat/run/2026-11-05-13/` | `staging` held `sprint-status.yaml` and `docs/wiki/Home.md` only; the answer was `ok PR 51 squash-merged to staging at f094dbd2…`, `codes []`, `merges 1`, and the state read `merging merged` (5/5) |
| TC-5.7-03 | PASS | `tests/uat/run/2026-11-05-12/` | The request answered `accepted` with `CF402`, no merge and no check run was logged, the run ended at `merging`, and the DM's claim wrote `merging → claimed` with `review_cycle` still 1 (6/6) |
| TC-5.7-04 | PASS | `tests/uat/run/2026-11-05-12/` | One `request.done` named the cut record, one merge and one check run were logged, and the PR branch held one new commit (5/5) |
| TC-5.7-05 | PASS | `tests/uat/run/2026-11-05-12/` | The clean worktree was gone after its merge; the dirty one stayed on disk and `worktrees.json` named it `dirty: true` (10/10) |

Runs `2026-11-05-11` (0 PASS, 5 FAIL) and `2026-11-05-12` (4 PASS, 1 FAIL) came first and every failure sat
in case material: in run 11, `celestia inbox --n 5` was refused `CF101`, TC-02's seed had no record folder and a
diff assertion that can never hold, TC-03's seed had no `src/` and no plan entry so its claim answered
`CF411`, and TC-04's and TC-05's seeds appended to the write journal while the runner's cached copy was live,
so the loop quarantined the records as strays; run 12's TC-5.7-02 alone failed, because its seed added a whole
`sprint-status.yaml` to `staging` instead of moving one line to `done`, and the product's `CF402` was correct.

**AC coverage:** AC 1 by TC-5.7-01 for the status-only commit and by TC-5.7-02 for the harmless move; AC 2 by
TC-5.7-01 for the check run at the new head, the merge argv and the two state moves; AC 5 by TC-5.7-03 for
`CF402` with the run at `merging` and the cycle unchanged, and by TC-5.7-02 for the harmless half; AC 6 by
TC-5.7-04 for the one replay; AC 8 by TC-5.7-05 for both worktree halves.

**What stays unproven:** AC 3 (`CF404` for a commit that also carries a source file) and AC 4 (`CF403` no
grade, `CF401` not Gold) have no UAT case and rest on `test_execute_request_usecase.py`; AC 1's board `And`
has no case that seeds a board item, so the merged run logged only "the board cache holds no item; the merge
continues" and the write rests on `test_should_write_the_merged_column_once_when_the_merge_lands`; AC 7's "no
path to `main`" rests on `test_main_untouched.py` and the runner's single worker, not on a case; the harness's
`pr merge` points `staging` at the merged head instead of making a squash commit, so TC-5.7-02 proves the
harmless move by the absent `CF402`, not by the merged tree (register entry, harness tier); and every run used
the fake `gh`, so no real GitHub merge happened.

## Deferred

See the frontmatter: the PR title in `read_pr` (tier: detail, approved in
`correct-course-5-7-github-read-pr-title.md`), the merge body, the after-merge commands of later Stories, the
puml's step order, the quick flow's single status line, the harness's ref-moving `pr merge`, the
`shared-domain.md` `commit` row, and the runner-written `merging → claimed`.

## UAT cases

**TC-5.7-01 — A Gold PR merges at the graded SHA with its status commit.** Seeds the harness, then one Story
branch `story/5-7-merge-proof` from `origin/staging` holding
`.ai-aftifacts/implementation-artifacts/spec-5-7-…md` with `status: 'in-review'` and, at the same folder,
`sprint-status.yaml` whose `development_status` holds `5-7-…: in-review`; seeds `runs/5-7/grades.jsonl` with
one `gold` `grade.pr` at that SHA, `runs/5-7/state.jsonl` ending `grading`, a worktree
`work/lab-1/story-5-7` with no uncommitted work, and `gh-state.json`'s PR 51 (`title`, head, `story/…`, base
`staging`, `OPEN`). The DM runs `celestia request merge`. The case reads: the `merges` entry's argv holds
`--squash`, `--match-head-commit <new head>` and `--subject "5-7: … (#51)"`; `git show --unified=0` on the
new head lists exactly the `status: 'done'` and `5-7-…: done` lines; `check_runs[-1]` is `factory/graded` at
that new head with `external_id merge:51:<head>`; `state.jsonl` reads `grading merging` then
`merging merged`; `work/lab-1/story-5-7` is gone; and the DM's inbox holds one `request-outcome` `merged`.

**TC-5.7-02 — `staging` moved only by a `done` line and a wiki path.** The same seeds, with a fresh commit on
`origin/staging` that moves another Story's `sprint-status.yaml` line to `done` and adds `docs/wiki/Home.md`.
The merge still lands, and the merged `staging` head holds both changes.

**TC-5.7-03 — `staging` moved by a product file.** The same seeds, with a commit on `origin/staging` that adds
`src/late.py`. The request answers `accepted` with `code: CF402`, one `request.refused` names `CF402`, no
merge and no check run is logged, the state log ends at `merging`, and the DM's `celestia run set` `to:
claimed` writes `merging claimed` with an unchanged `review_cycle`.

**TC-5.7-04 — A cut merge request is replayed.** After the TC-5.7-01 seeds, one `request.submitted` `merge`
record with no outcome is appended to `requests.jsonl` (and to the write journal). Within one loop the runner
merges once: one `request.done` names that record, one `merges` entry exists, and no second commit rides on
the PR branch.

**TC-5.7-05 — A worktree is removed only when clean.** TC-5.7-01's seeds prove the clean case. The case
re-seeds a second Story with an uncommitted file in `work/lab-1/story-5-7`, merges it, and finds the worktree
still on disk with `worktrees.json` naming it `dirty: true`, and the merge itself `done`.
