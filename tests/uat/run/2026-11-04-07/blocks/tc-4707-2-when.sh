export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4707-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4707-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
mkdir -p "../.runs/$SHA12/trace"
echo "trace of one failed Scenario" > "../.runs/$SHA12/trace/run.zip"
sh start.sh > "../app-start-$SHA12.log" 2>&1 &
echo $! > "../.runs/$SHA12/app.pid"
for _ in $(seq 1 20); do
  test -s "$VALIDATOR/.app/app-up.txt" && break
  sleep 1
done
cat > "$RUN_DIR/tc-4707-fail.json" <<'JSON'
{"request_id": "lab-1-validator:holdout:4-7:HS-07:3f9a1c2b7d4e", "target": "story", "story_id": "4-7",
 "scenario_id": "HS-07", "sha": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "result": "fail"}
JSON
cat > "$RUN_DIR/tc-4707.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" holdout result < "$RUN_DIR/tc-4707-fail.json" > "$RUN_DIR/evidence/tc-4707-fail.json" 2>&1
echo "fail_exit=\$?" > "$RUN_DIR/evidence/tc-4707-fail.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4707.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4707-fail.exit" && break
  sleep 1
done
APP_PID=$(cat "../.runs/$SHA12/app.pid")
cd ..
if command -v docker > /dev/null 2>&1; then
  docker compose -p "$FACTORY_LAB_PROJECT" down > "$RUN_DIR/evidence/tc-4707-compose.txt" 2>&1
else
  echo "docker is not installed on this guest: the compose steps are BLOCKED" \
    > "$RUN_DIR/evidence/tc-4707-compose.txt"
fi
kill "$APP_PID" 2>/dev/null || true
for _ in $(seq 1 10); do
  kill -0 "$APP_PID" 2>/dev/null || break
  sleep 1
done
git worktree remove --force .app
rm -rf ".runs/$SHA12"
git worktree prune
kill -0 "$APP_PID" 2>/dev/null; echo "app_alive=$?" > "$RUN_DIR/evidence/tc-4707-app.exit"
test -e ".runs/$SHA12"; echo "runs_left=$?" > "$RUN_DIR/evidence/tc-4707-runs.exit"
test -f "app-start-$SHA12.log"; echo "log_kept=$?" > "$RUN_DIR/evidence/tc-4707-log.exit"
if command -v docker > /dev/null 2>&1; then
  docker compose -p "$FACTORY_LAB_PROJECT" ps > "$RUN_DIR/evidence/tc-4707-compose-ps.txt" 2>&1
else
  echo "docker is not installed on this guest: the compose check is BLOCKED" \
    > "$RUN_DIR/evidence/tc-4707-compose-ps.txt"
fi
if command -v docker > /dev/null 2>&1; then
  echo "docker_present=1" > "$RUN_DIR/evidence/tc-4707-docker.txt"
else
  echo "docker_present=0" > "$RUN_DIR/evidence/tc-4707-docker.txt"
fi
cat "$RUN_DIR/evidence/tc-4707-fail.exit" "$RUN_DIR/evidence/tc-4707-fail.json" \
    "$RUN_DIR/evidence/tc-4707-app.exit" "$RUN_DIR/evidence/tc-4707-runs.exit" \
    "$RUN_DIR/evidence/tc-4707-log.exit" "$RUN_DIR/evidence/tc-4707-docker.txt" \
    "$RUN_DIR/evidence/tc-4707-compose-ps.txt"
