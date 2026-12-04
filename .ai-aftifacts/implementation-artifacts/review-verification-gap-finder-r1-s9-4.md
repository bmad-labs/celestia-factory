# Review — Verification Gap Finder, Round 1, Story 9.4

- Object: `git diff 48d90174..52d9c01f` on `feat/9-4-setup-story-reaches-main` (commit `52d9c01f`).
- Story: `epics.md:2298-2322`, CAP-4; AD-7 line 260, AD-6 line 239, AD-23 Setup row.
- Lens: verification gaps only. Every test below was read at the commit under review.
- Counts checked: `pytest --collect-only -q` collects **6216** tests at `52d9c01f`, the same number the
  report and the spec claim. The full-suite result is recorded at the end of this file.
- UAT label: `NOT RUN` in the report, the spec, the plan row and the case. No false PASS claim. See F10.

## Findings

### F1 — HIGH: a refused sync advances the `main_sha` cursor, so the retry can never write the merged Setup Story's `done`

- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:254`
  `if previous is None or previous == head:` (followed by `return`). The done scan only runs between the
  last stored `main` head and the new one.
- **Impacted consumer:** the Delivery Manager's `celestia request sync-staging` retry
  (`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:408-418`). The watch saves the
  new `main` head even when the sync refuses:
  `runtime/celestia/modules/observing/usecases/watch_github_usecase.py:127-129`
  `# The head is stored whatever the sync answered, so one head gets one sync (AD-7).` /
  `self._save(stored, moved, silver, plans, issue_cursor, main, now)`.
- **Existing test evidence:**
  `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:1371`
  covers only a clean sync with `previous` one commit behind. The conflict test at `:1347` uses
  `FakeSnapshots()` (no cursor) and never retries after the cursor advanced. No test sets
  `previous == head` after a `CF609` and then expects the `done`.
- **Missing verification:** a conflict sync, then the cursor save the watch makes, then the retry that
  succeeds, then the Story's `done` on `staging`.
- **Demonstration:** Setup PR merges into `main`; the sync refuses with `CF609` (for example a config
  file that also changed on `staging`). The Escalation recommends "merge main into staging by hand, push
  staging, then ask `celestia request sync-staging` again". The watch has already saved the new
  `main` head. On the retry `previous == head`, so `_write_setup_done` returns. The spec stays
  `ready-for-dev` forever: a later `main` move compares from the already-saved head and never includes
  the Setup squash commit. All current tests pass.
- **Consequence:** the one documented retry path loses AC3's `done`; the Escalation's own instruction
  causes the loss.
- **Smallest closing test:** in `test_sync_staging_handler.py`, build an origin where `staging` also
  changes the setup PR's config file, run the sync into `CF609`, set `FakeSnapshots({"main_sha": <new
  main>})` to the value the watch saves, resolve the conflict on `origin/staging`, run the sync again,
  and assert `status: done` plus `$STORY: done` on `origin/staging`.

### F2 — HIGH: AC3's "no Ticket Tree file" is tested only for `sprint-status.yaml`; the Story's own spec is still allowed on a `setup/` branch

- **Changed surface:** `runtime/celestia/shared/domain/rules/protected_path.py:181-182`
  `if role in LAB_ROLES and _matches(relative, TICKET_TREE):` / `return _own_spec(relative, story_id)`.
  A `setup/` branch falls through this generic Lab rule, so its own `spec-*.md` is accepted.
- **Impacted consumer/site:** the Setup PR hook and the Bronze grade, both through
  `story_pr_offenders` (`protected_path.py:143`) and `may_write` (`:96`).
- **Existing test evidence:**
  `runtime/celestia/shared/domain/rules/test_protected_path.py:639` passes only
  `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`. The grade test at
  `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:5787` also passes only
  `sprint-status.yaml`. I ran the rule at this commit:
  `story_pr_offenders((".ai-aftifacts/implementation-artifacts/spec-4-4-a-build.md",), "4-4",
  "setup/ci-workflow", ...)` returns `()` — no offender. The Story's own spec is allowed.
- **Missing verification:** an assertion that the Story's own `spec-*.md` is refused on a `setup/`
  branch.
- **Demonstration:** a wrong (and current) implementation that keeps `_own_spec` for `setup/` passes
  every new test. A setup PR adding its own spec passes the hook and grades above Bronze, even though
  AD-7 line 260 says "A Setup PR carries product files only, never a Ticket Tree file, so the sync
  cannot conflict on a Story spec".
- **Consequence:** a Dev that creates its Story spec in the main-based worktree can merge it into
  `main`; the next sync can then conflict on that spec — the exact failure J13/J14 were meant to
  prevent.
- **Smallest closing test:** add the own spec path
  (`.ai-aftifacts/implementation-artifacts/spec-4-4-a-build.md`) to
  `test_should_refuse_a_ticket_tree_file_when_the_branch_is_a_setup_branch` and to the setup Bronze
  test, and assert it is an offender. This test fails today; the rule needs the setup branch to refuse
  every Ticket Tree path.

### F3 — MEDIUM: the "status-only" proof is path-restricted, so a third file in the `done` commit ships unseen

- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:309-310`
  `diff = self._git.diff(merge, before, head, (spec, done_commit.SPRINT_STATUS))` /
  `if not done_commit.status_lines_only(diff, spec):`.
  The commit itself sweeps everything:
  `runtime/celestia/shared/api/impl/git_cli_api.py:190` `self._local(worktree, ["add", "--all"])`.
- **Impacted consumer/site:** the `done` commit pushed to `staging` (`_done_on`,
  `sync_staging_handler.py:269-315`); AD-6 line 239 requires a commit that "changes only status lines".
- **Existing test evidence:**
  `test_sync_staging_handler.py:1371` asserts only `status: done`, the sprint line, the subject and one
  push. It never inspects the commit's file list. I reproduced the miss in a scratch repo: with a third
  file added by `commit_all`, the restricted `diff` makes `status_lines_only` return `True`; the
  unrestricted diff returns `False`, and `git diff --name-only` shows the third file.
- **Missing verification:** the `done` commit's changed paths equal exactly the spec and
  `sprint-status.yaml`.
- **Demonstration:** an untracked leftover in `gate/merge` (a previous failed run, or an accidental
  write) or a wrong implementation that writes a third file is committed by `add --all`, passes the
  path-restricted check, and is pushed to `staging`. The new test still passes.
- **Consequence:** the status-only `done` can carry a source or config file to `staging`.
- **Smallest closing test:** in the clean-sync test, assert
  `run_git("show", "--name-only", "--format=", "staging", cwd=origin)` equals the spec and
  `sprint-status.yaml`; or drop a stray file into `gate/merge` before the sync and expect
  `DONE_DIFF_INVALID` and no push.

### F4 — MEDIUM: AC5 names `feature` **and** `fix`; only `feature` is covered

- **Changed surface:** `runtime/celestia/modules/delivery/usecases/dispatch_story_usecase.py:234`
  `setup = story.kind == SETUP` (and `_worktree_kind`, `:356-358`).
- **Impacted consumer/site:** dispatch of a `kind: fix` Story, named by AC5 (`epics.md:2322`).
- **Existing test evidence:** `test_dispatch_story_usecase.py:62` defaults `kind="feature"`; no test in
  that file uses `kind="fix"` (the only `kind="fix"` in the repo is the grade fixture at
  `test_execute_request_usecase.py:2956`). The spec's AC5 row names only the feature test.
- **Missing verification:** a `kind: fix` dispatch on `story/<id>-<slug>` from the claim SHA, with
  `kind: story` in `worktrees.json`.
- **Demonstration:** a wrong implementation `setup = story.kind != "feature"` passes every new and
  existing dispatch test: the setup test uses `setup`, the feature test uses `feature`. Every `fix`
  Story would then branch from `main` on `setup/`.
- **Consequence:** fix Stories bypass `staging` and open setup PRs into `main` undetected.
- **Smallest closing test:** dispatch a Story with `kind="fix"` and assert
  `("worktree_add", ..., STORY_BRANCH, SHA)` plus `entry["kind"] == "story"`.

### F5 — MEDIUM: the Escalation dedupe key is tested only for the same heads; a constant request id passes

- **Changed surface:** `sync_staging_handler.py:231`
  `request_id=f"runner:sync-staging:{head}:{staging_sha or 'none'}"`.
- **Impacted consumer/site:** `OpenEscalationUseCase` dedupe by request id
  (`runtime/celestia/modules/help/usecases/open_escalation_usecase.py:49-52`), reached by the DM's
  unanswered conflict.
- **Existing test evidence:** `test_sync_staging_handler.py:1364-1368` runs the same `FakeGit` twice
  (same heads) and asserts `[first_id, first_id]`. It never changes a head.
- **Missing verification:** a second refusal at different heads gets a different request id.
- **Demonstration:** a wrong implementation with a constant id (for example `"runner:sync-staging"`)
  passes the test. A later conflict at new heads reuses the first id; `same_ask` compares the new
  context and raises `CF104`, which `_ask_to_merge`'s broad `except Exception` swallows
  (`sync_staging_handler.py:245-246`). The new conflict opens no Escalation; only the health problem
  records it.
- **Consequence:** the second distinct conflict reaches nobody, contrary to AC4's "one Escalation names
  the conflicting paths".
- **Smallest closing test:** after the first refusal, change `MAIN_REF` or `STAGING_REF` in `mock_git`,
  execute again, and assert the second request id differs and its `context` names the second path pair.

### F6 — LOW: the "no done" match test cannot see a missing colon in the Story-id prefix

- **Changed surface:** `sync_staging_handler.py:265`
  `if not any(subject.startswith(f"{story.id}:") for subject in subjects):`.
- **Existing test evidence:** `test_sync_staging_handler.py:1394` uses the subject
  `"9-9: Another Story (#8)"`, which matches neither `startswith("4-2:")` nor `startswith("4-2")`.
- **Missing verification:** a subject whose id has the Story id as a prefix, for example `4-20`.
- **Demonstration:** a wrong implementation that drops the colon (`startswith(story.id)`) passes both
  sync tests; the commit `"4-20: Another Story"` marks Story `4-2` `done`.
- **Consequence:** a sibling Story's merge flips the wrong Story to `done` on `staging`.
- **Smallest closing test:** add a second setup Story `4-20` and a subject `"4-20: …"`; assert Story
  `4-2` stays `ready-for-dev`.

### F7 — LOW: no test asserts that a clean sync opens **no** Escalation

- **Changed surface:** `_ask_to_merge` is called only in the conflict branch
  (`sync_staging_handler.py:203-207`), but no test pins that.
- **Existing test evidence:** `_target` registers `OpenEscalationCommand` into a list for every test
  (`test_sync_staging_handler.py:76`), yet the clean-sync test at `:91` does not pass or inspect that
  list. Only the conflict test at `:1347` inspects it.
- **Missing verification:** `escalations == []` after a merge that succeeds.
- **Demonstration:** a wrong implementation that calls `_ask_to_merge` before the conflict check (or on
  every sync with an empty path list) passes the suite. It would open an Escalation for every healthy
  sync.
- **Consequence:** a false conflict ask reaches the DM on every `main` move.
- **Smallest closing test:** in `test_should_clone_and_merge_main_from_main_when_origin_has_no_staging`,
  pass `escalations=[]` and assert it stays empty.

### F8 — LOW: a refused `celestia request sync-staging` is not tested, though the docstring claims its `CF` answer

- **Changed surface:** `execute_request_usecase.py:411-412`
  `The command is the same one the watch and `start` send, so a refusal answers its `CF` code...`.
- **Existing test evidence:** `test_execute_request_usecase.py:5767` covers only the success path (the
  bus callback appends and returns).
- **Missing verification:** a handler that raises `CF609`; the request record must be `request.refused`
  with that code, and no `request.done` may be written.
- **Demonstration:** a wrong implementation that catches the sync error and still calls `_done` passes
  the retry test. The DM would read "main and staging agree" after a refused sync.
- **Consequence:** a refused retry looks successful; the DM stops working the conflict.
- **Smallest closing test:** register a `SyncStagingCommand` handler that raises
  `FactoryError(ErrorCode.STAGING_CONFLICT, ...)`; assert `request.refused` holds `CF609` and no
  `request.done` exists.

### F9 — LOW: two Setup Stories merged in one `main` move are untested; a `break` after the first passes

- **Changed surface:** `sync_staging_handler.py:262` `for story in stories:`; one `done` commit and one
  push for all matches.
- **Existing test evidence:** `test_sync_staging_handler.py:1371` has one setup Story and one subject.
- **Missing verification:** the second Story also gets its status-only `done` in the same sync.
- **Demonstration:** a wrong implementation that stops after the first match passes every new test.
- **Consequence:** the second merged Setup Story never turns `done`.
- **Smallest closing test:** put two setup Stories in `SETUP_PLAN` with two matching main commits;
  assert both specs and both sprint lines read `done`, and still one push.

### F10 — LOW: the UAT is `NOT RUN` while the case's harness gate says Control YES and Observation YES

- **Changed surface:** `tests/uat/test-plan.md:631` row status `NOT RUN`; report
  `.ai-aftifacts/implementation-artifacts/report-build-9-4.md:57`; case
  `tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md:7`; harness gate at `:14`.
- **Gap:** the index legend (`tests/uat/test-plan.md:300`) reserves `BLOCKED` for a case that needs a
  live Claude Code turn at the User's cost or the User's own Mac. The case needs a live court and the
  User's merge, yet the harness gate says the agent controls and observes everything. One of the two is
  wrong, and the mandatory end-of-Story UAT has no evidence.
- **Demonstration:** all four texts agree on `NOT RUN`, so the label does not overclaim. But AC3's
  user-visible half ("after the User merges it the runner writes the `done`") has only unit-test
  evidence, and the setup worktree from `main` may not hold the plan or spec that `dispatch_prompt`
  names (`dispatch_prompt.py:32-34` names `unit_path`, e.g. `epics.md`). No run has observed either.
- **Smallest closing action:** run `TC-9.4-01` on `factory-lab` (the User performs the merge), or mark
  the row `BLOCKED — the User merges the setup PR` and record that blocking step. Do not leave
  `Control YES` with an unrun case.

## Wrong implementation that would still pass, per new test

| New test | Wrong implementation that passes | Finding |
| --- | --- | --- |
| `test_should_open_one_sync_conflict_escalation…` | constant request id; escalation opened on every sync | F5, F7 |
| `test_should_write_the_setup_storys_status_only_done…` | commits a third file; drops the `Factory-Agent` trailer | F3 |
| `test_should_write_no_done_when_main_moved_without…` | `startswith(story.id)` without the colon | F6 |
| `test_should_write_no_done_when_the_setup_storys_spec_already_says_done` | returns early when only the spec says `done`, skipping a lagging sprint line | — |
| `test_should_create_a_setup_worktree_from_main…` | `setup = kind != "feature"` (fix treated as setup) | F4 |
| `test_should_reuse_the_setup_worktree…` | reuses any existing branch | — |
| `test_should_run_the_sync_again…` | records `request.done` even when the sync refused | F8 |
| `test_should_grade_bronze_when_a_setup_pr_carries_sprint_status` | allowed by F2's own-spec hole; sprint-only is covered | F2 |
| `test_should_write_the_result_when_a_setup_branch_and_pr_hold_head` | accepts any `setup/` branch in the worktree, not the recorded one | — |
| `test_should_push_the_recorded_setup_branch…` | — | — |
| `test_should_refuse_cf206_when_a_setup_worktree_pushes_another_setup_branch` | — | — |
| `test_should_record_the_origin_main_commit…` | picks `main` for every Story (existing claim test pins `staging`) | — |
| `test_should_accept_only_the_recorded_setup_branch…` | — | — |
| `test_should_refuse_a_ticket_tree_file_when_the_branch_is_a_setup_branch` | keeps `_own_spec` for `setup/` | F2 |

## AC coverage

| AC | Test evidence | Gap |
| --- | --- | --- |
| 1 | dispatch setup branch/base/kind, claim `origin/main` | none found |
| 2 | Protected globs, push ownership, PR base `main` | none found |
| 3 | Bronze on sprint, three sync `done` tests, build-result proof | F1, F2, F3 |
| 4 | one conflict Escalation, retry via `agent.request` | F5, F8 |
| 5 | feature dispatch unchanged | F4 (fix unstated in tests) |

## Other findings

- Confirmed defect, not only a test gap: the `setup/` branch still allows the Story's own
  `spec-*.md` (`protected_path.py:181-182`, rule unchanged since `48d90174`), so a Setup PR can carry
  a Ticket Tree file into `main`. AD-7 line 260 forbids it.
- Report/spec accuracy: the spec lists
  `test_should_allow_a_workflow_when_the_branch_is_a_setup_branch` among the Story's test evidence
  (`spec-9-4-a-setup-story-reaches-main.md:134`), but that test already exists at `48d90174`
  (`test_protected_path.py:593`). It is valid evidence; it is not new.
- The `done` commit's trailer (`done_commit.TRAILER`) is not asserted by the sync test. A wrong
  implementation that drops it passes F3's test; the approve path has its own tests, the sync path
  does not.

## Suite result

- `pytest -q` at `52d9c01f`: **6216 passed in 402.42s**, 0 failed. The report's count is accurate.
- `pytest --collect-only -q` also collects 6216. No skip or deselection found.
