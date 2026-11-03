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
