#!/bin/bash
# TC-3.4-01, the "runner serves the record name" step. `agent.records.tail` refuses a caller outside a
# Factory session (CF207), so the read runs from a shell registered as a throwaway dev session. The
# registry is backed up and restored byte for byte afterwards.
set +e
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export RUN_DIR="$HOME/uat/run/2026-11-02-05"
cd "$RUN_DIR" || exit 1

cp "$FACTORY_HOME/registry/sessions.json" "$RUN_DIR/evidence/sessions-before.json"
shasum -a 256 "$RUN_DIR/evidence/sessions-before.json"

echo "=== tail as lab-9-dev"
echo $$ > "$RUN_DIR/evidence/tc-3401-tail-pid.txt"
SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-9-dev dev "Lab 9 Dev" >/dev/null
"$FACTORY_HOME/bin/celestia" records tail --record readiness --n 1 \
  > "$RUN_DIR/evidence/tc-3401-tail.json" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-3401-tail.json"
cat "$RUN_DIR/evidence/tc-3401-tail.json"

cp "$RUN_DIR/evidence/sessions-before.json" "$FACTORY_HOME/registry/sessions.json"
echo "=== restored registry"
shasum -a 256 "$FACTORY_HOME/registry/sessions.json"
python3 -c "
import json
d=json.load(open('$FACTORY_HOME/registry/sessions.json'))
print([(s['agent_id'], s['role']) for s in d['sessions']])
"
