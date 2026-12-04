---
id: '9.12'
title: 'Gates judge the real thing'
status: 'done'
epic: '9'
review_loop_iteration: 1
baseline_commit: '67de6ed'
deferred:
  - summary: '`shared-domain.md`''s `risk_flags` row now names RD-8 and `stories[].dependencies` (clause 18, `f813162`); the entity field itself is carried by the plan schema and the code, and that design row does not enumerate entity fields.'
    owner: 'Architect — design clause 18 (landed)'
  - summary: 'The live court leg is `TC-9.12-01`, NOT RUN: the case is drivable with the court harness on `factory-lab`, and this build started no court.'
    owner: 'Story 9.12 case owner — live court run'
  - summary: 'The DM item''s `ref` is `pr:<n>:sha:<sha>` when the move names a PR, else `sha:<sha>`: the use case holds no check-run URL. The `detail` carries the SHA and the PR number.'
    owner: 'Story 9.12 builder (accepted)'
  - summary: 'A product CI `output.summary` may be 64 KB; `capped_tail` keeps its last 10 lines and 1000 characters when the refusal is built, so `CF304` and `inbox.item.detail` stay readable and under 4000.'
    owner: 'Story 9.12 builder (accepted)'
  - summary: 'Reading the measured value from stdout only changes a check whose tool prints its number on stderr. The two preset `zero` tools that write diagnostics there are `go vet` and `golangci-lint`; a `zero` failure still prefers stderr, so only `go vet` is exercised here.'
    owner: 'Story 9.12 builder (accepted; quality preset unchanged)'
  - summary: 'A Story that has Holdout Scenarios can still pass `CF304` on a criterion record: the gate cannot know the plan''s planned Scenario set. Recorded as the Story 5.6 follow-up (T14).'
    owner: 'Story 5.6 owner'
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
| 2 | `apps/test_quality_app.py` — `test_should_read_the_value_from_stdout_when_stderr_holds_a_number`, `test_should_fail_when_stdout_holds_no_number_and_stderr_does`, `test_should_name_the_stderr_line_when_a_zero_check_fails`, `test_should_carry_stdout_then_stderr_in_the_summary_when_a_measured_check_fails`, `test_should_carry_stdout_then_stderr_in_the_summary_when_a_zero_check_fails` |
| 3 | `shared/domain/rules/test_risk_flags.py` — `test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies`, `test_should_raise_one_when_the_package_is_not_listed`, `test_should_still_flag_a_major_upgrade_when_the_package_is_planned`; `shared/files/repositories/test_yaml_plan_repository.py` — the `dependencies` assertions in `test_should_load_both_flows_in_one_order_when_the_plan_is_valid`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package`, `test_should_raise_the_dependency_flag_when_the_plan_does_not_name_the_package` |
| 4 | `shared/domain/rules/test_retro_pr_only.py` — `test_should_accept_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document`; `modules/delivery/usecases/test_execute_request_usecase.py` — `test_should_merge_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document`, `test_should_say_the_head_drops_sprint_status_when_a_retro_pr_deletes_it` |
| 5 | `shared/domain/rules/test_review_packet.py` — `test_should_name_the_failing_checks_summary_and_tail_when_the_review_gate_refuses`, `test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes`; `shared/domain/rules/test_quality_contract.py` — `test_should_cap_the_summary_at_the_last_ten_lines_when_a_check_fails`; `shared/api/impl/test_github_gh_api.py` — `test_should_read_the_check_summary_when_the_run_reported_one`, `test_should_read_the_title_when_the_check_summary_is_empty`, `test_should_strip_the_html_when_the_check_summary_holds_tags`; `modules/story/usecases/test_set_run_state_usecase.py` — `test_should_write_one_detail_item_to_the_dm_when_the_review_gate_refuses`, `test_should_write_one_item_when_the_same_review_is_refused_twice`, `test_should_answer_cf304_when_the_dm_inbox_cannot_be_read`, `test_should_write_one_item_at_each_head_when_the_review_is_refused_twice`, `test_should_cap_the_dm_detail_when_the_check_summary_is_sixty_four_kilobytes` |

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
  stderr (where `go vet` writes), then stdout, and its exit code still decides. The carried tail holds
  stdout then stderr, so neither stream's error line is lost.
- **Planned packages.** `Story.dependencies` is parsed from `stories[].dependencies` with a default `()`.
  `dependency_flags(manifests, planned)` is silent for a name in `planned`; a new name outside it is
  `unplanned-dependency`, and a major upgrade of a planned name is still `major-upgrade`. The grade reads the
  Story's list through `_planned`, which answers `()` when the plan cannot be read: the grade already fails
  closed on that plan earlier, so the fallback never silently drops a real flag on a successful read.
- **Retro.** `retro_pr_only` refuses `sprint-status.yaml` only when the PR changed it and the head no longer
  holds it; a quick unit with no such file passes. The merge path names that case `its head drops
  <path>`; any other refusal keeps the `changes <path>` sentence.
- **CF304 and the DM.** `CheckRun.summary` reads `output.summary`, or `output.title` when the summary is
  empty, with HTML tags stripped and entities decoded at the read. `CheckVerdict.tail` carries the capped
  output of a failed command (`CHECK_TAIL_LINES` 10, `CHECK_TAIL_CHARS` 1000) and `check_run_body` posts it
  as `output.summary`, so the Factory's own red check names its cause when read back. `_not_passing`
  appends the capped summary to the check line. On every `CF304` the `reviewing` move writes one `health`
  inbox item for the Delivery Manager, keyed `runner:review-blocked:<story>:<sha>`, with `detail` holding
  `PR <n> at <sha>` then the same refusal text, cut at `DETAIL_LIMIT` 4000. The lookup, the record build
  and the append all sit in one guard, so a broken inbox never hides the refusal. A repeated review at the
  same head finds the key and writes nothing; another head writes its own item.
- **Length cap.** A CI summary can be 64 KB. The tail is capped once in `check_run_body` and again when the
  refusal is built, so `CF304` stays one readable sentence and `inbox.item.detail` stays under its 4000
  limit. `CF304` keeps its code and no new row was added.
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

**UAT:** `TC-9.12-01` is **NOT RUN**. The case is drivable with the court harness on `factory-lab`; this
build wrote it and started no court, and it touched no `tests/uat/run/` folder.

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

## Review Triage Log

| Finding | Verdict | Evidence |
| --- | --- | --- |
| (filled by the review phase) | | |
