---
id: '9.26'
title: 'A Setup PR carries product files only'
status: 'in-review'
epic: '9'
review_loop_iteration: 0
baseline_commit: '19d73797'
deferred: []
---

# 9.26 A Setup PR carries product files only

Source: `epics.md:2811-2831`. Requirements: FR-1. Spine: AD-7 sync rule (`ARCHITECTURE-SPINE.md:261`), AD-23
setup status line (`ARCHITECTURE-SPINE.md:576`). Design: `designs/04-egress-api/git.md:42` (Ticket Tree
conflict keeps `staging`'s side), `designs/01-project-structure/modules.md:195` (`SyncStagingCommand`),
`designs/README.md` D31. Proposal: `sprint-change-proposal-2026-12-08-journey-findings.md` section 10.2 N1,
decision D6. Finding N1 (`tests/uat/run/2026-12-08-02/findings.md`).

As the User,
I want a Setup PR to hold product files only, and the `main` to `staging` sync to survive a Ticket Tree conflict,
So that one setup Story never freezes the Factory (FR-1, AD-7, AD-23; journey 2026-12-08-02, N1).

## Story

The 2026-12-08-02 journey froze at the first setup Story and never recovered.

- **The PR.** Setup PR #159 (`todo-cli.setup-gitignore`, branch from `main`) held two commits:
  `7041968e docs(spec): add Implementation Notes for the .gitignore Story` (adds
  `.ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md`, +57) and `7b18ce55`
  (`.gitignore`). Evidence: `evidence/pr-159-files.txt`.
- **The sync.** After the User merged #159 at 03:43:16, every `main` → `staging` sync refused `CF609`:
  "main does not merge into staging: both changed .ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md".
  The setup Story stayed `validating`, held the Lab's one slot, and no other Story was claimed.
- **The question.** Escalation #160 offered only "I merged main into staging by hand" or "Leave staging behind
  main" (`sync_staging_handler.py:249-255`). The User refused a hand merge; the DM retried and got `CF609` again.
- **The cause.** The Dev skill (`skills/factory-dev/SKILL.md:65-68`) says: "write your understanding and your
  build plan in the Story spec under `## Implementation Notes`. Commit that text on its own first". The same
  paragraph says that a `kind: setup` Story keeps its flip uncommitted because "the PR carries product files
  only (AD-23)". For a setup Story the first rule breaks the second. The dispatch copies the spec in as an
  untracked file (`dispatch_story_usecase.py:400-422`), and the guard allows the write
  (`protected_path.py:225-230`): "the grade still refuses a committed spec". A setup PR is never graded; Story
  9.15 hands it to the User on the validation pass. No check reads a setup PR's paths.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a `kind: setup` Story | the Dev skill keeps its Implementation Notes and its status flip uncommitted in the worktree, and the Story Handover Note carries the notes | `epics.md:2819-2821` |
| 2 | `celestia push` on a `setup/` branch whose `main..HEAD` touches a Ticket Tree path | the push is refused with a message that names the file and says to drop that commit | `epics.md:2823-2824` |
| 3 | a `main` to `staging` sync that conflicts only on Ticket Tree paths | the sync keeps `staging`'s side for them, merges, and writes the Setup Story's `done`; a conflict on a product file still opens one Escalation | `epics.md:2826-2828` |
| 4 | the 2026-12-08-02 evidence (Setup PR #159 merged with its Story spec) | the sync merges with no User git step | `epics.md:2830-2831` |

## Implementation Notes

### AC 1 — the Dev skill

`skills/factory-dev/SKILL.md:63-69` (`## Before you code`). Today:

```
Before you change any code, write your understanding and your build plan in the Story spec under
`## Implementation Notes`. Commit that text on its own first, so the Review Lead reads the plan next to the
result (NFR-6). For a `kind: setup` Story, keep the spec's `in-review` flip uncommitted: ...
```

New text keeps the first two sentences for feature and fix Stories, and says for a `kind: setup` Story: write
the notes in the worktree spec, commit nothing under `.ai-aftifacts/`, and copy the notes into the Story
Handover Note (`celestia handover write --scope story`), because the setup PR carries product files only
(AD-23). The skill is installed by the installer; edit `skills/factory-dev/SKILL.md` only (never
`.claude/skills/` copies).

### AC 2 — the push check

`modules/github_writes/usecases/push_own_branch_usecase.py:51-80` pushes first and records after. The check runs
**before** the push, inside `execute`, when `request.branch` starts with `setup/`:

1. `self._git.changed_paths(worktree, "origin/main", "HEAD")` (`shared/domain/apis/git_api.py:137`).
2. A pure rule in `shared/domain/rules/` (for example `setup_pr_offenders(paths) -> tuple[str, ...]`) matches
   them against `TICKET_TREE` (`protected_path.py:58-66`). Reuse `story_pr_offenders`
   (`protected_path.py:180`) if its shape fits; do not add a second glob list.
3. An offender raises `FactoryError(ErrorCode.PROTECTED_PATH, …)` (`CF202`, `utils/error_codes.py:45-49`) with
   the message: "`<path1>`, `<path2>` are Ticket Tree files; a setup branch carries product files only.
   Drop that commit from the branch without rewriting history, then push again; the files stay on disk and
   uncommitted." Every offender path is backticked and listed; the message prints no git command. No push
   happens and no `branch.pushed` is written.

A branch with no `origin/main` ref answers the existing `CONFIG_MISSING` path, not a pass.

### AC 3 — the sync keeps `staging`'s side on a Ticket Tree conflict

`modules/delivery/commands/handlers/sync_staging_handler.py:203-228` (`_merge_and_push`). Today
`self._git.merge(merge, REMOTE_MAIN_BRANCH, …)` returns the conflict list
(`shared/api/impl/git_cli_api.py:140-150` aborts the merge and returns the names), and any conflict raises
`CF609` after `_ask_to_merge`.

New flow:

1. Split `conflicts` with the same `TICKET_TREE` rule as AC 2.
2. Any product-file conflict: today's behaviour (one Escalation, `CF609`).
3. Ticket Tree conflicts only: merge again keeping `staging`'s side for those paths. This needs one new
   `GitApi` method (domain interface `shared/domain/apis/git_api.py`, impl `git_cli_api.py`), for example
   `merge_keeping_ours(worktree, ref, paths, author) -> list[str]`: `git merge --no-commit <ref>`, then
   `git checkout --ours -- <paths>` and `git add <paths>`, then commit with the message
   "Merge main into staging; keep staging's Ticket Tree for <paths>" (`git.md:42`: "The merge commit names
   the paths it kept"). It returns any conflict that is left; a left conflict aborts and goes to step 2.
4. Then `_write_setup_done` and the push run as today, so the Setup Story gets `done` and `merged` in the same
   sync (AD-6, AD-7).

`CF609` text (`utils/error_codes.py:224-230` and `designs/01-project-structure/error-codes.md:57`) changes in
this Story, both files together, so `test_error_codes` parity holds: "`main` does not merge into `staging`: a
product file conflicts; the message names the files; merge by hand, push `staging`, and start again". The
handler message at `sync_staging_handler.py:219-220` says the same.

### AC 4 — the run evidence

A unit test replays the shape with a real temporary git repository (the handler tests already use fakes; this
one belongs with `git_cli_api` tests): `main` adds `stories/setup-gitignore-python-and-task-file.md` (57 lines,
`## Implementation Notes`), `staging` adds the same path with the Plan text (43 lines), and `main` also adds
`.gitignore`. The merge keeps `staging`'s file and brings `.gitignore`.

### Layers

- The offender rule is pure (`shared/domain/rules/`, standard library only, D18).
- `git` calls stay in `shared/api/impl/git_cli_api.py` behind `GitApi`.
- No new record kind and no new RPC method.

### Design decisions settled before the build

1. Keeping `staging`'s side is a runner merge choice for the Ticket Tree only (D6, `git.md:42`). A product
   file conflict is never resolved by the runner.
2. The push check uses `CF202`; no new error code. The message names the file and the fix.

## AC to test

| AC | Test |
| --- | --- |
| 1 | `tests/` skill text check in the style of the existing Role skill checks (`shared/files/repositories/test_po_skill_*`): `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` |
| 2 | `modules/github_writes/usecases/test_push_own_branch_usecase.py` — **first, from the run:** `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`, then `test_should_name_every_offender_and_print_no_command_when_the_setup_push_is_refused`, `test_should_push_when_a_setup_branch_touches_product_files_only`, `test_should_not_check_paths_when_the_branch_is_a_story_branch`, `test_should_write_no_branch_pushed_record_when_the_push_is_refused`, `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main`; `shared/domain/rules/test_protected_path.py` — `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` |
| 3 | `modules/delivery/commands/handlers/test_sync_staging_handler.py` — `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict`, `test_should_open_one_escalation_when_a_product_file_conflicts`, `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict`; `shared/api/impl/test_git_cli_api.py` — `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs`; `utils/test_error_codes.py` parity passes after the `CF609` text change |
| 4 | `shared/api/impl/test_git_cli_api.py` — **first, from the run:** `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` |

## UAT

`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md`. NOT RUN until the build.

## Verification

Gates at `b818d2da` (no printed recipe), in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1182 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7222 passed in 437.27s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

AC 1 is proved by the unit skill test and by the `bmad-custom/bmad-build-auto.toml` text test. Both
files are prose, so no test executes their rule: the text tests pin every sentence, and the end-to-end
proof is the RETRO-9-05 journey, where a setup Story must reach `done` with no `CF202` and no `CF609`.
The template exception keys on either fact: the `setup/` branch, or a spec that is untracked in `HEAD`
(a detached `HEAD` or a side branch in the setup worktree), and any dirty path on that worktree stays
dirty.

AC 2 (`epics.md:2823-2824`) asks only that the message names the file and says to drop that commit, so
the refusal does exactly that and prints no command: "`<path1>`, `<path2>` are Ticket Tree files; a setup
branch carries product files only. Drop that commit from the branch without rewriting history, then push
again; the files stay on disk and uncommitted." One offender reads "`<path>` is a Ticket Tree file … the
file stays on disk and uncommitted". The decision is recorded: every printed recipe tried
before (a soft reset, `git rebase -i`, `git rebase --onto`, `git rm --cached` with a per-status restore)
was wrong in some branch shape, and `origin/main` is not the branch point after the shared clone fetches
(blind H1). The message names every offender, states the worktree result, and leaves the command to the
Dev.
`test_should_name_every_offender_and_print_no_command_when_the_setup_push_is_refused` pins the exact
plural text, both paths, the absence of `git ` and the absence of `origin/main`; the singular text is
pinned in the `CF202` test;
`test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file`
keeps the code and the named path, and the product-only, story-branch and no-record tests keep the rest
of AC 2.

The Handover Note command reads the notes from the spec file with
`--text "$(awk '/^## Implementation Notes/{f=1;next} f && /^## /{exit} f' "<spec path>")"`; the file is
data, so an apostrophe, a backtick, `$VAR` or a line `EOF` is never shell syntax, and the range stops at
the next `## ` heading, so a later section never enters the note.
`test_should_read_the_notes_as_data_and_stop_at_the_next_heading_when_the_recorded_text_is_read` runs
that form over a spec whose tail is over 20000 characters and compares the recorded text with the notes
alone. Both files also say what to do when the spec holds no `## Implementation Notes` heading: write
one short note from the build plan and say the spec had none.

`CF609` keeps the code the spec names. The row text speaks of a product-file conflict, and the handler
answers `CF609` also when a Ticket Tree path is left after the keep-ours merge; that leftover message
stays distinct (`Ticket Tree paths could not be settled (<paths>)`) and its own test pins it (R3-7).

The keep-ours primitive commits only when a merge is still owed: an already-merged ref leaves no
`MERGE_HEAD` and no staged change, so it returns `[]` instead of failing `git commit` with no reason
(R3-5). A repeated name in `paths` is acted on once (R3-6).

A conflict path that is not valid UTF-8 is outside the Ticket Tree's naming rules: `-z` returns bytes
and the CLI decodes them with the locale, so such a path is not matched. Accepted (triage R2, "Not
fixed") and noted here.

UAT `TC-9.26-01` — NOT RUN, attempt 1 on 2026-12-08: the court started but the Factory's plan guard stopped
every claim (seven-day Claude window at 90%, `claims-stopped`, reason `plan`), so no Setup Story reached a Dev.
Run folder `tests/uat/run/2026-12-08-04/` holds the evidence (`02-budget.json`, `05-issue-168.json`,
`01-status-auth.txt`); the report is `uat-9-26-run1.md`. The User lifted the budget block on 2026-12-09 and the
case is re-run in the batched UAT pass.

### Setup merge proof (UAT run `2026-12-09-10`, scenario 2)

The UAT showed the remaining hole. A Setup PR targets `main` and the User merged it with a normal merge
commit. The sync's merged-PR probe accepted only a PR whose **base** was `staging`, and
`SyncStagingHandler._merged_pr` asked only when `worktrees.json` still held the Story's branch. With no
`done` and no `merged`, the Story stayed `validating` and held the Lab.

The fix is at `7055654a`:

- `GitHubApi.pull_for_commit(sha, base=STAGING_BRANCH)` takes the PR's base. The default keeps the
  readiness grade on `staging`; `GitHubGhApi` filters the associated PRs by that base, and prefers a
  `setup/` head before choosing the newest merge.
- `GitHubApi.merged_pulls_for_commit(sha, base)` answers every merged candidate, so one foreign PR does
  not hide the Story's own PR for the same commit.
- `SyncStagingHandler._merged_pr` builds `pushed: sha → Story id` from every `branch.pushed` record. It
  closes a Story on its recorded PR number (written at `agent.pr.open`), or on a merged PR whose head
  equals the Story's branch (from `worktrees.json` or its newest push), or whose head SHA is one only
  that Story pushed. A SHA shared by two Stories names neither. The PR-number write is best-effort: a
  store fault is logged and the open still answers the PR number, so the next sync recovers it.
- A `worktrees.json` read fault (`readable` False) skips the PR proof for that sync. A Story already
  `merged` skips the probe.

Tests, written and run red before the fix:

| Test | File |
| --- | --- |
| `test_should_write_one_done_and_merged_when_a_setup_pr_merged_into_main_with_a_merge_commit` | `modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| `test_should_find_the_merged_setup_pr_when_only_the_push_record_names_its_branch` | same |
| `test_should_not_take_another_setup_storys_merged_pr` | same |
| `test_should_close_neither_story_when_two_stories_record_one_sha` | same |
| `test_should_check_every_merged_pull_when_one_names_the_story` | same |
| `test_should_close_on_the_recorded_pr_when_no_branch_or_sha_matches` | same |
| `test_should_not_take_a_merged_pr_whose_head_is_not_a_setup_branch` | same |
| `test_should_not_take_a_closed_unmerged_pr_as_the_setup_merge` | same |
| `test_should_not_take_a_merged_pr_into_staging_for_a_setup_story` | same |
| `test_should_skip_the_merged_pr_probe_when_worktrees_json_did_not_read` | same |
| `test_should_skip_the_merged_pr_probe_when_the_run_is_already_merged` | same |
| `test_should_take_the_merged_pr_when_its_head_branch_was_renamed_after_the_push` | same |
| `test_should_take_the_merged_pr_when_a_newer_push_names_another_branch` | same |
| `test_should_take_the_merged_pr_when_the_worktree_record_is_stale` | same |
| `test_should_record_the_pr_number_in_the_storys_worktree_entry` | `modules/github_writes/usecases/test_open_pr_usecase.py` |
| `test_should_answer_the_pr_number_when_the_worktree_store_fails_to_record_it` | same |
| `test_should_answer_every_merged_pull_into_the_base_when_a_commit_lists_two` | `shared/api/impl/test_github_gh_api.py` |
| `test_should_choose_the_setup_head_over_a_later_pr_when_both_name_the_commit` | same |
| `test_should_ask_for_the_staging_base_when_the_readiness_grade_reads_the_pull` | `modules/delivery/usecases/test_grade_readiness_usecase.py` |

Gates at `68c60e1f`, in `AGENTS.md` section 9 order:

1. `ruff format --check` — `1186 files already formatted`.
2. `ruff check` — `All checks passed!`.
3. `pytest` — `7487 passed in 501.13s`.
4. `node --test "installer/**/test_*.mjs"` — `37 pass`, `0 fail`.

UAT: `TC-9.26-01` — S1 PASS and S3 PASS; S2 FAIL at `tests/uat/run/2026-12-09-10/` because the setup Story's `done` came from a hand commit (finding #191: `pull_for_commit` only accepted a PR based on `staging`). #191 is fixed (`eefc290e`) and the RETRO-9-05 journey (`tests/uat/run/2026-12-10-01/`, PASS) shows every setup PR merged into `main` reaching `done` from the sync, with no `CF609`.
