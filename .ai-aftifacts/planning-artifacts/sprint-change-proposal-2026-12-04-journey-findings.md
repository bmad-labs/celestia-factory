---
title: Sprint change proposal — journey findings J1-J26 into the reliability spec
date: 2026-12-04
trigger: user journey run 2026-12-03 (tests/uat/run/2026-12-03-journey/)
mode: batch
status: approved
approved_by: User, 2026-12-04, with decisions A draft Plan PR, B board_owner, C dependencies list, D one Lab per work unit (RD-6 to RD-9)
---

# Sprint change proposal — journey findings into the reliability spec

## 1. Issue summary

A real run of UJ-1 to UJ-4 on `factory-lab` (2026-12-03, 2 h 22 min) merged the Todo CLI to `staging`,
but only with 17 operator workarounds. It found 26 defects (J1-J26) beyond the eight causes already in
`spec-factory-reliability` (V1-V8), and it refined V1: any `<` in a command, not only a heredoc, gives the
`celestia` call an open stdin. Evidence per finding: `tests/uat/run/2026-12-03-journey/findings.md`;
summary: `summary.md` there. The User also asked for D19 (status line: Role, model, effort, subagents)
and D20 (pronouns), both already in the spec.

Three patterns explain most of the run:

1. **The court goes silent after any irregular step.** No owner asks for a Plan PR review (J15), a PR-only
   Dev session tells nobody (J19), a saved session never ends (J20), a refused sync tells nobody (J14).
2. **The User's words and the CI's words never reach an Agent.** A GitHub reply arrives as a link only
   (J5), CI failure text arrives nowhere (J22), so Agents ask in their panes (J6, J8) or work blind.
3. **Gates judge the wrong thing.** A turn end is judged as a build end (J11), a hash is read as coverage
   (J21), a planned dependency is flagged unplanned (J23), a criterion result is refused (J17), a
   quick-flow retro is refused (J25), and quoted text trips the guards (J3, J18).

## 2. Impact analysis

- **Epic 9** grows from nine Stories to fourteen (9.10 pronouns, 9.11-9.14 new); Stories 9.1-9.5 gain acceptance criteria.
- **PRD:** no requirement changes. FR-5, FR-13, FR-17, FR-20, FR-25, FR-33, FR-34, NFR-5 already ask for
  the outcomes.
- **Spine:** AD-1 (the runner restarts itself on a deploy), AD-3 (Lab contacts at `lab-create`), AD-6 (a
  build result only from a spec status), AD-7 (a refused sync reaches the User), AD-14 (board owner, if
  decision B passes).
- **Design package:** `inbox.item` gains `text`; the `PreToolUse` hook denies `AskUserQuestion` (`CF208`); the `CF304`
  refusal carries CI output; `factory-plan.yaml` gains planned dependencies (if decision C passes).
- **Code already proven wrong in the source:** `quality_app.py:223` (J21), `retro_pr_only.py:46-47` (J25),
  `holdout_result_request.py:23` (J17), `risk_flags.py:84-102` (J23), `gh_write_command.py:8,42-46` (J2,
  J3), `read_build_result_usecase.py:104-106` (J11). The scratch repo fixed J21 and J25 by Proposals; the
  Factory source still needs both.

## 3. Recommended approach

Direct adjustment of Epic 9 and the spec. Build order: 9.2 (V1), 9.3 (J11, J19, J20), 9.11 (User words),
9.12 (gates), 9.4 (setup, J13, J14), 9.13 (runner deploy), 9.1, 9.5, 9.14 (guards), then 9.6-9.9.
Effort: high. Risk: medium; every change has a reproducing case in the run evidence.

## 4. Change proposals

### 4.1 Amended capabilities and Stories

| Finding | Capability / Story | Change |
| --- | --- | --- |
| V1 refined | CAP-2 / 9.2 | Done in the spec: any `<` in the command triggers it |
| J11 | CAP-3 / 9.3 | The runner writes a result only when the spec says `in-review` (with its PR at `HEAD`) or `blocked`; a turn end with the spec at `draft`, `ready-for-dev` or `in-progress` writes nothing and stops nothing (AD-6 wording) |
| J19 (1) | CAP-3 / 9.3 | When the PR for an already-recorded head appears, the runner rings the DM and the App Validator once for that head |
| J20 | CAP-3 / 9.3 | A Dev session that ran `final-save` with no stop in progress is ended `story-end`, so the reconcile pass can re-dispatch |
| J12 | CAP-3 / 9.3 | The session record keeps the stop's own reason (`story-end`), not `window-closed` |
| J13, J14 | CAP-4 / 9.4 | A setup PR carries only product files, never a Ticket Tree file; the runner writes the setup Story's `done` on `staging` after the User's merge; a sync that does not merge opens one Escalation with the conflicting paths (AD-7) |
| J10 | CAP-4 / 9.4 | `celestia request sync-staging` is built, as AD-7 and the API list name it |
| J15 | CAP-5 / 9.5 | The PO asks the Review Lead for an in-Epic Plan PR review itself; the DM skill and the Review Lead skill say so |
| J19 (2, 3) | CAP-5 / 9.5 | `lab-create` adds the Lab's Agents to `contacts.json` (DM and both Lab members, AD-3); Role skills forbid a promise of a timed recheck and wait on an inbox item |
| J6 | CAP-5 / 9.5 | Every `--settings` file denies `AskUserQuestion` through the `PreToolUse` hook (`CF208`), since the vendored settings schema names no such tool and 2.1.308 support is unverified; a `waiting` Agent is one health problem and one notice to the User |
| J18 | CAP-1 / 9.1 | The holdout tripwire treats an exclude pathspec (`:!`, `:(exclude)`) as no read and sets no `holdout_read` mark |
| J9 | — | Decision D below |
| D19, D20 | CAP-7 / 9.7, CAP-10 / Story 10 | Already in the spec; carried into `epics.md` as 9.7 criteria and Story 9.10 |

### 4.2 New capabilities and Stories

**CAP-11 / Story 9.11 — The User's words reach the Agent** (J5, J8, J24)

- A `user-reply`, `user-review` and `user-issue` inbox item carries the User's text (`inbox.item.text`,
  capped, with the link kept in `ref`).
- Every question to the User goes to GitHub: an Escalation issue, or the Plan PR for the split question
  (decision A). No Role asks only in its pane.
- The Silver Escalation names each flag with the code it is about and a real recommendation (FR-33,
  FR-20).

**CAP-12 / Story 9.12 — Gates judge the real thing** (J16, J17, J21, J22, J23, J25)

- `celestia holdout result` accepts `criterion` as its contract says; the App Validator skill records each
  proven criterion; the `CF304` text names criterion records.
- `quality_app` reads a check's value from stdout only.
- A dependency the Blueprint plans raises no risk flag (decision C).
- A quick-flow Retro PR merges: the check refuses only a real deletion of `sprint-status.yaml`.
- The `CF304` refusal and the DM's inbox item carry the failing check's summary and the last lines of its
  output.

**CAP-13 / Story 9.13 — The runner runs the code it deployed** (J7, J26)

- A runtime deploy restarts the runner process itself after the Agent sessions reach their safe points
  (AD-1); the launchd job always points at the deployed runtime, never the User's checkout (the installer
  shim and the first `start`).

**CAP-14 / Story 9.14 — Guards judge the command, not its text** (J2, J3, J4)

- The gh tripwire reads only commands in command position; a heredoc body is data. A command it cannot
  parse is refused with its own code and message, not as a GitHub write.
- `gh run list` and `gh run view` are reads.
- A write outside the worktree is refused with a message that says so, not "Protected".

### 4.3 Decisions for the User

| # | Question | Recommendation |
| --- | --- | --- |
| A | Where does the PO ask the split question (J8)? | In the Plan PR, opened as a draft with the read-back and the question at the top, assigned to the User. FR-5 puts the read-back with the split, and C12 makes GitHub the only meeting place. The pane rule goes |
| B | Where does the Progress Board live for an org repo (J1)? | A `board_owner` setting, default `user_github_login`; the User sets it to the org for an org repo |
| C | How does the rule know a dependency is planned (J23)? | The PO lists each Story's planned dependencies in `factory-plan.yaml` (`dependencies`) from the Blueprint; the risk rule flags only a name not listed there |
| D | One or two Labs per work unit (J9)? | One Lab per work unit, as spine AD-1 says; the DM skill changes. Two Labs in v1 means two units at once (look-ahead) |

### 4.4 Artifacts that change on approval

- `SPEC.md`, `issue-map.md`, `reliability-decisions.md`, `stories.yaml`, `.memlog.md` of
  `spec-factory-reliability`.
- `epics.md` Epic 9: amended 9.1-9.5, 9.7; new 9.10-9.14; coverage map; `sprint-status.yaml`.
- Spine: AD-1, AD-3, AD-6, AD-7, and AD-14 for B.
- Design: `02-factory-records/inbox.item` (`text`) through `render_records.py`;
  `05-claude-code-integration/settings` (deny `AskUserQuestion`); `05-claude-code-integration/status-line.md`
  (D19); `06-data-modeling/term-set.schema.json` and `lab.created` (D20); `factory-plan` schema for C;
  `01-project-structure/configuration.md` for B.
- `demo-issues-2026-12-03.md` gains a pointer to the journey findings.

## 5. Implementation handoff

- **Scope:** Moderate to major: Epic 9 doubles, five spine rules change.
- **Developer (`bmad-build`):** Stories in the build order of section 3, each starting with the failing
  test its finding names.
- **Next UAT:** repeat the journey with `tests/uat/harness/court_watch.sh`; success is the same four
  journeys with no operator workaround, the Release report, and the unit-end restart.
