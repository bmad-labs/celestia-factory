source /tmp/uat8107/env.sh
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
export FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export BLUEPRINT="$PRODUCT_ROOT/.ai-aftifacts/planning-artifacts"
export STATE="$FACTORY_HOME/gate/state"
export CELESTIA="$FACTORY_HOME/bin/celestia"
mkdir -p "$RUN_DIR/evidence"

DM_PANE="$(python3 -c 'import json,sys; print(next(s["window_id"] for s in json.load(open(sys.argv[1]))["sessions"] if s["agent_id"] == "delivery-manager"))' \
  "$FACTORY_HOME/registry/sessions.json")"
# A line typed during the boot turn is queued; wait until the Delivery Manager is `idle`, so the command runs
# in this turn.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 300 5 -- python3 -c \
  'import json,sys; sys.exit(0 if any(s["agent_id"] == "delivery-manager" and s["status"] == "idle" for s in json.load(open(sys.argv[1]))["sessions"]) else 1)' \
  "$FACTORY_HOME/registry/sessions.json"

cat > "$RUN_DIR/evidence/tc-8102-set.sh" <<'SH'
#!/bin/sh
OUT="$1/tc-8102-set.json"
"$FACTORY_HOME/bin/celestia" contacts set --request-id uat:8.1:1 \
  --contacts '{"delivery-manager": ["review-lead"]}' | tee "$OUT"
SH
chmod +x "$RUN_DIR/evidence/tc-8102-set.sh"
# `-l` sends the line literally. Without it tmux reads the string as key names and the pane receives
# nothing, which reads downstream as "the Delivery Manager never answered".
tmux -L celestia send-keys -l -t "$DM_PANE" "!sh $RUN_DIR/evidence/tc-8102-set.sh $RUN_DIR/evidence"
tmux -L celestia send-keys -t "$DM_PANE" Enter

# Wait on the file the DM's own call writes, not on a guessed delay.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 120 5 -- python3 -c \
  'import json,sys; d=json.load(open(sys.argv[1])); m=d["may_message"]; sys.exit(0 if m.get("delivery-manager") == ["review-lead"] and d["updated_by"] == "delivery-manager" else 1)' \
  "$STATE/.factory/contacts.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-before.json"

export RUN_DIR PROJECT_ROOT PRODUCT_ROOT FACTORY_HOME BLUEPRINT STATE CELESTIA
cd "$PRODUCT_ROOT"
"$CELESTIA" stop 2>&1 | tee "$RUN_DIR/evidence/tc-8102-stop.txt"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-after-stop.json"
"$CELESTIA" start "$BLUEPRINT" 2>&1 | tee "$RUN_DIR/evidence/tc-8102-start.txt"
# Five registered sessions is the state that proves the second start brought the court up.
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 180 5 -- python3 -c \
  'import json,sys; sys.exit(0 if len(json.load(open(sys.argv[1]))["sessions"]) == 5 else 1)' \
  "$FACTORY_HOME/registry/sessions.json"
cp "$STATE/.factory/contacts.json" "$RUN_DIR/evidence/tc-8102-after-restart.json"

python3 - "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-8102-checks.txt" <<'PY'
import json, sys
from pathlib import Path

evidence = Path(sys.argv[1])
before = json.loads((evidence / "tc-8102-before.json").read_text(encoding="utf-8"))
after_stop = json.loads((evidence / "tc-8102-after-stop.json").read_text(encoding="utf-8"))
after_restart = json.loads((evidence / "tc-8102-after-restart.json").read_text(encoding="utf-8"))
roles = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
dm = ["review-lead"]
checks = {
    "dm-list-before": before["may_message"] == {"delivery-manager": dm}
    and before["updated_by"] == "delivery-manager",
    "dm-list-kept": after_stop["may_message"]["delivery-manager"] == dm
    and after_restart["may_message"]["delivery-manager"] == dm,
    "four-added-once": sorted(after_restart["may_message"]) == sorted(roles)
    and all(len(after_restart["may_message"][role]) == 4 for role in roles if role != "delivery-manager"),
    "runner-topped-up": after_restart["updated_by"] == "runner",
    "stop-wrote-nothing": after_stop["may_message"] == before["may_message"],
}
for name, held in checks.items():
    print(name, held)
print("checks-ok", all(checks.values()))
PY
cat "$RUN_DIR/evidence/tc-8102-checks.txt"

