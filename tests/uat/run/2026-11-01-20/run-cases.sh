#!/bin/sh
# Run every Story 2.7 UAT case against the scratch runner, one case after another.
# Each case writes its own evidence file; a case that fails keeps the state for the report.
#
# `control.stop` is a User command: a shell registered as an Agent is refused with `CF201`. So the stop is
# sent from this script's own shell, which is registered as no session, while a registered shell waits
# inside the case and calls `celestia final-save` as the Agent does.
set -u
. "$(dirname "$0")/env.sh"
E="$RUN_DIR/evidence"

# TC-2.7-01: the notice line for every end reason, and the one live stop notice.
sh -c '
  cd "$PROJECT_ROOT"
  uv run --no-project --with pytest --with jsonschema pytest -q \
    runtime/celestia/shared/domain/rules/test_shutdown_notice.py \
    > "$RUN_DIR/evidence/tc-2701-rule.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2701-rule.txt"
'
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  sleep 10
  E="$RUN_DIR/evidence"; C="$FACTORY_HOME/bin/celestia"
  cp "$FACTORY_STATE/agents/po/inbox.jsonl" "$E/tc-2701-inbox.jsonl"
  python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2701-notice.txt" 2>&1
  # The save list the Role skill names, then the call that lets the stop go on.
  "$C" diary add > "$E/tc-2701-diary.json" 2>&1 <<JSON
{"request_id": "po:diary:tc2701", "entry": "journal", "text": "Final save before the stop: the Lab Wikis carry the seed-user lesson."}
JSON
  echo "exit=$?" >> "$E/tc-2701-diary.json"
  "$C" memory add > "$E/tc-2701-memory.json" 2>&1 <<JSON
{"request_id": "po:memory:tc2701", "topic": "seed user", "text": "One seed user serves every test, so the Lab Wikis agree."}
JSON
  echo "exit=$?" >> "$E/tc-2701-memory.json"
  "$C" wiki propose > "$E/tc-2701-propose.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:tc2701", "slug": "final-save", "topic": "save before the stop", "text": "A shutdown notice is the last chance to write the Diary, the Agent Memory and a Wiki Proposal."}
JSON
  echo "exit=$?" >> "$E/tc-2701-propose.json"
  "$C" final-save > "$E/tc-2701-final-save.json" 2>&1 <<JSON
{"request_id": "po:final-save:tc2701"}
JSON
  echo "exit=$?" >> "$E/tc-2701-final-save.json"
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2701-stop.json" 2>&1
wait "$CASE_PID"
python3 "$RUN_DIR/wait-phase.py" done po
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2701-after.txt" 2>&1

# TC-2.7-02: a final save lets the stop go on at once.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" architect architect "Alhaitham" > /dev/null
  sleep 10
  E="$RUN_DIR/evidence"
  cp "$FACTORY_STATE/agents/architect/inbox.jsonl" "$E/tc-2702-inbox.jsonl"
  python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-notice.txt" 2>&1
  "$FACTORY_HOME/bin/celestia" final-save > "$E/tc-2702-final-save.json" 2>&1 <<JSON
{"request_id": "architect:final-save:tc2702"}
JSON
  echo "exit=$?" >> "$E/tc-2702-final-save.json"
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2702-stop.json" 2>&1
python3 "$RUN_DIR/wait-phase.py" term architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-term.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" done architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2702-after.txt" 2>&1
wait "$CASE_PID"

# TC-2.7-03: no final save, so the runner logs it and records the end with `final_save: false`.
sh -c '
  E="$RUN_DIR/evidence"
  sleep 900 & PO_PID=$!
  SESSION_PID=$PO_PID python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  sleep 900 & ARCH_PID=$!
  SESSION_PID=$ARCH_PID python3 "$RUN_DIR/write-session.py" architect architect "Alhaitham" > /dev/null
  echo "po_pid=$PO_PID architect_pid=$ARCH_PID" > "$E/tc-2703-pids.txt"
  sleep 5
  cp "$RUN_DIR/evidence/runner.log" "$E/tc-2703-runner.log"
  for pid in $PO_PID $ARCH_PID; do
    if ps -p "$pid" > /dev/null; then echo "$pid alive"; else echo "$pid gone"; fi
  done > "$E/tc-2703-processes-before.txt" 2>&1
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2703-stop.json" 2>&1
python3 "$RUN_DIR/wait-phase.py" notice po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-notice.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" term po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-term.txt" 2>&1
python3 "$RUN_DIR/wait-phase.py" done po architect
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2703-after.txt" 2>&1
cp "$E/runner.log" "$E/tc-2703-runner.log"
cat "$FACTORY_STATE/agents/po/sessions.jsonl" > "$E/tc-2703-po-sessions.jsonl" 2>/dev/null
cat "$FACTORY_STATE/agents/architect/sessions.jsonl" > "$E/tc-2703-architect-sessions.jsonl" 2>/dev/null
PO_PID="$(sed -n 's/po_pid=\([0-9]*\).*/\1/p' "$E/tc-2703-pids.txt")"
ARCH_PID="$(sed -n 's/.*architect_pid=\([0-9]*\).*/\1/p' "$E/tc-2703-pids.txt")"
for pid in "$PO_PID" "$ARCH_PID"; do
  if ps -p "$pid" > /dev/null; then echo "$pid alive"; else echo "$pid gone"; fi
done > "$E/tc-2703-processes.txt" 2>&1
# The next session of po starts from what the last save wrote.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  "$FACTORY_HOME/bin/celestia" records tail --record diary --n 1 > "$RUN_DIR/evidence/tc-2703-next-session-diary.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2703-next-session-diary.txt"
  "$FACTORY_HOME/bin/celestia" memory list > "$RUN_DIR/evidence/tc-2703-next-session-memory.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2703-next-session-memory.txt"
'
wait "$CASE_PID"

# TC-2.7-04: the Role skills and the renderer.
sh -c '
  cd "$PROJECT_ROOT"
  for skill in factory-po factory-architect factory-review-lead factory-operations-director factory-dev factory-validator factory-delivery-manager; do
    echo "== $skill"
    sed -n "/^## Final save$/,/^## Commit trailers$/p" "skills/$skill/SKILL.md"
  done > "$RUN_DIR/evidence/tc-2704-skills.txt" 2>&1
  uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-2704-render.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2704-render.txt"
  grep -c "celestia final-save" "$RUN_DIR/evidence/tc-2704-skills.txt" > "$RUN_DIR/evidence/tc-2704-final-save-lines.txt" 2>&1
  grep -c "celestia wiki propose" "$RUN_DIR/evidence/tc-2704-skills.txt" > "$RUN_DIR/evidence/tc-2704-propose-lines.txt" 2>&1
  grep -c "Lab Wiki" "$RUN_DIR/evidence/tc-2704-skills.txt" > "$RUN_DIR/evidence/tc-2704-lab-lines.txt" 2>&1
'
echo "cases done"
