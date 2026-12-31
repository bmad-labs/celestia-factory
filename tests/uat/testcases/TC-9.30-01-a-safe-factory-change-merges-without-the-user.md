# TC-9.30-01: A safe Factory change merges without the User

Proves Story 9.30: with the switch on, an approved Proposal and an approved design PR merge into `main` on the Operations
Director's request; one issue of the day shows each change; the User's comment there reaches the Operations Director; and every
condition that keeps a PR for the User refuses the merge.

**Status**: PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`)

**Host / environment**: the VM `factory-lab`, the shared harness `$PROJECT_ROOT/tests/uat/harness/story-3-7/` with
the shipped `director_merges_proposals = true`. GitHub is the stand-in; the verdicts and the requests go through the real `celestia` CLI and runner.

**Harness gate**: Control YES: `as-agent.sh` calls the CLI as each Role. Observation YES: the scratch origin's `main`, the
stand-in's issues, labels and call log are read, not the runner's report.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` starts with `tart-box: factory-lab is running`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-9.30-01: merge, daily issue, undo comment, refusals

**Priority**: Critical
**Design Ref**: AD-9, AD-16, AD-21; `04-egress-api/github.md` D32; FR-25, FR-26, NFR-2

**Given** four open PRs: a skill Proposal (71), a design PR (72), a Proposal that changes `quality.toml` (73) and a Proposal whose runtime does not load (74)  
```bash
export RUN_DIR
unset UAT_DIRECTOR_MERGES
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"; E="$RUN_DIR/evidence"; mkdir -p "$E"
W="$PROJECT_ROOT/tests/uat/harness/wait_until.sh"
"$HARNESS/start-harness.sh" fresh > "$E/tc-9301-harness.txt" 2>&1
. "$HARNESS/env.sh"
INBOX="$FACTORY_HOME/gate/state/.factory/agents/operations-director/inbox.jsonl"
T=/tmp/cfuat-37; CHECKS=.factory-runtime/config/quality.toml; HELP=.factory-runtime/celestia/shared/domain/rules/inbox.py
echo 'Ask one short question.' > $T/skill; echo '# Design' > $T/design
{ git --git-dir "$UAT_ORIGIN" show "main:$CHECKS"; echo '# uat'; } > $T/checks
{ echo 'import module_that_does_not_exist'; git --git-dir "$UAT_ORIGIN" show "main:$HELP"; } > $T/broken
S71=$(PR=71 "$HARNESS/push-factory-change.sh" proposal/short-questions "Ask shorter questions" ".claude/skills/factory-po/NOTE.md=$T/skill")
S72=$(PR=72 "$HARNESS/push-factory-change.sh" blueprint/cache-design "Describe the cache" ".ai-aftifacts/planning-artifacts/architecture/shop/designs/cache.md=$T/design")
S73=$(PR=73 "$HARNESS/push-factory-change.sh" proposal/quality-check "Change a check" "$CHECKS=$T/checks")
S74=$(PR=74 "$HARNESS/push-factory-change.sh" proposal/broken "Change the inbox text" "$HELP=$T/broken")
approve() { printf '{"request_id":"review-lead:verdict:%s:%.12s","pr":%s,"sha":"%s","verdict":"approve","summary":"Approve.","findings":[]}' "$1" "$2" "$1" "$2" |
  "$HARNESS/as-agent.sh" review-lead review-lead Aether review verdict; }
review() { printf '{"request_id":"operations-director:blueprint-review:%s:%.12s","pr":%s,"sha":"%s","result":"fits","before":"The Blueprint did not say it.","after":"The Blueprint says it.","why":"You asked for it.","diagram":"flowchart LR\\n    A --> B"}' "$1" "$2" "$1" "$2" |
  "$HARNESS/as-agent.sh" operations-director operations-director Asmoday blueprint review; }
ask() { printf '{"request_id":"%s:request:merge-proposal:%s:%.12s:%s","action":"merge-proposal","pr":%s,"sha":"%s","changes":[{"change":"The PO wrote long questions. Now it writes one short question.","reason":"You read faster."}]}' "$1" "$2" "$3" "$4" "$2" "$3" |
  "$HARNESS/as-agent.sh" "$1" "$1" Asmoday request; }
cat > $T/outcomes.py <<'PY'
import json, os, sys
rows = [json.loads(line) for line in open(os.environ["REQUESTS"])]
ended = {row["request_ref"]: row for row in rows if "request_ref" in row}
found = {row["request_id"].split(":")[-1]: ended.get(row["id"]) for row in rows if row["kind"] == "request.submitted"}
for name in sys.argv[1:]:
    row = found.get(name) or sys.exit(1)
    print(name, "|", row.get("code", "done"), "|", row.get("message") or row.get("outcome"))
PY
export REQUESTS="$FACTORY_HOME/gate/state/.factory/requests.jsonl"
main() { git --git-dir "$UAT_ORIGIN" rev-parse main; }
```  
**When** the runner's loop reads the open PRs  
```bash
"$W" 150 3 -- grep -q '"73", "--add-label", "Manual"' "$UAT_GH_LOG"
python3 -c 'import json,sys; print(json.dumps({n: ["Manual"] for n, names in json.load(open(sys.argv[1]))["pr_labels"].items() if "Manual" in names}))' "$UAT_GH_STATE" | tee "$E/tc-9301-labels.txt"
```  
**Then** only PR 73 waits for the User (verify: `cat "$E/tc-9301-labels.txt"` prints `{"73": ["Manual"]}`)  

**When** the Operations Director asks for PR 71 before a verdict, another Role asks, and then the Review Lead approves and the Operations Director asks again  
```bash
M0=$(main)
ask operations-director 71 "$S71" early > "$E/tc-9301-early.json" 2>&1
ask delivery-manager 71 "$S71" role > "$E/tc-9301-role.json" 2>&1
"$W" 90 2 -- python3 $T/outcomes.py early
echo "main_moved_early=$([ "$(main)" != "$M0" ]; echo $?)" | tee "$E/tc-9301-71.txt"
approve 71 "$S71" > "$E/tc-9301-verdict-71.json" 2>&1
ask operations-director 71 "$S71" ok > "$E/tc-9301-ask-71.json" 2>&1
"$W" 90 2 -- sh -c 'test "$(git --git-dir "$1" rev-parse main)" = "$2"' _ "$UAT_ORIGIN" "$S71"
"$W" 150 3 -- grep -q 'Blueprint Changed' "$UAT_GH_STATE"
echo "main_is_71=$([ "$(main)" = "$S71" ]; echo $?)" | tee -a "$E/tc-9301-71.txt"
cp "$INBOX" "$E/tc-9301-inbox-71.jsonl"
```  
**Then** nothing merged before the verdict, and PR 71 is on `main` after it (verify: `tc-9301-71.txt` holds `main_moved_early=1` and `main_is_71=0`)  
**And** the other Role got `CF201` (verify: `grep -c CF201 "$E/tc-9301-role.json"` prints `1`)  

**When** the design PR gets its verdict and its request on the same day, and the User then writes in the issue  
```bash
S72=$(PR=72 "$HARNESS/push-factory-change.sh" blueprint/cache-design "Describe the cache" ".ai-aftifacts/planning-artifacts/architecture/shop/designs/cache.md=$T/design")
approve 72 "$S72" > "$E/tc-9301-verdict-72.json" 2>&1; review 72 "$S72" > "$E/tc-9301-review-72.json" 2>&1
ask operations-director 72 "$S72" ok > "$E/tc-9301-ask-72.json" 2>&1
"$W" 150 3 -- grep -q '"issue", "edit"' "$UAT_GH_LOG"
python3 - "$UAT_GH_STATE" <<'PY' | tee "$E/tc-9301-issues.txt"
import json, sys
from datetime import UTC, datetime
state = json.load(open(sys.argv[1]))
[issue] = [entry for entry in state["issues"] if entry["title"].startswith("Blueprint Changed")]
print(issue["title"], "| assignee", issue["assignee"], "| #71", "#71" in issue["body"], "| #72", "#72" in issue["body"])
print(issue["body"])
state["comments"][str(issue["number"])] = [{"id": 9001, "url": "https://github.com/acme/uat37/issues/60#issuecomment-9001",
    "body": "Please undo #71", "author": {"login": "octocat"}, "createdAt": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}]
json.dump(state, open(sys.argv[1], "w"), indent=2)
PY
"$W" 150 3 -- grep -q 'Please undo #71' "$INBOX"
cp "$INBOX" "$E/tc-9301-inbox-72.jsonl"
echo "main_is_72=$([ "$(main)" = "$S72" ]; echo $?)" | tee "$E/tc-9301-72.txt"
```  
**Then** one issue for the User holds both rows, and `main` holds PR 72 (verify: the first line of `tc-9301-issues.txt` says `#71 True | #72 True` and assignee `octocat`; `main_is_72=0`)  
**And** the User's words are in the Operations Director's inbox (verify: `grep -c 'Please undo #71' "$E/tc-9301-inbox-72.jsonl"` prints `1`)  

**When** the approved PR 73 and PR 74, a moved head and the switch are tried  
```bash
M1=$(main)
approve 73 "$S73" > "$E/tc-9301-verdict-73.json" 2>&1; ask operations-director 73 "$S73" label > /dev/null 2>&1
python3 - "$UAT_GH_STATE" <<'PY'
import json, sys
state = json.load(open(sys.argv[1])); state["pr_labels"]["73"] = []; json.dump(state, open(sys.argv[1], "w"), indent=2)
PY
ask operations-director 73 "$S73" path > /dev/null 2>&1
approve 74 "$S74" > "$E/tc-9301-verdict-74.json" 2>&1; ask operations-director 74 "$S74" check > /dev/null 2>&1
ask operations-director 74 "$S71" moved > /dev/null 2>&1
"$W" 90 2 -- python3 $T/outcomes.py label path check moved
sed -i '' 's/^director_merges_proposals = true/director_merges_proposals = false/' "$FACTORY_HOME/config/factory.toml"
ask operations-director 74 "$S74" switch > /dev/null 2>&1
"$W" 90 2 -- python3 $T/outcomes.py switch
cp "$INBOX" "$E/tc-9301-inbox-end.jsonl"
python3 $T/outcomes.py early label path check moved switch | tee "$E/tc-9301-refusals.txt"
echo "main_moved=$([ "$(main)" != "$M1" ]; echo $?)" | tee -a "$E/tc-9301-refusals.txt"
```  
**Then** nothing merged (verify: `tc-9301-refusals.txt` ends with `main_moved=1`)  
**And** each refusal names its reason: `early` CF304 no verdict, `label` CF401 the label Manual, `path` CF202 the file `quality.toml`, `check` CF999 the module that does not exist, `moved` CF101 the head SHA, `switch` CF401 the setting (verify: `cat "$E/tc-9301-refusals.txt"`)  

**Cleanup**:
```bash
"$HARNESS/stop-harness.sh"
```
