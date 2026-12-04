# Verify report r2 — Story 9.4: A setup Story reaches `main`

Verifier `verifier-9-4`, round 2, independent of the builder. Object: branch
`feat/9-4-setup-story-reaches-main`, head `470d9b84`, base `main` at `48d90174`. The round-1 fix is
`470d9b84`; the branch holds two commits, both Conventional, no `Co-Authored-By` trailer.

No product code, record, test or design file was edited. The mutation export was a detached worktree at
`470d9b84`, clean after every mutation; the one throwaway test variant was deleted. No merge, push, court
or VM call was made.

While this report was written the live branch head advanced to `5931c604` ("docs(design): give the Wiki
publish its own gate worktree"). That commit touches four design and change-proposal files only, none of
them runtime, a test, `epics.md` or a Story record. The export stays at the reviewed head `470d9b84`.

**Verdict: FAIL — U3 is not verified.** The U3 code is correct, but its test passes with the fix removed;
the whole 264-test `test_execute_request_usecase.py` module also passes with U3 reverted. Every other row
U1–U9 is fixed and has a mutation that reds it. Four gates green at **6230**. AC1–AC5 hold on behaviour.
One low record defect: the Story record's gate table still says 6216.

## 1. Four gates

Run from the export at `470d9b84`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1137 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6230 passed**, 0 failed, 490.94 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

The count matches the fix section `report-build-9-4.md:82` ("6230 passed"). It does not match the Story
record `spec-9-4-a-setup-story-reaches-main.md:121`, which still says 6216; see F2.

## 2. Triage rows U1–U9

One mutation at a time in the export; the file was restored with `git checkout -- <path>` after each run.
The named test ids are the ones the fix report pairs with each row.

| Row | Fix found | Mutation | Result |
| --- | --- | --- | --- |
| U1 | `sync_staging_handler.py:259` reads the whole `main` history (`commit_subjects(gate, None, head)`), not the watch cursor; `:211` still writes `done` before the one push | base `head` instead of `None` (an empty range) | RED — `test_should_write_the_setup_done_on_the_retry_after_a_refused_sync` |
| U2 | `protected_path.py:178-181` denies the Story's own spec on a `setup/` branch; `story_pr_offenders` inherits it | drop `and not branch.casefold().startswith(SETUP)` | RED — `test_should_deny_the_storys_own_spec_when_the_branch_is_a_setup_branch` and `test_should_refuse_the_storys_own_spec_when_a_setup_pr_carries_it` |
| U3 | `execute_request_usecase.py:464` passes the PR's base; `:651-668` picks `main` for a setup PR, `staging` otherwise | force `base_name = STAGING_BRANCH` | **GREEN** — `test_should_grade_a_setup_pr_against_main_when_staging_has_diverged` passes; the whole 264-test module passes (F1) |
| U4 | `sync_staging_handler.py:284-288` writes the spec line even when the sprint file has no line for the Story | restore an early `return` when the sprint line is absent | RED — `test_should_write_a_quick_flow_setup_storys_spec_done_when_sprint_holds_no_line` |
| U5 | `dispatch_story_usecase.py:157-175` refuses a second Setup Story with one slug (`CF610`, names both) | skip the `_check_setup_slug` call | RED — `test_should_refuse_a_second_setup_story_when_two_titles_share_one_slug` |
| U6 | `dispatch_story_usecase.py:108-112` reuses any `setup/` branch in the Story's own folder | restore `branch == setup_branch(slug)` | RED — `test_should_reuse_the_setup_worktree_when_the_title_changed_after_claim` |
| U7 | `sync_staging_handler.py:305` refuses a commit that changes any path outside the spec and `sprint-status.yaml` | drop the `set(changed) - {...}` term | RED — `test_should_refuse_a_done_commit_that_touches_a_third_file` |
| U8a | `dispatch_story_usecase.py:234` still branches a `fix` Story from its claim SHA on `story/<id>-<slug>` | include `"fix"` in `_create`'s setup branch | RED — `test_should_add_the_story_worktree_from_the_claim_sha_when_a_fix_story_is_claimed` |
| U8b | `sync_staging_handler.py:231` keys the Escalation on both heads | one constant `request_id` | RED — `test_should_use_a_distinct_escalation_id_when_another_main_head_is_refused` |
| U9a | `story_worktree.py:55` accepts only the exact recorded `setup/` branch; `read_build_result_usecase.py:325,343-361` reads the record | accept any `setup/` branch | RED — `test_should_accept_only_the_recorded_setup_branch_when_a_setup_branch_is_asked_about` and `test_should_write_no_result_when_a_setup_branch_is_not_the_recorded_one` |
| U9b | `sync_staging_handler.py:251-261` guards the plan and history reads; the merge still pushes | catch only `ValueError` | RED — `test_should_merge_without_a_done_when_the_main_history_does_not_read` |

Eleven mutation runs, ten red. U3 is the only survivor.

U8a note: a first attempt mutated only the `setup` flag in `execute` (`dispatch_story_usecase.py:104`)
and stayed green, because `_create` recomputes the flag at `:234`. The meaningful mutation is the `_create`
one above, and it reds the test. The surviving `execute`-flag mutation changes only the duplicate-slug
check and the reuse test, so it is not a gap in the fix-kind test.

## 3. Finding F1 — the U3 test does not discriminate (verification gap)

The shipped test (`test_execute_request_usecase.py:5817-5834`) diverges `staging`:

```python
world = _world(tmp_path)
push_change(world.origin, "staging", SPRINT, "development_status: {}\n", tmp_path / "sprint")
head = _story_head(world, tmp_path, start="main")
```

`staging` moves ahead of `main`; the setup branch starts at `main`. With either base, the merge base is the
common ancestor before both changes, so the diff holds only the setup commit. The test cannot tell `main`
from `staging`.

Evidence:

- Mutation `base_name = STAGING_BRANCH` at `execute_request_usecase.py:657`: the named test passes.
- The same mutation with the whole `test_execute_request_usecase.py` module: **264 passed**.
- A corrected variant, with `main` advanced by the `SPRINT` commit before the setup branch is cut, reds
  under the same mutation. Its changed-path diff then holds the main commit when the base is `staging`,
  so `story_pr_offenders` returns the Ticket Tree file and the grade is Bronze instead of Gold.

Fix the test, not the code: advance `main` (not `staging`) with a Ticket Tree file before `_story_head(...,
start="main")`, then keep the Gold assertion. The current test would pass if U3 regressed.

## 4. Re-check of the five ACs

| AC | Where (head `470d9b84`) | Verdict |
| --- | --- | --- |
| 1 | dispatch `:100-125` names `setup/<slug>`, `_create` `:233-245` starts at `origin/main`, `:356-358` records `kind: setup`; claim `set_run_state_usecase.py:457-460` records `origin/main` | PASS |
| 2 | `protected_path.py:176-181,206-211` allows the two Setup globs and refuses every Ticket Tree file, own spec included; `github_writes.py:139-153` accepts only the recorded setup branch; `open_pr_usecase.py:77-80`; `PR_BASES["setup"] == "main"` at `github_writes.py:40` | PASS |
| 3 | `_write_setup_done` `:247-268` reads whole `main` history and the merged Plan; `_done_on` `:270-310` writes spec + sprint or spec alone, refuses a third path, commits before the one push (`:211-213`); grade base `main` `:651-668`; offenders `:478-484` | PASS |
| 4 | `_ask_to_merge` `:216-241` names the conflicts, `decision` kind, id keyed on both heads; retry `execute_request_usecase.py:321-322,408-419`, `SYNC_STAGING` in `BUILT_ACTIONS` `:161` | PASS |
| 5 | feature path unchanged at `:108-112,234-236`; the new `fix` test passes; full suite green | PASS |

One-push rule still holds: `_write_setup_done` runs before the single push (`:211-213`); the U1 test asserts
`git.pushes == ["staging"]` (`test_sync_staging_handler.py:1517`). The `PUSH_REJECTED` path alone retries
with a second push, unchanged.

## 5. UAT, record and counts

- UAT label `TC-9.4-01`, unchanged: `tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`, row in
  `tests/uat/test-plan.md:631`. Status **NOT RUN**; it needs `factory-lab`, a real Dev turn and the User's
  squash merge. No UAT file changed in the fix commit.
- `report-build-9-4.md:82` carries the new gate count, 6230. The Story record's own table at
  `spec-9-4-...md:121` still says 6216 (F2).
- The record's `## AC to test` table still lists only the pre-fix tests; the nine new tests are named in
  the fix section of the build report, not in the record (F2a, low).

## 6. Findings

- **F1 (blocks verification, not behaviour).** U3's test passes with the fix removed, and so does its whole
  module. The U3 code is correct; the test must advance `main` with a Ticket Tree file before cutting the
  setup branch. See section 3.
- **F2 (low, record).** `spec-9-4-...md:121` says 6216 passed; the head yields 6230. The fix section of the
  build report is correct. The record's AC-to-test table also omits the nine new tests (F2a).
- **F3 (low, Duplicated Code).** `read_build_result_usecase.py:343-361` repeats
  `own_branch.py:48-66` almost line for line, both reading `worktrees.json` for a `kind: setup` record. One
  shared rule would keep the two readers from drifting.
- **F4 (low, contract wording).** `error-codes.md:57` describes `CF610`'s plan rules without the new
  duplicate-setup-slug case (`dispatch_story_usecase.py:167-173`). The record defers the duplicate-slug
  refusal as builder-accepted (`spec-9-4-...md:11-12`), but the error-code description is the contract the
  refusal leans on. The Architect owns that line.
- No Speculative Generality or Dead Code found in the fix. The whole-history read is accepted and disclosed
  (`spec-9-4-...md:13`); it adds one `git log` per clean sync.

**Safe to merge?** Not yet: fix U3's test so the regression is caught, then the Story is clean. No product
behaviour change is needed.
