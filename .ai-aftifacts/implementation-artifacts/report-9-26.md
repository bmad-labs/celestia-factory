# Build report: Story 9.26 — A Setup PR carries product files only

Branch `story/9-26-a-setup-pr-carries-product-files-only`, cut from `feat/epic-9-reliability` @
`c3955cc1`. Build commit: `236256d4`. Implement phase only; review and UAT are the leader's.

## What changed

Product files (6):

- `skills/factory-dev/SKILL.md` (`## Before you code`): the commit-the-notes rule now applies to a
  feature or fix Story; a `kind: setup` Story keeps `## Implementation Notes` and the `in-review` flip
  uncommitted, commits nothing under `.ai-aftifacts/`, and copies the notes into the Story Handover
  Note with `celestia handover write --scope story` (AD-23).
- `runtime/celestia/shared/domain/rules/protected_path.py`: new pure `setup_pr_offenders(paths)` over
  the existing `TICKET_TREE`; a path that escapes the repository is an offender (fail closed). No
  second glob list.
- `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py`: on a `setup/` branch
  the push reads `changed_paths(worktree, "origin/main", "HEAD")` before the token call. A Ticket Tree
  path raises `CF202` naming the files; a missing `origin/main` raises `CF604`; nothing is pushed and
  no `branch.pushed` is written.
- `runtime/celestia/shared/domain/apis/git_api.py`: `merge_keeping_ours(worktree, ref, paths, author)
  -> list[str]` on the protocol.
- `runtime/celestia/shared/api/impl/git_cli_api.py`: `merge --no-commit`, keep HEAD's version of each
  named path, `git add` each resolved path, `git rm --force` a path whose ours is a delete, commit with
  `Merge main into staging; keep staging's Ticket Tree for <paths>`; any path left aborts and returns
  the list; a failure before the merge starts aborts and raises `CF999`.
- `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py`: `_merge_and_push`
  splits the conflict list with `setup_pr_offenders`. A product-file conflict keeps today's one
  Escalation and `CF609`; a Ticket Tree-only conflict calls `merge_keeping_ours` and then writes the
  Setup Story's `done` and pushes in the same sync.

Shared test fake: `runtime/celestia/modules/publishing/usecases/fakes.py` gains
`FakeGit.merge_keeping_ours` and `kept_conflicts`.

Error text: `runtime/celestia/utils/error_codes.py` and `designs/01-project-structure/error-codes.md:57`
carry the same `CF609` text, per E9-1 and E9-3 (spec text verbatim):
"`main` does not merge into `staging`: a product file conflicts; the message names the files; merge by
hand, push `staging`, and start again". `test_error_codes` parity passes.

Tests (5 files, 11 added, 2 updated):

| Test | File |
| --- | --- |
| `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` | `shared/files/repositories/test_dev_skill_story_handoff.py` |
| `test_should_name_each_ticket_tree_path_when_setup_offenders_are_read` | `shared/domain/rules/test_protected_path.py` |
| `test_should_keep_a_product_file_out_when_setup_offenders_are_read` | same |
| `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file` | `modules/github_writes/usecases/test_push_own_branch_usecase.py` |
| `test_should_push_when_a_setup_branch_touches_product_files_only` | same |
| `test_should_not_check_paths_when_the_branch_is_a_story_branch` | same |
| `test_should_write_no_branch_pushed_record_when_the_push_is_refused` | same |
| `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` | same |
| `test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds` | `shared/api/impl/test_git_cli_api.py` |
| `test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs` | same |
| `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` | same |
| `test_should_raise_cf999_and_abort_when_merge_keeping_ours_cannot_start` | same |
| `test_should_merge_and_write_done_when_only_ticket_tree_paths_conflict` | `modules/delivery/commands/handlers/test_sync_staging_handler.py` |
| `test_should_open_one_escalation_when_a_product_file_conflicts` | same |
| `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` | same |
| update `test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it` | adds `origin/main` to `refs` |
| update `test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts` | new refusal text |

`_setup_origin` gained `pr_spec` and `pr_extra`; it now stages with `git add --all`.

## Red to green, per task

Each test was written first and run red before the code.

- **AC 1.** Red: `3 failed, 15 passed`; the named test failed on `commit nothing under
  \`.ai-aftifacts/\``, `Story Handover Note` and `` `celestia handover write --scope story` ``
  (`assert True is False`). Green after the skill edit: `18 passed`.
- **AC 2, pure rule.** Red: collection `ImportError: cannot import name 'setup_pr_offenders'`. Green
  after the rule: `177 passed`.
- **AC 2, push.** Red: `3 failed, 21 passed`; the named test failed
  `Failed: DID NOT RAISE FactoryError` (the push succeeded with no path read); the no-record and
  `CF604` tests failed the same way. Green: `24 passed`.
- **AC 3/4, keep-ours primitive.** Red: `4 failed, 39 passed`, `AttributeError` on the missing method.
  A second red pass after the first implementation: `3 failed`, the kept file was missing because
  `git checkout --ours` leaves the index unmerged (`UU`), measured in a scratch repo, so the `git add`
  pass is required; the delete/modify test was also arranged wrong (a delete of a path only `main`
  added merges cleanly) and now starts from a path both sides had. Green: `43 passed`.
- **AC 3, sync.** Red: `2 failed, 79 passed`; the AC 3 first test failed with the old refusal
  `main does not merge into staging: both changed …/spec-4-2-set-the-stack-commands.md`. Green after
  the handler, the fake and the `CF609` pair: `84 passed` (handler plus `test_error_codes`).

## Gates (AGENTS.md section 9, in order, on the final tree)

1. `uv run --no-project --with ruff==0.17.3 ruff format --check` — `1182 files already formatted`,
   exit 0.
2. `uv run --no-project --with ruff==0.17.3 ruff check` — `All checks passed!`, exit 0.
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` —
   `7182 passed in 441.20s`.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

## Smell check (section 10)

- **Duplicated Code** — the `CF609` raise existed twice in `_merge_and_push`; fixed by
  `_refuse_conflicts`. Accepted: the two call sites keep their own comment on why they refuse.
- **Primitive Obsession** — `merge_keeping_ours` takes `paths: tuple[str, ...]` and returns
  `list[str]`, the `GitApi` contract's existing shape for `merge`; accepted.
- **Long Method** — `_merge_and_push` grew by 11 lines; the conflict split is three statements and the
  refusal is one helper; accepted.
- No Shotgun Surgery, Feature Envy, Data Clumps, Divergent Change, Large Class, Long Parameter List,
  Message Chains, Dead Code or Speculative Generality found in the diff.

## Deferred design rows (E9-2, report only)

1. `designs/01-project-structure/modules.md:342` — the `PushOwnBranchUseCase` row names only `CF206`;
   it now also answers `CF202` (setup Ticket Tree commit) and `CF604` (no `origin/main`).
2. `designs/01-project-structure/shared-domain.md:134` — the `GitApi` method list has no
   `merge_keeping_ours(path, ref, paths, author) -> list[str]`.

Both belong in the epic-close correct-course proposal as one-line corrections. Also reported:
`designs/03-ingress-api/_api.json` `agent.push.requirements` says `AD-8, AD-14` and does not name
AD-23; harmless metadata.

## Drift from the plan

1. **Fake `refs` key.** The plan said add `"refs/remotes/origin/main": "m1"` to the existing setup push
   test. The use case reads `ref_sha(worktree, "origin/main")`, and `FakeGit.ref_sha` is a plain dict
   lookup, so the tests use `"origin/main": "m1"`. The production call follows the plan.
2. **Rule test paths.** The plan's example listed bare `sprint-status.yaml`; `TICKET_TREE` holds
   `.ai-aftifacts/implementation-artifacts/sprint-status.yaml`, so the test uses that real path, plus
   `../escape.md` for the fail-closed case. The rule matches `TICKET_TREE` exactly.
3. **`git add` after `checkout --ours`.** The plan's task text omitted it; the spec's step 3 names it,
   and the measurement (`git checkout --ours` leaves `UU`) proves it is required.
4. **Delete/modify arrangement.** The plan's sketch (staging deletes a path `main` adds) merges
   cleanly. The test puts the path on `main` first, branches `staging` from it, deletes it there, then
   modifies it on `main`, which is the real modify/delete conflict.
5. **One helper.** The two `CF609` raises became `_refuse_conflicts`, same behaviour.

No code contradicted the plan's design. No new record kind, no new RPC method, no new error code.

## Not done, by instruction

- Review phase: the leader dispatches reviewers.
- UAT `TC-9.26-01`: NOT RUN; the verifier and a UAT Runner own it.
- No merge, no push, no rebase.
- Files left uncommitted, not mine: `.ai-aftifacts/implementation-artifacts/current-situation-epic-9-reliability.md`,
  `tests/uat/run/2026-11-10-01/product`, `tests/uat/run/2026-11-10-01/product19`,
  `tests/uat/run/2026-12-08-03/`, `plan-9-26.md`, `epic-9-decisions.md`,
  `probe-report-2026-12-08-epic-9-followup.md`, `.ai-aftifacts/.DS_Store`.

## Round 2

Base `6847385a`; head `bfcf249b`. Triage: `triage-9-26-r1.md`. Every test was written first and run
red, except R1-6, whose proof is a killed mutant (stated below).

| Row | Test | Red | Green |
| --- | --- | --- | --- |
| R1-1 | `test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name` | `assert ['".ai-aftifacts/.../caf\\303\\251-setup.md"'] == ['.ai-aftifacts/.../café-setup.md']` | passes; `merge` returns the raw path and `setup_pr_offenders` names it |
| R1-1 | `test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path` | `FactoryError: main does not merge into staging: a product file conflicts (".ai-aftifacts/specs/spec-todo-cli/stories/caf\303\251-setup.md"); …` | passes; `staging` keeps `staging side`, the spec is `done`, no Escalation |
| R1-2 | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read` (7 params) | 7 failed, `assert True is False` (the words were absent) | passes |
| R1-3 | `test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict` | red on the old text: `assert 'Ticket Tree paths could not be settled' in '… a product file conflicts (…spec-4-2-…); …'` | passes; one Escalation, no push, no `commit_all` (no `done`) |
| R1-4 | same test, message half, plus `test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts` | the same red as R1-3 (the leftover branch spoke the product text) | both texts pinned: product `a product file conflicts (<paths>)`, leftover `Ticket Tree paths could not be settled (<paths>)` |
| R1-5 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[\`celestia handover write --scope story --story-id <id> --request-id <new id> --text]` | 1 failed, `assert True is False` | passes; the skill names the full runnable command |
| R1-6 | `test_should_name_the_in_review_flip_when_the_dev_reads_the_setup_rule` | mutant killed: with `` `in-review` flip `` removed from the skill the test fails (`assert True is False`); restored, it passes | passes |
| R1-7 | `test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict` | `assert 'Merge main into staging; keep staging's Ticket Tree for' == 'Merge main into staging'` (no path list to name on a clean merge) | passes; the merge commit exists, `left == []`, tree clean; the mutant that drops the commit fails the log assertion |
| R1-8 | `test_should_not_delete_the_path_when_checkout_ours_fails` | `Failed: DID NOT RAISE FactoryError` (the old code ran `git rm -f` and committed) | passes; `CF999` names the permission error, no `rm` argv |
| R1-9 | this section and the spec's `## Verification` | — | gains recorded at `bfcf249b` |

Product changes: `git_cli_api.merge`/`_unmerged` read unmerged paths with `-z`; `merge_keeping_ours`
decides delete/modify from `git ls-files -u -z` stage 2 instead of a failed checkout, and names no path
when none is kept; the handler passes `product=` so a leftover branch tells the truth; the
`bmad-build-auto` hand-off holds the setup exception; the Dev skill names the full handover command.

`git diff --name-only` callers checked: only `merge` and `_unmerged` read unmerged paths; `changed_paths`
already used `-z`, and `commit_subjects`/`commit_ids`/`ls_tree` read committed names, not conflicts.

Gates at `bfcf249b`: format 1182 files; ruff `All checks passed!`; pytest `7195 passed in 435.34s`;
node `37 pass, 0 fail`. Not fixed, per triage: the design-source rows, the branch-prefix and module-layout
notes, and the UAT scenario for AC 1 (proved by the template test now, by RETRO-9-05 end to end).

## Round 3

Base `a4710e9c`; head `86553873`. Triage: `triage-9-26-r2.md`. Every test ran red first, except R2-8,
whose proof is the mutant below.

| Row | Test | Red | Green |
| --- | --- | --- | --- |
| R2-1 | `test_should_keep_a_live_file_when_a_named_path_is_not_unmerged` | `FileNotFoundError: …/gate/merge/keep.md` (the stale name deleted the live file) | passes; `keep.md` keeps `live`, the conflict path keeps `staging side` |
| R2-1 | `test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` | `assert '…Ticket Tree for docs/conflict.md, keep.md' == '…for docs/conflict.md'` | passes; the subject names only the path acted on |
| R2-2 | `test_should_key_the_setup_exception_on_the_branch_when_the_hand_off_is_read` | `assert keyed_on_tracked_state is False` → `True` (`git ls-files` still keyed it) | passes; `git rev-parse --abbrev-ref HEAD` and the `setup/` branch rule; no `git ls-files` |
| R2-3 | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[…dirty for any reason…]` | `assert True is False` (the sentence was absent) | passes; step 4 exempts the whole setup tree |
| R2-4 | `test_should_answer_the_raw_name_when_a_tree_holds_a_non_ascii_path` | `assert name in paths` failed (the name came back C-quoted) | passes; `ls_tree` returns `docs/café.md` |
| R2-5 | `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` | message equality failed: the old text listed both paths and had no `stays staging's` | passes; text is `a product file conflicts (README.md); <spec> stays staging's; …`, and the Escalation says `keep \`staging\`'s side for <spec>` |
| R2-9 | same test | the product list was not pinned | the exact message pins the product list as `README.md` alone |
| R2-6 | `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused` | `assert 'git reset --soft HEAD~1' in message` failed; the message still held `git reset --soft origin/main` | passes; the new recipe, the spec-stays-uncommitted line, and `push again`; the old recipe is gone |
| R2-7 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[…--text "$(cat…]` and `[…capped at 20000 characters]` | 2 failed, `assert True is False` | passes; the skill names `--text "$(cat <file>)"`, the temp-file reason and the cap |
| R2-8 | `test_should_return_the_path_left_unmerged_when_only_one_named_path_is_resolved` | green first (the behaviour existed); mutant `left = []` fails it with `git commit failed: … you have unmerged files` | passes; the untouched path comes back and the merge is aborted |
| R2-10 | `test_should_raise_cf999_when_the_delete_cannot_be_staged` | `Failed: DID NOT RAISE FactoryError` (the `rm` return code was discarded) | passes; `CF999` names `unable to unlink` |

Product changes: `merge_keeping_ours` reads the unmerged set once and acts only on named paths inside
it, names only those in the subject, and uses `_local` for `git rm`; `ls_tree` reads `-z`; the handler
splits product and ticket paths and names the kept path in both the refusal and the Escalation; the
`CF202` message carries the safe drop recipe; the template keys the setup exception on the branch and
lets the tree be dirty for any reason; the skill and the template pass the notes with `--text
"$(cat …)"` under the 20000-character cap.

One full-suite run before the last one failed `test_sync_board_handler::
test_should_tell_the_issue_of_3_1_from_the_issue_of_3_10_when_both_are_stories`; it passed alone, in
the `publishing` sweep and in the `modules` sweep, and in the final full run (`7206 passed`). Recorded
as an unrelated one-off, not reproducible.

Gates at `86553873`: format 1182 files; ruff `All checks passed!`; pytest `7206 passed in 445.15s`;
node `37 pass, 0 fail`. Not fixed, per triage: the file→directory conflict, the non-UTF-8 path (noted
in the spec), the N+1 reads removed by R2-1, and the second-note headings (kept by R2-7's form).

## Final batch

Base `13e989d8`; code head `27cf0c6b`, docs head the commit after it. Triage: `triage-9-26-r3.md`, rows
R3-1 to R3-8. Every test ran red first.

### R3-1, the one recipe

`push_own_branch_usecase.py:96-110` now prints one non-interactive recipe for any position of the
offending commit:

```
git rebase --onto origin/main $(git log --format=%H -1 origin/main..HEAD -- <path>) $(git rev-parse --abbrev-ref HEAD)
```

The path is the one the message names; `git rebase --onto A B branch` replays `B..branch` onto `A`, so
the offending commit and every earlier commit leave the branch, and "re-commit the product files"
covers that loss. `git reset --soft origin/main`, `git reset --soft HEAD~1` and `git rebase -i` are
absent. "Keep the spec uncommitted in the worktree" and "re-commit the product files" stay.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused` | `assert 'git rebase --onto origin/main' in '… HEAD~1 … rebase -i origin/main …'` | passes; the recipe, the path inside it, both banned forms absent, and both retained sentences |
| `test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit` | `AttributeError: 'NoneType' object has no attribute 'group'` (no recipe to run) | passes; the real repo's `setup/` branch holds product commit → spec commit → product commit, `bash -c <the printed recipe>` exits 0, the second `execute` pushes, `changed_paths("origin/main", "HEAD") == (".gitignore",)`, the spec is not in `HEAD` |

The spec's AC 2 quote and its deviation note now carry this recipe.

### R3-2 and R3-8, the Handover Note form

No temp file. `skills/factory-dev/SKILL.md` and the `bmad-build-auto` step 3 both write the notes with
`--text "$(cat <<'EOF' … EOF)"`, a quoted delimiter, and keep the 20000-character sentence; the skill
names `CF210` for a file outside the worktree that is not the scratchpad.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[$(cat <<'EOF']`, `[…[EOF)"]]` | 2 failed, `assert True is False` | passes; skill carries both halves of the heredoc form |
| `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[$(cat <<'EOF']`, `[…[EOF)"]]` | 2 failed, `assert True is False` | passes; the template carries both halves, so the `$(cat …)` half is pinned (R3-8) |

### R3-3, the template exception

Step 3 keys the exception on either fact: `git rev-parse --abbrev-ref HEAD` starts with `setup/`, or
`git cat-file -e HEAD:{spec_file}` fails, so the spec is untracked in `HEAD` (a detached `HEAD` or a
side branch in the setup worktree answers the second). Step 4 lets the tree be dirty for any reason and
any dirty path stay dirty.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_key_the_setup_exception_on_the_branch_or_an_untracked_spec_when_the_hand_off_is_read` | `assert [] == ['`git rev-parse --abbrev-ref HEAD` starts with `setup/`', '`git cat-file -e HEAD:{spec_file}` fails']` | passes; both keys present |
| `test_should_let_any_dirty_path_stay_when_the_setup_exception_holds` | `assert True is False` (`For any other dirty path` still limited the tree) | passes; the limiting sentence is gone |
| `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[the tree may be dirty for any reason and any dirty path stays dirty]` | `assert True is False` | passes |

### R3-4, the mixed-conflict Escalation

`sync_staging_handler._ask_to_merge` says the merge was aborted, that `staging` still holds its side,
and that a hand merge must keep `staging`'s version of the Ticket Tree path while it takes `main`'s
product change; the recommendation repeats the keep.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` | `assert 'The merge was aborted' in '… `staging` keeps its side of: …'` | passes; the four sentences are pinned |

### R3-5, the no-op commit guard

`merge_keeping_ours` returns `[]` when nothing is staged and no merge is owed. The guard reads both:
`git diff --cached --quiet` and `MERGE_HEAD`. `MERGE_HEAD` is needed because a conflict resolved by
keeping `staging`'s side leaves an empty tree diff yet a merge commit is still owed; the existing
`test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` caught a staged-only guard
(`assert 'change docs/conflict.md' == 'Merge main into staging; …'`).

| Test | Red | Green |
| --- | --- | --- |
| `test_should_commit_nothing_when_merge_keeping_ours_finds_the_ref_already_merged` | `FactoryError: git commit failed: ` (empty reason) | passes; `[]`, the ref's own commit stays `HEAD` |

### R3-6, the duplicate path

`for path in dict.fromkeys(paths)` acts once per name, first-seen order.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_keep_the_path_when_a_name_repeats_in_the_named_paths` | `FileNotFoundError: …/gate/merge/docs/guide.md` (the second pass removed the kept file) | passes; the file keeps `staging side` |

### R3-7, the docstrings

`git_cli_api.merge_keeping_ours` and the `GitApi` protocol now say "the unmerged paths it acts on", not
"each named path". `CF609` stays: the product text is the design row, and the Ticket Tree leftover
keeps its own message (`Ticket Tree paths could not be settled (<paths>)`), pinned by
`test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict`. Prose only, no test; the spec
records the reused code.

### Gates (AGENTS.md section 9, in order, on the final tree)

1. `ruff format --check` — `1182 files already formatted`, exit 0.
2. `ruff check` — `All checks passed!`, exit 0.
3. `pytest` — `7214 passed in 442.24s`, exit 0.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

### Drift from the row text

1. **R3-5 guard.** The row named `git diff --cached --quiet` alone. That alone refused the existing
   keep-ours merge commit whose tree equals `HEAD`; `MERGE_HEAD` is the second condition, and both are
   read.
2. **The recipe drops earlier commits too.** `--onto origin/main <offending> <branch>` replays only the
   commits after the offending one, so a product commit before it leaves the branch. The retained
   "re-commit the product files" sentence is the instruction for that; the real-repo test proves only
   product files reach `main..HEAD`.

### Left for the verifier

`tests/uat/testcases/TC-9.26-01-a-setup-pr-carries-product-files-only.md` (uncommitted, the verifier's
file) still greps the replacement runtime for `git reset --soft HEAD~1` and names it as the remedy in
scenario 1. Both are now absent from the product; the case needs the new recipe before it runs.

## Final triage

Base `47ee2f32`; code head `dd495c3d`. Triage: `triage-9-26-final.md`, rows F1 to F8. Every test ran
red first.

### F1–F3, the refusal drops the path from the branch, not the history

`push_own_branch_usecase._refuse_ticket_tree_commit` now answers:

```
Ticket Tree files on a setup branch: <p1>, <p2>. A setup branch carries product files only. Drop them
from the branch without a history rewrite: `git rm --cached -- "<p1>" "<p2>" && git commit -m 'drop the
Ticket Tree files from the setup branch'`. The files stay on disk and uncommitted; push again.
```

No `rebase`, no `reset`, no `git log -1`; every offender the check found is named and each path is
double-quoted in the one command. The tree and the file stay put: only the index loses the path.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_name_the_index_removal_when_the_setup_push_is_refused` | `assert 'git rm --cached -- "…" && git commit' in '… git rebase --onto …'` | passes; no `rebase`, no `reset`, the on-disk sentence and `push again` |
| `test_should_clear_every_offender_and_keep_every_product_commit_when_the_printed_command_runs[spec-first]` | `AttributeError: 'NoneType' object has no attribute 'group'` (no `git rm --cached` in the message) | passes |
| `…[spec-last]` | same red | passes |
| `…[two-offenders]` | same red | passes; one command clears `.ai-aftifacts/specs/spec-todo-cli/…` and `.ai-aftifacts/implementation-artifacts/spec-9-1-second.md` |
| `…[path-with-space]` | same red | passes; `.ai-aftifacts/specs/spec-todo-cli/spec with space.md` is cleared |

Each shape asserts: the literal `bash -c <command from the message>` exits 0; every product commit
subject is still in `origin/main..HEAD`; `setup_pr_offenders(changed_paths("origin/main", "HEAD"))` is
empty; every offending file still exists and reads `?? <path>` in `git status --porcelain=v1 -z`; the
second `execute` pushes.

### F4 and F8, the notes come from the spec file

`skills/factory-dev/SKILL.md` and `bmad-build-auto` step 3 now write the note with

```
celestia handover write --scope story --story-id <id> --request-id <new id> --text "$(sed -n '/^## Implementation Notes/,$p' "<spec path>")"
```

The spec path is quoted and the file is data, so an apostrophe, a backtick, `$VAR` or a line `EOF` is
never shell syntax. The `CF210` sentence and the 20000-character sentence are pinned, as is "above it,
send the notes in more than one note".

| Test | Red | Green |
| --- | --- | --- |
| `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[--text "$(sed -n '/^## Implementation Notes/,$p' "<spec path>")"]` | `assert True is False` | passes |
| `test_should_read_the_notes_from_the_spec_and_never_from_a_heredoc_when_the_dev_reads_the_setup_rule` | `assert True is False` (`<<` present) | passes; no heredoc, no inline `--text "<words>"` |
| `test_should_read_the_notes_as_data_when_the_recorded_text_is_read` | `AttributeError` (no `sed` form) | passes; the form runs under `/bin/bash` over a spec holding `It's`, `` `backtick` ``, `$VAR` and a line `EOF`, and the recorded text equals the notes (less the trailing newline a command substitution drops) |
| `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[…sed…]`, `[…CF210…]`, `[…20000…]` | 3 failed, `assert True is False` | passes |
| `test_should_read_the_notes_from_the_spec_and_never_from_a_heredoc_when_the_hand_off_is_read` | `assert True is False` | passes |

### F5 and F7, the Escalation states facts only

`sync_staging_handler._ask_to_merge` stops prescribing `main`'s side for the product path. The context
ends at the facts; the recommendation keeps the Ticket Tree instruction the DM needs.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` | context equality failed on `A hand merge must keep … while it takes `main`'s product change` | passes; the exact context and the exact recommendation are pinned, and the product-side instruction is asserted absent |

Recommendation now reads: `merge main into staging by hand, keep `staging`'s version of <spec>, push
staging, then ask `celestia request sync-staging` again`.

### F6

The real-repo test is the F1–F3 table above: it always extracts the command from the `FactoryError`
message and covers spec-first, spec-last, two offenders and a space. The old `HEAD~1`-only fixture is
gone.

### Gates (AGENTS.md section 9, in order, on the final tree)

1. `ruff format --check` — `1182 files already formatted`, exit 0.
2. `ruff check` — `All checks passed!`, exit 0.
3. `pytest` — `7222 passed in 444.22s`, exit 0.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

### Left over

The old recipe's history-rewrite forms are gone from the product; the UAT case (the verifier's
uncommitted file) still greps `git reset --soft HEAD~1` and needs the new command before it runs.


## Remedy by status

Base `f6447c43`; code head `65ae70c6`. Triage: `review-9-26-blind-triage.md`, defects H1, M2, M3, M4.
Every test ran red first.

### H1 and M2, the refusal clears added, modified, deleted and renamed paths

`push_own_branch_usecase._refuse_ticket_tree_commit` reads both trees and splits the offenders it must
clear. An added path leaves the index with `git rm --cached`; a modified, deleted or renamed-away path
takes `main`'s version back in the index with `git restore --source=origin/main --staged` (index only,
so the Dev's notes stay in the worktree). A rename is both: its new name is added, its old name is
deleted. One `git commit` follows. Every path is `shlex.quote`d, so `$HOME` and a backtick stay literal.

Before, a modified spec became a permanent `D` and the next push refused again; a deleted one made
`git rm --cached` exit 128; the old double quotes expanded `$HOME` and ran a backtick.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_name_the_index_removal_when_the_setup_push_is_refused` | the message named no line-starting command | passes; `git rm --cached -- <path>` and the commit line are present, no `rebase`, no `reset` |
| `test_should_clear_every_offender_and_keep_every_product_commit_when_the_printed_commands_run[spec-first]`, `[spec-last]`, `[two-offenders]`, `[path-with-space]` | 4 failed; the second `execute` raised `CF202` because no printed command had run | passes |
| `…[spec-modified]` | same red | passes; the worktree keeps the Dev's notes, the commit tree matches `main` for the spec |
| `…[spec-deleted]` | same red | passes; the index takes `main`'s version, the diff is clean |
| `…[spec-renamed]` | same red | passes; the old name is restored in the index, the new name leaves it |
| `…[path-with-dollar]` | same red | passes; `spec-$HOME.md` is not expanded |
| `…[path-with-backtick]` | same red | passes; `` spec-`id`.md `` is not run |

Each shape extracts every `git ` line from the `FactoryError` message, runs it with `bash -c` in the
worktree, and then pushes again: every command exits 0, the second `execute` returns the branch, every
product commit subject stays in `origin/main..HEAD`, `setup_pr_offenders(changed_paths(...))` is empty,
and the files on disk match the shape.

### M3, the note stops at the next heading

`skills/factory-dev/SKILL.md` and `bmad-build-auto` step 3 now read

```
celestia handover write --scope story --story-id <id> --request-id <new id> --text "$(awk '/^## Implementation Notes/{f=1;next} f && /^## /{exit} f' "<spec path>")"
```

so `## Verification`, `## Review Findings` and the rest never enter the note. Before, a 16614-character
note on `spec-9-19` sent 23723 characters and failed the cap.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_read_the_notes_as_data_and_stop_at_the_next_heading_when_the_recorded_text_is_read` | `assert True is False` (the `awk` form was absent) | passes; a small note plus a 24000-character tail records the notes alone, and `## Verification` is absent from the text |
| `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[--text "$(awk …)"]` | `assert True is False` | passes |
| `test_should_read_the_notes_from_the_spec_and_never_from_a_heredoc_when_the_hand_off_is_read` | `assert True is False` (a `sed -n` form was still there) | passes; no `<<`, no `sed -n` |

### M4, a spec without the heading has a fallback

Both files say: when the spec holds no `## Implementation Notes` heading, write one short note from the
build plan and say the spec had none.

| Test | Red | Green |
| --- | --- | --- |
| `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[When the spec holds no `## Implementation Notes` heading]`, `[write one short note from the build plan and say the spec had none]` | 2 failed, `assert True is False` | passes |
| `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[…heading…]`, `[…short note…]` | 2 failed, `assert True is False` | passes |

### Gates (AGENTS.md section 9, in order, on the final tree)

1. `ruff format --check` — `1182 files already formatted`, exit 0.
2. `ruff check` — `All checks passed!`, exit 0.
3. `pytest` — `7231 passed in 442.29s`, exit 0.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

### Left over

The message says nothing about other staged changes, so the printed commit takes them too (blind L5);
not fixed here, it is not one of the four defects and needs a wording the check itself cannot prove. The
`epics.md` AC 2 wording ("drop that commit") stays a `bmad-correct-course` item (blind L6). The UAT case
still greps the old remedy and is the verifier's file.

## No printed recipe

Base `9033ef53`; code head `c58c8938`. Decision from the leader, recorded in the spec's
`## Verification`: the refusal prints no git command. AC 2 (`epics.md:2823-2824`) asks only for the file
name and "drop that commit".

### The message

```
`<path1>`, `<path2>` are Ticket Tree files; a setup branch carries product files only. Drop that commit
from the branch without rewriting history, then push again; the files stay on disk and uncommitted.
```

The code drops the status detection (`ls_tree` reads, the `A`/`M`/`D`/`R` split), the `shlex` import and
the per-status branches. Why: every printed recipe tried in four rounds was wrong in some branch shape
(`reset --soft`, `rebase -i`, `rebase --onto`, `rm --cached` plus a per-status restore), and
`origin/main` is not the branch point after the shared clone fetches (blind H1). The Dev decides how to
drop the commit.

### Tests

The nine command-execution shapes and their helpers are gone. The suite now pins:

| Test | What it proves |
| --- | --- |
| `test_should_name_every_offender_and_print_no_command_when_the_setup_push_is_refused` | the exact message for two offenders, both paths named, `Drop that commit`, `without rewriting history`, `stay on disk and uncommitted`, and no `git ` and no `origin/main` |
| `test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file` | `CF202`, the named path, the phrase, and no push |
| `test_should_push_when_a_setup_branch_touches_product_files_only` | product files push |
| `test_should_not_check_paths_when_the_branch_is_a_story_branch` | a story branch is not checked |
| `test_should_write_no_branch_pushed_record_when_the_push_is_refused` | no `branch.pushed` on refusal |
| `test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main` | the missing `origin/main` path still answers `CF604` |

Red: the new message test failed on the old text (`assert 'Drop that commit' in … 'Drop them from the
branch …'`). Green: `25 passed` in the file, then the full suite.

The hand-over `awk` form and the no-heading fallback are unchanged (M3's empty-note case is the fallback
sentence's job).

### Gates (AGENTS.md section 9, in order, on the final tree)

1. `ruff format --check` — `1182 files already formatted`, exit 0.
2. `ruff check` — `All checks passed!`, exit 0.
3. `pytest` — `7222 passed in 437.97s`, exit 0.
4. `node --test "installer/**/test_*.mjs"` — `tests 37`, `pass 37`, `fail 0`.

### Left over

The UAT case still names the old remedy and greps for it; it is the verifier's file. `epics.md` AC 2's
"drop that commit" wording now matches the message, so no correct-course item remains for AC 2. Blind
L2 (a fenced `## ` line inside the notes) and L3 (an empty section under the heading) stay open, outside
this decision.

Grammar fix: one offender reads "`<path>` is a Ticket Tree file … the file stays on disk and
uncommitted"; two or more keep the plural message. Both exact texts are pinned. Code head `b818d2da`;
gates: format `1182 files already formatted`, ruff `All checks passed!`, pytest `7222 passed in 437.27s`,
node `37 pass, 0 fail`.
