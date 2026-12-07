# Builder report — Story 9.17, round-1 fix

Branch `feat/epic-9-reliability`. Triage `triage-9-17-r1.md`; sources
`review-blind-hunter-r1-s9-17.md`, `review-edge-cases-r1-s9-17.md`,
`review-verification-gap-r1-s9-17.md`, `report-verify-9-17.md`. Design: the approved C1–C3; only the
proposal status changed (`Applied`).

## Rows

| Row | Fix | Tests |
| --- | --- | --- |
| R1-17-1 | `_escalate_silver` asks first, then `_close_superseded`; a same-SHA open record returns early; the issue falls back to the newest Silver record, so a refused ask retries on one issue | `test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried`; the existing new-SHA and same-SHA tests |
| R1-17-2 | `silver_escalations(records, pr)` holds every runner Silver record; the merge close and the watch backstop close each distinct issue, a superseded record included, and append a close only to a watched record | `test_should_close_every_silver_issue_of_the_pr_when_it_merges`; `test_should_close_every_silver_issue_when_the_pr_merged_including_a_superseded_one` |
| R1-17-3 | `silver_escalations` filters `opener == RUNNER`, so no Agent's Silver record is superseded or closed | `test_should_leave_an_agents_silver_escalation_open_when_the_pr_merges`; `test_should_leave_an_agents_silver_escalation_to_its_opener` |
| R1-17-4 | `GitHubApi.issue_state` (`gh issue view --json state`); a CLOSED issue writes `escalation.closed` for its opener as `issue closed on GitHub`, and the watch ends | `test_should_stop_watching_when_the_user_closes_the_issue` |
| R1-17-5 | `_package_name` drops a pip extra, a version specifier and an npm `@version`; the PO skill says "by its package name alone, without a version" | `test_should_silence_a_planned_package_when_the_plan_names_its_version`; `…_a_space_and_a_version` |
| R1-17-6 | A replayed Silver grade whose SHA record was superseded calls `_reopen_silver`: it asks again on the same issue and closes the record left open at another SHA | `test_should_open_a_new_record_on_the_same_issue_when_a_superseded_sha_is_graded_again` |
| R1-17-7 | The two named tests exist; the `(flag, path, subject)` key, the Silver kind filter and `from_params` ignoring `issue` are pinned | `test_should_open_no_new_issue_when_the_command_names_an_issue`; `test_should_comment_the_question_once_when_the_same_command_is_retried`; `test_should_keep_both_subjects_when_one_manifest_adds_two_packages`; `test_should_answer_only_the_open_silver_escalations_of_the_pr` (a `rescue` record added); `test_should_ignore_an_issue_an_agent_names_when_the_request_is_read` |
| R1-17-8 | The recommendation says "a package you want in this product", not "the dev tool you agreed"; the PO skill is aligned; the proposal reads `Applied` | `test_should_name_the_packages_in_the_recommendation_when_dependencies_are_unplanned`; the two-manifest grade test |
| R1-17-9 | Fixed: nested `node_modules` licence; "the lock file names no licence" (no contradiction on a lock-file flag); the dead `RECOMMENDATIONS[UNPLANNED_DEPENDENCY]` entry; the loader test name; `..` in three skills; the PR-state sentence moved before the "open an Escalation" paragraph; the no-cache warning at `0`; the unfalsifiable health assert; the `_board_status` docstring | `test_should_name_the_licence_when_the_lock_file_holds_it_for_a_nested_package`; the board-status test now seeds `board:sync` and `_board_status` clears it at `0` |

Accepted and not fixed, with the reason:

- **One package on two paths is named twice** (EC 7). Each flag carries its own path and needs its own
  quote; grouping the text by subject is a rendering change this round does not take. The Escalation
  names each package, as AC 3 asks.
- **An edited User comment is not re-read** (EC 8). `IssueComment` carries `created_at` only; a re-read
  keyed by an edit time is a new GitHub read and a new item key, not a cheap fix. Recorded for the
  leader.
- **`grade.pr.risk_flags` writes one row per `(flag, path)`** (EC 9), as the record schema allows. The
  Silver text and the Escalation name every package; the record stays as the schema shapes it.

## Gates

1. `ruff format --check`: `1181 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7121 passed in 424.93s`.
4. `node --test "installer/**/test_*.mjs"`: `tests 37`, `pass 37`, `fail 0`.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Close the earlier Silver record before the ask | `test_should_keep_one_issue_when_the_silver_ask_is_refused_and_retried` | red: a close record after the refused ask |
| Skip a superseded record in `_close_silver_escalations` | `test_should_close_every_silver_issue_of_the_pr_when_it_merges` | red: issue 84 stayed open |
| `_package_name` without the version strip | the two planned-version tests | red: `ruff==0.17.3` still flags |
| Drop `_reopen_silver` from the replayed grade | `test_should_open_a_new_record_on_the_same_issue_when_a_superseded_sha_is_graded_again` | red: 2 opened records, not 3 |

## Deviations and limits

- **`GitHubApi.issue_state` is a new read method.** It runs `gh issue view <n> --json state`, the same
  command `04-egress-api/github.md:48` already lists with `--json comments`. The design row is not
  edited: the User approved C1–C3 only. A detail correction to that row is owed.
- **A pre-fix merged PR is not re-scanned.** The merge close covers a PR that merges under this code; a
  PR that merged before it keeps its legacy open issues until someone closes them by hand. Re-scanning
  every merged PR each loop would need a marker the record set does not have.
- **The watch now reads `issue_state` before `issue_comments`**, so one more `gh` call per watched
  Escalation per loop. A state read that fails logs and keeps the cursor, as a comment read does.
- **The loader test is renamed** to `test_should_leave_board_owner_unset_when_the_key_is_absent`; the
  spec's AC-to-test map carries the new name. The login fallback stays `board_owner_of`, tested in
  `test_board.py`.
- **UAT `TC-9.17-01` and its fixture are untouched**; the status is NOT RUN, and the leader runs it.
