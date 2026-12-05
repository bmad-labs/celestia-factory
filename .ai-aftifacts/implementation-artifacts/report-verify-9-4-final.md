# Verify report final — Story 9.4: A setup Story reaches `main`

Verifier `verifier-9-4`, final round, independent of the builder. Object: branch
`feat/9-4-setup-story-reaches-main`, head `3b5043a9`, base `main` at `c1b09141`; the main merge is
`de5987f1`. The final fix is `3b5043a9`; clause 22 landed on `main` as `c1b09141`.

No product code, record, test or design file was edited. The mutation export was a detached worktree at
`3b5043a9`, clean after every mutation; the one throwaway test variant was deleted. No merge, push, court
or VM call was made.

**Verdict: FAIL — Y1 is not verified.** The code that proves a merge after the branch is deleted is
correct, but its test passes with that code removed: the shipped test's sync still sees the squash subject,
so `pull_for_commit` never decides the outcome. Y2, Y3, Y4 and all five Y5 guards hold, each with a
mutation that reds its test. Four gates green at **6247** / **1138**. AC1–AC5 hold on behaviour. A test
precondition is needed; no product change is.

## 1. Four gates

Run from the export at `3b5043a9`.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1138 files already formatted`; exit 0 |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!`; exit 0 |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6247 passed**, 0 failed, 423.08 s |
| 4 | `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

The counts match the fix section `report-build-9-4.md:107-108` and the Story record
`spec-9-4-a-setup-story-reaches-main.md:121,123` (1138 / 6247). Y4 holds.

## 2. Rows Y1–Y5

One mutation at a time; the file was restored with `git checkout -- <path>` after each run.

| Row | Fix found | Mutation | Result |
| --- | --- | --- | --- |
| Y1 | `sync_staging_handler.py:319-340`: for the claim's `main` SHA to `head`, `GitHubApi.pull_for_commit` finds the PR whose merged `head_branch` is the Story's; the `done` is written | make `_merged_pr` answer False | **GREEN** — `test_should_write_the_setup_done_when_the_merged_branch_was_deleted` passes (F1) |
| Y2 | `setup_worktree.py:74-79`: `mentions_story` accepts `<id>:` and `<id> `; the no-colon test no longer supplies a `worktrees.json` record | accept only `<id>:` | RED — `test_should_write_the_setup_done_when_the_squash_subject_has_no_colon` |
| Y3 | `error_codes.md:57` and `error_codes.py:229-234` both carry "a setup slug another Story holds … the slug" | drop the clause from the code message | RED — `test_should_match_every_row_of_the_design_when_codes_are_listed` |
| Y4 | `report-build-9-4.md:107-108` and `spec-9-4-...md:121,123` carry 1138 / 6247 | — | PASS (gates above) |
| Y5a | `setup_worktree.py:42-47`: `worktree_entries` skips a malformed `worktrees` field | read `document["worktrees"]` without the type guard | RED — `test_should_dispatch_when_the_worktrees_field_is_malformed` |
| Y5b | `dispatch_story_usecase.py:334-360`: a transient first read is re-read, so other entries survive | drop the re-read | RED — `test_should_keep_other_entries_when_the_first_worktrees_read_is_transient` |
| Y5c | `dispatch_story_usecase.py:165-195`: a local or origin branch with no record for this Story is `CF610` | skip the exists check | RED — `test_should_refuse_a_setup_story_when_its_branch_exists_with_no_record` |
| Y5d | `read_build_result_usecase.py:343-346`: an IO fault is unknown, so the read waits | make the transient branch answer False | RED — `test_should_wait_when_a_setup_worktrees_record_read_fails_transiently` |
| Y5e | `read_build_result_usecase.py:345-348`: a readable absent record is not unknown; the wait ends `blocked` | return None when the record is absent | RED — `test_should_write_blocked_when_a_setup_record_never_existed` |

Nine mutation runs, eight red. Y1 is the only survivor.

## 3. Finding F1 — the Y1 test does not reach `pull_for_commit`

`test_should_write_the_setup_done_when_the_merged_branch_was_deleted`
(`test_sync_staging_handler.py:1788-1820`) runs one clean sync. `_setup_origin` puts the plan and spec on
`staging` and the squash merge on `main`, so `staging_sha..head` holds the squash commit and its subject
is `4-2: Set the stack commands (#7)`. The canonical subject path writes the `done`; `_merged_pr` is
never reached. The deletion of `setup/stack` changes nothing on that path.

Evidence:

- Mutation `merged = False` at `sync_staging_handler.py:285-286`: the named test passes.
- The corrected variant below passes at head and reds under that mutation, so the Y1 code itself is
  right; only the shipped test's precondition is wrong.

A deleted branch needs an empty subject range to make `_merged_pr` the only proof. That is the
refused-sync retry: `staging` already holds `main` after the hand merge. Add that step to the test:

```python
hand = tmp_path / "hand"
run_git("clone", "--quiet", str(origin), str(hand))
run_git("checkout", "--quiet", "staging", cwd=hand)
run_git("merge", "--quiet", "--no-edit", "origin/main", cwd=hand)
run_git("push", "--quiet", "origin", "staging", cwd=hand)
run_git("push", "--quiet", "origin", "--delete", "setup/stack", cwd=hand)
```

Measured in the export: with that precondition, the test passes at `3b5043a9` and fails when
`_merged_pr` is forced to False. Keep the `FakeMergedPull` and the `done` assertion.

## 4. Acceptance criteria

| AC | Where (`3b5043a9`) | Verdict |
| --- | --- | --- |
| 1 | dispatch `:105-145`, `_create` `:280-289` starts at `origin/main`, `:428` records `kind: setup`; claim `set_run_state_usecase.py:457-460` | PASS |
| 2 | `protected_path.py:176-181,206-211`; `own_branch` `:150-155` refuses a story branch from a setup worktree; `open_pr_usecase.py:77-80`; `PR_BASES["setup"] == "main"` | PASS |
| 3 | `_write_setup_done` `:258-288` (canonical subject, recorded-branch content, then merged-PR proof); `_done_on` `:342-380` (spec + sprint or spec alone, third path refused); grade base `main` `:651-668`; hook/offenders | PASS on behaviour; the deleted-branch proof is untested (F1) |
| 4 | `_ask_to_merge` `:227-252`; retry `execute_request_usecase.py:321-322,408-419`; the canonical action test passes | PASS |
| 5 | feature/fix path unchanged; the `fix` test and the full suite pass | PASS |

One-push rule: the `done` commit is made before the single push (`:222-224`); the retry test asserts
`git.pushes == ["staging"]`. The `PUSH_REJECTED` path alone makes a second push, unchanged.

## 5. Record, UAT and merge

- The main merge `de5987f1` kept the 9.4 fixes; the only code conflict was the `CF610` message, now the
  design's exact sentence.
- UAT `TC-9.4-01` (`tests/uat/testcases/TC-9.4-01-setup-story-reaches-main.md`, row
  `tests/uat/test-plan.md:631`) is **NOT RUN**, unchanged. It needs `factory-lab`, a real Dev turn and
  the User's squash merge.
- No new smell in this diff. `pull_for_commit` is one GitHub read per commit since the claim; a long
  range costs reads, but the guard is the Story's own claim SHA, not the whole history.

**Safe to merge?** Not yet: add the retry precondition to the Y1 test so the deleted-branch proof is
actually checked. No product code change is needed.

**Closing confirmation at `887924e7` (test-only fix, the Y1 precondition):** four gates green at 1138 / 6247 / 36, the deleted-branch test passes at this head and reds when `_merged_pr` is forced to False, and no other row changed — **F1 closed, Y1 verified, PASS, safe to merge.**
