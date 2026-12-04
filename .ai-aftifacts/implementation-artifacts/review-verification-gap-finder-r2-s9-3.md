# Review — Verification Gap Finder — Story 9.3 (round 2)

Object: `git diff 074e9df..e638799` on `feat/9-3-build-result-waits`. Lens: verification gaps only.
No code edited. Every claim below was checked by reading the test and by running the suite with the named
wrong implementation patched into a copy of the tree at `$TMPDIR/opencode/s93r2` (no repo edit).

## Findings

### 1. The branch guard at the PR proof has no test at this call site

- **Severity:** low
- **File:line:** `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:263`
- **Quoted line:**
  `        if not branch_is_ours(story_id, branch):`
- **Gap:** No test drives `_pr_at_head` with a `current_branch` that belongs to another Story. The
  `_read_git(..., branch=...)` seam exists (`test_read_build_result_usecase.py:177`) but every call keeps
  the default `BRANCH`; `HalfBrokenGit` overrides the branch only to make `status` fail. The rule is tested
  at `shared/domain/rules/test_story_worktree.py:102`; this consumer is not.
- **Demonstration:** I deleted the two guard lines and ran
  `pytest test_read_build_result_usecase.py`: **49 passed**. A worktree pointed at another Story's branch
  therefore proves that branch's push and PR as this Story's head, writes the result and ends the session.
- **Smallest closing test:** `_dev(tmp_path, git=_read_git(branch=f"story/{OTHER}-build"))`, with
  `origin/story/{OTHER}-build` at `HEAD` and `FakeBuildGitHub()`; `execute_loop()`; assert `case.results() == []`,
  no DM item and no `StopSessionCommand`.
- **Note:** this is round 1's finding 5. It is not a triage row and the code is unchanged, so it is still open.

### 2. `## Verification` reports a stale targeted-suite count for the reviewed head

- **Severity:** low
- **File:line:** `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md:145`
- **Quoted line:**
  `Targeted suites: \`test_read_build_result_usecase.py\`, \`test_build_result.py\`, \`test_confirm_final_save_usecase.py\`, \`test_load_config.py\` — 133 passed before the full run.`
- **Gap:** the four named files collect **143** tests at `e638799`, not 133:
  `test_read_build_result_usecase.py` 49, `test_build_result.py` 39, `test_confirm_final_save_usecase.py` 15,
  `test_load_config.py` 40. 133 was the round-1 head `2d013e7` (42 + 39 + 12 + 40), so the line survived the
  round-2 edits under the "Commands (after the fix)" heading, where a reader takes it as this head's number.
- **Demonstration:** `pytest --collect-only` per file at `e638799` prints the counts above. The four gates
  themselves are accurate (see below), and the round-1 sub-line "49 ... 47" is accurate.
- **Smallest closing test:** none; correct the line to `143 passed` (or drop the sentence, since the gates
  table above it carries the claim).

### 3. `## Verification` still does not name the reviewed head SHA

- **Severity:** low
- **File:line:** `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md:122`
- **Quoted line:**
  `Branch \`feat/9-3-build-result-waits\`, from \`main\` at \`074e9df\`, head at the commit below. The baseline is`
- **Gap:** `e638799` appears nowhere in the file; the only commit named below that sentence is the baseline
  `f998d7c`. Round 1 raised this as an "Other finding"; the round-2 edit changed the surrounding prose but
  left the reference dangling.
- **Demonstration:** `grep -n "e638799" spec-9-3-*.md` prints nothing; `grep -n "head at the commit below"` prints
  line 122 and no commit follows it.
- **Smallest closing test:** none; write `head \`e638799\`` and drop "at the commit below".

## Checked and sound

Mutations were applied one at a time to a copy of the tree and the named test was run.

| Check | Mutation | Result |
| --- | --- | --- |
| AC5 wake and item count, marker guard | removed the Validator-marker guard (`:293-294`) | `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head` **failed** at `:689` (`case.bus.commands`) |
| AC6 real tick, second `window-closed` id | tick's `_end` uses `session_end_request_id(entry) + ":v2"` | new `test_should_keep_the_story_end_when_the_window_closed_tick_follows_a_final_save` **failed** (`ValueError` unpacking two end records) |
| T11 config value | replaced the config read with `15` in `_await_pr` | `test_should_use_build_pr_wait_min_when_the_config_sets_two_minutes` **failed** (`ValueError`, no result at +2 min) |
| T12 head equality | `return state.state == OPEN` | `test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another` **failed** at `:548` |
| T1 no network in `execute` | hook path calls `find_pr` (no write) | `test_should_do_no_network_call_on_the_stop_hook_when_the_spec_is_in_review` **failed** at `:524` |
| T1 fetch assertion | hook path calls `git.fetch` only | same test **failed** at `:523` |
| T2 lost-stop retry | removed `if prove and live:` stop block (`:182-183`) | `test_should_stop_the_live_dev_agent_again_when_the_result_already_exists` **failed** at `:940` |
| T3 key by `(story, head)` | `setdefault((story_id, ""))` and Story-wide `_forget_wait` | `test_should_wait_again_at_a_new_head_when_a_previous_head_waited` **failed** at `:659` |
| T8 evidence memory | `_kept_evidence` returns only `moved` | `test_should_move_the_run_evidence_out_of_the_worktree_when_the_result_is_read` **failed** (`KeyError`, no `evidence` field) |
| T7 not-proved vs absent | read fault returns `False` | `test_should_keep_waiting_and_write_nothing_when_the_pr_read_fails` **failed** at `:630` |

- **AC5 nuance.** The test asserts both item lists and the wake list. Under the guard-removal mutation the
  item assertions still pass, because `FakeRecords.append` answers the first record for the same request id;
  the wake assertion at `:689` is the protective one. That is enough for "rings once", and it is why the row
  is not re-reported.
- **AC6.** The test runs the real `RefreshSessionStatusUseCase` (`case.tick()`) over the same `FakeRecords`
  the save wrote, so the tick's adoption of `session_end_request_id` is now exercised; the injected
  `":v2"` id yields two records and fails it.
- **T14–T18 owners.** Recorded in the spec's front-matter `deferred` list with owners: T14 → `9.13`,
  T15 → `9.3, accepted`, T16 → `9.4`, T17 → `9.5`, T18 → `9.5 / later Story` (plus the T7 and G3 entries).
  T13 is not in that list; it is leader-owned and the plan copy in the working tree already says `NOT RUN`.
- **Record gates at `e638799`.** `ruff format --check`: 1137 files already formatted. `ruff check`: All checks
  passed. `pytest`: **6065 passed** (`git diff e638799 -- runtime tests` is empty, so the run is the reviewed
  tree). `node --test "installer/**/test_*.mjs"`: 36 pass, 0 fail. The `6065` claim matches.
- **Not verified by me:** the UAT case (`TC-9.3-01`, NOT RUN by design) and any VM/court behaviour; no VM was
  started for this review.
