# UAT run 2026-11-06-01 — Story 5.10

VM `factory-lab`, guest `/Users/admin/celestia-factory`, harness `tests/uat/harness/story-3-7`, per-case
`RUN_DIR=/Users/admin/uat-5106/<case>`. Each case ran once, in one `bash -s` invocation, with its blocks
verbatim. Observation is the files only. Harness stopped and `/tmp/cfuat-37` removed after each case.

## Result

| Case | Result | Checks and observed values | Evidence |
| --- | --- | --- | --- |
| TC-5.10-01 | PASS | 9/9. Branch diff = plan path only; branch `approved_by` = 1; restart `socket_exit=0` ×1; answer `ok` + `outcome` match; merge head = request SHA (`0`); `factory/graded … epic-5 reviewed`; `decisions False`; merged `approved_by` = 1; inbox `request-outcome` = 1 | `evidence/tc-5101/` |
| TC-5.10-02 | FAIL | 8/9. `approved_by` on head = 1; restart ×1; refusal asserted `CF401 True` → observed `CF000 False`; merges = 0; restart2 ×1; merge `ok True`; merged `approved_by` = 2 naming `…030`; commits past head = 1 | `evidence/tc-5102/` |
| TC-5.10-03 | FAIL | 6/7. Run log ends `building`; diff = spec path; restart ×1; refusal asserted `CF401 True True True` → observed `CF000 False False False`; merges = 0; no `grades.jsonl`; branch `approved_by` = 1 | `evidence/tc-5103/` |
| TC-5.10-04 | PASS | 6/6. Run log ends `parked`; restart ×1; answer `ok` + outcome match; merge head = request SHA (`0`); `factory/graded … spec-billing reviewed`; `staging` holds the spec file | `evidence/tc-5104/` |

## Failures

TC-5.10-02, check 3 — `**Then** the answer is CF401`:
- expected: `CF401 True`
- observed: `CF000 False`
- CLI returned `{"status":"ok","code":"CF000","message":"Done","data":{"state":"accepted","code":"CF401"}}` (`tc-5102-refused.json`).
- The same refusal exists at the field the design names: `requests.jsonl` holds `request.refused`
  `code: CF401`, message `no Decision Record approves PR 51 at 8c9d466 for epic-6 …`, and merges = 0.

TC-5.10-03, check 4 — `**Then** the answer is CF401 and names Bronze, the Story and the spec path`:
- expected: `CF401 True True True`
- observed: `CF000 False False False`
- CLI returned `{"status":"ok","code":"CF000","data":{"state":"accepted","code":"CF401"}}` (`tc-5103-refused.json`).
- `request.refused` in `requests.jsonl`: `CF401`, `PR 51 changes .ai-aftifacts/specs/spec-billing/stories/3-export.md, the spec of Story billing.3, which is running; the Plan PR is Bronze until the Delivery Manager parks that Story`. Bronze, the Story and the path are all present.

Both verify expressions read the response envelope (`d["code"]`, `d["message"]`). `agent.request.md:46`
and its "Merge" example say a merge request answers `ok` with `state: accepted` inside `data`; a refusal
carries `data.code` and a `request.refused` record. So the case expectation is stale, not the product:
read at `data`, both checks pass. TC-5.8-04 already reads `["data"]["code"]`. No product defect is proven
by these two failures; the cases need the verify expression corrected by their owner.

## Verified against files

- `requests.jsonl`: submitted and done/refused per case, one request each, no retry.
- Stand-in `gh` log (`gh-calls.jsonl`): one `pr merge` in 01 and 04 at the request SHA; zero in 02 first
  half and 03; `factory/graded` check-run posted once in 01 and 04.
- `origin`: `staging` = request SHA in 01 and 04; in 02 `staging` is one commit past the request SHA,
  the gate's `approved_by:` commit; in 03 `plan/billing-spec` untouched.
- DM inbox: one `request-outcome` in 01.
- `decisions.jsonl`: absent in 01; present in 02 with the `…030` record the merge names.

Not run: nothing from these four cases. VM left running for the leader; harness and scratch home are down.
