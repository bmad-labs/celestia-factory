# TC-1.11-02: A closed Agent tab is recorded and resumed at once

Proves Story 1.11 acceptance criterion 2 on a real session: closing the tab of the PO Agent (its tmux
window is gone and its pid is gone) makes the next tick append `session.ended` with
`end_reason: window-closed` and resume the same session id with `--resume` and the start's flags, so the
Agent comes back in a new window.

**Status**: PASS (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). Closing
the `Nahida` window wrote `window-closed` with `final_save: false`, then resumed the same session id with
its transcript and its Profile.

**Host / environment**: a started Factory on a product repo, the Factory's own tmux server with its
Agent windows, and the Factory-owned `claude` logged in to `~/.celestia/<repo>/claude/`.

## Preconditions

- [ ] The Factory is running (verify: `celestia status` reports the runner answering)
- [ ] The PO session is registered and live (verify: `python3 -c 'import json,os; s=[x for x in json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"] if x["agent_id"]=="po"][0]; print(s["status"], s["window_id"], s["session_id"])'` prints `idle` or `busy`, a window id and a UUID)
- [ ] Its transcript exists, so the runner resumes rather than starts fresh (verify: `ls "$HOME/.celestia/<repo>/claude/projects"/*/<session id>.jsonl` with the id printed above)
- [ ] Its history holds one `session.started` with `resumed: false` (verify: `grep -c '"resumed":false' "$HOME/.celestia/<repo>/gate/state/.factory/agents/po/sessions.jsonl"` prints `1`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.11-02: `window-closed` is recorded, then the same session resumes

**Priority**: Critical
**Design Ref**: `04-egress-api/tmux.md` "Answer handling" (window missing); `04-egress-api/claude-cli.md` "Launch and resume" (`--resume`, same Profile flags); `shared/domain/rules/session_health.py` `verdict_for`, `_end_reason`; `modules/sessions/usecases/refresh_session_status_usecase.py` `_end`, `_resume`; `ARCHITECTURE-SPINE.md` AD-1

**Given** the PO session runs in window `factory:'Nahida'` — verify: `tmux -L celestia list-panes -t factory:'Nahida' -F '#{pane_pid}'` prints the registry pid  
**And** its history holds one `session.started` and no `session.ended` — verify: `grep -c '"kind":"session.ended"' "$HOME/.celestia/<repo>/gate/state/.factory/agents/po/sessions.jsonl" || true` prints `0`  

**When** the User closes the PO tab, which closes that tmux window  
```bash
python3 -c 'import json,os; s=[x for x in json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"] if x["agent_id"]=="po"][0]; print(s["session_id"], s["pid"])' \
  > "$RUN_DIR/evidence/tc-1102-before.txt"
tmux -L celestia kill-window -t factory:'Nahida'
sleep 12
```

**Then** one tick recorded the end as a closed tab — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); r=[json.loads(l) for l in open(h+"/gate/state/.factory/agents/po/sessions.jsonl")]; e=[x for x in r if x["kind"]=="session.ended"]; print(len(e), e[-1]["end_reason"], e[-1]["final_save"])'` prints `1 window-closed False`  
**And** the record names the session that ended — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); want=open(os.environ["RUN_DIR"]+"/evidence/tc-1102-before.txt").read().split()[0]; r=[json.loads(l) for l in open(h+"/gate/state/.factory/agents/po/sessions.jsonl")]; print([x for x in r if x["kind"]=="session.ended"][-1]["session_id"] == want)'` prints `True`  
**And** the same session was resumed, not started fresh — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); e=[x for x in json.load(open(h+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="po"][0]; r=[json.loads(l) for l in open(h+"/gate/state/.factory/agents/po/sessions.jsonl")]; s=[x for x in r if x["kind"]=="session.started"][-1]; print(s["resumed"], s["model"]==e["profile"]["model"], s["effort"]==e["profile"]["effort"], s["autocompact_window"]==e["profile"]["autocompact_window"])'` prints `True True True True`  
**And** the new window runs `claude` with `--resume` and the same session id — verify: `PANE_PID="$(tmux -L celestia list-panes -t factory:'Nahida' -F '#{pane_pid}')"; ps -o command= -p "$PANE_PID" | grep -c -- "--resume $(cut -d' ' -f1 "$RUN_DIR/evidence/tc-1102-before.txt")"` prints `1`  
**And** the registry binds the new window and pid to that same session id — verify: `python3 -c 'import json,os; h=os.path.expanduser("~/.celestia/<repo>"); s=[x for x in json.load(open(h+"/registry/sessions.json"))["sessions"] if x["agent_id"]=="po"][0]; want=open(os.environ["RUN_DIR"]+"/evidence/tc-1102-before.txt").read().split(); print(s["session_id"]==want[0], s["pid"]!=int(want[1]), s["status"] in {"starting","idle","busy"})'` prints `True True True`  

**Cleanup**:
```bash
rm -f "$RUN_DIR/evidence/tc-1102-before.txt"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

PASS. Session `c4a2adc1-5ce8-401c-8f73-ff950f7ccd9f` ran in pid 15309. After `tmux kill-window` the
history gained one `session.ended` with `end_reason: window-closed, final_save: false` for that id, then
one `session.started` with `resumed: True`, `model copilot-opus-5.5`, `effort high`,
`autocompact_window 1000000` and the same id. The new window `@6` (pid 18158) ran
`claude --resume c4a2adc1-… --name Nahida …`, and the registry kept the id with pid 18158 and status
`busy`.
