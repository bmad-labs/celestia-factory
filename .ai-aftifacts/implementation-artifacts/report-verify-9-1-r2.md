# Verification report — Story 9.1, round 2

Verdict: **PASS**. Safe to merge, with UAT `TC-9.1-01` still `NOT RUN`.

Object: branch `feat/9-1-stop-notice-session`, head `aae3160b`, base `main` at `592cef8b`.
Round-1 head `5b0b1067`; the fix round is `aae3160b`. Story record
`spec-9-1-a-stop-notice-ends-with-its-session.md`; fix list and claims in `report-build-9-1.md`
("Fix round 1"). Contract `epics.md:2218-2244`; CAP-1 `SPEC.md:31-42`; AD-1, AD-10; RD-4.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | **6394 passed**, 0 failed (403 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Counts match the build report. Delta from round 1 is 14 new tests (6394 − 6380).

## U1–U10

| Row | Verified behaviour | Evidence |
| --- | --- | --- |
| U1 | The stop removes the registry entry; the Validator's own log supplies the newest id; a transcript resumes, no transcript starts fresh | `start_factory_usecase.py:374`, `:399-418`; tests `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop`, `test_should_start_the_app_validator_fresh_when_its_transcript_is_gone` |
| U2 | A missing `work/<lab>/validator` opens one `lab-worktree:<lab>` problem and skips that Lab; nothing reaches tmux | `start_factory_usecase.py:381-388`; test `test_should_skip_the_lab_and_open_one_problem_when_its_worktree_is_gone` |
| U3 | `ReadInboxRequest.of` carries `Caller.session_id` through `TalkController.agent_inbox`; a bound resumed caller hides the old notice | `read_inbox_request.py:19-24`; `talk_controller.py:48`; test `test_should_hide_the_old_notice_when_the_caller_binds_a_resumed_session` |
| U4 | An older non-notice item is returned and acked while the old notice is hidden | `inbox.py:67-75` (only `notice` items can be stale); test `test_should_return_an_older_non_notice_item_when_the_session_resumes` |
| U5 | A Lab-loop `FactoryError` is wrapped and names the Agents already running | `start_factory_usecase.py:391-395`; test `test_should_name_the_agents_already_running_when_a_lab_validator_is_refused` |
| U6 | A clean `labs.jsonl` read closes `labs`; a successful launch closes `lab-worktree:<lab>` | `start_factory_usecase.py:354`, `:397`; test `test_should_clear_the_labs_health_row_when_the_file_reads_again` |
| U7 | The raw file is scanned for a line the store would skip, so a torn line opens `labs` instead of passing silently | `start_factory_usecase.py:335`, `:422-439`; test `test_should_open_the_labs_problem_when_the_real_reader_skips_a_torn_line` (real `JsonlRecordRepository`) |
| U8 | A dead transcript starts a fresh Validator, never a failing `--resume` | `relaunch.py:33-35`; test `test_should_start_the_app_validator_fresh_when_its_transcript_is_gone` |
| U9 | `:(…)` magic holding `exclude` is stripped, combined entries included | `holdout_path.py:43-47`; tests `test_should_name_no_holdout_when_the_pathspec_excludes_the_folder` (4 ids) and `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_when_the_magic_is_combined` |
| U10 | A session log that does not read shows the items; two open Labs launch both Validators; a held lock without a listing keeps the Validator; the UAT asserts the resumed ids and AC-5 | `read_inbox_usecase.py:51-58`; tests `test_should_show_the_item_when_the_session_log_does_not_read`, `..._launch_every_open_labs_validator_when_two_labs_are_open`, `..._keep_the_validator_when_its_lock_is_held_without_a_listing`; `TC-9.1-01` scenarios 2–4 |

The `real stop→start` claim is verified at the code path and with the registry entry cleared
(`registry.registered.clear()`), not with a live court. The UAT is the only live proof and remains
`NOT RUN`.

## Falsification in my own export

Export: `git worktree add --detach <tmp>/verify91-r2 aae3160b`; one mutation at a time, the target test
run, then `git checkout -- .`. The worktree was removed after the run.

| Mutation | Red test | Failure |
| --- | --- | --- |
| U1: registry-only resume (`_last_session_id` fallback replaced by `""`) | `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop` | `AssertionError` at `test_start_factory_usecase.py:1057` |
| U2: launch without the worktree (is-dir guard removed) | `test_should_skip_the_lab_and_open_one_problem_when_its_worktree_is_gone` | `AssertionError` at `test_start_factory_usecase.py:1112` |
| U3: `of()` drops `caller.session_id` | `test_should_hide_the_old_notice_when_the_caller_binds_a_resumed_session` | `AssertionError` at `test_talk_controller.py:138` |
| U7: torn-line check forced false (fabricated reader would pass) | `test_should_open_the_labs_problem_when_the_real_reader_skips_a_torn_line` | `AssertionError` at `test_start_factory_usecase.py:1257` |

Every mutation reddened its row; no mutation left the suite green. The four targeted suites also pass
unmutated in the export (59 tests).

## Acceptance criteria

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | PASS | `stop_factory_usecase.py:69`; `notices.py:29-30`; `rules/inbox.py:38-41`; restart `restart_on_signal_usecase.py:223`; epic `epic_restart_usecase.py:153`; single end `stop_session_usecase.py:99`. Unchanged by the fix. |
| 2 | PASS | `read_inbox_usecase.py:32-58` hides a stale notice, acks it in the same write, and now survives an unreadable session log; binding proved at the controller. |
| 3 | PASS | `inbox.py:73-75`; `test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends`. |
| 4 | PASS | `start_factory_usecase.py:163-166`, `:327-397`: live stays, dead resumes its log's newest id, missing transcript starts fresh, missing worktree is one problem and a skip, name joins the headline, refusal names the runners. |
| 5 | PASS | `check_tool_use_request.py:88-89`; `holdout_path.py:43-47` strips `:!` and every `:(…exclude…)` for `Bash` only; the mixed read still denies. |

## Record counts

- 5 acceptance criteria in `epics.md:2224-2243`; 5 rows in the spec's AC table and 5 in the AC-to-test
  map. No `[POST-MVP]` item built; no design file edited.
- Tests 6394, delta +14: 1 talk-controller, 2 read-inbox, 8 start, 1 check-tool-use, 2 holdout
  parameters.
- UAT `TC-9.1-01`: 4 Critical scenarios, labelled `NOT RUN (drivable, unscheduled)` in
  `tests/uat/test-plan.md`. The case now asserts the Role's resumed id, the Validator's resumed id and
  `resumed: true`, and AC-5's allow/no-alert/no-`holdout_read` result.

## Findings

1. **Residual, labelled.** The live court's stop→start, the one-tick acceptance and the Validator's
   live pane remain unproven. The case is drivable on `factory-lab`, unscheduled. Not a merge blocker
   under the repo's UAT rule, but the Story's only real evidence gap.
2. **Minor, still open from round 1.** A parseable `lab.created` line with no `validator_name` gives
   `display_name=None` in the headline (`start_factory_usecase.py:355-358`). The record schema requires
   the field; only a hand-edited file reaches it.
3. **Minor, theoretical (review F7).** A notice whose time equals the latest start within the same
   millisecond is shown, since the rule is `<`. A false show is safe: the Agent saves and ends. Times
   come from `Record.create` as UTC `Z`, so no naive/aware comparison is reachable through the stores.
4. **Minor, accepted.** `_labs_has_torn_line` checks JSON shape, not the record schema, so a
   schema-invalid-but-valid-JSON line may be skipped without a `labs` problem. Outside the AC and the
   review row; the real store's own validation remains the guard.
