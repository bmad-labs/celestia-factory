# Review 9.26, round 2: verification gap

Story 9.26 "A Setup PR carries product files only". Fix diff `6847385a...a4710e9c` (Story base `c3955cc1`).
Lens: are the round-2 changes covered by tests that can fail. Reviewer `gap-reviewer-9-26-r2`, model
deepseek-v4.1-flash. Fresh context.

- **Verdict:** PASS. 0 high, 0 medium, 2 low.
- **Head read:** `a4710e9c`. The worktree of the repo was read only; no test run and no edit there.
- **Copy:** `$TMPDIR/celestia-review-gap-9-26-r2/`, exported with `git archive a4710e9c | tar -x`.
- **Cleanup:** every mutant restored. After the last restore, all 8 changed product files match
  `git show a4710e9c:<path>` by sha256, and `git status --short -- runtime skills bmad-custom` on the repo is
  empty. No VM started. No file under `tests/uat/` or `.ai-aftifacts/planning-artifacts/` read for edit.

Command, all runs from the copy:

```
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q <files>
```

## What I ran

| Run | Mutation | Result |
| --- | --- | --- |
| base | none, 4 touched test files | `190 passed in 57.67s` |
| M1 | `_unmerged` back to `diff --name-only` + `splitlines()` | `2 failed` (both non-ASCII tests) |
| M2a | delete the whole setup-exception sentence in step 3 | `6 failed, 36 passed` |
| M2b | delete only `then commit nothing under \`.ai-aftifacts/\`, ` | `1 failed, 41 passed` |
| M2c | delete only `, so do not treat that dirty tree as \`blocked\`` | `1 failed, 41 passed` |
| M3 | `if left:` refusal removed | `1 failed` (DID NOT RAISE) |
| M4a | product branch `product=True` → `False` | `1 failed` (product text) |
| M4b | leftover branch `product=False` → `True` | `1 failed` (leftover text) |
| M4c | product branch `product=True` → `product=not ticket` | `83 passed` — no test red, see G2 |
| M5 | skill command back to `celestia handover write --scope story` | `1 failed, 18 passed` |
| M6 | remove `` and the `in-review` flip `` from the skill | `1 failed, 18 passed` (only the new test) |
| M7 | drop the clean-completion `git commit` | `1 failed` (`log -1` is `change staging.txt`) |
| M8 | restore the old failed-`checkout --ours` inference | `1 failed` (permission test); delete/modify test still green |
| M8b | `_has_ours` stage check `== "2"` → `== "3"` | `1 failed` (real delete/modify test, `FactoryError` from the failed checkout) |
| F2 | `left = self._unmerged(...)` → `left = []` | `129 passed` across both files — see G1 |

## Per R1 row

| Row | Test that fails when the fix is reverted | Real effect or proxy | R1 status |
| --- | --- | --- | --- |
| R1-1 | `test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name` (`test_git_cli_api.py:338`) and `test_should_merge_and_write_done_when_the_only_conflict_is_a_non_ascii_ticket_tree_path` (`test_sync_staging_handler.py:1492`). M1: `2 failed`, and the handler failure prints the C-quoted path `"…/caf\303\251-setup.md"` | Real. Both build a real `origin` through `make_origin`/`push_change` and run the real `GitCliApi`; the handler test reads `staging:<path>` on the origin and `status: done` in `staging:<SETUP_SPEC>` | Closed |
| R1-2 | `test_should_leave_a_setup_spec_uncommitted_when_the_completion_step_is_read` (7 params). M2a `6 failed`; M2b `1 failed`; M2c `1 failed` | Text of a template, which is the deliverable; the triage ordered exactly this style. Each half is pinned separately | Closed |
| R1-3 | `test_should_refuse_cf609_when_the_ticket_tree_merge_leaves_a_conflict` (`:1518`). M3: `1 failed` | Fake, but the real effects are the ones asserted: one Escalation with the path in `context`, `CF609`, `Ticket Tree paths could not be settled`, and no `push`/`commit_all` call. `commit_all` is the only `done` writer (`_done_on`, `sync_staging_handler.py:487`) | Closed |
| R1-4 | `test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts` (product) and the R1-3 test (leftover). M4a `1 failed`; M4b `1 failed` | Real message text on both branches. The mixed case is not pinned: M4c stays green (G2) | Incomplete for the mixed case |
| R1-5 | `test_should_keep_setup_notes_uncommitted_when_the_dev_skill_is_read[... --text]` (`test_dev_skill_story_handoff.py:64`). M5: `1 failed` | Text of the shipped skill, read from `skills/factory-dev/SKILL.md` | Closed |
| R1-6 | `test_should_name_the_in_review_flip_when_the_dev_reads_the_setup_rule` (`:75`). M6: `1 failed`, and the 5 param cases stay green | Text of the shipped skill. The new test is the only one that dies, so it is not redundant | Closed |
| R1-7 | `test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict` (`test_git_cli_api.py:381`). M7: `1 failed` at `assert run_git("log", "-1", ...) == "Merge main into staging"` | Real repo: the merge commit exists, `left == []`, `main.txt` arrives, `status --porcelain` empty | Closed |
| R1-8 | `test_should_not_delete_the_path_when_checkout_ours_fails` (`:350`). M8: `1 failed` (DID NOT RAISE); `test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging` still passes under the old code, as it did in round 1 | Mock, and the asserted effect is "no `rm` argv" plus the `CF999` message. The `_has_ours` stage-2 parse itself is proved by the real delete/modify test: `== "3"` instead of `== "2"` makes that test raise | Closed |
| R1-9 | Docs only. Spec records `7195 passed` at `bfcf249b`; `a4710e9c` adds only docs, and +13 tests matches the 13 added cases (7 params + 6 tests) | n/a | Closed |

## Findings

### G1 (low): `merge_keeping_ours` still never returns a non-empty `left` in any test

- **Changed surface:** `runtime/celestia/shared/api/impl/git_cli_api.py:168-171`:

  ```python
  left = self._unmerged(worktree)
  if left:
      self._call(worktree, ["merge", "--abort"])
      return left
  ```

- **Untested branch:** `if left:` is true. Every real-repo call resolves every named path, so `left == []`
  at `test_git_cli_api.py:285,301,330,396`. The handler test that proves the guard (`:1518`) uses `FakeGit`,
  so it does not reach this branch.
- **Existing test evidence:** `test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict`
  asserts `left == []` only; `test_should_not_delete_the_path_when_checkout_ours_fails` asserts a raise
  before the return. Mutant F2 (`left = []`) leaves `129 passed` across `test_git_cli_api.py` and
  `test_sync_staging_handler.py`.
- **Missing verification:** one real-repo case with a conflict on a path that is not in `paths`:
  `left == ["docs/guide.md"]`, `status --porcelain` empty after the abort.
- **Demonstration:** with `left = []` the handler would `git commit` an unmerged index and fail `CF999`
  instead of the `CF609` refusal with the Escalation. The failure is visible, not silent, which is why this
  stays low.
- **Origin:** this is round-1 `review-9-26-gap-r1.md` F2 (low). `triage-9-26-r1.md` has no row for it and no
  "not fixed" reason, and round 2 did not add the test. The triage dropped it by omission.
- **Disposition:** `patch` — add
  `test_should_return_the_left_conflict_when_a_named_path_is_not_the_conflicted_path` to
  `test_git_cli_api.py`, as round 1 proposed.

### G2 (low): the mixed-conflict refusal does not pin the product text

- **Changed surface:** `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:219`:

  ```python
  self._refuse_conflicts(head, staging_sha, conflicts, product=True)
  ```

  This one call serves a pure product conflict and a mixed product+Ticket-Tree conflict.
- **Untested branch:** the `product=True` assignment when `ticket` is non-empty (mixed). The pure-product
  test pins the text; the mixed test at `test_sync_staging_handler.py:172` asserts only the code, one
  Escalation, and that `merge_keeping_ours` is not called.
- **Existing test evidence:** mutant M4c (`product=not ticket`) makes the mixed conflict answer
  `Ticket Tree paths could not be settled (…spec-4-2…md, README.md)` while the suite stays `83 passed`.
- **Missing verification:** `"a product file conflicts"` in the mixed test's `raised.value.message`.
  R1-4 says a product conflict uses the spec text; a mixed conflict holds a product path.
- **Demonstration:** the operator of a mixed conflict is told the Ticket Tree could not be settled, and is
  not told a product file conflicts, so the hand-merge instruction loses its cause.
- **Disposition:** `patch` — one assertion in
  `test_should_open_one_escalation_when_ticket_tree_and_product_files_both_conflict`.

## Checks that came back clean

- No test in the four files is skipped or `xfail`ed; all run in gate 3.
- Both text tests read the shipped files (`bmad-custom/bmad-build-auto.toml`,
  `skills/factory-dev/SKILL.md`), not a fixture copy.
- The non-ASCII tests use a real repo and the real path `café-setup.md`; the C-quoted form appears only
  after M1, so the tests fail-first on the real defect.
- The R1-1 regression note holds: `changed_paths` (`git_cli_api.py:265-267`) already reads
  `--name-status -M -z`; `ls_tree` reads committed names; no other conflict path is read with a plain
  `--name-only`.
- Both message branches of `merge_keeping_ours` (`paths` empty at `:172`, non-empty at `:173-174`) are
  asserted: `test_git_cli_api.py:398` and `:291` (via `PR_159_SPEC in log`).

## What I verified, and what I did not

- Verified: the 4 touched test files at `a4710e9c` (`190 passed`); 14 mutants. Twelve kill a named test;
  M4c and F2 stay green, which is G2 and G1. Every restore matches `a4710e9c` by sha256.
- Not verified: the full 7195-case gate. It is the verifier's run, not mine, and no product code changed
  during this review.
