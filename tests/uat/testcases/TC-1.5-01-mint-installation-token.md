# TC-1.5-01: The runner mints an App installation token

Proves Story 1.5 acceptance criterion 1. With the App private key in keychain item
`celestia.celestia-uat-sandbox.app-key`, the runner signs the App JWT with the standard library and mints one
installation token over HTTPS. It writes the token to `secrets/app-token` in mode `0600` and keeps the key in
memory only, so no file under the Factory home holds PEM key material. The renew-after-`401` path is not
observable without forcing GitHub to refuse a good token; it stays with the unit tests.

**Status**: BLOCKED — needs the User's GitHub App: its private key in the login keychain, and one scratch GitHub
repo with the App installed. The agent must not read or write the User's keychain. The User runs both scenarios.

**Host / environment**: the User's Mac and login keychain; scratch GitHub repo `celestia-uat/sandbox`; a scratch
Factory home at `/tmp/cfuat-tc-1-5-01/home` served by the runner; a scratch product repo installed at
`$RUN_DIR/product-1-5-01` with real App ids. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv`, `git`, `gh` and `node` are on `PATH` (verify: `command -v uv && command -v git && command -v gh && command -v node` prints four paths)
- [ ] The App private key is in the keychain under account `123456` (verify: `security find-generic-password -s celestia.celestia-uat-sandbox.app-key -a 123456 > /dev/null && echo item` prints `item`)
- [ ] The App is installed on `celestia-uat/sandbox` (verify: `gh api repos/celestia-uat/sandbox --jq .full_name` prints `celestia-uat/sandbox`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-5-01 && echo clean` prints `clean`)

---

### TC-1.5-01: One HTTPS call leaves a `0600` token file and no key on disk

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Common rules" Token row; `04-egress-api/macos-host.md` "App private key" row; `01-project-structure/shared-domain.md` `AppTokenApi` row; code `GitHubAppTokenApi.renew` (`runtime/celestia/shared/api/impl/github_app_token_api.py:68`) and `_write_private` (`:152`)

**Given** a scratch product repo whose config names the real App and installation — verify: the block prints `2`  
```bash
export UAT_OWNER=celestia-uat
export UAT_NAME=sandbox
export UAT_SLUG="$UAT_OWNER-$UAT_NAME"
export FACTORY_HOME="/tmp/cfuat-tc-1-5-01/home"
export PRODUCT="$RUN_DIR/product-1-5-01"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-5-01-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
grep -cE '^github_app_id = 123456$|^github_installation_id = 7890123$' "$config"
```
**And** no token file exists yet — verify: `test ! -e "$FACTORY_HOME/secrets/app-token" && echo no-token` prints `no-token`  
**And** the runner is not running for this home — verify: `test ! -S "$FACTORY_HOME/registry/runner.sock" && echo down` prints `down`  

**When** the User starts the runner and waits for the first `loop` to clone the repo  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo "$UAT_OWNER/$UAT_NAME" \
  > "$RUN_DIR/evidence/tc-1-5-01-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-5-01-runner.pid"
for _ in $(seq 1 700); do test -s "$FACTORY_HOME/secrets/app-token" && break; sleep 0.5; done
```

**Then** the token file exists in mode `0600`, inside a `0700` folder — verify: `stat -f '%Lp' "$FACTORY_HOME/secrets/app-token" "$FACTORY_HOME/secrets"` prints `600` then `700`  
**And** it holds an installation token, not a JWT — verify: `grep -c '^ghs_' "$FACTORY_HOME/secrets/app-token"` prints `1`  
**And** the token acts as the App on the scratch repo — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/$UAT_OWNER/$UAT_NAME" --jq .full_name` prints `celestia-uat/sandbox`  
**And** no file under the Factory home holds key material — verify: `grep -rl -e 'BEGIN RSA PRIVATE KEY' -e 'BEGIN PRIVATE KEY' "$FACTORY_HOME"` prints nothing  
**And** the App identity cache holds no secret — verify: `python3 -c 'import json,sys; print(sorted(json.load(open(sys.argv[1]))))' "$FACTORY_HOME/registry/app-identity.json"` prints `['bot_user_id', 'slug']`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-5-01-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-5-01 "$RUN_DIR/product-1-5-01"
rm -f "$RUN_DIR/evidence/tc-1-5-01-install.out" "$RUN_DIR/evidence/tc-1-5-01-runner.log" "$RUN_DIR/evidence/tc-1-5-01-runner.pid"
```

---

### TC-1.5-01b: The token timer replaces the token after 55 minutes

**Priority**: Low
**Design Ref**: `04-egress-api/github.md` "Common rules" Token row ("Renewed at 55 min"); `01-project-structure/configuration.md` "App token renewal" row; code `GitHubAppTokenApi.current` (`runtime/celestia/shared/api/impl/github_app_token_api.py:61`), `APP_TOKEN_RENEWAL_INTERVAL` (`runtime/celestia/shared/domain/constants/timings.py`)

**Given** the runner of TC-1.5-01 still serves the home and one token is on disk — verify: `stat -f '%Lp' "$FACTORY_HOME/secrets/app-token"` prints `600`  
**And** its current value is recorded — verify: `shasum -a 256 "$FACTORY_HOME/secrets/app-token" > "$RUN_DIR/evidence/tc-1-5-01b-before.txt" && cat "$RUN_DIR/evidence/tc-1-5-01b-before.txt"` prints one hash  

**When** the `token` timer fires, 55 minutes after the runner started  
```bash
sleep 3330
shasum -a 256 "$FACTORY_HOME/secrets/app-token" > "$RUN_DIR/evidence/tc-1-5-01b-after.txt"
```

**Then** the file holds a different token — verify: `grep -vcF -f "$RUN_DIR/evidence/tc-1-5-01b-before.txt" "$RUN_DIR/evidence/tc-1-5-01b-after.txt"` prints `1`  
**And** the new file is still mode `0600` — verify: `stat -f '%Lp' "$FACTORY_HOME/secrets/app-token"` prints `600`  
**And** the new token still acts as the App — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/$UAT_OWNER/$UAT_NAME" --jq .full_name` prints `celestia-uat/sandbox`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-5-01-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-5-01 "$RUN_DIR/product-1-5-01"
rm -f "$RUN_DIR/evidence/tc-1-5-01b-before.txt" "$RUN_DIR/evidence/tc-1-5-01b-after.txt" \
  "$RUN_DIR/evidence/tc-1-5-01-install.out" "$RUN_DIR/evidence/tc-1-5-01-runner.log" "$RUN_DIR/evidence/tc-1-5-01-runner.pid"
```
