# TC-1.12-06: A paused Factory wakes only for a notice

Proves the pause gate on a real Agent: while the Factory is paused, a `message` item does not wake an idle
Agent, and a `notice` does.

**Status**: Runnable on a live Factory. It needs a `control.start` with the User's GitHub App, keychain and
product repo, and it spends a real Claude Code turn on each Agent the pause notices. The agent runs it with the
User's authorisation.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT`, its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, five live sessions in the Factory's private tmux server
`-L celestia`.

## Preconditions

- [ ] Factory running on the product repo (verify: `"$FACTORY_HOME/bin/celestia" status` prints `Running.`)
- [ ] The five shared Agents are registered (verify: `python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))["sessions"]))' "$FACTORY_HOME/registry/sessions.json"` prints `5`)
- [ ] The Factory is running, not paused (verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("paused", False))' "$FACTORY_HOME/gate/state/.factory/control.json"` prints `False`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-06: Only the notice rings

**Priority**: Medium
**Design Ref**: `05-claude-code-integration/wake.md` Gates; `06-data-modeling/control.jsonc`

**Given** the Factory runs and the wake line count of every tab is recorded — verify: the block prints five counts  
```bash
export FACTORY_HOME="$HOME/.celestia/bmad-labs-celestia-factory-test"
for name in Nahida Zhongli "Domain Keeper" Neuvillette Asmoday; do
  echo "$name $(tmux -L celestia capture-pane -p -S -300 -t "factory:$name" | grep -c 'factory-wake')"
done
```

**When** the User pauses the Factory  
```bash
cd "$PRODUCT_ROOT"
"$FACTORY_HOME/bin/celestia" pause --json > "$RUN_DIR/evidence/tc-11206-pause.json" 2>&1
```
`control.pause` writes `control.json` with `paused: true` and sends one `notice` item to every Agent.

**Then** the paused state is recorded — verify: `python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["paused"])' "$FACTORY_HOME/gate/state/.factory/control.json"` prints `True`  
**And** every Agent got one `notice` item — verify: `for a in po architect delivery-manager review-lead operations-director; do grep -c '"item":"notice"' "$FACTORY_HOME/gate/state/.factory/agents/$a/inbox.jsonl"; done` prints five `1`s  
**And** every Agent's tab gained one wake line — verify: the same count block prints one more than the recorded count for each of the five  
**And** given a `message` item then waits for one idle Agent — verify: the block prints `delivered_to: operations-director`  
```bash
cat > "$RUN_DIR/evidence/tc-11206-post.json" <<'JSON'
{"request_id": "delivery-manager:uat:tc-1-12-06", "channel": "general", "to": ["operations-director"],
 "topic": "paused", "text": "UAT TC-1.12-06: this message must not wake you while the Factory is paused."}
JSON
tmux -L celestia send-keys -t "factory:Domain Keeper" "!sh /tmp/uat-post.sh $RUN_DIR/evidence/tc-11206-post.json"
sleep 1
tmux -L celestia send-keys -t "factory:Domain Keeper" Enter
```
**Then** the item waits unacked — verify: `grep -c '"kind":"inbox.acked"' "$FACTORY_HOME/gate/state/.factory/agents/operations-director/inbox.jsonl"` prints `1`, the ack of the pause notice only  
**And** no wake reaches that Agent's tab — verify: `tmux -L celestia capture-pane -p -S -300 -t "factory:Asmoday" | grep -c 'factory-wake'` prints the same count as after the pause, and `ls "$FACTORY_HOME/registry/doorbell/"` lists no file  
**And** given the Factory resumes, the next tick rings it — verify: `"$FACTORY_HOME/bin/celestia" resume --json` answers `running`, and the Agent's ack then names the message item too  

**Cleanup**:
```bash
"$FACTORY_HOME/bin/celestia" resume
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on both halves:

- `celestia pause` wrote `"paused": true` and one `notice` item per Agent
  (`runner:notice:pause:2026-11-01T08:23`). Every tab gained exactly one `factory-wake` line: Nahida 1→2,
  Zhongli 1→2, Domain Keeper 2→3, Neuvillette 0→1, Asmoday 0→1. So a notice wakes a paused Agent.
- The Delivery Manager then posted to `operations-director`
  (`{"record_id":"01a19635-135a-…","delivered_to":["operations-director"]}`). Over the next 20 s — four ticks —
  the item stayed unacked, the Asmoday tab stayed at one wake line, and `registry/doorbell/` was never created.
- `celestia resume` sent the resume notice; the Agent's next `celestia inbox` acked both the waiting message and
  the resume notice in one call, and its tab reached two wake lines.

Notes:

- The first half of the original case seeded a `help` item with the runner stopped. The run uses the product's own
  writer (`celestia channel post`) with the Factory paused, which is the same inbox item and the same wake gate.
- The second half needs no seed at all: `control.pause` is itself the `notice` writer, so the pause proves that a
  notice wakes a paused Agent.

Evidence: `evidence/tc-11206-pause.json`, `evidence/tc-11206-control.json`, `evidence/tc-11206-notices.txt`,
`evidence/tc-11206-paused.txt`, `evidence/tc-11206-resume.json`, `evidence/tc-11206-resumed.txt`,
`evidence/tc-11206-asmoday-pane.txt`.
