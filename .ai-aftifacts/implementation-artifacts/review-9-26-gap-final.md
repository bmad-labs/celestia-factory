# Verification gap review: Story 9.26 final batch

Lens: does this batch have tests that can fail? Batch diff `13e989d8...47ee2f32`; Story base
`c3955cc1`. Model `deepseek-v4.1-flash`, fresh context. Reviewer: Verification Gap Finder.

No product file was edited. No VM was started. No `tests/uat/` file and no planning artifact was
touched. Every mutant is an isolated copy under `$TMPDIR/celestia-review-gap-9-26-final/`. The batch
tree and the working tree are unchanged: `git status --porcelain runtime skills bmad-custom designs`
prints nothing, and the export at `base/` is byte-identical to `git archive 47ee2f32` (checked with
`diff -r`, `__pycache__` and `.pytest_cache` excluded).

## Baseline

`base/` at `47ee2f32`, five test files, one command:

```
233 passed in 42.49s
```

## Row by row: revert the fix, read the red test

Each row names the mutant, the real red count and the test that went red. Command for every row:
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`.

| Row | Mutant (in its own copy) | Red | Test that went red |
| --- | --- | --- | --- |
| R3-1 | `push_own_branch_usecase.py:104-106` recipe → `` `git rebase --onto origin/main HEAD~1 $(git rev-parse --abbrev-ref HEAD)` `` | `1 failed, 1 passed`, 24 deselected | `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused`. **The real-repo test passed** — see finding 1. |
| R3-1 | drop `-- {offenders[0]}` from the recipe | `2 failed`, 24 deselected | both the naming test and `test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit` (`AttributeError` on the tampered message) |
| R3-2 | `skills/factory-dev/SKILL.md:70` heredoc → `--text "<the notes>"` | `3 failed, 19 passed` | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[$(cat <<'EOF']`, `[EOF)"]`, `[--text "$(cat]` |
| R3-2/R3-8 | `bmad-build-auto.toml:21` → `--text "$(cat <the notes>)"` | `2 failed, 47 passed` | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read[$(cat <<'EOF']`, `[EOF)"]` |
| R3-3 | delete the `git cat-file -e HEAD:{spec_file}` half | `1 failed, 48 passed` | `test_should_key_the_setup_exception_on_the_branch_or_an_untracked_spec_when_the_hand_off_is_read` |
| R3-3 | delete the `git rev-parse --abbrev-ref HEAD` + `setup/` half | `3 failed, 46 passed` | the key test plus two parametrized wordings of the setup test |
| R3-3 | narrow "any dirty path stays dirty" to "the Story files" | `1 failed, 48 passed` | `…the_completion_step_is_read[the tree may be dirty for any reason and any dirty path stays dirty]` |
| R3-4 | delete `The merge was aborted, so ` | `1 failed`, 82 deselected | `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` |
| R3-4 | delete `` `staging` still holds its side of: <kept> `` | `1 failed` | same test |
| R3-4 | delete `while it takes `main`'s product change` | `1 failed` | same test |
| R3-5 | drop `and not self._merging(worktree)` | `1 failed, 52 passed` | `test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` |
| R3-5 | delete the whole no-op guard | `1 failed`, 51 deselected | `test_should_commit_nothing_when_merge_keeping_ours_finds_the_ref_already_merged` |
| R3-6 | `dict.fromkeys(paths)` → `paths` | `1 failed, 2 passed`, 50 deselected | `test_should_keep_the_path_when_a_name_repeats_in_the_named_paths` |
| R3-7 | not mutated: docstring and comment text only; no runtime effect | — | — |

Every R3 row except R3-1's recipe test has a test that observes the change and goes red for the
named reason.

## Findings

### The printed-recipe test accepts a recipe that never reads the named commit

- **Changed surface:** the refusal recipe at
  `runtime/celestia/modules/github_writes/usecases/push_own_branch_usecase.py:104-106`:
  `"Drop the commit that adds it: `git rebase --onto origin/main "` /
  `f"$(git log --format=%H -1 origin/main..HEAD -- {offenders[0]}) "` /
  `"$(git rev-parse --abbrev-ref HEAD)`. "`
- **Impacted consumer:** every Dev that runs `celestia push` on a `setup/` branch and follows the
  printed recipe.
- **Existing test evidence:** `test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit`
  at `runtime/celestia/modules/github_writes/usecases/test_push_own_branch_usecase.py:354` extracts the
  recipe from the message (line 367) and runs it with `bash -c` (line 370). Its fixture
  `_real_setup_branch` at `:336` commits `("config/stack.toml", …)`, `(SETUP_PR_SPEC, …)`,
  `(".gitignore", …)` in that order (`:342-345`). The offending commit is therefore **always
  `HEAD~1`**.
- **Missing verification:** a fixture where the offending commit is not `HEAD~1`, so the test proves
  the recipe finds the named commit and not the tip's parent.
- **Demonstration:** the mutant `` `git rebase --onto origin/main HEAD~1 $(git rev-parse --abbrev-ref HEAD) # -- {offenders[0]})` ``
  keeps the path text (so the naming test still matches) and ignores it at run time.
  `2 passed, 24 deselected`. Both the naming test and the real-repo test stay green. That recipe is
  correct only when the offending commit is `HEAD~1`; it leaves the spec committed when the spec is
  the first commit or when two product commits follow it, so the next `celestia push` is refused
  again. This is the exact failure shape R3-1 was written to stop, and the current test cannot see
  it.
- **Consequence:** a path-blind recipe ships green, and a Dev on a branch with two product commits
  after the spec gets a second refusal after a successful rebase.
- **Disposition:** `patch` — change `_real_setup_branch` to `config/stack.toml`, `SETUP_PR_SPEC`,
  `docs/notes.md`, `.gitignore`, and assert `changed_paths(…) == ("docs/notes.md", ".gitignore")`;
  the offending commit is then two behind the tip. Keep the extraction and `bash -c` run unchanged.

### The mixed-conflict Escalation recommendation lost its only assertion

- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:272`
  `recommendation += f", keep `staging`'s version of {', '.join(kept)}"`.
- **Impacted consumer:** the Delivery Manager reads `recommendation` in the `decision` Escalation
  that `_ask_to_merge` opens for a mixed conflict.
- **Existing test evidence:** the batch replaced `assert f"keep `staging`'s side for {SETUP_SPEC}" in
  ask.recommendation` with four `ask.context` assertions at
  `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:193-196`. Line 195
  now reads `assert f"keep `staging`'s version of {SETUP_SPEC}" in ask.context`. No test in the repo
  asserts this recommendation (`grep -rn "keep .{0,2}staging.{0,2}s version"` finds only the handler
  line, the new context assert, and the report prose).
- **Missing verification:** an assertion on the recommendation that `_ask_to_merge` builds.
- **Demonstration:** `recommendation += f", keep `main`'s version of …"` (the opposite instruction)
  gives `83 passed` over the whole `test_sync_staging_handler.py`. The DM would read a recommendation
  that contradicts the context, and no test fails.
- **Consequence:** the mixed-conflict hand-merge instruction regresses silently, and the DM keeps
  `main`'s side of the Ticket Tree path, which re-commits the spec to `staging` — the AC 3 defect.
- **Disposition:** `patch` — add one line at
  `test_sync_staging_handler.py:196`: `assert f"keep `staging`'s version of {SETUP_SPEC}" in
  ask.recommendation`.

### Two reason sentences in the Handover Note form are unpinned

- **Changed surface:** `skills/factory-dev/SKILL.md:71-72` and `bmad-custom/bmad-build-auto.toml:21`:
  `the quoted `'EOF'` delimiter keeps a backtick or `$(…)` in the notes literal, and no file is written`
  / `outside the worktree, where the guard refuses one (`CF210`) unless it is the session scratchpad.`
  and `The quoted `'EOF'` delimiter keeps a backtick or `$(…)` in the notes literal, and no file
  outside the worktree is written, because the guard refuses one (`CF210`) unless it is the session
  scratchpad.`
- **Impacted consumer:** the Dev following the step 3 hand-off and `## Before you code`.
- **Existing test evidence:** both parametrize lists pin the command and the cap —
  `"$(cat <<'EOF'"`, `'EOF)"'`, `"capped at 20000 characters"` — and neither sentence above. The
  triage's "Not fixed" note says "the text tests pin every sentence"; they do not.
- **Missing verification:** the two sentences that give the reason for the heredoc and the ban on a
  file outside the worktree.
- **Demonstration:** deleting `and no file outside the worktree is written, because the guard refuses
  one (`CF210`) unless it is the session scratchpad. ` from `bmad-build-auto.toml` gives
  `49 passed`. Deleting `, and no file is written` / `outside the worktree, where the guard refuses
  one (`CF210`) unless it is the session scratchpad` from `SKILL.md` gives `22 passed`.
- **Consequence:** a later edit can drop the rule that forbids the temp file — the R3-2 defect — with
  no red test. The command stays pinned, so this is documentation drift, not a broken command.
- **Disposition:** `patch` — add `"CF210"` and `"no file"` (or the full clause) to both parametrize
  lists at `test_dev_skill_story_handoff.py:52` and `test_bmad_build_auto_override.py:105`.

### No test runs the recipe when two Ticket Tree paths sit in different commits

- **Changed surface:** the same recipe line, `push_own_branch_usecase.py:105`, keys on
  `offenders[0]` while the message at `:103` names `', '.join(offenders)`.
- **Impacted consumer:** a Dev whose setup branch commits two Ticket Tree paths in two commits.
- **Existing test evidence:** `test_should_let_the_push_pass_when_the_printed_recipe_drops_a_middle_spec_commit`
  (`test_push_own_branch_usecase.py:354`) commits one Ticket Tree path only. No other test runs the
  recipe against a second offender.
- **Missing verification:** a second offender in a later commit, or a second refusal after the first
  recipe.
- **Demonstration:** probe in `probe/` with commits `sprint-status.yaml`, then the spec, then
  `.gitignore`. The message names both paths; the recipe exits `0`; `changed_paths(origin/main, HEAD)`
  comes back `(".ai-aftifacts/specs/…/setup-two-ticket-tree-files.md", ".gitignore")`; the second
  `execute` raises `CF202` again, now naming the spec alone. When the spec commit comes first, the
  same shape clears both in one run. So the recipe converges in one or two rounds depending on commit
  order, and no test states which it is.
- **Consequence:** one extra refusal round for this input shape; every refusal is truthful and each
  message offers a working next recipe, so no bad instruction ships.
- **Disposition:** `defer` — record the shape in the spec's `## Verification`; the behaviour is
  correct per message, and a test is only worth adding if the Story wants one round in all cases.

## Other findings

- None outside the findings above. I read the four changed product files, the four changed test
  files, the two changed text files, and the batch's spec and report sections.

## Counts

| Severity | Count | Rows |
| --- | --- | --- |
| high | 0 | — |
| medium | 2 | printed-recipe false pass; lost recommendation assertion |
| low | 2 | unpinned reason sentences; multi-offender recipe not covered |

## Restore

Every mutant is a copy under `$TMPDIR/celestia-review-gap-9-26-final/` (`m1_recipe_hardcoded`,
`m1b_pathblind_recipe`, `m2_recipe_no_path`, `m3_no_dedupe`, `m4_staged_only_guard`, `m5_no_guard`,
`m6_no_aborted`, `m7_no_still_holds`, `m8_no_product_change`, `m9_wrong_recommendation`,
`m10_no_catfile_key`, `m11_no_branch_key`, `m12_dirty_narrowed`, `m13_skill_no_heredoc`,
`m14_toml_no_heredoc`, `m15_toml_no_cf210_reason`, `m16_skill_no_cf210_reason`, `probe`). No mutant
was applied to the batch tree or to the repo. `base/` is byte-identical to `git archive 47ee2f32`, and
`git status --porcelain runtime skills bmad-custom designs` is empty at `47ee2f32`. No test process,
VM, or background job of this review is left running.

## Verdict

**FAIL.** Two medium gaps: the real-repo recipe test passes a recipe that ignores the named commit,
and the mixed-conflict recommendation has no test. No high gap. Four gates were not rerun; the
Verifier owns them and `report-9-26-verify.md` stops at Round 3 (`13e989d8`), so the final batch has
no gate record from that report.
