# Report — builder 9.15, fix round 3

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`. Source: r3 reports
(`review-blind-hunter-r3-s9-15.md`, `review-edge-cases-r3-s9-15.md`,
`review-verification-gap-r3-s9-15.md`). Base `c7da63bd`. Branch `feat/epic-9-reliability`.

## Items fixed

| Item | Fix |
| --- | --- |
| 1 — PR proof on the live checkout | `_claimed_head`'s branch is carried through `_read` → `_await_pr` → `_pr_at_head`, which proves that branch; the live checkout is used only for a `building` read (whose head comes from it) and to refuse a detached checkout. `_setup_worktree` reads the recorded `kind`, so a setup worktree on a side branch still reads its worktree spec. Test: `test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch` (`in-review`, `find_pr` asked for `story/4-5-build`). |
| 2 — missing `worktrees.json` entry | `_own_branch` warns once per (Story, worktree) and falls back to the live checkout, so the claimed read continues instead of stalling in silence. Test: `test_should_warn_and_read_the_live_branch_when_the_worktrees_record_has_no_entry`. |
| 3 — R2-15-3 false pass | The test now runs a third tick after the PR vanishes; the settle is the only barrier. Mutant red. |
| 4 — `_settled_pr` marker clause unpinned | `test_should_settle_on_the_marker_of_the_runs_pr_when_find_pr_answers_none`: `pr=PULL`, `find_pr` None, `read_pr` OPEN, marker posted; two ticks, one `find_pr`. |
| 5 — docs and tests | Spec `:183` now says the keys carry the claim record id; the skipped-push line says "this push is not read"; `validation_passed`'s docstring states the partial-validation limit; `recorded_worktree_branch` has table tests in `test_story_worktree.py` (matching path, setup branch, empty, non-string, absent field, other path, no document). |
| 6 — `modules.md:182` | Left untouched under the approved-G1–G4 boundary. Recorded as a correct-course detail: the announce row omits the `idle` Validator, the open/non-draft PR and the `main` base the code enforces. |

## Gates, in AGENTS 9 order

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1181 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7131 passed`, `rc=0` |
| `node --test "installer/**/test_*.mjs"` | `tests 37, pass 37, fail 0` |

## Mutants, in an exported copy (`/tmp/cf-mut-9-15-r3`, removed after)

1. **Item 1** — `_pr_at_head` uses only the live checkout again. Red:
   `test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch` (no result; the proof
   fetched the side branch).
2. **Item 3** — delete the `_seen_open` settle. Red:
   `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open` (`find_pr` 3 calls vs 2 on the
   third tick).

## Recorded limits

- A closed Setup PR with no `pr` on the run and no open sighting in the process is polled once per tick
  until a record names the PR (class docstring).
- A Dev entry with no `story_id` holds its claimed run until the session ends; one warning names it.
- A partial validation reads as passed; the rule docstring now states it.
- An absent `worktrees.json` entry warns and falls back to the live checkout, which is the one path where
  a side branch can be taken as the Story's branch.

## Verification status

Built; UAT `TC-9.15-01` remains NOT RUN (leader's run). No file under `designs/`, the UAT case or the
fixture was touched. Other Stories' uncommitted work was left as found and not staged.
