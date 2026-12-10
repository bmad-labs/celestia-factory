# Story 9.18 round 1: leader triage

Base `5487a776`. Reports: `review-blind-hunter-r1-s9-18.md`, `review-edge-cases-r1-s9-18.md`,
`review-verification-gap-r1-s9-18.md`, `report-verify-9-18.md`.

| # | Source | Finding | Fix |
| --- | --- | --- | --- |
| R1-18-1 | BH F1 high, VG | The scratchpad root uses `TMPDIR`; Claude 2.1.308 uses `CLAUDE_CODE_TMPDIR` or `/tmp`, so with `TMPDIR` set the session's own scratchpad is refused (`CF210`). | Root = `CLAUDE_CODE_TMPDIR` or `/tmp`; resolve both root and candidate; test with `TMPDIR` set and with `CLAUDE_CODE_TMPDIR`. |
| R1-18-2 | BH F6 high, EC M4 | `_ticket_tree_file` matches base names at any depth, so `deploy/factory-plan.yaml` or `src/RETROSPECTIVE.md` bypasses the stale-base guard. | Match the exact repo-relative paths (root `factory-plan.yaml`, the retro paths, the Story specs), not base names. Test the nested lookalikes. |
| R1-18-3 | EC M1, BH F4 | `**/report/**` hides duplicates in a product `src/report/`; `venv/`, `node_modules/`, `vendor/` rely on `.gitignore`. | Ignore only the root `report/` (the jscpd output) and the exact AC folders; a nested `src/report/` must count. Add the missing tool folders. Test the nested pair. |
| R1-18-4 | BH F2 | The scratchpad slug differs from Claude's (it replaces every non-alphanumeric and truncates >200). | Match the observed slug rule; test a long/odd cwd. |
| R1-18-5 | BH F3 | A symlink inside the scratchpad bypasses the outside-worktree guard. | Resolve the path before the check; test the symlink. |
| R1-18-6 | BH F7 | AC 7 wording: "Holdout Scenarios" and "without it". | Fix the texts; test. |
| R1-18-7 | EC M3 | A quick-flow unit's `stories.yaml`/`SPEC.md` still stale a graded Story PR (R17). | Add the quick unit's plan file and SPEC to the Ticket Tree set. Test. |
| R1-18-8 | VG mediums | The project-flow spec branch, the `done` + no-live `blocked` half, the scratchpad wrong-uid path, the design `attribution`, the `RETROSPECTIVE.md` arm are unpinned. | Add the five tests. |
| R1-18-9 | BH lows | cwd-slug, empty report, plan-entry text, design/contract drift, AC 6 subagent proof. | Fix the cheap ones. |

After: four gates; mutants for R1-18-1, R1-18-2, R1-18-3, R1-18-4; commit; verifier re-run; then the journey.
