---
title: '6.6 Blueprint changes flag the Stories they affect'
type: 'feature'
created: '2026-11-06'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '47819c0'
deferred:
  - summary: >-
      A `grade` request at an already-graded SHA answers the stored grade even after the Blueprint moved,
      so the merge refuses `CF402` and the DM must rebase before grading the new SHA.
    evidence: |-
      `_existing_grade` answers the first `grade.pr` for the PR and SHA (`execute_request_usecase.py:365`);
      `_drifted` then never runs again at that SHA. A policy gap in the DM skill, not this Story.
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
---

## Intent

**Problem:** a Story records a hash of every Blueprint section it implements. When the User merges a
Blueprint Change PR, nothing compares those hashes with the document. A Story built on a changed
section keeps its old reading, and the drift stays unseen until the Release test finds it.

**Approach:** the runner compares the recorded hashes with the section at the new `staging` tip on
every `main` → `staging` sync, and does the same comparison at grade time. An open PR on a drifted
Story grades Bronze `stale-blueprint`. The Delivery Manager hears about every drifted `done` Story and
asks the PO for one re-check Story. A dependencency the new plan changes reaches the Delivery Manager
through the health digest.

## Boundaries & Constraints

**Always:** one pure rule decides drift, from `blueprint_refs` and the section hash at one ref; the
hash rule stays `blueprint_section.section_hash`; the sync still succeeds when the plan cannot be read,
and then writes no drift; one health key per list (`blueprint:drift`, `plan:depends-on:<story-id>`);
one inbox item per Story per drifted section set; the digest reports a plan dependency problem once, as
`dependency-changed`.

**Never:** no new record kind and no schema change; no `designs/` edit in this Story; no second
`grade.pr` at one SHA; no CLI verb; the Lab never edits its own `blueprint_refs`.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| Every recorded hash matches the section at the tip | no drift; `blueprint:drift` stays absent |
| One hash differs | that Story drifts, with `<doc>#<anchor>` |
| The document or anchor is gone | that Story drifts |
| Two Stories share one changed document | one drift per Story, one list entry each |
| The plan at the tip is present but does not parse | no drift written; `blueprint:drift:unreadable` opens with the fault and the sync succeeds; a clean or absent-plan read closes it in both paths |
| The plan is absent from the tip | no drift written, warning logged, the last `blueprint:drift` stands |
| Drifted Story has an open PR | Bronze with `stale-blueprint`, even beside a Silver flag |
| Drifted Story is `done` | one DM `notice` keyed `runner:blueprint-drift:<story-id>:<12 hex over the sorted "doc#anchor=current hash" pairs>` plus a wake |
| `depends_on` changes in a Plan PR | one `plan:depends-on:<story-id>:<12 hex of the recorded before list>` key; the digest reports it, then consumes it |
| The same Story changes again before the digest reports it | the older key is dropped, so one Story holds one key |
| A dependency key names no Story id | the key is dropped before the digest record |
| The dependency report cannot be written after a merge | `plan:depends-on-unreadable` opens and the merge still lands `done` |
| Only the global order moves | no dependency change |
| A later plan leaves `depends_on` unchanged, or drops the Story | the key is removed |

## Code Map

- `shared/domain/rules/blueprint_drift.py` — the drift rule and its key
- `shared/domain/rules/plan_change.py` — `changed_dependencies`
- `shared/domain/rules/health_digest.py` — `dependency-changed` and the prefix skip
- `shared/domain/rules/pr_grade.py` — the Bronze cause
- `modules/delivery/usecases/blueprint_drift_report.py` — the shared drift read and health write
- `modules/delivery/commands/handlers/sync_staging_handler.py` — the drift list on the sync
- `modules/delivery/usecases/execute_request_usecase.py` — grade-time drift, Plan-PR reconcile
- `modules/clocks/usecases/run_health_digest_usecase.py` — the digest read
- `apps/runner_app.py` — the plan repository handed to the sync handler
- `skills/factory-delivery-manager/SKILL.md` — the re-check ask

## Tasks & Acceptance

- [x] AC 1: each `main` → `staging` sync runs `blueprint_drift` over every Story's `blueprint_refs`
      and lists the drifted Stories.
- [x] AC 2: an open PR on an affected Story grades Bronze `stale-blueprint` until it is validated and
      reviewed again.
- [x] AC 3: an affected `done` Story makes the Delivery Manager ask the PO for a re-check Story that
      links the changed section.
- [x] AC 4: a `depends_on` change in the new plan reaches the Delivery Manager through the health
      digest.

## Implementation Notes

- **AC 2 has no stored flag.** The comparison runs at grade time against `origin/staging`, which
  `_grade_base` has just fetched. A Blueprint change is not a status-only move, so `staging_move_harmless`
  refuses the old merge (`CF402`); the rebased SHA needs a fresh `factory/graded` check and a fresh
  `review.verdict`, and is graded again. No second `grade.pr` is written for one SHA.
- **AC 4 compares the Plan PR's own two states.** `_merge_plan` already reads `base_plan` and
  `head_plan`; the change is a pure comparison of `depends_on` across them. No "last plan" file exists
  and none is added.
- **Both lists ride `registry/health.json`**, the runner-owned snapshot AD-11 names, so no record kind
  and no schema change. `recorded_problems` skips the `plan:` prefix, so the digest reports
  `dependency-changed` once and never doubles it as `health-problem`.
- **The sync degrades.** A plan or spec read that raises `FactoryError` or `OSError` logs and writes no
  drift; the merge already happened, so refusing the sync would strand it.
- **`execute_request_usecase.py` grows two private hooks, no split.** RETRO-5-03 asks for the file to
  be split before Epic 6 adds another request action; Story 6.6 adds no request action, so the split
  stays with its own Story.
- **A graded SHA is not re-graded after a Blueprint move.** A second `grade` at the same SHA answers the
  stored record; the merge then refuses `CF402` and the rebased SHA is graded again.
- **A newly added Story reports its dependencies from an empty list.** `changed_dependencies` answers
  `before=()` for a Story present only in `head`; a Story dropped from `head` is not reported, because
  it cannot run.

## Verification

**Gates**, run on `feat/6-6-blueprint-drift` over the working tree:

| Command | Result |
| --- | --- |
| `ruff format --check` | 981 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5098 passed (baseline 4934; +164). One earlier full run had 5 order-dependent failures in `test_execute_request_usecase.py` that did not reproduce on the same tree. |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail (Node 26.13.0) |

**AC to test.** Each AC has at least one test that goes red when its seam is wrong.

| AC | Seam | Named tests |
| --- | --- | --- |
| 1 | `modules/delivery/usecases/blueprint_drift_report.py:27` `drift_at`, `:55` `read_drift`, `:24` `DRIFT_UNREADABLE`, `:78` `reconcile_drift`; `shared/domain/rules/blueprint_drift.py:52` `blueprint_drift`, `:34` `section_hashes`; `sync_staging_handler.py:93` the sync read | `test_should_list_the_story_when_a_recorded_hash_differs`, `test_should_list_the_story_when_the_referenced_anchor_is_gone`, `test_should_list_the_story_when_the_referenced_document_is_gone`, `test_should_report_nothing_when_every_recorded_hash_matches`, `test_should_name_every_changed_section_of_one_story_once`, `test_should_name_one_drift_for_each_story_when_two_share_a_document`, `test_should_name_one_section_once_when_the_refs_repeat_it`, `test_should_list_the_story_when_its_recorded_section_hash_differs_at_the_synced_tip`, `test_should_list_the_story_when_the_referenced_section_is_gone_from_the_synced_tip`, `test_should_close_the_drift_problem_when_every_recorded_hash_matches_the_synced_tip`, `test_should_name_the_affected_stories_in_the_po_notice_when_the_sync_finds_drift`, `test_should_keep_the_po_notice_text_when_the_sync_finds_no_drift`, `test_should_write_no_drift_and_still_succeed_when_the_plan_at_the_tip_does_not_parse`, `test_should_report_one_drift_per_story_when_two_stories_share_a_document`, `test_should_write_no_drift_when_the_plan_at_the_tip_is_empty`, `test_should_write_one_po_notice_when_the_same_sync_runs_twice_with_the_same_drift`, `test_should_write_a_second_po_notice_when_a_retry_finds_drift_the_first_run_missed`, `test_should_write_the_drift_problem_to_the_health_file_on_a_real_sync`, `test_should_treat_a_document_missing_from_the_tree_as_drift`, `test_should_write_no_drift_when_a_present_document_cannot_be_read`, `test_should_write_no_drift_when_a_present_plan_cannot_be_read`, `test_should_write_no_drift_when_the_plan_is_listed_but_unreadable`, `test_should_write_no_drift_when_a_listed_document_is_unreadable`, `test_should_open_one_unreadable_key_when_the_plan_cannot_be_read_and_close_it_on_the_next_clean_sync`, `test_should_keep_the_plain_po_notice_id_when_the_sync_finds_no_drift`, `test_should_close_the_unreadable_key_when_the_plan_is_absent`, `test_should_answer_the_same_notice_id_when_the_drifted_sections_reorder`, `test_should_keep_the_live_drift_when_a_replay_names_an_older_sha` |
| 2 | `pr_grade.py:92` `STALE_BLUEPRINT`; `execute_request_usecase.py:594-637` `_drifted`; `:392` the grade read | `test_should_answer_gold_when_no_story_drifted`, `test_should_answer_bronze_naming_stale_blueprint_when_a_section_drifted`, `test_should_grade_bronze_with_stale_blueprint_when_a_recorded_ref_hash_differs_at_staging`, `test_should_grade_bronze_with_stale_blueprint_when_the_referenced_section_is_gone`, `test_should_grade_gold_when_every_recorded_ref_hash_matches_staging`, `test_should_name_stale_blueprint_in_the_grade_record_when_the_story_drifted`, `test_should_flip_silver_to_bronze_when_only_the_recorded_hash_drifts`, `test_should_write_no_grade_when_the_plan_at_staging_cannot_be_read`, `test_should_refuse_the_grade_when_the_plan_is_listed_but_unreadable`, `test_should_retry_the_same_request_id_when_the_first_answer_was_plan_invalid`, `test_should_record_the_second_refusal_when_a_retry_refuses_with_another_code`, `test_should_refuse_cf610_when_a_listed_blueprint_document_cannot_be_read`, `test_should_grade_gold_when_the_story_branch_changes_the_plan_but_staging_did_not`, `test_should_grade_bronze_with_stale_blueprint_when_a_document_is_gone` |
| 3 | `sync_staging_handler.py:106` `_wake_dm`, `:206` `_notify`; `blueprint_drift.py:21` `Drift.digest`, `:70` the digest hash; `skills/factory-delivery-manager/SKILL.md` `## Blueprint drift` | `test_should_wake_the_delivery_manager_when_an_affected_story_is_done`, `test_should_not_wake_the_delivery_manager_when_an_affected_story_is_not_done`, `test_should_not_wake_anyone_when_no_story_drifted`, `test_should_tell_the_delivery_manager_to_ask_the_po_for_a_recheck_story`, `test_should_still_wake_the_delivery_manager_for_the_other_stories_when_one_spec_does_not_read`, `test_should_write_one_dm_item_when_the_sync_repeats_at_the_same_tip`, `test_should_write_one_dm_item_when_the_drift_survives_a_later_main_move`, `test_should_name_every_drifted_section_in_the_dm_item`, `test_should_write_one_dm_item_when_the_refs_reorder_without_a_new_change`, `test_should_write_a_second_dm_item_when_the_same_section_drifts_again`, `test_should_write_no_dm_item_when_a_drifted_story_has_two_spec_files`, `test_should_warn_with_both_paths_when_a_story_has_two_spec_files`, `test_should_tell_the_delivery_manager_what_a_drift_notice_means`, `test_should_place_the_drift_section_between_the_user_report_and_park` |
| 4 | `plan_change.py:96` `changed_dependencies`; `execute_request_usecase.py:851` `_reconcile_dependencies`, `:776` `_write_dependency_report`, `:836` `_reconcile_merged_dependencies`, `:148` `DEPENDENCY_UNREADABLE`, `:1789` `_depends_digest`; `health_digest.py:148` `dependency_subject`, `:158` `dependency_changed`, `:136` `recorded_problems`; `run_health_digest_usecase.py:123` `_consume`, `:205` `_recorded` | `test_should_report_a_dependency_change_when_the_head_plan_adds_one`, `test_should_report_a_dependency_change_when_the_head_plan_removes_one`, `test_should_not_report_a_change_when_only_the_order_moves`, `test_should_not_report_a_story_the_head_plan_leaves_out`, `test_should_name_each_changed_story_once_in_story_id_order`, `test_should_not_report_a_change_when_the_same_dependencies_move_order`, `test_should_open_one_health_problem_when_a_storys_depends_on_changed_in_the_plan`, `test_should_keep_the_health_problem_when_a_later_plan_leaves_depends_on_unchanged`, `test_should_keep_another_plans_dependency_problem_when_this_plan_does_not_touch_the_story`, `test_should_remove_the_health_problem_when_the_story_leaves_the_plan`, `test_should_open_one_health_problem_when_an_approved_plan_pr_changes_a_dependency`, `test_should_clear_the_blueprint_drift_when_a_merged_plan_refreshes_the_hashes`, `test_should_write_the_dependency_problem_when_the_merge_already_happened_and_the_write_was_lost`, `test_should_not_remove_a_key_whose_message_is_not_machine_readable`, `test_should_keep_one_key_when_the_same_story_changes_twice`, `test_should_remove_a_key_written_by_an_older_runner`, `test_should_write_the_dependency_problem_to_a_real_health_file`, `test_should_not_remove_a_later_plans_dependency_problem_on_a_replay`, `test_should_reconcile_the_blueprint_drift_when_the_plan_merge_is_replayed`, `test_should_report_dependency_changed_when_a_plan_dependency_problem_is_open`, `test_should_not_report_a_plan_dependency_problem_as_a_health_problem`, `test_should_name_dependency_changed_when_the_digest_finds_a_plan_dependency_problem`, `test_should_read_a_real_dependency_problem_and_name_it_in_the_digest_and_the_item`, `test_should_report_a_dependency_change_once_then_consume_the_key`, `test_should_keep_the_dependency_keys_and_still_return_the_wake_when_health_json_cannot_be_reread`, `test_should_drop_a_dependency_key_with_no_story_id`, `test_should_still_write_the_digest_record_when_a_dependency_key_has_no_story_id`, `test_should_land_the_done_when_the_dependency_report_cannot_be_written`, `test_should_not_re_add_a_dependency_consumed_after_the_merge_on_a_replay`, `test_should_open_the_same_key_when_the_same_dependencies_are_listed_in_the_other_order` |

**Mutation proof.** Six mutations across rounds 1 and 2. Every file was restored; the targeted suites pass
after each restore, and `git status` matches the builder's tree plus the Story spec and the UAT files.

| Round | AC | Mutation | Named failures |
| --- | --- | --- | --- |
| 1 | 1 | `blueprint_drift` answers `()` | 16: the five drift rule tests, seven sync drift tests (`hash differs`, `section gone`, `po notice`, `two stories`, `wake the DM`, `one DM item`, `recheck ask`), and four grade-side drift tests |
| 1 | 2 | `pr_grade._failed` drops the `stale-blueprint` cause | 5: `test_should_answer_bronze_naming_stale_blueprint_when_a_section_drifted` and the four grade tests that name the cause |
| 1 | 3 | `_wake_dm` skips the inbox append | 3: `test_should_wake_the_delivery_manager_when_an_affected_story_is_done`, `test_should_write_one_dm_item_when_the_sync_repeats_at_the_same_tip`, `test_should_tell_the_delivery_manager_to_ask_the_po_for_a_recheck_story` |
| 1 | 4 | `changed_dependencies` answers `()` | 4: `test_should_report_a_dependency_change_when_the_head_plan_adds_one`, `..._removes_one`, `test_should_name_each_changed_story_once_in_story_id_order`, `test_should_open_one_health_problem_when_a_storys_depends_on_changed_in_the_plan` |
| 2 | 4 | `_reconcile_dependencies` removes every key this plan did not write | 3 then: `test_should_keep_another_plans_dependency_problem_when_this_plan_does_not_touch_the_story`, `test_should_keep_the_health_problem_when_a_later_plan_leaves_depends_on_unchanged`, and the story-left-the-plan test round 3 replaced with the digest-key cases |
| 2 | 2 | `_drifted` swallows a read error and answers `()` | 1: `test_should_write_no_grade_when_the_plan_at_staging_cannot_be_read` (round 2 named it `..._with_stale_blueprint_when_the_plan_at_staging_cannot_be_read`; a grade would now be written instead of the refusal) |

`test_should_answer_gold_when_no_story_drifted`, the order-only and dropped-Story dependency tests, and
the replay `remove=False` cases stay green with a detection seam removed, by design.

**Design check.** `shared-domain.md:59,67` matches the rule: a nested `###` stays inside its `##`
section, a heading inside a fenced block is text and is not addressable, and a missing anchor raises
`ValueError`, which `section_hashes` leaves out so the Story drifts. `modules.md:165` is stale: it says
the sync "builds no drift list ... the Blueprint drift list is Story 6.6's", and Story 6.6 now builds it.
No `designs/` file was edited. No new `CF` code exists: the change uses `CF402` for the stale merge,
`CF604`/`PLAN_INVALID` for an unreadable plan or document, and `CF610` stays the retryable plan-invalid
code the canon documents. AD-11 holds: `blueprint:drift` is written only by
`blueprint_drift_report.py:78`, `blueprint:drift:unreadable` by `read_drift` (`:55`) from both the sync
and the merge path, `plan:depends-on:<id>:<digest>` by `execute_request_usecase.py:851` and
`plan:depends-on-unreadable` by its `_write_dependency_report` (`:776`); the digest removes consumed keys
(`run_health_digest_usecase.py:123`) and drops a key with no Story id (`:205`). All of it runs in the
runner process; no Agent ingress path writes `registry/health.json`.

**UAT**, runs `tests/uat/run/2026-11-07-01/` (first pass) and `tests/uat/run/2026-11-07-02/`
(rerun after the three case defects were fixed) on `factory-lab`.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-6.6-01` | AC 1 + AC 3: the sync names the drifted Story and both sections in `blueprint:drift`; one DM `notice` is keyed by the Story and the content digest of the drifted sections; the PO notice id gains the drift digest; a reordered ref list writes no second item and a new section hash writes one; `blueprint:drift` is never consumed | PASS 2026-11-07 (`2026-11-07-02`) |
| `TC-6.6-02` | AC 2: a stale recorded hash grades `bronze` with only `stale-blueprint`, a matching hash grades `gold` | PASS 2026-11-07 (`2026-11-07-02`) |
| `TC-6.6-03` | AC 4: a merged Plan PR writes `plan:depends-on:6-6:<12 hex of `none`>`, the digest reports `dependency-changed` with subject `6-6` once, the DM gets one `health` item, and the digest then consumes the key | PASS 2026-11-07 (`2026-11-07-01`) |
| `TC-6.6-04` | AC 1: an unreadable plan opens `blueprint:drift:unreadable` without claiming "no drift"; the next readable sync closes it | PASS 2026-11-07 (`2026-11-07-01`) |
| AC 3, DM turn | the DM reads the notice and sends the PO one re-check Story request | BLOCKED — no harness runs a live model turn |

All four cases are indexed in `tests/uat/test-plan.md` and need no `cua-vm`. Every plan in them names one
real `blueprint_refs` entry per Story, because the plan schema requires at least one; `TC-6.6-01` names
two so the reorder leg is real, and `TC-6.6-04` starts from a deliberate unreadable plan.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | R1-1 | `test_should_keep_the_documented_drift_key` asserted a constant and stayed green with the rule removed | Test deleted; its intent (one entry per repeated section) is now a real rule case | `runtime/celestia/shared/domain/rules/test_blueprint_drift.py:126` |
| 1 | R1-2 | The DM item was keyed by the tip, so a later `main` move wrote a second ask for the same drifted section | Key is `runner:blueprint-drift:<story>:<content digest>`; round 3 made the digest content-based | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:134`, `runtime/celestia/shared/domain/rules/blueprint_drift.py:70`, test `test_sync_staging_handler.py:880` |
| 1 | R1-3 | `_reconcile_dependencies` removed every `plan:depends-on:*` key, so one Plan PR dropped another PR's open report | A key survives unless the Story left the plan or its `depends_on` equals the recorded `before`; round 3 records `before` as a key digest | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:806`, test `test_execute_request_usecase.py:1058` |
| 1 | R1-4 | Grade failed open: an unreadable plan at `staging` graded Gold | `_drifted` refuses with `PLAN_INVALID` on a present-but-unreadable plan or document | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:594`; test `test_execute_request_usecase.py:2889` |
| 1 | R1-5 | A merged Plan PR left `blueprint:drift` stale, and a crash after the merge lost the dependency report | `_after_plan_merge` reconciles both; a replay of a merged PR rebuilds the dependency keys | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:772`, `:793`; `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:26`, `:54`; tests `test_execute_request_usecase.py:1113`, `:1134` |
| 1 | R1-6 | The drift read and the health write were duplicated between the sync handler and the merge path | One shared module owns `drift_at`, `reconcile_drift` and `sections_digest` | `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:1` |
| 1 | R1-7 | No test proved the real plan reader reaches the sync handler | A real `GitCliApi` sync opens `blueprint:drift` in a real health file | `runtime/celestia/modules/delivery/commands/handlers/test_sync_staging_handler.py:969` |
| 1 | R1-8 | `modules.md:165` says the sync "builds no drift list", which this Story makes false | Reported only; `designs/` stays unedited and needs a `bmad-correct-course` fix | `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md:165` |
| 2 | R2-1 | Blind-hunter: `TC-6.6-03` could not run — both Stories carried `blueprint_refs: []`, and the plan schema requires `minItems: 1`, so `_entries_at` raised before `ok` | Each Story now records one real ref whose hash is computed from the document at `staging` before the plan is written | `tests/uat/testcases/TC-6.6-03-a-dependency-change-reaches-the-digest.md:60`, `:86`, `:97` |
| 2 | R2-2 | `TC-6.6-01` asserted the old tip key and the old summary text | The fact block computes the section digest and compares the writer's key, ref and summary | `tests/uat/testcases/TC-6.6-01-a-sync-names-the-drifted-story-and-asks-for-a-recheck.md:158`, `:175` |
| 2 | R2-3 | `TC-6.6-03` read only the digest record, not the DM `health` item | The case now asserts one `health` item whose summary is `Health digest found dependency-changed 6-6` | `tests/uat/testcases/TC-6.6-03-a-dependency-change-reaches-the-digest.md:229`, `:240` |
| 2 | R2-4 | RETRO-5-04: a UAT plan can fail the schema before the command it proves runs | All three 6.6 plans validated offline against `factory-plan.schema.json`, ids and `blueprint_refs` included; repeated in round 3 | `tests/uat/testcases/TC-6.6-01-…md`, `TC-6.6-02-…md`, `TC-6.6-03-…md` |
| 2 | R2-5 | The spec still said the DM item is keyed by the tip, which the shipped key no longer is | Boundary and I/O row now name the drifted-section digest | `.ai-aftifacts/implementation-artifacts/spec-6-6-blueprint-drift.md:33`, `:49` |
| 3 | C1 | The DM key digested only the section names, so reordering `blueprint_refs` wrote a second ask and a re-drift to a new hash wrote none | `Drift.digest` hashes sorted `<doc>#<anchor>=<current hash or 'gone'>` pairs; the key uses it | `runtime/celestia/shared/domain/rules/blueprint_drift.py:21`, `:70`; `sync_staging_handler.py:134`; tests `test_sync_staging_handler.py:988`, `:1009` |
| 3 | C2 | The PO notice id carried the drift digest on every sync | Plain `runner:notice:main:<prev>:<head>` when no drift; suffix only when drift exists | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:209`; tests `test_sync_staging_handler.py:923`, `:1085` |
| 3 | C3 | A second `depends_on` change on the same Story reused the open key, so its previous state was lost | The key carries `_depends_digest(before)` (`none` for empty), so each before state has its own key | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:822`, `:1737`; tests `test_execute_request_usecase.py:1154`, `:1181` |
| 3 | C4 | A replayed merged PR pruned another Plan PR's keys | A replay passes `remove=False`: it writes what the PR recorded and closes nothing | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:812`, `:793`; test `test_execute_request_usecase.py:1218` |
| 3 | C5 | A plan or document present in the tree but unreadable was treated as "no drift" | `drift_at` and `_drifted` raise `PLAN_INVALID`; the sync keeps the last problem, the grade refuses | `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:23`, `:37`; `execute_request_usecase.py:610`; tests `test_sync_staging_handler.py:1041`, `:1063`, `test_execute_request_usecase.py:2889` |
| 3 | C6 | An absent plan and an unreadable plan shared one answer | `drift_at` answers None only when the plan is absent from the tree, and the sync then writes nothing | `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:35`; tests `test_sync_staging_handler.py:818`, `:1027` |
| 3 | C7 | The shared report module sat under `shared/common/utils/`, which the design reserves for small helpers, not a delivery read | Moved to `modules/delivery/usecases/` and imported from there by both callers | `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:1`; `sync_staging_handler.py:7`; `execute_request_usecase.py:19` |
| 3 | C8 | A replayed Plan merge rebuilt the dependency keys but not `blueprint:drift` | `_reconcile_blueprint` runs on the replay path too | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:790`; test `test_execute_request_usecase.py:1305` |
| 4 | D1 | The dependency key stayed open after the digest reported it, so one change could be reported again or read as still pending | The digest run consumes each `plan:depends-on:` key it reported, after the record lands; a health file that cannot be re-read keeps the keys and still returns the wake | `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:122`; tests `test_run_health_digest_usecase.py:299`, `:320` |
| 4 | D2 | A second change to the same Story left two keys, so the digest reported one Story twice | The merge re-keys the changed Story and drops its older key, so a Story holds one key at most | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:806`; tests `test_execute_request_usecase.py:1209`, `:1246` |
| 4 | D3 | The post-merge drift read used the PR SHA, so a replay could write an older drift over the live one; a read failure had no key of its own | The read fetches and always reads `origin/staging`; a failure opens `blueprint:drift:unreadable`, closed by the next readable sync | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:790`; `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:36`, `:98`; tests `test_execute_request_usecase.py:1412`, `:3141`, `test_sync_staging_handler.py:1165` |
| 4 | D4 | A `CF610` refusal was replayed as final, so the documented "repair the plan and ask again with the same id" was refused as a duplicate | `_outcome_of` skips a `CF610` refusal and the same `request_id` runs again | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:352`; tests `test_execute_request_usecase.py:2986`, `:3003` |
| 5 | H1 | A dependency report that could not be written refused the merge, so a landed PR was stranded behind a stored refusal | The failure opens the sibling `plan:depends-on-unreadable` (outside the digest's dependency prefix) and the merge still lands `done` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:148`, `:776`; test `test_execute_request_usecase.py:1308` |
| 5 | H2 | A replay re-added a dependency that a digest newer than the merge had already reported and consumed | `_consumed_dependencies` skips a Story a later digest reported; the replay writes nothing for it | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:825`, `:836`; test `test_execute_request_usecase.py:1326` |
| 5 | M1 | A `plan:depends-on:` key with no Story id read as an empty subject, which the digest could not dedupe or consume | `dependency_subject` answers the id or empty, and `_recorded` drops an empty-id key before the digest record | `runtime/celestia/shared/domain/rules/health_digest.py:148`; `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py:205`; tests `test_run_health_digest_usecase.py:344`, `:362` |
| 5 | M2 | `blueprint:drift:unreadable` was cleared only by a clean sync; an absent plan and the merge path left it open | `read_drift` owns the key: any read that does not raise closes it, in the sync and the merge path | `runtime/celestia/modules/delivery/usecases/blueprint_drift_report.py:55`; tests `test_sync_staging_handler.py:1218`, `test_execute_request_usecase.py:1174` |
| 5 | M3 | A drifted Story with two spec files wrote a DM item for whichever file sorted first | The Story is skipped and one warning names both paths, so no ask is built on an ambiguous spec | `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:123`; tests `test_sync_staging_handler.py:1188`, `:1203` |
| 5 | M4 | A reordered list changed an id built from it: the PO notice id on a reordered ref set, and the dependency key on a reordered dependency list | Both ids are built from a sorted list, so order no longer changes them | `runtime/celestia/shared/domain/rules/blueprint_drift.py:68-70`; `execute_request_usecase.py:1789`; tests `test_sync_staging_handler.py:1235`, `test_execute_request_usecase.py:3167` |
| 5 | M5 | A retry that refused with a different code answered from the first refusal instead of recording the second | `_outcome_of` keeps only a non-`CF610` outcome final; a different refusal on the retry is recorded as its own answer | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:343`; tests `test_execute_request_usecase.py:3079`, `:3186` |
