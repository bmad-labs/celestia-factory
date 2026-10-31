# TC-1.11-03: Two failed Agent lists open one health problem and keep every status

Proves Story 1.11 acceptance criterion 5 on a real runner: when `claude agents --json` does not answer,
the first tick keeps the last known status, the second opens health problem `claude-agents` in
`registry/health.json`, and no session is ended or resumed.

**Host / environment**: a scratch home `$FACTORY_HOME` on a short path, served by a runner started from a
scratch copy of the runtime whose `factory.toml` holds the required keys. No Factory-owned `claude` is
installed there, so the Agent list cannot answer — the failure the case needs. No real Claude Code turn
runs.

## Preconditions

```bash
export FACTORY_HOME="/tmp/cfuat-1103/home"
ln -sfn "$FACTORY_HOME" "$RUN_DIR/home-1103"
mkdir -p "$FACTORY_HOME/registry" "$RUN_DIR/evidence"
cp -R "$PROJECT_ROOT/runtime" "$RUN_DIR/runtime"
cp "$PROJECT_ROOT/installer/presets/python/quality.toml" "$RUN_DIR/runtime/config/quality.toml"
python3 - "$RUN_DIR/runtime/config/factory.toml" <<'PY'
import pathlib, re, sys
path = pathlib.Path(sys.argv[1])
text = path.read_text()
values = {
    "budget_usd_per_day": "20",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"uat-user"',
    "github_app_id": "123",
    "github_installation_id": "456",
    "board_project_number": "1",
}
for key, value in values.items():
    text, count = re.subn(rf"(?m)^{key}\s*=.*$", f"{key} = {value}", text)
    assert count == 1, key
path.write_text(text)
PY
```

- [ ] The scratch runtime is a full copy (verify: `test -f "$RUN_DIR/runtime/celestia/apps/runner_app.py"; echo $?` prints `0`)
- [ ] Its config loads and names the pin (verify: the check below prints `2.1.308`)  
  ```bash
  uv run --no-project --with jsonschema python - "$RUN_DIR/runtime" <<'PY'
  import sys
  from pathlib import Path
  sys.path.insert(0, sys.argv[1])
  from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
  from celestia.shared.config.load_config import load_config
  config = load_config(Path(sys.argv[1]) / "config", JsonschemaValidator())
  print(config.factory.claude_code_version)
  PY
  ```
- [ ] No Factory-owned `claude` is installed, so the Agent list fails (verify: `test -e "$FACTORY_HOME/../tools/claude/2.1.308/claude"; echo $?` prints `1`)
- [ ] The socket path fits a Unix socket (verify: `python3 -c 'import os; print(len(os.environ["FACTORY_HOME"] + "/registry/runner.sock"))'` prints `41`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.11-03: `claude-agents` opens on the second failure, statuses unchanged

**Priority**: High
**Design Ref**: `04-egress-api/claude-cli.md` "Answer handling" (`claude agents --json` fails); `modules/sessions/usecases/refresh_session_status_usecase.py` `_agents_failed`; `shared/domain/constants/timings.py` `AGENTS_FAILURES_BEFORE_PROBLEM`; `05-claude-code-integration/README.md` "the upgrade smoke test checks each"

**Given** one registered `po` session waits with status `idle`, its window and pid older than any crash — the block below seeds it:  
```bash
python3 - "$FACTORY_HOME/registry/sessions.json" <<'PY'
import json, sys
document = {"sessions": [{
    "agent_id": "po", "role": "po", "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "pid": 999999, "display_name": "Nahida", "window_id": "@99", "marker": "n-uat",
    "runtime_sha": "0" * 40, "started_at": "2020-01-01T00:00:00Z", "status": "idle",
    "compactions": 0, "compactions_unplanned": 0,
}], "updated_at": "2026-10-31T00:00:00Z"}
open(sys.argv[1], "w").write(json.dumps(document, indent=2) + "\n")
PY
```
**And** the entry reads `idle` before any tick — verify: `python3 -c 'import json,os; print([(s["agent_id"], s["status"]) for s in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]])'` prints `[('po', 'idle')]`  
**And** that Agent's history does not exist yet, so no session was ended — verify: `test -e "$FACTORY_HOME/gate/state/.factory/agents/po/sessions.jsonl"; echo $?` prints `1`  
**And** no health problem is recorded yet — verify: `test -e "$FACTORY_HOME/registry/health.json"; echo $?` prints `1`  

**When** the runner serves the home for two ticks (`RUNNER_TICK_INTERVAL` is 5 s)  
```bash
export FACTORY_HOME="${FACTORY_HOME:-/tmp/cfuat-1103/home}"
uv run --no-project "$RUN_DIR/runtime/celestia/apps/runner_app.py" \
  --home "$FACTORY_HOME" --repo acme/uat > "$RUN_DIR/evidence/tc-1103-runner.log" 2>&1 &
echo $! > "$RUN_DIR/evidence/tc-1103-runner.pid"
sleep 12
```

**Then** the second failure opened the health problem — verify: `python3 -c 'import json,os; print([p["key"] for p in json.load(open(os.environ["FACTORY_HOME"]+"/registry/health.json"))["problems"]])'` prints `['claude-agents']`  
**And** its message names the failing call — verify: `grep -c 'claude agents --json failed' "$FACTORY_HOME/registry/health.json"` prints `1`  
**And** every status was kept, so the entry still reads `idle` — verify: `python3 -c 'import json,os; print([(s["agent_id"], s["status"]) for s in json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]])'` prints `[('po', 'idle')]`  
**And** no session was ended or resumed — verify: `test -e "$FACTORY_HOME/gate/state/.factory/agents/po/sessions.jsonl"; echo $?` prints `1`, and `grep -c 'the resume was refused' "$RUN_DIR/evidence/tc-1103-runner.log" || true` prints `0`  
**And** the runner logged the failed call at least twice — verify: `grep -c 'claude agents --json failed' "$RUN_DIR/evidence/tc-1103-runner.log"` prints a number `>= 2`  
**And** the runner kept serving, so the socket answers — verify: `test -S "$FACTORY_HOME/registry/runner.sock"; echo $?` prints `0`  

**Cleanup**:
```bash
kill "$(cat "$RUN_DIR/evidence/tc-1103-runner.pid")" 2>/dev/null || true
sleep 1
rm -rf "$FACTORY_HOME" "$RUN_DIR/home-1103" "$RUN_DIR/runtime" "$RUN_DIR/tools"
rm -f "$RUN_DIR/evidence/tc-1103-runner.log" "$RUN_DIR/evidence/tc-1103-runner.pid"
```
