# Build report — Story 9.12: Gates judge the real thing

Branch `feat/9-12-gates-judge-the-real-thing`, from `main` at `67de6ed`. Baseline `67de6ed`.

## What shipped

- **AC1 criterion records.** `HoldoutResultRequest` takes exactly one of `scenario_id` and `criterion`; the
  use case writes the key it named. `review_packet.holdout_results` keys by either id, names a failed
  criterion as `Holdout criterion <id>`, and prints `criterion <id>: <result>` in the packet.
- **AC2 stdout only.** `quality_app._run` returns `(exit_code, stdout, stderr)`; a measured rule reads
  stdout's last number and a `no-new` base reads base stdout. A `zero` failure prefers stderr, then stdout.
- **AC3 planned packages.** `Story.dependencies` is parsed from `stories[].dependencies`;
  `dependency_flags(manifests, planned)` silences a planned package and flags only a name outside the list.
  `execute_request_usecase._planned` supplies the Story's list.
- **AC4 quick Retro.** `retro_pr_only` refuses `sprint-status.yaml` only when the PR changed it and the head
  dropped it; a quick unit with no such file passes. The merge message names that case as a dropped file.
- **AC5 CF304 detail.** `CheckRun.summary` reads `output.summary` (else `output.title`); a failed check's
  `CheckVerdict.tail` is the last 10 lines / 1000 characters, posted as the check-run summary.
  `review_refusal` appends it to the red check's line. A `CF304` on `reviewing` writes one `health` DM item
  keyed `runner:review-blocked:<story>:<sha>:<refusal digest>` with `detail` holding the PR, SHA and the
  same text.
- **Skill.** `skills/factory-validator/SKILL.md` teaches the `criterion` record beside the Scenario one.

## Red proof

The first test, run against the pre-change tree:

```text
FAILED runtime/celestia/modules/story/usecases/test_record_holdout_result_usecase.py::test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario
E       celestia.utils.factory_error.FactoryError: scenario_id: a result names its scenario_id
```

It failed at `holdout_result_request.py:56`: `criterion` was not a field. Each later AC test was written
against the fact it names; the stdout case reads the stderr number under the old merged stream, the
quick-unit case fails under the old `sprint-status.yaml` check, and the DM-item case fails with no item.

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `uv run --no-project --with ruff==0.17.3 ruff format --check` | 1137 files already formatted |
| 2 | `uv run --no-project --with ruff==0.17.3 ruff check` | All checks passed! |
| 3 | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | 6166 passed, 0 failed (reviewed head `56060a6`) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Targeted pre-gate run of the nine touched test files: 590 passed, 0 failed (before the sort-order fix in
one new packet test; after it, 21/21 in `test_review_packet.py`).

## Files

Code: `modules/story/models/requests/holdout_result_request.py`,
`modules/story/usecases/record_holdout_result_usecase.py`,
`modules/story/usecases/set_run_state_usecase.py`,
`modules/delivery/usecases/execute_request_usecase.py`,
`shared/domain/entities/story.py`, `shared/domain/rules/{pr_grade,quality_contract,retro_pr_only,review_packet,risk_flags}.py`,
`shared/domain/types/github_objects.py`, `shared/api/impl/github_gh_api.py`,
`shared/files/repositories/yaml_plan_repository.py`, `apps/quality_app.py`, `skills/factory-validator/SKILL.md`.

Tests: the eight planned files plus `shared/api/impl/test_github_gh_api.py` and
`shared/files/repositories/test_yaml_plan_repository.py`.

Story record: `spec-9-12-gates-judge-the-real-thing.md`. UAT: `TC-9.12-01` and its `test-plan.md` row.

## AC result

| AC | Result |
| --- | --- |
| 9.12-1 | PASS — criterion record, both/neither `CF101`, gate and packet |
| 9.12-2 | PASS — stdout value, stderr-only `no result`, `zero` reason from stderr |
| 9.12-3 | PASS — planned silent, unplanned flagged, planned major upgrade still flagged |
| 9.12-4 | PASS — quick-unit merge, real deletion refused with the drop sentence |
| 9.12-5 | PASS — summary+tail in `CF304`, capped check body, one DM item per Story/SHA |

## UAT

`TC-9.12-01` is **NOT RUN**: drivable with the court harness on `factory-lab`, not scheduled by this build.
No court ran and `tests/uat/run/` was not touched.

## Smell check (Fowler)

- **Duplicated Code** — `_packet_name` and `_holdout_name` both label a `HoldoutOutcome`. Accepted: one is
  the packet's one-line format (`HS-07`, `criterion 1-2-3`), the other is the refusal's sentence
  (`Holdout Scenario HS-07`), and merging them would put presentation branches in a shared helper.
- **Duplicated Code** — the two `_check_retro_paths` messages share the closing sentence. Accepted: each
  names a different cause, and a shared fragment would obscure which case the DM reads.
- **Primitive Obsession** — `detail` is a plain string in `_blocked`. Accepted: the schema types it as a
  string and there is one caller.

No smell introduced by the diff is left unfixed beyond the three accepted above.

## Not proven

The live court path: a real Validator recording a criterion, a real GitHub check summary read back, a real
quick-unit Retro merge, and a real `go vet` failure in the guest. Unit tests cover each decision.

## Fix round 1

`triage-9-12-r1.md`. Fixed T1–T7 and T9–T13. T8 is the case owner's command fix; T14 is accepted and
recorded with the Story 5.6 owner.

| Row | Fix | New test / revert proof |
| --- | --- | --- |
| T1 | The grade's plan→`dependency_flags` wiring is now tested | `test_should_raise_no_dependency_flag_when_the_plans_dependencies_name_the_package`, `test_should_raise_the_dependency_flag_when_the_plan_does_not_name_the_package`; deleting `self._planned(story_id)` makes the first grade `silver` |
| T2 | The failed check's tail is stdout then stderr, capped | `test_should_carry_stdout_then_stderr_in_the_summary_when_a_measured_check_fails`, `..._when_a_zero_check_fails` |
| T3 | `criterion` is refused unless `target: story` | `test_should_refuse_cf101_when_a_staging_result_names_a_criterion`, `test_should_accept_a_criterion_result_when_the_target_is_story` |
| T4 | Lookup, item build and append sit in one guard | `test_should_answer_cf304_when_the_dm_inbox_cannot_be_read` |
| T5 | Empty review names both remedies; the packet line does too | the exact-message rows in `test_review_packet.py` and `test_set_run_state_usecase.py` |
| T6 | The same named cap on the refusal tail; 64 KB end-to-end | `test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes`, `test_should_cap_the_dm_detail_when_the_check_summary_is_sixty_four_kilobytes` |
| T7 | `reviewing` on criterion records proved at the use case | `test_should_write_one_reviewing_move_when_the_only_result_is_a_criterion` |
| T8 | Case owner; no code change | — |
| T9 | Count recorded as 6,166 at the reviewed head | — |
| T10 | Every deferred row names an owner | — |
| T11 | One DM item per (Story, head) | `test_should_write_one_item_at_each_head_when_the_review_is_refused_twice` |
| T12 | HTML stripped and entities decoded at the check read | `test_should_strip_the_html_when_the_check_summary_holds_tags` |
| T13 | Scenario and criterion keys keep their kind | `test_should_keep_a_scenario_and_a_criterion_apart_when_their_ids_match` |
| T14 | Recorded with the Story 5.6 owner | deferred row in the Story record |

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | 6179 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Fix round 2

`triage-9-12-r2.md`. Fixed S1–S7 and S9. S8 is the leader's case fix (`02bd2da`); its DM slice test is
added under S3. S10 and S11 are recorded.

| Row | Fix | New test / revert proof |
| --- | --- | --- |
| S1 | A `min`/`max`/`no-new` failure carries the output tail | `test_should_attach_the_output_tail_when_a_measured_check_fails`; reverting the branch fails it |
| S2 | `InboxItem` and its answer carry `detail` | `test_should_return_the_detail_when_a_dm_item_carries_one`, `test_should_leave_the_detail_out_when_the_item_holds_none` |
| S3 | The whole `CF304` is cut at `REFUSAL_LIMIT` 4000 | `test_should_cap_the_whole_refusal_when_six_checks_fail`; `test_should_slice_the_dm_detail_at_the_item_limit_when_six_checks_fail` pins the slice |
| S4 | Package names compare case-folded with `-`/`_`/`.` equal | `test_should_match_a_planned_package_case_insensitively`, `test_should_match_a_planned_package_across_a_dot_and_a_hyphen` |
| S5 | Unescape first, then strip only real tag names | `test_should_strip_an_escaped_tag_when_the_check_summary_holds_one`, `test_should_keep_angle_bracket_output_when_it_is_not_a_tag` |
| S6 | Newest attempt per check name by highest `CheckRun.id` | `test_should_read_only_the_newest_attempt_when_an_old_failure_has_a_green_retry`, `test_should_pass_a_retried_check_when_its_newer_attempt_is_green` |
| S7 | Each stream capped on its own, stdout first | `test_should_keep_the_stdout_error_when_ten_stderr_lines_follow_it`; reverting the pair fails it |
| S8 | Leader's case fix; slice test added under S3 | — |
| S9 | `NO_SCENARIO` asserted as its literal sentence | `test_should_write_that_no_scenario_ran_when_the_story_has_no_holdout_at_the_sha` |
| S10 | Catalog `staging` + `criterion` recorded with the design owner | deferred row |
| S11 | Covered-Story criterion gap recorded with the Story 5.6 owner | deferred row |

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | 6191 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Fix round 3

`triage-9-12-r3.md`. Fixed R1–R9.

| Row | Fix | New test / revert proof |
| --- | --- | --- |
| R1 | The second tail cap in `review_packet._failure_line` is gone | `test_should_keep_stdout_lines_when_stderr_lines_follow_them_in_cf304`; re-capping from the end fails it |
| R2 | `iframe`, `svg` and `object` are stripped; `<nil>` and `Vec<String>` stay | `test_should_strip_each_embedded_tag_when_the_check_summary_holds_one` |
| R3 | A cut refusal ends with `… and N more checks` | `test_should_cap_the_whole_refusal_when_six_checks_fail`, `test_should_cap_the_refusal_when_the_check_summary_is_sixty_four_kilobytes` |
| R4 | The DM key carries the refusal digest | `test_should_write_a_second_item_when_the_refusal_changes_at_one_head` |
| R5 | A reversed-list retry test shows the id decides | `test_should_read_the_newest_attempt_when_the_green_run_is_listed_first` |
| R6 | Case and `-`/`_` fold; `.` stays distinct | `test_should_match_a_planned_package_across_an_underscore_and_a_hyphen`, `test_should_keep_a_dot_distinct_when_the_plan_names_a_hyphen` |
| R7 | Newest attempt also in `failing_checks` and `all_checks_passed` | `test_should_report_nothing_when_a_failed_staging_check_has_a_newer_green_attempt`, `test_should_pass_when_a_failed_check_has_a_newer_green_attempt` |
| R8 | The `pr_grade` comment names the newest-attempt rule | — |
| R9 | The spec says the UAT needs a live court | — |

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` | 6200 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Final fix

`report-verify-9-12-final.md`. F1 fixed; the design-schema parity is restored; F2 and F3 corrected.

| Finding | Fix | Test |
| --- | --- | --- |
| F1 | Each failed check line keeps its first 200 and last 800 characters with an ellipsis, so a 64 KB single-line summary names the check and carries both ends; the total cap and the marker stay | `test_should_keep_the_check_name_and_both_ends_when_the_summary_is_one_long_line`, `test_should_keep_the_check_name_and_both_ends_in_the_dm_detail_when_the_summary_is_one_line`; the 64 KB tests assert the name and both fragments |
| Parity | `P_RUN_STATE.schema.json` copied verbatim to the shipped path; `tools/render_agent_commands.py` re-run for the `_api.json` change | `test_schemas.py` and `test_agent_command_catalog.py` pass on the live tree |
| F2 | The Story record now says each line is head+tail cut and the total is capped at 4000 | record rows corrected |
| F3 | The build report names the DM key with its refusal digest; the UAT case line still shows the old key and is noted, not edited | — |

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted |
| 2 | `ruff check` | All checks passed! |
| 3 | `pytest` (live tree) | 6202 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The UAT case `TC-9.12-01:117` still names `runner:review-blocked:<story>:<sha>`; it is NOT RUN and is left
unedited (case owner).
