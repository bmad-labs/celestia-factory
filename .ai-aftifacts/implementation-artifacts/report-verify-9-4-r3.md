# Verify report r3 — Story 9.4: A setup Story reaches `main`

Verifier `verifier-9-4`, round 3, independent of the builder. Object: branch
`feat/9-4-setup-story-reaches-main`, head `4cfa0bbd`, base `main` at `48d90174`. The round-2 fix is
`4cfa0bbd`; clause 22 is `38c69b69`. The branch holds four commits, all Conventional, no
`Co-Authored-By` trailer.

No product code, record, test or design file was edited. The mutation export was a detached worktree at
`4cfa0bbd`, clean after every mutation. No merge, push, court or VM call was made. The main worktree was
on `main` while this run happened; the reviewed branch is `feat/9-4-setup-story-reaches-main`.

**Verdict: FAIL — X2a is not verified.** The code handles the space-separated squash subject, but the
test named for it passes with that handling removed, and so does the whole 70-test handler module; the
branch-content proof masks it. X1, X2b, X2c, X3–X8 are fixed and each has a mutation that reds its test.
Four gates green at **6241** / **1138**. Two record/contract gaps: clause 22's `error-codes.md` edit is
not in the tree, and the Story record still carries the round-1 counts.

## 1. Four gates

Run from the export at `4cfa0bbd`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1138 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6241 passed**, 0 failed, 385.98 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

The counts match the fix section `report-build-9-4.md:103` ("6241 passed", "1138 files formatted") and the
expected 6241/1138. They do not match the Story record's own gate table (`spec-9-4-...md:121,123`), which
still says 1137/6216; see F3.

## 2. Rows X1–X8

One mutation at a time in the export; the file was restored with `git checkout -- <path>` after each run.
Test ids are the ones `report-build-9-4.md` pairs with each row.

| Row | Fix found | Mutation | Result |
| --- | --- | --- | --- |
| X1 | `github_writes.py:153-155`: a worktree whose record says `kind: setup` owns only the recorded `setup/<slug>`; a `story/<id>-` push is refused | restore the story-first branch | RED — `test_should_refuse_a_story_branch_when_a_setup_worktree_is_recorded` and `test_should_refuse_cf206_when_a_setup_worktree_pushes_a_story_branch` (2 failed) |
| X2a | `setup_worktree.py:60-66`: `mentions_story` accepts `<id>:` and `<id> ` | accept only `<id>:` | **GREEN** — `test_should_write_the_setup_done_when_the_squash_subject_has_no_colon` passes; the whole handler module passes (F1) |
| X2b | `sync_staging_handler.py:276-280`: the recorded branch's changed content in `main` is the second proof | disable `_branch_content_merged` | RED — `test_should_write_the_setup_done_when_the_plan_title_changed_after_the_pr` |
| X2c | `sync_staging_handler.py:266`: subjects come from `staging_sha..head`, not the whole history | read the whole history | RED — `test_should_write_no_done_when_an_old_subject_names_the_story_but_its_pr_never_merged` |
| X3 | `dispatch_story_usecase.py:161-175`: the duplicate guard reads recorded branches by Story id | make `_check_setup_branch` return | RED — `test_should_refuse_a_second_setup_story_when_a_recorded_branch_already_names_the_slug` |
| X4 | `setup_worktree.py:20-29`: one guarded read; `OSError`/`ValueError` answer None and log once | catch only `OSError` | RED — dispatch, build-result and sync malformed-record tests (3 failed) |
| X5 | `read_build_result_usecase.py:337-342`: a setup branch with no record answers unknown, so the read waits | answer `False` instead of `None` | RED — `test_should_wait_when_a_setup_worktrees_record_is_missing` |
| X6 | `runner_app.py:747`: `ReadBuildResultUseCase(..., snapshots=snapshots)` | drop the keyword | RED — `test_should_inject_the_snapshot_store_into_the_build_result_read` |
| X7 | `execute_request_usecase.py:464,651-668`: the learned PR base selects `main` for a setup PR | force `base_name = STAGING_BRANCH` | RED — `test_should_grade_a_setup_pr_against_main_when_main_is_ahead_of_staging` |
| X8 | retry runs the canonical `request sync-staging` action (`BUILT_ACTIONS`); one `setup_worktree` helper replaces the duplicate reader | remove `SYNC_STAGING` from `BUILT_ACTIONS` | RED — `test_should_write_the_setup_done_when_the_delivery_manager_requests_sync_staging` |

Eleven mutation runs, ten red. X2a is the only survivor. The X8 helper and counts are checked by X4/X5
(the shared helper) and by the gate counts above.

## 3. Finding F1 — the X2a test does not isolate the space separator

`test_should_write_the_setup_done_when_the_squash_subject_has_no_colon`
(`test_sync_staging_handler.py:1660-1678`) uses `subject="4-2 Set the stack commands (#7)"` but also
supplies the recorded branch:

```python
snapshots=FakeSnapshots(
    {"github-watch.json": {"main_sha": first}, "worktrees.json": _setup_record()}
),
```

With `mentions_story` limited to `<id>:`, the subject misses, then `_branch_content_merged("setup/stack")`
finds `main` holds the branch's `config/stack.toml`, and the `done` is written anyway. Evidence:

- Mutation `mentions_story` colon-only: the named test passes.
- Same mutation, whole `test_sync_staging_handler.py`: **70 passed**.

Fix the test, not the code: remove the `worktrees.json` entry (or point it at a branch absent from
origin) so the subject is the only proof, then keep the `done` assertion. The current test would pass if
the space form regressed. This is the same class as round 2's U3, smaller in reach.

## 4. Finding F2 — clause 22's file edit is not in the tree

`38c69b69` ("docs(design): name the duplicate setup slug in CF610") changes only
`.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-12-04-epic-9-contracts.*`. It does not
change the file clause 22 names. At `4cfa0bbd`, `designs/01-project-structure/error-codes.md:57` still
reads:

```text
... a Story whose id or unit does not match its flow, an ambiguous spec file, or a schema violation; the message names the Story id, the cycle, or the JSON path; ...
```

It does not hold the clause's NEW text ("a setup slug another Story holds … the slug"). The change
proposal's §5 says the clauses are "already applied by this proposal's writer". The code message
(`dispatch_story_usecase.py:168-174`) does name both Story ids and the `setup/<slug>` branch, so the
refusal behaves as clause 22 intends; the design document is the gap. The leader owns this edit.

## 5. Re-check of the five ACs

| AC | Where (head `4cfa0bbd`) | Verdict |
| --- | --- | --- |
| 1 | dispatch `:100-125`, `_create` `:262-271` starts at `origin/main`, `:405` records `kind: setup`; claim `set_run_state_usecase.py:457-460` | PASS |
| 2 | `protected_path.py:176-181,206-211`; `own_branch` `:153-155` refuses a story branch from a setup worktree; `open_pr_usecase.py:77-80`; `PR_BASES["setup"] == "main"` | PASS |
| 3 | `_write_setup_done` `:252-279` (canonical subject in this sync's range, else recorded-branch content); `_done_on` `:310-345` (spec + sprint or spec alone, third path refused); grade base `:651-668`; hook/offenders refuse Ticket Tree files | PASS on behaviour; the no-colon proof is untested (F1) |
| 4 | `_ask_to_merge` `:216-241`; retry `execute_request_usecase.py:321-322,408-419`; the X8 test drives the canonical action | PASS |
| 5 | feature/fix path unchanged; the `fix` test and the full suite pass | PASS |

One-push rule: the `done` commit is made before the single push (`:213-215`); the U1/retry test asserts
`git.pushes == ["staging"]`. The `PUSH_REJECTED` path alone makes a second push, unchanged.

## 6. UAT, records and notes

- UAT `TC-9.4-01` (`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`, row
  `tests/uat/test-plan.md:631`) is **NOT RUN**, unchanged in this round. It needs `factory-lab`, a real
  Dev turn and the User's squash merge.
- F3 (low, record): `spec-9-4-...md:121,123` still carries the round-1 counts 1137/6216. The build
  report's fix-round-2 section is correct at 1138/6241. The record's `## AC to test` table also still
  lists only the pre-fix tests.
- F4 (low, risk to decide): the retry proof `_branch_content_merged` needs the origin `setup/<slug>`
  branch to exist. If the User deletes the branch after the squash merge, a refused-sync hand-merge
  retry has no subject in `staging_sha..head` and no branch to compare, so no `done` is written. No
  design line and no test cover branch deletion; the UAT keeps the branch until its cleanup. The
  behaviour holds on the case's own path.
- The shared `setup_worktree` helper removes the round-2 Duplicated Code finding. No new Dead Code or
  Speculative Generality in the diff.

**Safe to merge?** Not until the X2a test is strengthened; the code needs no change. Clause 22's
`error-codes.md` line is a separate doc edit the leader owns, and F3 is a record count update.
