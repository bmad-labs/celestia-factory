# Build report: Story 1.20 fix round 2

Branch `fix/1-20-worktree-refresh`, base `9e8f2e7b`. Code commit: see `git log` (fix commits `ce4e7d19` and the patch commit after it). Spec: `spec-1-20-worktree-refresh.md` (Round 2 plan, Review Triage Log).

## Gates (final tree)

| Command | Result |
| --- | --- |
| `ruff format --check` | 1188 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7603 passed, 0 failed (base had 7591 after the first r2 commit; 1038 in the touched modules) |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## Triage rows

Red-first: the new tests ran on `9e8f2e7b` source. 11 failed there (list below). The rest passed on base, so a mutant proves each.

| Row | Fix | Test | Red-first proof |
| --- | --- | --- | --- |
| A1 | `_held_by_staging`: HEAD is held when it is an ancestor of a recorded merged head (`request.done` `merge:<pr>:<sha>`) | `test_should_reset_the_worktree_when_the_runner_squash_merged_the_agents_commit`, `..._agent_made_commits_before_the_merged_head` | failed on base |
| A1 neighbours | pushed but unmerged stays; commit after the merged head stays; "already merged" record is no proof | `test_should_leave_a_pushed_commit_alone_when_no_merge_was_recorded`, `..._a_commit_came_after_the_merged_head`, `..._the_record_only_says_already_merged`, `test_merge_record.py` | mutant: `return True` in `_held_by_staging` killed 2; mutant dropping the outcome check killed 2 |
| A2 | covered by the squash tests above | same | failed on base |
| A3 | `_running_roles(pin)`; skip a Role with a live session or held lock | `test_should_leave_a_role_worktree_alone_when_its_agent_session_is_live`, `test_should_keep_an_open_stale_problem_when_the_agent_session_is_live` | failed on base |
| A4 | `except FactoryError` per worktree, problem with the git error; create step guarded too (R2-3) | `..._git_cannot_write_the_worktree` (index.lock), `..._the_worktree_is_not_registered`, `..._a_role_folder_is_not_a_worktree` | all failed on base |
| A5 | `CF614` keeps its refusal and appends the stale note; per-Role needs | `test_should_name_the_stale_blocker_when_a_stale_worktree_lacks_a_named_skill`, `..._running_agent_...`, `test_should_say_why_the_worktree_was_not_moved_when_a_stale_note_is_given` | failed on base |
| A6 | none needed (code already right) | `test_should_close_the_stale_problem_when_the_worktree_already_equals_staging` | mutant M4 (remove only after a reset) killed |
| A7 | one remedy per blocker | `test_should_give_each_blocker_its_own_remedy_when_the_worktree_is_stale` | failed on base |
| A8 | remove the problem when the start creates the worktree | `test_should_close_the_stale_problem_when_the_start_creates_the_worktree` | failed on base |
| A9 | three tests | unreadable HEAD, unreadable `origin/staging`, missing worktree skips reset, staged file | mutants killed: guard off (2), `if c.tracked` filter (1), no-`continue` (1) |
| BH6 | accepted inside A1: `worktree_detach` before `reset_hard` | `test_should_leave_a_named_branch_and_detach_the_worktree_when_the_start_resets_it` | failed on base; mutant (no detach) killed |

Deferred-work `:541` (check pairs each Role with its own worktree): fixed. `_check_skills` tests `factory-<role>` needs in `work/<role>`; Dev needs stay on staging. Test: `test_should_check_each_role_needs_in_its_own_worktree_only` (failed on base). I did not edit that entry; the leader can close it.

## Review round 2 (three fresh subagents)

| Session | Model, effort | Report |
| --- | --- | --- |
| review-blind-hunter-r2-s1-20 | Opus 5.5, high | `review-1-20-blind-hunter-r2.md`, 11 findings |
| review-edge-cases-hunter-r2-s1-20 | Opus 5.5, high | `review-1-20-edge-cases-hunter-r2.md`, 5 findings |
| review-verification-gap-finder-r2-s1-20 | Sonnet 5.5, medium | `review-1-20-verification-gap-finder-r2.md`, 3 gaps |

A teammate cannot give a subagent a name, so the session names above are the `description` of each launch.
Patched: already-merged record named an unmerged SHA (mutual: BH #1, EC R2-1); folder with no `.git` failed the start (R2-3); live skip silent (log plus `CF614` note); merge key written and parsed apart (new `shared/domain/rules/merge_record.py`, writers in `execute_request_usecase.py` use it); remedies; untested branches (kind filter, malformed key, unreadable log, stale note, running note); test nits; spec text.
Rejected: BH #7 (Story 9.6 test pins the fallback text); EC R2-5 (needs a relaunch inside one start).
Partly patched: EC R2-2 (log read once per start, newest 50 heads, measured 15 ms per `merge-base`).
Details: spec `## Review Triage Log (round 2)`.

## Deferred (appended to `deferred-work.md`)

1. User-merged PRs (Blueprint Change, Proposal to `main`): no recorded merged head exists. Those worktrees stay stale; the remedy names `git -C <path> checkout --detach origin/staging`. Blocker: a new record or outside call is a design-contract change. Unblock: correct-course.
2. A batch `git rev-list` instead of one `merge-base` per head. Blocker: a new `GitApi` method. Unblock: the Epic 1 correct-course that fixes `designs/04-egress-api/git.md:26`.

## Not verified

No VM, no UAT (`TC-1.20-01` is the verifier's). The 22 s probe figure comes from the Edge Cases reviewer, not from my run.

## Notes for the leader

- Worktree stays dirty-free apart from this report. One lens (VG) mutates source for its probes; it restored all files (`git status` clean before my edits).
- Decision 6 held: the squash-merge count rests on the runner's `request.done` record. A request retry that records "already merged" is ignored on purpose.
