# Plan — Story 9.12: Gates judge the real thing

Plan phase only; the builder writes the Story record and the code.

## Goal and definition of done

**Goal.** Every gate decides on the fact it names, so no Story is stopped or passed by a mistake in the gate
(CAP-12, `SPEC.md:157-166`; `epics.md:2481-2504`; findings J16, J17, J21, J22, J23, J25; RD-8).

**Done.** Each of the five criteria has a test that fails before the change; the four gates pass; the two
pending clauses (G4, G5) are confirmed before AC5 code.

## Current state

- `HoldoutResultRequest` (`holdout_result_request.py:19-26`) has `scenario_id` and no `criterion`;
  `record_holdout_result_usecase.py:30-38` writes `{target, scenario_id, sha, result, story_id}`. The
  schema already allows either: `P_HOLDOUT_RESULT.schema.json` requires only `target`, `sha`, `result` and
  describes "exactly one of `scenario_id` and `criterion`"; `designs/README.md:108` and
  `agent.holdout.result.md:23` carry the same rule (J16, J17).
- `review_packet.py:43-45` refuses when no result exists at the SHA and `:85-98` keys every result by
  `scenario_id` only, so a criterion record is invisible; the refusal text says "no Holdout Scenario ran".
- `quality_app.py:223` returns `f"{stdout}\n{stderr}"` and `last_number` (`quality_contract.py:239-242`)
  takes the last number of the whole text (J21). The scratch repo's Proposal #43 swapped the order; that
  still lets a stderr number win when stdout holds none.
- `dependency_flags(manifests)` (`risk_flags.py:84-102`) flags every added package. The plan schema has
  `stories[].dependencies` (`factory-plan.schema.json`, `003bdec`), but `Story` has no such field
  (`story.py:15-32`) and the only caller passes no list (`execute_request_usecase.py:459`).
- `retro_pr_only.py:46-47` refuses when `sprint-status.yaml` is absent from the head tree. A quick unit has
  no such file, so every quick-flow Retro PR is refused; the refusal at `execute_request_usecase.py:1944`
  says "PR {pr} changes {offender}", a path the PR never touched (J25, `deferred-work.md:483`).
- `CheckRun` (`github_objects.py:59-69`) holds name/status/conclusion/id only; `check_runs`
  (`github_gh_api.py:330-344`) skips `output.title`/`output.summary` although `github.md:37` lists them.
  `_not_passing` (`review_packet.py:71-75`) therefore gives name and conclusion only (J22).

## Gaps (flag, do not invent)

**G1 — none for AC1.** The record schema, `designs/README.md:108` and the RPC doc already allow
`criterion`; only the request, the use case's fields and the gate reader change.

**G2 — `CheckRun` has no summary; the read row already allows it.** `github.md:37` lists `output.title`
and `output.summary` in the CI read, so parsing them is no contract change. The "last lines of its output"
must come from `output.summary`: for the product's own CI, GitHub writes it; for the Factory's own checks,
`check_run_body` (`quality_contract.py:294-305`) writes only `reason` to both. Recommend it write the
`reason` and, for a failed command, the last lines of the output tail, capped (see Risks). Confirm the text
with the leader; tier detail.

**G3 — `Story` has no `dependencies`.** `factory-plan.schema.json` has it, `shared-domain.md` lists the
Story entity's fields (`01-project-structure/shared-domain.md`). Adding `dependencies: tuple[str, ...] = ()`
to the entity and the plan reader follows the schema; correct `shared-domain.md` in the same clause list
(tier detail).

**G4 — `inbox.item.detail` is pending clause 3** (`epic-9-context.md:459`). AC5's DM item needs it; do not
write `detail` before that clause is approved.

**G5 — `CF304` already has one row** in `error-codes.md` with a one-sentence message. The leader settled
(Q6) that the summary and tail ride that sentence; no new code, no row change. Record the length cap in the
Story's `## Implementation Notes`.

## Files

| File | Change |
| --- | --- |
| `modules/story/models/requests/holdout_result_request.py` | Accept `criterion`; refuse both or neither (`exactly one of scenario_id and criterion`). |
| `modules/story/usecases/record_holdout_result_usecase.py` | `_fields` writes whichever key the request named; docstring updated; `staging` results still scenario-only or criterion-only by the same rule. |
| `shared/domain/rules/review_packet.py` | `holdout_results` keys by `scenario_id or criterion`; `review_refusal` (`:43-48`) names criteria when that is what failed; `review_packet` prints `criterion: …` lines; `_not_passing` adds the check's summary and tail (G2). |
| `shared/domain/types/github_objects.py` | `CheckRun.summary: str \| None = None` (G2). |
| `shared/api/impl/github_gh_api.py` | Read `output.summary` (and `output.title` when the summary is empty) in `check_runs`. |
| `shared/domain/rules/quality_contract.py` | `check_run_body` writes the reason plus a capped tail for a failed command (G2); `last_number` unchanged, but its input becomes stdout only. |
| `apps/quality_app.py` | `_run` returns `(exit_code, stdout, stderr)`; measured rules read stdout, a `zero` rule's failure reason reads stderr first, then stdout. Update its callers (`:200-207`). |
| `shared/domain/rules/risk_flags.py` | `dependency_flags(manifests, planned)`: a name in `planned` raises nothing; only a name outside it flags `unplanned-dependency`. |
| `shared/domain/entities/story.py` + the plan reader | `dependencies: tuple[str, ...] = ()`, parsed from `stories[].dependencies` (G3). |
| `execute_request_usecase.py` | Pass `story.dependencies` at `:459`; `retro_pr_only` caller at `:1940-1946` uses the new distinction in its message. |
| `shared/domain/rules/retro_pr_only.py` | Refuse only when `sprint-status.yaml` is in `paths` **and** absent from `tree`; a quick unit with no such file passes. |
| `modules/story/usecases/set_run_state_usecase.py` | On a `CF304` refusal, write one `health` item to the DM carrying `detail` (G4) and the SHA, keyed `runner:review-blocked:<story>:<sha>`; the refusal message carries the same text. |
| `skills/factory-validator/SKILL.md` | Teach the `criterion` record beside the scenario one (`:94-95` today teaches scenarios only). |
| Tests | `test_record_holdout_result_usecase.py`, `test_review_packet.py`, `test_quality_contract.py`, `test_quality_app.py`, `test_risk_flags.py`, `test_retro_pr_only.py`, `test_execute_request_usecase.py`, `test_set_run_state_usecase.py`. |

No new dependency. No design edit before G4 and the G2/G3 doc rows are approved.

## First failing test

`runtime/celestia/modules/story/usecases/test_record_holdout_result_usecase.py`:

`test_should_record_a_criterion_result_when_the_story_has_no_holdout_scenario`

Arrange: a `HoldoutResultRequest` with `criterion="1-2-3"`, `target="story"`, `sha`, `result="pass"` and no
`scenario_id`, in a Lab that holds the Story. Act: `target.execute(request)`. Assert: one `holdout.result`
record whose fields hold `criterion` and no `scenario_id`. It fails today at
`holdout_result_request.py:23`, where `criterion` is not a field.

## AC → test map

| AC (`epics.md`) | Test |
| --- | --- |
| 1 an uncovered Story reaches review on criterion records | the first test; `test_should_pass_the_review_gate_when_the_only_record_is_a_proven_criterion_at_sha` and `test_should_name_the_failed_criterion_when_one_fails_at_sha` in `test_review_packet.py` |
| 2 a check's value is the last number on stdout | `test_should_read_the_value_from_stdout_when_stderr_holds_a_number` and `test_should_fail_when_stdout_holds_no_number_and_stderr_does` in `test_quality_app.py` |
| 3 only a package outside the Story's `dependencies` flags | `test_should_raise_no_unplanned_flag_when_the_package_is_in_the_plans_dependencies` and `test_should_raise_one_when_the_package_is_not_listed` in `test_risk_flags.py` |
| 4 a quick-flow Retro PR merges | `test_should_accept_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document` (already planned in 9.12's context) in `test_retro_pr_only.py`; the message case in `test_execute_request_usecase.py` |
| 5 `CF304` and the DM item carry the check summary and tail | `test_should_name_the_failing_checks_summary_and_tail_when_the_review_gate_refuses` in `test_review_packet.py`; `test_should_write_one_detail_item_to_the_dm_when_the_review_gate_refuses` in `test_set_run_state_usecase.py` (after G4) |

## Behaviour to build

- **Criterion.** Exactly one of `scenario_id` and `criterion`; both or neither is `CF101` naming the pair.
  The gate counts a result whose `scenario_id` or `criterion` matched, and the failure names the key it
  used. `review_packet` prints `criterion: pass` lines beside scenario lines.
- **Stdout only.** The measured value is the last number on stdout. `no-new` keeps its base comparison on
  stdout. A failed measured command still fails on its exit code; a `zero` rule's reason prefers stderr,
  because `go vet` writes there.
- **Planned packages.** `planned` is the Story's `dependencies` from the merged plan. A name in the list is
  silent, a version bump follows the existing major-upgrade rule. A plan read that fails must not flag: the
  grade path already fails closed earlier, so state the reason in the Story record.
- **Retro.** The check refuses a deletion (in `paths`, absent from `tree`) and nothing else; the message
  says "its head drops `sprint-status.yaml`" for that case, "changes `<path>`" only for a path the PR
  changed.
- **CF304.** The refusal sentence gains ` — <check summary> — <last line(s) of its tail>`; the DM item is
  one `health` kind with `detail` holding the same text, the SHA, the check name and the PR number.

## Risks

- **Tail size.** A CI summary can be 64 KB. Cap the tail at 10 lines and 1000 characters in
  `check_run_body` and again when the refusal is built, so the message stays one readable sentence and the
  `inbox.item.detail` stays under its 4000 limit.
- **Plan read.** `Story.dependencies` needs the plan the grade already reads for `factory-plan.yaml`; a
  stale or missing plan must not silently drop a flag. Test the missing-field case as "no planned list",
  which flags every added package as today.
- **DM item spam.** A review retried five times must write one item per (story, SHA). Key it on both and
  reuse `find_by_request_id`; test the second refusal.
- **Check output determinism.** Reading only stdout changes results for checks whose tool prints to stderr;
  the Story record names the two tools this affects, and the quality preset is not touched.

## Gates

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

UAT: the honest case is the next court run on `factory-lab` — an uncovered Story review passing and a red CI
naming its cause. A UAT now is BLOCKED until a court exists; the product's report is never the observation.
