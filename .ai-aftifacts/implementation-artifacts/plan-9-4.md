# Plan — Story 9.4: A setup Story reaches `main`

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** A `kind: setup` Story is built where its Protected files may change, and its PR goes to `main`; the
runner writes its `done` on `staging` in the next sync (CAP-4, `SPEC.md:70-79`; `epics.md:2298-2322`;
findings D18, J13, J14, J10, J1).

**Done.** Each of the five criteria has a test that fails before the change; the four gates pass; four
narrow contract clauses (G1-G4) are approved before their code.

## What the design already fixes

- AD-23's Setup row lets a Dev Agent write `.github/workflows/**` and `.factory-runtime/config/**` on a
  `setup/*` branch (`ARCHITECTURE-SPINE.md:558-560`), and `protected_path.py:91-98,207-211` implements it;
  `story_pr_offenders` reads the PR's own head branch (`execute_request_usecase.py:463-469`), so a setup PR
  that carries `sprint-status.yaml` is refused before the merge (J13).
- `pr open` kind `setup` already targets `main`: `github_writes.py:28-45` (`PR_BASES`, `PR_KIND_ROLES`) and
  the catalog's `kind` enum includes `setup`.
- The sync owns the `done`: AD-6 (`:241`) and AD-7 (`:258`) both say the runner writes the Setup Story's
  status-only `done` on `staging` in the same `main` → `staging` sync, and AD-7 says a sync that does not
  merge opens one Escalation naming the conflicting paths. `modules.md:190`'s "writes no `done` commit" is a
  doc fix already scheduled (`epic-9-context.md` §9.5).
- `celestia request sync-staging` exists in the contract (`designs/README.md:143`, catalog `:1053`).

## Gaps (flag, do not invent)

**G1 — `worktrees.json` has no `setup` kind.** `06-data-modeling/worktrees.schema.json` closes `kind` to
`["staging", "story", "validator", "role"]`, while AC1 requires `kind: setup`. Recommendation: add
`"setup"` to the enum; contract tier. **Correct-course before the record write.**

**G2 — a claim's SHA is `origin/staging`, and a setup Story starts at `main`.** `_staging_sha`
(`set_run_state_usecase.py:454-462`) records the staging head for every claim, and
`build_result.baseline_revision` compares `HEAD` against it; a setup branch from `main` holds commits
`staging` does not, so the changed-path check and the build result would be wrong. Recommendation: record
`origin/main` in the claim's `sha` for a `kind: setup` Story, and say so in `02-factory-records/run.state-changed.md`.
Contract tier; **correct-course before dispatch reads the SHA.**

**G3 — no Escalation kind for a refused sync.** `EscalationKind` holds `decision`, `rescue`,
`silver-review` (`shared/domain/enums/escalation_kind.py:7-9`; `06-data-modeling/_common.schema.json`), and
AD-7's sentence needs one. Recommendation: add `sync-conflict`; contract tier. Do not reuse `decision`,
which asks the User to choose, not to repair.

**G4 — a Dev Agent cannot push `setup/<slug>`.** `own_branch` gives a Dev only `story/<id>-…`
(`github_writes.py:135-146`), and the spine states the same (`ARCHITECTURE-SPINE.md:614`: branch
`story/<id>-<slug>`). Recommendation: accept a `setup/<slug>` branch when `worktrees.json` records that
branch for this worktree, and add one line to AD-23's Setup row. Doc + code, tier detail; the ownership
check must stay narrow (one exact branch, never "any setup branch").

## Files

| File | Change |
| --- | --- |
| `modules/delivery/usecases/dispatch_story_usecase.py` | `:223` picks `setup_branch(slug)` for `kind: setup`; `:236-245` starts from `origin/main` (fetch first, as `_create` already does) instead of the claim's SHA; `:257` writes `kind` from the Story (G1). |
| `shared/domain/constants/branches.py` | `SETUP_BRANCH_PREFIX` and `setup_branch(slug)`, beside `story_branch`. |
| `shared/domain/rules/github_writes.py` | `own_branch` gains the recorded branch (G4); nothing else in the PR-kind table changes. |
| `modules/github_writes/usecases/own_branch.py` | Pass the recorded branch from `worktrees.json` for the worktree. |
| `modules/story/usecases/set_run_state_usecase.py` | `_staging_sha` answers `origin/main` for a setup Story (G2). |
| `modules/delivery/commands/handlers/sync_staging_handler.py` | After a clean merge: write each merged setup Story's status-only `done` on the merge worktree **before** the push, so one push carries merge + done; on a refusal raise one Escalation (G3) instead of only the health problem. |
| `modules/delivery/usecases/execute_request_usecase.py` | `BUILT_ACTIONS` (`:158`) gains `SYNC_STAGING`; the action runs `SyncStagingCommand` and answers its `request.done`; `request.done` idempotent by the DM's `request_id`. |
| `shared/domain/rules/done_commit.py` | Reuse `spec_status_done` and `done_diff_only`; no new rule text. |
| Tests | `test_dispatch_story_usecase.py`, `test_sync_staging_handler.py`, `test_github_writes.py`, `test_push_own_branch_usecase.py`, `test_execute_request_usecase.py`, `test_protected_path.py`. |

No new dependency.

## First failing test

`runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py`:

`test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup`

Arrange: a plan Story with `kind: setup`, a claim record whose `sha` is `origin/main` (G2), a gate clone
where `main` and `staging` differ. Act: `target.execute(command)`. Assert: the branch is `setup/<slug>`,
its base is the `main` head (not the claim's staging SHA in the failing case), and `worktrees.json` holds
`kind: setup`. It fails today at `dispatch_story_usecase.py:223` (`story_branch`) and `:257` (`"story"`).

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 dispatch on `setup/<slug>` from `main`, `kind: setup` recorded | the first test |
| 2 Protected hook allows config and workflows, `push` accepts, `pr open kind: setup` targets `main` | `test_protected_path.py` (setup branch allows the two globs, refuses `sprint-status.yaml`); `test_github_writes.py` — `own_branch` accepts the recorded `setup/<slug>` and refuses another (G4); `test_execute_request_usecase.py` — `pr open` base `main` |
| 3 product files only; after the merge the runner writes `done` on `staging` | `test_execute_request_usecase.py` — a setup PR touching `sprint-status.yaml` is refused at grade; `test_sync_staging_handler.py` — `test_should_write_the_setup_storys_status_only_done_when_main_holds_its_merged_pr` |
| 4 a refused sync opens one Escalation naming the paths; `request sync-staging` retries | `test_should_open_one_sync_conflict_escalation_naming_the_paths_when_main_does_not_merge` (after G3); `test_should_run_the_sync_again_when_the_delivery_manager_requests_sync_staging` |
| 5 `feature`/`fix` unchanged | existing dispatch and `story_pr_offenders` tests stay green; add one assertion that the `story/` base is still `origin/staging` |

## Behaviour to build

- **Dispatch.** `kind: setup` → `setup/<slug>`; `<slug>` from the Story title, the same slug rule the Story
  branch uses. Base is the fetched `origin/main`. `worktrees.json` writes `kind: setup` and that branch.
- **Done.** The sync already merges `main` into `detached` `staging` in `merge/`. Before the push, for each
  merged setup Story whose spec status is not `done`, move the `status:` line to `done`, prove the diff with
  `done_diff_only`, commit, then push once. A Story that is already `done` writes nothing; a spec that does
  not read logs and writes nothing for that Story alone.
- **Refused sync.** One Escalation (G3) with the conflicting paths in its context and a real
  recommendation ("merge main into staging by hand, push, then ask the sync again"); the health problem
  stays, so `celestia status` shows it too. A second refusal for the same heads writes no second Escalation.
- **Retry request.** `celestia request sync-staging` runs the same command; refused commands answer their
  `CF` code, and a retry with a new `request_id` runs again (DM skill text says so).

## Risks

- **One push, not two.** A post-MVP `staging` ruleset refuses a second push by the bot (`AD-7`). Commit the
  `done` on the merge worktree before pushing, and test the single-push order.
- **The state branch.** `factory/state` commits are unaffected; the sync must not move `main`, and its
  `reset_hard` on `merge/` must stay before the done commit so a retry cannot re-use an old head.
- **A setup PR carrying `sprint-status.yaml`.** The grade refuses it, but the Protected hook is the earlier
  guard; test both, and test that the runner writes no `done` for a Story whose PR was never merged.
- **Stale gate clone.** `origin/main` is only as fresh as the last fetch; the sync fetches, and dispatch
  must fetch before branching. A claim made before that fetch records an older `main` (G2); state the
  window in the Story record rather than hiding it.
- **Slug collision.** Two setup Stories with one title produce one branch; use the same uniqueness rule the
  `story/` branch uses and test the second dispatch.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is a setup Story on the next `factory-lab` run reaching `main` as one PR and turning
`done` on `staging` after the merge. A UAT now is BLOCKED until a court exists; the product's report is
never the observation.
