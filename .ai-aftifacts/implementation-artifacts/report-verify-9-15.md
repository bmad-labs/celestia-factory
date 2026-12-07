# Report — verifier 9.15

Story: `spec-9-15-every-handoff-has-an-owner-the-runner-checks.md`. Plan: `plan-9-15.md`.
Fix report: `report-builder-9-15-fix3.md`.

Code under test: `40e7e65a` (`fix(9-15): close the round 3 review findings`). The 9.17 fix is committed
between the 9.15 rounds (`af45f4e0`), so the round-3 fix-only diff is `af45f4e0..40e7e65a`. Earlier 9.15
heads: build `0c336f02`, round 1 `7edbe47f`, round 2 `c7da63bd`. Base before the Story: `e493a073`.
Branch: `feat/epic-9-reliability`.

All checks ran on a pristine archive of `40e7e65a` (`git archive` to `/tmp/verify-9-15-r3`), because the
live tree held other Stories' work. The archive was removed after the run.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1181 files already formatted`, `rc=0` |
| `ruff check` | `All checks passed!`, `rc=0` |
| `pytest` | `7131 passed in 434.80s`, `rc=0` |
| `node --test "installer/**/test_*.mjs"` | `tests 37, pass 37, fail 0` |

The counts match the fix report (`1181` files, `7131` tests, `37` installer tests). The targeted R3 set ran
separately: `53 passed in 22.61s`.

## Round-3 items

| Item | What the code does now | Test evidence |
| --- | --- | --- |
| 1 recorded-branch PR proof | `_pass` carries the claimed read's recorded branch through `_read` → `_await_pr` → `_pr_at_head`, which proves that branch. The live checkout is used only for a `building` read and to refuse a detached checkout. `_setup_worktree` reads the recorded `kind`. | `test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch` (`in-review`, `find_pr` asked for `story/4-5-build`) |
| 2 missing-entry fallback | `_own_branch` warns once per (Story, worktree) and falls back to the live checkout, so the claimed read continues instead of stalling in silence. | `test_should_warn_and_read_the_live_branch_when_the_worktrees_record_has_no_entry` |
| 3 third-tick settle test | The R2-15-3 test runs a third tick after the PR vanishes; the `_seen_open` settle is the only barrier. | `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open` (`find_pr_calls == 2`) |
| 4 `_settled_pr` marker test | The marker clause is pinned on its own: `pr=PULL`, `find_pr` None, `read_pr` OPEN, marker posted. | `test_should_settle_on_the_marker_of_the_runs_pr_when_find_pr_answers_none` (`find_pr_calls == 1`) |
| 5 docs and rule tests | Spec `:183` states the claim-record-id keys; the skipped-push line says "this push is not read"; `validation_passed`'s module docstring states the partial-validation limit; `recorded_worktree_branch` has table tests. | `test_should_answer_the_recorded_branch_when_the_worktrees_entry_names_one` (matching path, setup, empty, non-string, absent field, other path); `test_should_answer_no_branch_when_the_worktrees_record_is_not_a_document` |
| 6 `modules.md:182` | Left untouched under the approved-G1–G4 boundary. The announce row still omits the `idle` Validator, the open/non-draft PR, and the `main` base the code enforces. Recorded as a correct-course detail. | Design note only; no design edit |

## Mutants

Mutants ran in a second export of `40e7e65a`. Each named test failed; the copy was removed.

| Mutant | Red test |
| --- | --- |
| `_pr_at_head` uses only the live checkout (recorded branch dropped) | `test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch` (no result written) |
| `_seen_open` settle deleted | `test_should_stop_polling_when_the_pr_is_gone_after_it_was_seen_open` (`find_pr` 3 calls vs 2) |

## Design and records

- **The round-3 fix adds no design edit.** `git diff --name-only af45f4e0 40e7e65a` lists no file under
  `designs/` or `tests/uat/`. The four approved corrections (G1–G4 / C1–C4) remain exactly as built in
  `0c336f02`.
- **Recorded design detail.** `modules.md:182` still describes the announce as "every result at its PR head
  passed" and omits `idle`, open, non-draft, and `main`. This needs a correct-course edit; no design edit
  was made under the approved-G1–G4 boundary.
- `check_gh.py`: `commands 34, subcommands 18, problems 0`, exit 0.
- `check_states.py`: `Story run state: table 25 edges, diagram 25 edges`; Help Request `4/4`; Escalation
  `5/5`.
- **No new record kind.** The fix reuses `run.state-changed`, `run.build-result`, and the existing
  `cost.reading` command; no file under `02-factory-records` or `03-ingress-api` changed, and no schema
  field or migration was added.

## Recorded limits

- A closed Setup PR with no `pr` on the run and no open sighting in the process is polled once per tick
  until a record names the PR.
- A Dev entry with no `story_id` holds its claimed run until the session ends; one warning names it.
- A partial validation reads as passed; the rule docstring states it.
- An absent `worktrees.json` entry warns and falls back to the live checkout, which is the one path where a
  side branch can be taken as the Story's branch.

These are stated in the spec, the fix report, and the rule/class docstrings; none is a defect against the
ACs.

## UAT readiness

`tests/uat/testcases/TC-9.15-01-every-handoff-has-an-owner.md` is unchanged by the fix and stays **NOT RUN**
in the case and at `tests/uat/test-plan.md:643`. Its fixture and readiness are stated:

- `factory-lab` court, Factory source at `$PROJECT_ROOT`, scratch product at `$PRODUCT_ROOT`, Factory home at
  `$FACTORY_HOME`.
- A `.factory-runtime` deployed from a commit that holds Story 9.15.
- A court reset per `tests/uat/run/2026-12-06-03/summary.md` "Start state": no state branch, no Lab,
  `registry/runtime.json` kept.
- An approved `staging` plan with one `kind: setup` Story and at least two feature Stories, and Lab 1 open.
- Scenario 1: a Story the Review Lead sent back, then a Dev push that skips the `building` move.
- Scenario 2: the setup Story's PR to `main`, every result passing, and the App Validator `idle`.

The final journey covers `TC-9.15-01` (`current-situation-epic-9-reliability.md:8`; RETRO-9-05). No separate
run is owed, and this report records no UAT PASS.

## Verdict

**PASS.** Four gates green on a pristine archive of `40e7e65a` (`7131` pytest, `37` installer, format clean,
lint clean), the targeted R3 set is green (`53 passed`), every round-3 item has a test or a recorded limit,
the two requested mutants are red, the fix adds no design edit beyond G1–G4, `check_gh.py` reports 34
commands with 0 problems, `check_states.py` keeps 25/4/5, no new record kind exists, and the final journey
covers `TC-9.15-01`. The archives are removed.
