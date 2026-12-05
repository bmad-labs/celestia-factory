# Review — Verification Gap Finder, round 2, Story 9.5

Head `90d8138d`, base `8bd64c25`, context `c1b09141`. One lens only.

Method: revert each fix by a one-line mutation, run its test, restore with `git checkout -- <file>`.
Mutation and result are named beside each test below.

## Findings

### 1. The PO's `help` ask cannot reach the Review Lead; the wording test pins the impossible path

- **Severity:** high
- **Changed surface:** `skills/factory-po/SKILL.md:367` — "or with `celestia help-request open` when the review is the blocker; the Review Lead answers you." Also `skills/factory-review-lead/SKILL.md:92-93` — "answer that asker with one `SendMessage` or `celestia help-request reply`".
- **Gap:** `start_step("po")` returns `HelpStep.DELIVERY_MANAGER` (`help_ladder.py:43-53`). `helpers_for` returns `("delivery-manager",)` at that step (`help_ladder.py:35`, `:60-64`). `may_answer` accepts only a helper, or a routing Agent at `higher` (`help_ladder.py:67-75`). So the Review Lead cannot answer a PO's request, and `reply_help_usecase.py:58` refuses it. The `SendMessage` leg works. The `help` leg goes to the Delivery Manager, not the Review Lead.
- **Existing test evidence:** `runtime/celestia/shared/files/repositories/test_plan_review_request.py:27` asserts "`message` or `help` item" and `:49` asserts "`celestia help-request open`". Both are substring checks. I deleted "or `celestia help-request reply`" from the Review Lead skill: all 20 cases passed. No test opens a help request as `po` and answers as `review-lead`; the `reply_help_usecase` tests I read never use that pair.
- **Missing verification:** a test that proves the ask reaches the Review Lead and that its answer is accepted, or skill text that names the route the ladder permits (`SendMessage` to the Delivery Manager, which moves the request to `higher`).
- **Demonstration:** the PO is blocked on a Plan review, runs `help-request open` as the skill says. The item lands on the Delivery Manager. The Review Lead runs `help-request reply` and is refused. The PO waits. `spec-9-5…md:119` still records AC 9.5-4 as PASS.
- **Smallest closing test:** in `test_reply_help_usecase.py`, open as `Caller("po", Role.PO, None)`, move to `higher`, then reply as `Caller("review-lead", Role.REVIEW_LEAD, None)` and assert the reply is accepted. If that route is not intended, remove the `help` clause from the PO skill and replace the two test params with the `SendMessage` path.

### 2. The loop's early digest is never checked for its `health-early` name or for carried problems

- **Severity:** high
- **Changed surface:** `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:123` — "return self._write(previous, problems, digests, now, scheduled=False)".
- **Gap:** two mutations keep the suite green. (a) `scheduled=False` → `True`: 112 tests in `modules/clocks/usecases/` plus `test_health_digest.py` pass. This re-creates round-1 W2: every early write becomes the 15-minute clock and the staging/run/recorded checks starve. (b) `dedupe((*problems_in(previous), *agents))` → `dedupe(agents)`: all 38 clocks tests pass. The early record then loses an open scheduled problem, and the next scheduled pass reports it as new and wakes the DM again.
- **Existing test evidence:** `test_run_health_digest_usecase.py:848-874` does reach the early branch (seed `health.jsonl` one minute old at `:853`), but asserts only the problem list, item and wake. `:941` seeds the early record by hand with a literal id, so `last_scheduled_digest` is never run against a digest the code wrote. The `digest_record` unit test (`test_health_digest.py:653-661`) pins the label, but no test pins that the loop passes `scheduled=False`.
- **Missing verification:** the request id prefix on the record the loop writes on a non-due pass, and the earlier problems carried into that record.
- **Demonstration:** a later edit changes line 123, or drops `problems_in(previous)`. The W2 regression returns with every test green. No other test names `health-early` (grep over `runtime/` shows only the two hand-written seeds and the `digest_record` unit case).
- **Smallest closing test:** in `test_should_write_a_digest_in_one_loop_when_a_building_run_has_no_live_validator`, assert `saved.request_id.startswith("runner:health-early:")`. Add one case: a scheduled digest 14 minutes old holds `stuck-lab`, a blocked session forces an early write; assert the early record holds both `stuck-lab` and `blocked-session`, and that a later pass writes no second item.

### 3. At the reviewed head the UAT case is not drivable, but the record calls it drivable

- **Severity:** medium
- **Changed surface:** the Story record, not the code diff: `report-build-9-5.md` (fix round 1) and `spec-9-5…md:123` — "the case is drivable on `factory-lab`". The case at `90d8138d`: `tests/uat/testcases/TC-9.5-01-…md:9` — "The case is drivable on `factory-lab`"; `:15` — "**Harness gate**: Control PASS"; `:82` — "jq -c '.[] | select(.status == \"waiting\")'"; `tests/uat/test-plan.md:631` — "NOT RUN — no court was started; the case is drivable".
- **Gap:** `registry/sessions.json` is `{"sessions": [...]}` (`test_json_registry_repository.py:67`), so `.[]` never yields an entry. The registry never holds `waiting`: `_status` maps it to `blocked` before the write (`session_health.py:54-57`), and `test_refresh_session_status_usecase.py:144-156` asserts that write. Scenario 2's Given and its evidence command therefore fail. The harness gate says PASS while no run was made.
- **Existing test evidence:** no test reads the case; no `tests/uat/run/` folder for this Story exists. The case cannot pass as written.
- **Demonstration:** a User or agent runs TC-9.5-01. Scenario 1 needs a live court, which no run provides. Scenario 2's `jq` errors and its Given cannot be produced. The Story has no passing UAT, while the record says the case is drivable.
- **Note:** the working tree holds an uncommitted correction (status `blocked`, `.sessions[]`, gate `PARTIAL`). It is not in `90d8138d`, so the reviewed record is still wrong. Do not count that edit as evidence.
- **Smallest closing test:** none. Commit the corrected case, then run it on `factory-lab`; if it cannot run, mark it BLOCKED with the missing harness as `AGENTS.md` §9 says.

## The 20 new tests

| # | Test | Reverted fix | Fails |
| --- | --- | --- | --- |
| 1 | `test_should_report_a_waiting_agent_when_the_refresh_maps_it_to_blocked` | `BLOCKED` removed from `blocked_sessions` | yes |
| 2 | `test_should_keep_two_help_requests_to_one_gone_helper_as_two_problems` | subject back to `helper` | yes |
| 3 | `test_should_count_awake_time_when_the_mac_slept_through_the_progress_window` | wall time replaces `awake_since` | yes |
| 4 | `test_should_start_the_progress_window_at_the_session_start_when_it_was_just_relaunched` | `session.started_at` removed from `max` | yes |
| 5 | `test_should_name_an_early_pass_so_it_never_becomes_the_fifteen_minute_clock` | `name` always `health` | yes |
| 6 | `test_should_keep_the_fifteen_minute_clock_on_the_last_scheduled_digest_after_an_early_write` | gate reads `last_digest` | yes |
| 7 | `test_should_not_re_item_a_healed_acked_agent_row_on_a_non_due_pass` | guard reads `problems` again | yes |
| 8 | `test_should_write_one_blocked_session_row_and_one_dm_item_when_an_agent_is_blocked` | `BLOCKED` removed | yes |
| 9 | `test_should_report_a_help_request_to_an_absent_helper_when_the_loop_runs` | `requests_from(help_records)` → `()` | yes |
| 10 | `test_should_name_the_oldest_of_two_child_commands_when_a_busy_agent_stalls` | children reversed | yes |
| 11-20 | the 10 new `test_plan_review_request.py` cases | the asserted skill phrase removed | yes, by construction; I ran the removals for "`message` or `help` item", "answer that asker…", and "`celestia help-request reply`" (the last passed — finding 1) |

The 10 prose cases assert a substring of the skill section. Removing the phrase fails the case. They cannot fail when the runner refuses the path the phrase names (finding 1).

## Answers to the asked checks

- **AC6 real status path:** yes for the rule. The new rule test builds the status with `verdict_for`, the same function `refresh_session_status_usecase.py:122` calls, and the existing `test_refresh_session_status_usecase.py:144-156` asserts the `blocked` write. The use-case test builds `SessionStatus.BLOCKED` directly, which is the status the registry holds.
- **AC2 wiring test passes `()` and fails:** yes. Replacing `requests_from(help_records)` with `()` fails test 9.
- **Scheduled clock test uses a real loop pass:** yes. It calls `RunHealthDigestUseCase.execute`, not the helper. Its weakness is finding 2.
- **PO ask/answer test asserts both sides:** yes, at the wording level: PO asks (`test_plan_review_request.py:26-31`) and the Review Lead answers (`:88-93`). The help leg it asserts is refused by the ladder (finding 1).
- **Count 6245:** `pytest --collect-only -q` collects 6245 in this checkout; the per-file counts match the record (44, 38, 4, 20, 263). No test is skipped conditionally in this checkout. Full run result is in the gate line below.
- **Gate:** a clean full run in a worktree at `90d8138d` gives `6245 passed in 428.89s`. The count is honest.

## Record check

- The report says "Every row has a test that fails when its fix is reverted." That holds for W1, W2 (partly, finding 2), W4, W5, W6, W7, W8, W9, W11. It does not hold for W3's help leg (finding 1) or for the UAT part of W10 (finding 3).
- W2's named tests pass and fail on revert, but the mechanism they protect (the label the loop writes) is not asserted (finding 2).
- W11 changed no behaviour (`lab_lists` ignored its three old parameters); no test is needed.
