# TC-1.6-03: The socket answers protocol faults and binds the caller

Proves Story 1.6 acceptance criteria 2 and 3. A raw client writes one JSON line per connection to
`registry/runner.sock`. An unknown method and a malformed line come back as JSON-RPC `error` (`-32601`, `-32700`).
A caller outside every registered Factory session is the User: `control.*` answers, any Agent method is refused
with `CF207` in `result`.

**Host / environment**: scratch Factory home at `/tmp/cfuat-tc-1-6-03/home`, served by the runner started by hand;
a scratch product repo installed at `$RUN_DIR/product-1-6-03` with the required settings filled; no session in
`registry/sessions.json`. No GitHub, no keychain, no tmux. Commands run from `$PROJECT_ROOT`.

## Preconditions

- [ ] `uv` and `node` are on `PATH` (verify: `command -v uv && command -v node` prints two paths)
- [ ] `python3` is on `PATH` (verify: `command -v python3` prints an absolute path)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)
- [ ] No Factory home or socket is left by an earlier run (verify: `test ! -e /tmp/cfuat-tc-1-6-03 && echo clean` prints `clean`)

---

### TC-1.6-03: Unknown methods and bad lines are protocol errors, not results

**Priority**: High
**Design Ref**: `03-ingress-api/runner-socket.md` Framing and Result rows; `03-ingress-api/README.md` "Identity and response shape"; code `_answer` (`runtime/celestia/shared/transports/rpc/rpc_server.py:126`) and `_refusal` (`:178`)

**Given** the runner serves the scratch home — verify: the block prints `up`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-6-03/home"
export PRODUCT="$RUN_DIR/product-1-6-03"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-6-03-install.out" 2>&1 )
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
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1-6-03-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-6-03-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** the socket is mode `0600` — verify: `stat -f '%Lp' "$FACTORY_HOME/registry/runner.sock"` prints `600`  

**When** a raw client sends one unknown method and one malformed line  
```bash
cat > "$RUN_DIR/tc-1-6-03a.py" <<'PY'
import json
import os
import socket
import sys


def call(line: str) -> dict:
    path = os.path.join(os.environ["FACTORY_HOME"], "registry", "runner.sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(path)
        connection.sendall(line.encode("utf-8") + b"\n")
        data = b""
        while b"\n" not in data:
            chunk = connection.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data.split(b"\n", 1)[0])


for line in sys.argv[1:]:
    print(json.dumps(call(line)))
PY
python3 "$RUN_DIR/tc-1-6-03a.py" \
  '{"jsonrpc":"2.0","id":1,"method":"control.nope","params":{}}' \
  '{x' > "$RUN_DIR/evidence/tc-1-6-03a.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-03a.out"
```

**Then** the client got both answers and exited 0 — verify: `tail -1 "$RUN_DIR/evidence/tc-1-6-03a.out"` prints `exit=0`  
**And** the unknown method is `error -32601`, with no `result` — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(d["error"]["code"], "result" in d)' "$RUN_DIR/evidence/tc-1-6-03a.out"` prints `-32601 False`  
**And** the malformed line is `error -32700`, with `id` null — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readlines()[1]); print(d["error"]["code"], d["id"])' "$RUN_DIR/evidence/tc-1-6-03a.out"` prints `-32700 None`  
**And** the runner is still up after both faults — verify: `test -S "$FACTORY_HOME/registry/runner.sock" && echo up` prints `up`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-6-03-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-6-03 "$RUN_DIR/product-1-6-03"
rm -f "$RUN_DIR/tc-1-6-03a.py" "$RUN_DIR/tc-1-6-03b.py" "$RUN_DIR/evidence/tc-1-6-03a.out" \
  "$RUN_DIR/evidence/tc-1-6-03b.out" "$RUN_DIR/evidence/tc-1-6-03-install.out" \
  "$RUN_DIR/evidence/tc-1-6-03-runner.log" "$RUN_DIR/evidence/tc-1-6-03-runner.pid"
```

---

### TC-1.6-03b: The User reaches `control.*` and is refused on an Agent method

**Priority**: Critical
**Design Ref**: `03-ingress-api/runner-socket.md` Callers and Binding rows; `01-project-structure/error-codes.md` `CF201` and `CF207` rows; code `bind_caller` (`runtime/celestia/shared/domain/rules/bind_caller.py:7`)

**Given** a scratch home with the runner up — verify: the block prints `up`  
```bash
export FACTORY_HOME="/tmp/cfuat-tc-1-6-03/home"
export PRODUCT="$RUN_DIR/product-1-6-03"
mkdir -p "$FACTORY_HOME"
mkdir -p "$PRODUCT"
( cd "$PRODUCT" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack python > "$RUN_DIR/evidence/tc-1-6-03b-install.out" 2>&1 )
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
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1-6-03b-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1-6-03b-runner.pid"
for _ in $(seq 1 600); do test -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
test -S "$FACTORY_HOME/registry/runner.sock" && echo up
```
**And** no session is registered, so this shell binds as the User — verify: `python3 -c 'import json,os,sys; p=sys.argv[1]; print(len(json.load(open(p))) if os.path.exists(p) else 0)' "$FACTORY_HOME/registry/sessions.json"` prints `0`  

**When** the raw client calls `agent.inbox`, then `control.status`  
```bash
cat > "$RUN_DIR/tc-1-6-03b.py" <<'PY'
import json
import os
import socket
import sys


def call(line: str) -> dict:
    path = os.path.join(os.environ["FACTORY_HOME"], "registry", "runner.sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(path)
        connection.sendall(line.encode("utf-8") + b"\n")
        data = b""
        while b"\n" not in data:
            chunk = connection.recv(65536)
            if not chunk:
                break
            data += chunk
    return json.loads(data.split(b"\n", 1)[0])


for line in sys.argv[1:]:
    print(json.dumps(call(line)))
PY
python3 "$RUN_DIR/tc-1-6-03b.py" \
  '{"jsonrpc":"2.0","id":5,"method":"agent.inbox","params":{}}' \
  '{"jsonrpc":"2.0","id":6,"method":"control.status","params":{}}' \
  > "$RUN_DIR/evidence/tc-1-6-03b.out" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1-6-03b.out"
```

**Then** the Agent method is refused in `result`, not in `error` — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readline()); print(d["result"]["status"], d["result"]["code"], "error" in d)' "$RUN_DIR/evidence/tc-1-6-03b.out"` prints `refused CF207 False`  
**And** the refusal says the process is outside a Factory session — verify: `grep -Fc 'not inside a session the Factory runner started' "$RUN_DIR/evidence/tc-1-6-03b.out"` prints `1`  
**And** `control.status` answers for the same caller — verify: `python3 -c 'import json,sys; d=json.loads(open(sys.argv[1]).readlines()[1]); print(d["result"]["status"], d["result"]["code"], d["result"]["data"]["state"])' "$RUN_DIR/evidence/tc-1-6-03b.out"` prints `ok CF000 running`  
**And** no inbox item was read — verify: `test ! -e "$FACTORY_HOME/gate/state/.factory" && echo untouched` prints `untouched`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1-6-03b-runner.pid")" 2>/dev/null || true
for _ in $(seq 1 100); do test ! -S "$FACTORY_HOME/registry/runner.sock" && break; sleep 0.1; done
rm -rf /tmp/cfuat-tc-1-6-03 "$RUN_DIR/product-1-6-03"
rm -f "$RUN_DIR/tc-1-6-03a.py" "$RUN_DIR/tc-1-6-03b.py" "$RUN_DIR/evidence/tc-1-6-03a.out" \
  "$RUN_DIR/evidence/tc-1-6-03b.out" "$RUN_DIR/evidence/tc-1-6-03-install.out" \
  "$RUN_DIR/evidence/tc-1-6-03b-install.out" "$RUN_DIR/evidence/tc-1-6-03-runner.log" \
  "$RUN_DIR/evidence/tc-1-6-03b-runner.log" "$RUN_DIR/evidence/tc-1-6-03-runner.pid" \
  "$RUN_DIR/evidence/tc-1-6-03b-runner.pid"
```
