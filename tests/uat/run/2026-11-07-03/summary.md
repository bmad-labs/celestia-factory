# UAT run 2026-11-07-03 — Story 6.3 (retrospective at the end of each work unit)

Branch `feat/6-3-retrospective`, uncommitted. VM `factory-lab` (macOS 15.7.7), headless boot
(`tart-box start`); no desktop step, so `cua-vm` was not enabled. Guest paths are
`/Users/admin/celestia-factory/...`; every `$RUN_DIR` below is a folder of this run.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-6.3-01 | PASS | 12/12 verify lines match. One DM `notice`, key `runner:retro:epic-6:6-2:parked`, `ref` = `epic-5-retro-2026-11-06.md`, one bell wake; the mid-unit park wrote nothing. |
| TC-6.3-02 | BLOCKED | Case defect: the Given writes the plan into `gate/merge/.ai-aftifacts/implementation-artifacts/factory-plan.yaml` without creating that folder (`case02.log` line `No such file or directory`); no plan, so no notice. Diagnosis with the folder created matches every assertion. |
| TC-6.3-03 | BLOCKED | Case defect: the `retro/epic-6` seed omits `sprint-status.yaml`, which `retro_pr_only` requires in the head tree, so the Retro-only PR answered `CF412` naming it. Diagnosis with that third output added merges with the exact expected outcome. |
| TC-6.3-04 | BLOCKED | Install + resolve leg PASS (install lands `_bmad/custom/bmad-retrospective.toml` byte-identical, `workflow` = 1 Story-id fact with the subject shape). Conflict leg blocked by the same missing `sprint-status.yaml` (`CF412` before the branch-point check). Diagnosis with it added answers `CF402` with the re-run wording. |
| TC-6.3-05 | PASS | 10/10 verify lines match. Quick unit key `runner:retro:spec-reset:spec-reset.1:parked`, `-H .ai-aftifacts/specs/spec-reset`, previous unit `epic-5` reported as having no retrospective, `ref` = the unit path, one bell wake. |

Not patched: no case, product or spec file was edited.

## Evidence

Every folder is under `tests/uat/run/2026-11-07-03/`.

| Path | Holds |
| --- | --- |
| `tc-6301/evidence/` | `tc-6301-dm-inbox.jsonl`, `tc-6301-dm-bell.txt`, `tc-6301-facts.txt`, `tc-6301-mid-facts.txt` (`items 0`), both park answers, harness and restart output, `gh-calls.jsonl`, `runner.log` |
| `tc-6302/evidence/` | `tc-6302-merge.json` (merge ok), `tc-6302-facts.txt` (`items 0`), `tc-6302-replay.json`, `tc-6302-restart.txt` |
| `tc-6302-diag/evidence/` | `diag-plan-dir.txt` (`plan_dir_before=1`, 0 record files on `staging`), `diag-facts.txt` (one notice, exact key/summary/ref), `diag-replay.json` (already merged) |
| `tc-6303/evidence/` | `tc-6303-merge.json` (`CF412`), `tc-6303-facts.txt`, `tc-6303-bad.json` + `tc-6303-bad-facts.txt` (`CF412`, `src/fix.py`, merges 0) |
| `tc-6303-diag/evidence/` | `diag-a-refusal.txt` (CF412 names `sprint-status.yaml`), `diag-b-facts.txt` + `diag-b-answer.json` (merge ok, `factory/graded`, one merge), `diag-staging-records.txt` (0) |
| `tc-6304/evidence/` | `tc-6304-install.txt` (`install_exit=0`), `tc-6304-diff.txt` (`diff_exit=0`), `tc-6304-workflow.json`, `tc-6304-facts.txt` (`facts 1`, `story-id True`, `subject True`), `tc-6304-merge.json` (`CF412`), `tc-6304-conflict.txt` (`rerun False`, `merges 0`) |
| `tc-6304-diag/evidence/` | `diag-merge.json` (`CF402`), `diag-facts.txt` (`... re-run bmad-retrospective on the new staging ...`, merges 0) |
| `tc-6305/evidence/` | `tc-6305-dm-inbox.jsonl`, `tc-6305-dm-bell.txt`, `tc-6305-facts.txt`, `tc-6305-park.json` |
| `case0N.log` | every case block plus each verify command under `set -x`, with `verify_exit` |

`health.json` was not touched by any case; none asserts it. `grade.pr`/verdict records the cases seed:
`tc-6302` seeds `runs/5-7/grades.jsonl` (`gold`), `tc-6303`/`tc-6304` seed `reviews/51|52/<sha>.json`
(`approve`); the case folders hold the answers that read them back.

## Defects

1. `TC-6.3-02` — the Given's plan write has no `mkdir -p`. TC-6.3-01 and TC-6.3-05 both create that folder
   first; this case does not, and `start-harness.sh fresh` leaves `gate/merge/.ai-aftifacts/implementation-artifacts`
   absent (the harness `origin` seeds only `planning-artifacts`). Observed: `case02.log`, `cat: No such file or directory`.
2. `TC-6.3-03`, `TC-6.3-04` — the retro seeds omit `sprint-status.yaml`. `retro_pr_only`
   (`runtime/celestia/shared/domain/rules/retro_pr_only.py:36`) requires it in the head tree, and its unit
   tests treat it as one of the three outputs. Observed: `CF412` for a Retro-only PR, which the cases read as
   a product failure; with the file added the expected merge and `CF402` both appear (diagnosis folders).
3. Product, message text only: with no `sprint-status.yaml` on the branch, the refusal reads
   ``PR 61 changes .ai-aftifacts/implementation-artifacts/sprint-status.yaml`` although the PR does not touch
   that file. `diag-a-refusal.txt`. No case asserts this wording.

## Guest state

Restored: guest run folder removed, `/tmp/cfuat-37` absent, no `runner_app.py`, no `-L celestia` tmux
server. `tart-box stop` run; `tart-box status` reads `tart-box: factory-lab is off`, `tart list` `stopped`.
