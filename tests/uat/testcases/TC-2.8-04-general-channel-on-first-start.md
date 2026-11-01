# TC-2.8-04: The first start opens a public `general` Channel

Proves Story 2.8 acceptance criterion 4 on a real Factory: `celestia start` creates the public `general`
Channel with every shared Agent as a member, and a second start adds no `channel.created` line.

**Status**: Runnable. `control.start` runs the Blueprint check, the Claude Code pin, the `staging` sync and the
runtime deploy before it sends `EnsureGeneralChannelCommand`, so it needs the User's GitHub App, keychain and
product repo. The agent runs it with the User's authorisation; each start launches five real Agents.

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` at `$PRODUCT_ROOT` and its Factory home
`~/.celestia/bmad-labs-celestia-factory-test`.

## Preconditions

- [ ] The Factory has never started on this home, so `channels/general.jsonl` is absent (verify: `test ! -e "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl" && echo no-general` prints `no-general`)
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
**And** the file holds exactly one `channel.created` line — verify: `grep -c '"kind":"channel.created"' "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"` prints `1`  
**And** given the Factory is stopped and started again, then the file still holds one `channel.created` line — verify: the same command after the second start prints `1`  

**Cleanup**:
```bash
rm -f "$FACTORY_HOME/gate/state/.factory/channels/general.jsonl"
```

## Observed (2026-11-03, `tests/uat/run/2026-11-03-01`)

PASS on both halves, from the run's first start and its second start:

- The first start wrote one line:
  `{"id":"01a1962e-…","agent":"runner","kind":"channel.created","request_id":"runner:channel:general","channel":"general","owner":"delivery-manager","visibility":"public","members":["po","architect","delivery-manager","review-lead","operations-director"]}`
- After `celestia stop` and a second `celestia start`, `grep -c '"kind":"channel.created"'` still printed `1`.

One correction to this case, from the run: the original asserted `wc -l` prints `1`. A live Factory writes
`channel.message` lines into the same file as soon as the Agents talk, so the file held 6 lines after the first
start (one `channel.created` and five Agent messages). The assertion now counts the header, which is what the
Story promises.

Evidence: `evidence/tc-2804-general.txt`, `evidence/tc-start2-checks.txt`.
