---
title: 'Story 11.5: Work of the same kind shares one PR'
type: 'feature'
created: '2026-12-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'db6aee5bcedfb66481c72c2ec517f3d827abb4b4'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-11-context.md'
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-11-decisions.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** GitHub shows the User too many PRs. Each Wiki change, Factory change, plan change and section-hash change opens its own PR (`epics.md:3149`).

**Approach:** Build the nine criteria of Story 11.5: one Wiki PR per local day; one open Plan PR per work unit and one open Blueprint Change PR per author Role and grade (`pr open` refuses a second); one Proposal PR per day with one row per change; `celestia request refresh-refs` renews hashes with no PR; one setup Story per work unit. Add the approved repairs (decisions 6, 9, 10, 13; Wiki loop isolation; the wrong Proposal example).

**Approved by `team-lead` for the User, 2026-12-30** (decision rows 13, 16, 17, 18):
- The runner lists the open shared PRs in the Operations Director's `daily-review` item. A failed GitHub read still writes the item, without the list. An empty list adds no text. The review never waits on GitHub.
- `refresh-refs` needs `story_ids` and `sha`. `sha` = the `staging` commit that the PO checked, and it must be on the history of `origin/staging`. The runner hashes the sections at `sha`.
- `pr open` refuses `CF101` a `plan/`, `blueprint/` or `proposal/` branch whose PR merged. Never a Story or Setup branch. A repeat of the request that opened that PR still answers that PR.
- Config folder: only `.factory-runtime/config/profiles/*.toml` and `term-sets/*.toml` become harmless. `factory.toml` keeps its switches rule. Every other file in `config/` counts.

## Boundaries & Constraints

**Always:** Spine over PRD. Generated files from `render_records.py` / `render_api.py` only. Tests first; each criterion has a named test. `ExecuteRequestUseCase` gets dispatch lines only. One commit per part.

**Never:** Change `gold_approver` / `silver_approver` in harmless switches. Edit intent, PRD, spine or designs beyond: plan change section 5, planner report section 4, the four points of the brief. A new config key. A merge, push or GitHub call by the builder. A guard for web text.

**How to work:** Work only in this worktree; never `cd` to the main checkout. Commit on the current branch only, one commit per part, Conventional Commits, no `Co-Authored-By` and no AI attribution line. `git add` by path, never `-A`. Never edit `current-situation-epic-11.md`, `epic-11-decisions.md` or `report-epic-11-plan.md`. Never a bare `git stash`. Never touch `.env`, a keychain or the User's tmux. No name of another product, no email address, no home path in a file or commit message. Do not start the VM. A permission denial is final: report it. When the design conflicts with this spec or a needed design edit is outside the allowed list, stop and report it; do not edit.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected | Error |
|---|---|---|---|
| Wiki, same day | publish merged today, Wiki changed again | no PR, `wiki-current` | N/A |
| Wiki cut yesterday | pending, merges today | day = today, no 2nd PR today | N/A |
| Old state file | no `day` key | counts as not published | N/A |
| Wiki publish or board sync fails | step raises | state commit still runs; failure is logged and raised | not swallowed |
| Second Plan PR | open `plan/*` PR shares a unit | refused | `CF101`, names PR and branch |
| Retry of own PR | same branch has open PR | same PR answered, no check | N/A |
| Retry after merge | the branch's merged PR body holds this request's key | that PR answered | N/A |
| Merged branch | `plan/`, `blueprint/`, `proposal/` branch with a merged PR | refused: start a new branch from the base | `CF101` |
| Merged-PR read fails | GitHub error | no PR opened | `CF501`/`CF502`, retry same id |
| Daily list | open Factory `plan/`, `blueprint/`, `proposal/` PR, not draft, no `Manual` | named in the `daily-review` item | read fails: item written without list |
| Blueprint, same Role and grade | open `blueprint/*` PR | refused | `CF101`, names PR and branch |
| Blueprint, other grade or other Role | open PR | new PR opens | N/A |
| User merged a Blueprint PR | several changes in it | one row; its undo takes back the whole PR | N/A |
| Old director call | `change` + `reason` | refused | `CF101`, names `changes` |
| Old record replay | `request.submitted` holds `change`, `reason` | merges as list of 1; record identity unchanged | N/A |
| refresh-refs | named Stories drifted | one commit on `staging`, only those hashes | N/A |
| refresh-refs repeat | same `request_id` | first answer, no 2nd commit | N/A |
| refresh-refs, nothing to write | plan already records the hashes of `sha` (also a replay after a crash between push and `request.done`) | done, no commit | N/A |
| refresh-refs, section moved | a named section at the tip differs from that at `sha` | nothing written; compared again at the new tip after a rejected push | `CF402` |
| refresh-refs, bad `sha` | not on the history of `origin/staging` | nothing written | `CF101` |
| refresh-refs race | push rejected | fetch, compare again, redo once | second reject: retryable push code |
| refresh-refs, Story not in plan | any named id unknown | nothing written | `CF411` |
| refresh-refs, section gone | any named ref missing at `sha` or the tip | nothing written | `CF101`: change it by Plan PR |
| refresh-refs, other caller | not PO | nothing written | `CF201` |
| Staging move | `config/profiles/x.toml`, `config/term-sets/x.toml` | harmless | N/A |
| Staging move | `config/quality.toml`, an unknown file in `config/`, a file in a subfolder of `profiles/` | not harmless | `CF402` |

</frozen-after-approval>

## Code Map

Paths from `runtime/celestia/`.

- `modules/publishing/usecases/publish_wiki_usecase.py:33` -- gate; compares digest only. `commands/handlers/publish_wiki_handler.py:101,114,120,133,137` -- each `WikiPublishState(...)` must keep the day. `shared/domain/types/wiki_publish.py:18`, `shared/files/repositories/json_wiki_publish_repository.py`.
- `modules/publishing/publishing_controller.py:30-32` -- a refused publish skips `_commit_state`.
- `modules/delivery/usecases/execute_request_usecase.py:1057,1084,1600` -- Retro publish: remove. `:195` `BUILT_ACTIONS`, `:388` caller check, `:364` dispatch.
- `modules/github_writes/usecases/open_pr_usecase.py:118` -- own-PR lookup; new checks go after it. `:192` `_affected_units` sees new units only.
- Reuse: `GitHubApi.open_pulls` / `pull_paths` / `read_pr`, `pr_owner` (`github_writes.py:199`), `blueprint_grade`, `review_at`, `section_hash`, `with_approved_by` block finder (`approved_by.py`), push-with-one-retry shape (`sync_staging_handler.py` `_merge_staging`), `_open_worktree` / `approve/` worktree (`execute_request_usecase.py:2448`).
- `modules/delivery/usecases/merge_proposal_usecase.py:79,201`, `models/requests/execute_request_request.py`, `usecases/reconcile_runs_usecase.py:45` (`REQUEST_FIELDS`), `:295` (Role at replay: needs PO).
- `shared/domain/rules/change_issue.py:119` -- one row per PR; `:57` body, `:75` pictures.
- `shared/domain/rules/agent_command_catalog.py:1248` -- `agent.request`: roles add `po`.
- `shared/domain/rules/staging_move.py:23,27` -- `PRODUCT_CHECKS`, `FACTORY_SWITCHES`.

## Tasks & Acceptance

**Execution (one commit each):**
- [x] (a) Wiki: `WikiPublishState.day` = local day of last merge; gate in `publish_wiki_usecase.py`; remove Retro publish; `loop` isolates publish and board from the state commit; `modules.md:178`, `epics.md:161`; remove deferred loop item.
- [x] (b) One open PR: new pure rule `shared/domain/rules/open_pr_limit.py` (units of a Plan PR; grade match); checks in `open_pr_usecase.py`, which fetches first; merged-branch refusal with a new `GitHubApi.merged_pulls(branch)` = `gh pr list --head <branch> --state merged --json number,url,body` (runs only when `find_pr` answers none); open PRs in the `daily-review` item (`announce_daily_review_usecase.py`, `daily_review.py`, `runner_app.py`); `_api.json` `CF101` text, `github.md`, `shared-domain.md`, `modules.md`. The `CF101` message names the open PR and its branch and says: commit the change on that branch, push it, open no new PR.
- [x] (c) `changes` list (1 to 20 entries, each text ≤ 600, no record id); replay of old record; rows per change; one picture per PR; `_api.json`, `_catalog.json`, `P_REQUEST_SUBMITTED`, `change-issues` note.
- [x] (d) New `modules/delivery/usecases/refresh_refs_usecase.py`; `story_ids` and `sha` required for this action; PO as caller; then drift health + plan tree refresh; `RequestAction`, `_api.json`, `_catalog.json`, `git.md` row, `modules.md`.
- [x] (e) Repairs: `bronze_approver` switch and comment; only `config/profiles/*.toml` and `config/term-sets/*.toml` (direct children) become harmless in `staging_move.py`; AD-16 `:507` (that list and the two switches), `shared-domain.md:68` say the same; remove closed deferred items.
- [x] (f) Skills (PO, Architect, Operations Director, Review Lead, Delivery Manager) with prose tests; `docs/setup-guide.md` upgrade part; UAT cases `TC-11.5-01..04`, `test-plan.md`.

**Acceptance Criteria:** `epics.md:3149`, all nine. Named tests:

| # | Test |
|---|---|
| 1 | `test_publish_wiki_usecase.py` (same day, next day); `test_execute_request_usecase.py` (Retro merge sends no publish) |
| 2 | `test_operations_director_skill_proposals.py`; `TC-11.5-02` |
| 3 | same; `test_open_pr_usecase.py` (second Proposal PR opens while one is open); `TC-11.5-02` |
| 4, 5 | `test_open_pr_usecase.py`, `test_open_pr_limit.py` |
| 6 | `test_change_issue.py`, `test_merge_proposal_usecase.py`, `test_reconcile_runs_usecase.py`; `TC-11.5-04` undo |
| 7, 8 | `test_refresh_refs_usecase.py`, `test_blueprint_refs.py`, `test_blueprint_drift.py` |
| 9 | `test_po_skill_setup_stories.py`; `TC-11.5-03` |

## Implementation Notes

- **Change number** = place of the row among the rows of the same PR. `change-issues.json` gets no new field. An old request record with `change` and `reason` replays as a list of 1.
- **Grade order.** `grade.pr` is a fact at a SHA. The Delivery Manager skill therefore has the PO check a drifted Story before the first grade.
- **GitHub stand-in** (`tests/uat/harness/story-3-7/fake-gh.py`): `pr list --head` keeps `--state`; `list_created` in the state file also lists the PRs that `pr create` made.
- **VM cases** `TC-11.5-01` to `04`: not run. Their shell and Python blocks parse; no block ran against the harness.

## Spec Change Log

## Review Triage Log

| # | Finding | Verdict | Route | Evidence |
|---|---|---|---|---|
| 1 | Gap: nothing fails when the drift reconcile after `refresh-refs` is removed | medium | patch | read the test; no health assert |
| 2 | Gap: the hashes-only guard has no test | medium | patch | guard protects a direct push to `staging` |
| 3 | Gap: CRLF byte preservation not tested | low | patch | test only |
| 4 | Gap: one-Plan-PR limit not tested through `epics.md` or changed files | medium | patch | test only |
| 5 | Gap: broken-plan fallback not tested | medium | patch | test only |
| 6 | Gap/Edge: `merged_pulls` counts a fork PR of the same branch name | medium | patch | `--head` matches by name; `open_pulls` filters forks |
| 7 | Blind: two refs with the same old hash answer `CF610` | low | reject | needs two equal sections; fails closed, nothing wrong is written; fix needs per-ref YAML edit. Now covered by a guard test |
| 8 | Blind: a stray untracked file in the gate worktree would be committed to `staging` | low | reject | only the runner writes `approve/`, and each writer there writes the plan file alone |
| 9 | Blind: a Wiki PR the User closed gives a second PR the same day | medium | patch | `day` was saved at merge only |
| 10 | Blind/Edge: the limit is checked at `pr open`, not at `push` | medium | defer | frozen intent names `pr open`; a check at push is new behavior |
| 11 | Blind/Edge: the change issue can pass GitHub's body limit | medium | patch | 60 full rows give 73,955 characters |
| 12 | Blind/Edge: after a crash the watch row can replace a merge's rows | low | reject | needs a stop between merge and row write; the User still gets one row and can undo the PR |
| 13 | Blind: nothing ties `changes` to the commits | low | reject | commit messages name each change; a check needs a new contract field |
| 14 | Blind/Edge: the Director skill omits the limit of 20 changes | low | patch | schema `maxItems: 20` |
| 15 | Blind: four VM cases still send `change`/`reason` | medium | patch | they would answer `CF101` |
| 16 | Blind: `TC-7.6-02` checks removed skill text | medium | patch | both strings gone from the skill |
| 17 | Blind: `designs/README.md:132` keeps the Retro publish rule | medium | patch | approved by `team-lead` |
| 18 | Blind: `modules.md` row of `RefreshRefsUseCase` is wrong | low | patch | code writes the hashes of `sha` |
| 19 | Blind: PO skill omits `CF610` and `CF410` | low | patch | both can answer |
| 20 | Edge: PO `request_id` holds only the `sha` | medium | patch | a corrected request would answer `CF104` |
| 21 | Blind: DM skill gives no way out after `stale-blueprint` | low | patch | grade at one SHA never changes |
| 22 | Blind: criterion 8 only half proven | false | reject | `test_refresh_refs_usecase.py` proves the unnamed Story keeps its hash; the existing drift and grade rules give `stale-blueprint` |
| 23 | Blind: no runtime evidence for Agent behavior | low | reject | VM cases are written `NOT RUN`; the verifier runs them. Listed in the report |
| 24 | Edge: repeat of a merged Plan `pr open` fails when origin deleted the branch | medium | patch | `fetch --prune` ran before the merged lookup |
| 25 | Edge: a crash after the Wiki merge gives a second PR the same day | medium | patch | same cause as the closed PR; `day` now saved at open |
| 26 | Edge: a `#` line in a code fence of `epics.md` ends an Epic section | medium | patch | reproduced by the reviewer |
| 27 | Edge: a Plan PR that names no unit is not limited | false | reject | the limit is per work unit; no unit found means no limit (Design Notes) |
| 28 | Edge: undo reads a branch GitHub may have deleted | medium | patch | `pull/<n>/head` stays |

## Design Notes

**Urgent and User-only changes never wait on a shared PR.**
- Proposal: the runner sets no limit on Proposal PRs (`open_pr_usecase.py:264` checks the body only). Branches: day `proposal/<date>`; repair `proposal/repair-<slug>`, merged at once; User-only `proposal/user-<slug>`. A User-only file in the day PR would put `Manual` on all of it, and the runner never removes it.
- Plan: criterion 4 allows one PR per unit. An urgent fix goes into it and the PO asks for the review at once, so nothing waits. A different unit gets its own PR.
- Blueprint: another grade gets its own PR. Same grade joins the open one; all of it goes at once. A send-back on an older change holds it (accepted, plan change section 7).

**A row with no `(change k)`** takes back the whole PR, also for a Blueprint PR the User merged.

**Who merges, when.** Plan: the PO asks the Review Lead only when the next Story to claim needs a change, or the daily list says so; the Delivery Manager merges on the verdict, as today. Blueprint: the author says "a Story waits"; then the Operations Director acts at once, else at the daily review. Proposal: the Operations Director at the daily review.

**Unit of a Plan PR** = units added or changed; units of Stories added, removed or changed; unit of a changed Story spec, quick spec folder or `epic-<N>-context.md`; Epics whose `## Epic N` section of `epics.md` changed. No unit found: allow.

**Blueprint grade at `pr open`:** new PR from paths; open PR from paths plus its review at head. So a Gold change never joins a PR that is Bronze by `conflicts`. A later commit can change a grade; skill says: keep one grade in one PR.

**Hash write is safe:** replace the old hash inside the named Story's block only, then require: text with all 64-hex strings masked is equal, and the parsed plan differs only in those refs. Else refuse `CF610`. Story with no drift: untouched.

**Change rows:** PR cell `#12`, or `#12 (change 2)` when the PR has several. Undo line: `undo #12 change 2`. Director writes `changes` in commit order. Undo = `git revert` of that one commit (`origin/proposal/<date>` stays) on a new branch.

**Config folder (decision 13, safe form).** The exception is a list of the two harmless folders, not of the two counting files: an unknown file, such as a script that `quality.toml` calls, still counts.

**Merged branch check.** Name-based: any merged PR of that branch name. The read fails closed: with no answer the runner cannot prove that old commits are absent. The repeat case: the merged PR body carries `outside_action_key("pr", story_id or branch, request_id)`.

**`refresh-refs` order.** 1. `sha` on history. 2. All named Stories known, all refs exist at `sha` and at the tip. 3. Plan already records the `sha` hashes: done. 4. Tip section differs from `sha`: `CF402`. 5. Write, check, commit, push; on reject fetch and repeat from 2, once.

**Loop isolation.** `publishing_controller.loop`: a failed publish or board sync is logged with its error, the state commit runs, then the failure is raised to the timer.

**Old director call:** `change`/`reason` must answer `CF101` naming `changes`; a test goes through the real schema validator.

## Verification

**Commands:**
- the four commands of `AGENTS.md` section 9 -- expected: all pass
- from `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`: `tools/render_records.py`, `tools/render_api.py`, `check_records_negative.py`, `check_api.py`, `check_data.py`, `check_gh.py` -- expected: 0 problems

**Results:** 9465 Python tests pass; 124 installer tests pass; ruff clean; design renders and checks report 0 problems.

**VM cases (written in `tests/uat/testcases/`, status `NOT RUN`; pattern `TC-11.4-02`, `I/report-11-4-verify.md`, harness `tests/uat/harness/story-3-7/`):** `TC-11.5-01` stand-in: criteria 1, 4 to 8 with the local origin. `-02` real Operations Director: 2, 3. `-03` real PO: 9. `-04` real Operations Director: undo one row. Prompts give no hint.
