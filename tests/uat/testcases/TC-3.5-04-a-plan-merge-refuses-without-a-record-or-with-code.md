# TC-3.5-04: A Plan PR that is not approved, or not a plan, merges nothing

Proves Story 3.5 acceptance criteria 3 and 4 on the refusal side: without a Decision Record the runner
writes `request.refused` `CF401`; with a code path on the branch it writes `CF412` and names the path;
with `staging` moved since the branch point it writes `CF402`. Nothing merges in any case, and the PR
stays open for the PO.

**Status**: PASS, one assertion NOT RUN (run `2026-11-02-09`)

**Host / environment**: the TC-3.5-01 harness, with the stand-in's `pr view` answering the PR state.
Start a fresh scratch home for this case: TC-3.5-02 and TC-3.5-03 merge the seeded PR and close the
dashboard, so their home cannot satisfy the preconditions below.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] No `decision.recorded` names PR 51 at the current head (verify: `grep -c '"pr":51' "$FACTORY_HOME/gate/state/.factory/decisions.jsonl"` prints `0`, or the seeded one names another SHA)  
- [ ] The stand-in's `pr view` answers PR 51 as open, from `plan/epic-3`, into `staging`  
- [ ] The stand-in records `pr merge` and the check-run call, and the case proves neither happened  

---

### TC-3.5-04: no Decision Record refuses `CF401`

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-16 "Plan PR merge" steps 2 and 7; `01-project-structure/error-codes.md`
`CF401`; FR-18; `epics.md` Story 3.5

**Given** an open Plan PR 51 with no Decision Record at its head  
**When** the DM asks for the merge  
```bash
. "$RUN_DIR/env.sh"
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat35/pull/51", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3504-no-record.json"
{"request_id": "delivery-manager:request:merge:51:norecord", "action": "merge", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3504-no-record.json"
grep '"request.refused"' "$FACTORY_HOME/gate/state/.factory/requests.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-3504-refused.jsonl"
cat "$RUN_DIR/evidence/tc-3504-refused.jsonl"
grep -c '"pr", "merge"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-3504-merges.txt"
cat "$RUN_DIR/evidence/tc-3504-merges.txt"
```  
**Then** the answer is `ok` with `state: accepted` and `code: CF401`  
**And** the refused record names `CF401` and says no Decision Record approves that PR at that SHA  
**And** no `pr merge` call reached the stand-in  
**And** the PR is still open, and `plan/epic-3` did not move  

### TC-3.5-04 (second part): a code path refuses `CF412` and names it

**Priority**: Critical

**Given** a branch that also changes `src/auth/login.py`, and a Decision Record at that head  
**When** the DM asks for the merge  
```bash
. "$RUN_DIR/env.sh"
git -C "$FACTORY_HOME/work/po" checkout -q -b plan/epic-3-code
mkdir -p "$FACTORY_HOME/work/po/src/auth"
printf 'x = 1\n' > "$FACTORY_HOME/work/po/src/auth/login.py"
git -C "$FACTORY_HOME/work/po" add src/auth/login.py
git -C "$FACTORY_HOME/work/po" -c user.name=Test -c user.email=test@example.com commit -q -m "code"
git -C "$FACTORY_HOME/work/po" push -q origin plan/epic-3-code
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 52, "url": "https://github.com/acme/uat35/pull/52", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3-code", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > /dev/null
{"request_id": "po:decision:plan-52", "subject": "split", "approves": true, "question": "Approve?", "user_words": "yes", "where": "https://github.com/acme/uat35/pull/52", "pr": 52, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3504-code-path.json"
{"request_id": "delivery-manager:request:merge:52:code", "action": "merge", "pr": 52, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3504-code-path.json"
grep '"request.refused"' "$FACTORY_HOME/gate/state/.factory/requests.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-3504-code-refused.jsonl"
cat "$RUN_DIR/evidence/tc-3504-code-refused.jsonl"
```  
**Then** the answer is `ok` with `code: CF412`  
**And** the refused record names `CF412` and `src/auth/login.py`  
**And** no `pr merge` call reached the stand-in, and PR 52 is still open  

### TC-3.5-04 (third part): a moved `staging` refuses `CF402` and sends the PR back

**Priority**: High

**Given** the approved Plan PR 51 and a `staging` that moved since its branch point  
**When** the DM asks for the merge  
```bash
. "$RUN_DIR/env.sh"
git -C "$FACTORY_HOME/work/po" checkout -q plan/epic-3
HEAD=$(git -C "$FACTORY_HOME/work/po" rev-parse HEAD)
python3 - "$UAT_GH_STATE" "$HEAD" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat35/pull/51", "headRefOid": sys.argv[2],
               "headRefName": "plan/epic-3", "baseRefName": "staging", "state": "OPEN", "mergedAt": None}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia decision record <<JSON > /dev/null
{"request_id": "po:decision:plan-51-moved", "subject": "split", "approves": true, "question": "Approve?", "user_words": "yes", "where": "https://github.com/acme/uat35/pull/51", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
git -C "$FACTORY_HOME/gate" fetch -q origin
git -C "$FACTORY_HOME/gate" checkout -q --detach origin/staging
printf '\n## Epic 9: later\n' >> "$FACTORY_HOME/gate/.ai-aftifacts/planning-artifacts/epics.md"
git -C "$FACTORY_HOME/gate" -c user.name=Test -c user.email=test@example.com commit -q -am "another plan merged"
git -C "$FACTORY_HOME/gate" push -q origin HEAD:staging
python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper" >/dev/null
celestia request <<JSON > "$RUN_DIR/evidence/tc-3504-stale.json"
{"request_id": "delivery-manager:request:merge:51:stale", "action": "merge", "pr": 51, "sha": "$HEAD", "work_unit": "epic-3"}
JSON
cat "$RUN_DIR/evidence/tc-3504-stale.json"
grep '"request.refused"' "$FACTORY_HOME/gate/state/.factory/requests.jsonl" | tail -1 \
  > "$RUN_DIR/evidence/tc-3504-stale-refused.jsonl"
cat "$RUN_DIR/evidence/tc-3504-stale-refused.jsonl"
```  
**Then** the answer is `ok` with `code: CF402`  
**And** the refused record names `CF402`, the branch point and the next step: rebase, record the answer again at the new head, ask again  
**And** no `pr merge` call reached the stand-in  
**And** the PO can rebase and record a new answer, because the approval covers the SHA the User read  

**Cleanup**:
```bash
git -C "$FACTORY_HOME/gate" checkout -q --detach origin/staging
git -C "$FACTORY_HOME/gate" reset -q --hard origin/staging
git -C "$FACTORY_HOME/gate" push -q origin HEAD:staging --force
git -C "$FACTORY_HOME/work/po" checkout -q plan/epic-3
```

## Observed

Run `2026-11-02-09` on a fresh scratch home: this case's preconditions cannot hold after TC-3.5-02 and
03 have merged. `CF401` named PR 51 and the SHA; `CF412` named `src/auth/login.py`; `CF402` named the
branch point `fddf7f3` and the next step; zero `pr merge` calls, zero `check-runs`, PR 51 still open,
branch unmoved. "The PO can rebase and record a new answer" was not driven. Evidence in
`tests/uat/run/2026-11-02-09/evidence/tc-3504-*`.
