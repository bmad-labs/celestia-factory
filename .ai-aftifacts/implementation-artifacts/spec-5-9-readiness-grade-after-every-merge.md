---
title: '5.9 Readiness Grade after every merge'
type: 'feature'
created: '2026-11-05'
status: 'in-progress'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '6d99f40'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/grade.readiness.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/holdout.result.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
deferred:
  - summary: >-
      `04-egress-api/github.md` names no read of the PR a merged commit came from.
    evidence: >-
      The readiness loop needs the merge PR for `merge_pr`, `previous` and the drop notice; it calls
      `gh api repos/<r>/commits/<sha>/pulls`, which the design's command table omits. Blocker: one read
      row and its cost line (tier: doc). Severity: low.
  - summary: >-
      `READINESS_SETTLE_WINDOW` has no value in the design package.
    evidence: >-
      D2 fixes 30 minutes so a slow CI run or Holdout sweep is not graded as a drop. `configuration.md`
      "Fixed timings and limits" has no row for it. Blocker: one row (tier: doc). Severity: low.
  - summary: >-
      The readiness loop entry is not in `modules.md`.
    evidence: >-
      `modules.md:157,164` names `GradeReadinessCommand` from `control` after the sync and says
      "this module after a merge", but no delivery `loop` entry grades `origin/staging`; the grade now
      fires from `delivery.readiness` on the fetched tip (D1). Blocker: the timer row and the
      `GradeReadinessUseCase` "Called by" row (tier: doc). Severity: low.
  - summary: >-
      A Plan PR or Wiki publish tip has no Story `merged` record, so a rise restored by it carries no
      `fix_story_id`.
    evidence: >-
      D5 reads the Story id from `run.state-changed` with `to: merged` and the grade's `merge_pr`; the
      Plan branch and the Wiki publish write no run state (`execute_request_usecase.py:619-659`). The
      schema makes `fix_story_id` optional, so the record omits it. Blocker: a merge-origin field, or a
      rule naming the PR kind (tier: contract). Severity: low.
  - summary: >-
      The VM UAT pass is done: all four cases pass.
    evidence: >-
      Runs `tests/uat/run/2026-11-05-18/`, `2026-11-05-19/` and `2026-11-05-21/` hold the results
      (11/11, 11/11, 12/12, 7/7). No blocker left. Severity: none.
  - summary: >-
      Two merges inside the settle window leave only the tip graded, so a drop names the newer merge.
    evidence: >-
      The loop grades one SHA per `origin/staging` tip and keys the record by that SHA. When an earlier
      merge lowered the repo and a later merge did not, the one record's `merge_pr` is the later PR.
      Blocker: a per-merge grade or a SHA-range bisect (tier: contract). Severity: medium.
  - summary: >-
      A `holdouts/README.md` counts as a Holdout Scenario id.
    evidence: >-
      D4 reads every file under `holdouts/**` as a scenario stem, so a README file expects a result that
      no run records, and the grade waits for the settle window every time. Blocker: a Blueprint naming
      rule, such as one extension or an index file to skip (tier: doc). Severity: low.
  - summary: >-
      The readiness loop fetches `origin` on every 60-second loop.
    evidence: >-
      `execute_loop` fetches to learn the tip before it can latch on the record. Accepted trade-off: a
      slower timer needs a new clocks entry, and the design gives no separate interval (tier: detail).
      Severity: low.
  - summary: >-
      AC 3's "the record names the merge that lowered it and the fix that restored it" is satisfiable only
      across the drop record and the rise record.
    evidence: >-
      `P_GRADE_READINESS` holds `merge_pr` (the merge that triggered this grade) and `fix_story_id` (the
      Story that restored it), with no field for the lowering merge. The drop record names the lowering
      merge; the rise record names `merge_pr` and `fix_story_id`. Blocker: a new field and a schema
      render (tier: contract). Severity: medium.
  - summary: >-
      A second human-merged workflow can post a `factory-quality` check as `success`, and `_factory_run`
      accepts it.
    evidence: >-
      The transport fallback trusts the `github-actions` app and the check name; a second workflow in the
      same repo is also `github-actions`. Blocker: a workflow-run identity read, such as the run id or
      workflow path (tier: contract). Severity: medium.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `staging` is graded only at Factory start (`start_factory_usecase.py:114-116`). Nothing grades
it after a merge, so a merge can lower the repo and no one notices; the two Gold checks answer no because
no reader exists for the CI results or the App Validator's `staging` Holdout results
(`grade_readiness_usecase.py:78-85`).

**Approach:** the `delivery` loop fetches `origin/staging`, resets the merge tree to it, and grades the tip
with all eight checks: six from the tree and its config, `ci-green` from the check runs of that SHA, and
`holdouts-on-staging` from `grades/staging-holdouts.jsonl`. It waits for both inputs to settle, writes one
`grade.readiness` per tip, wakes the DM on a settled drop with a `notice`, and sets `fix_story_id` on the
grade that comes back up. The DM relays the staging validation ask and asks the PO for a `kind: fix` Story
at the front of the build order; the User is not asked.

## Boundaries & Constraints

**Always:** the grade fires from the `delivery` loop on the fetched `origin/staging` tip (D1); the grade
writes only when every expected Holdout id has a result at that SHA and at least one check run exists and
every check run is `completed` (D2); after `READINESS_SETTLE_WINDOW` a grade is written with what exists,
no DM wake, and one warning naming the reason (D2); `ci-green` needs one or more runs, all `completed`,
all `success` (D3); expected scenario ids are the file-name stems under the Blueprint `holdouts/**`, names
only, and an empty set passes (D4); `fix_story_id` is the Story of the `merged` run record whose `pr` is the
grade's `merge_pr`, omitted when none (D5); a tip with no PR is skipped with no record and no wake (D6);
`previous` is the last `grade.readiness` before the write; one record per tip via
`runner:readiness:<trigger>:<sha12>`; `shared/domain/` imports the standard library only.

**Never:** no new record kind, schema, error code, config key or RPC field; no edit under
`.ai-aftifacts/planning-artifacts/`, `_bmad/`, `.agents/skills/`, `.claude/skills/`, `skills-lock.json` or
`_input/`; no change to the merge path, `_merge_plan`, `_merge_story`, `pr_grade` or `readiness_grade`'s
existing answer; no GitHub write from the readiness path; no User question for a drop.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| GOLD | settled inputs, every check `success`, every expected holdout `pass` | one `grade.readiness` `gold`, `previous`, `merge_pr`, no failed check | N/A |
| DROP | settled inputs, grade falls below the last record | the record, plus one `notice` item to the DM and one wake | N/A |
| RISE | settled inputs, grade above the last record | the record carries `fix_story_id` when a `merged` record names the PR | N/A |
| NO_PR | tip has no associated PR | nothing written, no wake | N/A |
| EARLY | inputs not settled, window not over | nothing written | N/A |
| LATE | inputs not settled, window over | the record with what exists, one warning, no wake | N/A |
| REPEAT | the same tip graded twice | the first record answers; one record per tip | N/A |
| EMPTY_HOLDOUTS | no `holdouts/**` file | `holdouts-on-staging` passes; `ci-green` still decides Gold | N/A |
| NO_CHECKS | no check run at the SHA | `ci-green` fails; the grade is not settled | N/A |

</frozen-after-approval>

## Code Map

- `epics.md:1643-1660` -- the three AC blocks; `prd.md:288-295` -- FR-32; `ARCHITECTURE-SPINE.md:309,328,358,442,494,514,523`
  -- AD-10, AD-11, AD-12, AD-16, AD-18, AD-20's staging validation bullet.
- `designs/README.md:111` -- the `grade.readiness` row; `02-factory-records/grade.readiness.md` -- fields,
  `previous`, `merge_pr`, `fix_story_id`; `holdout.result.md` -- `target: staging` and its log.
- `designs/01-project-structure/modules.md:150,157,164` -- the `delivery` loop and `GradeReadinessCommand`.
- `designs/04-egress-api/github.md` -- `gh api` reads; no commit-to-PR read yet.
- `runtime/celestia/shared/domain/rules/readiness_grade.py:12-40` -- `CHECKS`, `TIERS`, `readiness_grade`.
- `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py:52-116` -- the six answers, the
  record write, the request id.
- `runtime/celestia/modules/delivery/delivery_controller.py:55-56` and `delivery_module.py:15-23` -- the
  `loop` entries; `apps/runner_app.py:632,761-762` -- the wiring.
- `runtime/celestia/shared/domain/apis/github_api.py:92-96` -- `check_runs`; `github_gh_api.py:273-282`.
- `runtime/celestia/modules/delivery/usecases/fakes.py:97-110` -- `make_grade_readiness`; `test_grade_readiness_usecase.py`.
- `skills/factory-validator/SKILL.md:49-101` -- the Story validation procedure; `factory-delivery-manager/SKILL.md:193-211`
  -- the merge section; `factory-po/SKILL.md:265-329` -- setup Stories.
- `workflows/factory-quality.yml` and `tests/workflows/test_factory_quality_workflow.py` -- the PR-only
  triggers and expressions.
- `tests/uat/harness/story-3-7/fake-gh.py:262-268` -- the `commits/main` and check-run answers.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/readiness_grade.py` -- ADD `TIER_RANK`, `tier_rank`, `dropped`,
  `restored` -- the two questions the loop asks of the last grade.
- [x] `runtime/celestia/shared/domain/rules/staging_readiness.py` -- NEW, pure: `expected_scenarios`,
  `staging_results`, `all_results_present`, `holdouts_pass`, `checks_settled`, `ci_green`,
  `unsettled_reason` -- D2 to D4 as table-testable rules.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- ADD `pull_for_commit(sha) -> int | None`.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- implement it with
  `gh api repos/<r>/commits/<sha>/pulls`; a `404` answers None.
- [x] `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py` -- answer all eight checks;
  `execute_loop` fetches and resets `origin/staging`, skips a tip with no PR, waits for settled inputs,
  forces after the window, writes one record per tip, wakes the DM on a settled drop, sets `fix_story_id`
  on a rise; the start grade keeps its six-check answer.
- [x] `runtime/celestia/modules/delivery/delivery_controller.py` -- ADD `readiness()`.
- [x] `runtime/celestia/modules/delivery/delivery_module.py` -- ADD `delivery.readiness` to `loop`.
- [x] `runtime/celestia/apps/runner_app.py` -- build one `GradeReadinessUseCase` with the GitHub port, the
  app token and the bus; pass it to the handler and the controller.
- [x] `runtime/celestia/shared/domain/constants/timings.py` -- ADD `READINESS_SETTLE_WINDOW` (30 min) with
  the mechanism it bounds.
- [x] `skills/factory-validator/SKILL.md` -- NEW `## Validate staging`.
- [x] `skills/factory-delivery-manager/SKILL.md` -- the merge section relays the validation ask; NEW
  `## Readiness drop`.
- [x] `skills/factory-po/SKILL.md` -- NEW `### Fix Stories first`.
- [x] `workflows/factory-quality.yml` -- add the `staging` push trigger, `github.sha` and
  `github.event.before` for a push, PR behaviour unchanged.
- [x] `tests/uat/harness/story-3-7/fake-gh.py` -- answer `commits/<sha>/pulls` from a seeded map.
- [x] Tests beside each subject: the rule tables, the adapter argv and 404, the use case's matrix
  rows, the three skill-text sections, the new workflow triggers.

**Acceptance Criteria:**
- Given a merge to `staging`, when the `delivery` loop runs, then it grades the fetched `origin/staging`
  tip and pairs the merge with its PR; a tip with no PR writes nothing.
- Given the staging results and CI at that SHA, when the runner runs the readiness grade, then it writes
  one `grade.readiness` with Bronze, Silver or Gold from all eight checks, and a repeat at the tip writes
  nothing.
- Given inputs that are not settled, then the grade waits; after `READINESS_SETTLE_WINDOW` it writes with
  what exists, logs the reason, and does not wake the DM.
- Given a settled grade below the last record, then the DM gets one `notice` item and one wake; the DM
  skill asks the PO for a `kind: fix` Story at the front of the build order without asking the User.
- Given a rise, then the record carries `fix_story_id` from the `merged` record of that PR.
- Given a push to `staging`, then the quality workflow runs on `github.sha` and compares with
  `github.event.before`; a PR run keeps its head and base.

## Implementation Notes

- The settle window starts at the PR's `merged_at`, read with the existing `read_pr`. A restart therefore
  does not reset it, and the loop makes no extra read while the inputs are settled.
- `_fix_story` scans `log_paths("runs/*/state.jsonl")` on a rise only, so the ordinary loop reads no run log.
- The grade's tree read and the Holdout ids both come from the tree after `reset_hard(origin/staging)`, so
  they describe the graded SHA, not the gate's earlier checkout.
- No merge path sent `GradeReadinessCommand` before this Story, so nothing was removed there (D1).

## Spec Change Log

- Round 1 F1: the CI transport posts with `GITHUB_TOKEN`, so GitHub attributes every check run to
  `github-actions` and `check_runs` answered nothing. `CHECK_NAME_ROOTS` now accepts the Factory App's
  runs and the `factory-quality`/`quality-weakened` names; foreign names stay ignored.
- Round 1 F2: `pull_for_commit` picked the first associated PR, which could be open or a release PR.
  It now picks the newest `merged_at` whose base is `staging`, else None.
- Round 1 F3: a merge grade with no earlier record would violate the schema's required `previous`.
  The loop now warns and writes nothing until the start grade exists.
- Round 1 F4: `restored` alone named a fix Story after a start grade or a partial rebound. Eligibility
  now needs a settled grade, a merge drop record, a grade that reaches that drop's `previous`, and a
  different SHA.
- Round 1 F5: a cancelled attempt blocked green. `newest_runs` keeps one run per name, newest last.
- Round 1 F6: `_fix_story` stopped on a glob-first match and a record with no Story id. It now skips
  those records and takes the newest by `time`.
- Round 1 F7: a missing or unreadable `merged_at` stalled the tip. It now forces the grade with a
  warning that names the unusable anchor.
- Round 1 F8: the drop notice append is guarded; a lost notice is logged and the grade record stays.
- Round 1 F12/F13/F14: the DM says what happens when no Validator is idle; the PO says a Plan PR still
  needs the User's Decision Record until Story 5.10; the workflow falls back to `origin/main` when a
  push has no usable `before`.
- Round 2 G1/G2: `CheckRun` carries its `id`, and `newest_runs` keeps the highest id per name; a
  `neutral` carrier stays green (AD-18) while every other conclusion keeps Gold out.
- Round 2 G3: the name fallback applies only to `github-actions`, and only to a root or `root/` name; a
  foreign app's same-named run is ignored.
- Round 2 G4/G5: `fix_story_id` needs the drop's DM notice; a naive time is UTC, a future time forces
  the grade, and a `TypeError` cannot escape.
- Round 2 G6/G7/G8: the start grade answers all eight when GitHub is wired and either trigger id
  latches the tip; the workflow keeps `before` only when it is an ancestor and fails loudly with no
  merge base; the missing-anchor test now proves the append.
- Round 3 H1: the built `delivery.readiness` timer entry is now driven against a seeded gate tip, so a
  missing GitHub port or app token fails the runner test.
- Round 3 H2: a rise consumes its drop; a later ordinary merge no longer copies another Story as the fix.
- Round 3 H3/H4/H7: the PR filter, the `settled` guard and the same-SHA guard each have a test that
  fails on revert.
- Round 3 H5/H6/H8: the DM test forbids a second "ask the User"; both produced records validate against
  the bundled schema; the unused `restored` rule is deleted.
- Round 3 H9: two full runs passed with no e2e failure; the scratch-repo path warns and returns without
  a fetch when the gate has no `origin`.
- Round 4 J1/J4/J5: the drop is found by log index in one read, so the real repository's fresh `Record`
  objects work; only later `merge` grades consume it, and the newest unresolved drop is tried.
- Round 4 J2/J3/J7/J8/J11: the loop latches on the merge id only; a GitHub fault at start or on the PR
  read warns instead of aborting; a tip with a merge record is not graded again; a lost drop notice is
  rewritten before the latch returns.
- Round 4 J6/J9/J12: an unknown run id never displaces a known one; an invalid holdout stem is skipped;
  `ci-green` needs the `factory-quality` gate and accepts only `success`/`neutral`.
- Round 4 J10/J13/J14/J15/J16: the workflow guard order and the PR merge-base refusal have tests; the
  fix Story tie-break, the lowercase DM count, the drop/rise schema records and the neutral path through
  `_answers` are covered.
- Round 5 K1/K2: a forced grade uses `:forced` and latches only the settled id, so a later settled read
  appends once; a lost drop notice is retried from the record, with no process-memory set, and a forced
  drop stays notice-free.
- Round 5 K3/K4: invalid holdout stems are returned and logged; a refused `pull_for_commit` warns and
  returns for the next loop.
- Round 5 K5/K6/K7/K8: readiness owns `gate/readiness/`, never resets `merge/`; the PR compare coerces
  to `str`; the adapter uses `STAGING_BRANCH`; a second workflow's same-named check is deferred.
- Round 5 K9: the e2e failure was this Story's; the readiness worktree is now created before the start
  grade reads its SHA.
- Round 6 L1/L2: a forced read is ignored as `previous` and as a drop; a stale non-worktree folder is
  moved aside before the worktree is added.
- Round 6 L3/L4: a failed loop `check_runs` grades without checks; a start whose readiness worktree
  cannot be made names that cause instead of "`staging` has no commit".
- Round 7 M1–M8: one guarded worktree helper for both paths; start refreshes before its SHA read; the
  gate name is required for a settled CI read; a forced tip skips GitHub while a Holdout is missing; the
  adapter compares timezone-aware merge times; a notice for a SHA gone from history is skipped; the
  runner test asserts `merge/` is untouched; a lock serializes start and the loop.

## Review Triage Log

## Design Notes

**Why the loop, not the merge path.** A merge to `staging` also comes from the Plan branch and the Wiki
publish, and the runner's merge path can be replayed; a loop entry reads the branch that actually exists
and needs no second write on the merge path (D1). The tip is the fact; the PR is looked up from it.

**Why a settle window.** CI and the App Validator start after the merge, so the first loop after it sees
no runs or partial ones. Grading then would report a false drop. The window is bounded by the merge time
GitHub answers on the PR, so a restart does not reset it.

**Why the DM and PO text.** AC 1's relay and AC 3's fix Story are Agent acts; the runner writes the fact
and the wake, and the skill text says what the Agent does with it.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `962 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4849 passed`, no failure (baseline 4678 plus 171 tests of this Story).
- `node --test "installer/**/test_*.mjs"` -- 36 tests, 36 pass, unchanged.

**Falsifiability:**
- `test_should_write_silver_and_name_ci_green_when_a_check_run_failed` fails (`gold` where `silver` is
  expected) when `_answers` answers `ci-green` true.
- `test_should_wake_the_dm_with_a_notice_when_a_settled_grade_drops` fails with no
  `agents/delivery-manager/inbox.jsonl` when the drop wake is removed.

**Manual checks:**
- `git status --porcelain .ai-aftifacts/planning-artifacts` names no file.

**Schema guard:** the fix-Story tests validate every readiness record through the bundled
`grade.readiness` schema (`_assert_records_valid`); synthetic Story ids now match `storyId`
(`12-7` … `12-22`), so an illegal id cannot pass through the in-memory fake again.

**Flake check:**
- The start e2e failed under load because it asserted the launch order of sessions, tmux windows and
  `status` agents, which the runner does not promise. The test now compares those three sets by Agent;
  the readiness use case also holds one lock across the worktree refresh, SHA read, tree read and append.
- `test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory` then passed **20/20**
  consecutive runs, and three consecutive full runs each reported **4849 passed**.

### UAT

All four cases pass on the Tart VM `factory-lab`.

| Case | Result | Checks | Run folder |
| --- | --- | --- | --- |
| `TC-5.9-01` | PASS | 11/11 | `tests/uat/run/2026-11-05-18/` |
| `TC-5.9-02` | PASS | 11/11 | `tests/uat/run/2026-11-05-19/` |
| `TC-5.9-03` | PASS | 12/12 | `tests/uat/run/2026-11-05-21/` |
| `TC-5.9-04` | PASS | 7/7 | `tests/uat/run/2026-11-05-19/` |

Files: `tests/uat/testcases/TC-5.9-01-a-settled-grade-writes-gold.md`,
`TC-5.9-02-a-failed-holdout-drops-to-silver.md`, `TC-5.9-03-the-fix-merge-names-the-fix-story.md`,
`TC-5.9-04-a-second-loop-writes-nothing.md`; their rows are in `tests/uat/test-plan.md`. All four run
on the Tart VM `factory-lab` with the Story 3.7 harness, and each states its harness gate (control YES,
observation YES).

## Deferred

See the frontmatter: the commit-to-PR read row (`tier: doc`), the settle window's value (`tier: doc`), the
loop entry's rows (`tier: doc`), and `fix_story_id` on a Plan or Wiki rise (`tier: contract`).
