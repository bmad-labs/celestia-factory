# TC-1.5-01: The runner mints an App installation token

Proves Story 1.5 acceptance criterion 1. With the App private key in the login keychain item
`celestia.<owner>-<name>.app-key`, the runner signs the App JWT with the standard library and mints one
installation token over HTTPS. It writes the token to `secrets/app-token` in mode `0600` and keeps the key in
memory only, so no file under the Factory home holds PEM key material. The renew-after-`401` path is not
observable without forcing GitHub to refuse a good token; it stays with the unit tests.

**Status**: Runnable. It needs a real GitHub repo the App is installed on and the App key in the login keychain,
which the agent must never print or copy. The agent runs it with the User's authorisation; the token is read only
through `GH_TOKEN="$(cat …)"` and never printed.

**Host / environment**: the User's Mac and login keychain; the product repo `bmad-labs/celestia-factory-test`
with the App installed; its Factory home at `~/.celestia/bmad-labs-celestia-factory-test`; the runtime installed
in the product repo at `$PRODUCT_ROOT/.factory-runtime`. Commands run from `$PRODUCT_ROOT`.

## Preconditions

- [ ] `uv`, `git`, `gh` and `node` are on `PATH` (verify: `command -v uv && command -v git && command -v gh && command -v node` prints four paths)
- [ ] The product repo's `origin` is `github.com/bmad-labs/celestia-factory-test` (verify: `git -C "$PRODUCT_ROOT" remote get-url origin`)
- [ ] The App key item exists under the name the code derives, `celestia.bmad-labs-celestia-factory-test.app-key`. The runner reads it; the agent never prints or copies its value, and proves it only by the token the assertions below read
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The Factory home is fresh, so no token and no identity cache are left by an earlier run (verify: `test ! -e "$FACTORY_HOME/secrets/app-token" && echo no-token` prints `no-token`)

---

### TC-1.5-01: One HTTPS call leaves a `0600` token file and no key on disk

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Common rules" Token row; `04-egress-api/macos-host.md` "App private key" row; `01-project-structure/shared-domain.md` `AppTokenApi` row; code `GitHubAppTokenApi.renew` (`runtime/celestia/shared/api/impl/github_app_token_api.py:68`) and `_write_private` (`:152`)

**Given** a fresh Factory home and no token file yet — verify: `test ! -e "$FACTORY_HOME/secrets/app-token" && echo no-token` prints `no-token`  
**And** the runner is not running for this home — verify: `test ! -S "$FACTORY_HOME/registry/runner.sock" && echo down` prints `down`  

**When** the User runs `celestia start` on the product's Blueprint  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
cd "$PRODUCT_ROOT"
uv run --no-project "$PRODUCT_ROOT/.factory-runtime/celestia/apps/cli_app.py" start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-start.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-start.out"
```

**Then** the token file exists in mode `0600`, inside a `0700` folder — verify: `stat -f '%Lp' "$FACTORY_HOME/secrets/app-token" "$FACTORY_HOME/secrets"` prints `600` then `700`  
**And** it holds an installation token, not a JWT — verify: `grep -c '^ghs_' "$FACTORY_HOME/secrets/app-token"` prints `1`  
**And** the token acts as the App on the product repo — verify: `GH_TOKEN="$(cat "$FACTORY_HOME/secrets/app-token")" gh api "repos/bmad-labs/celestia-factory-test" --jq .full_name` prints `bmad-labs/celestia-factory-test`  
**And** no file under the Factory home holds key material — verify: `grep -rl -e 'BEGIN RSA PRIVATE KEY' -e 'BEGIN PRIVATE KEY' "$FACTORY_HOME"` prints nothing  
**And** the App identity cache holds no secret — verify: `python3 -c 'import json,sys; print(sorted(json.load(open(sys.argv[1]))))' "$FACTORY_HOME/registry/app-identity.json"` prints `['bot_user_id', 'slug']`  

**Cleanup**: none. The Factory stays up for the live cases that follow; `celestia stop` at the end of the run.

---

### TC-1.5-01b: The token timer replaces the token after 55 minutes

**Priority**: Low
**Design Ref**: `04-egress-api/github.md` "Common rules" Token row ("Renewed at 55 min"); `01-project-structure/configuration.md` "App token renewal" row; code `GitHubAppTokenApi.current` (`runtime/celestia/shared/api/impl/github_app_token_api.py:61`), `APP_TOKEN_RENEWAL_INTERVAL` (`runtime/celestia/shared/domain/constants/timings.py`)

Not run: it needs a 55-minute wait. The renew path is covered by the unit tests.

**Given** the runner of TC-1.5-01 still serves the home and one token is on disk  
**When** the `token` timer fires, 55 minutes after the runner started  
**Then** the file holds a different token, still mode `0600`, and it still acts as the App  

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion of TC-1.5-01, from the one real start of the run:

- `stat` printed `600` for `secrets/app-token` and `700` for `secrets`.
- `grep -c '^ghs_'` printed `1`.
- `GH_TOKEN="$(cat …)" gh api repos/bmad-labs/celestia-factory-test` printed `bmad-labs/celestia-factory-test`.
- The PEM search printed nothing (`evidence/tc-1501-pem.txt` is empty).
- `registry/app-identity.json` holds exactly `['bot_user_id', 'slug']`.

Evidence: `evidence/tc-1501-token.txt`, `evidence/tc-1501-pem.txt`, `evidence/tc-start.out`.
