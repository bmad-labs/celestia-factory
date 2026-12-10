---
epic: 9
date: 2026-12-10
verdict: accepted-with-open-items
criteria: declared
headless: true
---

# Epic 9 retrospective — The court runs without a babysitter

## Epic summary

| Item | Value |
| --- | --- |
| Epic | 9, `epics.md:2226-2868`, twenty-eight Stories (`9.1`…`9.28`) |
| This document's scope | Epic close, with the 9.21–9.28 follow-up in detail. The 9.1–9.14 half was retrod in `epic-9-retro-2026-12-06.md` |
| Build range | `c3955cc1^..6c8cfe5e` on `feat/epic-9-reliability` in worktree `celestia-merge-9-26`: 128 commits, 9 merges (all measured), 119 non-merge |
| Stories built in this range | `9.21`…`9.28`, eight Stories, each merged with its own `feat(9-…)` merge (`git log --merges`) |
| Stories tracked as done | 28 of 28 at `a4e341a5`. `9-21`…`9-28` read `done` (`sprint-status.yaml:164-171`), and every spec reads `status: 'done'` |
| Stories unfinished | none. `detect-epic --epic 9` returned `pending_stories: []` at `a4e341a5` |
| Declared criterion | `epics.md:2228-2231`: "Every Story here makes one of those impossible, with a test that fails before the fix" |
| Epic gate | RETRO-9-05: a full journey with no operator workaround (`sprint-change-proposal-2026-12-08-journey-findings.md:4`) |
| Final gates | head `bad82450`: `ruff format --check` 1186 files (re-run here: `1186 files already formatted`), `ruff check` clean, `pytest` 7573 passed, `node --test` 37 pass 0 fail (`current-situation-epic-9-reliability.md:7-8`) |
| Journey | **PASS** `tests/uat/run/2026-12-10-01/summary.md:3`, UJ-1…UJ-3 with no operator workaround |
| Branch state | not pushed, `main` untouched (`current-situation-epic-9-reliability.md:12`) |
| Tracker fix | `bf201bf4` closes the eight Stories in `sprint-status.yaml`; `a4e341a5` banks the review, triage, UAT and proposal records. The build's diff is unchanged |
| Remaining record defect | Resolved: `epic-9` reads `done` (`sprint-status.yaml:143`) at `3518da76` |

### Evidence inventory

| Evidence | State |
| --- | --- |
| Epic spec | `epics.md:2226-2868`, 28 Stories with ACs; the epic preamble declares the test-first rule |
| Story specs | `spec-9-15-…` … `spec-9-28-…`, all present; every one reads `status: 'done'` at `a4e341a5` |
| Plans | `plan-9-15.md` … `plan-9-28.md`, all present |
| Review lens reports | 94 files for `9.21`–`9.28` (blind, edge, gap, triage, verify), all tracked at `a4e341a5`; they were 62 untracked when the findings were written |
| Build/verify reports | `report-9-21-verify.md` … `report-9-28-verify.md`, plus `report-9-26x*.md` |
| Probes | `probe-report-2026-12-08-epic-9-followup.md`, 5 probes, 4 PASS / 1 FAIL |
| UAT runs | `2026-12-08-01` (PASS, later challenged), `2026-12-08-02` (FAIL), `2026-12-09-01` (NOT RUN, evidence only), `2026-12-09-10` (9.26 S2 FAIL), `2026-12-10-01` (journey PASS) |
| Decisions | `epic-9-decisions.md`, E9-1…E9-6 |
| Design proposals | `sprint-change-proposal-2026-12-09-epic-9-design-corrections.md` (R1–R10, tracked), `…2026-12-07-9-19-registry-turn-fields.md` (G1–G3, tracked, not applied) |
| Session logs | not read. Process lessons come from plans, triage and review records. A lesson that lives only in a conversation is absent |

## What the evidence shows

| Fact | Source |
| --- | --- |
| The 9.21–9.28 build is 128 commits: 62 `docs`, 41 `fix`, 9 `test`, 7 `feat` (merges excluded) | `git log --no-merges --pretty=%s c3955cc1^..HEAD` |
| Each of 9.21–9.28 ran 2–7 review rounds; mean for the group is 4.0, up from 2.9 in the 9.1–9.14 retro | file counts per `review-9-<n>-<lens>-r<k>.md` |
| 9.23 took 7 rounds and 20 commits; 9.21 took 6; 9.28 took 6 | `review-9-23-*-r7`, `review-9-21-blind-r6`, `review-9-28-blind-r6`; `git_evidence.py` attribution |
| Every `spec-9-15`…`spec-9-28` frontmatter says `review_loop_iteration: 0`, including 9.23 with 7 rounds | `spec-9-23-one-blocked-…md:6` |
| `RETRO-9-02` is marked `done` in the tracker although that field is still wrong | `sprint-status.yaml` action item `RETRO-9-02` |
| 83.2 % of non-merge commits name a Story (99/119), up from 52.8 %; 9.27 names `story-9.27`, which the script does not match, so 9.27 counts as 0 | `git_evidence.py` + commit subjects |
| `ExecuteRequestUseCase` is 2,499 lines, up from 2,272; `ReadBuildResultUseCase` is 862, up from 588 | `wc -l` at head; prior `deferred-work.md:462` |
| 5 probes ran before the build; probe 5 failed and changed 9.22's AC 2 to C1=B | `probe-report-2026-12-08-epic-9-followup.md:13-19` |
| The journey PASS has 4 Low findings and no operator workaround | `2026-12-10-01/summary.md:3`, `findings.md:7` |
| 4 of 8 follow-up Stories have their own UAT result; 9.21, 9.25, 9.26 (S2), 9.28 do not | spec `UAT:` lines; `tests/uat/test-plan.md:649-656` |
| The tracked UAT plan still says NOT RUN for 9.21–9.25, 9.27, 9.28, and FAIL for 9.26 S2 | `tests/uat/test-plan.md:649-656` |
| 9 detail design rows and 1 approval question are unapplied; the 9.19 G1–G3 edits are also unapplied | `sprint-change-proposal-2026-12-09-…:12-20`; `…2026-12-07-9-19-…:5` |
| One UAT run folder has evidence but no summary | `tests/uat/run/2026-12-09-01/` holds `evidence/` only; covered by `uat-9-26-run2.md` |

## Findings

### Product

| Id | Finding | Source | Disposition |
| --- | --- | --- | --- |
| F1 | A User answer cannot take effect when the fix sits in a Protected file. "Run without a board" left `board:sync` failing in every digest to the stop, because `board_project_number = 1` is in Protected `factory.toml` | `2026-12-10-01/findings.md:9-21` | fix now (A10) |
| F2 | An Escalation offered an action no Role may perform: "open the PR" for Protected `quality.toml`; the Review Lead was denied at 21:45:15 | `findings.md:23-34` | fix now (A11) |
| F3 | One Silver decision was asked twice: PR #198 comment plus Escalation #201, same 19 flags. 9.22's DM message and 9.25's Silver ask both fire | `findings.md:36-45` | fix now (A12) |
| F4 | The readiness grade for a merged SHA never settles: holdouts key to the `staging` head, so `readiness of 2b80bee waits at PR 202` repeats; `grades/readiness.jsonl` gains no record after the start | `findings.md:47-57` | fix now (A13) |
| P1 | A Setup Story stayed in `validating` after its PR merged to `main`; the UAT operator wrote `done` by hand (`d9b24660`) to unblock the Lab. Fixed by `eefc290e`, proved at the journey | `2026-12-09-10/report.md:34-52`, `uat-9-26-run3.md` | accepted, fixed |
| P2 | Prose-only ACs rest on text tests. 9.24 AC 1 and 9.26 AC 1 are skill prose; tests pin sentences, and no test executes the rule | `spec-9-26-…md` Verification, "Both files are prose, so no test executes their rule" | fix now (A5) |

### Process

| Id | Finding | Source | Disposition |
| --- | --- | --- | --- |
| P3 | The tracker says the epic is unfinished. `epic-9: in-progress`, `9-21`…`9-28` `ready-for-dev`, specs `in-review` — at a head whose code is merged and whose journey passed | `sprint-status.yaml:143,164-171`; `spec-9-2*.md:6` | fix now (A1) |
| P4 | The review record is false. All 14 specs say `review_loop_iteration: 0` while 90 lens reports exist; RETRO-9-02 was marked done anyway | `spec-9-23-…:6`; `sprint-status.yaml:RETRO-9-02` | fix now (A2) |
| P5 | Review evidence never entered the branch. 62 of 90 review/triage/verify files for 9.21–9.28 are untracked, as are the two design proposals | `git status --porcelain .ai-aftifacts` | fix now (A3) |
| P6 | Review loops are longer, not shorter. Mean 4.0 rounds against the prior 2.9; the cap RETRO-9-03 asked for is absent; 4 of 8 Stories took 3+ rounds, 3 took 6–7 | review file counts; `sprint-status.yaml:RETRO-9-03` | fix now (A4) |
| P7 | The gap lens keeps finding tests that cannot fail: 9.25 W3 is GREEN on pre-fix code; 9.28 M1–M4 are untested table rows; 9.21's start-record assertion is "a one-element tautology"; 9.26's real-repo test passed with the recipe reverted | `review-9-25-gap-r3.md` (W3), `review-9-28-gap-r5.md` (M1–M4), `review-9-21-gap-r5.md`, `review-9-26-gap-final.md` (finding 1) | fix now (A5) |
| P8 | Test coverage of composition is thin. F3 and F4 are interactions between Stories; each Story's suite is green, the pair is not | `findings.md:36-57`; per-Story specs | fix now (A5, A12, A13) |
| P9 | The tracked UAT plan lags the runs. 9.26 records a FAIL that the fix and journey overturn; 9.21–9.25, 9.27, 9.28 read NOT RUN after the journey covered five of them | `tests/uat/test-plan.md:649-656`; `2026-12-10-01/summary.md:26-42` | fix now (A8) |
| P10 | Four follow-up Stories have no standalone UAT: 9.21, 9.25, 9.26 S2 after the fix, 9.28. Three specs also hold two contradictory UAT lines each | `spec-9-25-…:111,118`; `spec-9-27-…:147,171`; `spec-9-26-…:198,257` | fix now (A9) |
| P11 | Design debt moved to epic close and stayed. R1–R9 are proposed, R10 (E9-6) needs the User; the 9.19 G1–G3 proposal is still "not applied" | proposal files above | fix now (A6, A7) |
| P12 | The carried god class grew for the third epic running; RETRO-9-07 is open | `deferred-work.md:462`; `wc -l` | fix now (A14) |
| P13 | One run folder has no summary; the run is described only in a Story-level report | `tests/uat/run/2026-12-09-01/`; `uat-9-26-run2.md` | defer (A3 covers commit hygiene) |
| P14 | Documentation dominates the diff: 62 docs commits against 7 non-merge `feat` commits. The record is large, and P3–P5 show it is still not accurate | `git log --no-merges` | accept with note (A3, A8) |

## Story-level patterns

| Story | Review rounds | Commits attributed | Own UAT |
| --- | --- | --- | --- |
| 9.21 claim → dispatch or refusal | **6** (blind r6, gap r5) | 16 | not run; journey covers the shapes |
| 9.22 proved PR + delivery | 2 | 4 | journey covers |
| 9.23 one restart, one question | **7** (blind r7, gap r7) | 20 | journey covers |
| 9.24 setup before feature | 2 | 7 | journey covers |
| 9.25 Silver ask | 3 | 8 | not run; journey covers the shape |
| 9.26 setup PR product files | 3 (+`9-26x` follow-up) | 29 | S1+S3 PASS, S2 FAIL → #191 fixed |
| 9.27 permission hook | 3 | 0 (subject `story-9.27`) | journey covers |
| 9.28 lost login | **6** (blind r6, gap r5) | 15 | not run; scenario 3 needs the User |

The shape: three Stories (9.21, 9.23, 9.28) consumed 51 commits and 19 review rounds between them.
All three are state machines over a live session. Their final gap rounds still found Medium
defects (`review-9-23-gap-r7.md`: "an ended session's restart count and stuck clock pass to the
next session"). Stories that pin one pure rule or one text (9.24, 9.25, 9.22) closed in 2–3 rounds.

## Behavior verification

| Gate or run | What was exercised | Result | Source |
| --- | --- | --- | --- |
| ruff format | whole tree at `6c8cfe5e` | 1186 files formatted (re-run in this retrospective) | command output |
| ruff check | whole tree | clean at `bad82450`; not re-run here | `current-situation-epic-9-reliability.md:7-8` |
| pytest | whole suite | 7573 passed at `bad82450`; not re-run here | same |
| installer | `node --test` | 37 pass, 0 fail | same |
| Journey `2026-12-10-01` | UJ-1 plan and merge, UJ-2 five Stories plus three setup PRs plus four Escalations, UJ-3 release and CLI use, unit retro | **PASS**; 119 `turn.ended`, 0 `unsettled`, max gap 566 s, no pane input, no operator git step | `summary.md:3,24-66` |
| 9.26 UAT `2026-12-09-10` | setup push refusal, sync after a merged setup PR, product conflict | S1 PASS, S2 FAIL (#191), S3 PASS | `2026-12-09-10/report.md:15-19` |
| 9.26 UAT `2026-12-09-01` | evidence only | NOT RUN: plan guard held claims at 90 % of the seven-day window | `uat-9-26-run2.md:1-20` |
| Journey `2026-12-08-02` | validation of 9.15–9.20 | **FAIL**: N1, N2, N3; source of 9.21–9.28 | `2026-12-08-02/summary.md:8-11` |

The epic's own target behavior is observed on the real court: one full journey, no workaround, and
the four findings are Low and do not change a result. The readiness signal (F4) is the one product
surface the journey did not exercise as intended.

## Previous-retro follow-through

Prior retro: `epic-9-retro-2026-12-06.md`, items RETRO-9-01…10. Headless run, so no status was
written. The status each item argues for is recorded here for the leader to confirm.

| Item | Landed? | Evidence | Proposed |
| --- | --- | --- | --- |
| RETRO-9-01 reconcile the Epic 9 record | Partly; closed at `a4e341a5` | `9-21`…`9-28` now `done` (`sprint-status.yaml:164-171`) and `TC-9.3-01` PASS (`test-plan.md:630`); `epic-9` still `in-progress` (`:143`) | in-progress |
| RETRO-9-02 truthful review record | **Yes** at `a4e341a5` | every `spec-9-15…28` carries its real `review_loop_iteration`; `triage-9-22` is present and committed | done |
| RETRO-9-03 cap a Story at 3 rounds | No | 9.21=6, 9.23=7, 9.28=6 | open |
| RETRO-9-04 AC-to-contract at plan time | Partly | 5 probes before the build; probe 5 changed 9.22 AC 2 (`probe-report…:9-19`). No rule is written | in-progress |
| RETRO-9-05 full-court sweep gate before epic close | **Yes** | journey `2026-12-10-01` PASS; `test-plan.md:643-648` cites journeys | done |
| RETRO-9-06 run uncovered TC-9 cases | No | 7 of 8 follow-up rows still NOT RUN (`test-plan.md:649-656`) | open |
| RETRO-9-07 split the two use cases | No, worse | 2,499 and 862 lines at head | open |
| RETRO-9-08 triage four standing court findings | Partly | `deferred-work.md:95,102` hold entries; none is closed | open |
| RETRO-9-09 commit scope for Story work | Partly | 83.2 % against a 90 % bar; 9.27 uses `story-9.27` | in-progress |
| RETRO-9-10 append missing RETRO sets | **Yes** | `RETRO-1`…`RETRO-7`, `RETRO-9` present in `sprint-status.yaml` | done |

RETRO-9-01 and RETRO-9-02 were marked `done` while the defect they named was still visible. That was a
tracker truthfulness defect in its own right. The tracker fix at `a4e341a5` makes RETRO-9-02 true and
leaves RETRO-9-01 one line short: the epic key.

## Action items

Proposed, not applied. Each names an owner and a check that can fail.

| Id | Action | Owner | Check that can fail |
| --- | --- | --- | --- |
| A1 | Reconcile the epic record: `epic-9: done`, `9-21`…`9-28: done`, each spec `status: 'done'` | Leader at epic close | `detect-epic --epic 9` returns `pending_stories: []` and `epic-9` reads `done` |
| A2 | Make the review record true: set `review_loop_iteration` to the highest round in every `spec-9-15…28`; add the missing `triage-9-22` | Leader; build brief | A check compares each spec's field to the highest `r<n>` in its review files; it must fail on today's all-zero state |
| A3 | Commit the 62 untracked review files and the two design proposals, or delete them as working papers | Leader | `git status --porcelain .ai-aftifacts` is empty at epic close |
| A4 | Enforce the round cap: 3 rounds, a 4th only as a rescue with a named scope (RETRO-9-03) | Leader; `bmad-build-auto` brief | No Story has an `r4+` lens file without a rescue record; replaying this range flags 9.21, 9.23 and 9.28 |
| A5 | Require an executable proof for a prose AC: a skill or template rule names the test or journey that exercises it; text tests alone do not close it. Add a composition test where two Stories feed one User decision | Leader; build brief | 9.26 and 9.24 AC 1 fail the new rule today; a regression test fails on the F3 double ask |
| A6 | Apply design rows R1–R9, then put R10 (E9-6, plan-wide setup dependency) to the User | Leader; User for R10 | The proposal reads applied; the design-parity checks pass; E9-6 is decided |
| A7 | Close the 9.19 G1–G3 proposal: ask the User for G1, apply G2 and G3 | User; Leader | The proposal reads applied and the registry schema validates the three fields |
| A8 | Replace the stale `TC-9` rows with the runs that exist; delete the duplicate NOT RUN lines in specs 9.25, 9.26, 9.27 | Leader at epic close | `grep "NOT RUN" tests/uat/test-plan.md \| grep "TC-9\."` names only cases with no run and no journey coverage |
| A9 | Run the standalone cases still missing: 9.21, 9.25, 9.28, and 9.26 S2 after `eefc290e`; mark 9.28 scenario 3 BLOCKED until the User is present | Leader; User for 9.28 s3 | Each row is PASS, FAIL or BLOCKED with a `tests/uat/run/<date>-<nn>/` folder |
| A10 | An answer that names a Protected setting must state the User's own commit, or offer a path the product can take; F1 | Product backlog, next reliability Story | A journey answer "run without a board" clears `board:sync` with no User commit, or the Escalation says why it cannot |
| A11 | An Escalation option must be executable by a named Role; F2 | Delivery module + `factory-delivery-manager` skill | A test rejects an option that names a Protected path unless it says "your own commit"; the #200 shape is covered |
| A12 | One Silver decision, one ask; F3 | Delivery module | A graded Silver PR with an open Escalation produces no second PR comment; a regression test fails on `pr #198`/`#201` |
| A13 | Settle the readiness grade for a merged SHA, or stop the repeated log line; F4 | Reviewing / grades | After a merge, `grades/readiness.jsonl` gains a record for the merged SHA, or the runner stops printing "waits at PR" |
| A14 | Split `ExecuteRequestUseCase` (2,499) and `ReadBuildResultUseCase` (862) | A refactor Story before the next merge-path feature | Each file falls below 800 lines and every existing case passes |
| A15 | Normalise Story scope in commit subjects and reach 90 % attribution | Leader; commit convention | `git_evidence.py` attributes ≥ 90 %; `story-9.27` is matched or renamed to `(9-27)` |

A1, A2, A3, A8 and A9 change records only. A4–A5 change the build brief. A6–A7 await the User.
A10–A14 need Story work.

## Acceptance verdict

**accepted-with-open-items.** Criteria are **declared** (`epics.md:2228-2231`).

### Machine result at `a4e341a5`

`detect-epic --epic 9` on the branch's `sprint-status.yaml` returns `story_count: 28`,
107 `done_stories`, and `pending_stories: []`. No unfinished Story forces **rejected**. The
tracker fix at `bf201bf4` set `9-21`…`9-28` to `done` (`sprint-status.yaml:164-171`), every spec
now reads `status: 'done'` with its real `review_loop_iteration` (9.21 = 6, 9.22 = 2, 9.23 = 7,
9.24 = 2, 9.25 = 3, 9.26 = 4, 9.27 = 3, 9.28 = 6), and `a4e341a5` banks the 94 review, triage and
verify files plus the two design proposals; `git status --porcelain .ai-aftifacts` is empty.

### Recommendation

**Accepted-with-open-items.**

Why accepted:

- Every one of the epic's 28 Stories is `done`; the machine rule no longer blocks.
- The declared criterion holds at Story level: each build report quotes a red-before test, and the
  probe pass caught one wrong AC assumption before the build (`probe-report-2026-12-08-epic-9-followup.md:13-19`).
- The four gates pass at `bad82450`: 1186 formatted, lint clean, 7573 pytest, 37 installer.
- The RETRO-9-05 gate holds: the journey `2026-12-10-01` is PASS with no operator workaround
  (`2026-12-10-01/summary.md:3`), and the four findings are Low and change no result.
- The review evidence the first render could not read is now in the branch, so the record and the
  artifacts agree.

Why not a clean accepted:

- `epic-9` still reads `in-progress` (`sprint-status.yaml:143`). A1's second half fails until it
  reads `done`; a gate that reads the epic key sees an open epic.
- Nine design rows (R1–R9) and R10 (E9-6) are proposed, not applied; the 9.19 G1–G3 proposal is
  still "not applied" (A6, A7).
- Four standalone UAT cases have no own result: 9.21, 9.25, 9.26 S2 after `eefc290e`, 9.28 (A9),
  and the tracked TC rows still lag (A8).
- The carried god class grew again, 2,499 and 862 lines (A14).

These are named, tracked items on a finished epic, which is the accepted-with-open-items shape. A
human decision overrides this recommendation.

## Open questions

1. Which is authoritative at epic close: the merged code and the journey, or the tracker? The
   machine rule says the tracker. The `bf201bf4` fix made the two agree on the Stories; `epic-9`
   still needs its own key set to `done`.
2. Is the readiness grade wrong by design (F4), or is a `staging`-head key the intended input and the
   repeated log line is the only defect?
3. E9-6: should the Setup dependency be plan-wide instead of per unit? 9.24 is built to unit scope
   until the User answers.
4. Are the review lens reports working papers or records? `a4e341a5` banks them as records; the
   convention that they must be committed is still unwritten (A3).
5. Who owns `tests/uat/test-plan.md` at close: the run that produced the evidence, or the leader?
   Epics 8 and 9 both left it stale.

## Assumptions

This was a headless run. Every choice made without the User is recorded here.

- **Epic:** named by the invocation. `detect-epic --epic 9` on the branch's `sprint-status.yaml`
  first returned 20 done and the eight `pending_stories`. Re-run at `a4e341a5` after the tracker
  fix it returns 107 done and `pending_stories: []`; `retro_status: done`.
- **Criteria:** declared by the epic preamble; none profiled.
- **Verdict:** first rendered **rejected** from a non-empty `pending_stories` with no human at the
  console. The re-run after `bf201bf4`/`a4e341a5` has no unfinished Story, so the machine block is
  gone and the document records **accepted-with-open-items** as its recommendation. A human
  decision overrides.
- **Diff range:** `c3955cc1^..6c8cfe5e`. The 9.1–9.20 work predates `c3955cc1` and was reviewed in
  `epic-9-retro-2026-12-06.md`; this document reads that retro's action items, not its diff.
- **Review lens pass:** not re-run. The run read the existing 94 lens, triage and verify files and
  the journey evidence. The `bmad-review` lenses were not invoked on the diff; the gap-lens mutants
  in those files were used as the adversarial source.
- **Gates:** `ruff format --check` was re-run (1186 files). `ruff check`, `pytest` (7573) and the
  installer suite (37) were not re-run; their numbers come from
  `current-situation-epic-9-reliability.md:7-8` and the Story specs.
- **Evidence location:** when the findings were written, the host checkout was on
  `story/9-27-no-agent-waits-on-a-permission-prompt` at `6f2a56e9` with 76 untracked artifacts under
  `.ai-aftifacts`, and the branch worktree was at `6c8cfe5e`. At `a4e341a5` the branch holds the
  review, triage, UAT and proposal records. Where the two differ, this document cites the artifact
  that exists and names which tree holds it.
- **Session logs:** not read.
- **Sprint status:** not written. The invoking agent restricted writes to this document. The retro
  key already reads `done` from the 2026-12-06 run, so no transition is needed; A1–A15 were not
  appended to `action_items`. A leader can run the skill's `update` with this document as `--ref`.
- **Proposed items:** A1–A15 are proposals. None was applied.
