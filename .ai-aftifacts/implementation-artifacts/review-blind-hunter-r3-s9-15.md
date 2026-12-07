# Blind Hunter review — Story 9.15, round 3

Target: the round-2 fix commit `c7da63bd` (`fix(9-15): close the round 2 review findings`) on
`feat/epic-9-reliability`, base `7edbe47f`, read at `c7da63bd`. The range `7edbe47f...c7da63bd` also holds
`5487a776` (Story 9.18); its files are out of scope. Scope: the eight rows of `triage-9-15-r2.md`, plus a
repeat of an r2 finding only where its fix is wrong or incomplete.

Finding floor: the 9.15 commit diff is 48,992 bytes ≈ 47.8 kB; N = min(floor(sqrt(47.8) + 1), 10) =
min(floor(6.91 + 1), 10) = **7**. Nine findings below.

Basis: every hunk of `c7da63bd` was read, then the call sites of `_own_branch`, `_pr_at_head`,
`recorded_worktree_branch`, `_claim`, `_write_building`, `_write`, `_settled_pr`, `_seen_open`, `_warn_once`
and `_warn_unnamed_dev`. Probes and three mutants ran in a `git archive c7da63bd` export at `/tmp/cf-r3`
(removed): a false-`blocked` read, its control, a missing-worktrees-entry read, a misleading skip line, and
the mutants named per finding. Gates in that export: `ruff format --check` 1181 files, `ruff check` clean,
`pytest` 7107 passed, `node --test "installer/**/test_*.mjs"` 37 pass.

Verdict: PASS with findings. R2-15-2 (the claim-id key) is closed and pinned from both re-claim paths;
R2-15-4, R2-15-5, R2-15-7 hold. **R2-15-1 is incomplete**: the fix moved `_own_branch` to the recorded
branch, but the PR proof still reads the live checkout, so the false `blocked` the row names is still
reachable (finding 1, medium). R2-15-3's named test does not fail for the mutation it names (finding 3); R2-15-6's
second marker site is unpinned (finding 2) and its headline case, a restart with a closed PR and no `pr`
field, is still open as a documented limit (finding 6). R2-15-8 is partly done: the spec still contradicts
itself and `modules.md` is untouched (findings 4, 5).

## Findings

### 1. [medium] R2-15-1's fix is in `_own_branch` only; `_pr_at_head` still trusts the live checkout

- **Changed surface:** `read_build_result_usecase.py:307` now reads `recorded_worktree_branch(document,
  worktree)`, but `_pr_at_head` still opens with `branch = self._git.current_branch(worktree)`
  (`:558`), and that branch is what the proof fetches and looks up:
  `if self._git.ref_sha(worktree, f"origin/{branch}") != head: return False` (`:571-573`) and
  `find_pr(branch)` (`:574`).
- **Trigger:** the Dev pushes the Story's recorded branch at `H`, then checks out `story/<id>-alt` (to try a
  variant, or before a second push). The push of the alt branch, if any, is now skipped with a line
  (R2-15-7), but `_claimed_head` returns `H` from the own-branch push, so the move and the read both run.
- **Consequence (probe, `/tmp/cf-r3`, removed):** the run writes
  `runner:building:4-5:2fde47a1b2c3…:<claim>` and then **`blocked; no PR at 2fde47a1b2c3`** while
  `origin/story/4-5-build` holds `H` and the Story PR is open at `H`. The control probe keeps every fact
  and moves only the live checkout back to `story/4-5-build`: the same state writes `in-review`. So the
  checkout, not the PR, decides the verdict — the r2 row's "false `blocked`" survives the fix.
- **Impact:** a wrong build result and a spent Lab loop for a Story whose PR is fine; the DM's next step is
  chosen against a false fact (AC1's "reads that head, writes the result" is served a wrong result).
- **Disposition:** `patch`. `_pr_at_head` takes the branch the read already proved (`own`) or
  `recorded_worktree_branch`, and uses `current_branch` only to refuse a detached checkout. Add a test with
  `_read_git(branch=alt, refs={origin/<recorded>: PUSHED, origin/<alt>: other})` and a push on the recorded
  branch: it must write `in-review`, not `blocked`.

### 2. [low] The marker check added to `_settled_pr` is unpinned

- **Changed surface:** `announce_setup_ready_usecase.py:162-164` now answers a merged, closed **or
  marked** PR: `if state.state in (MERGED, CLOSED) or self._github.find_comment(run.pr, marker, …)`.
- **Evidence:** deleting the `or find_comment(...)` clause leaves **18 of 18** announce tests green
  (mutant, `/tmp/cf-r3`). `test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open`
  (`test_announce_setup_ready_usecase.py:313`) exercises the other marker site, `_pass:138-141`, where the
  PR is open and `find_pr` answered it. No test has `run.pr` set, `find_pr` answering `None` and the marker
  on `run.pr`, which is the only path to this line.
- **Consequence:** R2-15-6's restart-safe settle is pinned at one of its two sites. A change that drops the
  second keeps every gate green, and the class docstring ("one that already carries the announce marker
  … [is] settled") stays true only by the other site.
- **Disposition:** `patch` (test). Seed a run whose validating move names `pr: 80`, a merged/absent PR for
  `find_pr`, and a marker body; assert one `find_pr` and no announce.

### 3. [low] R2-15-3's new test passes with the settle it names deleted

- **Changed surface:** `test_announce_setup_ready_usecase.py:299-310` runs two ticks and asserts
  `(find_pr_calls, calls) == (2, ["assign", "comment"])`.
- **Evidence:** with the `if key in self._seen_open:` settle deleted (mutant, `/tmp/cf-r3`), that test is
  **green**: the second tick calls `find_pr`, finds nothing, logs and returns, so `find_pr_calls` is still 2
  and `calls` is unchanged. The mutation reds only
  `test_should_not_announce_again_when_a_settled_pr_reopens` (`:328`), through its
  `find_pr_calls == 2` on a third tick.
- **Consequence:** the row's stated gate ("Test the settle after a merge; the mutant that deletes it must
  red") is met by a test whose name says the opposite, and the dedicated test cannot fail for its own
  subject. A regression that drops the settle is caught, but not by the test a later reader will trust.
- **Disposition:** `patch`. Run a **third** tick after the second and assert `find_pr_calls == 2` there.

### 4. [low] The spec still says the keys carry both counters

- **Changed surface:** `spec-9-15-…md:182-183` still reads "the building-move and **result keys carry both
  counters**", while `:102` and `:140-141` of the same file state
  `runner:building:<story_id>:<head>:<claim id>` and `runner:build:<story_id>:<head12>:<claim id>`. The code
  writes the claim id (`read_build_result_usecase.py:364`, `:730`).
- **Trigger:** a reader follows the spec's Verification paragraph — the last statement in the file — to
  reason about idempotency.
- **Consequence:** the spec contradicts itself in the same document, and the paragraph is the one a later
  reviewer reads as the settled contract. R2-15-8 named `:91`, `:102`, `:139`; the fix changed exactly
  those and left this sentence.
- **Disposition:** `patch` (doc). Rewrite that clause with the claim id, as `:102` does.

### 5. [low] `modules.md` still states the announce row without the enforced conditions

- **Changed surface:** `designs/01-project-structure/modules.md:182` still says "For a `kind: setup` Story
  whose every result at its PR head passed …", and omits the idle Validator, the open/non-draft PR and the
  `main` base that `_pass` enforces (`announce_setup_ready_usecase.py:106`, `:125`). This was r2 finding 5 and is in R2-15-8's row.
- **Status:** disclosed in `report-builder-9-15-fix2.md:19-22` as blocked by the approved G1–G4 boundary,
  with a correct-course edit named. No clause and no correct-course record is in the commit.
- **Consequence:** the row is the contract the next reader of the design package uses; the code is stricter
  than its design row, and the difference is invisible there.
- **Disposition:** `correct-course`. Approved by the User, then edit the row; do not hand-edit the design
  package in a fix round.

### 6. [low] R2-15-6's headline case is still open: a restart with a closed PR and no `pr` field

- **Changed surface:** `_settled_pr` (`announce_setup_ready_usecase.py:161-169`) consults the marker only
  inside `if run.pr is not None`, and the memory set only for a PR this process saw open. With `run.pr`
  None it answers False without any `find_comment` call.
- **Trigger:** the row's own words — a Setup PR the User closed or merged, seen by a process that never saw
  it open. The Validator's validating move names no `pr` (`skills/factory-validator/SKILL.md:59-61`), so a
  first-pass Setup run holds None; `find_pr` lists open PRs only, so the closed PR is invisible and its
  marker unreachable.
- **Evidence:** r2 probe C (`review-edge-cases-r2-s9-15.md:32-34`) showed `find_pr_calls == 2` over two
  ticks and `_settled == set()` for exactly this state; this commit changes no line on that path. The
  builder records the limit (`report-builder-9-15-fix2.md:47-49`) and the class docstring now states it
  (`announce_setup_ready_usecase.py:43-46`, `:158-161`).
- **Consequence:** one `gh pr list` and one info line per tick, forever, for each such Story — the r2
  finding's stated cost, not the announced-restart cost the marker does fix.
- **Disposition:** `patch` or accept with the User. The row's own suggestion works: when `_pass` first sees
  the PR open, write a record naming its number, so a later restart has it in `run.pr` and the marker path
  applies; otherwise the limit must be accepted for the MVP.

### 7. [low] The new `recorded_worktree_branch` rule has no direct test

- **Changed surface:** `shared/domain/rules/setup_worktree.py:74-88`, a pure rule with three branches: a
  matching path, a non-matching path, and a matching entry whose `branch` is absent, empty or not a string.
- **Evidence:** `git grep recorded_worktree_branch` finds it only in its own module and its single caller
  (`read_build_result_usecase.py:48`, `:307`). `test_story_worktree.py` tests `recorded_setup_branch`
  (`:130`) beside it; no test names the new rule. The use-case tests pin the branch-matches and
  branch-is-another-story cases only (`test_read_build_result_usecase.py:1749`, `:1765`).
- **Consequence:** the rule that now gates every claimed read has its None branch (no entry, malformed
  entry, `branch: ""`) unpinned — the same shape as r2 finding 8 (`live_story_dev` had no rule test).
- **Disposition:** `patch` (test). Table rows in `test_story_worktree.py`, including the missing path, the
  non-setup entry and a non-string branch.

### 8. [low] A claimed read with no worktree entry now stops silently

- **Changed surface:** `_own_branch` (`read_build_result_usecase.py:297-311`) answers `None` whenever
  `recorded_worktree_branch` does, and `_claimed_head` then returns `None`, so `_pass:218-221` forgets the
  Story and returns. No caller logs: `load_worktrees` logs an IO fault, but an absent or entry-less file is
  "readable" (`setup_worktree.py:19-38`) and answers no document.
- **Evidence (probe, `/tmp/cf-r3`, removed):** the same claimed run with a recorded entry writes one
  move and one `in-review` result; with `FakeSnapshots({})` it writes **no move, no result and no warning**.
  Before this commit the live checkout answered, so the same state was read.
- **Trigger:** a `worktrees.json` that is reset or hand-cleaned, or an entry the refresh dropped for a
  worktree whose `.git` was briefly absent (`refresh_worktrees_usecase.py:96-99`). The run waits for the
  Dev session to end, and nothing in the log says why.
- **Disposition:** `patch` (one line). `_warn_once(("branch-state", story), …)` when the record names no
  entry, as R2-15-5 does for the no-Story Dev.

### 9. [low] The skip line says "no build result is read" when a result is read

- **Changed surface:** `read_build_result_usecase.py:282-293`. The warning fires per non-own push and always
  ends "no build result is read", but the loop continues and may return an older own-branch push as `newest`.
- **Evidence (probe, `/tmp/cf-r3`, removed):** pushes of `story/4-5-alt` at `:01` and `story/4-5-build` at
  `:02` after the claim write the warning **and** an `in-review` result at `2fde47a1b2c3…`. The line says no
  result was read while the result exists.
- **Consequence:** a User reading the log for a stalled Story is told the read was skipped when it was not;
  the line that R2-15-7 added is the one that misleads.
- **Disposition:** `patch` (one word). "this push is not read" or name the branch only.

## What was checked and held

- **R2-15-2 (claim-id key).** `claim.id` is a UUID minted once per record (`record.py:26-31`), stable when
  the log is re-read, so a replay of one attempt rebuilds the same key; `has_result` resets at every claim
  (`build_result.py:53-68`), so a re-claim at the same head reads again. Mutant: keys back to the counters
  reds the parked test, the merging test, the send-back test and the cost test (6 failed, verified in
  `/tmp/cf-r3`). The real store returns the first record of a same-content repeated id
  (`jsonl_record_repository.py:84-91`), so the docstring's replay claim holds. The two new tests seed the
  earlier result at `:0:0` and assert the new key and `[first, CLAIM_SHA]`.
- **R2-15-1 (recorded branch).** Mutant: `_own_branch` back to `current_branch` reds
  `test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch` (verified). The recorded
  branch is written at dispatch (`dispatch_story_usecase.py:109`, `:165`) and the refresh keeps it
  (`refresh_worktrees_usecase.py:112`, `{**entry, "head": …}`).
- **R2-15-4.** The `branch_is_ours` guard is now pinned by
  `test_should_read_nothing_when_the_worktree_branch_is_another_storys`: the recorded branch is
  `story/4-6-build` and the push names it, so dropping the guard writes the move (reasoned from
  `story_worktree.py:66-80`).
- **R2-15-5.** `_warn_unnamed_dev` (`:313-328`) asks `live_dev_session`, which accepts `story_id in (None,
  story_id)` (`live_session.py:66-70`), so the no-Story entry is found and one line per (Story, agent) is
  written; the test runs two ticks and counts one line. The strict `live_story_dev` match is unchanged.
- **R2-15-6.** The `_pass` marker settle is pinned: deleting it reds
  `test_should_settle_on_the_marker_when_a_restart_finds_the_pr_still_open` (`find_pr_calls` 1 vs 2, the
  builder's mutant and this review's read of the fixture agree). `CLOSED` is now tested beside `MERGED`
  (`test_…_merged_or_closed`), and the reopen test shows one comment after a close and a reopen.
- **R2-15-7.** One line per (Story, SHA, branch) through `_warn_once`, memory-only, so a restart repeats it;
  the branch test asserts the line.
- **R2-15-8.** The plan (`plan-9-15.md:121`, `:126`, `:128-129`) is consistent with the code. The tautological
  partial-validation test is deleted and the limit stays in the rule's docstring; the idempotency test now
  uses the store's same-content contract and `records.appends == 6` fails if the `CF104` catch goes (the
  per-Story `except` would swallow it and the sixth append never happens); the cost-failure test reds if
  the reading's failure escapes (`LookupError` is not in `execute_loop`'s catch).
- **AC1/AC2 happy paths** are unchanged and still pinned; the claim id is a record key only, so the record
  shape, the schema and the DM item (`ref: record.id`) are untouched.
- **Not verified:** the builder's three mutants were re-derived, not re-used: the two that red and the one
  that does not are named above. UAT `TC-9.15-01` remains the leader's (NOT RUN). The false `blocked` in
  finding 1 and the silent stop in finding 7 are reasoned and probed against fakes; a live court run is the
  only proof of their frequency.
