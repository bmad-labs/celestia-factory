---
title: Sprint change proposal — journey re-run findings R1-R25 into Epic 9 follow-up Stories
date: 2026-12-06
trigger: user journey re-run 2026-12-06-03 (tests/uat/run/2026-12-06-03/)
mode: batch
status: approved
approved_by: User, 2026-12-06, with decisions E runner review-request, F Release on all features merged, G Ticket Tree commits keep a grade, H board_project_number = 0 (RD-10 to RD-13)
---

# Sprint change proposal — journey re-run findings into Epic 9

## 1. Issue summary

RETRO-9-05 asks for a full journey with no babysitter before Epic 9 counts as done. The re-run on
`factory-lab` (2026-12-06, 2 h 33 min, Factory `cdfe3e17`) built and merged the whole Todo CLI to `staging`:
3 setup Stories, 3 features, and 1 fix from a User issue. It needed 3 operator workarounds, against 17 on
2026-12-03. No `celestia` call hung, and three Stories went from claim to merge with no User step, all Gold.

It still fails RETRO-9-05. Six findings stop the court until a person acts (R10, R11, R14, R18, R21, R24),
and 18 more cost time or trust. Evidence per finding: `tests/uat/run/2026-12-06-03/findings.md`; timeline
in `log.md` there.

Two patterns explain the blockers:

1. **A handoff that only a model remembers gets skipped.** Nobody asks the Review Lead after a pass (R10);
   a fix-loop Dev skips the `building` move, so no result is read (R21). Both worked in an earlier run only
   because an Agent guessed the step.
2. **A setup Story has no end in the runner's records.** Its run state never leaves `validating` after the
   User's merge (R14), a refused dispatch leaves a branch that blocks it for good (R11), and the unit that
   holds it never counts as done, so no Release report is sent (R24). Two stuck setup Stories filled the
   Lab's parked cap and deadlocked the Lab.

## 2. Impact analysis

- **Epic 9** grows from 14 to 18 Stories: 9.15-9.18 below. Stories 9.3, 9.4, 9.5, 9.11, 9.12 are done and
  stay done; the new Stories carry their follow-ups.
- **PRD:** no requirement changes. FR-6, FR-8, FR-12, FR-13, FR-14, FR-17, FR-33 already ask for these
  outcomes.
- **Spine:** AD-7 (a setup merge also writes the run state `merged`), AD-6 (who reads a fix-loop build
  result), AD-13 or AD-16 for decision G, AD-14 (`board_owner`, already decided as RD-7 and never
  routed to a Story).
- **Design package:** `inbox.item` gains `review-request` if decision E passes; `configuration.md` gets
  `board_owner` and `board_project_number = 0`; the python preset `quality.toml` duplication command.
- **Code already proven wrong:**
  - `dispatch_story_usecase.py:134-143`, `:186-195` (R11)
  - `execute_request_usecase.py:1197-1208` `_story_branch` (R14)
  - `watch_github_usecase.py:147` skips an answered Escalation (R18)
  - `read_build_result_usecase.py:195,217` reads only `building` (R21)
  - `release_report.py:14` `ready_units` needs every Story `done` (R24)
  - `protected_path.py:127` refuses the session scratchpad (R4)

## 3. Recommended approach

Direct adjustment: four follow-up Stories in Epic 9, then the journey again as the gate (RETRO-9-05).
Build order: 9.16 (setup end), 9.15 (handoffs), 9.17 (User answers), 9.18 (gates and small fixes).
Effort: medium. Each blocker has a one-place cause in the code or a skill, and a reproducing record in the
run. Risk: low to medium; decision G touches the merge rule.

## 4. Change proposals

### 4.1 New Stories

**Story 9.15 — Every handoff has an owner the runner checks** (R10, R21, R8, R12)

- When every Holdout Scenario or criterion result at a Story PR's head passes, the Review Lead gets one
  review request for that PR and SHA (decision E), and the DM skill names the same step.
- The build-result reader reads a run in `claimed` or `building` while a Dev session holds it, so a
  fix-loop Dev that skips the `building` move still gets its head read and its DM rung.
- When a setup Story passes validation, the runner assigns its Setup PR to the User and posts one comment:
  "Validated at `<sha>`; ready for you to merge."
- The health digest names a stalled Story: validated with no review for 10 minutes, a dispatch refused 3
  loops running, or a pushed head with no build result for 10 minutes. Each is one health problem with the
  Story id.

**Story 9.16 — A setup Story ends when the User merges it** (R14, R11, R24, R6, R7)

- The `main` → `staging` sync that writes a setup Story's `done` also writes its run state `merged`, so the
  Story leaves the Lab's parked count (AD-7). A DM merge request for a merged Setup PR accepts the Story's
  recorded `setup/` branch.
- A dispatch checks that the Lab's Dev session is free before it creates a worktree. A launch that still
  fails removes the branch and worktree it made, so the next loop starts clean.
- The DM claims a second Story into a Lab only when its Dev session is idle (skill text).
- A setup worktree also gets the unit's `SPEC.md`, untracked, like the Story spec.
- The Release report fires on the same condition as the retro notice (decision F), and it lists any setup
  Story still open, with its PR.

**Story 9.17 — Every User answer is heard, and each question is asked once** (R18, R22, R16, R14b, R1, R13)

- The runner watches an Escalation until its issue is closed, not until its first answer; every new User
  comment becomes one `user-reply` item.
- A Silver PR keeps one Escalation: a new SHA comments on the open issue instead of opening another, and
  the runner closes the issue when the PR merges or closes.
- The Silver Escalation names every new package and its licence, and gives a real recommendation. The PO
  skill lists each Story's planned packages in `factory-plan.yaml` `dependencies` (RD-8), from the Plan
  PR's own gaps.
- Before an Escalation about a PR, the opener reads the PR's state; the OD and DM skills say so.
- `board_owner` (RD-7) is built: default `user_github_login`, the org for an org repo. `board_project_number
  = 0` means "no board": no sync and no health problem. The OD's board Escalation names this setting.

**Story 9.18 — Gates and reviews stay stable** (R15, R17, R19, R23, R4, R9, R2, R5)

- The python preset's duplication check ignores `.venv`, `.claude`, `.factory-runtime`, `_bmad`,
  `.ai-aftifacts` and `report/`.
- A graded PR stays mergeable when `staging` moved only by Ticket Tree files: plan file, Story specs, retro
  files (decision G). A sync that brings product files still needs the rebase.
- The Review Lead gives each reviewer subagent the Story's plan entry (`touches`, `dependencies`,
  `blueprint_refs`) with the packet.
- A spec at `done` while the Dev session is live is the BMAD override's first commit, before its flip to
  `in-review`: the build-result reader writes nothing for it, not `blocked`.
- The guard lets a session write under its own Claude Code scratchpad folder.
- Role settings remove the `Co-Authored-By` trailer from product commits. Verify the 2.1.308 setting name
  first (Context7, then a smoke run).
- Start message and Plan PR template text fixes (R2, R5).

### 4.2 Findings with no new Story

| Finding | Route |
| --- | --- |
| R3 runner finishes an old stop at boot | No change: correct behaviour, recorded in the test plan |
| R25 `celestia push` cannot force | Deferred: a merge of `staging` works; revisit with decision G |
| R14b stale Escalation | Covered by 9.17 (read the PR first) |
| R6 second claim while the Dev is live | Covered by 9.16 |

### 4.3 Decisions for the User

| # | Question | Recommendation |
| --- | --- | --- |
| E | Who asks the Review Lead after a pass (R10)? | The runner sends a `review-request` item when every result at the head passes, and the DM skill also says it. A model-only step was skipped in this run. |
| F | When does the Release report fire while a setup Story is still open (R24)? | When every feature and fix Story of the unit is merged, the same check as the retro notice. The report lists any open setup Story and its PR. Setup work goes to `main` on its own path, so it never holds a Feature back. |
| G | Which `staging` moves keep a PR's grade (R17)? | Status-only `done` lines (as now) plus Ticket Tree-only commits: plan file, Story specs, retro files. A sync with product files still needs the rebase. PR #81 lost two rebase loops to plan-only commits. |
| H | How does the User say "no board" (R13)? | `board_project_number = 0` in `factory.toml`. The board sync then stops and raises no health problem. |

### 4.4 Artifacts that change on approval

- `spec-factory-reliability`: `SPEC.md` (CAP-15 to CAP-18), `issue-map.md` (R1-R25 routing),
  `reliability-decisions.md` (RD-10 to RD-13 for E-H), `stories.yaml`, `.memlog.md`.
- `epics.md` Epic 9: Stories 9.15-9.18 with acceptance criteria; coverage map; `sprint-status.yaml` (four
  backlog rows, `epic-9` back to `in-progress`).
- Spine: AD-6 (fix-loop build result), AD-7 (setup `merged` run state), AD-14 (`board_owner`,
  `board_project_number = 0`), and AD-16 for decision G.
- Design: `02-factory-records` `inbox.item` gains `review-request` (decision E) through `render_records.py`;
  `01-project-structure/configuration.md` (`board_owner`, `board_project_number = 0`).
- `tests/uat/test-plan.md`: RETRO-9-05 gate row names this run as FAIL; the journey map stays the gate.

## 5. Implementation handoff

- **Scope:** Moderate. Four Stories, three spine rules, one record field.
- **Developer (`bmad-build`):** Stories in the order of section 3, each starting with a failing test built
  from its finding's record in `tests/uat/run/2026-12-06-03/evidence/`.
- **Next UAT:** the same journey from the same reset. Success: no operator workaround, a Release report, and
  UJ-4 run on a day with its own daily review.
