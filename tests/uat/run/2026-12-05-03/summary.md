# Run 2026-12-05-03 — TC-9.11-01 scenario 4 only (after Story 9.12)

Host `factory-lab`, real court, real Claude Code 2.1.308, real GitHub App. Guest time 2026-12-04 UTC.
This run reruns only scenario 4 after the Story 9.12 merge. No product code, design file, case file or
harness file was edited.

**Verdict: NOT OBSERVED (BLOCKED).** No Story PR reached a Silver grade, so no Silver Escalation
opened. The 9.12 coverage fix works; a real `factory-quality/duplication` failure keeps the PR
Bronze, and the court's re-dispatch of the Story after the send-back launched no Dev session.

## Deploy

- Product `origin/main` `cf498c7cc3674ba681c4fed85621fc336a9d954e`, `.factory-runtime` tree
  `ad64a7f6a32feb366eb0aa1b8973668936fa5cbd`, `VERSION` `0.1.0` (`evidence/sc4-deploy.txt`).
- 9.12 markers in the deployed tree: `quality_contract.py` holds "stdout only" (1) and
  "CF304 and the DM item carry them" (1); 0 tracked `.pyc`.
- `always_review = ["**"]` for the run (restored to `[]` after the run by `02bdace`).
- The runner and the shim ran the `ad64a7f` tree (`evidence/sc4-runtime.json`).

## Setup for the Story

- Court state reset; the remote `factory/state` branch was deleted too, because the first reset
  restored the previous Lab and its expired Validator (`lab-1-validator: no session to wake`).
- Staging tip `8e73e01be44db6407bc04b58bfa0454a86643f25`: the parked `todo-cli.setup-gitignore`
  spec is marked `done` (one line) so the court dispatches the gradeable feature Story `todo-cli.1`.
- Court started 20:22; new Lab `lab-1` (Inazuma, Dev Thoma, Validator Kujou Sara) at 20:35.

## What happened

| Time | Fact |
| --- | --- |
| 20:35 | `todo-cli.1` claimed; Dev built to `in-review` at `6a282df2b486`, PR #57 open against `staging` (`evidence/sc4-pr57.json`) |
| 20:42 | Validator: "every check passed" for its checks |
| 20:46 | The runner's check-runs at `6a282df`: `coverage-changed-lines` **success**, `factory-quality/duplication` **failure**, gate `factory-quality` failure, `quality` failure (`evidence/sc4-pr57-check-runs.json`) |
| 20:46:32 | DM item "Review blocked at 6a282df": detail names `factory-quality/duplication` and carries the tool's head and tail (`evidence/sc4-dm-review-blocked.json`) |
| 20:46:45 | DM sent the Story back; `run set claimed` (lab_loop 1). No Dev session launched. The DM messaged the Operations Director, the reconcile loop retried, one runner restart at 20:57 did not launch one. |
| after | No Review Lead verdict, no `grade.pr` record, no `escalations.jsonl` entry, no Silver issue |

The check output that keeps the grade Bronze:

```text
factory-quality/duplication  failure  title "5.32121 > base 5.30224"
  ^[[32mJSON report saved to report/jscpd-report.json^[[39m
  ^[[90mtime: 747.615ms^[[39m
  5.321209512536318
  npm warn exec The following package was not found and will be installed: jscpd@5.4.3
factory-quality/coverage-changed-lines  success
```

## Judgment

- Story 9.12 behaves as intended: the coverage check is green at the PR head, and the DM item keeps
  the check's name and both ends of its output.
- Scenario 4 cannot be judged live in this court. The Given (a Silver PR) never occurred: the
  duplication rule `no-new` failed by 0.019 points on a real duplicate in the new code, which is a
  Bronze cause. The court could not run the fix loop because its re-dispatch after the send-back
  launched no Dev session (a product defect outside 9.11).
- The Silver Escalation text remains proven only by the Story's unit tests.

## Cleanup

- `celestia stop`: "Stopped. No Agent runs." PR #57 closed with its branch; issue #56 and #46 stay
  open for the next run's reset.
- `always_review` restored to `[]` on `main` (`02bdace`); the `ad64a7f` deploy and the `8e73e01`
  staging setup stay for the next run.
- Run folder copied to the host; `tart-box stop`; `tart-box status` says `factory-lab is off`.
