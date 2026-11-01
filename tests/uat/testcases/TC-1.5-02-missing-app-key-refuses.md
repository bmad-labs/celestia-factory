# TC-1.5-02: A missing App key refuses the token mint with CF604

Proves Story 1.5 acceptance criterion 2. The keychain holds no item `celestia.<slug>.app-key`, so the first call
that needs a token refuses with `CF604` and the message names the item. `celestia start` stops there: no token
file, no `gate/` clone.

**Status**: Runnable. The case needs no keychain change and no second App: it starts a runner on a scratch home
whose `--repo` slug is one the login keychain has no item for, so the same production code path reads a missing
keychain item. The agent never prints a keychain value.

**Host / environment**: the User's Mac and login keychain; a scratch Factory home at
`~/.celestia/bmad-labs-celestia-factory-test-nokey` served by the runner of `$PRODUCT_ROOT/.factory-runtime`; the
real product repo `bmad-labs/celestia-factory-test` as the working folder, so the Blueprint check and the Claude
Code pin are the real ones. Commands run from `$PRODUCT_ROOT`.

## Preconditions

- [ ] `uv` and `git` are on `PATH` (verify: `command -v uv && command -v git` prints two paths)
- [ ] The keychain holds no App-key item for the scratch slug (verify: `test -z "$(security find-generic-password -s celestia.bmad-labs-celestia-factory-test-nokey.app-key -w 2>/dev/null)" && echo no-item` prints `no-item`; the agent checks the exit status only, never a value)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No scratch home is left by an earlier run (verify: `test ! -e "$SCRATCH_HOME" && echo clean` prints `clean`)
- [ ] The pinned Claude Code is installed and has passed its smoke test, so the start reaches the git step (verify: `"$HOME/.celestia/tools/claude/2.1.308/claude" --version | cut -d' ' -f1` prints `2.1.308`)

---

### TC-1.5-02: The refusal names the keychain item and nothing is cloned

**Priority**: High
**Design Ref**: `01-project-structure/error-codes.md` `CF604 CONFIG_MISSING` row; `04-egress-api/macos-host.md` "App private key" row; `04-egress-api/git.md` "Sync staging" row; code `GitHubAppTokenApi._jwt` (`runtime/celestia/shared/api/impl/github_app_token_api.py:101`)

**Given** a Blueprint with the four required parts on the product repo's `main` — verify: `ls "$BLUEPRINT"/{intent,prds,architecture,design}` prints four folders  
**And** a scratch home with no App-key item behind it — verify: the block prints `up` then `no-token`  
```bash
export BLUEPRINT=".ai-aftifacts/planning-artifacts"
export SCRATCH_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test-nokey"
cd "$PRODUCT_ROOT"
mkdir -p "$SCRATCH_HOME"
uv run --no-project .factory-runtime/celestia/apps/runner_app.py \
  --home "$SCRATCH_HOME" --repo "bmad-labs/celestia-factory-test-nokey" \
  > "$RUN_DIR/evidence/tc-1502-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1502-runner.pid"
for _ in $(seq 1 600); do test -S "$SCRATCH_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$SCRATCH_HOME/registry/runner.sock" && echo up
test ! -e "$SCRATCH_HOME/secrets/app-token" && echo no-token
```
**And** no clone exists yet — verify: `test ! -e "$SCRATCH_HOME/gate/.git" && echo no-gate` prints `no-gate`  

**When** the User runs `celestia start` on that Blueprint, against the scratch home  
```bash
FACTORY_HOME="$SCRATCH_HOME" uv run --no-project .factory-runtime/celestia/apps/cli_app.py start "$BLUEPRINT" \
  > "$RUN_DIR/evidence/tc-1502.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1502.out"
```

**Then** the start is refused with exit 3 — verify: `tail -1 "$RUN_DIR/evidence/tc-1502.out"` prints `exit=3`  
**And** the message names the missing keychain item — verify: `grep -Fc 'keychain item celestia.bmad-labs-celestia-factory-test-nokey.app-key is missing' "$RUN_DIR/evidence/tc-1502.out"` prints `1`  
**And** no token file was written — verify: `test ! -e "$SCRATCH_HOME/secrets/app-token" && echo no-token` prints `no-token`  
**And** nothing was cloned — verify: `test ! -e "$SCRATCH_HOME/gate/.git" && test ! -e "$SCRATCH_HOME/work" && echo nothing-cloned` prints `nothing-cloned`  
**And** the refusal is `CF604`, not another code — verify: `FACTORY_HOME="$SCRATCH_HOME" uv run --no-project .factory-runtime/celestia/apps/cli_app.py start "$BLUEPRINT" --json | python3 -c 'import json,sys; d=json.load(sys.stdin); print(d["status"], d["code"])'` prints `refused CF604`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1502-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$SCRATCH_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf "$SCRATCH_HOME"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on every assertion:

- `start` printed `keychain item celestia.bmad-labs-celestia-factory-test-nokey.app-key is missing`, `exit=3`.
- `--json` answered `{"status": "refused", "code": "CF604", …}`.
- No `secrets/app-token`, no `gate/.git`, no `work/`.

Two corrections to this case, from the run:

- The original precondition read the keychain for the App's own account. The item a missing key can be proven
  with is the one the code derives from the runner's `--repo` slug, so the case now uses a scratch slug that the
  keychain does not hold. No keychain item is created, read or printed.
- The original "nothing was cloned" check was `test ! -e "$FACTORY_HOME/gate"`. The runner's `tick` writes a
  `budget.json` snapshot, which creates `gate/state/.factory/` within one tick of the socket coming up. The check
  now names the clone itself, `gate/.git`, and `work/`.

Evidence: `evidence/tc-1502.out`, `evidence/tc-1502.json`, `evidence/tc-1502-checks.txt`,
`evidence/tc-1502-runner.log`.
