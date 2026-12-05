# Verification report — Story 9.1, final

Verdict: **PASS**. Safe to merge, with UAT `TC-9.1-01` still `NOT RUN`.

Object: branch `feat/9-1-stop-notice-session`, head `e1f181a7`, base `main` at `592cef8b`.
Earlier heads: `5b0b1067` (build), `aae3160b` (fix round 1), `e1f181a7` (fix round 2). Story record
`spec-9-1-a-stop-notice-ends-with-its-session.md`; claims in `report-build-9-1.md` ("Fix round 2").
Contract `epics.md:2218-2244`; CAP-1 `SPEC.md:31-42`; AD-1, AD-10; RD-4.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1141 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | **6407 passed**, 0 failed (399 s) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Counts match the build report. Delta from round 2 is 13 tests (6407 − 6394).

## Round-2 fixes

| Fix | Verified | Evidence |
| --- | --- | --- |
| Per-Lab isolation | The live/lock probe, relaunch and launch sit in one `try`; a `FactoryError` opens `lab-launch:<lab>` and the loop continues, so `_hold_awake` runs and the headline names the Agents that started | `start_factory_usecase.py:379-415`; tests `test_should_continue_to_the_next_lab_when_one_validator_is_refused`, `..._when_one_lock_cannot_be_read` |
| Byte-safe torn lines | Raw bytes, one line at a time; a multi-byte crash is a torn line, not a decode error | `:467-507`; test `test_should_treat_a_torn_multi_byte_line_as_torn_instead_of_crashing` |
| Torn `lab.created` | Only Labs whose records read whole are launched | `:343-372`; test `test_should_launch_only_the_labs_read_whole_when_a_created_line_is_torn` |
| Torn `lab.destroyed` | The Labs it names are never revived | `_note_torn_line` `:496-507`; test `test_should_not_revive_a_destroyed_lab_when_its_line_is_torn` |
| Envelope-less record | A real line missing the envelope is torn, so its Lab is not trusted | `:487-494`; test `test_should_open_the_labs_problem_when_a_real_line_lacks_its_envelope` |
| Damaged sessions log | `sessions:<agent>` opens, the Validator starts fresh, never an older id; a clean read clears the row | `:441-465`; test `test_should_start_fresh_and_open_one_problem_when_the_sessions_log_is_damaged` |
| Newest start | Two starts, the later id resumes | `max(..., key=record.time)` `:465`; test `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop` seeds `s-old`/`s-new` and expects `s-new` |
| Accurate health text | The torn message names the whole Labs started, or that none could be trusted | `:352-365`; assertions in the two torn tests |
| No registry entry | The resumed id still passes the live listing and the held lock | `:383-386`; tests `test_should_skip_the_resumed_validator_when_its_lock_is_held_and_the_registry_is_gone`, `..._listed_live...` |
| Low guards | `:(attr:exclude)` stays and is denied; a nested-shell exclude is stripped and allowed; an empty folder is not a worktree; stale `lab-worktree`/`lab-launch` rows clear on live, held and closed Labs | `holdout_path.py:29-64`; `start_factory_usecase.py:387,399-421`; the four tests named in the build report |
| UAT correction | The case now asserts the shared Role starts fresh after a stop while the old notice is still hidden, the Validator resumes the stop's id, and AC-5 allows with no alert and no mark | `TC-9.1-01` scenarios 2-4 |

## Falsification in my own export

Export: `git worktree add --detach <tmp>/verify91-final e1f181a7`; one mutation at a time, the target
test run, then `git checkout -- .`. The worktree was removed after the run.

| Mutation | Red test | Failure |
| --- | --- | --- |
| Per-Lab abort: the loop re-raises instead of opening `lab-launch` | `test_should_continue_to_the_next_lab_when_one_validator_is_refused` | `FactoryError` at `start_factory_usecase.py:411` |
| Text-mode torn read: `read_text` instead of `read_bytes` | `test_should_treat_a_torn_multi_byte_line_as_torn_instead_of_crashing` | `UnicodeDecodeError` from `codecs` |
| Damaged-log silent: the `_sessions_damaged` check disabled | `test_should_start_fresh_and_open_one_problem_when_the_sessions_log_is_damaged` | `AssertionError` at `test_start_factory_usecase.py:1510` |
| Newest→oldest: `max` replaced by `min` | `test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop` | `AssertionError` at `:1091` |
| Stale row: the live branch stops clearing `lab-*` | `test_should_keep_a_live_app_validator_when_the_lab_is_open` | `AssertionError` at `:1187` |

Every mutation reddened its row; no mutation left the suite green.

## Acceptance criteria

| AC | Verdict | Evidence |
| --- | --- | --- |
| 1 | PASS | `stop_factory_usecase.py:69`; `notices.py:29-30`; `rules/inbox.py:38-41`; restart `restart_on_signal_usecase.py:223`; epic `epic_restart_usecase.py:153`; single end `stop_session_usecase.py:99`. Unchanged in both fix rounds. |
| 2 | PASS | `read_inbox_usecase.py:32-58`; the stale notice is hidden and acked in the same write, a damaged session log shows the item, and the controller binding is proved end to end. The real fresh-Role path (old notice, new id) is covered by the diff rule. |
| 3 | PASS | `inbox.py:73-75`; `test_should_return_a_notice_written_after_the_latest_start_when_the_session_ends`. |
| 4 | PASS | `start_factory_usecase.py:163-166`, `:327-421`: live stays, dead resumes its newest logged id, no transcript starts fresh, a missing or non-git worktree is one problem and a skip, a refusal or bad lock is one problem and the next Lab runs, names join the headline, and a torn file trusts only whole records. |
| 5 | PASS | `check_tool_use_request.py:88-89`; `holdout_path.py:29-64` strips `:!`, `:(…exclude…)` and a nested-shell exclude for `Bash` only; `:(attr:exclude)` stays and is denied. |

## Record counts

- 5 acceptance criteria in `epics.md:2224-2243`; 5 rows in the spec's AC table and 5 in the AC-to-test
  map. No `[POST-MVP]` item built; no design file edited.
- Tests 6407, delta +13 from round 2: 11 start, 2 check-tool-use, 2 holdout, less two replaced tests.
- UAT `TC-9.1-01`: 4 Critical scenarios, labelled `NOT RUN (drivable, unscheduled)` in
  `tests/uat/test-plan.md`; run folder none.

## Findings

1. **Residual, labelled.** The live court's stop→start, the one-tick acceptance, the resumed Validator's
   pane and AC-5's live hook answer remain unproven. The case is drivable on `factory-lab`, unscheduled.
   This is the Story's only evidence gap and matches the record.
2. **Minor, still open.** A parseable `lab.created` line with no `validator_name` gives
   `display_name=None` in the headline (`:355-358`). The record schema requires the field; only a
   hand-edited file reaches it.
3. **Minor, theoretical.** A notice at the same millisecond as the start is shown (`<` in
   `inbox.py:75`); a false show is safe because the Agent saves and ends. Record times are always UTC
   `Z`, so no naive/aware comparison is reachable.
4. **Minor, accepted.** `_labs_damage` checks JSON shape and the envelope, not the full record schema,
   so a schema-invalid-but-parseable line may be skipped without a `labs` row. The store's own
   validation or `records()` refusal still surfaces the fault in the common cases; outside the AC.
5. **Nit.** `TC-9.1-01` scenario 2 still says "after the resume" in one transcript sentence while the
   Role now starts fresh. The assertion above it is correct; the wording is stale. No behaviour effect.

# Round 3 append — head `11569dad`

Supersedes the head above. Verdict stays **PASS**; the AC section is unchanged. Build report "Fix
round 3" is the claim list.

## Gates

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1141 files already formatted |
| 2 `ruff check` | All checks passed |
| 3 `pytest` | **6413 passed**, 0 failed (447 s) |
| 4 `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Delta from round 3 is 6 tests (6413 − 6407).

## Fixes verified

| Fix | Evidence |
| --- | --- |
| A kind-less torn tail no longer makes every Lab unsafe; whole records are trusted, the readable Lab launches, the `labs` row opens | `start_factory_usecase.py:504-521` (`gone kind → return False`); test `test_should_launch_a_whole_lab_beside_a_kind_less_torn_tail`; the multi-byte test now expects the launch |
| `sessions:<agent>` clears on a successful start: `_last_session_id` runs on every open Lab and removes the row on a clean read | `:373-374`, `:449-465`; test `test_should_clear_the_sessions_problem_when_a_later_start_reads_the_log` |
| A closed Lab clears `sessions:<agent>` too | `:413`; `test_should_clear_the_lab_rows_when_the_lab_is_closed` now seeds the row |
| The live path clears `lab-worktree:<lab>` only when `work/<lab>/validator` is a worktree again; `lab-launch` always clears | `:375-380`; tests `test_should_keep_a_live_app_validator_when_the_lab_is_open` (row stays) and `test_should_clear_the_lab_worktree_row_when_a_live_validator_has_its_worktree` (row goes) |
| The `labs` message is worded from the launches that happened, or states that no Lab is open | `:408-423`; tests `test_should_launch_a_whole_lab_beside_a_kind_less_torn_tail`, `test_should_say_no_validator_started_when_a_torn_line_is_beside_a_missing_worktree` |
| `:^<path>` is stripped like `:!<path>` for `Bash` only | `holdout_path.py:57`; caret case in `test_holdout_path.py` and `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_with_the_caret_magic` |

## Falsification in my own export

Export: `git worktree add --detach <tmp>/verify91-final3 11569dad`; one mutation at a time, then
`git checkout -- .`; the worktree was removed after the run.

| Mutation | Red test | Failure |
| --- | --- | --- |
| `all_unsafe` back: a kind-less torn line returns `True` | `test_should_launch_a_whole_lab_beside_a_kind_less_torn_tail` | `_validator_launch(bus)` is `None`; log says "no App Validator was started" |
| Session row not cleared: the clean-read `remove` deleted | `test_should_clear_the_sessions_problem_when_a_later_start_reads_the_log` | row still open after the clean read |
| `:^` denied: the caret dropped from the tuple | caret case in `test_holdout_path.py`, `test_should_allow_a_bash_command_that_excludes_the_holdouts_folder_with_the_caret_magic` | `AssertionError` at `test_check_tool_use_usecase.py:282` |

All three reddened; none stayed green.

## Record and case

- 5 ACs unchanged in `epics.md:2224-2243`; spec AC table and AC-to-test map still 5 rows. The spec's
  Verification section now names 6413 and fix round 3. No design file edited; no `[POST-MVP]` item.
- `TC-9.1-01` unchanged in this round: 4 Critical scenarios, `NOT RUN (drivable, unscheduled)`, and
  Scenario 3 already covers the torn-line start and its health message.
- Findings from the final round still stand. One new nit: `_note_torn_line`'s docstring says a destroy
  that cannot name its Lab "removes every Lab", while the code marks every Lab unsafe and skips it.
  Comment wording only; no behaviour effect.
