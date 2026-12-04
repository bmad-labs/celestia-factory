# Build report — Story 9.4

- Story: 9.4 "A setup Story reaches `main`" (CAP-4; AD-23, AD-7, AD-6; J13, J14, J10, J1).
- Branch: `feat/9-4-setup-story-reaches-main`, from `main` at `48d90174`.
- Plan: `.ai-aftifacts/implementation-artifacts/plan-9-4.md`.
- Story record: `.ai-aftifacts/implementation-artifacts/spec-9-4-a-setup-story-reaches-main.md`.
- Commit: one Conventional Commit on the branch. Its subject is `feat(9-4): send a setup Story to main`;
  run `git log -1 --format=%H` for the full SHA.
- No `Co-Authored-By` trailer.

## Delivered

| Area | Change |
| --- | --- |
| Dispatch | `kind: setup` → `setup/<slug>` from the fetched `origin/main`; `worktrees.json` says `kind: setup`; feature/fix unchanged |
| Claim | a setup Story's `claimed` record carries `origin/main` |
| Ownership | push and `pr open` accept exactly the one `setup/<slug>` recorded for a `kind: setup` worktree |
| Build result | the PR proof accepts the worktree's own `setup/` branch (closes Story 9.3's T16) |
| Sync | a merged Setup Story gets one status-only `done` (spec + sprint line) before the single push; a refusal opens one `decision` Escalation naming the paths |
| Request | `agent.request` accepts `sync-staging`, runs the sync and answers `request.done` |
| Contracts | clause 19 (`worktrees.json` `setup` kind) and clause 20 (`origin/main` claim SHA) were already on `main` in `4ada677b`; the code now matches them |

## Tests

New and changed tests:

- `modules/delivery/usecases/test_dispatch_story_usecase.py` — setup branch/base/kind, second dispatch.
- `modules/story/usecases/test_set_run_state_usecase.py` — setup claim records `origin/main`.
- `shared/domain/rules/test_github_writes.py`, `modules/github_writes/usecases/test_push_own_branch_usecase.py` — recorded setup branch only.
- `modules/github_writes/usecases/test_open_pr_usecase.py` — setup PR base `main` on a recorded setup branch.
- `shared/domain/rules/test_protected_path.py` — setup branch allows config/workflows, refuses a Ticket Tree file.
- `modules/delivery/usecases/test_read_build_result_usecase.py` — setup branch PR proof.
- `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `done` written/not written, one Escalation per heads.
- `modules/delivery/usecases/test_execute_request_usecase.py` — setup PR with `sprint-status.yaml` grades bronze; `sync-staging` retry.
- `apps/test_runner_app.py`, `test_reconcile_runs_usecase.py` — `CF611` seam adapted (every catalog action is now built).

**Red before the fix** (first failing test, pasted from the run before the dispatch change):

```text
FAILED runtime/celestia/modules/delivery/usecases/test_dispatch_story_usecase.py::test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup
E       AssertionError: assert {'story_id': ...nt-per-story'} == {'story_id': ...nt-per-story'}
E         Differing items:
E         {'branch': 'story/4-3-dispatch-a-fresh-dev-agent-per-story'} != {'branch': 'setup/dispatch-a-fresh-dev-agent-per-story'}
```

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6216 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## UAT

`TC-9.4-01` (`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`) is **NOT RUN**. It needs a
court on `factory-lab`, a real Dev turn, and the User's merge of the setup PR. No court was started; no
`tests/uat/run/` folder was touched. Its row is in `tests/uat/test-plan.md`.

## Blockers

None. Not proven: the live court leg (real setup Story, PR to `main`, User merge, next sync's `done`)
and a real GitHub App push of the sync's `done`.
