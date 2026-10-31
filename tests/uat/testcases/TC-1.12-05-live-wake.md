# TC-1.12-05: A real idle Agent is woken and reads its inbox

Proves the whole wake path on a real Claude Code session: an idle Agent with an unacked item goes `busy`
after one rung, and the item ends up acked.

**Status**: BLOCKED. Two things are missing, and neither belongs to the agent:
1. A Factory-launched session needs the User's GitHub App, Projects board and blueprint (AGENTS.md).
2. Nothing exposed to the User writes an `inbox.item` yet. The runner has `PostInboxItemUseCase`, but its
   first caller is Story 1.14's pause notice; Epic 2 adds `celestia channel post`. Until then the item is
   seeded with the runner stopped.

**Host / environment**: the User's product repo, the Factory's own tmux server.

## Preconditions

- [ ] Factory running on the product repo (verify: `celestia status`)
- [ ] The five shared Agents are registered (verify: `python3 -c 'import json,os; print(len(json.load(open(os.path.expanduser("~/.celestia/<repo>/registry/sessions.json")))["sessions"]))'` prints `5`)
- [ ] The PO Agent is `idle` (verify: `claude agents --json | python3 -c 'import json,sys; print([a.get("status") for a in json.load(sys.stdin) if a.get("name")])'`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-1.12-05: The PO Agent wakes and acks one item

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/wake.md`; `ARCHITECTURE-SPINE.md` AD-12

**Given** the runner is stopped, so the inbox can be seeded without a second writer (D20) — verify: `launchctl print gui/$(id -u)/dev.celestia.<repo>.runner 2>&1 | head -3` shows it is not running  
**And** one `inbox.item` for `po` is unacked — seed it with the product home, then start again:  
```bash
PYTHONPATH="$PROJECT_ROOT/runtime" FACTORY_HOME="$HOME/.celestia/<repo>" python3 -c '
import os
from datetime import UTC, datetime
from pathlib import Path
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.record import Record
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
home = Path(os.environ["FACTORY_HOME"])
records = JsonlRecordRepository(
    home / "gate/state/.factory",
    FileWriteJournal(home / "registry/write-journal.txt"),
    JsonschemaValidator(),
)
records.append(
    "agents/po/inbox.jsonl",
    Record.create("runner", "inbox.item", "uat:inbox:live-1",
                  {"to": "po", "item": "help", "ref": "uat", "summary": "UAT: one question waits."},
                  datetime.now(UTC)),
)
print("seeded")
'
celestia start <blueprint path>
```
**And** the PO tab shows its prompt — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | tail -3`  

**When** the tick sees the stale unacked item and rings the Agent  
```bash
sleep 6
```

**Then** exactly one doorbell line reached the tab — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `1`  
**And** the Agent ran `celestia inbox` and the item is acked — verify: `grep -c '"kind":"inbox.acked"' "$HOME/.celestia/<repo>/gate/state/.factory/agents/po/inbox.jsonl"` prints `1`  
**And** the Agent showed `busy` during the wake — verify: `claude agents --json | python3 -c 'import json,sys; print([a.get("status") for a in json.load(sys.stdin) if a.get("name")])'`  
**And** the same wake id appears on at most one rung, so the bell and the keys were not both used — verify: `tail -3 "$HOME/.celestia/<repo>/registry/doorbell/po.bell"` shows at most one new line for that id  

**Cleanup**:
- Let the Agent finish its turn; nothing to reset.

---

### TC-1.12-05b: A draft in the tab is never overwritten

**Priority**: High
**Design Ref**: `04-egress-api/tmux.md` Answer handling; `05-claude-code-integration/wake.md` gate 3

**Given** the PO Agent is `held` so `send-keys` is refused — verify: `celestia hold po` then `python3 -c 'import json; print("po" in json.load(open("$HOME/.celestia/<repo>/gate/state/.factory/control.json"))["holds"])'`  
**And** the User typed an unsent draft in the PO tab — verify: `tmux -L celestia send-keys -t factory:'Nahida' 'half a question'` then `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep 'half a question'`  
**And** one unacked item waits (seed as in TC-1.12-05, runner stopped)  

**When** the tick re-wakes the Agent  
```bash
sleep 6
```

**Then** the draft is still in the prompt, untouched — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'half a question'` prints `1`  
**And** no doorbell was typed into the pane — verify: `tmux -L celestia capture-pane -p -t factory:'Nahida' | grep -c 'factory-wake'` prints `0`  

**Cleanup**:
```bash
celestia hold po --off
```
