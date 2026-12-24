# TC-5.5-02: The rescue Escalation reaches the User

Proves Story 5.5 acceptance criteria 2 and 3 and the spec's `RESCUE_OPEN` row (`epics.md:1561-1565`,
`designs/README.md:186`, FR-11, FR-16, FR-17, FR-20): with five Review Cycles spent and no approval, the
Delivery Manager opens one `rescue` Escalation that says in plain words what was tried and where the Review
Lead and the Lab disagree, quotes the code inline, carries at least two options, one recommendation, the
default "the Story waits; other Stories go on" and `default_safe: false`. The runner writes one comment on the PR,
assigns the PR to the User, opens no issue, and writes one `escalation.opened` with `story_id`, `pr`, and
`issue` equal to `pr`.

**Status**: PASS 2026-12-24 (VM, run `tests/uat/run/2026-12-24-01/`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`, and a scratch home `/tmp/cfuat-37/home` served by the real
`runner_app.py`. `$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py`, and `factory.toml` names
`user_github_login = "octocat"`. No real GitHub, keychain, product repo or Claude Code turn is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] `uv`, `git` and `tmux` are on `PATH` (verify: `uv --version`, `git --version` and `tmux -V` each print a version line)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-5.5-02: one rescue comment on the PR and one `escalation.opened`

**Priority**: Critical
**Design Ref**: `02-factory-records/escalation.opened.md` "Rescue after 5 cycles";
`03-ingress-api/rpc/agent.escalation.open.md` "Rescue"; `shared/domain/rules/escalation.py` `EscalationAsk`
and `may_escalate`; `modules/help/usecases/open_escalation_usecase.py`; AD-11; FR-11, FR-17, FR-20

**Given** a harness home, the Story `5-5` in the plan with 5 cycles spent, and a shell registered as the Delivery Manager  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-5502-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5502-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SPECS="$FACTORY_HOME/gate/merge/.ai-aftifacts/implementation-artifacts"
mkdir -p "$SPECS"
cat > "$SPECS/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-5
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The review loop and the rescue share one design.
    approved_by: 0199a6f0-0550-7000-8000-000000000550
stories:
  - id: 5-5
    unit: epic-5
    title: Rescue after five Review Cycles
    kind: feature
    depends_on: []
    touches: ["src/review/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-5-5
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
PR_SHA=3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345
STAGING_SHA=$(git --git-dir "$UAT_ORIGIN" rev-parse staging)
python3 - "$FACTORY" "$STAGING_SHA" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, staging, pr_sha = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
state = factory / "runs/5-5/state.jsonl"
state.parent.mkdir(parents=True, exist_ok=True)
rows = [
    (None, "claimed", "delivery-manager", {"lab_id": "lab-1", "sha": staging}),
    ("claimed", "building", "lab-1-dev", {}),
    ("building", "validating", "lab-1-validator", {"lab_id": "lab-1", "sha": pr_sha}),
    ("validating", "reviewing", "review-lead", {"lab_id": "lab-1", "sha": pr_sha}),
]
lines = []
for index, (before, after, agent, extra) in enumerate(rows):
    row = {
        "id": f"0199a6f0-0552-7000-8000-0000000005{index:02d}",
        "time": f"2026-11-04T09:0{index}:00Z",
        "agent": agent,
        "kind": "run.state-changed",
        "request_id": f"seed:5-5:{after}",
        "story_id": "5-5",
        "from": before,
        "to": after,
        "lab_loop": 0,
        "review_cycle": 5,
        **extra,
    }
    lines.append(json.dumps(row) + "\n")
state.write_text("".join(lines), encoding="utf-8")
print("seeded 4 moves at review_cycle 5")
PY
python3 - "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, sys
state = json.load(open(sys.argv[1], encoding="utf-8"))
state["pr"] = {"number": 55, "url": "https://github.com/acme/uat37/pull/55", "headRefOid": sys.argv[2],
               "headRefName": "story/5-5-rescue", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Lock an account after five wrong passwords"}
json.dump(state, open(sys.argv[1], "w", encoding="utf-8"), indent=2)
PY
grep -qx 'runs/5-5/state.jsonl' "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
  echo 'runs/5-5/state.jsonl' >> "$FACTORY_HOME/registry/write-journal.txt"
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Nahida" \
  > "$RUN_DIR/evidence/tc-5502-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-5502-session.txt"
```  
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-5502-harness.txt"` prints `3`)  
**And** the run log ends at `reviewing` with 5 cycles spent (verify: `python3 -c 'import json,sys; r=[json.loads(l) for l in open(sys.argv[1])][-1]; print(r["to"], r["review_cycle"])' "$FACTORY/runs/5-5/state.jsonl"` prints `reviewing 5`)  

**When** the Delivery Manager opens the rescue  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$RUN_DIR/evidence/tc-5502-request.json" <<'PY'
import json, sys
fence = "```"
request = {
    "request_id": "delivery-manager:escalation:5-5:rescue",
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself after 15 minutes, or only by an admin?",
    "context": "PR 55 failed review 5 times. The Review Lead reads PRD FR-12 as admin-only; the Lab built a "
               "timer:\n" + fence + "py\nif attempts >= 5: lock_until = now + timedelta(minutes=15)\n" + fence,
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "option_effects": ["A locked user can sign in again by itself.", "A locked user asks an admin."],
    "recommended_option": 1,
    "work": "The Factory builds the sign-in page of the shop.",
    "steps": ["Write the code", "Review the code", "You decide", "Merge the code"],
    "current_step": 3,
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 5-5 waits; other Stories go on",
    "default_safe": False,
    "story_id": "5-5",
    "pr": 55,
}
json.dump(request, open(sys.argv[1], "w", encoding="utf-8"))
PY
celestia escalation open < "$RUN_DIR/evidence/tc-5502-request.json" \
  > "$RUN_DIR/evidence/tc-5502-open.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-5502-open.json"
cat "$RUN_DIR/evidence/tc-5502-open.json"
grep '"issue", "comment"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-5502-call.jsonl"
grep '"--add-assignee"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-5502-assign.jsonl"
grep -c '"issue", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-5502-issues.txt"
python3 - "$RUN_DIR/evidence/tc-5502-call.jsonl" \
  "$FACTORY/escalations.jsonl" "$RUN_DIR/evidence/tc-5502-assign.jsonl" > "$RUN_DIR/evidence/tc-5502-facts.txt" <<'PY'
import json, sys
[call] = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
argv, body = call["argv"], call["stdin"]
[assign] = [json.loads(line)["argv"] for line in open(sys.argv[3], encoding="utf-8")]
row = json.loads(open(sys.argv[2], encoding="utf-8").read().splitlines()[-1])
print("comment-on:", argv[2])
print("assignee:", assign[2], assign[assign.index("--add-assignee") + 1])
print("repo:", argv[argv.index("--repo") + 1])
print("body-code-quoted:", body.count("```") == 4 and "lock_until = now" in body)
print("record:", row["kind"], row["agent"], row["escalation_kind"])
print("link:", row["story_id"], row["pr"])
print("options:", len(row["options"]), "recommendation:", bool(row["recommendation"]))
print("default:", row["default"], row["default_safe"])
print("place:", row["issue"] == row["pr"])
PY
cat "$RUN_DIR/evidence/tc-5502-facts.txt"
```  
**Then** the call answered `ok` with the PR number, its URL and a deadline (verify: `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-5502-open.json"` prints `1` and `grep -c '^exit=0$' "$RUN_DIR/evidence/tc-5502-open.json"` prints `1`)  
**And** one comment was written on the PR, the PR was assigned to the User, and no issue was created (verify: `grep -c '^comment-on: 55$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`, `cat "$RUN_DIR/evidence/tc-5502-issues.txt"` prints `0`, `grep -c '^assignee: 55 octocat$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1` and `grep -c '^repo: acme/uat37$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`)  
**And** the comment quotes the code inline in a fenced block (verify: `grep -c '^body-code-quoted: True$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`)  
**And** one `rescue` `escalation.opened` was written by the Delivery Manager with the Story, the PR, and the PR as its place (verify: `grep -c '^place: True$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`, `grep -c '^record: escalation.opened delivery-manager rescue$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1` and `grep -c '^link: 5-5 55$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`)  
**And** it carries at least two options, a recommendation and an unsafe default (verify: `grep -c '^options: 2 ' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1` and `grep -c '^default: Story 5-5 waits; other Stories go on False$' "$RUN_DIR/evidence/tc-5502-facts.txt"` prints `1`)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
