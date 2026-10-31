# TC-1.15-03: A plan rate limit pauses every Agent and the reset resumes them

Proves Story 1.15 acceptance criteria 4 and 5 on the real runner and the real hook: a `StopFailure`
hook with `rate_limit` pauses the Factory until the earliest `resets_at`, never treats it as a crash,
and the meter pass resumes the Agents after the reset.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-04`).

**Host / environment**: a scratch Factory home on a short path served by the real runner, one
registered session whose pid is a tmux pane shell on the Factory's private server `-L celestia`, the
real `celestia-hook` shim, and a meter reading that reports the plan window. No GitHub, no keychain,
no real Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] One session is registered as `po` with the pid of a live tmux pane (verify: `python3 -c 'import json,os; print(json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"][0]["pid"])'` prints `$PANE_PID`, and `ps -p "$PANE_PID"` lists it)
- [ ] No `control.json` yet (verify: `test ! -f "$FACTORY_HOME/gate/state/.factory/control.json"`)

---

### TC-1.15-03: The limit is a wait, not a crash

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-13 "Plan-limit guard"; `05-claude-code-integration/hooks.md` `StopFailure`; `03-ingress-api/rpc/hook.stop-failure.md`; `01-project-structure/modules.md` `HandleRateLimitUseCase`

**Given** the session's meter reading reports the 5-hour window at 100 % and a reset 45 s ahead  
```bash
python3 - "$FACTORY_HOME/meter/$SESSION_ID.json" <<'PY'
import json, sys
from datetime import UTC, datetime, timedelta
json.dump({
    "session_id": sys.argv[1].rsplit("/", 1)[-1][:-5],
    "cost_usd": 1.0,
    "written_at": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
    "five_hour": {"used_pct": 100.0,
                  "resets_at": int((datetime.now(UTC) + timedelta(seconds=45)).timestamp())},
}, open(sys.argv[1], "w"))
PY
```  
**When** Claude Code reports a `StopFailure` with `rate_limit` from inside that session  
```bash
cat > "$RUN_DIR/tc-1503-hook.sh" <<'SH'
. "$RUN_DIR/harness.env"
printf '{"session_id": "%s", "error": "rate_limit"}' "$SESSION_ID" | \
  FACTORY_HOME="$FACTORY_HOME" FACTORY_AGENT_ID=po "$FACTORY_HOME/bin/celestia-hook" stop-failure \
  > "$RUN_DIR/evidence/tc-1503-hook.out" 2> "$RUN_DIR/evidence/tc-1503-hook.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-1503-hook.exit"
SH
# the pane runs `sh`, so the variables the script sources must be in its environment first
tmux -L celestia send-keys -t "$WINDOW_ID" \
  "export RUN_DIR=$RUN_DIR FACTORY_HOME=$FACTORY_HOME SESSION_ID=$SESSION_ID" Enter
tmux -L celestia send-keys -t "$WINDOW_ID" "sh $RUN_DIR/tc-1503-hook.sh" Enter
sleep 5
```  
**Then** the hook exits 0 and prints nothing — verify: `cat "$RUN_DIR/evidence/tc-1503-hook.exit"` prints `exit=0` and `wc -c < "$RUN_DIR/evidence/tc-1503-hook.out"` prints `0` and `wc -c < "$RUN_DIR/evidence/tc-1503-hook.err"` prints `0`  
**And** the Factory is paused for the limit — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/control.json")); print(d["paused"], d["pause_reason"])'` prints `True The plan rate limit was reached; the Factory waits for the reset.`  
**And** `budget.json` records the wait and its end — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/budget.json")); print(d["guard"], d["rate_limited_until"])'` prints `rate-limited <the reset, ISO UTC>`  
**And** every Agent got a `notice` — verify: `grep -c '"item":"notice"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints `1`  
**And** the session is not treated as a crash — verify: `python3 -c 'import json,os; print(len(json.load(open(os.environ["FACTORY_HOME"]+"/registry/sessions.json"))["sessions"]))'` prints `1`, and `agents/po/` holds only `inbox.jsonl` (no `sessions.jsonl`, so no `session.ended`)  

**When** the reset has passed and the next tick runs (within 60 s of the reset)  
**Then** the pause is cleared through the normal resume — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/control.json")); print(d["paused"], "paused_at" in d)'` prints `False False`  
**And** every Agent got a resume `notice` — verify: `grep -c '"item":"notice"' "$FACTORY_HOME/gate/state/.factory/agents/po/inbox.jsonl"` prints `2`  
**And** the guard is back to normal — verify: `python3 -c 'import json,os; d=json.load(open(os.environ["FACTORY_HOME"]+"/gate/state/.factory/budget.json")); print(d["guard"], "rate_limited_until" in d)'` prints `normal False`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/tc-1503-hook.sh"
tmux -L celestia kill-window -t "$WINDOW_ID" 2>/dev/null || true
launchctl bootout "gui/$(id -u)/dev.celestia.cfuat-uat15.runner" 2>/dev/null || true
rm -rf "$FACTORY_HOME"
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-04/summary.md`.
