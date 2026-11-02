---
title: 'Story 3.4 — Setup Stories first when the repo is not ready'
type: 'feature'
created: '2026-11-02'
status: 'in-review'
route: 'dispatch'
review_loop_iteration: 0
context:
  - .ai-aftifacts/implementation-artifacts/epic-3-context.md
baseline_commit: 'ef023202bee1a4d83a629f594a789db99185e297'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing grades a repo's readiness, so the PO cannot know that a repo has no CI, no PR
template or no way to start the app, and the first feature Story runs with app validation and the
Quality Contract unable to work. The Factory also plans no setup work at the front of the build order.

**Approach:** Add the pure `readiness_grade` rule over eight named checks, a `GradeReadinessUseCase` that
answers the six Bronze and Silver checks from the `staging` tree and the config and writes
`grade.readiness`, a `GradeReadinessCommand` that `control` sends right after `SyncStagingCommand`, and
the `factory-po` skill section that turns a grade below Silver, or a stack that was never set, into
`kind: setup` Stories at the front of the plan, whose PR targets `main`.

## Boundaries & Constraints

**Always:** the check ids and their pass conditions are the table in
`01-project-structure/shared-domain.md`; the grade is the highest tier whose checks all pass and
`failed_checks` lists every failing id across all tiers; the record carries `trigger: start` with neither
`previous` nor `merge_pr` at start; `readiness_grade` imports the standard library only; the use case
reads the files, the config and the record store, and calls the rule; a setup PR takes `kind: setup` and
`story_id` and targets `main`, so only the User merges it.

**Never:** refuse the start because a stack setting is empty (D28); plan a setup Story for a Gold check;
let the PO choose a PR base; write to `main`; touch `holdouts/`; hand-edit `_bmad/`, `.claude/skills/bmad-*`
or anything under `.ai-aftifacts/planning-artifacts/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| READY_REPO | README, `.gitignore`, Blueprint, CI workflow, PR template, `app_start_command` set | `grade: silver`, `failed_checks: [ci-green, holdouts-on-staging]` | N/A |
| NO_CI | the same repo without `.github/workflows/` | `grade: bronze`, `failed_checks` names `ci-workflow` | N/A |
| STACK_NOT_SET | the `other` preset, so `app_start_command` is `""` | `app-start` fails, `grade: bronze` | N/A |
| EMPTY_REPO | no README, no `.gitignore`, no Blueprint | every Bronze id in `failed_checks` | N/A |
| MERGE_TRIGGER | `trigger: merge` with the previous grade and PR number | the record carries `previous` and `merge_pr` | N/A |
| NO_STAGING_COMMIT | the tree has no HEAD | nothing is written | `CF604` naming `staging` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/readiness_grade.py` — the pure rule: the eight ids, the three
  tiers, `ReadinessGrade(grade, failed_checks)`.
- `runtime/celestia/shared/domain/rules/blueprint_parts.py:34` — `check_blueprint(files).missing`, the
  `blueprint` check.
- `runtime/celestia/shared/domain/entities/config.py:51` — `app_start_command: str | None`; `None` is
  `""` in the file (D28).
- `runtime/celestia/shared/domain/rules/protected_path.py:11` — `BLUEPRINT`, the Blueprint folder below
  the repo root.
- `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py` — the use case: the six
  answers, the record, the presenter.
- `runtime/celestia/modules/delivery/commands/grade_readiness_command.py`,
  `commands/handlers/grade_readiness_handler.py` — the command and its handler.
- `runtime/celestia/modules/control/usecases/start_factory_usecase.py:97` — the command is sent right
  after `SyncStagingCommand`.
- `runtime/celestia/apps/runner_app.py:593` — the handler, over `home.gate / MERGE_WORKTREE`: the tree
  the sync just pushed.
- `runtime/celestia/shared/domain/rules/github_writes.py:33,41` — `setup` already maps to base `main`
  and Role `dev`; only the `story_id` rule was missing.
- `skills/factory-po/SKILL.md` `### Setup Stories first` — the deliverable text; outside the generated
  `<!-- commands:start -->` block.
- `runtime/celestia/shared/files/repositories/po_skill_section.py` — reads one skill section and its
  plan example; both PO-skill test modules use it.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/readiness_grade.py` — the pure rule — the AC's grade and
  `failed_checks` need one home that a table fixture can prove.
- [x] `runtime/celestia/shared/domain/rules/test_readiness_grade.py` — a table fixture over nine answer
  sets — the rule is pure, so every tier and every failure combination is a row.
- [x] `runtime/celestia/modules/delivery/models/{requests,presenters}/` — `GradeReadinessRequest` and
  `GradePresenter` — the module's return-type rule (a use case behind a command returns a presenter).
- [x] `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py` — the six answers, the
  record write — the design puts the grade in `delivery`.
- [x] `runtime/celestia/modules/delivery/commands/` — the command, the handler, `COMMAND_HANDLERS` —
  `control` imports the command class only (guide §3.3).
- [x] `runtime/celestia/modules/control/usecases/start_factory_usecase.py` — send the command after the
  sync — the record must exist before the PO session starts.
- [x] `runtime/celestia/apps/runner_app.py` — build and register the handler — a class not built there
  fails the start.
- [x] `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py` — require
  `story_id` for `setup` too — the amended `agent.pr.open` says so.
- [x] `skills/factory-po/SKILL.md` — `### Setup Stories first` with the check table, the D28 rule, one
  example and the setup PR rule — the PO plans from this text.
- [x] `runtime/celestia/shared/files/repositories/test_po_skill_setup_stories.py` — five tests: the rule
  lines, the eight check ids, the per-check sentence, the setup Story before the feature Story, and the
  example setup Story's Quality Contract keys — the skill text is the deliverable, so the suite reads it
  and runs its example.
- [x] `tests/uat/testcases/TC-3.4-*.md`, `tests/uat/test-plan.md` — three cases and their rows.

**Acceptance Criteria:**
- Given a Factory start, when the runner grades the repo, then `grades/readiness.jsonl` holds one
  `grade.readiness` with `trigger: start`, the graded SHA, the tier and every failed check id.
- Given a stack that was never set, when the PO reads the grade, then it plans one `kind: setup` Story
  first that sets `app_start_command` and every empty Quality Contract command.
- Given a grade below Silver, when the PO plans, then it plans one `kind: setup` Story per failed Bronze
  or Silver check, before any feature Story.
- Given a setup Story, when its PR opens with `kind: setup`, then it targets `main` and needs `story_id`.

**AC coverage:**
- AC1 → `shared/domain/rules/test_readiness_grade.py`, `modules/delivery/usecases/test_grade_readiness_usecase.py`,
  TC-3.4-01.
- AC2 → `test_po_skill_setup_stories.py::test_should_name_every_setup_rule_when_the_po_reads_the_setup_section`
  and `…::test_should_name_the_quality_contract_keys_when_the_example_setup_story_is_read`, TC-3.4-02.
- AC3 → `test_po_skill_setup_stories.py::test_should_state_one_setup_story_per_failed_check_when_the_po_reads_the_setup_section`
  and `…::test_should_plan_the_setup_story_before_the_feature_story_when_the_example_is_the_plan`, TC-3.4-02.
  The first asserts the section's own sentence: one `kind: setup` Story for each failed check of the Bronze
  and Silver tiers, at the front of the `stories` list, before any feature Story.
- AC4 → `modules/github_writes/usecases/test_open_pr_usecase.py`, TC-3.4-03.

## Implementation Notes

- **The command carries `trigger`, not only the SHA.** `modules.md` gives the payload `{staging_sha}`, but
  the amended record requires `trigger` (`start` | `merge`) and only the sender knows it. The command
  therefore carries `trigger` and, for a merge, `previous` and `merge_pr`; the use case names the SHA it
  graded (the tree's `HEAD`), so the SHA cannot disagree with the tree. This needs a one-line
  `modules.md` correction (deferred).
- **Six answers, not eight.** The two Gold checks answer no: the App Validator's Holdout results on the
  `staging` SHA and the CI results arrive with the grading path (Epic 4). A record that said `gold` today
  would be false, and `failed_checks` naming `ci-green` says exactly what is unproven.
- **The graded tree is `gate/merge/`.** The sync leaves that worktree at `staging` HEAD, and on a first
  start `work/staging/` does not exist yet, so the use case reads the gate worktree.
- **`app-start` reads the config, not the repo.** D28 says `""` means not set, and `FactorySettings` keeps
  it as `None`, so the check is `app_start_command is not None`.
- **The setup guard is a separate gap.** AD-9's Protected Files hook binds by Role, and `WRITABLE[Role.DEV]`
  is empty, so a Dev Agent's setup Story is denied `.github/workflows/**` and `.factory-runtime/**`
  (deferred: needs a spine decision).

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` — expected: `847 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` — expected: `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` —
  expected: `2570 passed`.
- `node --test "installer/**/test_*.mjs"` — expected: `36 pass`, `0 fail`.
- `uv run --no-project tools/render_agent_commands.py --check` — expected: exit `0`, no output.
- `uv run --no-project runtime/celestia/apps/cli_app.py install-check` — expected: `All 5 tools pass.`

**UAT:** TC-3.4-01, TC-3.4-02 and TC-3.4-03 run on `factory-lab` by the verifier, with `tart-box start`
before the run and `tart-box stop` before the summary.

**Results (2026-11-02):**
- `ruff format --check`: 847 files already formatted.
- `ruff check`: all checks passed.
- `pytest -q`: 2570 passed.
- `node --test "installer/**/test_*.mjs"`: 36 pass, 0 fail.
- `tools/render_agent_commands.py --check`: exit 0, no output.
- `install-check`: all 5 tools pass.
- TC-3.4-01, TC-3.4-02, TC-3.4-03: PASS on `factory-lab`,
  `tests/uat/run/2026-11-02-06/`. The real start wrote one `grade.readiness` with `trigger: start`,
  no `previous`, no `merge_pr`, grade `bronze`, and it validated against the bundled schema.
- `tart-box status` after the run: `tart-box: factory-lab is off`.
- Independent review (`bmad-code-review`) returned changes requested on one blocker and four majors; all
  are fixed or registered with a named blocker. Two verification passes falsified the new tests with a
  real red assertion each time.
- `app-start` now answers from the graded tree's config, so a repo whose `staging` tree lacks
  `.factory-runtime/config/factory.toml` fails the check even when the deployed config sets a command.
