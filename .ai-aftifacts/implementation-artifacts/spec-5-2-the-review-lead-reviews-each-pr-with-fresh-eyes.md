---
title: '5.2 The Review Lead reviews each PR with fresh eyes'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '7c235dbdb0adb7d94251feebdac8697ceba5ab58'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/error-codes.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/holdout.result.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.run.set.md'
deferred:
  - summary: >-
      Criterion gap: `CF304` cannot prove the App Validator passed every acceptance criterion, because no
      record kind holds a criterion result; the gate reads at least one holdout result and the SHA the
      last `validating` move itself recorded.
    evidence: >-
      `02-factory-records/_catalog.json` holds 33 kinds and none of them is a criterion result; the
      Validator skill records only Scenarios (`skills/factory-validator/SKILL.md` step 10), and
      `designs/README.md:168` and `epics.md:1500` both demand every criterion. A criterion that fails
      without a Scenario failing is invisible to the runner. Blocker: `02-factory-records/_catalog.json`
      must add a criterion-result kind, or an AC that folds criteria into `holdout.result`. Severity: high.
  - summary: >-
      `CheckRun` carries `name`, `status` and `conclusion` only, so the review packet names each check's
      conclusion but not the `quality-weakened` carrier's per-kind lines.
    evidence: >-
      `shared/domain/types/github_objects.py:50-55` and `04-egress-api/github.md:36` name no output
      field, so a packet cannot show `loosened-quality: <name> 80 -> 60` or `weakened-test: <path>`. The
      reviewer sees that a check was weakened, not which one or how. Blocker: the design package, which
      Story 5.6 inherits too (5.1's first `deferred:` entry). Severity: medium.
  - summary: >-
      The review packet has no design row: `agent.run.set`'s Result table names three fields, so the
      packet travels as a fourth one that only this code knows.
    evidence: >-
      `03-ingress-api/rpc/agent.run.set.md:36-40` lists `record_id`, `from` and `to`, and no
      design page names a packet shape. The RPC validates request params only (`rpc_server.py:224`), so
      the field works today, but the published contract does not carry it. Blocker:
      `bmad-correct-course` on `03-ingress-api/_api.json` and `agent.run.set.md`. Severity: medium.
  - summary: >-
      Nothing turns the `quality-weakened` carrier into a `risk_flags` entry, so a weakened PR is
      reviewable but not yet Silver.
    evidence: >-
      `shared/domain/rules/` holds no `risk_flags` and `pr_grade`; `ExecuteRequestUseCase`'s
      `BUILT_ACTIONS` (`:87`) omits `grade`. This Story reads the carrier as a passing conclusion, which
      is what `lesson_evidence.PASSING` already answers. Blocker: Story 5.6. Severity: medium.
  - summary: >-
      `04-egress-api/github.md:36` names `SubmitVerdictUseCase` as the only `CF304` reader of check runs,
      so the contract does not show that `SetRunStateUseCase` reads them too.
    evidence: >-
      `modules.md:283` already gives `reviewing` the `CF304` check through `GitHubApi`, so the
      behaviour is designed and only the egress row is short one caller. Blocker: the design package.
      Severity: low.
  - summary: >-
      `configuration.md:58` says the Review Lead's model differs from the Dev Agent's but no design row
      says config load refuses a shared model.
    evidence: >-
      `configuration.md:34-58` describes the Profiles and their models; `error-codes.md`'s `CF608`
      row speaks of "a setting has a wrong value". The refusal is this Story's AC (`epics.md:1509-1510`)
      and the message names the file and key. Blocker: the design package, one sentence in
      `configuration.md`. Severity: low.
  - summary: >-
      `shared-domain.md:123` lists the `GitHubApi` methods and omits `check_runs`, which this Story and
      Story 5.6 both read.
    evidence: >-
      `shared/domain/apis/github_api.py:80` and `04-egress-api/github.md:36` carry the method; the
      interface table does not. Inherited from Story 4.11's `deferred:` list. Blocker: the design
      package. Severity: low.
  - summary: >-
      The reviewer subagent is named in AD-21 and the Review Lead skill but has no page in
      `05-claude-code-integration/`, and no check proves a subagent's tokens reach the meter.
    evidence: >-
      `05-claude-code-integration/README.md:11-18` lists six exchanges and no subagent;
      `status-line.md:20` states `cost.total_cost_usd` includes subagents, which is an assumption until
      the smoke test runs. Blocker: the design package, and R5's measurement. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `SetRunStateUseCase` answers `CF611` for `to: reviewing`
(`set_run_state_usecase.py:143-148`), so no Story can leave `validating` and Epic 5's review path never
starts. Nothing refuses a review before CI and the App Validator have passed, nothing gives the Review
Lead the CI results (it holds no GitHub token, AD-14), and nothing stops a Review Lead Profile from
naming the Dev Agent's model, which would make the "separate, stronger Agent" a second pair of the same
eyes (FR-9, AD-21).

**Approach:** build the `reviewing` move. The use case reads the SHA's check runs and the Story's holdout
records once, refuses with `CF304` unless CI is green and the App Validator validated that SHA with every
Holdout Scenario passing, then writes the move and answers with a packet holding only those two facts. A
pure rule module decides and renders both. Config load refuses a shared model. The skill text starts one
fresh reviewer subagent per PR SHA with that packet.

## Boundaries & Constraints

**Always:** `CF304` only on a `reviewing` move; every other move reads no GitHub and writes its answer as
it does today. The gate reads the SHA the caller names and the SHA the `validating` move recorded, and
refuses when they differ, because a review of another commit is not a review of this PR. The packet holds
a check's name and conclusion and a Scenario's id and result, nothing else. A packet line for a check that
did not finish says so. `shared/domain/` stays standard library only. A Profile is Protected: only the
User changes a model (AD-9).

**Never:** no holdout text, Lab Diary or Lab note in the packet; the holdout record has no text field and
the packet adds none. No GitHub write. No `review.verdict`, no `pr_grade`, no `request grade` — Stories
5.3 and 5.6 own them. No new record kind and no change to `shared/domain/types/github_objects.py`. No new
`CF<NNN>`: `CF304` and `CF101` are in `error-codes.py` and in `agent.run.set.md`. No change to the design
package.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| READY | `factory-quality` and every other check `success`; the `validating` move named this SHA; every holdout `pass` | one `validating → reviewing` record; `review_packet` names each check and each Scenario | N/A |
| NO_SHA | `to: reviewing` with no `sha` | nothing written | `CF101`, "sha: a `reviewing` move names the SHA under review" |
| CI_RED | one check `failure` | nothing written | `CF304`, naming each failing check |
| CI_UNFINISHED | one check `in_progress` | nothing written | `CF304`, naming that check |
| CI_ABSENT | the SHA has no check run | nothing written | `CF304`, "no check ran at `<sha7>`" |
| WEAKENED | `quality-weakened` is `neutral`, the rest `success` | the move happens; the packet shows `quality-weakened: neutral` | N/A |
| OTHER_SHA | the `validating` move named another SHA | nothing written | `CF304`, naming both SHAs |
| NO_VALIDATION | the last `validating` move named no SHA | nothing written | `CF304`, "the App Validator validated no SHA" |
| HOLDOUT_FAILED | one `holdout.result` at this SHA is `fail` | nothing written | `CF304`, naming the `scenario_id` |
| HOLDOUT_RERUN | the same `scenario_id` recorded `fail` then `pass` | the move happens; the packet shows the last result | N/A |
| NO_HOLDOUTS | the Story has no `holdout.result` at this SHA | nothing written | `CF304`, "no Holdout Scenario ran at `<sha7>`" |
| OTHER_SHA_HOLDOUT | a result for another SHA sits in the same log | nothing written; it is not read and not shown | `CF304`, no Holdout Scenario at this SHA |
| SHARED_MODEL | `profiles/review-lead.toml` names the Dev Agent's model | config does not load | `CF608`, naming the file and `model` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:133-149` -- `_moved`: the `elif request.to
  is REVIEWING` branch at `:143` raises `CF611` today. Replace it with the gate; keep the `_plan_check`
  read before it so `CF411` still answers first. `_fields` (`:241-264`) already writes `pr` and `sha`.
- `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py:635-655` -- the `CF611` test to
  replace. `_world` (`:110-150`) builds the use case; `_seed_run` (`:171-178`) seeds a state. Add a fake
  `check_runs` and pass it to the constructor.
- `runtime/celestia/modules/story/models/presenters/run_state_presenter.py:7-17` -- `to_data()` returns three
  keys; add the packet only when the move is `reviewing`, so every other answer keeps its exact shape.
- `runtime/celestia/modules/clocks/usecases/test_run_health_digest_usecase.py:88-101` -- `FakeChecks`, the
  shape to copy for the fake `check_runs` in this Story's test.
- `runtime/celestia/shared/domain/rules/lesson_evidence.py:18,52-55` -- `PASSING` and
  `all_checks_passed`: the review gate reads its own `REVIEW_PASSING` set, because a skipped check is not
  green here.
- `runtime/celestia/shared/domain/rules/readiness_grade.py:1-37` -- the pure-rule module shape: docstring
  naming the requirement, module constants, frozen dataclass, one function.
- `runtime/celestia/shared/domain/rules/record_files.py:29-48` -- `record_source("holdouts",
  story_id=...)` answers `runs/<id>/holdouts.jsonl`.
- `runtime/celestia/shared/domain/rules/record_catalog.py:71-76` -- the `holdouts` entry, so the path needs
  no literal.
- `runtime/celestia/modules/story/usecases/record_holdout_result_usecase.py:109-118` -- the fields a result
  carries: `target`, `scenario_id`, `sha`, `result`, `story_id`. `target` is `story` for a Story run.
- `runtime/celestia/shared/config/load_config.py:38-62` -- `load_config` builds `profiles` at `:45`; the
  model rule goes after it. `_validate` (`:107-116`) is the `CF608` shape to copy: it names file and key.
- `runtime/celestia/shared/config/test_load_config.py:38-63` -- the first test asserts both Profiles; add the
  model comparison there and a new refusal test. `install_config` copies `runtime/config/`, so a test edits
  `profiles/review-lead.toml` in the copy.
- `runtime/celestia/shared/files/repositories/po_skill_section.py:9-22` -- `section(heading, skill)` reads one
  skill section; `test_validator_skill_validation.py` is the wording-per-clause pattern to copy.
- `runtime/celestia/apps/runner_app.py:390` and `:622-633` -- `github` is built at `:390` and the story
  controller at `:622`; pass `github` to `SetRunStateUseCase`. `apps/test_runner_app.py` pins no constructor,
  so it needs no edit.
- `skills/factory-review-lead/SKILL.md:33-59` -- `## Holdout Scenarios` and `## Lab work you can read`; the
  new section goes after them. `:147-153` already lists `run set` for this Role.
- `runtime/celestia/shared/domain/entities/run.py:66,89` -- `Run.sha` is the last SHA a move recorded and
  `Run.validated_sha` is only the last `validating` move's own SHA, which is the gate's to read.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/review_packet.py` -- NEW: `GATE_CHECK`, `NO_SCENARIO`,
  `review_refusal(checks, holdouts, sha, validated_sha)`, `review_packet(sha, checks, holdouts)` -- the
  whole `CF304` decision and the packet in one pure place. `holdouts` is `Iterable[Record]`, as
  `build_result.py` reads records.
- [x] `runtime/celestia/shared/domain/rules/test_review_packet.py` -- NEW: one case per matrix row, plus a
  re-run, a foreign-SHA result and the packet's exact lines.
- [x] `runtime/celestia/modules/story/usecases/set_run_state_usecase.py` -- EDIT: take `GitHubApi`; require
  `sha` on `reviewing`; read the checks and the Story's holdout records once; refuse `CF304`; answer the
  packet.
- [x] `runtime/celestia/modules/story/models/presenters/run_state_presenter.py` -- EDIT: one optional
  `review_packet` field, present in `to_data()` only when the move is `reviewing`.
- [x] `runtime/celestia/modules/story/usecases/test_set_run_state_usecase.py` -- EDIT: replace the `CF611`
  test with the ready, red-CI, other-SHA, no-sha and no-GitHub-on-other-moves cases.
- [x] `runtime/celestia/shared/config/load_config.py` -- EDIT: `_check_review_lead_model(profiles)` after
  `:45`, refusing `CF608` when the two models match.
- [x] `runtime/celestia/shared/config/test_load_config.py` -- EDIT: one refusal test, and the model
  comparison in the first test.
- [x] `skills/factory-review-lead/SKILL.md` -- EDIT: `## Review a Story PR` after `## Lab work you can read`:
  the move, the packet, one fresh subagent per PR SHA, every changed file and line, Blueprint fit and
  maintainability, and the three things it may never hold.
- [x] `runtime/celestia/shared/files/repositories/test_review_lead_skill_review.py` -- NEW: one wording per
  clause of the AC, and the section's place.
- [x] `runtime/celestia/apps/runner_app.py` -- EDIT: pass `github` to `SetRunStateUseCase`.
- [x] `tests/uat/testcases/TC-5.2-*.md` and `tests/uat/test-plan.md` -- NEW: five cases, three runnable.

**Acceptance Criteria:**
- Given a Story PR at a SHA, when the Review Lead moves the run to `reviewing`, then the runner refuses with
  `CF304` and writes nothing unless CI is green at that SHA, the App Validator validated that same SHA, and
  at least one Holdout Scenario passed on it.
- Given the review starts, then the answer carries a packet of the CI results and the holdout ids with pass
  or fail, and of nothing else.
- Given the review starts, then the `factory-review-lead` skill starts one fresh reviewer subagent for that
  PR and SHA with the packet plus the Blueprint sections in `blueprint_refs`, the Story and the diff, and
  tells it to review every changed file and line for Blueprint fit and maintainability.
- Given config is loaded, then a Review Lead Profile whose `model` equals the Dev Agent's is refused with
  `CF608` naming the file and the key.

## Implementation Notes

**A repeated `reviewing` call answers the packet again.** A cut RPC retried with the same `request_id`
would otherwise get the record with no CI lines and could never review that SHA. `_answer_packet` reads
the same SHA again and answers the packet; a read that fails answers no packet and logs, because the move
is already a fact and an error for it would be a lie (the same rule as the dispatch and the park).

**The refusal order is SHA, then CI, then Holdout Scenarios.** A valid review of another commit is the
first thing to say, and it is the one fact no later read can repair.

**The UAT list is four runnable cases and one BLOCKED.** The task line says "three runnable" and the list
below it names TC-5.2-01 to 04 as runnable, so the list wins: 01 to 04 run, 05 is BLOCKED.

## Spec Change Log

- 2026-11-04, review round 1: `CF304` now reads the SHA the last `validating` move itself recorded, not
  `Run.sha`, and requires at least one `holdout.result` at the review SHA. A `skipped` check no longer
  passes the review gate. The model rule compares both Profile models through `canonical_model`. Matrix
  rows `NO_VALIDATION`, `NO_HOLDOUTS` and `OTHER_SHA_HOLDOUT` follow.

## Review Triage Log

## Design Notes

**Why the packet travels in the answer.** The Review Lead holds no GitHub token (AD-14): the runner is the
only reader of check runs (`04-egress-api/github.md:36`), and it is the only reader of `.factory/` records
outside the `records` commands. The gate already holds both facts at the moment it decides, so handing them
over costs one read and one field. The Blueprint sections, the Story and the diff stay with the skill,
because it can read them and because a 2,000-line diff does not belong in an RPC answer. The design gap is
the third `deferred:` entry.

**Why the `validating` SHA, not a "validated" flag.** No record says "the App Validator passed the
criteria" (first `deferred:` entry), so the two facts a record can prove are: the Validator took this SHA,
and at least one Holdout Scenario passed on it. `Run.validated_sha` is the SHA the last `validating`
move itself carried (`run.py:89`), not `Run.sha`: a `validating` move that names no SHA leaves the
claim's start commit in `Run.sha`, and that stale SHA must never stand in for a validation. A Story
whose Validator recorded no SHA, or no Holdout Scenario at that SHA, refuses; neither half reads as a
pass.

**Why a review-specific pass set.** A `factory-quality` run GitHub `skipped` proves nothing about the
PR, so this gate reads `success` and `neutral` only. `lesson_evidence.PASSING` stays as it is, because
a lesson's merged-PR evidence and the health digest have their own reading of a skipped check.

**The packet's shape.** Two sections, one line per fact, in name order and id order so two reads of one
SHA answer the same text:

```
## CI at 3f9a1c2
factory-quality: success
factory-quality/tests: success
quality-weakened: neutral

## Holdout Scenarios at 3f9a1c2
HS-07: pass
```

A check that did not finish reads `<name>: in_progress`. The packet says `(no Holdout Scenario ran at
this SHA)` when none is at the SHA, and the gate refuses that SHA. The last result of a `scenario_id`
wins, because a Validator may re-run one after a `fail → claimed → building` loop, and a result for
another SHA is not shown.

**Why the model rule compares the two canonical values.** `configuration.md:58` states the intent, and
the shipped Profiles already differ (`dev.toml` `claude-sonnet-5-5`, `review-lead.toml`
`claude-opus-5-5`). The comparison reads both file values through `canonical_model`, the same
normalisation the launch path uses (`claude_provider.py:66-72`), so `sonnet`, a case variant and a
spacing variant all name the Dev Agent's model. The provider's user-specific alias mapping is still a
launch-time read, and config load runs without it.

## Verification

**Commands (2026-11-04, `feat/5-2-review-lead-reviews-each-pr`, review round 1):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `928 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4104 passed`, 10 more than the 4094 round-1 baseline, no failure.
- `node --test "installer/**/test_*.mjs"` -- `tests 36, pass 36, fail 0`.

**What runs, and what is only static:**
- Runs: `test_review_packet.py` (17 cases: every I/O matrix row of the gate except `NO_SHA` and
  `SHARED_MODEL`, including a `skipped` check, no result at the SHA and a foreign-SHA-only log; the
  rerun; the packet's exact lines), `test_set_run_state_usecase.py` (the ready move with its packet, a
  red check, another SHA, a failed holdout, a `validating` move with no SHA, no holdout at the SHA, a
  missing `sha`, no GitHub read on another move, the repeated call's packet), `test_run.py`
  (`validated_sha` keeps the `validating` record's SHA when a later move records another, and answers
  none when that move named none), `test_load_config.py` (the shipped models differ; `sonnet` against
  `claude-sonnet-5-5` and a case/spacing variant refuse `CF608`; different families load),
  `test_review_lead_skill_review.py` (each AC clause, including the give-sentence, and the section's
  place).
- Static only: TC-5.2-05, because a reviewer subagent's own prompt is visible only inside a real Claude
  Code session. The other four UAT cases ran; see `### UAT` below.

### UAT

Run `tests/uat/run/2026-11-05-02/` on the VM `factory-lab`, headless: 4 PASS, 0 FAIL, 1 BLOCKED; 30 of 30
assertions passed. No product defect. Each case used the Story 3.7 scratch harness in the guest, with a
shimmed `gh`, a scratch Factory home and the private tmux server; the User's Mac, keychain and product
repo were untouched. Every observation reads a record, a JSON answer or a log; no case needed `cua-vm`.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.2-01 | PASS | `tests/uat/run/2026-11-05-02/` | `celestia run set` answered `CF000` `validating → reviewing`; `state.jsonl` grew to 4 records ending `review-lead validating reviewing 3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345 42`; `data.review_packet` was exactly the six lines, ending `HS-07: pass`; the shim logged one `check-runs` read at the PR SHA (11/11) |
| TC-5.2-02 | PASS | `tests/uat/run/2026-11-05-02/` | `refused CF304`, message ``factory-quality is not green at `3f9a1c2`: factory-quality: failure``; `state.jsonl` stayed at 3 records (6/6) |
| TC-5.2-03 | PASS | `tests/uat/run/2026-11-05-02/` | `refused CF304`, message ``Holdout Scenario HS-07 failed at `3f9a1c2` ``; `state.jsonl` stayed at 3 records (6/6) |
| TC-5.2-04 | PASS | `tests/uat/run/2026-11-05-02/` | after the scratch Profile took the Dev model, `celestia status --json` held exactly one health problem, `profiles/review-lead.toml: model: 'claude-sonnet-5-5' is the Dev Agent's model; the Review Lead needs a stronger one`, and `sessions 0` (7/7) |
| TC-5.2-05 | BLOCKED | `tests/uat/run/2026-11-05-02/` | a subagent is a `Task` call inside a live session, so the guest cannot show the prompt it received; the skill wording has static proof in `test_review_lead_skill_review.py` |

Run `tests/uat/run/2026-11-05-01/` is history: 2 PASS, 2 FAIL, 1 BLOCKED. Both FAILs were case-material
defects, not product defects. (1) TC-5.2-01 A11 could not observe the `gh` read, because the case replaced
the shim's `gh` with a bare `cat` that logged nothing; the diagnostic re-run logged the expected
`check-runs` call at the PR SHA. (2) TC-5.2-04 A4–A7 could not run, because the `When` used
`celestia status` without `--json` and also read an absent `registry/sessions.json`; both cases were
corrected and re-ran green in `2026-11-05-02/`.

**AC coverage:** AC 1 by TC-5.2-01 for the ready move and by TC-5.2-02 and TC-5.2-03 for two `CF304`
refusals; also by `test_review_packet.py` for the rows a case cannot build (another SHA, no `validating`
SHA, no Scenario, a foreign-SHA-only log, `skipped`). AC 2 by TC-5.2-01 for the exact six-line packet and
by the presenter test that another move's answer keeps its three keys. AC 3 by TC-5.2-05, which is
BLOCKED, and by the static per-clause test. AC 4 by TC-5.2-04.

**Gaps that stay:** AC 1's "every acceptance criterion" half is unproven, because no record kind holds a
criterion result (first `deferred:` entry); the gate proves the `validating` SHA and at least one passing
Scenario. AC 3's subagent run is unproven, because TC-5.2-05 is BLOCKED and only skill wording plus the
static test are checked (eighth `deferred:` entry).

## Deferred

The eight items are in this spec's `deferred:` frontmatter. The build mirrors them into
`.ai-aftifacts/implementation-artifacts/deferred-work.md`.

## UAT cases

- `tests/uat/testcases/TC-5.2-01-a-ready-pr-moves-to-reviewing-with-its-packet.md` -- Given a scratch repo
  whose SHA carries `factory-quality` and `factory-quality/tests` `success` and a `holdout.result` `pass`,
  when the Review Lead runs `celestia run set reviewing` with that SHA, then one `validating → reviewing`
  record is written and `data.review_packet` names both checks and `HS-07: pass`.
- `tests/uat/testcases/TC-5.2-02-a-red-check-refuses-the-review.md` -- Given a SHA whose `factory-quality`
  is `failure`, when the move runs, then `celestia` prints `refused CF304` naming that check and
  `runs/<id>/state.jsonl` gains no record.
- `tests/uat/testcases/TC-5.2-03-a-failed-holdout-refuses-the-review.md` -- Given green CI and one
  `holdout.result` `fail` at the SHA, when the move runs, then `celestia` prints `refused CF304` naming the
  `scenario_id` and no record is written.
- `tests/uat/testcases/TC-5.2-04-a-shared-model-stops-the-config.md` -- Given a scratch home whose
  `profiles/review-lead.toml` names the Dev Agent's model, when the runner answers `celestia status`, then
  one health problem carries the `CF608` message naming `profiles/review-lead.toml` and `model`, and no
  session starts.
- `tests/uat/testcases/TC-5.2-05-the-skill-starts-one-fresh-reviewer.md` -- BLOCKED: it needs one real
  Claude Code turn to show a subagent starts per PR SHA and sees only the packet; the guest cannot prove a
  subagent's own prompt.
