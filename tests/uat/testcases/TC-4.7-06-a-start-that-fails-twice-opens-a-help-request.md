# TC-4.7-06: An app that never starts gets one retry, then a Help Request at `lab`

Proves Story 4.7 acceptance criterion 6 (`epics.md:1374-1375`, `app-under-test.md:22`): the Validator starts
the app, retries once, and after the second failure opens one Help Request at step `lab` whose `blocked`
names the start log path.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 6/6 checks.

The Given now fetches the pushed branch into the work clone before it adds the worktree, because the clone
is not fetched again after the push. The app's failure line now goes to the start command's stderr, so the
`app-start-<sha12>.log` the case keeps holds both attempts; the earlier app wrote it to a file inside the
checkout, which that log never sees.

**Host / environment**: the VM `factory-lab`, the shared harness, a scratch app whose start command always
exits 1, a `validator` worktree, and a pane registered as `lab-1-validator` so the runner binds the CLI call
by process tree (AD-2). No window is observed, so the case needs no `cua-vm`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-06: two attempts, then one Help Request naming the log

**Priority**: Critical
**Design Ref**: `04-egress-api/app-under-test.md:22`; `03-ingress-api/rpc/agent.help-request.open.md`;
`shared/domain/rules/help_ladder.py`; `epics.md` Story 4.7

**Given** a fresh harness home, a scratch app that fails to start, and a registered Validator pane  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4706-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4706-harness.txt"
. "$HARNESS/env.sh"
SEED="$RUN_DIR/tc-4706-seed"
rm -rf "$SEED"
git clone --quiet "$UAT_ORIGIN" "$SEED"
git -C "$SEED" switch --quiet -c story/4-7-app
cat > "$SEED/start.sh" <<'SH'
#!/bin/sh
echo "start attempt failed" >&2
exit 1
SH
chmod +x "$SEED/start.sh"
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "an app that does not start"
git -C "$SEED" push --quiet origin story/4-7-app
git -C "$FACTORY_HOME/work" fetch --quiet origin
SHA=$(git -C "$SEED" rev-parse HEAD)
echo "sha=$SHA" > "$RUN_DIR/evidence/tc-4706-sha.txt"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"
tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log
PANE_ID=$(tmux -L celestia new-window -P -F '#{pane_id}' -t factory -n uat-4706)
sleep 2
PANE_PID=$(tmux -L celestia list-panes -t "$PANE_ID" -F '#{pane_pid}')
echo "pane=$PANE_ID pid=$PANE_PID" > "$RUN_DIR/evidence/tc-4706-pane.txt"
SESSION_PID="$PANE_PID" python3 "$HARNESS/write-session.py" lab-1-validator validator "Ganyu" 4-7 \
  > "$RUN_DIR/evidence/tc-4706-session.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4706-session.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4706-harness.txt"` prints `3`)  
**And** the Validator pane is registered (verify: `python3 -c 'import json,sys; rows=json.load(open(sys.argv[1]))["sessions"]; print([s["agent_id"] for s in rows])' "$FACTORY_HOME/registry/sessions.json"` prints `['lab-1-validator']`)  

**When** the Validator's steps start the app twice, then open one Help Request at step `lab`  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4706-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
PANE_ID=$(sed -n 's/^pane=\([^ ]*\) pid=.*/\1/p' "$RUN_DIR/evidence/tc-4706-pane.txt")
CLI="$(dirname "$FACTORY_HOME")/bin/celestia"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
mkdir -p "../.runs/$SHA12"
sh start.sh > "../app-start-$SHA12.log" 2>&1
echo "first_exit=$?" >> "$RUN_DIR/evidence/tc-4706-attempts.txt"
sh start.sh >> "../app-start-$SHA12.log" 2>&1
echo "second_exit=$?" >> "$RUN_DIR/evidence/tc-4706-attempts.txt"
cat > "$RUN_DIR/tc-4706-help.json" <<JSON
{"request_id": "lab-1-validator:help:4-7:lab:1", "story_id": "4-7",
 "blocked": "The app did not start twice; see $VALIDATOR/app-start-$SHA12.log",
 "tried": "Started the app from a clean checkout of $SHA, then retried once.",
 "looked": ["The start log: the start command exited 1 twice.", "The product's own README: it names no setup step."],
 "options": ["Fix the start command.", "Start it by hand."],
 "recommendation": "Fix the start command."}
JSON
cat > "$RUN_DIR/tc-4706.sh" <<SH
FACTORY_HOME="$FACTORY_HOME" FACTORY_ROLE=validator FACTORY_AGENT_ID=lab-1-validator "$CLI" help-request open < "$RUN_DIR/tc-4706-help.json" > "$RUN_DIR/evidence/tc-4706-help.json" 2>&1
echo "help_exit=\$?" > "$RUN_DIR/evidence/tc-4706-help.exit"
SH
tmux -L celestia send-keys -t "$PANE_ID" "sh $RUN_DIR/tc-4706.sh" Enter
for _ in $(seq 1 30); do
  test -f "$RUN_DIR/evidence/tc-4706-help.exit" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-4706-attempts.txt" "$RUN_DIR/evidence/tc-4706-help.exit" \
    "$RUN_DIR/evidence/tc-4706-help.json"
cp "$FACTORY_HOME/gate/state/.factory/help/requests.jsonl" "$RUN_DIR/evidence/tc-4706-help-records.jsonl"
cp "$VALIDATOR/app-start-$SHA12.log" "$RUN_DIR/evidence/tc-4706-start.log"
```
**Then** two start attempts ran, and the start log the case keeps holds both failures — verify: `cat "$RUN_DIR/evidence/tc-4706-attempts.txt"` prints `first_exit=1` then `second_exit=1` and `grep -c 'start attempt failed' "$RUN_DIR/evidence/tc-4706-start.log"` prints `2`  
**And** one Help Request is open at step `lab` — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=[x for x in rows if x["kind"]=="help.opened"][-1]; print(r["step"], r["story_id"])' "$RUN_DIR/evidence/tc-4706-help-records.jsonl"` prints `lab 4-7`  
**And** its `blocked` names the start log path — verify: `python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1]) if l.strip()]; r=[x for x in rows if x["kind"]=="help.opened"][-1]; print("app-start-" in r["blocked"] and r["blocked"].endswith(".log"))' "$RUN_DIR/evidence/tc-4706-help-records.jsonl"` prints `True`  

**Cleanup**:
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
tmux -L celestia kill-window -t uat-4706 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4706-seed" "$RUN_DIR/tc-4706.sh" "$RUN_DIR/tc-4706-help.json"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
