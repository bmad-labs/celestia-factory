#!/usr/bin/env python3
"""Turn the generated case script into the executed one: insert the two state waits the case's prose
implies but does not script, and keep the case's own blocks and verify commands untouched.

  - the Given "the PO Agent is idle" is a state, not a step: wait for it (max 300 s) before block 2.
  - the Then "the PO works and acks the item ... within 180 s" has no bash block: wait for the ack.
Both waits only read state and write evidence; no assertion text changes.
"""
import pathlib
import sys

SOURCE = pathlib.Path(sys.argv[1])
OUT = pathlib.Path(sys.argv[2])
text = SOURCE.read_text(encoding="utf-8")

IDLE_WAIT = '''echo '--- given-state wait: the PO Agent is idle (max 300 s) ---'
for _ in $(seq 1 60); do
  _st=$(python3 -c 'import json,sys
d=json.load(open(sys.argv[1]))["sessions"]
print(next((s["status"] for s in d if s["agent_id"]=="po"),"absent"))' "$FACTORY_HOME/registry/sessions.json")
  echo "  po-status $_st"
  [ "$_st" = "idle" ] && break
  sleep 5
done | tee "$RUN_DIR/evidence/tc-7501-po-idle-wait.txt"

'''

ACK_WAIT = '''echo '--- verify case line 125: the PO works and acks the item (within 180 s) ---'
_acks_before=$(python3 -c 'import json,sys; print(sum(len(line["items"]) for line in map(json.loads, open(sys.argv[1])) if line["kind"]=="inbox.acked"))' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl")
echo "  acks-before $_acks_before"
_item_id=$(python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" <<'PY'
import json, pathlib, sys
lines = [json.loads(line) for line in pathlib.Path(sys.argv[1]).read_text().splitlines() if line]
message = [line for line in lines if line["kind"] == "channel.message"][-1]
print(message["id"])
PY
)
echo "  message $_item_id"
_acked=0
for _ in $(seq 1 36); do
  _acked=$(python3 - "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" "$_item_id" <<'PY'
import json, sys
inbox = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
refs = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == sys.argv[2]]
print(1 if refs and all(item["id"] in acked for item in refs) else 0)
PY
)
  [ "$_acked" = "1" ] && break
  sleep 5
done
_acks_after=$(python3 -c 'import json,sys; print(sum(len(line["items"]) for line in map(json.loads, open(sys.argv[1])) if line["kind"]=="inbox.acked"))' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl")
printf 'item %s acked %s\\nacks-before %s\\nacks-after %s\\n' "$_item_id" "$_acked" "$_acks_before" "$_acks_after" \\
  | tee "$RUN_DIR/evidence/tc-7501-ack.txt"
if [ "$_acked" = "1" ]; then echo "VERIFY 125 PASS item-acked"; else echo "VERIFY 125 FAIL item-not-acked"; fi

'''

RESUME_FACTS = '''echo '--- observe case line 211: the resume answer and the waiting item acked ---'
python3 - "$FACTORY_HOME/gate/state/.factory/control.json" "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" \\
  "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" \\
  > "$RUN_DIR/evidence/tc-7501-resume-facts.txt" <<'PY'
import json, pathlib, sys
control = json.load(open(sys.argv[1]))
lines = [json.loads(line) for line in pathlib.Path(sys.argv[2]).read_text().splitlines() if line]
inbox = [json.loads(line) for line in pathlib.Path(sys.argv[3]).read_text().splitlines() if line]
second = [line for line in lines if line["kind"] == "channel.message"][-1]
items = [line for line in inbox if line["kind"] == "inbox.item" and line["ref"] == second["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("paused", control["paused"])
print("second-acked", bool(items) and all(item["id"] in acked for item in items))
PY
cat "$RUN_DIR/evidence/tc-7501-resume-facts.txt"

'''

assert text.count("echo '===== block 2 (case line 72) =====") == 1
assert text.count("echo '===== block 4 (case line 129) =====") == 1
assert text.count("echo '===== block 6 (case line 215) =====") == 1

text = text.replace("echo '===== block 2 (case line 72) =====", IDLE_WAIT + "echo '===== block 2 (case line 72) =====")
text = text.replace("echo '===== block 4 (case line 129) =====", ACK_WAIT + "echo '===== block 4 (case line 129) =====")
text = text.replace("echo '===== block 6 (case line 215) =====", RESUME_FACTS + "echo '===== block 6 (case line 215) =====")

OUT.write_text(text, encoding="utf-8")
OUT.chmod(0o755)
print(f"wrote {OUT}")
