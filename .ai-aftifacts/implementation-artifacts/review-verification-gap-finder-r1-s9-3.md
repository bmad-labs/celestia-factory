# Review — Verification Gap Finder — Story 9.3 (round 1)

Object: `git diff 074e9df..2d013e7` on `feat/9-3-build-result-waits`. Story `epics.md:2266-2296`, CAP-3.
Lens: verification gaps only. No code edited.

Every finding below was checked by reading the test and, where marked, by running the suite with the
named wrong implementation patched in memory (`/tmp`, no repo edit).

## Findings

### 1. AC5 "once per head" counts inbox items, not wakes

- **Severity:** high
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:262`, test at
  `runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py:571`
- **Quoted line:**
  `        if any(item.fields.get("ref") == record.id for item in self._records.records(inbox_log(validator))):`
- **Gap:** The test runs the read three times, as AC5 asks, but asserts only
  `[item.fields["ref"] ...] == [result.id]` for each inbox. `FakeRecords.append` returns the first record
  for the same request id and content, so a second `_ring` writes no second item. The wake is the only
  observable that changes, and the test asserts no `bus.commands`.
- **Demonstration:** I removed the Validator-marker guard from `_ring_late` and ran the AC5 test. It
  passed. The instrumented run shows `guarded ring calls: 1`, `unguarded ring calls: 2`: the unguarded
  version wakes the Delivery Manager and the Validator again on every 60 s loop pass.
- **Consequence:** the Validator is woken repeatedly for one head while every test stays green.
- **Smallest closing test:** add to the AC5 test
  `assert case.bus.commands == [WakeAgentCommand("delivery-manager", "build-result"), WakeAgentCommand(VALIDATOR_ID, "build-result")]`.

### 2. AC6's double-writer test never runs the window-closed tick

- **Severity:** high
- **File:line:** `runtime/celestia/modules/sessions/usecases/test_confirm_final_save_usecase.py:194`, writer
  at `runtime/celestia/modules/sessions/usecases/refresh_session_status_usecase.py:193`
- **Quoted line:** `    act = lambda: records.append(`
- **Gap:** The test named "when the window_closed tick names the same launch" builds the tick's record by
  hand with `session_end_request_id(entry)` and appends it to `FakeRecords`. It never calls
  `RefreshSessionStatusUseCase`. So it proves the repository refuses a second id, not that the tick uses
  the same id as `ConfirmFinalSaveUseCase`. `_end` at `:193` is
  `        request_id = session_end_request_id(entry)` and that adoption is untested.
- **Demonstration:** I patched the tick's `_end` to use `session_end_request_id(entry) + ":v2"` and ran
  `test_should_not_resume_again_when_the_same_launch_is_already_ended` plus the whole
  `test_confirm_final_save_usecase.py`: `13 passed`. The tick's own idempotency test still passes because
  both its ticks share the drifted id, and the AC6 test never calls the tick.
- **Consequence:** after a Dev final save writes `story-end`, the tick writes a second `session.ended`
  with `window-closed`; AC6's "its record keeps that reason" is false and no test fails.
- **Smallest closing test:** in `test_refresh_session_status_usecase.py`, write the end record through
  `ConfirmFinalSaveUseCase`, then run one tick with the window gone; assert one `session.ended` and
  `end_reason == "story-end"`.

### 3. `build_pr_wait_min` is never read at the consumer with a non-default value

- **Severity:** medium
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:216`
- **Quoted line:** `            self._config.load().factory.timeouts.build_pr_wait_min,`
- **Gap:** `FakeConfig` is built with its default `wait_min=15` in every test (`_case` at
  `test_read_build_result_usecase.py:209`; the only other `FakeConfig()` is at `:705`). The loader
  test proves `[timeouts]` parsing, not that the wait reads the setting. The pure test passes `15` as a
  literal argument.
- **Demonstration:** I replaced the config read with the literal `15` in `_await_pr` and ran
  `test_read_build_result_usecase.py` plus `test_build_result.py`: `81 passed`.
- **Consequence:** a user sets `build_pr_wait_min = 1`; the runner still waits 15 minutes, and every test
  passes. RD-1's key is a dead knob.
- **Smallest closing test:** `_dev(tmp_path, github=FakeBuildGitHub(pull=None), config=FakeConfig(wait_min=1), now=clock)`,
  read at `NOW`, read at `NOW + 1 minute`, assert `blocked` with `no PR at <head>`.

### 4. The PR head equality is unverified

- **Severity:** medium
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:240`
- **Quoted line:** `            return self._github.read_pr(pull.number).head_sha == head`
- **Gap:** `FakeBuildGitHub` is constructed with `head=HEAD` everywhere; no test sets another value
  (`grep FakeBuildGitHub(` shows only `pull=None` variations). The AC1 test covers a missing PR, not a PR
  whose head is another commit.
- **Demonstration:** I replaced the line with `return self._github.find_pr(branch) is not None` after the
  remote check and ran `test_read_build_result_usecase.py`: `42 passed`. `read_pr` is then dead code for
  the tests.
- **Consequence:** a PR at an older head is accepted as proof; the result is written and the session ends
  although the PR does not carry `HEAD`, which is AC1's "no open PR at the local `HEAD`".
- **Smallest closing test:** `_dev(tmp_path, github=FakeBuildGitHub(head=BASELINE))` with
  `origin/<branch>` at `HEAD`; assert no result, no stop and no inbox item.

### 5. The branch guard is unverified at this site

- **Severity:** low
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:231`
- **Quoted line:** `        if not branch_is_ours(story_id, branch):`
- **Gap:** Every test's worktree sits on `BRANCH` (`ReadGit` default), and `HalfBrokenGit` overrides it
  with another Story's branch only to make `status` fail. No test makes `current_branch` answer a branch of
  another Story while `origin/<that branch>` holds `HEAD` and a PR exists.
- **Demonstration:** dropping the guard changes no test outcome, because no case exercises it. The rule
  itself is tested at `shared/domain/rules/test_story_worktree.py:102`; this call site is not.
- **Consequence:** a mis-pointed worktree accepts another Story's branch and PR as proof of this Story's
  head.
- **Smallest closing test:** `ReadGit(branch=f"story/{OTHER}-build")` with that remote ref at `HEAD` and
  `FakeBuildGitHub()`; assert no result.

### 6. UAT is classified NOT RUN where the plan and AGENTS.md say BLOCKED

- **Severity:** medium
- **File:line:** `tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md:8`
- **Quoted line:** `**Status**: NOT RUN — the case runs only in a live court on \`factory-lab\`, and that run is not scheduled`
- **Gap:** The case's own harness gate says `Control PARTIAL ... Observation PARTIAL`, which is the
  "cannot drive and observe" case that AGENTS.md says to mark BLOCKED with the missing harness. The
  approved plan (`plan-9-3.md`, UAT paragraph) says: "If the leader wants a UAT now, mark it BLOCKED
  until a court session exists". The record and the `test-plan.md` row both say NOT RUN, and the record
  says no VM was started.
- **Demonstration:** `grep -n "NOT RUN\|BLOCKED" tests/uat/testcases/TC-9.3-01-*.md` shows only NOT RUN;
  the reasons are cost, schedule and missing later Stories, not an environment fault.
- **Consequence:** AC1–AC7 have no UAT evidence, and the status used for environment faults hides a
  Story that was not run for scheduling reasons.
- **Smallest closing test:** change the status and the `test-plan.md` cell to `BLOCKED` with the missing
  harness named (a scheduled court run), or run the case on the VM.

### 7. The UAT's first Then is not forced by any step

- **Severity:** low
- **File:line:** `tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md:68`
- **Quoted line:** `**Then** no \`run.build-result\` names that head yet and the Dev session still runs`
- **Gap:** The Given says the turn ended with `in-review` and the remote does not hold `HEAD`, but no step
  makes that state. A clean court's Dev Agent pushes and opens the PR inside the turn, so the first Then
  is read after the PR exists and fails while the behavior is correct. This is the same class as the
  measured pane-capture fact in AGENTS.md section 9.
- **Consequence:** the case can report FAIL on a correct run, or PASS by reading a state it did not set.
- **Smallest closing test:** make the Given explicit, e.g. start from a head the Dev has not pushed and
  record `git ls-remote` before the turn ends, or drop the first Then and assert the wait from the
  `blocked` reason at a lowered `build_pr_wait_min`.

## Other findings

- **Low — the Verification section names no head SHA.** `spec-9-3-...md:102`: "head at the commit below.
  The baseline is `f998d7c`". The reviewed head `2d013e7` appears nowhere in the section. Add it.

## Checked and sound

- **Counts at `2d013e7` reproduce.** `ruff format --check`: 1137 files already formatted.
  `ruff check`: All checks passed. `pytest`: `6054 passed`. `node --test "installer/**/test_*.mjs"`:
  36 pass. The four targeted suites: `133 passed`. The record's counts are accurate.
- **AC3 boundary.** The wait uses `>= timedelta(minutes=wait_min)`; the pure test covers 0/14/15/16 and
  the use-case test covers 14 and exactly 15, so `>` and `<` both fail a test. Only the source of the
  number is unverified (finding 3).
- **AC4 parametrization.** The use-case test is parametrized over `draft`, `ready-for-dev`,
  `in-progress`, asserts no result, no command and no DM item, and the `build_outcome` matrix adds one row
  per status. The old rule would have written `blocked` at a moved head, so the test fails on the old code.
- **AC1, AC2, AC7.** AC1 asserts no result, no command and no item; AC2 asserts head, `story-end`, both
  inbox items, both wakes and the SHA in the summary; AC7's cited tests exist at
  `test_set_run_state_usecase.py:1097` (`building → validating` with SHA and Lab) and `:912-1000`
  (`CF304`). No gap found in those clauses beyond findings 4 and 5.
- **Config default and explicit value (loader).** `test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table`
  asserts `(5, 15, 5)`; `test_should_read_the_timeouts_table_when_factory_toml_holds_one` asserts
  `(7, 21, 9)`. Both run in the normal suite.
