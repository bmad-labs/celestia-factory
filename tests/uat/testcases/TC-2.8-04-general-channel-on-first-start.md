# TC-2.8-04: The first start opens a public `general` Channel

Proves Story 2.8 acceptance criterion 4 on a real Factory: `celestia start` creates the public `general`
Channel with every shared Agent as a member, and a second start adds no line.

**Status**: BLOCKED. `control.start` runs the Blueprint check, the Claude Code pin, the `staging` sync and the
runtime deploy before it sends `EnsureGeneralChannelCommand`, and those need the User's GitHub App, keychain
and product repo (`AGENTS.md`). The agent cannot drive this case.

**Host / environment**: the User's product repo and Factory home.

## Preconditions

- [ ] A Factory home exists with no `general` Channel (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"`)
- [ ] The Blueprint path is ready (verify: `celestia start <blueprint path>` runs past `CF604`)
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)

---

### TC-2.8-04: First start creates `general`, the second start adds nothing

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/control.start.md`; `02-factory-records/channel.created.md`; `01-project-structure/modules.md` (`talk`); Story 2.8 AC 4

**Given** the Factory has never started on this home, so `channels/general.jsonl` is absent  
**When** the User runs `celestia start <blueprint path>`  
**Then** `.factory/channels/general.jsonl` exists and its first line is `channel.created` — verify: `head -1 "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"`  
**And** the line carries `agent` `runner`, `channel` `general`, `owner` `delivery-manager`, `visibility` `public` — verify: the same line  
**And** `members` holds every shared Agent, `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director` — verify: the same line  
**And** the file holds exactly one line  
**And** given the Factory is stopped and started again, then the file still holds one line — verify: `wc -l` prints `1`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"
```

## Observed (2026-11-01)

Not run: the case needs the User's GitHub App, keychain and product repo, which no agent may use. What the
Story proves without them:

- `runtime/celestia/modules/talk/usecases/test_ensure_general_channel_usecase.py` writes the header with
  `agent` `runner`, owner `delivery-manager`, `visibility` `public` and the five shared members, and a second
  run returns the first header and adds no line.
- `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` asserts that `control.start` sends
  `EnsureGeneralChannelCommand()` after the sync and before the five launches.
