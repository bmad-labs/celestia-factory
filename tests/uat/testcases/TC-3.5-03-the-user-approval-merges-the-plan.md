# TC-3.5-03: The Decision Record lets the runner merge the plan

Proves Story 3.5 acceptance criterion 3: the Delivery Manager asks for the merge, the runner answers
`accepted`, writes `request.submitted`, checks the Decision Record at the head SHA and that every path is
a Ticket Tree file, adds one `approved_by:` commit, posts `factory/graded` on the new head, squash-merges,
writes `request.done` with `merge:<pr>:<sha>`, and sets `approved_by` on the work unit.

**Status**: PASS (run `2026-11-02-09`)

**Host / environment**: the TC-3.5-01 harness. The stand-in `gh` answers `pr view` with the PR state
(`state`, `headRefOid`, `headRefName`, `baseRefName`, `mergedAt`), records `pr merge` and the
`api repos/<repo>/check-runs` call, and the local bare `origin.git` receives the runner's push.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] A `decision.recorded` with `subject: split`, PR 51, the plan head SHA and `work_unit: epic-3` is in the state worktree (verify: `grep -c '"subject":"split"' "$FACTORY_HOME/gate/state/.factory/decisions.jsonl"` prints `1`)  
- [ ] The stand-in's `pr view` answers the same head SHA  
- [ ] `$FACTORY_HOME/gate/approve` does not exist yet (verify: `test ! -e "$FACTORY_HOME/gate/approve" && echo fresh` prints `fresh`)  

---

### TC-3.5-03: one approval commit, one check run, one squash merge

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-16 "Plan PR merge"; `01-project-structure/modules.md` `merge`
row; `01-project-structure/error-codes.md` `CF401`, `CF412`; `06-data-modeling/factory-plan.schema.json`
`approved_by`; FR-5, FR-18; `epics.md` Story 3.5

**Given** the approved Plan PR 51 and a shell registered as `delivery-manager`  
**When** it runs `celestia request` with `action: merge`  
```bash
. "$RUN_DIR/env.sh"
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat35/pull/51", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
print("stand-in PR 51 at", sys.argv[2])
PY
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3503-merge.json"
{"request_id": "delivery-manager:request:merge:51:$HEAD", "action": "merge", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3503-merge.json"
grep -E '"request.done"|"request.submitted"|"request.refused"' \
  "$FACTORY_HOME/gate/state/.factory/requests.jsonl" > "$RUN_DIR/evidence/tc-3503-requests.jsonl"
cat "$RUN_DIR/evidence/tc-3503-requests.jsonl"
grep '"pr", "merge"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-3503-merge-call.jsonl"
grep 'check-runs' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-3503-check-call.jsonl"
git -C "$FACTORY_HOME/gate" show --format= --unified=0 origin/plan/epic-3 \
  > "$RUN_DIR/evidence/tc-3503-commit.diff"
cat "$RUN_DIR/evidence/tc-3503-commit.diff"
git -C "$FACTORY_HOME/gate" show origin/plan/epic-3:.ai-aftifacts/implementation-artifacts/factory-plan.yaml \
  > "$RUN_DIR/evidence/tc-3503-plan-after.yaml"
```  
**Then** the answer is `ok` with `state: accepted`, the `request_record_id` and an `outcome`  
**And** `requests.jsonl` holds one `request.submitted` and one `request.done`, the done record naming the submitted id and the outside key `merge:51:<approved sha>`  
**And** the `pr merge` call is `pr merge 51 --squash --match-head-commit <new head>`  
**And** the check-run call posts `factory/graded` on the new head with `conclusion: success` and the outside key  
**And** the commit on `plan/epic-3` adds one line, `approved_by: <decision id>`, to `epic-3` and changes nothing else  
**And** `factory-plan.yaml` on the branch parses and carries `approved_by` on `epic-3`  
**And** the Delivery Manager gets one `request-outcome` item and is woken  

### TC-3.5-03 (second part): the same request id answers the same outcome

**Priority**: High

**Given** the merge that already ran  
**When** the DM sends the same request again  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
BEFORE=$(grep -c '"pr", "merge"' "$UAT_GH_LOG")
celestia request <<JSON > "$RUN_DIR/evidence/tc-3503-merge-again.json"
{"request_id": "delivery-manager:request:merge:51:$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)", "action": "merge", "pr": 51, "sha": "$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3503-merge-again.json"
AFTER=$(grep -c '"pr", "merge"' "$UAT_GH_LOG")
echo "merge-calls: $BEFORE -> $AFTER" > "$RUN_DIR/evidence/tc-3503-merge-count.txt"
cat "$RUN_DIR/evidence/tc-3503-merge-count.txt"
```  
**Then** the answer carries the same `request_record_id` and the same `outcome`  
**And** the `pr merge` count did not grow  
**And** `requests.jsonl` still holds one `request.done`  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME/gate/approve"
```

## Observed

Run `2026-11-02-09`, `factory-lab`, VM stopped after the run. `accepted` with `request_record_id` and
an outcome; one `request.submitted` and one `request.done` with `outside_key merge:51:e513fe1c…`;
`pr merge 51 --squash --match-head-commit b148f0d4…`; `factory/graded` success on that SHA; the commit
added only `+    approved_by: 01a19bfe-…`; the plan parsed; the DM got one `request-outcome` item and a
wake; the retry answered the same outcome with the merge count unchanged. Two commands in this case
needed the observed form: the clone has no local `plan/epic-3` (read `origin/plan/epic-3`), and the log
line is `"repos/acme/uat35/check-runs"`. Evidence in
`tests/uat/run/2026-11-02-09/evidence/tc-3503-*`.
