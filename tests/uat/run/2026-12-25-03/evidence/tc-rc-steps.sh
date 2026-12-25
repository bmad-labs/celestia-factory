export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
E="$RUN_DIR/evidence"; mkdir -p "$E"
"$HARNESS/start-harness.sh" fresh > "$E/tc-rc01-harness.txt" 2>&1
. "$HARNESS/env.sh"
cat > "$E/tc-rc01-ready.sh" <<'SH'
# One new commit on PR 51 that is ready for a real verdict: the seeded approval goes, the validated SHA comes.
SHA=$("$HARNESS/seed-silver.sh" plain "$1")
rm "$FACTORY_HOME/gate/state/.factory/reviews/51/$SHA.json"
python3 - "$FACTORY_HOME/gate/state/.factory/runs/5-8/state.jsonl" "$SHA" <<'PY'
import json, sys
path, sha = sys.argv[1:]
rows = open(path, encoding="utf-8").read().splitlines()
last = json.loads(rows.pop())
first = {**last, "id": last["id"][:-1] + "0", "request_id": f"seed:validating:{sha[:12]}", "agent": "lab-1-validator", "from": "building", "to": "validating"}
open(path, "w", encoding="utf-8").write("\n".join([*rows, json.dumps(first), json.dumps(last)]) + "\n")
PY
echo "$SHA"
SH
SHA=$(. "$E/tc-rc01-ready.sh" 'OPEN = True')
"$HARNESS/as-agent.sh" review-lead review-lead "Aether" review verdict > "$E/tc-rc01-send-back.json" 2>&1 <<JSON
{"request_id": "review-lead:verdict:51:first", "story_id": "5-8", "pr": 51, "sha": "$SHA", "verdict": "send-back", "summary": "Send back: 2 findings.", "findings": [{"path": "src/shop.py", "line": 1, "severity": "blocking", "cites": "PRD FR-1", "text": "The shop never closes."}, {"severity": "blocking", "cites": "PRD FR-2", "text": "No test covers the closing time."}]}
JSON
echo '{"number": 51}' | "$HARNESS/as-agent.sh" review-lead review-lead "Aether" pr show > "$E/tc-rc01-show-1.json" 2>&1
python3 - "$E/tc-rc01-show-1.json" > "$E/tc-rc01-ids.txt" <<'PY'
import json, sys
answer = json.load(open(sys.argv[1], encoding="utf-8"))
for finding in (answer.get("data") or answer)["open_findings"]:
    print(finding["comment_id"], finding["last_writer"])
PY

export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; E="$RUN_DIR/evidence"
RECORDS=/tmp/cfuat-37/scratch-silver/.ai-aftifacts/implementation-artifacts; mkdir -p "$RECORDS"
printf -- "---\ntitle: 'Closing time'\nstatus: 'in-review'\n---\n\n## Tasks\n" > "$RECORDS/spec-5-8-silver.md"
printf 'last_updated: 11-05-2026 12:10\ndevelopment_status:\n  epic-5: in-progress\n  5-8-silver: in-review\n' > "$RECORDS/sprint-status.yaml"
SHA=$(. "$E/tc-rc01-ready.sh" 'OPEN = False')
echo "$SHA" > "$E/tc-rc01-sha.txt"
for ID in $(awk '{print $1}' "$E/tc-rc01-ids.txt"); do
  "$HARNESS/as-agent.sh" lab-1-dev dev "Amber" comment >> "$E/tc-rc01-answers.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:comment:51:$ID:1", "target": "pr", "number": 51, "in_reply_to": $ID, "text": "Done in $(echo "$SHA" | cut -c1-7)."}
JSON
done
echo '{"number": 51}' | "$HARNESS/as-agent.sh" review-lead review-lead "Aether" pr show > "$E/tc-rc01-show-2.json" 2>&1
approve() {
  "$HARNESS/as-agent.sh" review-lead review-lead "Aether" review verdict <<JSON
{"request_id": "review-lead:verdict:51:second", "story_id": "5-8", "pr": 51, "sha": "$SHA", "verdict": "approve", "summary": "Approve.", "findings": []}
JSON
}
approve > "$E/tc-rc01-approve-1.json" 2>&1
cp "$UAT_GH_STATE" "$E/tc-rc01-github-open.json"

export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"; E="$RUN_DIR/evidence"
SHA=$(cat "$E/tc-rc01-sha.txt"); SHORT=$(echo "$SHA" | cut -c1-12)
for ID in $(awk '{print $1}' "$E/tc-rc01-ids.txt"); do
  "$HARNESS/as-agent.sh" review-lead review-lead "Aether" comment >> "$E/tc-rc01-settled.json" 2>&1 <<JSON
{"request_id": "review-lead:settle:51:$ID", "target": "pr", "number": 51, "resolves": $ID, "text": "The shop closes now. Finished."}
JSON
done
"$HARNESS/as-agent.sh" review-lead review-lead "Aether" review verdict > "$E/tc-rc01-approve-2.json" 2>&1 <<JSON
{"request_id": "review-lead:verdict:51:second", "story_id": "5-8", "pr": 51, "sha": "$SHA", "verdict": "approve", "summary": "Approve.", "findings": []}
JSON
for ACTION in grade merge; do
  "$HARNESS/as-agent.sh" delivery-manager delivery-manager "Domain Keeper" request > "$E/tc-rc01-$ACTION.json" 2>&1 <<JSON
{"request_id": "delivery-manager:request:$ACTION:51:$SHORT", "action": "$ACTION", "story_id": "5-8", "pr": 51, "sha": "$SHA"}
JSON
done
cp "$UAT_GH_STATE" "$E/tc-rc01-github-settled.json"

"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"

