# TC-4.7-04: The app starts from a clean checkout of the SHA, with its Lab values and the app secrets

Proves Story 4.7 acceptance criterion 2 (`epics.md:1361`, `app-under-test.md:8-10`): the App Validator starts
the app from a detached worktree of the committed SHA, so an uncommitted file in its own worktree never
reaches the app, and the app's environment carries `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB`,
`FACTORY_LAB_PROJECT` and the value from `secrets/app.env`.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-07/`), 6/6 checks.

The Given now fetches the pushed branch into the work clone before it adds the worktree, because the clone
is not fetched again after the push. The SHA check compares the app's `HEAD` with the raw SHA, not with the
`sha=` line of the evidence file.

**Host / environment**: the VM `factory-lab`, the shared harness, a scratch app committed on a branch of the
stand-in origin, and a `validator` worktree laid out as the runner makes it. The skill's own steps run in a
plain shell, so no Claude Code turn is spent and no window is observed (`AGENTS.md` §15). The runner's
setting of the three Lab values is unit-proved by
`test_session_environment.py::test_should_add_the_lab_values_when_the_session_is_an_app_validator`; this
case proves the app receives them.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.7-04: the committed tree, the three Lab values and the secret

**Priority**: Critical
**Design Ref**: `04-egress-api/app-under-test.md:8-10`; AD-20 `:522`; AD-22 `:556`;
`shared/domain/rules/session_environment.py`; `shared/domain/rules/app_environment.py`; `epics.md` Story 4.7

**Given** a fresh harness home, a scratch app on `story/4-7-app`, a `validator` worktree at that SHA, and  
`secrets/app.env` holding one value
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-4704-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-4704-harness.txt"
. "$HARNESS/env.sh"
SEED="$RUN_DIR/tc-4704-seed"
rm -rf "$SEED"
git clone --quiet "$UAT_ORIGIN" "$SEED"
git -C "$SEED" switch --quiet -c story/4-7-app
mkdir -p "$SEED/.factory-runtime/config"
printf 'app_start_command = "sh start.sh"\n' > "$SEED/.factory-runtime/config/factory.toml"
cat > "$SEED/start.sh" <<'SH'
#!/bin/sh
{
  echo "PORT_BASE=$FACTORY_LAB_PORT_BASE"
  echo "DB=$FACTORY_LAB_DB"
  echo "PROJECT=$FACTORY_LAB_PROJECT"
  echo "SECRET=$UAT_APP_SECRET"
} > app-env.txt
exec sleep 600
SH
chmod +x "$SEED/start.sh"
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com add --all
git -C "$SEED" -c user.name=uat -c user.email=uat@example.com commit --quiet -m "the app under test"
git -C "$SEED" push --quiet origin story/4-7-app
git -C "$FACTORY_HOME/work" fetch --quiet origin
SHA=$(git -C "$SEED" rev-parse HEAD)
echo "sha=$SHA" > "$RUN_DIR/evidence/tc-4704-sha.txt"
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
git -C "$FACTORY_HOME/work" worktree add --quiet --detach "$VALIDATOR" "$SHA"
printf 'uncommitted work of the Validator\n' > "$VALIDATOR/dirty.txt"
mkdir -p "$FACTORY_HOME/secrets"
printf "UAT_APP_SECRET='s3cr3t value'\n" > "$FACTORY_HOME/secrets/app.env"
chmod 600 "$FACTORY_HOME/secrets/app.env"
cat "$RUN_DIR/evidence/tc-4704-sha.txt"
```
**Then** the harness printed the three `exit=0` lines (verify: `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-4704-harness.txt"` prints `3`)  
**And** the worktree holds one uncommitted file (verify: `git -C "$FACTORY_HOME/work/lab-1/validator" status --porcelain` prints `?? dirty.txt`)  

**When** the Validator's steps start the app from a detached worktree of that SHA  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4704-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
export FACTORY_LAB_PORT_BASE=4100 FACTORY_LAB_DB=lab-1 FACTORY_LAB_PROJECT=lab-1
cd "$VALIDATOR"
git worktree add --quiet --detach .app "$SHA"
cd .app
set -a; . "$FACTORY_HOME/secrets/app.env"; set +a
lsof -ti tcp:$FACTORY_LAB_PORT_BASE-$((FACTORY_LAB_PORT_BASE+99)) | xargs -r kill
mkdir -p "../.runs/$SHA12"
sh start.sh > "../app-start-$SHA12.log" 2>&1 &
echo $! > "../.runs/$SHA12/app.pid"
for _ in $(seq 1 20); do
  test -s "$VALIDATOR/.app/app-env.txt" && break
  sleep 1
done
cp "$VALIDATOR/.app/app-env.txt" "$RUN_DIR/evidence/tc-4704-app-env.txt"
git -C "$VALIDATOR/.app" rev-parse HEAD > "$RUN_DIR/evidence/tc-4704-app-head.txt"
test -e "$VALIDATOR/.app/dirty.txt"; echo "dirty_in_app=$?" > "$RUN_DIR/evidence/tc-4704-dirty.exit"
cat "$RUN_DIR/evidence/tc-4704-app-env.txt" "$RUN_DIR/evidence/tc-4704-app-head.txt" \
    "$RUN_DIR/evidence/tc-4704-dirty.exit"
```
**Then** the app ran from the committed SHA — verify: `test "$(cat "$RUN_DIR/evidence/tc-4704-app-head.txt")" = "$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4704-sha.txt")"; echo $?` prints `0`  
**And** the uncommitted file is absent from the app's tree — verify: `cat "$RUN_DIR/evidence/tc-4704-dirty.exit"` prints `dirty_in_app=1`  
**And** the app saw the three Lab values and the secret — verify: `cat "$RUN_DIR/evidence/tc-4704-app-env.txt"` prints `PORT_BASE=4100`, `DB=lab-1`, `PROJECT=lab-1` and `SECRET=s3cr3t value`  
**And** the start command came from the SHA's own tree — verify: `git -C "$VALIDATOR/.app" show "$SHA:.factory-runtime/config/factory.toml"` prints `app_start_command = "sh start.sh"`  

**Cleanup**:
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
. "$HARNESS/env.sh"
SHA=$(sed -n 's/^sha=//p' "$RUN_DIR/evidence/tc-4704-sha.txt")
SHA12=$(printf '%s' "$SHA" | cut -c1-12)
VALIDATOR="$FACTORY_HOME/work/lab-1/validator"
kill "$(cat "$VALIDATOR/.runs/$SHA12/app.pid")" 2>/dev/null || true
git -C "$VALIDATOR" worktree remove --force .app 2>/dev/null || true
rm -rf "$VALIDATOR/.runs/$SHA12"
git -C "$VALIDATOR" worktree prune
rm -rf "$RUN_DIR/tc-4704-seed"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
