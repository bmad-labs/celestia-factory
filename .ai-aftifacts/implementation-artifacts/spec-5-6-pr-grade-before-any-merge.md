---
title: '5.6 PR Grade before any merge'
type: 'feature'
created: '2026-11-05'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '3fd5ea0'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/grade.pr.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.request.md'
deferred:
  - summary: >-
      The grade judges only the Holdout results a Story wrote, because no record names the Scenarios it
      must run: a Story that planned three and recorded one can still grade Gold.
    evidence: >-
      `epics.md:1581` requires every Holdout Scenario; `02-factory-records/_catalog.json` holds 33 kinds
      and none is a Story's expected Scenario set. `pr_grade` fails closed on zero results and requires
      every recorded result to pass, so it proves what the Validator wrote and no more. Blocker: a kind
      that names a Story's planned Scenarios, or an AC that folds the set into `holdout.result`.
      Severity: high.
  - summary: >-
      The answered `grade.pr` carries no diff identity, so after `staging` moves the same SHA answers a
      grade computed against an older base.
    evidence: >-
      `P_GRADE_PR.schema.json` has no merge-base field. The runner answers the stored record for the SHA,
      which is the fact the Story promises; Story 5.7's `CF402` still refuses a merge when `staging` moved
      since the grade. Blocker: a merge-base field in `P_GRADE_PR.schema.json`. Severity: medium.
  - summary: >-
      Gold's "every acceptance criterion passed" check reads the Story's Holdout results only, because no
      record kind holds a criterion result.
    evidence: >-
      `epics.md:1583` and `designs/README.md:168` demand every criterion; `02-factory-records/_catalog.json`
      holds 33 kinds and none is a criterion result, and the Validator skill records Scenarios only
      (`skills/factory-validator/SKILL.md` step 10). The grade reuses `review_packet.review_refusal`'s
      evidence, so it proves what Story 5.2's gate proves and no more. Blocker: a criterion-result kind in
      `02-factory-records/_catalog.json`, or an AC that folds criteria into `holdout.result`. Inherited from
      Story 5.2 (`deferred-work.md:320-322`). Severity: high.
  - summary: >-
      "Every review thread is agreed" and "no open findings" cannot be checked by the runner, so they stay
      the Delivery Manager's judgement in the skill text.
    evidence: >-
      `epics.md:1577,1580` make both a precondition and a Gold check; no record kind holds a thread or its
      answer (`02-factory-records/_catalog.json`), `P_VERDICT.schema.json` carries findings and no per-thread
      state, and `review_comments` is a runner-internal read. The grade reads only the verdict file's
      `verdict: approve`. Blocker: a thread-agreement kind in `02-factory-records/_catalog.json`, or an AC
      that reads the threads from GitHub (`deferred-work.md:369-370`). Severity: high.
  - summary: >-
      `CheckRun` carries no output, so each quality flag is named from `quality_contract`'s rules over the
      diff, not from the `quality-weakened` carrier's text.
    evidence: >-
      `github_objects.py:50-55` and `04-egress-api/github.md:36` name no output field, while
      `P_GRADE_PR.schema.json:39-44` requires a `path` per flag. The carrier is still read, and `neutral` is
      accepted only on it. A carrier that disagrees with the diff cannot be reported. Blocker: an `output`
      field on the check-run read in `04-egress-api/github.md:36` and `github_objects.py:50-55`
      (`deferred-work.md:301,325`). Severity: medium.
  - summary: >-
      AC 4's "a dependency the Blueprint plans raises no flag" is left to the Delivery Manager's judgement:
      no record holds the Blueprint's dependency list, so every added dependency raises
      `unplanned-dependency` and grades Silver.
    evidence: >-
      `epics.md:1587` and `prd.md:283` say a planned dependency is not a risk flag, but
      `06-data-modeling/factory-plan.schema.json` carries no dependency list, `factory.toml` carries none
      (`configuration.md:15`), and the architecture review records the same gap
      (`reviews/review-rubric-v2.md:317,415`). The User decided on 2026-11-05 that the dependency question
      is the AI's and the leader's call, not configuration: no key is added, the flag fires, the grade is
      Silver, and the Delivery Manager says in the PR thread why the dependency is planned. A grade is a
      fact at a SHA and is never rewritten. Blocker: a dependency list in
      `06-data-modeling/factory-plan.schema.json`, or an AC that names the judgement explicitly.
      Severity: high.
  - summary: >-
      The CI check-run names the grade reads (`factory-quality`, `factory-quality/<check>`,
      `quality-weakened`) still have no design row.
    evidence: >-
      They are constants in `quality_contract.py:15-22` and Story 5.1's interface; only
      `07-sequences/02-validate-and-review.puml:68` shows `factory-quality` (`deferred-work.md:305-307`).
      Blocker: `bmad-correct-course` on `04-egress-api/github.md` and `designs/README.md`. Severity:
      medium.
  - summary: >-
      `shared-domain.md:123` lists the `GitHubApi` methods and omits `check_runs`, which this Story and
      Stories 5.2 and 5.3 read.
    evidence: >-
      `shared/domain/apis/github_api.py:86-88` and `04-egress-api/github.md:36` carry the method; the
      interface table does not (`deferred-work.md:339`). Blocker: the design package. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `ExecuteRequestUseCase` refuses `grade` as unbuilt (`execute_request_usecase.py:87,210-216`),
and `shared/domain/rules/` holds no `pr_grade` or `risk_flags` (`shared-domain.md:46-47` designs both). So a
reviewed PR cannot be graded: the Delivery Manager has no way to learn whether a PR merges alone, waits for
the User, or goes back to the Lab (FR-33).

**Approach:** two pure rules — `pr_grade` over results keyed by SHA, `risk_flags` over the PR diff and the
verdict — and one `grade` branch inside the existing use case that writes `grade.pr` and the run state
`grading`. Every input is a record, a check run or a file at one SHA, so the same inputs always answer the
same grade.

## Boundaries & Constraints

**Always:** the grade reads only results keyed by the request's SHA — `GitHubApi.check_runs(sha)`, the
Story's `holdout.result` records at `sha`, the verdict file `reviews/<pr>/<sha>.json`, and the diff from the
PR's merge base to `sha`. No product code runs. `shared/domain/` imports the standard library only. Every
flag names a `path` (`P_GRADE_PR.schema.json:39-44`). Flags and failed checks are sorted, so one input set has
one answer. The two "agreement" preconditions (verdict `approve`; every thread agreed) are read from the
verdict file and the skill, never guessed.

**Never:** no new record kind, no schema change, no new error code. No second grade at one SHA: the run
leaves `reviewing` on the first, so the second answers `CF302`. No rule reads PR size, line count or the run's
Review Cycles. No design-package file is edited by this Story.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| GOLD | checks green, every Scenario passed at the SHA, verdict `approve`, no flag, no Protected violation | one `grade.pr` `gold` with two empty arrays, one `run.state-changed` `reviewing → grading`, `request.done` | N/A |
| SILVER | the GOLD inputs plus one flag | `grade.pr` `silver`, `risk_flags` naming each flag and path, the same state move | N/A |
| BRONZE_CHECK | one check `failure` or `skipped`, or no check at all | `grade.pr` `bronze`, `failed_checks` naming it, `risk_flags` empty, the same state move | N/A |
| BRONZE_PROTECTED | a changed path outside the Dev Agent's AD-23 row | `bronze`, `failed_checks` holds `protected-paths` | N/A |
| NO_VERDICT | no verdict file at the SHA, or `send-back` | no record, no state move | `CF304` names the verdict |
| NOT_REVIEWING | the run is not in `reviewing` | no record, no state move | `CF302` |
| SECOND_GRADE | a second `grade` request at the same SHA | the stored `grade.pr` is answered; no second `grade.pr`, no second state record | N/A |
| WRONG_SHA | the PR head is another commit | no record | `CF101` names the head |
| RETRY | the same `request_id` after a cut | the first `request.done`, no second write | N/A |
| STALE_CARRIER | `quality-weakened` is `success` while the diff shows a weakening | the flag is named from the diff; the carrier is not read for its text | N/A |
| PLANNED_DEP | an added dependency the Blueprint names in prose | `silver` with `unplanned-dependency` at the manifest; the DM says in the thread why it is planned | N/A |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:87` -- `BUILT_ACTIONS` omits
  `grade`; `_outcome` dispatches by action; `_check_built` refuses `CF611` and keeps the Story `merge`
  refusal for Story 5.7; `_merge` is the Plan branch to copy for ordering; `_done`; `_ring`. The grade
  answers an existing record, refuses `CF304` on an unsettled check, opens the Silver Escalation through
  the command bus, and uses `repo` only through that handler.
- `runtime/celestia/shared/domain/apis/github_api.py:62-64,86-88` -- `read_pr` (needs `head_branch`) and
  `check_runs`; both exist. `shared/api/impl/github_gh_api.py:245-262` reads name/status/conclusion and
  keeps only the runs whose `app.slug` is this Factory App.
- `runtime/celestia/shared/api/impl/git_cli_api.py:193-209` -- `changed_paths` reads
  `git diff --name-status -M -z` and returns a rename's source and destination, so a moved Protected path
  stays in the change set.
- `runtime/celestia/shared/domain/types/github_objects.py:50-55` -- `CheckRun`; no output field.
- `runtime/celestia/shared/domain/rules/review_packet.py:25-49` -- `review_refusal` is the Gold evidence for
  CI and Scenarios; `:85-98` `_results_at` filters one SHA (rename to `holdout_results`, keep its body).
- `runtime/celestia/shared/domain/rules/quality_contract.py:15-22` -- `GATE_CHECK`, `WEAKENED_CHECK`;
  `:24-25` the two kinds; `:132-158` `weakenings`; `:178-190` `test_weakenings`. Reuse, do not rewrite.
- `runtime/celestia/apps/quality_app.py:71-80,281-290` -- `TEST_FILE_SUFFIXES` and `_is_test_file`; move
  both into `quality_contract.py` as `TEST_FILE_SUFFIXES` + `is_test_file(name)` and import them here, so CI
  and the grade name the same test files.
- `runtime/celestia/shared/domain/rules/protected_path.py:29-41` `PROTECTED`; `:57-65` `TICKET_TREE`;
  `:69-100` `WRITABLE`, `SETUP_WRITABLE`, `BLUEPRINT_WRITABLE`; `:107-141` `may_write`; `:163-168` `_row` --
  the AD-23 row is chosen by Role and the branch. Extract `_allowed(relative, story_id, role, priorities,
  wiki, branch)` from `may_write:124-141` and add `story_pr_offenders(paths, story_id, branch, priorities,
  wiki)` for `Role.DEV`; `may_write` keeps its behaviour.
- `runtime/celestia/shared/domain/entities/run.py:21-41,104-118` -- `RUN_STATE_MOVES` already maps
  `(reviewing, grading)` to `runner` and `(grading, claimed)` counts one Review Cycle; `move` refuses
  `CF302`/`CF303`. Use it, write no state record by hand.
- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:204-220` -- the review gate's shape:
  `check_runs` + the Story's holdout log read together. `:287-310` `_fields` is the run-record shape.
- `runtime/celestia/shared/domain/rules/review_verdict.py:22-23,63-65` -- `APPROVE` and `verdict_path`.
- `runtime/celestia/shared/domain/rules/record_files.py:27-50` -- `record_source`; names `holdouts`
  (`record_catalog.py:72-76`), `grades` (`:90-94`), `run-state`.
- `runtime/celestia/shared/domain/entities/config.py:34-48` -- `FactorySettings`; `always_review` is the one
  list the grade reads. Add no key: the User's ruling of 2026-11-05 keeps the dependency question out of
  configuration.
- `runtime/celestia/shared/domain/constants/requests.py:1-6` -- add `GRADE = "grade"`.
- `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:75-137,215-330` -- `FakeGitHub`
  (add `check_runs`), `FakeConfig` (add `always_review`), `FakeSnapshots` (key one document per name),
  `_world` seeds a real git origin, so the diff and the manifests are real.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:1005-1060` -- the seeded-run helper
  to copy for a Story parked at `reviewing`.
- `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_loop.py:1-60` -- the skill-text
  test shape (`section()` from `po_skill_section.py`).
- `skills/factory-delivery-manager/SKILL.md:139-171` `## Settle review comments` (the `approve` bullet at
  `:145`), `:172` `## Rescue a reviewed PR`; the new section goes between them.
- `tests/uat/harness/story-3-7/fake-gh.py:110-120,250-255` -- `pr view` with `headRefName`, and
  `commits/<sha>/check-runs` from `$UAT_GH_STATE`'s `checks`; the UAT needs no change to the harness.
- Do not change: `_merge` and its Plan branch, `review_refusal`, `weakenings`, `test_weakenings`,
  `submit_verdict_usecase.py`, any record schema, `error_codes.py`, `agent.request.md`'s request shape.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/pr_grade.py` -- NEW: `RiskFlag` is imported from
  `risk_flags`; `Grade(grade, failed_checks, risk_flags)`; `pr_grade(checks, holdouts, sha, verdict, flags,
  protected_paths, changed_paths=None)` answers `bronze` when any `factory-quality` run is missing or not
  `completed`+`success` (or none ran: label `factory-quality`), when any other check is not green, when a
  Scenario at `sha` did not pass or none ran (label `holdouts`), when `verdict` is not `approve` (label
  `review`), when `changed_paths` is empty (label `review`: nothing to review), or when `protected_paths`
  is not empty (label `protected-paths`); else `silver` when `flags` is not empty; else `gold`. `neutral` passes only on `quality-weakened`. Bronze keeps
  `risk_flags` empty and `failed_checks` sorted; Silver keeps `failed_checks` empty and flags sorted.
- [x] `runtime/celestia/shared/domain/rules/risk_flags.py` -- NEW, pure: `RiskFlag(flag, path)`;
  `always_review_flags(paths, globs)` (bare area matches itself and its subtree,
  casefolded, one flag per path); `dependency_flags(manifests)` where `manifests` maps a changed manifest
  or lockfile path to `(base_text, head_text)`; `_dependencies(path, text)` reads `package.json`,
  `pyproject.toml`, `go.mod`, `uv.lock`, `poetry.lock`, `package-lock.json`, `pnpm-lock.yaml`,
  `yarn.lock` and `go.sum`; a name new at head raises `unplanned-dependency`, a name whose first number
  rose raises `major-upgrade` (both `path` = the manifest), a compatible or removed dependency raises
  nothing; `finding_flags(findings, changed_paths)` raises one flag per open finding the `approve`
  verdict still holds -- `breaking-schema` when its path matches a
  migration/schema glob, else `breaking-api`, its path or the first changed path;
  `quality_flags(contract_base, contract_head, tests_base, tests_head)` maps `weakenings` to
  `loosened-quality` at `CONTRACT_PATH` and `test_weakenings` to `weakened-test` at the test path;
  `risk_flags(...)` concatenates, dedupes and sorts by `(flag, path)`.
- [x] `runtime/celestia/shared/domain/rules/protected_path.py` -- EDIT: extract `_allowed` from `may_write`
  and add `story_pr_offenders(paths, story_id, branch, priorities, wiki) -> tuple[str, ...]` for `Role.DEV`,
  returning every path the row refuses.
- [x] `runtime/celestia/shared/domain/rules/quality_contract.py` -- EDIT: `TEST_FILE_SUFFIXES` and
  `is_test_file(name)` moved down from `quality_app.py`; `apps/quality_app.py` imports them and drops its
  copies.
- [x] `runtime/celestia/shared/domain/rules/review_packet.py` -- EDIT: `_results_at` renamed
  `holdout_results` and used by both callers, so `pr_grade` reads one Scenario rule.
- [x] `runtime/celestia/shared/domain/constants/requests.py` -- EDIT: `GRADE = "grade"`.
- [x] `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` -- EDIT: add `GRADE` to
  `BUILT_ACTIONS`; dispatch `_grade` from `_outcome`. `_grade` answers an existing `grade.pr` for the PR
  and SHA (and `_converge` writes a state move a crash left out); else refuses `CF101` for a missing
  `story_id`/`pr`/`sha`, a PR that is not open, or a head that is another SHA; refuses `CF304` when the
  verdict is absent or not `approve` or any check is not `completed`; reads the run and calls
  `moved = run.move(RunState.GRADING, RUNNER)` before any write (`CF302`); then fetches the gate, takes
  `merge_base(origin/staging, sha)`, reads the holdout log, `changed_paths(base, sha)`, the two contract
  blobs by `file_at` (a missing or unparsable one answers no quality flag), one `file_at` per changed path
  that `is_test_file` names, and the verdict's findings, calls `risk_flags` with
  `config.factory.always_review` and `story_pr_offenders` with `user_priorities_path` and
  `factory_wiki_path`, then `pr_grade`; a Silver grade opens one `silver-review` Escalation through
  `OpenEscalationCommand`; appends `grade.pr` under `runner:grade:<pr>:<sha12>`, appends the
  `run.state-changed` under `runner:grade-state:<pr>:<sha12>`, and answers `_done` with `grade:<pr>:<sha>`.
- [x] `runtime/celestia/shared/domain/rules/test_pr_grade.py` -- NEW: GOLD, SILVER, BRONZE_CHECK,
  BRONZE_PROTECTED, NO_VERDICT, a missing or red gate, a second gate that is red, the neutral carrier, a
  Scenario that failed at the SHA, a Scenario that never ran, an empty diff, two failing checks named in
  order, Bronze keeping no flag, and one determinism test that shuffles the checks and the flags.
- [x] `runtime/celestia/shared/api/impl/git_cli_api.py` -- EDIT: `changed_paths` reads
  `--name-status -M -z` and keeps a rename's source and destination.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- EDIT: `check_runs` keeps only the runs whose
  `app.slug` is this Factory App.
- [x] `runtime/celestia/shared/domain/rules/test_risk_flags.py` -- NEW: one test per flag and one per
  "raises nothing" row -- an added name, a major bump, a compatible bump, a removed dependency, a
  non-manifest change, each of the three manifests, a blocking migration finding, a blocking finding
  elsewhere, a `should-fix` finding, a blocking finding with no path, a lowered threshold, a tightened
  threshold, a shrunken test file, a test file that gained cases, two rules at once, a shuffled path list,
  and one that names the judgement explicitly: an added dependency the Blueprint plans still raises
  `unplanned-dependency` (the deferred entry's clause).
- [x] `runtime/celestia/shared/domain/rules/test_protected_path.py` -- EDIT: a Dev path in and out of the
  row, a `setup/*` branch adding `.github/workflows/**`, a Story PR's own spec allowed, another Story's spec
  refused, and `may_write` answering as before.
- [x] `runtime/celestia/shared/domain/rules/test_quality_contract.py` -- EDIT: `is_test_file` true and
  false for each stack convention.
- [x] `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py` -- EDIT: `FakeSnapshots`
  keyed by name, `FakeGitHub.check_runs`, `FakeConfig.always_review`, a seeded run at `reviewing`, then Gold,
  Silver with `always-review`, Bronze on a failing check, Bronze on `protected-paths`, `CF304` for no
  verdict and for `send-back`, `CF302` for a run not in `reviewing`, the answered record for a second
  grade at one SHA, `CF101` for a SHA that is not the head or a closed PR, the retried request, a run at
  `review_cycle` 4 still grading Gold, a verdict at another SHA ignored, the Silver Escalation, lockfile-only
  and rename changes, and a large diff still grading Gold.
- [x] `skills/factory-delivery-manager/SKILL.md` -- EDIT: new `## Grade the PR` between `## Settle review
  comments` and `## Rescue a reviewed PR`; one pointer line in the `approve` bullet at `:145`. The section
  names: grade only when the verdict is `approve` and every thread is agreed; the request with `action:
  grade`, `story_id`, `pr`, `sha` and `request_id` `delivery-manager:request:grade:<pr>:<sha12>`; the record
  read `celestia records tail --record grades --story-id <story_id> --n 1`; `gold` needs no fix; `silver`
  names each flag and the PR waits for the User; `bronze` writes a fix list with the failed checks and claims
  with `celestia run set` `to: claimed` `--lab-id <lab_id>` `--pr <pr>`, which spends one Review Cycle.
- [x] `runtime/celestia/shared/files/repositories/test_delivery_manager_skill_grade.py` -- NEW: the section's
  place, its command and fields, the three grade lines, the Bronze claim, the pointer from `approve`, and a
  test that the `request_id` shape matches the use case's key.
- [x] `.ai-aftifacts/implementation-artifacts/correct-course-5-6-grade-cf304-clause.md` -- NEW: the approved
  detail change to `01-project-structure/error-codes.md:28`, with its boundary citation.
- [x] `tests/uat/testcases/TC-5.6-*.md` and `tests/uat/test-plan.md` -- NEW: the five cases below.

**Acceptance Criteria:**
- Given the Review Lead approved and every thread is agreed, when the DM runs `celestia request grade` for
  the PR, then `grade.pr` holds the grade for that SHA and the run state is `grading`.
- Given CI is green, every Holdout Scenario passed at the SHA, the verdict is `approve` and `risk_flags` is
  empty, then the grade is `gold`.
- Given every Gold check passes and `risk_flags` names one path in `always_review`, an added or
  major-version dependency, a blocking schema or API change, or a quality weakening, then the grade is
  `silver` and each flag names its path.
- Given a compatible upgrade, a minor additive verdict-only change, a large diff, or a run that spent four
  Review Cycles, then no flag is raised.
- Given an added dependency the Blueprint plans, then the grade is `silver` because no record holds the
  Blueprint's dependency list, and the Delivery Manager says in the PR thread why it is planned; the grade
  is not rewritten.
- Given any check fails, or the PR touches a Protected path outside its AD-23 row, then the grade is
  `bronze`, `failed_checks` names it, and the DM's next claim spends one Review Cycle.
- Given the same inputs at the same SHA, then the grade, the failed-check list and the flag order are the
  same every time.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

**Why the grade sits inside `ExecuteRequestUseCase`.** `modules.md:149` puts it there, and the request
already carries the caller check, the pause check, the replay of a cut request and the inbox answer.
A separate use case would duplicate all four.

**Order of the writes.** `grade.pr` goes before the state record. A crash between them leaves the run in
`reviewing` with a grade; the retry replays the record (same `request_id`) and writes the state move, so the
pair converges. The reverse order would leave `grading` with no reason on file.

**The flag set is seven, not eight.** `P_GRADE_PR.schema.json:46-54` and `grade.pr.md:32` name
`always-review`, `unplanned-dependency`, `major-upgrade`, `breaking-schema`, `breaking-api`,
`weakened-test`, `loosened-quality`. FR-33's fourth bullet splits into the last two, so "a
`quality-weakened` result" is two names, and the AC's six causes map onto seven flags.

**The diff a flag reads.** `git.md:32` gives `risk_flags` the diff, and CI compares against the PR's merge
base (`quality_app.py:120-138`), so the grade uses `merge_base(origin/staging, sha)` as the base for
`changed_paths`, `file_at` and the test inventory. One base, one answer, and the same base the carrier used.

**Why the dependency question has no config input.** The User ruled on 2026-11-05 that the dependency
question is the AI's and the leader's call, not configuration. So `risk_flags` takes no planned list: an
added name raises `unplanned-dependency`, a name that crosses a major raises `major-upgrade`, and the
Delivery Manager answers a planned dependency in the PR thread. AC 4's "a dependency the Blueprint plans
raises no flag" is therefore deferred, not faked — see the frontmatter entry whose Blocker names
`06-data-modeling/factory-plan.schema.json`.

**The `CF304` wording change.** The approved detail change to `01-project-structure/error-codes.md:28` is in
`.ai-aftifacts/implementation-artifacts/correct-course-5-6-grade-cf304-clause.md`; the code follows it.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- PASS: `944 files already formatted`, exit 0.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- PASS: `All checks passed!`, exit 0.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  PASS: `4498 passed` (baseline 4376; this Story adds 122 tests).
- `node --test "installer/**/test_*.mjs"` -- PASS: `36` tests, `36` pass, unchanged.

**Manual checks:**
- `git diff --stat` touches no file under `.ai-aftifacts/planning-artifacts/` and no record schema. PASS.
- `celestia request` with `action: grade` against a seeded home is not run on the host; TC-5.6-01 and
  TC-5.6-04 cover it on the VM.

### UAT

Run `tests/uat/run/2026-11-05-10/` on the Tart VM `factory-lab`, headless: 5 PASS, 0 FAIL, 0 BLOCKED;
29 of 29 checks passed. No product defect. No real GitHub, product repo or User keychain was touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.6-01 | PASS | `tests/uat/run/2026-11-05-10/` | `grades.jsonl` read `gold [] []` at sha `6e7f8fd4c80b`, the state log read `reviewing grading True 51`, and one `request-outcome` item reached the DM inbox (8/8) |
| TC-5.6-02 | PASS | `tests/uat/run/2026-11-05-10/` | `grades.jsonl` read `silver []` with `risk_flags: [{"flag": "always-review", "path": "src/auth/login.py"}]`, and the state was `grading` (4/4) |
| TC-5.6-03 | PASS | `tests/uat/run/2026-11-05-10/` | `grades.jsonl` read `bronze ['factory-quality/tests']` with `risk_flags: []`, and the claim wrote `grading claimed 2 0`, so the Review Cycle rose to 2 (5/5) |
| TC-5.6-04 | PASS | `tests/uat/run/2026-11-05-10/` | After `staging` moved, the second grade answered `accepted accepted True`, `grades.jsonl` held one record, `state.jsonl` held 2 lines and one `"to":"grading"` row (6/6) |
| TC-5.6-05 | PASS | `tests/uat/run/2026-11-05-10/` | The added `left-pad` graded `silver` with `[{"flag": "unplanned-dependency", "path": "package.json"}]`; the compatible bump graded `gold [] []` (6/6) |

Run `tests/uat/run/2026-11-05-09/` ran the same five cases first: 0 PASS, 5 FAIL, 21 of 29 checks, and every
failure sat in the case material, not the product — five defects: the seeds wrote check runs with no
`app.slug`, so `check_runs`' App filter dropped every run and every grade read `bronze ['factory-quality']`;
TC-5.6-03 grepped a `run set` answer for `state`, which `agent.run.set` does not return; TC-5.6-04 wrote into
`scratch-5604-move/src/` with no `mkdir -p`; TC-5.6-04 read `state` at the top level of an answer that carries
it under `data`; and TC-5.6-04 grepped `"to": "grading"` with a space where the record writer emits compact
JSON. Run `2026-11-05-10` repeats none of them.

**AC coverage:** AC 1 by TC-5.6-01 for the `grade.pr` at the SHA and the `reviewing → grading` move; AC 2 by
TC-5.6-01 for `gold` with both arrays empty; AC 3 by TC-5.6-02 for `always-review` and TC-5.6-05 for
`unplanned-dependency`, each naming its path; AC 4 by TC-5.6-05's compatible bump that raises no flag; AC 5 by
TC-5.6-03 for `bronze` with the failed check and the one Review Cycle the claim spends; AC 6 by TC-5.6-04 for
the answered record and the single state move; AC 7 by `test_pr_grade.py`'s determinism test, not by a UAT.

**What stays unproven:** the grade judges only the Holdout results a Story wrote, because no record names the
Scenarios it must run, so a Story that planned three and recorded one can still grade `gold` (the first
`deferred:` entry); a dependency the Blueprint plans still raises `unplanned-dependency` and grades `silver`,
because no record holds the Blueprint's dependency list, so the Delivery Manager's judgement is text only (the
sixth entry, AC 4's second clause); and the answered `grade.pr` carries no diff identity, so after `staging`
moves the same SHA answers a grade computed against an older base (the second entry).

## Deferred

See the frontmatter `deferred:` list: the criterion result, the thread agreement, the check-run output, a
dependency list in `factory-plan`, the check-run names, and `shared-domain.md`'s `GitHubApi` row. The `CF304`
wording is approved as a detail change and moves to the correct-course proposal.

## UAT cases

**TC-5.6-01 — A clean PR grades Gold and the run moves to `grading`.** Seeds a scratch home, one Story at
`reviewing` with `validated_sha` at the PR head, a `story/5-6-…` PR at that SHA in the fake `gh`, every check
green plus `quality-weakened: success`, one Holdout result `pass` at the SHA, and the verdict file
`reviews/<pr>/<sha>.json` with `verdict: approve` and no finding. The DM runs `celestia request grade`. It
then reads `runs/5-6/grades.jsonl` (one `grade.pr`, `grade: gold`, both arrays empty), the newest
`run-state` record (`from: reviewing`, `to: grading`, the SHA and the PR) and the `request-outcome` item.

**TC-5.6-02 — A path in `always_review` grades Silver and names it.** The same home, with
`always_review = ["src/payments/**"]` in the deployed `factory.toml` and the PR changing
`src/payments/refund.py`. `grades.jsonl` holds `grade: silver` and `risk_flags: [{flag: always-review, path:
src/payments/refund.py}]`, and the state is `grading`.

**TC-5.6-03 — A failing check grades Bronze and the claim spends one Review Cycle.** The same home, with
`factory-quality/tests: failure` in the seeded checks and the run at `review_cycle` 1. `grades.jsonl` holds
`bronze` with `failed_checks: ["factory-quality/tests"]`, and the DM's `celestia run set` `to: claimed` moves
the run and writes `review_cycle` 2.

**TC-5.6-04 — A second grade at one SHA answers the first.** After TC-5.6-01, `staging` moves, and a
second `celestia request grade` with a new `request_id` answers the first grade, `grades.jsonl` still holds
one record, and `state.jsonl` has one `grading` record.

**TC-5.6-05 — A new dependency grades Silver and a compatible upgrade does not.** The same home, in two
runs. First the PR adds `"left-pad": "^1.3.0"` to `package.json`: `grades.jsonl` holds `silver` with
`risk_flags: [{flag: unplanned-dependency, path: package.json}]`. Second, a PR that only moves an existing
dependency from `^1.2.0` to `^1.3.0` grades `gold` with `risk_flags: []`. The seeded checks, Scenarios and
verdict are the same in both runs, so the dependency is the only difference.

**The review round's decisions (2026-11-05).**
- An existing `grade.pr` for the same PR and SHA is the answer, so a moved `staging` cannot change a
  grade or hit `REQUEST_ID_REUSED`; the `SECOND_GRADE` row states this rule.
- `factory-quality` must be present and green, not only every other check; a partial CI post is Bronze.
- A check that has not finished is `CF304`, not Bronze: a CI race must not spend a Review Cycle.
- A merged or closed PR is `CF101`, the code the merge path answers for a PR that is not open.
- An empty diff is Bronze naming `review`: there is nothing to review.
- `always_review` treats a bare area as `<area>/**` and compares case-insensitively, as `protected_path`
  does.
- A lockfile is a dependency change: a new name is `unplanned-dependency`, a major bump
  `major-upgrade`, and a compatible bump raises nothing.
- An `approve` verdict that still holds any finding is not Gold: the finding takes the `breaking-schema`
  or `breaking-api` flag the design already has (`epics.md:1581,1584`). A `should-fix` finding is an open
  finding, and the flag set has no other name.
- A Silver grade opens one `silver-review` Escalation naming every flag and path (`EscalationKind`
  already carries it; `agent.escalation.open.md:35` requires `pr` and `sha`).
