# TC-2.5-10: A real Claude Code session compacts and restores

Proves Story 2.5 end to end on a live Factory session: Claude Code's `/compact` typed by the runner starts
a real compaction, the `PreCompact` hook reports `trigger: manual`, the `SessionStart` report comes with
source `compact`, and the Agent follows the restore message by reading its checkpoint and recent Diary.

**Status**: BLOCKED (2026-11-01). The agent cannot run it: it needs a Factory-launched Claude Code 2.1.308
session, which needs `celestia start` with the User's GitHub App, keychain and product repo, and spends the
User's provider budget. The User runs it.

**Host / environment**: the User's real Factory home and product repo. No scratch home: the point is a real
`claude` process, its real compaction and its real hooks.

## Preconditions

- [ ] The Factory runs on the User's Mac (`celestia status` answers `ok`)
- [ ] At least one session is `idle` and past `late_checkpoint_at` of its window (verify: `cat ~/.celestia/<repo>/meter/<session_id>.state.json` shows `checkpoint_due: true`)
- [ ] No `compaction:<agent>` problem is open (verify: `celestia status --json` has no such problem)

---

### TC-2.5-10: The whole step on a live session

**Priority**: Critical
**Design Ref**: `05-claude-code-integration/compaction.md` (whole flow); `05-claude-code-integration/hooks.md` `PostToolUse`, `PreCompact`, `SessionStart`; `ARCHITECTURE-SPINE.md` AD-1, AD-12, D23

**Given** an idle Factory session whose context passed `active_compact_at` × `autocompact_window`  
**When** the runner rings the checkpoint doorbell and the Agent saves a checkpoint  
**Then** the Agent's tab shows ``[factory-wake id=<id>] Your context is near its compaction point. Save a state checkpoint with `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.`` — verify: the tab's text  
**And** `~/.celestia/<repo>/registry/health.json` holds no `compaction:<agent>` problem — verify: `celestia status --json`  
**And** within a few seconds the session compacts, and `registry/sessions.json` counts one more `compactions` and no more `compactions_unplanned` — verify: `python3 -c "import json,pathlib; print([(e['agent_id'], e['compactions'], e['compactions_unplanned']) for e in json.loads(pathlib.Path.home().joinpath('.celestia','<repo>','registry/sessions.json').read_text())['sessions']])"`  
**And** the restore message arrives in the tab, naming the checkpoint — verify: the tab's text starts with `[factory-wake id=<id>] This session was just compacted. Restore your state: read checkpoint <id> with …`  
**And** the Agent runs `celestia records show --record handover --id <id>` and `celestia records tail --record diary --agent-id <fixed id> --n 20` — verify: `~/.celestia/<repo>/meter/<session_id>.state.json` moves to `phase: normal`  
**And** the first idle tick after that saves the quiet baseline — verify: the same file carries `quiet_baseline_cost_usd` equal to the meter's `cost_usd`  

**Cleanup**: none; the Factory goes on with the compacted session.

## Why BLOCKED

- The control the case needs is a real `/compact` and a real `SessionStart` source `compact`, which only a
  live Claude Code process produces. The runner's part is proven by TC-2.5-01 to TC-2.5-09.
- A real compaction spends the User's provider budget and needs the User's GitHub App and product repo.
- The agent's harness has no way to observe the tab's text of the User's iTerm2 view.
