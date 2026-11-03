export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4709-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4709-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
python3 - "$FACTORY/labs.jsonl" <<'PY'
import json, sys
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-04T08:00:00.000Z",
     "agent": "runner", "kind": "lab.created", "request_id": "runner:lab:lab-1",
     "lab_id": "lab-1", "lab_name": "Adepti", "dev_name": "Keqing", "validator_name": "Ganyu",
     "port_base": 4100},
    {"id": "0199a6f0-0474-7000-8000-000000000474", "time": "2026-11-04T08:10:00.000Z",
     "agent": "runner", "kind": "lab.created", "request_id": "runner:lab:lab-2",
     "lab_id": "lab-2", "lab_name": "Qixing", "dev_name": "Ningguang", "validator_name": "Shenhe",
     "port_base": 4200},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
mkdir -p "$FACTORY/runs/4-7"
python3 - "$FACTORY/runs/4-7/state.jsonl" <<'PY'
import json, sys
sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
baseline = "c41f7a9d2b6e8f0a3c5d7e9f1b2a4c6d8e0f2a4b"
rows = [
    {"id": "0199a6f0-0470-7000-8000-000000000470", "time": "2026-11-04T08:00:00.000Z",
     "agent": "delivery-manager", "kind": "run.state-changed", "request_id": "runner:run:4-7:claimed",
     "story_id": "4-7", "from": None, "to": "claimed", "lab_id": "lab-2", "sha": baseline,
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0471-7000-8000-000000000471", "time": "2026-11-04T08:05:00.000Z",
     "agent": "lab-2-dev", "kind": "run.state-changed", "request_id": "runner:run:4-7:building",
     "story_id": "4-7", "from": "claimed", "to": "building", "lab_id": "lab-2",
     "lab_loop": 0, "review_cycle": 0},
    {"id": "0199a6f0-0472-7000-8000-000000000472", "time": "2026-11-04T08:10:00.000Z",
     "agent": "lab-2-validator", "kind": "run.state-changed",
     "request_id": "lab-2-validator:run:4-7:validating:1", "story_id": "4-7",
     "from": "building", "to": "validating", "lab_id": "lab-2", "lab_loop": 0,
     "review_cycle": 0, "sha": sha},
    {"id": "0199a6f0-0476-7000-8000-000000000476", "time": "2026-11-04T08:15:00.000Z",
     "agent": "runner", "kind": "run.build-result", "request_id": "runner:build:4-7:3f9a1c2b7d4e",
     "story_id": "4-7", "status": "in-review",
     "spec_path": ".ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md",
     "head": sha, "baseline_revision": baseline, "dirty": False},
]
open(sys.argv[1], "w", encoding="utf-8").write("".join(json.dumps(row) + "\n" for row in rows))
PY
mkdir -p "$FACTORY/agents/delivery-manager"
python3 - "$FACTORY/agents/delivery-manager/inbox.jsonl" <<'PY'
import json, sys
row = {"id": "0199a6f0-0477-7000-8000-000000000477", "time": "2026-11-04T08:25:00.000Z",
       "agent": "runner", "kind": "inbox.item", "request_id": "runner:build-result:uat-4709",
       "to": "delivery-manager", "item": "build-result", "ref": "0199a6f0-0476-7000-8000-000000000476",
       "summary": "Story 4-7 build result: in-review"}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(row) + "\n")
PY
printf 'labs.jsonl\nruns/4-7/state.jsonl\nagents/delivery-manager/inbox.jsonl\n' \
  >> "$FACTORY_HOME/registry/write-journal.txt"
cat "$FACTORY/labs.jsonl" "$FACTORY/runs/4-7/state.jsonl" "$FACTORY/agents/delivery-manager/inbox.jsonl"
