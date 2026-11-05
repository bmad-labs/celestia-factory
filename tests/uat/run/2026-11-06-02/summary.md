# UAT run 2026-11-06-02 — TC-5.10-02 and TC-5.10-03

| Case | Verdict |
| --- | --- |
| TC-5.10-02 A Plan PR that adds a work unit still needs a Decision Record | PASS |
| TC-5.10-03 A Plan PR that changes a running Story's spec is Bronze | PASS |

**Environment**: VM `factory-lab`, guest tree `/Users/admin/celestia-factory`. Guest runtime is byte-identical
to the host working tree (956 `.py` files, `runtime/`), so the run tests the current code. Both case files in
the guest were the pre-correction copies; they were copied from the host before the run (the only difference
was the two `**Then**` verify lines). `PROJECT_ROOT=/Users/admin/celestia-factory`,
`RUN_DIR=/Users/admin/uat-5107/TC-5.10-0<n>`. Each case ran as one `bash` script holding its blocks in order.

## TC-5.10-02 — PASS

| Check | Expected | Observed |
| --- | --- | --- |
| head plan `approved_by:` count | 1 | 1 |
| restart `socket_exit=0` count | 1 | 1 |
| answer status/state/code | `ok accepted CF401` | `ok accepted CF401` |
| `request.refused` record | `True CF401 True` | `True CF401 True` |
| merges after refusal | 0 | 0 |
| restart2 `socket_exit=0` count | 1 | 1 |
| merge outcome | `ok True` | `ok True` |
| merged plan `approved_by:` count | 2 | 2 |
| merged plan names Decision Record | exit 0 | 0 |
| commits `PR_SHA..plan/epic-6` | 1 | 1 |

`requests.jsonl` refusal (`c612ba5`): "no Decision Record approves PR 51 at c612ba5 for epic-6 because it
**adds work unit epic-6**, which needs a Decision Record; the PO records the User's answer with subject
`split` or `new-epic`, this PR, this SHA and the unit". `gh-calls.jsonl` holds read calls, then one
`pr merge 51 --squash --match-head-commit fcb411c8…` after a `factory/graded` check-run titled
`epic-6 approved`. `refs/heads/staging` == `refs/heads/plan/epic-6` == `340abe0`; merged plan gives
`epic-6` `approved_by: 0199a6f0-0510-7000-8000-000000000030`.

## TC-5.10-03 — PASS

| Check | Expected | Observed |
| --- | --- | --- |
| run log last state | `building` | `building` |
| branch `diff --name-only` | `…/spec-billing/stories/3-export.md` | `.ai-aftifacts/specs/spec-billing/stories/3-export.md` |
| restart `socket_exit=0` count | 1 | 1 |
| answer status/state/code | `ok accepted CF401` | `ok accepted CF401` |
| `request.refused` record | `True CF401 True True True` | `True CF401 True True True` |
| merges | 0 | 0 |
| no `runs/billing.3/grades.jsonl` | 0 | 0 |
| branch plan `approved_by:` count | 1 | 1 |

`requests.jsonl` refusal: "PR 51 changes `.ai-aftifacts/specs/spec-billing/stories/3-export.md`, the spec of
Story **billing.3**, which is running; the Plan PR is **Bronze** until the Delivery Manager parks that Story,
then ask again". `gh-calls.jsonl` = 5 read calls, no `pr merge`. `staging` `fd0a47c` ≠ `plan/billing-spec`
`2bfe04b`.

## Evidence and notes

- `evidence/tc-5102/`, `evidence/tc-5103/`: harness/restart logs, `requests.jsonl`, `gh-calls.jsonl`,
  `refs.txt`, `staging-plan.yaml`, CLI answers, `decisions.jsonl` (02 only).
- The record files live in `/tmp/cfuat-37`, which the case Cleanup removes. A second pass of the same blocks —
  Cleanup replaced by an evidence copy — captured them (`preserve-02`, `preserve-03`). Both passes agreed on
  every check; the verdicts above come from the first pass.
- The DM inbox is a socket doorbell (AD-12), not a file; the DM-side observation is `requests.jsonl`.
- Run scripts: `tc-5102.sh`, `tc-5103.sh`, `*-preserve.sh`. VM stopped after the run.
