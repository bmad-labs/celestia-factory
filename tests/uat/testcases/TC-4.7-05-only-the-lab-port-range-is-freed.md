# TC-4.7-05: Only the Lab's own port range is freed, and the start succeeds on the retry

Proves Story 4.7 acceptance criterion 7 (`epics.md:1377-1378`, `app-under-test.md:24`): the skill's `lsof`
line kills the listeners inside the Lab's hundred ports, a listener in another Lab's range survives, and the
app then starts.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 5/5 checks.

The Given now fetches the pushed branch into the work clone before it adds the worktree, because the clone
is not fetched again after the push. The two listeners start under `nohup` in their own session, so they
outlive the Given's shell and the When still finds them; a listener that dies with its parent proves nothing.

**Host / environment**: the VM `factory-lab`, the shared harness, a scratch app on a branch of the stand-in
origin, and a `validator` worktree. Two listeners stand in for a busy port: one at 4105 (Lab 1's range) and
one at 4300 (Lab 3's range). No window is observed, so the case needs no `cua-vm`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-05: the range is freed, the other Lab's port is not

**Priority**: Critical
**Design Ref**: `04-egress-api/app-under-test.md:24`; AD-20 `:522`; `shared/domain/rules/lab_slot.py`
`port_base`; `epics.md` Story 4.7

**Given** a fresh harness home, a scratch app at a committed SHA, and two busy ports  
```bash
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
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4705-harness.txt"` prints `3`)  
**And** both ports are busy before the start (verify: `test -s "$RUN_DIR/evidence/tc-4705-own-before.txt" && test -s "$RUN_DIR/evidence/tc-4705-other-before.txt"; echo $?` prints `0`)  

**When** the Validator's steps free its range and start the app  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4705-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
lsof -ti tcp:$FACTORY_LAB_PORT_BASE-$((FACTORY_LAB_PORT_BASE+99)) | xargs -r kill
sleep 1
lsof -ti tcp:4105 > "$RUN_DIR/evidence/tc-4705-own-after.txt" || true
lsof -ti tcp:4300 > "$RUN_DIR/evidence/tc-4705-other-after.txt" || true
mkdir -p "../.runs/$SHA12"
sh start.sh > "../app-start-$SHA12.log" 2>&1 &
echo $! > "../.runs/$SHA12/app.pid"
for _ in $(seq 1 20); do
  test -s "$VALIDATOR/.app/app-start-proof.txt" && break
  sleep 1
done
cp "$VALIDATOR/.app/app-start-proof.txt" "$RUN_DIR/evidence/tc-4705-proof.txt"
cat "$RUN_DIR/evidence/tc-4705-own-after.txt" "$RUN_DIR/evidence/tc-4705-other-after.txt" \
    "$RUN_DIR/evidence/tc-4705-proof.txt"
```
**Then** the listener in the Lab's range is gone — verify: `test ! -s "$RUN_DIR/evidence/tc-4705-own-after.txt"; echo $?` prints `0`  
**And** the listener at 4300 still holds its port — verify: `cat "$RUN_DIR/evidence/tc-4705-other-after.txt" "$RUN_DIR/evidence/tc-4705-other.pid"` prints the same pid twice  
**And** the app then started — verify: `cat "$RUN_DIR/evidence/tc-4705-proof.txt"` prints `started on 4100`  

**Cleanup**:
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4705-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
kill "$(cat "$VALIDATOR/.runs/$SHA12/app.pid")" 2>/dev/null || true
kill "$(cat "$RUN_DIR/evidence/tc-4705-other.pid")" 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs/$SHA12"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4705-seed"
rm -f "$RUN_DIR/tc-4705-listener.py"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
