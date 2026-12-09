# Build report: Story 9.26 follow-up — the Setup merge proof reads `main`

Branch `fix/setup-merge-proof-main`, cut from `feat/epic-9-reliability` @ `9fd9b8e7`. Build commit:
`204bbfad`. Implement phase only; no merge, no push.

## Defect

UAT run `tests/uat/run/2026-12-09-10/`, scenario 2 (report `uat-9-26-run3.md`). A Setup Story was
merged into `main` by a normal merge commit, and the `main` → `staging` sync wrote no `done`. The Story
stayed `validating` and held the Lab.

- `GitHubGhApi.pull_for_commit` accepted only a PR whose **base** was `staging`
  (`_merged_into_staging`), and `_merged_pr` passed no base. A Setup PR targets `main`.
- `SyncStagingHandler._write_setup_done` called `_merged_pr` only when `worktrees.json` held a branch
  for the Story (`if not found and branch is not None`), which a parked or validating Story can miss.

## What changed

- `runtime/celestia/shared/domain/apis/github_api.py`: `pull_for_commit(sha, base=STAGING_BRANCH)`.
  The default keeps the readiness grade on `staging`.
- `runtime/celestia/shared/api/impl/github_gh_api.py`: the associated-PR filter takes the requested
  base (`_merged_into`), so `base="main"` reads a Setup PR.
- `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py`: the grade asks explicitly
  with `base=STAGING_BRANCH`.
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py`: `_merged_pr` asks with
  `base=MAIN_BRANCH` for every Setup Story. With a recorded branch the PR head must equal it; with no
  recorded branch a `setup/` head names the Story. `_write_setup_done` always runs the probe.
- Test fakes: `modules/delivery/usecases/fakes.py` and `modules/github_writes/usecases/fakes.py` take
  `base`; the delivery fake records the bases it was asked for.

No new record kind, RPC method, or error code. No interface change beyond the `base` parameter.

## Red to green

Every test was written first and ran red at `9fd9b8e7` before the code.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit` | no `done`, no `merged` | one `done`, one `merged`, `bases == ["main"]` |
| `test_should_find_the_merged_setup_pr_when_no_branch_is_recorded` | stays `ready-for-dev` | `done`, run `merged` |
| `test_should_not_take_a_merged_pr_into_staging_for_a_setup_story` | took the `staging` PR and wrote `done` | no `done`, no `merged` |
| `test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull` | asked with no base | `bases == ["staging"]` |

The first red run was `4 failed`; the green run is `4 passed`. `_setup_origin` gained
`merge_commit=True` (a `--no-ff` merge), because a squash merge lets the content proof close the Story
without the PR proof. The new tests use a subject without the Story id for the same reason.

## Gates at `204bbfad`

In `AGENTS.md` section 9 order:

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7472 passed in 518.59s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

## Not verified

The UAT case was not re-run: this fix was built without the VM, as the task required. The next batched
UAT pass must show a Setup PR merged into `main` by a merge commit reaching `done`/`merged` with no
recorded branch.
