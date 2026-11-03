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
