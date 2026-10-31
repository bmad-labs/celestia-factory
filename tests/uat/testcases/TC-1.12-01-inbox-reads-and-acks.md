# TC-1.12-01: `celestia inbox` returns and acks the waiting items

Proves Story 1.12 acceptance criterion 1. An Agent inside a Factory session runs `celestia inbox`; the
runner returns the two unacked items and appends one `inbox.acked` naming both.

**Host / environment**: scratch Factory home under `$RUN_DIR/home`, served by the runner; one registered
session `po` whose shell pane is `$WINDOW_ID`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The session is registered and its pane is alive (verify: `tmux -L celestia list-windows -t factory -F '#{window_id} #{pane_pid}' | grep "^$WINDOW_ID "`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] Two unacked `inbox.item` records wait for `po` (verify: `grep -c '"kind":"inbox.item"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints `2`)
- [ ] No `inbox.acked` was written yet (verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints nothing or `0`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-01: Two items are returned and acked in one read

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.inbox.md` Result; `02-factory-records/inbox.item.md`; `inbox.acked.md`

**Given** two unacked items wait for `po`, one `help` and one `help-reply` — verify: `grep -o '"summary":"[^"]*"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" | head -2`  
**And** no `inbox.acked` was written yet — verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl" || true` prints `0`  

**When** the Agent runs `celestia inbox` inside its pane  
```bash
cat > "$RUN_DIR/tc-01.sh" <<'SH'
. "$RUN_DIR/harness.env"
"$FACTORY_HOME/bin/celestia" inbox > "$RUN_DIR/evidence/tc-01.json" 2> "$RUN_DIR/evidence/tc-01.err"
echo "exit=$?" >> "$RUN_DIR/evidence/tc-01.json"
SH
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-01.sh" Enter
```

**Then** the CLI exits 0 and prints the response object — verify: `python3 -c 'import json,sys; lines=open(sys.argv[1]).read().splitlines(); doc=json.loads(lines[0]); print(doc["status"], doc["message"], len(doc["data"]["items"]), lines[1])' "$RUN_DIR/evidence/tc-01.json"` prints `ok Done 2 exit=0`  
**And** the two summaries are the seeded ones — verify: `python3 -c 'import json,sys; print([i["summary"] for i in json.loads(open(sys.argv[1]).read().splitlines()[0])["data"]["items"]])' "$RUN_DIR/evidence/tc-01.json"` prints `['The Delivery Manager asks about the board.', 'Sucrose answered your question about the test database.']`  
**And** one `inbox.acked` names both item ids — verify: the check below prints `2 1 True`  
```bash
PYTHONPATH="$PROJECT_ROOT/runtime" python3 -c '
import json, os
from pathlib import Path
log = Path(os.environ["FACTORY_HOME"]) / "gate/state/.factory/agents/po/inbox.jsonl"
records = [json.loads(line) for line in log.read_text().splitlines()]
items = [r["id"] for r in records if r["kind"] == "inbox.item"]
acks = [r for r in records if r["kind"] == "inbox.acked"]
print(len(items), len(acks), acks[0]["items"] == items)
'
```

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-01.sh"
```
