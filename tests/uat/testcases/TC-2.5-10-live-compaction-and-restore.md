# TC-2.5-10: A real Claude Code session compacts and restores

Proves Story 2.5 end to end on a live Factory session: Claude Code's `/compact` typed by the runner starts
a real compaction, the `PreCompact` hook reports `trigger: manual`, the `SessionStart` report comes with
source `compact`, and the Agent follows the restore message by reading its checkpoint and recent Diary.

**Status**: FAIL (2026-11-03, `tests/uat/run/2026-11-03-02`, on the macOS 15 VM `factory-lab`). The
context trigger and the restore half work; step 2 does not. The runner's socket line starts no compaction,
and its 30 s fallback types the focus note into the prompt without submitting it, so the text stays a
draft and the runner opens `compaction:po`. A manual `/compact` typed into the tab does compact, and the
restore message then arrives.

**Host / environment**: a real Factory home and product repo with live sessions. The point is a real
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

## Observed (2026-11-03, `tests/uat/run/2026-11-03-02`)

FAIL. With `active_compact_at` lowered to `0.02` for the PO Profile, the doorbell rang at 12:21:53 for
`2.63 %` of the window and the Agent saved checkpoint `01a1970f-4502-703b-a721-785bdf333c39`. Step 2
then stalled:

- `meter/<session>.state.json` stayed at `phase: compact-sent`, and
  `grep /compact` in the pane shows the focus note sitting in the prompt, unsubmitted.
- `registry/health.json` gained `compaction:po — po started no compaction within 30 s of the typed focus
  note` at 12:26:58, and `registry/sessions.json` kept `compactions: 0`.
- A manual `/compact` typed into the tab did compact: `compactions: 1`, and the restore message arrived:
  `[factory-wake id=w-2] This session was just compacted. Restore your state: read checkpoint 01a1970f…`.
  The Agent read the checkpoint and said it was back where it was.
- The same stall repeated on the next round (12:54:49) for the new session, so it is not a one-off.

The typed line is long and wraps over three lines; tmux sends it as one literal paste and the Enter in
the same call does not submit it. That is the defect this case found.

## Why it was BLOCKED before

- The control the case needs is a real `/compact` and a real `SessionStart` source `compact`, which only a
  live Claude Code process produces. The runner's part is proven by TC-2.5-01 to TC-2.5-09.
- A real compaction spends the User's provider budget and needs the User's GitHub App and product repo.
- The agent's harness has no way to observe the tab's text of the User's iTerm2 view.
