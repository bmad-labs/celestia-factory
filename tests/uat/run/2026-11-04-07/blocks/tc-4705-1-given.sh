export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4705-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4705-harness.txt"
. "$HARNESS/env.sh"
SEED="$RUN_DIR/tc-4705-seed"
rm -rf "$SEED"
git clone --quiet "$UAT_ORIGIN" "$SEED"
git -C "$SEED" switch --quiet -c story/4-7-app
cat > "$SEED/start.sh" <<'SH'
#!/bin/sh
echo "started on $FACTORY_LAB_PORT_BASE" > app-start-proof.txt
exec sleep 600
SH
chmod +x "$SEED/start.sh"
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "the app under test"
git -C "$SEED" push --quiet origin story/4-7-app
git -C "$FACTORY_HOME/work" fetch --quiet origin
SHA=$(git -C "$SEED" rev-parse HEAD)
echo "sha=$SHA" > "$RUN_DIR/evidence/tc-4705-sha.txt"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"
cat > "$RUN_DIR/tc-4705-listener.py" <<'PY'
import os, socket, sys, time

os.setsid()
server = socket.socket()
server.bind(("127.0.0.1", int(sys.argv[1])))
server.listen()
time.sleep(300)
PY
nohup python3 "$RUN_DIR/tc-4705-listener.py" 4105 > /dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-4705-own.pid"
nohup python3 "$RUN_DIR/tc-4705-listener.py" 4300 > /dev/null 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-4705-other.pid"
sleep 1
lsof -ti tcp:4105 > "$RUN_DIR/evidence/tc-4705-own-before.txt"
lsof -ti tcp:4300 > "$RUN_DIR/evidence/tc-4705-other-before.txt"
cat "$RUN_DIR/evidence/tc-4705-own-before.txt" "$RUN_DIR/evidence/tc-4705-other-before.txt"
