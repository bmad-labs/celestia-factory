# TC-1.11-01: A live `waiting` Agent is marked `blocked` and never woken

Proves Story 1.11 acceptance criterion 1: each tick matches registry pids against
`claude agents --json`; an `idle` or `busy` session is left alone, and a `waiting` session takes the
status `blocked` in the registry with no doorbell line and no `send-keys` into its tab.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). The PO
went `waiting` on an `AskUserQuestion`, one tick wrote `blocked`, and nothing was typed into its tab.

The Role settings allow `Bash`, so a Bash approval prompt cannot appear. `AskUserQuestion` is the way to
make a session `waiting`.

**Host / environment**: a started Factory on a product repo, the Factory's own tmux server, and the
Factory-owned `claude` logged in to `~/.celestia/<repo>/claude/`.

## Preconditions

- [ ] The Factory is running (verify: `celestia status` reports the runner answering)
- [ ] The five shared Agents are registered (verify: `python3 -c 'import json,os; print(len(json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"]))'` prints `5`)
- [ ] The Factory config lists the same sessions (verify: `CLAUDE_CONFIG_DIR="$HOME/.celestia/<repo>/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" agents --json | python3 -c 'import json,sys; print(sorted(a.get("status") for a in json.load(sys.stdin) if a.get("name")))'`)
- [ ] The PO tab is open in the view (verify: `tmux -L celestia list-windows -t factory -F '#{window_name}' | grep -c '^Nahida$'` prints `1`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.11-01: `waiting` becomes `blocked` and the tab is untouched

**Priority**: Critical
**Design Ref**: `04-egress-api/claude-cli.md` "Status" (`pid`, `status`, `waiting`); `shared/domain/rules/session_health.py` `verdict_for`, `WAITING`; `modules/sessions/usecases/refresh_session_status_usecase.py` `_follow`; `ARCHITECTURE-SPINE.md` AD-1, AD-12

**Given** the PO session is live and its registry status is `idle` or `busy` — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"] if x["agent_id"]=="po"][0]; print(s["status"])'` prints `idle` or `busy`  
**And** the PO tab shows no doorbell line — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `0`  

**When** the User makes the PO Agent wait for an answer (it calls `AskUserQuestion`, or a `Bash` call needs approval) and the Agent shows `waiting`  
```bash
CLAUDE_CONFIG_DIR="$HOME/.celestia/<repo>/claude" \
  "$HOME/.celestia/tools/claude/2.1.308/claude" agents --json \
  | python3 -c 'import json,sys; print([a.get("status") for a in json.load(sys.stdin) if a.get("name")=="Nahida"])' \
  > "$RUN_DIR/evidence/tc-1101-agents.txt"
sleep 12
```

**Then** `claude agents --json` reported `waiting` for the PO — verify: `cat "$RUN_DIR/evidence/tc-1101-agents.txt"` prints `['waiting']`  
**And** one tick marked the registry entry `blocked` — verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"] if x["agent_id"]=="po"][0]; print(s["status"])'` prints `blocked`  
**And** nothing was typed into the tab, so no doorbell and no key press reached it — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `0`  
**And** the runner sent no keys in that window — verify: `grep -c 'send-keys' "$HOME/.celestia/<repo>/logs/runner.out.log" "$HOME/.celestia/<repo>/logs/runner.err.log"` prints `0` for both files  
**And** the Agent still waits, so the status is not a wake — verify: `CLAUDE_CONFIG_DIR="$HOME/.celestia/<repo>/claude" "$HOME/.celestia/tools/claude/2.1.308/claude" agents --json | python3 -c 'import json,sys; print([a.get("status") for a in json.load(sys.stdin) if a.get("name")=="Nahida"])'` prints `['waiting']`  

**Cleanup**:
```bash
# Answer the pending prompt in the PO tab, so the Agent returns to idle; nothing else to reset.
rm -f "$RUN_DIR/evidence/tc-1101-agents.txt"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. `claude agents --json` read `['idle']` before and `['waiting']` after the question; one tick later
`registry/sessions.json` read `blocked`. The pane's `factory-wake` count stayed `1`, the runner log held
`0` `send-keys` lines, and `celestia status` printed `Nahida is blocked. Look in its tab.` The Agent was
still `waiting`, so the status is not a wake.
