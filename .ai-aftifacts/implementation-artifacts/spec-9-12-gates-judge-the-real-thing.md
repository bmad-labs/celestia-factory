---
id: '9.12'
title: 'Gates judge the real thing'
status: 'done'
epic: '9'
review_loop_iteration: 4
baseline_commit: '67de6ed'
deferred:
  - summary: '`shared-domain.md`''s `risk_flags` row now names RD-8 and `stories[].dependencies` (clause 18, `f813162`); the entity field itself is carried by the plan schema and the code, and that design row does not enumerate entity fields.'
    owner: 'Architect — design clause 18 (landed)'
  - summary: 'The live court leg is `TC-9.12-01`, NOT RUN: it needs a live court on `factory-lab`, and this build started no court.'
    owner: 'Story 9.12 case owner — live court run'
  - summary: 'The DM item''s `ref` is `pr:<n>:sha:<sha>` when the move names a PR, else `sha:<sha>`: the use case holds no check-run URL. The `detail` carries the SHA and the PR number.'
    owner: 'Story 9.12 builder (accepted)'
  - summary: 'A product CI `output.summary` may be 64 KB; each failed check line keeps its first 200 and last 800 characters, and the whole refusal is bounded at 4000, so `CF304` and `inbox.item.detail` stay readable and under 4000.'
    owner: 'Story 9.12 builder (accepted)'
  - summary: 'Reading the measured value from stdout only changes a check whose tool prints its number on stderr. The two preset `zero` tools that write diagnostics there are `go vet` and `golangci-lint`; a `zero` failure still prefers stderr, so only `go vet` is exercised here.'
    owner: 'Story 9.12 builder (accepted; quality preset unchanged)'
  - summary: 'A Story that has Holdout Scenarios can still pass `CF304` on a criterion record: the gate cannot know the plan''s planned Scenario set. Recorded as the Story 5.6 follow-up (T14, S11).'
    owner: 'Story 5.6 owner'
  - summary: 'The `agent.holdout.result` request catalog still lists `criterion` beside `staging`; the rule refuses that pair with `CF101`, but the catalog narrows only when the design owner lands the change (S10).'
    owner: 'Architect — RPC request catalog (not scheduled)'
---

# 9.12 Gates judge the real thing

Source: `epics.md:2481-2504`. Requirements: FR-9, FR-31, FR-33, NFR-5. Capability: CAP-12
(`.ai-aftifacts/specs/spec-factory-reliability/SPEC.md:157-166`). Findings J16, J17, J21, J22, J23, J25;
RD-8. Approved plan: `plan-9-12.md`.

As the User,
I want every gate to decide on the fact it names,
So that no Story is stopped or passed by a mistake in the gate (FR-9, FR-31, FR-33, NFR-5).

## Story

Five gates read a proxy instead of the fact. `agent.holdout.result` accepted a Scenario id only, so a Story
no Holdout Scenario covers could never reach review (J16, J17). `quality_app` merged stdout and stderr, so a
number a tool wrote to stderr could become the measured value (J21). `dependency_flags` flagged every added
package, although the plan schema already carried `stories[].dependencies` (J23, RD-8). `retro_pr_only`
refused every quick-flow Retro PR because a quick unit has no `sprint-status.yaml` at all (J25). And
`CheckRun` kept no output, so `CF304` named a red check without its cause (J22).

The leader settled the open points before code: `holdout.result` already allows `criterion`; `inbox.item.detail`
exists in the shipped schema; `CheckRun` gains the check summary from `output.title`/`output.summary`; `Story`
gains `dependencies`; `CF304` keeps its code and one-sentence shape with the detail appended. No new error
code.

## Acceptance Criteria

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | a Story no Holdout Scenario covers, and the App Validator records each proven criterion with `criterion` | the runner accepts them, and the `reviewing` move passes on them | `epics.md:2485-2487` |
| 2 | a Quality Contract command that prints a number on stderr | the check's value is the last number on stdout | `epics.md:2489-2490` |
| 3 | a Story whose `dependencies` in `factory-plan.yaml` name a package | adding that package raises no risk flag, and a package outside the list does | `epics.md:2492-2493` |
| 4 | a quick-flow Retro PR that adds only `RETROSPECTIVE.md` | it merges on the Review Lead's verdict | `epics.md:2495-2496` |
| 5 | a red CI check | the `CF304` refusal and the Delivery Manager's inbox item carry the check's summary and the last lines of its output | `epics.md:2498-2499` |

## AC to test

| AC | Test |
| --- | --- |
| 1 | `modules/story/usecases/test_record_holdout_result_usecase.py` — `test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario`, `test_should_accept_a_criterion_result_when_the_target_is_story`, `test_should_refuse_cf101_when_a_staging_result_names_a_criterion`, `test_should_refuse_cf101_when_a_result_names_both_a_scenario_and_a_criterion`, `test_should_refuse_cf101_when_a_result_names_neither_a_scenario_nor_a_criterion`; `shared/domain/rules/test_review_packet.py` — `test_should_pass_the_review_gate_when_the_only_record_is_a_proven_criterion_at_sha`, `test_should_name_the_failed_criterion_when_one_fails_at_sha`, `test_should_show_the_criterion_lines_when_the_packet_is_built`, `test_should_keep_a_scenario_and_a_criterion_apart_when_their_ids_match`; `modules/story/usecases/test_set_run_state_usecase.py` — `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` |
| 2 | `apps/test_quality_app.py` — `test_should_read_the_value_from_stdout_when_stderr_holds_a_number`, `test_should_fail_when_stdout_holds_no_number_and_stderr_does`, `test_should_name_the_stderr_line_when_a_zero_check_fails`, `test_should_carry_stdout_then_stderr_in_the_summary_when_a_measured_check_fails`, `test_should_carry_stdout_then_stderr_in_the_summary_when_a_zero_check_fails`, `test_should_attach_the_output_tail_when_a_measured_check_fails`, `test_should_keep_the_stdout_error_when_ten_stderr_lines_follow_it` |
| 3 | `shared/domain/rules/test_risk_flags.py` — `test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies`, `test_should_raise_one_when_the_package_is_not_listed`, `test_should_still_flag_a_major_upgrade_when_the_package_is_planned`, `test_should_match_a_planned_package_case_insensitively`, `test_should_match_a_planned_package_across_an_underscore_and_a_hyphen`, `test_should_keep_a_dot_distinct_when_the_plan_names_a_hyphen`; `shared/files/repositories/test_yaml_plan_repository.py` — the `dependencies` assertions in `test_should_load_both_flows_in_one_order_when_the_plan_is_valid`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package`, `test_should_raise_the_dependency_flag_when_the_plan_does_not_name_the_package` |
| 4 | `shared/domain/rules/test_retro_pr_only.py` — `test_should_accept_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_merge_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document`, `test_should_say_the_head_drops_sprint_status_when_a_retro_pr_deletes_it` |
| 5 | `shared/domain/rules/test_review_packet.py` — `test_should_name_the_failing_checks_summary_and_tail_when_the_review_gate_refuses`, `test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes`, `test_should_cap_the_whole_refusal_when_six_checks_fail`, `test_should_keep_the_check_name_and_both_ends_when_the_summary_is_one_long_line`, `test_should_read_only_the_newest_attempt_when_an_old_failure_has_a_green_retry`, `test_should_read_the_newest_attempt_when_the_green_run_is_listed_first`; `shared/domain/rules/test_pr_grade.py` — `test_should_pass_a_retried_check_when_its_newer_attempt_is_green`; `shared/domain/rules/test_quality_contract.py` — `test_should_cap_the_summary_at_the_last_ten_lines_when_a_check_fails`; `shared/api/impl/test_github_gh_api.py` — `test_should_read_the_check_summary_when_the_run_reported_one`, `test_should_read_the_title_when_the_check_summary_is_empty`, `test_should_strip_the_html_when_the_check_summary_holds_tags`, `test_should_strip_an_escaped_tag_when_the_check_summary_holds_one`, `test_should_keep_angle_bracket_output_when_it_is_not_a_tag`, `test_should_strip_each_embedded_tag_when_the_check_summary_holds_one`; `shared/domain/rules/test_health_digest.py` — `test_should_report_nothing_when_a_failed_staging_check_has_a_newer_green_attempt`; `shared/domain/rules/test_lesson_evidence.py` — `test_should_pass_when_a_failed_check_has_a_newer_green_attempt`; `modules/talk/usecases/test_read_inbox_usecase.py` — `test_should_return_the_detail_when_a_dm_item_carries_one`, `test_should_leave_the_detail_out_when_the_item_holds_none`; `modules/story/usecases/test_set_run_state_usecase.py` — `test_should_write_one_detail_item_to_the_dm_when_the_review_gate_refuses`, `test_should_write_one_item_when_the_same_review_is_refused_twice`, `test_should_answer_cf304_when_the_dm_inbox_cannot_be_read`, `test_should_write_one_item_at_each_head_when_the_review_is_refused_twice`, `test_should_cap_the_dm_detail_when_the_check_summary_is_sixty_four_kilobytes`, `test_should_slice_the_dm_detail_at_the_item_limit_when_the_refusal_is_long`, `test_should_keep_stdout_lines_when_stderr_lines_follow_them_in_cf304`, `test_should_keep_the_check_name_and_both_ends_in_the_dm_detail_when_the_summary_is_one_line`, `test_should_write_a_second_item_when_the_refusal_changes_at_one_head` |

## Implementation Notes

- **Criterion record.** `HoldoutResultRequest` carries `sha`, `result` and exactly one of `scenario_id` and
  `criterion`; both or neither is `CF101` with the sentence `scenario_id and criterion: a result names
  exactly one of the two`. `RecordHoldoutResultUseCase._fields` writes the key the request named, so every
  existing Scenario record is byte-identical. The schema, `designs/README.md:108` and the RPC doc already
  allowed `criterion`; no design change was needed.
- **Gate.** `holdout_results` keys by `(kind, id)`, so a Scenario and a criterion that share an id stay
  apart, and keeps each record's kind in a `HoldoutOutcome`. A failed criterion reads `Holdout criterion
  1-2-3 failed at <sha>`; a Scenario keeps its old sentence. The packet prints `criterion 1-2-3: pass`
  beside `HS-07: pass`. An empty review names both remedies: "record the Holdout or criterion result your
  Story needs". `pr_grade` reads the new outcome's `.result`.
- **Stdout only.** `quality_app._run` returns `(exit_code, stdout, stderr)`. A measured check reads
  `last_number(stdout)`; a `no-new` base reads the base stdout. A `zero` check's failure reason prefers
  stderr (where `go vet` writes), then stdout, and its exit code still decides. Every rule's failure
  carries the command's output tail when there is one, capped per stream (`CHECK_TAIL_LINES` 10,
  `CHECK_TAIL_CHARS` 1000), stdout first, so stderr cannot push stdout's error out.
- **Planned packages.** `Story.dependencies` is parsed from `stories[].dependencies` with a default `()`.
  `dependency_flags(manifests, planned)` is silent for a name in `planned`; a new name outside it is
  `unplanned-dependency`, and a major upgrade of a planned name is still `major-upgrade`. Both sides are
  compared as npm and Go compare them: case-folded, with runs of `-` and `_` as one `-`, so `PyYAML`
  matches `pyyaml` and `zope_interface` matches `zope-interface`; a dot stays distinct, so `a.b` is not
  `a-b`. The grade reads the Story's list through
  `_planned`, which answers `()` when the plan cannot be read: the grade already fails closed on that plan
  earlier, so the fallback never silently drops a real flag on a successful read.
- **Retro.** `retro_pr_only` refuses `sprint-status.yaml` only when the PR changed it and the head no longer
  holds it; a quick unit with no such file passes. The merge path names that case `its head drops
  <path>`; any other refusal keeps the `changes <path>` sentence.
- **CF304 and the DM.** `CheckRun.summary` reads `output.summary`, or `output.title` when the summary is
  empty. Entities are decoded first and only real tag names are then stripped, including `iframe`, `svg`
  and `object`, so an escaped `<script>` is removed while `<nil>` and `Vec<String>` stay. The gate, the
  packet, the `staging-failing` health check and the lesson evidence read only the newest attempt per
  check name, by the highest `CheckRun.id`, so a retried green run is not blocked by an old red one.
  `CheckVerdict.tail` carries the capped output of a failed command and `check_run_body` posts it as
  `output.summary`, so the Factory's own red check names its cause when read back. `_not_passing` appends
  each failed check's summary and tail without a second cut, and the whole refusal is bounded at
  `REFUSAL_LIMIT` 4000; a cut ends with `… and N more checks`. On every `CF304` the `reviewing` move
  writes one `health` inbox item for the Delivery Manager, keyed
  `runner:review-blocked:<story>:<sha>:<refusal digest>`, with `detail` holding `PR <n> at <sha>` then the
  same refusal text, sliced at `DETAIL_LIMIT` 4000. The digest makes a changed refusal at one head a new
  item. The lookup, the record build and the append all sit in one guard, so a broken inbox never hides
  the refusal. `agent.inbox` presents `detail` beside `summary`. A repeated review with the same refusal
  finds the key and writes nothing.
- **Length cap.** A CI summary can be 64 KB. A failed command's posted tail is capped per stream in
  `check_run_body`, each failed check line keeps its first 200 and last 800 characters, and the whole
  refusal is bounded at `REFUSAL_LIMIT` 4000. `CF304` stays one readable sentence, names the check, and
  `inbox.item.detail` stays under its 4000 limit. `CF304` keeps its code and no new row was added.
- **Skill.** `skills/factory-validator/SKILL.md` now teaches the `criterion` record beside the Scenario one,
  and that exactly one of the two is sent.

## Verification

Branch `feat/9-12-gates-judge-the-real-thing`, from `main` at `67de6ed`.

**Red before the fix.** The first test was written and run against the pre-change tree:

```text
FAILED runtime/celestia/modules/story/usecases/test_record_holdout_result_usecase.py::test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario
E       celestia.utils.factory_error.FactoryError: scenario_id: a result names its scenario_id
```

It failed at `holdout_result_request.py:56`, where `criterion` was not a field. The other new tests were
then written against the change; the AC-2 stdout case would have read the stderr number under the old merged
stream, and the AC-4 quick-unit case failed under the old `sprint-status.yaml` check.

**Commands (full suite, after the fix):**

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | 6166 passed, 0 failed (reviewed head `56060a6`) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**AC result:**

| AC | Result |
| --- | --- |
| 9.12-1 | PASS — a `criterion` record is written with no `scenario_id`, both/neither is `CF101`, the gate passes on it, a failed criterion is named, and the packet prints the criterion line |
| 9.12-2 | PASS — the measured value is stdout's last number; stderr-only prints `no result`; a `zero` failure still reads the stderr line |
| 9.12-3 | PASS — a planned package raises nothing, an unplanned one raises one flag, and a planned major upgrade still flags |
| 9.12-4 | PASS — a quick unit's Retro PR merges on the verdict, and only a real `sprint-status.yaml` deletion is refused with the drop sentence |
| 9.12-5 | PASS — `CF304` names the check summary and tail, the check body carries the capped tail, and one `health` DM item per Story/SHA holds the same detail |

**UAT:** `TC-9.12-01` is **NOT RUN**. It needs a live court on `factory-lab`; this build wrote it, started
no court, and touched no `tests/uat/run/` folder.

**Not proven:** the live court path (a real Validator recording a criterion, a real red CI summary read back
from GitHub, a real quick-unit Retro merge), and a real `go vet` run in the guest.

## Fix round 1

`triage-9-12-r1.md`: T1–T7 and T9–T13 fixed. T8 stays the case owner's command fix, and T14 is accepted
and recorded with the Story 5.6 owner.

| Row | Fix | Revert proof |
| --- | --- | --- |
| T1 | Use-case tests grade a PR that adds `httpx` with a plan that lists it and one that does not | deleting `self._planned(story_id)` makes the planned test grade `silver` |
| T2 | A failed check's tail is stdout then stderr, capped | both-stream tests read only stderr under the old tail |
| T3 | `criterion` with `target: staging` is `CF101`, field named | the staging test writes a record under the old request |
| T4 | Lookup, item build and append sit in one guard | the unreadable-inbox test raises `OSError` instead of `CF304` |
| T5 | Empty review names the Holdout or criterion remedy; packet line names both | the exact-message tests fail on the old sentence |
| T6 | The refusal tail uses the same named cap; 64 KB tests at refusal and DM `detail` | the 64 KB refusal test measures past `CHECK_TAIL_CHARS` |
| T7 | `reviewing` passes on a criterion record in the use-case test | no packet line under the old gate |
| T8 | Case owner; no code change | — |
| T9 | Count recorded as 6,166 at the reviewed head | — |
| T10 | Every deferred row names an owner | — |
| T11 | One item per (Story, head); two-head test | one item under a key without the head |
| T12 | HTML tags stripped and entities decoded at the check read | the tag test reads the raw markup |
| T13 | Scenario and criterion keys keep their kind | the shared-id test passes the gate under one map |
| T14 | Recorded with the Story 5.6 owner | — |

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1137 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | 6179 passed, 0 failed |
| 4 `node --test` | 36 pass, 0 fail |

## Fix round 2

`triage-9-12-r2.md`: S1–S7 and S9 fixed. S8 is the leader's (`02bd2da`, the DM slice test is added under
S3). S10 and S11 are recorded.

| Row | Fix | Revert proof |
| --- | --- | --- |
| S1 | Every rule's failure carries the output tail, `min`/`max`/`no-new` included | `test_should_attach_the_output_tail_when_a_measured_check_fails` fails on the old branch |
| S2 | `agent.inbox` presents `detail` | `test_should_return_the_detail_when_a_dm_item_carries_one` fails when the presenter drops it |
| S3 | The whole refusal is cut at `REFUSAL_LIMIT` 4000; the DM slice is pinned | `test_should_cap_the_whole_refusal_when_six_checks_fail`, `test_should_slice_the_dm_detail_at_the_item_limit_when_six_checks_fail` fail without the cap |
| S4 | Package names are case-folded with `-`/`_`/`.` as one `-` | the two normalization tests flag a planned package byte-for-byte |
| S5 | Unescape, then strip only real tag names | the escaped-tag test keeps live `<script>` and the angle-bracket test loses `<nil>` under the old order |
| S6 | Newest attempt per check name by highest `CheckRun.id` | the retry tests fail while the old red run decides |
| S7 | Each stream capped on its own, stdout first | `test_should_keep_the_stdout_error_when_ten_stderr_lines_follow_it` fails on the joined cap |
| S8 | Leader's case fix; DM slice test added under S3 | — |
| S9 | The `NO_SCENARIO` test asserts the literal sentence | the literal differs from the constant's old text |
| S10 | Recorded with the design owner | deferred row |
| S11 | Recorded with the Story 5.6 owner | deferred row |

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1137 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | 6191 passed, 0 failed |
| 4 `node --test` | 36 pass, 0 fail |

## Fix round 3

`triage-9-12-r3.md`: R1–R9 fixed.

| Row | Fix | Revert proof |
| --- | --- | --- |
| R1 | The second tail cap in `_failure_line` is gone; the whole-refusal cap bounds it | `test_should_keep_stdout_lines_when_stderr_lines_follow_them_in_cf304` fails when the tail is re-capped from the end |
| R2 | `iframe`, `svg` and `object` join the stripped tag set; `<nil>`/`Vec<String>` stay | `test_should_strip_each_embedded_tag_when_the_check_summary_holds_one` |
| R3 | A cut refusal ends with `… and N more checks` | the six-check test asserts the marker; the 64 KB line keeps the check name and both ends |
| R4 | The DM key carries the refusal digest | `test_should_write_a_second_item_when_the_refusal_changes_at_one_head` |
| R5 | A reversed-list retry test | `test_should_read_the_newest_attempt_when_the_green_run_is_listed_first` |
| R6 | Case and `-`/`_` fold; `.` stays distinct | `test_should_match_a_planned_package_across_an_underscore_and_a_hyphen`, `test_should_keep_a_dot_distinct_when_the_plan_names_a_hyphen` |
| R7 | Newest attempt also in `staging-failing` and lesson evidence | `test_should_report_nothing_when_a_failed_staging_check_has_a_newer_green_attempt`, `test_should_pass_when_a_failed_check_has_a_newer_green_attempt` |
| R8 | `pr_grade` comment names the newest-attempt rule | — |
| R9 | The spec says the case needs a live court, not "drivable" | — |

| Gate | Result |
| --- | --- |
| 1 `ruff format --check` | 1137 files already formatted |
| 2 `ruff check` | All checks passed! |
| 3 `pytest` | 6202 passed, 0 failed |
| 4 `node --test` | 36 pass, 0 fail |

## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
| (filled by the review phase) | | |
