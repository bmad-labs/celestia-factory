# Review — Verification Gap Finder — Story 9.3 (round 3)

Object: `git diff 074e9df..079ffba` on `feat/9-3-build-result-waits`. Lens: verification gaps only.
No repo file edited. Every mutation ran against a copy of the tree made with
`git archive 079ffba` under `$TMPDIR/opencode/r3gap.G2ZzJ8`; the copy was restored and checked after
each run. Round-2 rows are checked against `triage-9-3-r2.md` and are not re-reported unless the
evidence changed.

## Findings

### 1. The new F1 wait cleanup in `_read` has no test

- **Severity:** medium
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:209`
- **Quoted line:**
  `        if outcome is None:` / `            # A turn that ended before a verdict leaves no wait behind (F1).` / `            self._forget_wait(story_id)`
- **Gap:** commit `e6d26d5` added this call so an attempt that ends short of a verdict drops its wait.
  No test drives that path. The F1 test
  (`test_should_wait_again_when_a_new_attempt_starts_at_the_same_head`) appends a claim with
  `lab_loop=1`, which is a different key, so it never reaches this branch. The Story record claims the
  reset as part of F1 (`spec-9-3-...:94-95`: "its entry is dropped when the attempt writes its result,
  leaves `in-review`, or ends before a verdict").
- **Demonstration:** I deleted the `_forget_wait(story_id)` call and its comment, then ran
  `pytest test_read_build_result_usecase.py -q`: **55 passed**. The concrete regression that ships
  undetected: a spec that leaves `in-review` and returns to it inside one attempt keeps the first
  sighting, so `blocked: no PR at <head>` lands at the first read after the new flip instead of 15
  minutes later, and the `story-end` ends a live Dev session early.
- **Smallest closing test:** `test_should_restart_the_wait_when_the_spec_leaves_in_review_within_one_attempt`.
  At `t0` read `in-review` with `FakeBuildGitHub(pull=None)`; set the committed spec to `in-progress`
  and read at `+2`; set it back to `in-review` and read at `+16`, assert `case.results() == []`; read at
  `+32` and assert `reason == f"no PR at {HEAD[:12]}"`. I wrote this test in the copy: **1 passed** with
  the call, **1 failed** with the call removed.

### 2. `## Verification` names a head two commits behind and keeps the round-1 gate table

- **Severity:** low
- **File:line:** `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md:126` (and `:146`)
- **Quoted line:**
  `Branch \`feat/9-3-build-result-waits\`, from \`main\` at \`074e9df\`, head \`e638799\` with the round-2 fix commit`
  `| 3 | \`pytest\` | **6065 passed, 0 failed** |`
- **Gap:** the reviewed head is `079ffba`, and no artifact names it. `grep -rn 079ffba .ai-aftifacts`
  prints nothing. The section states 6071 at `:191`, but the normative gate table at `:146` still
  carries the round-1 count, so the section holds two different pytest totals. F7 fixed the head at
  `e638799`, which was already two commits behind when the round-2 commit `e6d26d5` was written.
- **Demonstration:** the full suite on the `079ffba` archive prints **6071 passed, 0 failed**;
  `git diff e6d26d5..079ffba -- runtime tests pyproject.toml` is empty, so that run is this head.
  6065 is the `e638799` count.
- **Smallest closing test:** none. Set `:146` to `6071 passed` and `:126` to `head \`079ffba\``; the next
  `report-verify` re-read is the check.

### 3. F9 is recorded as untouched, but `079ffba` made that design edit

- **Severity:** low
- **File:line:** `.ai-aftifacts/implementation-artifacts/report-build-9-3.md:167` (and `spec-9-3-...:189`)
- **Quoted line:**
  `| F9 | not this round | Design edit; owner \`Epic 9 docs batch\`. No design file touched. |`
- **Gap:** F9 is "the puml draws the hook writing the result; the loop writes it now".
  `079ffba` adds the `== Loop proof ==` block to
  `designs/07-sequences/01-claim-and-build.puml:111-123`, including
  `RBR -> DEV : session ends (story-end)`, and updates `modules.md:93`. The sprint change proposal
  records this as approved clause C10 (`sprint-change-proposal-2026-12-04-epic-9-contracts.md:49`).
  The Story record still says no design file was touched and assigns the work to a later batch, so a
  reader cannot tell that the design now matches the code.
- **Demonstration:** `git show --stat 079ffba` lists the `.puml`, its `.svg`, `modules.md` and the two
  proposal files; the diff adds the loop block and moves the session end into it.
- **Smallest closing test:** none. Rewrite both rows to "fixed at `079ffba` under C10".

### 4. F8 has no owner row

- **Severity:** low
- **File:line:** `.ai-aftifacts/implementation-artifacts/report-build-9-3.md:166`; the spec front-matter
  `deferred:` list at `spec-9-3-...:8-24`
- **Quoted line:**
  `| F8 | refused | ... The wait still ends \`blocked: no PR at <head>\` after \`build_pr_wait_min\`. |`
- **Gap:** the task asks that F8/F9 and T14–T18 be recorded with owners. T14–T18 each have a `deferred:`
  row with a named owner (`9.13`, `9.3 accepted`, `9.4`, `9.5`, `9.5 / later Story`). F8, refused, has
  no row, so the "wrong branch waits and is then blamed on the PR" behavior has no tracked owner. The
  F8 text ties it to T16/9.4 but never says that Story owns it.
- **Demonstration:** the `deferred:` list holds eight entries; none names a branch-shaped `blocked`
  reason or the wrong-branch blame.
- **Smallest closing test:** none. Add a `deferred:` row with `owner: '9.4'` (or `9.3, accepted`), or
  name the owning Story in the F8 cell.

### 5. The UAT status word is not agreed by AGENTS and the test plan

- **Severity:** low
- **File:line:** `AGENTS.md:242` and `AGENTS.md:239`; `tests/uat/test-plan.md:300`
- **Quoted line:**
  `- **Result:** record it in the Story spec's \`## Verification\` — case id, PASS/FAIL/BLOCKED, run folder.`
  `Status is per run: \`PASS\`, \`NOT RUN\` (runnable, not yet run), \`BLOCKED\` (needs a live Claude Code turn at the User's cost, or the User's own Mac).`
- **Gap:** the plan (`plan-9-3.md:122`) and the record (`spec-9-3-...:165`) agree with each other:
  `NOT RUN`, "never `BLOCKED`". They do not agree with AGENTS. AGENTS `:239` says mark a case BLOCKED
  when the agent cannot drive the product and observe the result, and `:242` lists only
  PASS/FAIL/BLOCKED and requires a run folder. The test plan defines BLOCKED as needing "a live Claude
  Code turn at the User's cost", which is the stated reason the 9.3 court was not run. The case's own
  harness gate says observation is PARTIAL and "what no harness runs is the court turn itself at this
  Story" (`TC-9.3-01-...:16-18`).
- **Demonstration:** the record has no run folder and no PASS/FAIL/BLOCKED value; the reason it gives
  (2+ hours, subscription tokens) is the test plan's BLOCKED definition. Under the documents a reader
  may take `NOT RUN` as "runnable, not yet run" while no harness can run the court turn unattended.
- **Smallest closing test:** none. Pick one rule: mark the case BLOCKED as `test-plan.md:300` defines,
  or add `NOT RUN` and its meaning to `AGENTS.md` §9. The plan and the spec already agree.

## Checked and sound

### The six new tests from `e6d26d5`: revert matrix

Each mutation was applied alone to the `079ffba` copy; the named test was run, then the file restored.

| Test | Revert | Result |
| --- | --- | --- |
| `test_should_wait_again_when_a_new_attempt_starts_at_the_same_head` | key the wait `(story_id, head)` | **1 failed** |
| `test_should_carry_evidence_moved_at_an_earlier_head_when_the_result_lands_at_a_later_head` | key the evidence by head | **1 failed** (`KeyError: 'evidence'`) |
| `test_should_restart_the_wait_when_a_read_fault_outlasts_build_pr_wait_min` | read the proof before `setdefault`, no reset on a fault | **1 failed** |
| `test_should_write_the_blocked_result_when_the_wait_runs_out_after_a_read_fault` | same | **1 passed** — it cannot fail on the revert |
| `test_should_stop_the_live_dev_agent_again_when_the_run_left_building` | drop the pre-`building` stop block | **1 failed** |
| `test_should_write_no_result_when_the_worktree_is_on_another_story_branch` | drop the `branch_is_ours` guard | **1 failed** |

- Five of the six pin their fix. The companion F3 test is a guard against an endless wait, not a
  regression test for the reset; the round-2 report labels it that way, and
  `test_should_restart_...outlasts_build_pr_wait_min` is the protective test. Not a gap.
- The F6 test is real: `_read_git(branch=f"story/{OTHER}-build")` sets
  `origin/story/4-6-build` to `HEAD` and `FakeBuildGitHub()` answers an open PR at `HEAD`, so the
  guard is the only refusal.

### AC proof at the final head

| AC | Proof |
| --- | --- |
| 1–6 | Every test named in the spec's `## AC to test` table resolves to a `def` in the tree (36 names checked). The six new tests pass at `079ffba`; the older ones were mutation-checked in round 2 and their code is unchanged by `e6d26d5` except where the six new tests cover the change. |
| 7 | The cited lines still land on the named tests: `test_set_run_state_usecase.py:945-1050` are the `CF304` refusals (lower-case in the test names), `:1097` is `test_should_write_one_validating_move_with_the_sha_and_lab_when_the_validator_takes_the_story`. |

No AC lacks a proof at `079ffba`. No test asserts a stale behavior: the loop tests still match the
head's rules, including `test_should_write_nothing_on_the_loop_when_a_live_dev_session_has_no_verdict`
and the two lost-stop tests.

### Counts and owners

- Full suite at `079ffba` (the `git archive` copy): **6071 passed, 0 failed in 560.80 s**. `6065` is
  the `e638799` count; 6065 + 6 = 6071. Targeted collection matches the record: 55 / 39 / 15 / 40 = 149.
- T14 → `9.13`; T15 → `9.3, accepted`; T16 → `9.4`; T17 → `9.5`; T18 → `9.5 / later Story`. All five
  have owners in the spec's `deferred:` list. F8 has none (finding 4). F9's owner is stale (finding 3).

## Other findings

- `runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py:3-4` still says the loop
  "reads every `building` run whose session is gone". The head reads live Dev runs too and retries the
  stop (`read_build_result_usecase.py:141-143`, `:156-170`). No test depends on the text; it can lead a
  reader to restore the old gate that F4 removed.
- The Story record's round-2 revert note (`report-build-9-3.md:180`) says "the use case at `e638799`
  fails F1–F4's four tests". F3 has two tests in the list, so the phrase is ambiguous about which four
  were run; the two named reruns above cover it.
