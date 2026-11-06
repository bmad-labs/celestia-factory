---
title: '6.3 Retrospective at the end of each Epic'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '6a918a997b0dbc7302d2b38cfb0f2d4222bed46b'
deferred:
  - summary: >-
      A Retro PR that omits `sprint-status.yaml` from its head is refused with "PR <n> changes
      .ai-aftifacts/implementation-artifacts/sprint-status.yaml", though the PR does not touch that path.
    evidence: |-
      `retro_pr_only` answers `DM_SPRINT_STATUS` when the head tree lacks it (`retro_pr_only.py:36-37`),
      and `_check_retro_paths` opens its `CF412` with "PR <n> changes <path>"
      (`execute_request_usecase.py:1804`), though the PR changed no such path. The refusal is correct and
      the rest of the message names the rule; only the opening clause misstates the cause. A
      `bmad-correct-course` clause on that message fixes it without a new error code.
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.request.md'
---

## Intent

**Problem:** a work unit ends with no retrospective. The lessons of an Epic stay in the session logs, and
the next Epic repeats the same defects. BMAD ships `bmad-retrospective`, but nothing starts it, nothing
gives it the previous unit's document, and nothing carries its output to `staging`.

**Approach:** the runner detects the end of a work unit and the Delivery Manager writes the prose. Two
edges fire once per unit: the last Story of the unit is merged, or it is parked. The DM hears one `notice`
that names the unit, the verb that ended it and the `-H` target, plus the previous unit's retrospective
from the plan's run order. The DM runs `bmad-retrospective -H <target>` headless, opens a Retro PR from a
`retro/<slug>` branch with the three outputs only, and the runner merges it on the Review Lead's `approve`
verdict at the head SHA.

## Boundaries & Constraints

**Always:** one pure rule answers the `-H` target, the previous document and the item key; `retro/*` is a
new head-branch prefix beside `plan/*`; the Retro merge path reads the verdict, the retro outputs and the
harmless `staging` move, and nothing else; one `notice` per unit, Story and ending, so a replayed merge, a
repeated park, or a park followed by a merge writes one item each; a failed notice write never fails the
move that triggered it; the Retro PR and the Plan PR merge one at a time through the same
`staging_move_harmless` check.

**Never:** no new record kind, schema, action or `CF` code; no `designs/` edit in this Story; the runner
never writes the retrospective document; the DM never edits a document by hand to make a merge land; no
value of `work_unit` is checked on the Retro path, because it only feeds the outcome text.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| The plan's last Story of a unit is merged, and the unit ends there | one `notice` to the DM, keyed `runner:retro:<unit>:<story>:<ending>`, then one wake |
| That Story is parked instead | the same one item and one wake, with the summary naming `parked` |
| A Story of the unit has another Story of the unit after it | no item and no wake |
| The merge is replayed, or the same key already exists | no second item and no second wake |
| The unit is a project Epic | the summary names `-H <N>` and a project unit's `epic-<N>-retro-*.md` |
| The unit is a quick unit | the summary names `-H .ai-aftifacts/specs/<unit>` and `<unit>/RETROSPECTIVE.md` |
| The unit is first in `factory-plan.yaml` | `ref` is the unit's own path, and the summary says there is no previous retrospective |
| A mid-plan unit ends | `ref` is the newest file of the previous unit's retrospective that `origin/staging` holds, or that unit's path when the tree holds none, with a summary that says so |
| The notice cannot be written, or the plan cannot be read | the failure is logged and the merge or park still answers `done` |
| The Retro PR carries only the three outputs | accepted |
| The Retro PR carries any other path | `CF412` naming that path |
| The PR head is `retro/*`, open, into `staging`, at the requested SHA, with an `approve` verdict | squash-merged at that SHA |
| The Retro PR has no `approve` verdict at the head | `CF304`, nothing merged |
| The Retro PR is already merged | `done`, no second merge |
| `staging` moved past the retrospective branch point | `CF402` naming the re-run of `bmad-retrospective` on the new `staging` |
| A story-less merge names neither a `plan/*` nor a `retro/*` head | `CF101` |
| A verdict with no Story id names a `retro/*` PR | accepted; the PR and SHA key it |
| A verdict with no Story id names any other branch | `CF101` |
| `_bmad/custom/bmad-retrospective.toml` holds the Story-id fact | the resolved `workflow` block carries it beside the skill's own facts |
| A product is installed | `bmad-custom/bmad-retrospective.toml` lands at `_bmad/custom/bmad-retrospective.toml`, byte for byte |

## Code Map

- `shared/domain/rules/plan_retro.py` — `retro_target`, `previous_unit`, `retro_document`, `retro_file`, `retro_request_id`
- `shared/domain/rules/plan_lookahead.py` — `unit_key` and `unit_digest`, shared by both keys
- `shared/domain/apis/git_api.py` — `ls_tree`, the read of `origin/staging` for the previous document
- `shared/domain/rules/retro_pr_only.py` — the three Retro outputs
- `shared/domain/constants/branches.py` — `RETRO_BRANCH_PREFIX`
- `modules/delivery/commands/announce_retro_command.py` — `AnnounceRetroCommand`
- `modules/delivery/commands/handlers/announce_retro_handler.py` — the handler
- `modules/delivery/usecases/announce_retro_usecase.py` — the one read, key, notice and wake
- `modules/story/usecases/set_run_state_usecase.py` — the park edge
- `modules/delivery/usecases/execute_request_usecase.py` — the merge edge and `_merge_retro`
- `modules/story/usecases/submit_verdict_usecase.py` — a verdict with no Story id on a `retro/*` PR
- `apps/runner_app.py` — the use case and its handler
- `bmad-custom/bmad-retrospective.toml` — the Story-id fact
- `skills/factory-delivery-manager/SKILL.md` — `## Run the retrospective`
- `skills/factory-review-lead/SKILL.md` — the verdict on a `retro/*` PR

## Tasks & Acceptance

- [x] AC 1: the last Story of a work unit, merged or parked, rings the DM once with a notice that names
      the unit, the verb and the `-H` target, and carries the previous unit's retro document from
      `factory-plan.yaml` order.
- [x] AC 1: `bmad-custom/bmad-retrospective.toml` tells the retrospective to match commits by Factory
      Story id.
- [x] AC 2: the DM opens one Retro PR to `staging` with only `epic-*-retro-*.md`,
      `specs/*/RETROSPECTIVE.md` and the retro keys in `sprint-status.yaml`; any other path is `CF412`.
- [x] AC 2: the Retro PR merges on the Review Lead's `approve` verdict, one at a time with Plan PRs, and a
      conflict answers `CF402` naming the re-run on the new `staging`.

## Implementation Notes

- **One code path for the notice.** The `story` module may dispatch only `delivery` commands, so the plan
  read, the key, the item and the wake live in `AnnounceRetroUseCase` behind `AnnounceRetroCommand`. Both
  edges dispatch the command unconditionally; the use case decides whether the Story ends its unit, which
  is why every park test sees the extra command.
- **The key is the unit, the Story and its ending.** `runner:retro:<unit>:<story-id>:<ending>` tells a park
  from a later merge, so a Story parked and then merged rings twice, while a second park, a second merge,
  or a replayed request finds the item it already wrote. The Story is in the key because a re-plan can move
  the unit's end to another Story, and that Story's ending is a new retrospective: the key needs no path
  digest. The DM skill reads a `parked` item as a heads-up: it waits for the `merged` item, and when the
  User leaves the Story parked it runs the retrospective then and expects BMAD's verdict to be rejected.
- **Both targets reach `-H`.** A project unit answers `-H <N>`. A quick unit answers
  `-H <folder from unit.path's parent>`, the form `epics.md:1730` and AD-6 name. The folder-after-`-H` form
  is unverified against a live run (BLOCKED: no UAT runs `bmad-retrospective`), and a correct-course clause
  is registered against `epics.md:1730` in case the installed skill reads a folder without `-H` as stories
  mode.
- **A merged PR dispatches the command again.** `_answer_merged` sends `AnnounceRetroCommand` whenever its
  answer is `merged`, not only when that call appended the `merged` record, so a replay after a run is
  already `MERGED` still rings. The key's Story and ending make the repeat a no-op.
- **Routing reads the head branch, not the request.** `_merge_plan` routes a `retro/*` head to
  `_merge_retro` before it reads `work_unit`, so the Retro path needs no unit and no Decision Record.
  `work_unit` stays required by the command schema and only feeds the outcome text.
- **A merged Retro PR answers `done` before its shape is checked.** The route is taken on the head branch,
  then `merged_at` short-circuits, so a replayed request never re-reads a closed PR's verdict.
- **`_check_harmless` is the one-at-a-time rule.** A Plan PR or another Retro PR that merged after the
  branch point is not a `done` status line, so the merge refuses `CF402`. It runs before `_verdict`, so a
  stale PR answers `CF402` even when its verdict is missing, and the remedy names the re-run on the new
  `staging`. No lock, no queue and no new state.
- **A Story merge proves the PR belongs to the Story first.** `_story_branch` checks the `story/<id>-`
  prefix before the merged short-circuit, so another Story's merged PR answers `CF101` and writes no
  retrospective item.
- **A merge conflict on the Retro path is `CF402`.** `_merge_retro` turns a `CF403` merge refusal into
  `CF402` with `RETRO_REMEDY`, because the remedy is to re-run `bmad-retrospective` on the new `staging`,
  not to retry a merge GitHub will refuse again.
- **The previous document is resolved from `origin/staging`.** The notice reads `git ls-tree` at the ref,
  not the mutable merge worktree, and takes the newest `epic-<N>-retro-*.md` by name. A quick unit passes
  its `RETROSPECTIVE.md` only when the tree holds it. A previous unit with no document leaves the summary
  saying so, and no glob reaches the DM.
- **`CF412` is reused with a Retro-specific message.** It is the Plan path's "not a Ticket Tree file" code,
  and its remedy is the same shape: that change belongs in another PR. A Retro PR must change a
  retrospective document the head still holds, and it must keep `sprint-status.yaml`, so a status line
  alone or a deleted document is refused too. The code's name says "plan", so the wording gap is reported
  here and left for a `bmad-correct-course` fix.
- **A Story verdict stays local-first.** `SubmitVerdictUseCase` compares the `validating` SHA before any
  `gh` read when a Story id is present, so `CF304` is refused with GitHub down; a plan/retro verdict has no
  run and reads its PR first.

## Verification

**Verifier.** Independent pass on `feat/6-3-retrospective` over the working tree, 2026-11-07, round 3,
final. No acceptance criterion is marked done.

**Gates.**

| Command | Result |
| --- | --- |
| `ruff format --check` | `992 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5203 passed in 273.80s` (baseline 5109, so 94 new) |
| `node --test "installer/**/test_*.mjs"` | `36 pass, 0 fail` on Node v26.13.0 |

**Targeted suites.**

| Suite | Result |
| --- | --- |
| The six new modules and `test_review_lead_skill_verdict.py` | `94 passed` |
| `test_set_run_state_usecase.py` and `test_submit_verdict_usecase.py` | `162 passed` |
| `test_execute_request_usecase.py -k "retro or cf412"` | `17 passed, 221 deselected` |

**Mutation check.** One seam per AC removed, the named tests run, the seam restored. Each restore left the
builder's tree byte-identical (`cmp`).

| # | AC | Mutation | Tests that failed |
| --- | --- | --- | --- |
| 1 | 1, unit end | `announce_retro_usecase.py:69`: drop the `last_story_of_unit` guard | `test_announce_retro_usecase.py:130`, `:141` (2 failed, 14 passed) |
| 2 | 1, Story in key | `plan_retro.py:24` `retro_request_id` drops `story_id` | `test_plan_retro.py:100`, `:122`; `test_announce_retro_usecase.py:263` (3 failed, 23 passed) |
| 3 | 1, target | `plan_retro.py:34` `retro_target` drops `-H` before the folder | `test_plan_retro.py:42`; `test_announce_retro_usecase.py:244` (2 failed, 24 passed) |
| 4 | 1, previous document | `announce_retro_usecase.py:114` `_document` always `None` | `test_announce_retro_usecase.py:218` (1 failed, 15 passed) |
| 5 | 1, no previous document | `announce_retro_usecase.py:124` `_tail` ignores the missing document | `test_announce_retro_usecase.py:293` (1 failed, 15 passed) |
| 6 | 2, PR kind | `execute_request_usecase.py:1724` `_check_retro_pr` accepts every state and base | `test_execute_request_usecase.py:5130` both params (2 failed, 16 passed) |
| 7 | 2, verdict | `execute_request_usecase.py:773`: delete the `_verdict` call | `test_execute_request_usecase.py:5087`, `:5098` (2 failed, 13 passed) |

**AC → seam → test.**

| AC | Seam | Named tests |
| --- | --- | --- |
| 1, edge: merge | `execute_request_usecase.py:1027`, `:1060` `self._retro(...)` → `:1178` `_retro` | `test_execute_request_usecase.py:4946`, `:4960`, `:4975`, `:5032`, `:5051` |
| 1, edge: park | `set_run_state_usecase.py:125` → `:197` `_retro`; failures tuple in `announce_retro_command.py:8` | `test_set_run_state_usecase.py:511`, `:539` |
| 1, one item per unit, Story and ending | `announce_retro_usecase.py:55` `execute`, `:69` last-Story guard, `:81` `_announce`, `:85` key lookup | `test_announce_retro_usecase.py:97`, `:114`, `:130`, `:141`, `:152`, `:169`, `:181`, `:193`, `:207`, `:263`, `:309`, `:324`, `:337` |
| 1, key shape | `plan_retro.py:24` `retro_request_id` | `test_plan_retro.py:100`, `:111`, `:122`; `test_announce_retro_usecase.py:263` |
| 1, target | `plan_retro.py:34` `retro_target` | `test_plan_retro.py:31`, `:42`; `test_announce_retro_usecase.py:244` |
| 1, previous document | `plan_retro.py:41` `previous_unit`, `:49` `retro_document`, `:56` `retro_file`; `announce_retro_usecase.py:107` `_previous`, `:114` `_document`, `:124` `_tail`; `git_api.py:145` `ls_tree` | `test_plan_retro.py:53`, `:64`, `:78`, `:89`, `:133`; `test_announce_retro_usecase.py:218`, `:244`, `:293` |
| 1, override | `bmad-custom/bmad-retrospective.toml:9`; `installer/install.mjs` trees; `installer/test_install.mjs` | `test_bmad_retrospective_override.py:44`, `:64`, `:95`; the installer's byte assertion |
| 2, Retro PR shape | `retro_pr_only.py:23` (paths and head tree); `protected_path.py:68` `DM_RETRO_DOCUMENTS`; `branches.py:13` `RETRO_BRANCH_PREFIX` | `test_retro_pr_only.py:11`, `:34`, `:45`, `:56`, `:67`, `:79`; `test_execute_request_usecase.py:5110`, `:5143`, `:5158` |
| 2, Retro merge | `execute_request_usecase.py:704` route, `:753` `_merge_retro`, `:772` `_check_harmless`, `:773` `_verdict`, `:1724` `_check_retro_pr`, `:1798` `_check_retro_paths`, `:194` `RETRO_REMEDY`; `submit_verdict_usecase.py:213` `_check_kind`, `:236` `_check_head` | `test_execute_request_usecase.py:5066`, `:5087`, `:5098`, `:5130`, `:5176`, `:5188`, `:5199`, `:5214`, `:5229`; `test_submit_verdict_usecase.py:1380`, `:1414` |
| 2, DM and Review Lead skills | `skills/factory-delivery-manager/SKILL.md:300` `## Run the retrospective`; `skills/factory-review-lead/SKILL.md` verdict section | `test_delivery_manager_skill_retro.py:52`, `:63`, `:81`; `test_review_lead_skill_verdict.py` retro rows |

**Weak tests and gaps.**

- AC 2's "retro keys in `sprint-status.yaml`" clause is still a path rule only: a Retro PR must keep the
  file and carry a document, but the runner cannot tell a retro key from a plan key inside it. AD-23's
  Retro row allows the whole file, so this is the AC wording that no code enforces.
- `test_announce_retro_usecase.py:207` repeats the first test's wake assertion and proves no seam of its own.
- `test_bmad_retrospective_override.py:95` greps `installer/install.mjs` for the tree mapping; the byte
  compare lives in `installer/test_install.mjs` and is tautological about the fact's wording. The wording
  is covered by `:44`; the resolve test `:64` compares the renderer's answer to `_fact()`, which reads the
  same file, so it proves the merge mechanism and not the text.
- BMAD's skill takes an Epic number after `-H`. The code passes the spec folder after `-H` for a quick
  unit, as AC 1's text says; no test and no case proves that the installed `bmad-retrospective` accepts a
  folder there, because that needs a live model turn. See BLOCKED.

**Design check.** The Retro route follows AD-23's Retro row and AD-16's Plan-branch shape: verdict at the
head, no Decision Record, no grade, no `approved_by` commit, one at a time through `staging_move_harmless`.
AD-11's writer table holds: the DM writes the retro outputs, the runner merges `staging`, and the notice is
a runner-written `inbox.item`. `git diff HEAD` touches no schema, no `error_codes.py` and no action enum,
so no record kind, error code, action or schema is new; `CF412` is reused. Stale design clauses, reported
only, with no `designs/` edit:

- `modules.md:150` says the Story merge sends "no other command from this path" and gives the Epic restart
  to Story 6.3. A Story merge now sends `AnnounceRetroCommand` (`execute_request_usecase.py:1027`, `:1060`),
  the row has no Retro PR branch, and the restart is Story 6.4's.
- `modules.md:163` ends the `delivery` commands-owned table without an `AnnounceRetroCommand` row.
- `modules.md:283` gives `SetRunStateUseCase` only `DispatchStoryCommand` on `claimed`; the park edge now
  sends `AnnounceRetroCommand` too (`set_run_state_usecase.py:125`).
- `agent.review.verdict.md:7` and `:20` say only a `plan/*` PR carries a verdict with no `story_id`;
  `submit_verdict_usecase.py:221` now accepts `retro/*` and refuses a Story id on one.
- `shared-domain.md:58` has no `retro_pr_only` row beside `plan_pr_only`.
- `error-codes.md:40` describes `CF412` as a Plan-only refusal; the Retro path reuses it.
- `designs/README.md` names no `runner:retro:<unit>:<story>:<ending>` item key. The look-ahead key
  `runner:next-unit` is absent there too.

**UAT.** Five cases. Run `tests/uat/run/2026-11-07-03` drove two to PASS. The other three stopped before
their merge or notice leg because of an incomplete seed and are fixed; their rerun is pending.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-6.3-01` | AC 1: parking the last Story of a project unit writes one DM `notice` keyed `runner:retro:epic-6:6-2:parked`, with the newest `epic-5-retro-*.md` that `origin/staging` holds in `ref` and one wake; a mid-unit Story writes nothing | PASS 2026-11-07-03 |
| `TC-6.3-02` | AC 1: merging the last Story writes one `runner:retro:epic-5:5-7:merged` notice, the first unit's summary says there is no previous retrospective, `ref` is the unit path, and a replayed merge writes no second item | BLOCKED 2026-11-07-03 (the plan write lacked `mkdir -p`, so the merge never read a plan); fixed, rerun pending |
| `TC-6.3-03` | AC 2: a `retro/*` PR merges on the `approve` verdict with no Decision Record and no approval commit, and a product path answers `CF412` | BLOCKED 2026-11-07-03 (the Retro PR seed omitted `sprint-status.yaml`, so `CF412` refused it); fixed, rerun pending |
| `TC-6.3-04` | AC 1 and 2: the override lands byte for byte and resolves into the `workflow` block, and a Retro PR behind a moved `staging` answers `CF402` naming the re-run | BLOCKED 2026-11-07-03 (the same missing `sprint-status.yaml` seed stopped the conflict leg); fixed, rerun pending |
| `TC-6.3-05` | AC 1, quick unit: the notice names `bmad-retrospective -H .ai-aftifacts/specs/<unit>`, the key is `runner:retro:<unit>:<story>:parked`, and a previous unit that `origin/staging` holds no retrospective for leaves that unit's path in `ref` with a summary that says so | PASS 2026-11-07-03 |

Case mechanics checked by hand: all four plan documents validate against `factory-plan.schema.json` and
pass `plan_problem`'s cross-field rules; every case's key, summary and `ref` was replayed through the real
`AnnounceRetroUseCase` and the real `YamlPlanRepository` over that case's own plan and matched byte for
byte; `bash -n` passes on all 19 code fences; every `**Given**`/`**When**`/`**Then**`/`**And**` line ends
with two spaces; each file's id matches its name and its row in `tests/uat/test-plan.md`; every case carries
its `**Harness gate**` line; no case writes a seed after the runner loaded its journal, reads an answer
field outside `data`, depends on a `grep` that cannot match the writer's separator, seeds a plan the schema
refuses, or needs a model turn.

**What stays BLOCKED.** AC 1's live DM turn: no case runs a live Claude Code session, which the plan puts
out of scope. That leaves two facts unproven: that the installed skill accepts a spec folder after `-H`
for a quick unit, and that its Phase 4 verdict rejects a retrospective with an unfinished Story.
`TC-6.3-04` proves only that the Story-id fact reaches the skill's `workflow` block. Both are recorded as
deferred items in `deferred-work.md`.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | R1-1 | `_check_retro_pr` was untested: making it accept anything left all 10 retro tests green, so a closed Retro PR or one into `main` merges unrefused | Reported; needs a test that seeds a closed or retargeted state and expects `CF101` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1696` |
| 1 | R1-2 | AC 2's "retro keys in `sprint-status.yaml`" half has no seam: the path check accepts the whole file, so any other sprint key merges | Reported; needs a key-level rule and a test, or an AC/design correction | `runtime/celestia/shared/domain/rules/retro_pr_only.py:16` |
| 1 | R1-3 | `TC-6.3-03`'s `factory/graded` step runs `grep -qc`, which prints nothing while the step says it prints `1` (RETRO-5-04 class 2) | Reported; the step needs `grep -c` | `tests/uat/testcases/TC-6.3-03-a-retro-pr-merges-on-the-verdict.md:104` |
| 1 | R1-4 | `TC-6.3-02` compares the merge outcome to the literal placeholder `<sha12>`, which no run can print (RETRO-5-04 class 2) | Reported; the step needs the head SHA read from the run's evidence file | `tests/uat/testcases/TC-6.3-02-the-last-story-merge-rings-the-dm-once.md:140` |
| 1 | R1-5 | The four cases carry no `**Harness gate**` line, which `AGENTS.md` §9 and the plan's harness-gate table ask for; `TC-6.6-0*` has it | Reported; each case needs the control/observation/verdict line | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:9` |
| 1 | R1-6 | Seven design clauses are stale against this Story | Reported only; `designs/` stays unedited and needs a `bmad-correct-course` fix | `designs/01-project-structure/modules.md:150`, `:163`, `:283`; `designs/03-ingress-api/rpc/agent.review.verdict.md:7`, `:20`; `designs/01-project-structure/shared-domain.md:58`; `designs/01-project-structure/error-codes.md:40` |
| 2 | R2-1 | R1-1 fixed: `_check_retro_pr` now refuses a closed Retro PR and one into `main`, and a test proves both | `_check_retro_pr` keeps the open and base clauses; `test_should_refuse_cf101_when_the_retro_pr_is_closed_or_names_another_base` covers both params. Verifier: the accept-everything mutation now fails 2 tests | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1704`; `test_execute_request_usecase.py:5063` |
| 2 | R2-2 | R1-2 fixed in part: a Retro PR that carries only `sprint-status.yaml` is refused `CF412`, because a retrospective needs one document | `retro_pr_only` requires one of `DM_RETRO_DOCUMENTS`; a rule test and a merge-path test cover it. The "retro keys only" half is still a path rule and stays in Weak tests | `runtime/celestia/shared/domain/rules/retro_pr_only.py:27`; `test_retro_pr_only.py:21`; `test_execute_request_usecase.py:5076` |
| 2 | R2-3 | R1-3 fixed: the `factory/graded` step prints a count again | `grep -qc` became `grep -c` | `tests/uat/testcases/TC-6.3-03-a-retro-pr-merges-on-the-verdict.md:104` |
| 2 | R2-4 | R1-4 fixed: the merge outcome is compared to the run's own head SHA | The step reads `cut -c1-12` of the evidence SHA file and compares it with `grep -qx`; no placeholder is left | `tests/uat/testcases/TC-6.3-02-the-last-story-merge-rings-the-dm-once.md:140` |
| 2 | R2-5 | R1-5 fixed: every case names its harness gate | The line was added to the four cases and to the new fifth case | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:18` |
| 2 | R2-6 | The fix round changed the key, the target and the `ref` resolution; the cases named the old shapes | `TC-6.3-01` and `TC-6.3-02` carry the ending in the key and the concrete `ref`; a new `TC-6.3-05` proves the quick unit's no-`-H` argument and the no-previous-document branch. Verifier: each case's expected key, summary and `ref` was replayed through the real `AnnounceRetroUseCase` over that case's own plan and matched | `tests/uat/testcases/TC-6.3-05-a-quick-unit-rings-without-H.md:1`; `tests/uat/test-plan.md:455` |
| 2 | R2-7 | The spec's own `## Intent`, `## I/O & Edge-Case Matrix` and `## Code Map` still describe the round-1 key, the quick unit's `-H`, the glob `ref` and `previous_retro` | Reported; the fix round owns those sections | `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md:25`, `:46`, `:51`, `:53`, `:69` |
| 2 | R2-8 | AC 1 (`epics.md:1730`) and AD-6's Retrospective clause both say `-H <spec folder path>` for a quick unit. BMAD 6.12.4 takes an Epic number after `-H` and the spec folder as its invocation argument, so the code and the DM skill follow the installed skill and the AC text is wrong | Reported only; needs a `bmad-correct-course` correction of the AC and AD-6 | `.ai-aftifacts/planning-artifacts/epics.md:1730`; `ARCHITECTURE-SPINE.md` AD-6 Retrospective clause |
| 2 | F1 | A park is not always the unit's end: the unit-only key meant a park then merge rang once | Key is `runner:retro:<unit>:<ending>:<digest>`; the DM skill treats `parked` as a heads-up and waits for `merged` unless the User leaves the Story parked. Tests: `test_should_write_one_notice_when_the_parked_unit_merges_after_the_park`, `test_should_write_no_second_notice_when_the_unit_is_parked_twice`, `test_should_write_no_second_notice_when_the_merge_is_replayed` | `runtime/celestia/shared/domain/rules/plan_retro.py:24`; `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py:76`; `skills/factory-delivery-manager/SKILL.md:306` |
| 2 | F2 | A merge replay after `MERGED` lost the notice, because `_answer_merged` set `merging = None` | `_answer_merged` sends `AnnounceRetroCommand` whenever the answer is `merged`; the ending key dedupes. Test: `test_should_write_the_notice_when_a_merged_run_is_replayed` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1049` |
| 2 | F3 | A quick unit was targeted with `-H` and a folder, which is the project form | `retro_target` answers `-H <N>` for a project unit and the spec folder from `unit.path`'s parent for a quick unit; the DM skill shows both forms. Tests: `test_should_target_the_spec_folder_as_the_argument_when_the_unit_is_quick`, `test_should_target_the_epic_number_with_headless_when_the_unit_is_project` | `runtime/celestia/shared/domain/rules/plan_retro.py:33`; `skills/factory-delivery-manager/SKILL.md:311` |
| 2 | F4 | `_check_retro_pr` was unproved and carried an unreachable head-prefix clause | Removed the clause; a closed or retargeted Retro PR is covered. Test: `test_should_refuse_cf101_when_the_retro_pr_is_closed_or_names_another_base` (params `CLOSED`, `main`) | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1704` |
| 2 | F5 | A Retro PR could carry only the `sprint-status.yaml` status line | `retro_pr_only` also requires one retrospective document. Tests: `test_should_refuse_when_a_retro_pr_changes_only_sprint_status`, `test_should_accept_when_a_retro_pr_changes_a_retro_document_and_sprint_status` | `runtime/celestia/shared/domain/rules/retro_pr_only.py:18`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1778` |
| 2 | F6 | The notice passed a glob, or a quick path that might not exist | The previous document is resolved from the gate merge worktree; the newest project file is passed, a quick file only when it exists, and a missing one is stated. Tests: `test_should_name_the_concrete_previous_retro_file_when_one_exists`, `test_should_say_no_previous_retro_exists_when_the_previous_unit_has_none` | `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py:102` |
| 2 | F7 | A stale, unapproved Retro PR answered `CF304` instead of `CF402` | `_check_harmless` runs before `_verdict`. Test: `test_should_answer_cf402_before_cf304_when_the_retro_pr_is_stale_and_unapproved` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:772` |
| 2 | F8 | The `retro/` prefix and the Retro outputs were spelled twice | `github_writes.py` uses `RETRO_BRANCH_PREFIX`; `retro_pr_only` derives its tuples from the Delivery Manager's AD-23 row. No new test: existing prefix and path tests cover both | `runtime/celestia/shared/domain/rules/github_writes.py:14`, `:50`; `runtime/celestia/shared/domain/rules/protected_path.py:68`; `runtime/celestia/shared/domain/rules/retro_pr_only.py:13` |
| 2 | F9 | The park edge and the use case caught different failures, and an unknown Story returned silently | One `RETRO_EDGE_FAILURES` tuple covers both edges, including `ValueError`; the use case logs a plan with no such Story. Tests: `test_should_keep_the_parked_record_and_log_when_the_retro_command_is_refused`, `test_should_log_a_warning_when_the_plan_names_no_such_story` | `runtime/celestia/modules/delivery/commands/announce_retro_command.py:7`; `runtime/celestia/modules/story/usecases/set_run_state_usecase.py:206`; `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py:60` |
| 2 | F10 | A Story id on a `retro/*` or `plan/*` PR skipped the run and CI checks | `_check_kind` refuses `CF101` in both directions before the run check. Test: `test_should_refuse_cf101_when_a_retro_verdict_names_a_story_id` | `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py:210` |
| 3 | G1 | F3 was wrong: `epics.md:1730` and AD-6 both give `-H <spec folder path>`, and the installed skill reads a named folder as stories mode | `retro_target` answers `-H <N>` for a project unit and `-H <folder>` for a quick unit; the DM skill line is back to `-H <folder>`. Test: `test_should_target_the_spec_folder_with_headless_when_the_unit_is_quick`. The folder-after-`-H` form is unverified against a live run (BLOCKED) and a correct-course clause is registered with `epics.md:1730` | `runtime/celestia/shared/domain/rules/plan_retro.py:34`; `skills/factory-delivery-manager/SKILL.md:311` |
| 3 | G2 | Unit plus ending missed a re-planned unit whose last Story changed | The key is `runner:retro:<unit>:<story-id>:<ending>`, with no path digest. Test: `test_should_write_a_notice_for_the_new_last_story_when_a_replan_moves_the_unit_end`; the park, merge and replay dedupe tests still hold | `runtime/celestia/shared/domain/rules/plan_retro.py:24`; `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py:81` |
| 3 | G3 | A Retro PR could delete the document or delete `sprint-status.yaml` and still merge | `retro_pr_only(paths, tree)` requires a changed document the head still holds and refuses a missing status file; `_check_retro_paths` passes the head tree. Tests: `test_should_refuse_when_a_retro_pr_only_deletes_a_retro_document`, `test_should_refuse_when_a_retro_pr_deletes_sprint_status` | `runtime/celestia/shared/domain/rules/retro_pr_only.py:23`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1798` |
| 3 | G4 | The previous document came from the mutable merge worktree | The notice reads `ls_tree` at `origin/staging` and passes the newest file by name; the concrete-file test seeds a newer decoy in the worktree and proves the ref answer wins. No test was renamed | `runtime/celestia/modules/delivery/usecases/announce_retro_usecase.py:114`; `runtime/celestia/shared/domain/rules/plan_retro.py:56` |
| 3 | G5 | A merged PR from another Story wrote this Story's notice | `_story_branch` checks the `story/<id>-` prefix before the merged short-circuit. Test: `test_should_refuse_cf101_when_a_merged_pr_belongs_to_another_story` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1093` |
| 3 | G6 | A Story verdict read the PR before proving the run locally, so a GitHub outage hid `CF304` | A Story id runs `_validated` before `read_pr`; a verdict with no Story reads the PR first. The class docstring matches. Test: `test_should_refuse_cf304_before_reading_github_when_a_story_verdict_is_not_ready` | `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py:105` |
| 3 | G7 | The edge catch tuple swallowed `ValueError` and `LookupError`, which are bugs | `RETRO_EDGE_FAILURES` is `(FactoryError, OSError)`; the park-edge test still injects a `FactoryError` | `runtime/celestia/modules/delivery/commands/announce_retro_command.py:8` |
| 3 | G8 | A merge conflict on the Retro path answered `CF403`, not the rerun remedy | `_merge_retro` turns a `GRADE_BLOCKS_MERGE` refusal into `CF402` naming `RETRO_REMEDY.moved`. Test: `test_should_answer_cf402_with_the_rerun_remedy_when_the_retro_pr_conflicts` | `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:775` |
| 3 | G9 | A plan verdict with a Story id had no test, and the real plan read had no join test | Added `test_should_refuse_cf101_when_a_plan_verdict_names_a_story_id`; the plan test now seeds a validated run so `CF101` is reachable. Added `test_should_write_the_retro_notice_when_the_real_plan_reads_the_gate_tree`, which runs `AnnounceRetroUseCase` over `YamlPlanRepository` on the merge edge | `runtime/celestia/modules/story/usecases/test_submit_verdict_usecase.py:1397`; `runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py:5032` |
| 3 (verifier) | V1 | The item key changed again to `runner:retro:<unit>:<story>:<ending>`; `TC-6.3-01`, `TC-6.3-02` and `TC-6.3-05` still asserted the path digest | Each case's key regex and Then line now name the Story and the ending; `TC-6.3-01` and `TC-6.3-02` were replayed through the real use case and matched (`runner:retro:epic-6:6-2:parked`, `runner:retro:epic-5:5-7:merged`) | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:202`; `TC-6.3-02-the-last-story-merge-rings-the-dm-once.md:139` |
| 3 (verifier) | V2 | `TC-6.3-01` seeded `epic-5-retro-*.md` into `gate/merge`, but the notice reads `origin/staging` through `ls_tree`, so the case would have asserted "no previous retrospective" and failed | The case now commits the file onto `staging` in the harness origin and fetches into the gate clone before the park; the replay with a stub `ls_tree` returns that path in `ref` | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:49` |
| 3 (verifier) | V3 | `TC-6.3-05` asserted the no-`-H` form and a digest key | Rewritten, not deleted: it now proves `bmad-retrospective -H .ai-aftifacts/specs/<unit>` and `runner:retro:spec-reset:spec-reset.1:parked`, and the file was renamed to match. The test-plan row follows | `tests/uat/testcases/TC-6.3-05-a-quick-unit-rings-on-its-spec-folder.md:1`; `tests/uat/test-plan.md:459` |
| 3 (verifier) | V4 | V4 check: `TC-6.3-03`'s `factory/graded` step | `grep -c` is still there and can print `1`; no change needed this round | `tests/uat/testcases/TC-6.3-03-a-retro-pr-merges-on-the-verdict.md:104` |
| 3 (verifier) | V5 | V5 check: `TC-6.3-02`'s merge outcome | No `<sha12>` placeholder remains; the step compares the printed outcome with `cut -c1-12` of the evidence SHA file | `tests/uat/testcases/TC-6.3-02-the-last-story-merge-rings-the-dm-once.md:140` |
| 3 (verifier) | V6 | V6 check: the harness gate line | All five cases carry it | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:18` |
| 3 (verifier) | V7 | `TC-6.3-04` seeded `work_units: []`, which `factory-plan.schema.json` refuses (`minItems 1`), so the case carried a plan no reader accepts (RETRO-5-04 class 1) | The seed is a valid one-unit, one-Story plan; it validates against the schema and passes `plan_problem` | `tests/uat/testcases/TC-6.3-04-the-override-ships-and-a-conflict-asks-for-a-rerun.md:103` |
| 3 (verifier) | V8 | The spec's own `## Always`, `## I/O & Edge-Case Matrix` and `## Code Map` still described the digest key, `previous_retro` and a per-unit notice | This round the verifier updated those descriptive lines to the verified shape; no AC checkbox, Intent or Implementation Note was changed | `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md:34`, `:46`, `:53`, `:69` |
| 3 (verifier) | V9 | BMAD 6.12.4 takes an Epic number after `-H`. The code now passes the spec folder after `-H` for a quick unit, which matches AC 1's text, but nothing proves the installed skill accepts a folder there | Reported and BLOCKED: only a live `bmad-retrospective` turn on a quick unit can settle it | `runtime/celestia/shared/domain/rules/plan_retro.py:34`; `.ai-aftifacts/planning-artifacts/epics.md:1730` |
| 4 | W1 | Run `2026-11-07-03` blocked `TC-6.3-02`: the case wrote `gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml` before the folder existed, and the harness origin seeds only `planning-artifacts` | Added `mkdir -p` for the record folder before the write, as `TC-6.3-01` and `TC-6.3-05` do. The product needed no change | `tests/uat/testcases/TC-6.3-02-the-last-story-merge-rings-the-dm-once.md:62` |
| 4 | W2 | Run `2026-11-07-03` blocked `TC-6.3-03`: the Retro PR carried the document only, so `retro_pr_only` answered `sprint-status.yaml` and `CF412` refused the merge before the verdict leg | The `retro/epic-6` seed now writes `sprint-status.yaml` with the unit's retro key (`epic-6-retrospective: done`) on the same branch. Checked against the rule: document plus status in the head tree answers `None` | `tests/uat/testcases/TC-6.3-03-a-retro-pr-merges-on-the-verdict.md:51` |
| 4 | W3 | Run `2026-11-07-03` blocked `TC-6.3-04` for the same reason, one leg earlier: its `retro/epic-6` seed had no `sprint-status.yaml` either | The same status seed was added to that branch, so the conflict leg reaches `_check_harmless` and the `CF402` assertion | `tests/uat/testcases/TC-6.3-04-the-override-ships-and-a-conflict-asks-for-a-rerun.md:97` |
| 4 | W4 | Run `2026-11-07-03` passed `TC-6.3-01` and `TC-6.3-05` | Recorded as PASS in the UAT table and the test-plan rows; the key, summary, `ref` and one-wake assertions are proved on the VM for a project unit's park and a quick unit | `tests/uat/test-plan.md:455`, `:459` |
| 4 | W5 | The runner saw a wording fault, not a behaviour fault: when a Retro PR's head lacks `sprint-status.yaml`, `CF412` opens with "PR <n> changes .ai-aftifacts/implementation-artifacts/sprint-status.yaml", though the PR never changed that path | Recorded as a deferred item, not fixed: spec `deferred:` entry plus the register row. The refusal itself is correct and the rest of the message names the rule | `.ai-aftifacts/implementation-artifacts/deferred-work.md:483`; `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:1804` |
| 4 | W6 | After the seed fixes, every case's key, summary and `ref` was replayed again through the real use case and the real plan reader | All five match: `runner:retro:epic-6:6-2:parked`, `runner:retro:epic-5:5-7:merged`, `runner:retro:spec-reset:spec-reset.1:parked`, with the `ref` each case asserts. Four plans still validate and all 19 fences parse | `tests/uat/testcases/TC-6.3-01-the-last-story-park-rings-the-dm-for-a-retro.md:202` |
