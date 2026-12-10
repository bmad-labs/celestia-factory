# Review — Verification Gap Finder, Story 9.15, round 1

Diff `e493a073...0c336f02` on `feat/epic-9-reliability`; read at `0c336f02`.
Lens: does every acceptance criterion have a test that can fail?

## Verdict

PASS with findings. Two medium false passes and one low. Both ACs have tests that can fail; no AC rests
on the UAT alone.

## What was checked

- **AC → test map:** every AC 1 and AC 2 test name in `spec-9-15` §"AC to test" exists verbatim, plus the
  five added AC 1 tests and the three added AC 2 tests.
- **First red test, re-run against the pre-fix code** (exported `0c336f02` tree in `/tmp`, the
  `read_build_result_usecase.py` of `e493a073` copied over, removed after):
  `test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a` fails with
  `ValueError: not enough values to unpack (expected 1, got 0)` at
  `test_read_build_result_usecase.py:1307`: no result. The same test is green at `0c336f02`. True.
- **Builder mutants, spot-checked** (own `/tmp` copy, removed):
  - Building-move key without the head → `test_should_write_the_building_move_keyed_on_the_head_when_a_live_dev_pushed_from_claimed`
    red (`'runner:building:4-5'` vs `…:4-5:2fde47a…`). True.
  - `find_comment` early return deleted → the AC 2 once-test and the marker test both red. True.
- **Absence-only tests:** every negative test has a positive twin in the same file
  (`no_live_dev` vs the first test, `newest_push_is_not_after_the_claim` vs the first test,
  `no_second_comment` vs the once-test, `not_setup` / `no_validator` vs the once-test). None is the only
  proof of a behaviour.
- **Announce test:** `test_should_assign_the_user_and_comment_once_when_setup_readme_passed_at_42452415`
  asserts `assigned == [(80, "tannt")]`, exactly one body naming the 12-char sha and
  `key=setup-ready:<story>:<sha>`, the order `["assign", "comment"]`, and no second call on the second
  loop. Both halves of AC 2 are asserted.
- **Claimed read:** the first test asserts `head == 2fde47a…` and `baseline_revision == 9ce1277…`; the
  live Dev comes from `FakeLocks(held={SESSION})` (`test_read_build_result_usecase.py:304`), and the
  no-live-Dev twin reds if the `live` half is dropped. True.
- **`validation_passed`:** five tests; four can fail (verified by reading `holdout_results`:
  `review_packet.py:166-187` keys Scenario and criterion apart, and the no-result test seeds another sha).
  The state condition is the exception — finding 2.
- **UAT:** `TC-9.15-01` is `NOT RUN`. No AC is proven only by the UAT: both have unit proofs. The UAT adds
  what no unit test observes — a real live Dev (tmux + lock), the real `gh pr edit --add-assignee` landing
  an assignee, and the real comment on the PR.

## Findings

### 1. [medium] The announce's PR lookup is not observed: neither the branch nor the validated-sha match is asserted

- **Changed surface:** `announce_setup_ready_usecase.py:105` `pull = self._github.find_pr(branch)`, with
  `branch` taken from `_push_at` (`:130-141`), which keeps only a `branch.pushed` whose
  `record.fields["sha"] == sha` (`:136`).
- **Impacted site:** the AC 2 loop at `announce_setup_ready_usecase.py:105`; the contract is AC 2,
  "assigns **its** Setup PR" (`epics.md:2562-2564`), and the spec's amended lookup at `spec-9-15:117`.
- **Existing test evidence:** `FakeSetupGitHub.find_pr` (`test_announce_setup_ready_usecase.py:61-62`)
  returns `PULL` for any argument and records nothing. No test seeds a `branch.pushed` of the same Story
  at another sha. Verified in `/tmp`: `find_pr(run.story_id)` instead of `find_pr(branch)` keeps all six
  tests green; deleting the `sha` match at `:136` also keeps all six green.
- **Missing verification:** the branch handed to `find_pr` equals the `branch` of the `branch.pushed`
  record at `validated_sha`; a push of the Story at another sha does not name the branch.
- **Demonstration:** pass the Story id, a hard-coded branch, or the newest push at any sha. Every test
  passes. In production `find_pr` then answers `None` on every tick, so AC 2 never fires and the User is
  never told the Setup PR is ready — the exact R8 shape this Story closes.
- **Consequence:** the single line that finds the PR can regress to a dead lookup and the suite stays
  green.
- **Disposition:** `patch`. Make `FakeSetupGitHub.find_pr` record the branch and assert it is
  `setup/add-readme`; add one test whose `pushes` hold a newer push at another sha on another branch and
  assert no assign and no comment.

### 2. [medium] The `validation_passed` state condition has no test that can fail

- **Changed surface:** `validation_passed.py:28` `if run.state is not RunState.VALIDATING or sha is None:`
  — condition 1 of the spec's three-part test (`spec-9-15:69`).
- **Impacted site:** the rule as called by `announce_setup_ready_usecase.py:92`.
- **Existing test evidence:** all five tests build `_run()` with the default `RunState.VALIDATING`
  (`test_validation_passed.py:19-22`). `test_should_not_pass_when_no_result_names_the_validated_sha`
  passes because the result set is empty, whatever the state. Verified in `/tmp`: replacing the line with
  `if sha is None:` keeps all five rule tests and all six announce tests green.
- **Missing verification:** a `claimed`, `parked` or `reviewing` run whose `validated_sha` is set and
  whose holdouts at that sha all pass returns `False`.
- **Demonstration:** drop the state term. The suite passes; a parked or re-dispatched setup run with a
  stale `validated_sha` (it is kept across a non-validating move, `run.py:95-98`) passes the rule and the
  announce runs for it. The `read_pr` OPEN-at-sha guard catches a moved head, so the shipped sentence is
  usually still true, but condition 1 of the agreed test is unpinned.
- **Consequence:** the "validation ended" test loses its first clause undetected; the rule drifts back to
  "all results at the last validated sha pass", which is true after the first pass
  (`spec-9-15:65-67`).
- **Disposition:** `patch`. Add `test_should_not_pass_when_the_run_is_not_validating` with
  `_run(state=RunState.PARKED)`, one passing result at the sha, and an idle validator.

### 3. [low] The AC 2 comment body's "ready to merge" clause is never asserted

- **Changed surface:** `announce_setup_ready_usecase.py:124-127`, the body
  `Validated at {sha[:12]} by the App Validator. Ready for you to merge into main.` plus the marker.
- **Impacted site:** AC 2's "ready for the User to merge" (`epics.md:2563-2564`).
- **Existing test evidence:** `test_announce_setup_ready_usecase.py:178-179` asserts only
  `"Validated at 42452415a1b2"` and `key=setup-ready:…`. Verified by reading: a body cut to
  `Validated at <sha>` keeps the test green; the phrase is checked only by the not-yet-run UAT
  (`TC-9.15-01:92`).
- **Missing verification:** `"Ready for you to merge"` is in the body.
- **Demonstration:** drop the second sentence. The unit suite passes and only the UAT would notice.
- **Consequence:** the comment can say a PR is validated without saying what the User should do.
- **Disposition:** `patch`. Assert the phrase in the same test.

## Other findings

- The plan's proof for the first red test — "Keep `git` HEAD for a claimed run → the first test reads a
  head the push record does not name" (`plan-9-15.md:100`) — is wrong as written: `_claimed` sets git
  HEAD to `PUSHED` too (`test_read_build_result_usecase.py:304`), so that test stays green under a
  `_head(run)` mutant (verified: all 6 claimed tests green). The regression is still caught, but only by
  `test_should_write_nothing_when_the_newest_push_is_not_after_the_claim` (verified red). Give `_claimed`
  a git HEAD other than `PUSHED` so the first test carries the proof its name claims.
- Builder mutants 1 and 3 are confirmed true; mutant 2 is confirmed true. The report's wording of the
  pre-fix run matches the re-run.
- `test_should_write_a_blocked_result_on_the_stop_hook_when_a_claimed_runs_dev_pushed` is not in the
  spec's AC-to-test map but is the Stop-hook widening proof; keep it named in the map so it is not lost.
