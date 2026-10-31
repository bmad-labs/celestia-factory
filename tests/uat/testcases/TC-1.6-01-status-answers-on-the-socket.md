# TC-1.6-01: `celestia status` answers from the runner socket

Proves Story 1.6 acceptance criteria 2 and 4. The runner serves `registry/runner.sock` in mode `0600` on a scratch
Factory home. `celestia status` reaches it, prints one plain summary line and exits 0; with `--json` it prints the
response object instead.

**Host / environment**: scratch Factory home at `/tmp/cfuat-tc-1-6-01/home`, served by the runner started by hand;
a scratch product repo installed at `$RUN_DIR/product-1-6-01` with the required settings filled, so the runner has
no health problem. No GitHub, no keychain, no tmux. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv` and `node` are on `PATH` (verify: `command -v uv && command -v node` prints two paths)
- [ ] The installer and the runtime tree ship with the package (verify: `test -f "$PROJECT_ROOT/installer/cli.mjs" && test -f "$PROJECT_ROOT/runtime/celestia/apps/runner_app.py" && echo package` prints `package`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home or socket is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-6-01 && echo clean` prints `clean`)

---

### TC-1.6-01: The plain summary is one line and the exit is 0

**Priority**: Critical
**Design Ref**: `03-ingress-api/runner-socket.md` Address, Framing and Result rows; `03-ingress-api/rpc/control.status.md` Result; `01-project-structure/error-codes.md` `EXIT_CODES`; code `plain_summary` (`runtime/celestia/shared/transports/cli/runner_commands.py:100`), socket mode in `RpcServer.start` (`runtime/celestia/shared/transports/rpc/rpc_server.py:81`)

**Given** a scratch product repo with every required setting filled — verify: the block prints `up`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-6-01/home"
export PRODUCT="$RUN_DIR/product-1-6-01"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-6-01-install.out" 2>&1 )
config="$PRODUCT/.factory-runtime/config/factory.toml"
sed -i '' -E \
  -e 's/^budget_usd_per_day = ""/budget_usd_per_day = 25.0/' \
  -e 's|^user_priorities_path = ""|user_priorities_path = "docs/priorities.md"|' \
  -e 's/^user_github_login = ""/user_github_login = "tannt"/' \
  -e 's/^github_app_id = ""/github_app_id = 123456/' \
  -e 's/^github_installation_id = ""/github_installation_id = 7890123/' \
  -e 's/^board_project_number = ""/board_project_number = 4/' \
  "$config"
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1-6-01-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-6-01-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** the socket is mode `0600` — verify: `stat -f '%Lp' "$FACTORY_HOME/registry/runner.sock"` prints `600`  
**And** no Agent session is registered, so nothing runs yet — verify: `python3 -c 'import json,os,sys; p=sys.argv[1]; print(len(json.load(open(p))) if os.path.exists(p) else 0)' "$FACTORY_HOME/registry/sessions.json"` prints `0`  

**When** the User runs `celestia status`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" status \
  > "$RUN_DIR/evidence/tc-1-6-01.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-01.out"
```

**Then** the CLI exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-6-01.out"` prints `exit=0`  
**And** stdout is the plain summary, one line, with no object — verify: `test "$(wc -l < "$RUN_DIR/evidence/tc-1-6-01.out")" -eq 2 && echo plain` prints `plain`  
**And** the summary names what the Factory does — verify: `grep -Fc 'Running. No Agent runs yet.' "$RUN_DIR/evidence/tc-1-6-01.out"` prints `1`  
**And** no timer has failed three runs in a row yet, so the summary says so — verify: `grep -Fc 'No health problem.' "$RUN_DIR/evidence/tc-1-6-01.out"` prints `1`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-6-01-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-6-01 "$RUN_DIR/product-1-6-01"
rm -f "$RUN_DIR/evidence/tc-1-6-01.out" "$RUN_DIR/evidence/tc-1-6-01-install.out" \
  "$RUN_DIR/evidence/tc-1-6-01-runner.log" "$RUN_DIR/evidence/tc-1-6-01-runner.pid"
```

---

### TC-1.6-01b: `--json` prints the response object

**Priority**: High
**Design Ref**: `03-ingress-api/_response.schema.json`; `03-ingress-api/rpc/control.status.md` "Status" example; code `main` (`runtime/celestia/apps/cli_app.py:183`)

**Given** the runner of TC-1.6-01 serves the home — verify: `test -S "$FACTORY_HOME/registry/runner.sock" && echo up` prints `up`  
**And** the socket is mode `0600` — verify: `stat -f '%Lp' "$FACTORY_HOME/registry/runner.sock"` prints `600`  

**When** the User runs `celestia status --json`  
```bash
uv run --no-project "$PRODUCT/.factory-runtime/celestia/apps/cli_app.py" status --json \
  > "$RUN_DIR/evidence/tc-1-6-01b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-01b.out"
```

**Then** the CLI exits 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-6-01b.out"` prints `exit=0`  
**And** stdout is one response object with the status shape — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(d["status"], d["code"], d["message"], sorted(k for k in d["data"] if k in {"state", "summary"}))' "$RUN_DIR/evidence/tc-1-6-01b.out"` prints `ok CF000 Done ['state', 'summary']`  
**And** `data.state` is `running` and `agents` is empty — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline())["data"]; print(d["state"], d["agents"], d["open_escalations"])' "$RUN_DIR/evidence/tc-1-6-01b.out"` prints `running [] 0`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-6-01-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-6-01 "$RUN_DIR/product-1-6-01"
rm -f "$RUN_DIR/evidence/tc-1-6-01b.out" "$RUN_DIR/evidence/tc-1-6-01.out" \
  "$RUN_DIR/evidence/tc-1-6-01-install.out" "$RUN_DIR/evidence/tc-1-6-01-runner.log" \
  "$RUN_DIR/evidence/tc-1-6-01-runner.pid"
```
