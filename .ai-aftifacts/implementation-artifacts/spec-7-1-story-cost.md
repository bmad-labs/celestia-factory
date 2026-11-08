---
title: '7.1 Cost of every finished Story'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '2f2750a'
deferred:
  - summary: >-
      A Factory that upgrades to this build has no `budget.json.history` for the days before the
      meter pass first wrote one, so a Story active across the upgrade takes no overhead share for
      those days.
    evidence: |-
      `sum_meters_usecase.py` `_history` writes today's entry only from its first run after the
      upgrade, and `summarize_story_cost_usecase.py` `_overhead` skips a day `history` does not name.
      A backfill would need the archive of `budget.json`, which the meter pass never re-reads.
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/cost.reading.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/cost.summary.md'
---

## Intent

**Problem:** the Factory knows what one turn costs. It does not know what one finished Story costs,
so a Setting is judged by a single turn: two models that look close per turn can be $10 apart across
the three Lab loops and two Review Cycles a Story takes. The Review Lead and the shared Agents make it
worse, because one long-lived session pays for many Stories at once.

**Approach:** every run-state change takes a reading of every session working on that Story, keyed by
the move, and the merge writes one summary. Lab cost counts exactly; the Review Lead's window is split
from the reviewer subagent transcripts when two reviews overlap; the Delivery Manager, PO, Architect and
Operations Director are a day's overhead split across the Stories active that day.

## Boundaries & Constraints

**Always:** one `cost.reading` per run-state move, keyed `runner:cost:<move request id>`; one
`cost.summary` per Story, keyed `runner:cost-summary:<story-id>`; a Role comes from `session.started`
records, never the live registry; a session's cost is the sum of its positive reading steps; a Story's
sessions are its Lab's Dev Agent and App Validator plus every Review Lead session; the day boundary is
local midnight; a cost write that fails logs and never fails the move or the merge.

**Never:** no new record kind, no new `CF` code, no `celestia` verb, no `designs/` edit in this Story,
no second cost write on the `_converge` or replay path, where `_ensure_reading` re-issues a reading a
crash lost under the move's own key (one key, never a new one), no reading with an empty
`readings` array, no overhead for a Story that was never active.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| A run-state move, three sessions with meter files | one `cost.reading` with three entries, one per Agent (`lab-N-dev`, `lab-N-validator`, `review-lead`), in no set order |
| A move whose sessions have no meter file | no record; the answer carries a null `record_id` |
| The same move replayed | the first record; nothing written |
| A Dev Agent session that started after the Story's first reading | its cost counts from $0 |
| A reading that drops, then rises | the drop adds nothing and becomes the new baseline |
| The status line reported cache counts | the entry carries `cache_write_tokens` and `recache_tokens_if_cold` |
| The status line reported none | neither key is written |
| One review open in the Review Lead's window | the whole step is the Story's |
| Two reviews overlap, both transcripts readable | the step is split by each reviewer's read input tokens, remainder to the smallest Story id |
| A reviewer transcript cannot be read | the step is split equally |
| Two Stories active on one day | the day's shared-Role cost is split equally between them, to 4 places |
| A Story was running at local midnight | it is active that day too |
| No Story active on a day `history` names | no share is invented |
| The meter pass runs twice in a day | today's `history` entry is replaced, never added to |
| A `history` day older than 31 days | it is dropped on the next meter pass |
| A Story merges | one `cost.summary`: `by_role`, `shared_overhead_usd`, `total_usd`, `lab_loops`, `review_cycles`, `profiles`, `changed_lines`, `changed_files`, `story_kind` |
| The merge request is replayed | the first summary answers; nothing written |
| The plan cannot answer the Story's kind | no summary; the failure is logged |
| The diff read fails | the summary still lands with 0 lines and 0 files |

## Code Map

- `shared/domain/rules/cost_windows.py` — one session's positive steps, and a Story's sessions
- `shared/domain/rules/shared_overhead.py` — the day split and which Stories were active
- `shared/domain/rules/review_split.py` — the Review Lead's share and the subagent-to-Story join
- `shared/domain/rules/change_size.py` — added and removed lines, files
- `shared/domain/apis/transcript_api.py`, `shared/api/impl/claude_transcript_api.py` — reviewer subagents
- `shared/domain/constants/limits.py` — `COST_HISTORY_DAYS`
- `shared/domain/entities/budget.py` — `history`
- `modules/metering/usecases/cost_inputs.py` — session starts, Roles, a Story's sessions, Profiles
- `modules/metering/usecases/record_run_cost_usecase.py`, `summarize_story_cost_usecase.py`
- `modules/metering/commands/…`, `models/…` — the two commands, requests and the `CostPresenter`
- `modules/metering/usecases/sum_meters_usecase.py` — the day's `history` upsert and prune
- `modules/story/usecases/set_run_state_usecase.py` — the reading after every move
- `modules/delivery/usecases/execute_request_usecase.py` — readings at `grading`, `merging`, `merged`, hand-back; the summary at the merge and its replay
- `apps/runner_app.py` — the two handlers and the transcript API
- `shared/files/repositories/schemas/02-factory-records/P_COST_READING.schema.json` — the two cache counts

## Tasks & Acceptance

- [x] AC 1: every run-state change writes a `cost.reading` for every session working on the Story.
      The Dev Agent and App Validator count exactly; the Review Lead's reviewer subagent counts, split
      by subagent transcripts when reviews overlap; the shared Roles are a per-day overhead split
      across the Stories active that day.
- [x] AC 2: the merge writes `cost.summary` with cost per Role, total, Lab loops, Review Cycles, the
      Profile each Role used, changed lines and files, and the Story kind; each stored reading keeps
      `cache_write_tokens` and `recache_tokens_if_cold` when present.

Named tests, by acceptance criterion and seam:

| AC | Seam | Named tests |
| --- | --- | --- |
| 1 | `record_run_cost_usecase.py:43` `execute`, `:69` `_readings`; `cost_inputs.py:65` `story_sessions`; `set_run_state_usecase.py` `_cost`; `execute_request_usecase.py` `_cost` | `test_should_write_one_cost_reading_when_a_run_state_moves`, `test_should_name_the_dev_validator_and_review_lead_when_the_reading_is_taken`, `test_should_write_no_reading_when_no_session_has_a_meter_file`, `test_should_write_a_reading_for_grading_merging_and_merged_when_the_runner_moves_the_state`, `test_should_write_no_second_reading_when_the_state_move_replays`, `test_should_keep_cache_tokens_when_the_meter_reported_them`, `test_should_omit_cache_tokens_when_the_status_line_reported_none` |
| 1 | `cost_windows.py:15` `session_cost`; `review_split.py:23` `review_share`, `:44` `open_reviews`, `:57` `story_of_prompt`; `shared_overhead.py:25` `split_overhead`, `:36` `active_on_day`; `cost_inputs.py:65` `story_sessions`, `:71` `newest_starts`, `:84` `first_started` | `test_should_count_a_dev_session_from_zero_when_it_starts_after_the_claim`, `test_should_count_a_new_session_from_zero_when_it_starts_after_the_storys_first_reading`, `test_should_keep_the_counter_when_a_resume_wrote_a_second_start`, `test_should_start_a_new_baseline_when_a_session_reading_drops`, `test_should_count_the_review_lead_delta_when_one_review_is_open`, `test_should_split_the_review_lead_by_subagent_tokens_when_two_reviews_overlap`, `test_should_split_equally_when_a_subagent_transcript_is_unreadable`, `test_should_not_split_a_solo_review_step_after_an_overlapped_one`, `test_should_charge_a_review_step_whole_when_no_review_was_open`, `test_should_charge_nothing_to_a_story_that_never_reviewed`, `test_should_split_a_days_shared_cost_when_two_stories_are_active`, `test_should_count_a_story_active_when_its_state_at_midnight_was_running`, `test_should_give_the_remainder_to_the_smallest_story_id_when_a_day_is_split`, `test_should_leave_out_a_dev_session_of_another_story_when_the_story_sessions_are_read`, `test_should_name_each_session_once_when_a_resume_wrote_a_second_start`, `test_should_write_a_reading_when_the_story_hands_back_to_the_lab`, `test_should_open_a_health_problem_when_the_reading_is_not_written`, `test_should_close_the_health_problem_when_a_later_reading_is_written`, `test_should_retake_the_grading_reading_when_the_replay_finds_it_missing`, `test_should_leave_a_grading_reading_alone_when_the_replay_finds_it`, `test_should_record_the_story_a_dev_agent_builds_when_the_launch_names_one` |
| 2 | `summarize_story_cost_usecase.py:75` `execute`, `:114` `_by_role`, `:158` `_review_cost`, `:186` `_step_share`, `:213` `_overhead`, `:250` `_profiles`; `execute_request_usecase.py` `_summarize` | `test_should_write_one_cost_summary_when_the_story_merges`, `test_should_sum_each_role_and_the_overhead_into_the_total_when_the_summary_is_written`, `test_should_read_the_profile_of_each_role_when_the_summary_is_written`, `test_should_count_added_and_removed_lines_when_the_summary_is_written`, `test_should_count_changed_files_when_the_summary_is_written`, `test_should_name_the_plan_kind_when_the_summary_is_written`, `test_should_return_the_first_summary_when_the_merge_replays`, `test_should_name_this_storys_profile_when_another_lab_uses_another_model`, `test_should_sum_the_two_shares_to_the_day_total_when_two_stories_merge_in_one_day`, `test_should_sum_the_two_shares_in_either_order_when_two_stories_merge_in_one_day` |
| 2 | `budget.py:32` `history`; `sum_meters_usecase.py:129` `_history` | `test_should_keep_the_day_total_when_the_meter_pass_runs_again`, `test_should_drop_a_day_older_than_the_retention_when_the_meter_pass_writes_history` |

## Implementation Notes

- **The reading is keyed by the move.** `RecordRunCostCommand` carries the state record's own
  `request_id`, and the reading's key is `runner:cost:<that id>`. A replayed move finds the first
  reading through the record store's request-id index and writes nothing, which is why the replay test
  asserts one record after two calls.
- **The reading reads `session.started`, not the registry.** A session that ended still worked on its
  Story: the registry forgets it, the record does not. `story_sessions` takes the Lab's Dev Agent only
  when its record names this Story, so a Lab that moved to the next Story does not charge the old one's
  cost again.
- **The drop rule is a Story rule, not a day rule.** `session_cost` sums the positive steps and treats a
  drop as a new baseline; `SumMetersUseCase` keeps its own day baseline, which starts at the reading it
  first saw. The two never read each other's numbers.
- **"From zero" compares with the Story, by session id.** A session counts from $0 when its *first*
  start is later than the Story's earliest reading, which is when a new session began mid-Story. A
  resumed session keeps its id, so its first start is the one that decides and its counter is never
  re-based. `first_started` reads every start record; the Profile still comes from the newest one.
- **The Review Lead is split step by step.** Consecutive Review Lead readings bound one step. The
  Stories `reviewing` across that step split its delta by their reviewer tokens; a step with no open
  review is the Story's own; a step another Story's review covers pays this Story nothing. A lump delta
  over all windows was the round-1 defect: a solo window after an overlap was split again.
- **The Review Lead's share needs the transcripts.** `ClaudeTranscriptApi` reads
  `projects/<slug>/<session>/subagents/agent-*.jsonl`, dedupes by `message.id`, and sums input,
  cache-write and cache-read tokens. A prompt is joined to a Story by the Story id or the Story's
  short SHA; a transcript that does not parse raises `OSError` and the window is split equally.
- **Overhead reads `budget.json.history`.** The meter pass upserts today's `by_role` and drops a day
  older than `COST_HISTORY_DAYS` (31). Only the four shared Roles count as overhead: a day's dev cost
  belongs to its own Story. The split is `round(share, 4)` with the remainder on the smallest id, so
  the parts always add to the day's total.
- **A closed day is final; today is frozen at the summary's own clock.** A closed day reads its last
  `history` entry and the Stories active across the whole day. Today's denominator is the Stories
  running at local midnight plus those with a move before the summary's `now`, against the day total
  written so far, so two summaries of one day add up to that day's total instead of each taking it all.
- **The change size uses the branch point.** `merge_base(origin/staging, sha)`, then
  `changed_paths` and `diff`; a unified diff's `---`/`+++` headers are not lines. A failed read leaves
  0/0 rather than refusing the summary.
- **The summary is written after `merged`.** `_merged` writes the `merged` reading first, then the
  summary; `_answer_merged` sends both again on a replay and the two request ids absorb the repeat.
- **Both cost edges are best effort, and a loss is visible.** `COST_EDGE_FAILURES = (FactoryError,
  OSError, LookupError)`: an unregistered handler, a full disk or an unreadable store logs and the move
  or merge still lands. A reading that cannot be written opens the health problem `cost:<story-id>`,
  closed by the next reading that lands. The grading, merging and merged replay paths ask the store
  whether their move wrote a reading and re-issue the command when it did not, so a crash costs one
  window at most.
- **A Dev Agent session names its Story.** `_record_start` writes `story_id` from the launch command
  and omits the key for every shared Role, so `story_sessions` can leave out a Dev session that built an
  earlier Story in the same Lab — without it, a later Story would inherit that session's counter.
- **Three additive design clauses wait for the User.** `P_COST_READING` gains the two cache counts,
  `budget.json` gains `history`, and `RecordRunCostCommand` gains `request_id`; `designs/` stays
  unedited and `sprint-change-proposal-2026-11-07-epic-7-1-cost.md` records the exact changes. The
  shipped schema copy carries the two sub-schemas, and `test_schemas.py` holds them verbatim against a
  constant with every other byte equal to the design until the proposal lands.

## Verification

**Gates**, run over the working tree on `feat/7-1-story-cost`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1032 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5378 passed, 0 failed (4 m 40 s, verifier re-run) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Targeted suites.** 59 tests in the metering, rule and transcript suites below, plus five delivery-side
cases (`test_should_write_a_reading_for_grading_merging_and_merged_…`, the two replay-reading cases,
`test_should_write_a_reading_when_the_story_hands_back_to_the_lab`, and
`test_should_write_one_cost_summary_when_the_story_merges`), the two `SumMetersUseCase` history cases,
85 `test_schemas` cases that hold every shipped copy to its design, and the launch-handler and
`set_run_state` command-list assertions.

| Suite | Tests |
| --- | --- |
| `shared/domain/rules/test_cost_windows.py` | 7 |
| `shared/domain/rules/test_shared_overhead.py` | 6 |
| `shared/domain/rules/test_review_split.py` | 9 |
| `shared/domain/rules/test_change_size.py` | 3 |
| `shared/api/impl/test_claude_transcript_api.py` | 5 |
| `modules/metering/usecases/test_cost_inputs.py` | 3 |
| `modules/metering/usecases/test_record_run_cost_usecase.py` | 9 |
| `modules/metering/usecases/test_summarize_story_cost_usecase.py` | 17 |

**Mutation proofs**, round 2. Each mutation was applied to the working copy, the named tests were run,
and the file was restored with its sha256 checked. B1 to B3 hold the round-1 defects shut; B4 to B6
cover the reading's other round-2 rules.

| Id | Seam mutated | Failing tests |
| --- | --- | --- |
| B1 | `summarize_story_cost_usecase.py:222` `_from_zero` forced to `return False` | `test_should_count_a_new_session_from_zero_when_it_starts_after_the_storys_first_reading` (1) |
| B2 | `execute_request_usecase.py:1469` hand-back `self._cost(…)` removed | `test_should_write_a_reading_when_the_story_hands_back_to_the_lab` (1) |
| B3 | `summarize_story_cost_usecase.py:188` `_step_share` returns the whole delta | `test_should_split_the_review_lead_by_subagent_tokens…`, `test_should_split_the_review_lead_equally…`, `test_should_not_split_a_solo_review_step…`, `test_should_charge_nothing_to_a_story_that_never_reviewed` (4) |
| B4 | `record_run_cost_usecase.py:60` `self._open_problem(…)` replaced by `pass` | `test_should_open_a_health_problem_when_the_reading_is_not_written` (1) |
| B5 | `cost_inputs.py:67` the `newest_starts` dedupe removed | `test_should_keep_one_start_per_session_when_a_resume_wrote_a_second_one`, `test_should_name_each_session_once_when_a_resume_wrote_a_second_start` (2) |
| B6 | `launch_session_handler.py:240` the `story_id` field removed | `test_should_record_the_story_a_dev_agent_builds_when_the_launch_names_one` (1) |

Round 1 left six mutations caught, each restored: the reading site (12 tests), the drop rule, the
summary total, the cache fields, the overlap split (4 tests), the overhead remainder.

**AC → seam → test.** The named-test table under Tasks & Acceptance holds the full list; this table maps
each acceptance criterion to the test that fails when its seam is broken.

| AC | Seam | Proving test | Falsified by |
| --- | --- | --- | --- |
| 1 | reading at every move | `test_should_write_one_cost_reading_when_a_run_state_moves`; `test_should_write_a_reading_for_grading_merging_and_merged…`; `test_should_write_a_reading_when_the_story_hands_back_to_the_lab`; `test_should_retake_the_grading_reading…` | round 1 site removal; B2 |
| 1 | from zero and resume | `test_should_count_a_new_session_from_zero…`; `test_should_keep_the_counter_when_a_resume…` | B1, B5 |
| 1 | drop rule | `test_should_start_a_new_baseline_when_a_session_reading_drops` | round 1 |
| 1 | cache counts | `test_should_keep_cache_tokens…`; `test_should_omit_cache_tokens…` | round 1 |
| 1 | Review Lead step split | `test_should_split_the_review_lead_by_subagent_tokens…`; `…equally…`; `…solo_review_step…`; `…never_reviewed` | B3 |
| 1 | session pick | `test_should_leave_out_a_dev_session_of_another_story…` | round 2 |
| 1 | overhead split and remainder | `test_should_split_a_days_shared_cost…`; `…remainder…`; `…two_shares_to_the_day_total…` | round 1 |
| 1 | health problem | `test_should_open_a_health_problem…`; `test_should_close_the_health_problem…` | B4 |
| 2 | summary and fields | `test_should_write_one_cost_summary…`; `…sum_each_role…`; `…profile…`; `…lines…`; `…files…`; `…kind…` | round 1 |
| 2 | replay | `test_should_return_the_first_summary_when_the_merge_replays` | round 1 |
| 2 | history upsert and prune | `test_should_keep_the_day_total…`; `test_should_drop_a_day_older_than_the_retention…` | round 1 |

**UAT**, cases in `tests/uat/test-plan.md`; the run itself is the leader's on `factory-lab`.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.1-01` | AC 1: a claim and a Dev Agent's `building` move each write one `cost.reading` keyed by the move, naming the Dev Agent, the App Validator and the Review Lead, with the two cache counts on the Dev entry | PASS 2026-11-07-08 (VM, run `tests/uat/run/2026-11-07-08/`), 14/14 checks |
| `TC-7.1-02` | AC 2 + AC 1's drop rule: one summary at the merge, `dev=3.5` after a dropped reading restarts the baseline, the Profiles, the change size from the branch point, the kind, and the replay writing no second summary | PASS 2026-11-07 (`2026-11-07-10`, 16/16)|
| AC 1, overlap split | the Review Lead's step split by two reviewer subagent transcripts | BLOCKED — the stand-in `gh` runs no reviewer subagent, so no harness writes two overlapping `subagents/agent-*.jsonl` files |
| AC 1, shared overhead | one day's shared-Role cost split across two active Stories | BLOCKED — the stand-in `gh` seeds one graded Story per home, so no harness lands two Story merges on one local day |

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | R1-1 | "From zero" compared the session's own first reading, so the flag was always false and a Dev Agent's first reading was dropped | Compares the session's first start with the Story's earliest reading; `first_started` reads every start | `summarize_story_cost_usecase.py:130`, `:143`, `:215`; `cost_inputs.py:77`; tests `test_summarize_story_cost_usecase.py:382`, `:419` |
| 1 | R1-2 | The hand-back reading site had no test; deleting the call left 245 delivery tests green | `_cost(… CLAIMED …)` has a case | `execute_request_usecase.py:1469`; test `test_execute_request_usecase.py:5379` |
| 1 | R1-3 | The Review Lead's lump delta was split again after an overlap, so a solo step paid for another Story's review | One step per pair of readings; only the Stories reviewing across that step split it | `summarize_story_cost_usecase.py:153`, `:178`; tests `test_summarize_story_cost_usecase.py:465`, `:492`, `:513` |
| 1 | R1-4 | The Profile of a Role came from the newest session of that Role anywhere, not this Story's | `_profiles` filters `story_sessions` for the Story and Lab | `summarize_story_cost_usecase.py:288`; test `test_summarize_story_cost_usecase.py:538` |
| 1 | R1-5 | The proposal carries three design clauses; the spec said two | Spec names all three: schema, `history`, command payload | `spec-7-1-story-cost.md:139` |
| 1 | R1-6 | `TC-7.1-02` expected two changed files; the seed adds three (`spec-7-1-cost.md`, `sprint-status.yaml`, `runtime/cost.py`) | The expectation is `size True 3` | `tests/uat/testcases/TC-7.1-02-the-merge-writes-one-summary-after-a-drop.md:205` |
| 1 | R1-7 | A crash between a move and its reading left that window unread, and the `_converge` path wrote none | `_ensure_reading` re-issues on the grading, merging and merged replay paths; a failed write opens `cost:<story-id>` | `execute_request_usecase.py:414`, `:1177`, `:1204`, `:1264`; `record_run_cost_usecase.py:59`, `:118`; tests `test_execute_request_usecase.py:5396`, `:5410`, `test_record_run_cost_usecase.py:253`, `:271` |
| 1 | R1-8 | A resumed session was counted twice, and a Dev session could inherit an earlier Story's counter | `newest_starts` keeps one start per session id; the launch records `story_id` so `story_sessions` can leave the earlier Story out | `cost_inputs.py:67`, `:89`; `launch_session_handler.py:240`; tests `test_cost_inputs.py:41`, `:57`, `:71`, `test_launch_session_handler.py:232`, `test_record_run_cost_usecase.py:196` |
| 1 | R1-9 | The design correction compared by key deletion, which could drift from the shipped bytes | The correction is a verbatim block pair; every other byte must equal the design; 85 `test_schemas` cases collect | `test_schemas.py:18`, `:80` |
| 2 | V2-1 | Both UAT cases appended seeds after the runner cached its write journal. `FileWriteJournal` caches the paths in memory, so the append was invisible and a `loop` publishing pass could reject or move the seeded `sessions.jsonl`, `state.jsonl`, `grades.jsonl` and `cost.jsonl` within 60 s | Fixed in round 3: both cases append their `.factory` seed paths, then restart the runner with `start-harness.sh` (no `fresh`); the new process reads the journal afresh and its three `exit=0` lines are asserted. `TC-7.1-01` now journals its three session logs | `file_write_journal.py:43`; `commit_state_usecase.py:45`; `TC-7.1-01-…md:108`, `:114`; `TC-7.1-02-…md:134`, `:164` |
| 2 | V2-2 | **Open.** "Two summaries of one day add up to that day's total" holds only when no Story joins the day after the first summary: a later move grows today's denominator, so earlier shares are not rebased | The two tests seed both Stories' moves before both summaries; a Story that moves mid-day makes the shares over-count | `summarize_story_cost_usecase.py:249`; tests `test_summarize_story_cost_usecase.py:598`, `:611` |
| 2 | V2-3 | Reading entries order by session start, then session id (`newest_starts`), not by Agent as the I/O matrix and `TC-7.1-01` asserted. The old assertion passed only because the three seeds shared a time and their ids happened to sort dev < validator < review-lead | Fixed in round 3: the case sorts entries by `agent_id` and prints `agent=cost` and `agent=write/recache` pairs, so order is not asserted; the matrix row says "in no set order" | `cost_inputs.py:67`; `spec-7-1-story-cost.md:54`; `TC-7.1-01-…md:146` |
| 2 | V2-4 | The Never clause said no cost write on the `_converge` repair path, but `_ensure_reading` takes a reading there when a crash lost it | Closed 2026-11-08: the clause names the exception — `_ensure_reading` re-issues a lost reading under the move's own key, one key and never a new one | `spec-7-1-story-cost.md:47`; `execute_request_usecase.py:414` |
| 2 | V2-5 | `test_should_read_every_pending_correction_block_as_json` parsed each design document, not the block pair it names, so it did not check the blocks | Closed 2026-11-08: a block is a verbatim slice, not a document, so no wrapper parses it alone. The renamed `test_should_read_the_corrected_document_as_json_when_a_pending_correction_is_declared` holds each block to one occurrence in its own file and parses the corrected and shipped bodies | `test_schemas.py:102` |
| 2 | V2-6 | **Open.** No UAT case observes the health problem `cost:<story-id>` or the resume dedupe; both have unit tests only | A case would need an unwritable cost path and a real resume | `record_run_cost_usecase.py:118`; `test_record_run_cost_usecase.py:196`, `:253` |
| 3 | C1 | `TC-7.1-02`'s seed wrapped `sha` in `pathlib.Path`, then sliced it (`sha[:12]`), raising `TypeError`; the run seeded nothing and the merge answered `CF502` | `sha = sys.argv[3]`; replayed in a scratch repo, the seed exits 0 and writes 1 state, 1 grade, 4 readings and 3 session records | `tests/uat/testcases/TC-7.1-02-…md:68`; run `tests/uat/run/2026-11-07-08/summary.md:99` |
| 3 | C2 | The same seed's `grade.pr` omitted `base_sha`, which `P_GRADE_PR` requires; the record read fine but no schema accepted it (RETRO-5-04 class 1) | `BASE_SHA=$(git … origin/staging)` passed as the fourth argument and written; all nine seeded records now pass the shipped schemas. The same omission is in `TC-5.7-01`, reported only | `tests/uat/testcases/TC-7.1-02-…md:64`, `:80`; `TC-5.7-01-a-gold-pr-merges-at-the-graded-sha.md:74` |
| 3 | C3 | The replay leg resent the merge request id, so the runner answered from its request record and the expected `PR 51 was already merged` line could never print | Block 3's id ends `:replay`, the shape `TC-6.3-02:159` uses; the assertion is kept. Offline: the same-id test returns the first answer, the fresh-id test answers `PR {PR} was already merged` | `tests/uat/testcases/TC-7.1-02-…md:225` |
