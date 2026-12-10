# Story 9.16 round 1: leader triage

Base `01d4dc64`. Reports: `review-blind-hunter-r1-s9-16.md`, `review-edge-cases-r1-s9-16.md`,
`review-verification-gap-r1-s9-16.md`, `report-verify-9-16.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| R1-16-1 | BH high | The `main → staging` sync writes a setup Story `done` + run `merged` for an **untouched** setup branch when `main` moves (`sync_staging_handler.py:317-319`, `base == tip`). | Require a real merge: the merged PR's head commits are in `main` and the PR state is merged; `base == tip` alone is not a merge. Test an untouched setup branch with a moved `main` writes nothing. |
| R1-16-2 | EC high, VG medium | On a re-dispatch launch failure the cleanup keeps a setup branch that has no `worktrees.json` record and drops the record, so the next dispatch refuses `CF610` forever. | On a launch failure remove the worktree this dispatch made; delete the branch when it is new **or** no `worktrees.json` record gives it to the Story; keep only a branch another Story records. Test the re-dispatch failure twice and the pre-existing recorded branch. |
| R1-16-3 | VG medium | R14's exact case (spec `done`, run `validating`) has no test. | Seed that pair and assert the parked setup run moves to `merged` on the sync. |
| R1-16-4 | EC medium | The setup-ready/notice summary is cut at 200 and drops a third open setup Story (R24's `setup-pr-template`). | Name the first two and "and N more", or shorten; test three open setup Stories and assert all are represented. |
| R1-16-5 | BH medium | The unit `SPEC.md` copy is skipped when the Story spec is not found once. | Copy the unit spec independently of the Story spec. Test a missing Story spec still copies the unit spec. |
| R1-16-6 | BH medium | An append fault fails the sync after the push. | Log and keep the sync result; the next sync retries; test. |
| R1-16-7 | BH/EC medium | The sync's `merged` write does not carry the cost reading/summary, the board move, or the retro ring; a setup-last plan rings the retro early. | The sync's move is a status write, not the full merge path; record the difference and keep the retro rule (the spec says do not change the retro). If the board/cost are expected on every `merged` move, add them in a later Story. Defer with a blocker. |
| R1-16-8 | Lows | Branch leak inside `_create`; CF101 text for an open setup PR; DM skill cites a command with no liveness field; parked-cap test cannot fail; `sha` fallback; `pr`/kept-worktree unasserted; docstrings. | Fix the cheap ones: the `_create` leak, the CF101 text, the DM skill line, the parked-cap test assert, the `pr`/worktree asserts, the two docstrings. The `sha` fallback: keep and pin. |
| R1-16-9 | VG medium | The cleanup test asserts non-removal of a worktree this dispatch created when the branch pre-existed. | Fold into R1-16-2: a created worktree is removed; a pre-existing recorded branch keeps its work. |

Accepted: R1-16-7's retro/board/cost difference is a design-scope note, not this Story's AC.

After: four gates; mutants for R1-16-1, R1-16-2, R1-16-4; commit; verifier re-run; a new three-lens round.
