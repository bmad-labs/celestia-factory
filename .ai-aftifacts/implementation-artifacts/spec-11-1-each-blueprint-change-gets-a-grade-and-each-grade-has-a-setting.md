---
title: 'Story 11.1: Each Blueprint change gets a grade, and each grade has a setting'
type: 'feature'
created: '2026-12-30'
status: 'done'
baseline_commit: '8250707a8ce6149cc15b46d32a88ccdf52e13d2a'
route: 'dispatch'
review_loop_iteration: 0
context: ['{project-root}/.ai-aftifacts/implementation-artifacts/epic-11-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** A Blueprint Change PR has no grade. One switch and a fixed path list decide who merges it, so too many PRs wait for the User.

**Approach:** The runner grades each Blueprint Change PR from its changed files and shows the grade as a label. `gold_approver`, `silver_approver` and the new `bronze_approver` decide who merges it.

## Boundaries & Constraints

**Always:**
- The lowest matching grade counts. A file that is both architecture and technical design is technical design. An intent, PRD or holdout file keeps its own grade, also when a design folder holds it.
- The `sprint-change-proposal-*.md` file changes no grade, because each Blueprint change can carry one.
- A red or unfinished check, no Review Lead `approve`, or an open finding refuses the merge at every grade.
- A Blueprint Change PR that changes a path of the User-only list (settings, Agent permissions, workflows) waits for the User at every setting: `Manual`, and `CF202` at the merge (User, 2026-12-30).
- The merge computes the grade again from the head it merges. It never trusts the label.
- A Proposal and a Setup PR keep their rules of today.

**Never:**
- Never remove the label `Manual`. When a key changes to `factory`, or a new commit raises the grade, the User removes the label from an open PR, as today.
- No review by the Operations Director and no diagram (Story 11.2). No change of the User-only list or of the default of `director_merges_proposals` (Story 11.3).
- No new record kind, no new command.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Design only | `architecture/**/designs/x.md` | `gold`; no `Manual`, no assignee | N/A |
| Architecture, PRD or spec | one such file, also with design files | `silver`; `Manual`, User assigned | N/A |
| Intent or holdout | one such file, also with others | `bronze`; `Manual`, User assigned | N/A |
| File of no Blueprint part | `src/app.py` on `blueprint/x` | `bronze` | N/A |
| Change proposal file alone | `sprint-change-proposal-x.md` | `gold` | N/A |
| Key is `factory` | `bronze_approver = "factory"`, intent file, all checks good | `merge-proposal` merges | N/A |
| Key is `user` | grade waits for the User | nothing merges | `CF401` names the grade and the key |
| Failed check | key `factory`, one red check | nothing merges | `CF304` names the check |
| Switch off | `director_merges_proposals = false`, Gold Blueprint PR | merges; a Proposal is still refused `CF401` | N/A |
| New commit | label `gold`, an intent file is added | label becomes `bronze`, then `Manual` | a refused GitHub call is tried on the next loop |
| Wrong value | `bronze_approver = "nobody"` | config refused | `CF608` names the key |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/pr_grade.py` -- `Grade`, `GOLD/SILVER/BRONZE`, `user_approves`: add the Bronze key. Callers for a Story PR (`execute_request_usecase.py:769,1516,2580`, `watch_github_usecase.py:575`) must keep their behavior: a Bronze Story PR asks nobody and never merges.
- `runtime/celestia/shared/domain/types/product_layout.py` -- `blueprint_parts()` gives the globs of each part, `change_proposal` the file to skip. Reuse; do not change.
- `runtime/celestia/shared/domain/rules/protected_path.py` -- `user_only_path` has a `blueprint/` branch to remove; `_matches` and `_relative_text` compare case-folded.
- `runtime/celestia/modules/delivery/usecases/merge_proposal_usecase.py` -- `execute`: the switch check comes before `read_pr`; it must come after, because the branch decides which key counts. Keep the replay path of a merged PR.
- `runtime/celestia/modules/observing/usecases/watch_github_usecase.py` -- `_label_manual`, `_release_user`, `_merges_without_user`. `pull_paths` is one GitHub read per PR per loop.
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:163` -- assigns the User at the open; the watch now assigns after the grade.
- `runtime/celestia/shared/api/impl/github_gh_api.py:212` -- `set_grade_label` replaces the old grade label. Reuse.
- `runtime/celestia/shared/config/test_load_config.py:342` -- proves today that a Bronze key is refused; turn it around.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/blueprint_grade.py` + test -- new pure rule: changed paths and layout → `gold`, `silver` or `bronze` -- one answer for the watch and the merge
- [x] `pr_grade.py`, `protected_path.py` + tests -- Bronze key in `user_approves`; `user_only_path` for Proposals only
- [x] `shared/domain/entities/config.py`, `runtime/config/factory.toml`, both copies of `factory-config.schema.json`, the example toml + tests -- add `bronze_approver`, default `user`
- [x] `merge_proposal_usecase.py` + test -- pick the deciding key by branch; refuse `CF401` with the grade and the key
- [x] `watch_github_usecase.py`, `open_pr_usecase.py`, fakes + tests -- set the grade label when it differs, then assign the User, then `Manual`; no assignee at the open; `_release_user` keeps the User while the grade waits
- [x] `_api.json` with its rendered files, `agent_command_catalog.py`, `error-codes.md`, `error_codes.py` -- texts of `merge-proposal` and `CF401`
- [x] `skills/factory-{po,architect,operations-director,review-lead,delivery-manager}/SKILL.md` + prose tests -- who merges follows the grade; the PO also tells the Operations Director about its PR
- [x] `docs/setup-guide.md` -- grade table, `bronze_approver`, changed meaning of the other keys
- [x] `tests/uat/test-plan.md`, `tests/uat/testcases/TC-11.1-01-*.md` -- one Blueprint PR per grade on the VM; correct `TC-pq-03`

**Acceptance Criteria:**
- Given an unchanged product `factory.toml` with no Bronze key, when the new runtime loads it, then it starts and Bronze waits for the User.
- Given an open Blueprint Change PR, when one watch loop ends, then exactly one grade label is on it and it matches the files.
- Given a Bronze Story PR and `bronze_approver = "factory"`, when the Delivery Manager asks for its merge, then it is refused as today.

## Implementation Notes

## Spec Change Log

## Review Triage Log

Sources: B = blind hunter, E = edge-case hunter, V = verification gap. Pass 1.

| Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- |
| E1, B5: an architecture file inside a configured design folder is Gold | false | reject | The frozen rule says so: a file that is both architecture and technical design is technical design |
| E2: `blueprint_grade.py` is not on the User-only list | low | reject | The frozen block forbids a change of the list. Story 11.3 takes all Factory code off the list, `pr_grade.py` too |
| E3, B11: a Gold Blueprint PR with no question keeps its assignee | medium | patch | `question_waits` answers None with no question and `_release_user` acts on `False` only. PRs open at the upgrade have the assignee of the old `pr open` |
| E4, B10: a refused grade label is tried again for each PR | low | reject | Needs a state flag; more than one open Blueprint PR and a missing label right together are rare |
| E5, B8, V-other 2: `bronze_approver` is not in `FACTORY_SWITCHES` | low | defer | Real: the move gives `CF402`. `shared-domain.md` and AD-16 list the switches, so the design changes first |
| E6, B4: the Review Lead has no verdict rule for an unread holdout | medium | patch | The skill excludes the holdouts and names no verdict |
| E7, B1, V-other 1: a `blueprint/` PR with a workflow or `factory.toml` merges when `bronze_approver` is `factory` | medium | patch, after the User's answer | AD-9 as first approved let it merge. The User chose the wall on 2026-12-30: the User-only list holds for a Blueprint Change PR too |
| E8: `files.change_proposal = "*.md"` makes an intent file Gold | low | reject | Only a wrong setting of the User does this |
| B2: a Blueprint PR the Factory did not open merges | medium | patch | `_check_pull` never reads `by_factory`; the watch skips such a PR, so it has no grade label and no `Manual` |
| B3: a refused assignment blocks `Manual` | low | reject | The next loop tries both again, and the merge refuses by the grade without the label |
| B6: the upgrade guide does not name the new behavior | medium | patch | Design changes merge with the switch off, and `silver_approver = "factory"` now covers the PRD and the architecture |
| B9: the watch reads the files of each open Blueprint PR in every loop | low | reject | One call per PR per loop; a new commit must change the label |
| B12: TC-3.7-04 and `main_branch.py` say only the User merges | low | patch, reject | The case is stale by this change: patch. The docstring was stale before: reject |
| B13: the Architect and PO skills do not name a file of no Blueprint part | low | patch | One such file makes the PR Bronze |
| B14: the `CF401` text does not fit `merge-proposal` | low | patch | A Bronze Blueprint PR can merge, and no Decision Record approves it |
| B15: no VM run yet; TC-11.1-01 misses three keys | low | reject | The run follows this review. Unit tests cover the three keys |
| V1: no test proves that the layout of the product reaches the grade | medium | patch | Four breaks survived |
| V2: no test proves the order assign, then `Manual` | medium | patch | The swapped order survived |
| V3: no test proves that one unreadable PR does not stop the next | medium | patch | An added `break` survived |
| V4: no test reads the merge note | low | patch | A false reason survived |
| V-other 3: the comment in `staging_move.py` names design changes | low | patch | `director_merges_proposals` covers Proposals only |

## Verification

**Commands:**
- `ruff format --check`, `ruff check`, `pytest`, `node --test` as AGENTS.md section 9 names them -- expected: all pass
- `python3 tools/render_api.py`, `check_api.py`, `check_data.py` from `designs/` -- expected: 0 problems

**Results:**
- pytest: 9144 passed, 0 failed; `node --test`: 122 passed; `ruff` clean; `check_api.py`, `check_data.py`, `check_gh.py`: 0 problems.
- UAT on the VM `factory-lab`: TC-11.1-01 PASS on the final code (`tests/uat/run/2026-12-30-03/`); TC-pq-03 PASS and TC-9.30-01 PASS (`tests/uat/run/2026-12-30-01/`), both before the User-only list covered a Blueprint Change PR.
- NOT RUN: TC-3.7-04 and scenario 3 of TC-9.22-01. Both need real Claude Code turns; only their text changed.
