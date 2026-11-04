# Epic 5 Context: Review, grade and merge to staging

<!-- Compiled from planning artifacts at commit 7c235db (2026-11-04): `epics.md` Epic 5 (Stories 5.1–5.10),
     `sprint-status.yaml` (5.1 done, 5.2–5.10 backlog), the design package and the code tree at that commit.
     Regenerate if the planning docs change. -->

## Goal

Every Story PR is reviewed by a separate, stronger Agent on a clean context, and each finding becomes its
own comment on the line it is about. The Delivery Manager settles findings with the Lab in the finding's
own thread, so the User is pulled in only when five Review Cycles cannot fix a PR. After the review, fixed
yes/no rules grade the PR: Gold merges to `staging` with no User action, Silver comes to the User with the
code quoted, Bronze goes back to the Lab. The same rules grade the repo after every merge, and a drop adds
fix Stories without asking. No Agent can push to or merge into `main` (FR-9 to FR-12, FR-32, FR-33).

## Stories

- Story 5.1: Quality Contract runs in CI on every PR
- Story 5.2: The Review Lead reviews each PR with fresh eyes
- Story 5.3: One verdict, one inline comment per finding
- Story 5.4: The Delivery Manager settles review comments
- Story 5.5: Rescue after five Review Cycles
- Story 5.6: PR Grade before any merge
- Story 5.7: Gold PRs merge to `staging` with no User action
- Story 5.8: Silver PRs wait for the User's review
- Story 5.9: Readiness Grade after every merge
- Story 5.10: Plan changes inside an Epic merge after review

## Requirements & Constraints

- The review starts only after CI is green and the App Validator passed for that SHA. A move to
  `reviewing` or a verdict before that is refused with `CF304`.
- For each PR, the Review Lead starts one fresh reviewer subagent on the PR SHA. Its packet holds only the
  Blueprint refs, the Story, the diff, the CI results and the holdout results. Never holdout text, a Lab
  Diary or Lab notes.
- The Review Lead judges Blueprint fit and maintainability. The App Validator judges behaviour. The Lab's
  own `bmad-build-auto` self-review keeps edge cases and verification gaps only.
- Every finding cites a Blueprint section, a Story criterion or a failed holdout id. Findings are posted as
  one GitHub review with event `COMMENT`, one inline comment per finding; the verdict file is the approval,
  never a GitHub approval.
- The Review Lead uses a different model from the Dev Agent.
- A PR Grade reads only results keyed by SHA. Gold merges alone; Silver waits for the User; Bronze returns
  to the Lab as one Review Cycle. A weakened test or a loosened check is a risk flag, so the PR is Silver.
- Ten exchanges in one thread, or five Review Cycles, end the talk: the Delivery Manager raises an
  Escalation with both views and the code quoted.

## Technical Decisions

- The runner owns every GitHub write and every GitHub read (AD-14, AD-16). Agents hold no token, so a fact
  only GitHub knows must travel from the runner to the Agent.
- Grades are computed only from results keyed by SHA: CI check runs, App Validator results and the verdict
  (AD-16). The runner never executes product code.
- The CI contract is a set of check-run names on the PR head SHA: `factory-quality` is the gate,
  `factory-quality/<check>` is one check, `quality-weakened` is the risk carrier and posts `neutral` (5.1).
- Run states and their one writer are fixed by the canon table. `validating → reviewing` belongs to the
  Review Lead; `reviewing → grading` and `reviewing → claimed` belong to the runner and the DM.
- The Quality Contract file, the CI workflow and every Profile are Protected: only the User loosens a
  threshold or changes a model.
- `shared/domain/` holds pure decisions and imports the standard library only.

## Cross-Story Dependencies

- 5.2 needs 5.1's check-run names and a green CI at the SHA; 5.3 needs 5.2's packet and verdict path; 5.4
  needs 5.3's inline comments and thread ids.
- 5.6 reads the same SHA-keyed results that 5.2's gate reads, plus `risk_flags`, and owns the
  `quality-weakened` risk flag.
- 5.7, 5.8 and 5.10 extend the Plan-PR merge branch that Story 3.5 built; 5.9 reuses the holdout results a
  `staging` validation writes.
- The App Validator's holdout results (4.7) are the only App Validator evidence a record holds.
