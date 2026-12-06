# Findings — journey re-run 2026-12-06-03

Each finding has an id `R<n>`, a severity, the evidence, and the cause when the run proved it. Times are
UTC from `log.md`. R20 is not used.

## Blockers: the court stopped until a person acted

| Id | Finding | Evidence | Cause |
| --- | --- | --- | --- |
| R10 | After the App Validator passes a Story, nobody asks the Review Lead to review it. The Delivery Manager says it waits for a verdict; the Review Lead waits for a message. Lost 16 min (02:40 → 02:56). The health digest at 02:54 woke the DM, which then found the gap itself. | DM transcript 02:41:02 "I'm waiting on the Review Lead's `verdict`"; `requests.jsonl`; Review Lead inbox empty | `skills/factory-delivery-manager/SKILL.md` "Validate a Story" stops at the Validator message. No step says "on a pass, send the Review Lead the PR and SHA". `skills/factory-review-lead/SKILL.md:91` expects that message. The 2026-12-06-01 sweep worked only because the DM guessed it. |
| R11 | A setup Story claimed while the Lab's Dev session is live is never dispatched again. Hit twice (02:40:52, 03:21:55). First time: workaround from Escalation #85. Second time: Story parked for good. | `runner-log-tail.txt` "the setup branch `setup/add-github-pull-request-template-md` already exists and no record gives it to Story"; Escalation #85 | `dispatch_story_usecase.py:134-143`: `_worktree` makes the branch and worktree, `_launch` raises "Another live session is named Xiangling", `_forget_worktree` drops the record and keeps the branch. Then `_check_setup_branch` (`:186-195`) refuses the branch that has no record. |
| R14 | A setup Story the User merged stays in its run state (`validating`, then `parked`). The runner writes the spec `done` on `staging`, but no run record moves to `merged`. Two parked Stories plus R11 filled the Lab's parked cap of 2, and Lab 1 deadlocked: even the rebase of `todo-cli.1` was refused `CF413`. A second Lab cannot help, because a parked Story stays tied to its Lab. Freed only by a Plan PR that dropped the two Stories. | `runs/todo-cli.setup-*.state.jsonl`; Escalations #83, #86; `request.refused` CF101 03:04:23 | `execute_request_usecase.py` `_story_branch` accepts only `story/<id>-` branches, so the DM's merge request for a `setup/` PR is refused `CF101`. The `main` → `staging` sync writes the spec `done` and no run state. |
| R18 | A User reply to a follow-up question on an Escalation that was already answered reaches nobody. | `github-watch.json` `escalations: []` from 03:07:19; the reply `7450537903` is in no inbox | The runner drops the issue from its watch after the first answer. The Operations Director then asked a new question on the same issue (#86). |
| R21 | A Dev re-dispatched for review fixes pushed a new head without the `building` move. The runner never read the result and nobody was rung. 24 min with no progress, and the 03:42 digest did not see it. | `runs/todo-cli.1.state.jsonl` stays `claimed` after the push of `2fde47a` at 03:27:41 | `read_build_result_usecase.py:195,217` reads only runs in `building`. The Dev made the fixes by hand and skipped `bmad-build-auto`, which makes the move. |
| R24 | No Release report. The trigger is "every Story of the unit is done", and `setup-pr-template` stays parked (R11). The runner still said "the last Story of spec-todo-cli is merged" and ran the retro. Nobody tells the User that the Feature is ready to try. | No `factory:release` issue in `issues.txt`; DM inbox notice at 04:24:39 | The retro notice and the release notice judge the unit differently. |

## High

| Id | Finding | Evidence |
| --- | --- | --- |
| R1 | `board_owner` (decision B, RD-7) has no Story in `epics.md` and no code. The board sync looks under `user.projectV2` for an org repo and fails. | `runner-log-tail.txt` "Could not resolve to a ProjectV2 with the number 1. (user.projectV2)"; Escalation #79 |
| R8 | Nothing tells the User that a Setup PR is ready to merge: no assignee, no comment, no issue. The User must watch GitHub. | `2.4-setup-pr-80.json` (assignees empty) |
| R12 | The health digest does not see a stalled Story: a Story that passed validation with no review, a refused dispatch, or a pushed head with no result. It lists only `staging-failing` and `board:sync`. | `final/health.jsonl` at 02:54, 03:10, 03:26, 03:42 |
| R15 | The Python preset's duplication check scans the whole tree: `npx jscpd .` reads `.venv`, `.claude`, `.factory-runtime` and `_bmad` (6.77 %). So the first feature PR always fails CI. The DM and Dev fixed it with a `.jscpd.json` in the product, plus Plan PR #88. | DM transcript 02:57; `quality.toml` `[checks.duplication]` |
| R16 | A Silver Escalation for `unplanned-dependency` does not name the packages. It shows the first lines of `pyproject.toml` and `uv.lock`, and its recommendation is generic. The plan listed no `dependencies` (decision C), although the PO named the dev tools in the Plan PR gaps. | `2.3-escalation-84.txt`; `1.3-plan-pr-78.json` |
| R17 | Any `staging` commit that is not a status-only `done` makes a graded PR stale. That includes a `main` → `staging` setup sync and a plan-only Plan PR. Each costs one rebase, a re-validation, a re-review and a new grade. PR #81 needed three rebases. | `requests.jsonl` CF402 at 03:04:22 and 03:57:12 |
| R19 | Review results are not stable. PR #81 at `3f5ea07` was approved with 0 findings. At `ea3d02b` (only a merge of `staging`) it was sent back with 6 findings, one of them blocking (coverage `source` counts the tests). The Review Lead's diary names the cause: the first reviewer did not get the plan entry. | `final/reviews/81/*.json`; review-lead diary 04:29:53 |
| R22 | Each new SHA of a Silver PR opens a new Escalation with the same question (#84, #89, #90). Earlier ones stay open after the answer and after the merge. | `issues.txt` |

## Medium and low

| Id | Severity | Finding | Evidence |
| --- | --- | --- | --- |
| R2 | Low | Start message: "the Blueprint has no spec; the Factory goes on without them". | `1.2-start.txt` |
| R3 | Low | At VM boot the launchd runner came back to finish the stop of the run before (`stop.json` finished at 02:12:14). Harmless; the stop then worked. | `pre-reset/runner-after-boot.txt` |
| R4 | Low | The guard refuses an Agent's `Write` to its own Claude scratchpad (`/private/tmp/claude-501/.../scratchpad/`), the folder Claude Code tells the Agent to use. Costs one turn. | `alerts.jsonl` 02:24:29; `protected_path.py:127` |
| R5 | Low | Plan PR body has an empty `**Gaps**` heading above the real `**Gaps I found**`. | `1.3-plan-pr-78.json` |
| R6 | Medium | The DM claims a second Story into a Lab whose only Dev is live; the runner logs a refused dispatch every loop. It also opens the R11 path. | `runner-log-tail.txt` "Another live session is named Xiangling" |
| R7 | Medium | A setup worktree has the Story spec but not the unit `SPEC.md`; the Dev worked from the PRD. | PR #80 body "SPEC.md is missing from the worktree" |
| R9 | Low | A `bmad-build-auto` subagent made a product commit with a `Co-Authored-By` trailer. | lab-1-dev diary 02:40:36 |
| R13 | Low | The board sync and its health problem go on after the User chose "run without a board". | `health.jsonl` every digest |
| R14b | Medium | Escalation #83 asked the User to merge #80 and #82, which the User had merged 10 to 20 min before. The OD then added a memory to check first. | `2.3-escalation-83.txt` |
| R23 | Low | The runner read the build result between the two commits of the BMAD override: `done` first, then the flip to `in-review`. It wrote `blocked`, then read the flip later, and the court went on. | `story/todo-cli.3` log `bd5078d`, `d7ac9a9` |
| R25 | Low | `celestia push` cannot force, so a rebase becomes a merge of `staging` into the Story branch. Works, but the Story PR history is noisy. | lab-1-dev diary 03:24:19 |

## Fixed since 2026-12-03 (seen working in this run)

| Old id | Seen |
| --- | --- |
| V1 stdin hang | No `celestia` call lived past 120 s in the whole run. |
| V2, J5 wake | Every inbox item and DM woke its Agent; typed User words in a pane reached the Agent (9.11). |
| V3 App Validator after start | Keqing started with Lab 1 and validated every head. |
| V5, J13, J14 setup branch and sync | Setup PRs #80 and #82 went to `main` with one product file each; the runner merged `main` into `staging` and wrote the status-only `done`. |
| V6 BMAD | Start checked every named skill. |
| V7 budget | `budget.json` 61.78 USD equals the Role sum. |
| J15 plan review | Plan PRs #87, #88, #95 merged on the Review Lead's verdict in about 1 min. |
| J19 PR at head | Build results waited for the PR head; no Dev stopped before its push. |
| D20 pronouns | Every message used `Name (pronouns)`. |
| FR-14 | User issue #94 became fix Story `todo-cli.fix-94`, built, Gold, merged in 10 min. |
| Escalation quality | #79 and #85 had the point first, code quoted, options, recommendation and default. #85 named the root cause. |
