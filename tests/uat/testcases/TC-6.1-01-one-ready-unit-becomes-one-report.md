# TC-6.1-01: A ready work unit becomes one Release report

Proves Story 6.1 acceptance criterion 1 (`epics.md:1695-1697`, FR-13, D25): when every Story of a work
unit is merged to `staging`, the `delivery` loop's `release` entry puts one `notice` item in the DM's
inbox, wakes the DM once, and the DM opens one issue assigned to the User with label `factory:release`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`. `staging` holds a
plan whose one unit `epic-6` has two Stories, each spec marked `status: 'done'`; the stand-in `gh` holds
the issue the DM opens and logs every call, including `--assignee`.

**Harness gate**: Control YES — the case drives the real runner's `release` loop entry, the real
`celestia issue open` CLI and a scratch `git` origin on the VM; no desktop click is needed. Observation
YES — it reads the DM's `inbox.jsonl`, the doorbell file and the stand-in `gh` state and call log, never
the product's own report. Verdict: runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.1-01: one notice, one wake, one issue with the label and the User

**Priority**: Critical
**Design Ref**: `modules/delivery/usecases/announce_release_usecase.py` `execute_loop` and `_announce`;
`shared/domain/rules/release_report.py` `ready_units`; `03-ingress-api/rpc/agent.issue.open.md` "Release
report"; `04-egress-api/github.md` "Open issue"; D25; FR-13

**Given** a harness home and a `staging` plan whose unit `epic-6` holds two Stories whose specs read `done`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6101-harness.txt" 2>&1
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
PLAN=".ai-aftifacts/implementation-artifacts/factory-plan.yaml"
SCRATCH=/tmp/cfuat-37/scratch-6101
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
cat > "$SCRATCH/$PLAN" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The login and sign-up Stories share one design.
stories:
  - id: 6-1
    unit: epic-6
    title: The login form
    kind: feature
    depends_on: []
    touches:
      - src/auth/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-13
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  - id: 6-2
    unit: epic-6
    title: The sign-up flow
    kind: feature
    depends_on:
      - 6-1
    touches:
      - src/auth/**
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/intent/intent.md
        anchor: FR-13
        sha256: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
YAML
printf -- "---\nstatus: 'done'\n---\n" > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-6-1-login.md"
printf -- "---\nstatus: 'done'\n---\n" > "$SCRATCH/.ai-aftifacts/implementation-artifacts/spec-6-2-signup.md"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" -c user.name=UAT -c user.email=uat@example.com commit -q -m "6-1: one ready unit"
git -C "$SCRATCH" push -q origin staging
git --git-dir "$UAT_ORIGIN" rev-parse --short=7 staging > "$RUN_DIR/evidence/tc-6101-short.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6101-session.txt" 2>&1
```  
**Then** the runner deployed (verify: `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-6101-harness.txt"` prints `1`)  
**And** `staging` holds both Stories and both specs read `done` (verify: `git --git-dir "$UAT_ORIGIN" show staging:$PLAN | grep -c 'id: 6-'` prints `2`; `git --git-dir "$UAT_ORIGIN" show staging:.ai-aftifacts/implementation-artifacts/spec-6-1-login.md | grep -c "status: 'done'"` prints `1`)  

**When** one `delivery.release` loop reads the fetched `staging` plan  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
for _ in $(seq 1 25); do
  test -s "$FACTORY/agents/delivery-manager/inbox.jsonl" && break
  sleep 5
done
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" "$RUN_DIR/evidence/tc-6101-inbox.jsonl"
cp "$FACTORY_HOME/registry/doorbell/delivery-manager.bell" "$RUN_DIR/evidence/tc-6101-bell.txt" 2>/dev/null
python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-6101-notice.txt" 2>&1 <<'PY'
import json, sys
from pathlib import Path
evidence = Path(sys.argv[1])
items = [json.loads(line) for line in (evidence / "tc-6101-inbox.jsonl").read_text(encoding="utf-8").splitlines()]
notices = [item for item in items if item.get("item") == "notice"]
bell = (evidence / "tc-6101-bell.txt")
bells = [line for line in bell.read_text(encoding="utf-8").splitlines() if line.strip()] if bell.exists() else []
print("notices", len(notices))
print("id", notices[0]["request_id"] if notices else "none")
print("ref", notices[0]["ref"] if notices else "none")
print("summary", notices[0]["summary"] if notices else "none")
print("bells", len(bells))
PY
cat "$RUN_DIR/evidence/tc-6101-notice.txt"
```  
**Then** exactly one `notice` item is in the DM's inbox (verify: `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1`)  
**And** its request id names the unit and its Story count (verify: `grep -c '^id runner:release:epic-6:2$' "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1`)  
**And** its `ref` names the unit path (verify: `grep -c '^ref .ai-aftifacts/planning-artifacts/epics.md$' "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1`)  
**And** its summary names `epic-6` and the tip's short SHA (verify: `grep -c '^summary .*epic-6' "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1` and `grep -c "^summary .*at $(cat "$RUN_DIR/evidence/tc-6101-short.txt")" "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1`)  
**And** the DM was woken once (verify: `grep -c '^bells 1$' "$RUN_DIR/evidence/tc-6101-notice.txt"` prints `1`)  

**When** the DM opens the Release report the notice asks for  
```bash
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
SHORT=$(cat "$RUN_DIR/evidence/tc-6101-short.txt")
python3 - "$RUN_DIR/evidence/tc-6101-open.json" "$SHORT" <<'PY'
import json, pathlib, sys
payload = {
    "request_id": f"delivery-manager:release:epic-6:{sys.argv[2]}",
    "title": "The login and sign-up flow are ready to try",
    "body": (
        f"Login and sign-up now work on staging at `{sys.argv[2]}`.\n\n"
        "## What was built\n\nA login form and a sign-up flow.\n\n"
        "## How to try it on staging\n\nRun `npm run dev` on `staging` and open `/login`.\n\n"
        "## What to check\n\n- A wrong password shows an error.\n"
    ),
    "labels": ["factory:release"],
    "assign_user": True,
}
pathlib.Path(sys.argv[1]).write_text(json.dumps(payload), encoding="utf-8")
PY
celestia issue open < "$RUN_DIR/evidence/tc-6101-open.json" > "$RUN_DIR/evidence/tc-6101-issue.json" 2>&1
python3 - "$UAT_GH_STATE" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-6101-issue-facts.txt" 2>&1 <<'PY'
import json, sys
state = json.loads(open(sys.argv[1], encoding="utf-8").read())
calls = [json.loads(line) for line in open(sys.argv[2], encoding="utf-8").read().splitlines()]
creates = [call for call in calls if call["argv"][:2] == ["issue", "create"]]
print("issues", len(state["issues"]))
print("labels", ",".join(state["issues"][0]["labels"]) if state["issues"] else "none")
print("assignee", state["issues"][0].get("assignee") if state["issues"] else "none")
print("creates", len(creates))
PY
cat "$RUN_DIR/evidence/tc-6101-issue.json" "$RUN_DIR/evidence/tc-6101-issue-facts.txt"
```  
**Then** the call answers ok with one issue number (verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["status"], d["data"]["issue"])' "$RUN_DIR/evidence/tc-6101-issue.json"` prints `ok 60`)  
**And** exactly one issue was opened (verify: `grep -c '^issues 1$' "$RUN_DIR/evidence/tc-6101-issue-facts.txt"` prints `1` and `grep -c '^creates 1$' "$RUN_DIR/evidence/tc-6101-issue-facts.txt"` prints `1`)  
**And** it carries the label `factory:release` (verify: `grep -c '^labels factory:release$' "$RUN_DIR/evidence/tc-6101-issue-facts.txt"` prints `1`)  
**And** it is assigned to the User (verify: `grep -c '^assignee octocat$' "$RUN_DIR/evidence/tc-6101-issue-facts.txt"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6101
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
