# TC-1.15-01: The status line writes one reading and prints one line

Proves Story 1.15 acceptance criterion 1 on the real `celestia-statusline` shim: a status-line JSON
from Claude Code writes `meter/<session_id>.json` atomically and prints
`<display name> · $<cost> · ctx <%> · 5h <%>`; text that is not JSON prints `—` and writes nothing.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-04`).

**Host / environment**: a scratch Factory home on a short path with one registered session, and the
real shim `$FACTORY_HOME/bin/celestia-statusline` that `control.start` writes. No runner, no Claude
Code turn, no network: the status line reads its input on stdin and writes one file.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout, and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)
- [ ] `$FACTORY_HOME/meter/` holds no reading yet (verify: `ls "$FACTORY_HOME/meter" 2>/dev/null | wc -l` prints `0`)
- [ ] One session is registered with display name `Albedo` (verify: `python3 -c 'import json,os; print(json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"][0]["display_name"])'` prints `Albedo`)
- [ ] The shim exists and is executable (verify: `test -x "$FACTORY_HOME/bin/celestia-statusline"` exits 0)

---

### TC-1.15-01: A reading is written, a bad input is not

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/status-line.md` (fields read, answer handling);
`05-claude-code-integration/meter.schema.json`; `ARCHITECTURE-SPINE.md` AD-13 "Meter"

**Given** Claude Code sends the status JSON of the registered session  
**When** the status line runs with that JSON on stdin  
```bash
cat > "$RUN_DIR/evidence/tc-1501-input.json" <<JSON
{"session_id": "$SESSION_ID", "model": {"id": "claude-sonnet-5-5"},
 "cost": {"total_cost_usd": 3.41}, "context_window": {"used_percentage": 22},
 "rate_limits": {"five_hour": {"used_percentage": 37.5, "resets_at": 1793635200},
                 "seven_day": {"used_percentage": 41.2, "resets_at": 1793980800}},
 "prompt_cache": {"cache_write_tokens": 18200, "recache_tokens_if_cold": 900}}
JSON
FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia-statusline" \
  < "$RUN_DIR/evidence/tc-1501-input.json" > "$RUN_DIR/evidence/tc-1501-line.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1501-line.txt"
```  
**Then** it exits 0 and prints one line — verify: `cat "$RUN_DIR/evidence/tc-1501-line.txt"` prints `Albedo · $3.41 · ctx 22 · 5h 37.5` and `exit=0`  
**And** it wrote one reading named after the session — verify: `ls "$FACTORY_HOME/meter"` prints `$SESSION_ID.json`  
**And** the reading holds the six fields the runner reads — verify: `python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d["session_id"], d["cost_usd"], d["model"], d["context_used_pct"], d["five_hour"]["used_pct"], d["cache_write_tokens"])' "$FACTORY_HOME/meter/$SESSION_ID.json"` prints `<SESSION_ID> 3.41 claude-sonnet-5-5 22.0 37.5 18200`  
**And** it left no temporary file behind — verify: `ls "$FACTORY_HOME/meter" | grep -c tmp` prints `0`  

**When** Claude Code sends text that is not JSON  
```bash
printf 'not json' | FACTORY_HOME="$FACTORY_HOME" "$FACTORY_HOME/bin/celestia-statusline" \
  > "$RUN_DIR/evidence/tc-1501-bad.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-1501-bad.txt"
```  
**Then** it prints only the dash — verify: `head -1 "$RUN_DIR/evidence/tc-1501-bad.txt"` prints `—`  
**And** it wrote nothing — verify: `ls "$FACTORY_HOME/meter"` still prints only `$SESSION_ID.json`  

**When** a second refresh of the same session arrives with a new cost  
**Then** the one file is replaced, not added — verify: `ls "$FACTORY_HOME/meter" | wc -l` prints `1` and the `cost_usd` of the file is the new one  

**Cleanup**:
```bash
rm -rf "$FACTORY_HOME/meter"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-04/summary.md`.
