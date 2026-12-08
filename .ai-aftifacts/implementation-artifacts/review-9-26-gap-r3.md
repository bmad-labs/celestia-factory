# Review 9.26, round 3: verification gap

Story 9.26 "A Setup PR carries product files only". Fix diff `a4710e9c...13e989d8` (Story base `c3955cc1`).
Lens: can each round-3 fix fail a test. Reviewer `gap-reviewer-9-26-r3`, model deepseek-v4.1-flash.
Fresh context.

- **Verdict:** FAIL. 0 high, 2 medium, 1 low.
- **Head read:** `13e989d8`. The repo tree was read only; no test ran there and no file was edited there.
  `git status --short -- runtime skills bmad-custom designs` is empty after this review.
- **Copy:** `$TMPDIR/celestia-review-gap-9-26-r3/`, exported with `git archive 13e989d8 | tar -x`.
  One `base` copy and one copy per mutant.
- **Cleanup:** every mutant restored. All 14 folders (base plus 13 mutant copies) now hold the five product files with the
  `13e989d8` sha256 (checked against `git show 13e989d8:<path>`):
  `git_cli_api.py` `9709659b…`, `bmad-build-auto.toml` `eb94c124…`, `SKILL.md` `0a8aff07…`,
  `sync_staging_handler.py` `21b1fa97…`, `push_own_branch_usecase.py` `29417ba8…`.
  No VM started. Nothing left running. No file under `tests/uat/` or `.ai-aftifacts/planning-artifacts/`
  was touched.

Command, all runs from a copy, `UV_RUN` = `uv run --no-project --with pytest==9.2.0 --with
jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q`.

Baseline: the six touched test files at `13e989d8` give `402 passed in 42.28s`.

## What I ran

| Mutant | Revert | Red |
| --- | --- | --- |
| M-R2-1 | delete `if path not in unmerged: continue` (`git_cli_api.py:167-168`) | `2 failed, 49 deselected` |
| M-R2-2a | step 3 key back on tracked state only, `"$(cat"` and cap kept | `3 failed, 43 passed` |
| M-R2-2b | whole step 3 back to the `a4710e9c` text | `4 failed, 42 passed` |
| M-R2-2c | `"when its spec is untracked"` for `"whatever the tracked state of its spec"` | **`46 passed`** — finding M2 |
| M-R2-3a | step 4 back to `a4710e9c` ("untracked spec and its `in-review` flip") | `1 failed, 45 passed` |
| M-R2-4 | `ls_tree` back to `--name-only` + `splitlines()` | `1 failed, 50 deselected` |
| M-R2-5a | `product = not ticket` (`sync_staging_handler.py:217`) | `2 failed, 81 deselected` |
| M-R2-5b | swap the two lists (`product` = ticket paths) | `3 failed, 80 deselected` |
| M-R2-6 | refusal back to `git reset --soft origin/main` | `1 failed, 24 deselected` |
| M-R2-7a | drop `"$(cat` from `SKILL.md:71` | `1 failed, 19 passed` |
| M-R2-7b | drop `` `text` is capped at 20000 characters. `` from `SKILL.md:72` | `1 failed, 19 passed` |
| M-R2-7c | template `--text "$(cat …)"` back to `--text "<the words …>"`, cap kept | **`46 passed`** — finding M1 |
| M-R2-8 | `left = self._unmerged(worktree)` → `left = []` | `1 failed, 1 passed, 49 deselected` |
| M-R2-10 | `git rm` via `_local` → `_call` (return code discarded) | `1 failed, 50 deselected` |
| M-L1 | `ls_tree` keeps the trailing empty field (`if name` removed) | **`51 passed`** — finding L1 |
| M-check | `_unmerged` keeps the empty field (`if path` removed) | `1 failed, 50 deselected` (clean) |

## Per R2 row

| Row | Test that dies on revert | Red count and failing assertion |
| --- | --- | --- |
| R2-1 | `test_should_keep_a_live_file_when_a_named_path_is_not_unmerged` (`test_git_cli_api.py:338`), `test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged` (`:352`) | 2. `FileNotFoundError: …/gate/merge/keep.md`; subject becomes `… for docs/conflict.md, keep.md` |
| R2-2 | `test_should_key_the_setup_exception_on_the_branch_when_the_hand_off_is_read` (`test_bmad_build_auto_override.py:133`), params `git rev-parse --abbrev-ref HEAD` and `` `setup/` branch is the exception `` (`:108-109`) | 3 (key half only), 4 (whole step 3). `assert True is False`; `missing is False` |
| R2-3 | param `the tree may be dirty for any reason: the spec, the unit path copies, the notes` (`:118`) | 1. `assert True is False` |
| R2-4 | `test_should_answer_the_raw_name_when_a_tree_holds_a_non_ascii_path` (`test_git_cli_api.py:728`) | 1. `assert 'docs/café.md' in ('README.md', '"docs/caf\\303\\251.md"')` |
| R2-5 / R2-9 | `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict` (`test_sync_staging_handler.py:172`) | `product = not ticket`: `DID NOT RAISE FactoryError`. Swap: exact message names the spec as the product path |
| R2-6 | `test_should_name_a_safe_commit_drop_when_the_setup_push_is_refused` (`test_push_own_branch_usecase.py:295`) | 1. `assert 'git reset --soft HEAD~1' in message`. The test also asserts `'git reset --soft origin/main' not in message` (`:312`) |
| R2-7 | params 6 (`:66`) and 7 (`:67`) of `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read` (`test_dev_skill_story_handoff.py:65`) | 1 each. `assert True is False` |
| R2-8 | `test_should_return_the_path_left_unmerged_when_only_one_named_path_is_resolved` (`test_git_cli_api.py:434`) | 1. `FactoryError: git commit failed: … you have unmerged files` instead of `left == ["docs/b.md"]` |
| R2-10 | `test_should_raise_cf999_when_the_delete_cannot_be_staged` (`:409`) | 1. `DID NOT RAISE FactoryError` |

Every row above is closed for the literal revert the triage names. Two rows are not closed for a
semantically equal rewrite. Those are M1 and M2 below.

## Findings

### M1 (medium): the template's `--text "$(cat …)"` form is not pinned; only the skill's is

- **Changed surface:** `bmad-custom/bmad-build-auto.toml:21`:
  `--text "$(cat <a file outside the worktree>)"`, after writing them to that file: a double-quoted
  `--text` would run a backtick or `$(…)` in the notes as a command`.
  This is the round-3 R2-7 fix in the template.
- **Impacted consumer:** the Dev Agent that runs `bmad-build-auto`'s step 3 hand-off, which is the
  program that actually executes the template. `skills/factory-dev/SKILL.md:71` is the same rule, but
  the hand-off reads the template.
- **Existing test evidence:** `runtime/celestia/shared/files/repositories/test_bmad_build_auto_override.py:115`
  pins only the prefix:
  `"`celestia handover write --scope story --story-id <story id> --request-id <new id> --text"`.
  The only `"$(cat` assertion in the repo is `test_dev_skill_story_handoff.py:66`, which reads
  `skills/factory-dev/SKILL.md`, not the template. `grep -rn 'cat <'` finds no test for the template.
- **Missing verification:** one param `'--text "$(cat'` (or `'<a file outside the worktree>'`) in
  `test_bmad_build_auto_override.py`.
- **Demonstration:** revert only the template's `--text` value to the round-2 form
  `--text "<the words under ## Implementation Notes>"`, keep "capped at 20000 characters" and every
  other word. Result: `46 passed`. The mutant re-introduces shell evaluation of the notes and no test
  notices.
- **Consequence:** the template tells the Dev to pass the notes in a double-quoted `--text`. A backtick
  or `$(…)` in the notes runs as a command and corrupts the note. The skill keeps the warning; the
  executed hand-off loses it. The triage R2-7 ordered the safe form in both places.
- **Disposition:** `patch` — add `'--text "$(cat'` to the template test's param list. One line; it dies
  on the mutant above.

### M2 (medium): the setup exception is pinned against the literal `git ls-files`, not against tracked state

- **Changed surface:** `bmad-custom/bmad-build-auto.toml:21`:
  ``A `setup/` branch is the exception, whatever the tracked state of its spec``.
  Triage R2-2 ordered "a `setup/` branch follows the setup rule whatever the tracked state".
- **Impacted consumer:** the same step 3 hand-off. With tracked-state keying, a setup spec already on
  its branch (PR #159's shape) is not excepted, so the hand-off commits `.ai-aftifacts/`.
- **Existing test evidence:** `test_bmad_build_auto_override.py:133-142` asserts only
  `"git ls-files" not in on_complete` and `"3. Commit only `{spec_file}`, " in on_complete`.
  The parametrized test pins `` `git rev-parse --abbrev-ref HEAD` `` and
  `` `setup/` branch is the exception ``. None of them pin "whatever the tracked state".
- **Missing verification:** an assertion on the tracked-state-agnostic clause, e.g.
  `"whatever the tracked state of its spec" in on_complete`, or an equivalent that forbids an
  untracked-only rule.
- **Demonstration:** replace `whatever the tracked state of its spec` with
  `when its spec is untracked`, keep `git rev-parse --abbrev-ref HEAD` and `` `setup/` branch is the
  exception ``. Result: `46 passed`. The shipped rule is now tracked-state keyed again, which is the
  exact R2-2 defect. For contrast, the literal round-2 text (with `git ls-files`) does die: `3 failed`
  on the key half, `4 failed` on the whole step 3.
- **Consequence:** a setup Story whose spec is already tracked commits `.ai-aftifacts/`; `celestia
  push` answers `CF202` and the Story blocks. That is the N1 freeze this Story exists to prevent.
- **Disposition:** `patch` — one assertion on the clause in
  `test_should_key_the_setup_exception_on_the_branch_when_the_hand_off_is_read`.

### L1 (low): the new empty-name filter in `ls_tree` has no test

- **Changed surface:** `runtime/celestia/shared/api/impl/git_cli_api.py:312`:
  `return tuple(name for name in raw.split("\0") if name)`. The `if name` is new with the `-z` fix.
- **Impacted consumer:** the five `ls_tree` call sites (`spec_paths`, `retro_file`, drift, open PR,
  plan read). Each ignores an empty name today.
- **Existing test evidence:** `test_should_answer_every_path_the_commit_holds_when_the_tree_is_read`
  (`:711`) and `test_should_answer_the_raw_name_when_a_tree_holds_a_non_ascii_path` (`:728`) assert
  membership only. No test reads an empty tree or a ref with no paths.
- **Missing verification:** `assert "" not in paths` in either test.
- **Demonstration:** `return tuple(raw.split("\0"))` keeps the trailing empty field. Result:
  `51 passed`. The companion filter in `_unmerged` is covered: removing `if path` fails
  `test_should_abort_and_raise_cf999_when_the_merge_fails_with_no_conflict`.
- **Consequence:** an empty path enters `ls_tree`. No current consumer treats it as a path, so the
  effect is dormant. A future `startswith` or prefix check could take `""` as a match.
- **Disposition:** `patch` — one assertion in the existing tree test, or drop the filter if an empty
  field cannot occur.

## Checks that came back clean

- No test in the six touched files is skipped or `xfail`ed; all run in gate 3.
- Both text tests read the shipped files, not a fixture copy.
- The R2-1 guard is observed at both ends: a stale name keeps the live file, and the commit subject
  names only the path acted on.
- The R2-5 fix is observed on all three conflict shapes: product only (no keep-ours call), ticket only
  (merge and `done`), mixed (message names `README.md` alone, `<spec>` "stays staging's", Escalation
  recommendation says `keep `staging`'s side for <spec>`).
- The R2-6 test asserts the new recipe, the spec-stays-uncommitted line, `push again`, and the absence
  of `git reset --soft origin/main`.
- The R2-8 test reaches the real leftover branch: a real repo, one named and one unnamed conflict,
  `left == ["docs/b.md"]`, `status --porcelain` empty.
- The R2-10 test kills the discarded return code, and the real delete/modify test still proves the
  `_has_ours` stage-2 parse.
- `_ask_to_merge(kept=())` is exercised by `test_should_open_one_escalation_when_a_product_file_conflicts`;
  its recommendation text is not asserted, but no branch is unrun.
- `merge_keeping_ours` is on `GitApi`, the only implementation is `GitCliApi`, and `RecordingGit`
  subclasses it. No other implementation needs adoption.

## What I verified, and what I did not

- Verified: the six touched test files at `13e989d8` (`402 passed`); 16 mutant runs. Thirteen kill a
  named test. M-R2-2c, M-R2-7c and M-L1 stay green, which are M2, M1 and L1. Every restore matches
  `13e989d8` by sha256.
- Not verified: the full `7206 passed` gate. It is the verifier's run, and no product code changed in
  this review.
