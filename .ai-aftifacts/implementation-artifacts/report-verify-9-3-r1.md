# Verify report — Story 9.3: The build-result waits for the PR and wakes the App Validator

Round 1. Verifier subagent `verifier-9-3`, independent of the builder.

**Object.** Branch `feat/9-3-build-result-waits`, head `2d013e7`, base `main` at `074e9df`. The branch adds
the approved clause 8 `[timeouts]` schema at `f998d7c`. Story code is `2d013e7`.

**Method.** All gates and mutations ran in an exported copy of `2d013e7`
(`git archive 2d013e7 | tar -x -C …`), never in the builder tree:

```
/private/var/folders/xd/w8tpdq5n1d95h8dtbpdpk7l5nqj3_s/T/verify-9-3-r1
```

Every mutated file was restored and its SHA-256 re-checked against `2d013e7` after each run. The export is
removed at the end of this pass.

## Verdict

**PASS** on the code and the contract. One **Medium** finding: the AC5 test does not prove "once per head"
(a mutation that rings on every loop pass still passes it). One **Low** finding on an AC6 test name. The
other six ACs are proved by tests that fail when their code is removed.

## Gates (in the export, counts from the run)

| # | Command | Count | Result |
| --- | --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted | PASS |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! | PASS |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | **6054 passed, 0 failed** (472.40 s) | PASS |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail | PASS |

The four targeted suites also re-ran: `test_read_build_result_usecase.py`, `test_build_result.py`,
`test_confirm_final_save_usecase.py`, `test_load_config.py` — **133 passed**, as the Story record says.

## Falsification (mutations in the export)

| Mutation | Where | Test run | Observed |
| --- | --- | --- | --- |
| `_pr_at_head` forced to `True` (the PR-at-head check removed) | `read_build_result_usecase.py:223` | AC1 first test | **FAILED** — `assert ([Record(... kind='run.build-result', request_id='runner:build:4-5:3f9a1c2b7d4e:0', ... status': 'in-review' ...)], [], {}) == ([], [], {})` at `test_read_build_result_usecase.py:497` |
| Validator item and wake removed from `_ring` | `read_build_result_usecase.py:369-382` | AC2 pair | **2 FAILED** — `At index 1 diff: StopSessionCommand(agent_id='lab-1-dev', end_reason='story-end') != WakeAgentCommand(agent_id='lab-1-validator', item='build-result')` at `test_read_build_result_usecase.py:454`; the `VALIDATOR_INBOX` assertion at `:473` fails |
| Final-save `story-end` write removed (`_end_dev_session` returns at once) | `confirm_final_save_usecase.py:70` | AC6 file | **2 FAILED** — `test_should_record_story_end_…` (empty `records.records(DEV_LOG)`) and `test_should_keep_the_story_end_record_…` — `Failed: DID NOT RAISE FactoryError` at `test_confirm_final_save_usecase.py:207` |
| `TimeoutSettings.build_pr_wait_min` default 15 → 5 | `config.py:36` | `test_load_config.py` | **1 FAILED** — `assert (5, 5, 5) == (5, 15, 5)` at `test_load_config.py:490`, `test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table` |

The AC1 failure text matches the Story record's "Red before the fix" quote, including the request id.

## AC verdicts

| AC | Verdict | Named test(s) and `file:line` |
| --- | --- | --- |
| 9.3-1 | PASS | `modules/delivery/usecases/test_read_build_result_usecase.py:487` (no result, no command, no item), `:502` (remote lags HEAD) |
| 9.3-2 | PASS | `test_read_build_result_usecase.py:461` (result at HEAD, `story-end`, DM and Validator items and wakes), `:446` |
| 9.3-3 | PASS | `test_read_build_result_usecase.py:514` (`blocked`, `no PR at <head>`, stop), `:533` (nothing at 14 min), `shared/domain/rules/test_build_result.py:307` (0/14/15/16) |
| 9.3-4 | PASS | `test_read_build_result_usecase.py:246` (three statuses), `:374` (uncommitted flip at `in-progress`), `test_build_result.py:79,83,87,91` (rows) |
| 9.3-5 | **PASS with a test gap** | `test_read_build_result_usecase.py:547` (two extra passes, one item each), `:576` (`blocked` head not rung), `test_build_result.py:329`; see Finding 1 |
| 9.3-6 | PASS | `modules/sessions/usecases/test_confirm_final_save_usecase.py:165` (story-end, `final_save: true`, tick's key), `:187` (second writer refused, first record stands), `:214` (non-Dev), `:227` (inside a stop); see Finding 2 |
| 9.3-7 | PASS | `modules/story/usecases/test_set_run_state_usecase.py:1097` (`building → validating` writes the SHA and Lab), `:945`, `:966`, `:984`, `:1040` (`CF304`) — no code change this Story |
| config | PASS | `shared/config/test_load_config.py:461` (table read: 7/21/9), `:480` (RD-1 defaults 5/15/5) |

### Spot-check 1 — AC5 "once per head" (`test_read_build_result_usecase.py:547`)

The body calls `execute_loop()` three times and asserts one DM item and one Validator item. I removed the
marker guard that stops a second ring:

```python
# read_build_result_usecase.py:260-261, removed in the export
if any(item.fields.get("ref") == record.id for item in self._records.records(inbox_log(validator))):
    return
```

The test **still passed** (`1 passed in 0.19s`). Reason: both items carry the id
`runner:build-result:<record.id>`, and `FakeRecords.append` returns the first record for a repeated id
(`fakes.py:57-60`), so the item count cannot grow. The test never asserts `case.bus.commands`, so a
`WakeAgentCommand` on every loop pass would also go unseen. The production guard is present and correct;
the test does not protect it. **Finding 1.**

### Spot-check 2 — AC6 double writer (`test_confirm_final_save_usecase.py:187`)

The body writes the first `session.ended` through `ConfirmFinalSaveUseCase`, then appends the second record
with `records.append(...)` directly and asserts `CF104`. It never runs `RefreshSessionStatusUseCase`, so it
proves the store refuses the duplicate and the first record keeps `story-end`; it does not prove the tick
finds the record and resumes nothing. That half is covered by the existing
`test_refresh_session_status_usecase.py:314` (`test_should_not_resume_again_when_the_same_launch_is_already_ended`,
one record and one command over two ticks). The claim holds; the new test's name overstates its reach.
**Finding 2.** The mutation above shows the test does depend on the product's write.

## Contract and configuration checks

| Check | Evidence | Result |
| --- | --- | --- |
| `build_pr_wait_min` comes from the config service, not a constant | `read_build_result_usecase.py:216` — `self._config.load().factory.timeouts.build_pr_wait_min`; the use case is constructed with `config_repository` at `apps/runner_app.py:739-742` | PASS |
| RD-1 default is 15 | `shared/domain/entities/config.py:36` — `build_pr_wait_min: int = 15`, with 5/15/5 in `TimeoutSettings`; `reliability-decisions.md:15` | PASS |
| `[timeouts]` schema is byte-equal to the shipped copy | SHA-256 `40a478eb823996e41121217656badc8cd04356cd6926cfc05080ab8a5dd9498f` for both `designs/06-data-modeling/factory-config.schema.json` and `runtime/celestia/shared/config/schemas/factory-config.schema.json` | PASS |
| No new `inbox.item` value | No design or schema file in `git diff f998d7c 2d013e7`; `designs/02-factory-records/inbox.item.md:27` and `P_INBOX_ITEM.schema.json:24` already list `build-result` | PASS |
| The Validator item uses `build-result` | `read_build_result_usecase.py:378` — `{"to": validator, "item": BUILD_RESULT_ITEM, ...}`, `BUILD_RESULT_ITEM = "build-result"` at `:56`; asserted at `test_read_build_result_usecase.py:474-478` | PASS |
| The Validator id is the naming canon | `lab-1-validator` (`Role.VALIDATOR.value == "validator"`), `labs/<lab>/agents/<lab>-validator/inbox.jsonl` | PASS |
| A PR is required to be open | `github_gh_api.py:100` — `find_pr` runs `gh pr list --state open` | PASS |
| `shared/domain/` stays standard-library only | new `session_end.py` imports `Session` and `EndReason` only; gate 3 (import guard) passes | PASS |

## UAT

`tests/uat/testcases/TC-9.3-01-a-build-reaches-the-validator-with-no-nudge.md:8` and the
`tests/uat/test-plan.md` row both say **NOT RUN**, never BLOCKED. The stated reason is a live court on
`factory-lab` (2+ h, real tokens, the 9.3 runtime on the product's `origin/main`, Stories 9.6/9.4/9.1 for a
clean journey, guest auth unverified), not a missing harness. The case's harness gate says Control PARTIAL
and Observation PARTIAL. This matches the Story record. PASS.

## Story record audit (`## Verification`)

- Gate counts are real: 1137 / all checks / 6054 / 36, and 133 targeted — all reproduced.
- The "Red before the fix" quote matches a real failure of the first test (mutation 1), including the
  request id.
- AC7 line references are real: `:1097` is the `validating` test; `:945-1040` are the `CF304` tests (the
  record's `:912-1000` range contains three of the four).
- "Not proven" is honest: no real `gh`/`git fetch`, no court timing, no G1 restart.
- One claim rests on code, not on its named test: "AC5 — a late PR rings each Agent once". Finding 1.

## Findings

1. **Medium — the AC5 test is a false pass for "once per head".** Deleting the marker guard at
   `read_build_result_usecase.py:260-261` leaves `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head`
   green, because the item id is stable and the fake store dedupes it. The wake count is not asserted, so a
   `WakeAgentCommand` per loop pass would pass too. Suggested repair (owner: next review pass or the 9.3
   follow-up): assert `case.bus.commands` holds exactly one DM wake and one Validator wake after the three
   passes, or assert the store saw one append per inbox.
2. **Low — the AC6 second test's name claims the tick it does not run.**
   `test_should_keep_the_story_end_record_when_the_window_closed_tick_names_the_same_launch` appends the
   second record directly. The tick half is covered by
   `test_refresh_session_status_usecase.py:314`; the name should say the store, or the body should call the
   tick.
3. **Observation — `head is None` outranks the status gate.** `build_outcome` answers `blocked` at
   `build_result.py:137` before it reads `spec_status`, so a `draft` spec in a worktree with no HEAD at all
   still writes a blocked result. This matches the plan's "order the checks as today" and only fires when
   the worktree has no commit; the AC4 rows all carry a HEAD. No action needed for this Story; noted so the
   next reader does not read AC4 as absolute.
4. **Observation — the verified tree is the commit, not the working tree.** `git status` shows
   `.ai-aftifacts/implementation-artifacts/current-situation-epic-9.md` modified and two
   `tests/uat/run/2026-11-10-01/` submodules dirty. Those are outside `2d013e7` and outside this Story's
   diff; this report verifies `2d013e7` only.

## Limits

The fakes prove the decisions. No real `gh` read, no real `git fetch`, no court turn and no restart of the
G1 wait ran in this pass. The UAT is not run and cannot be settled on the host.
