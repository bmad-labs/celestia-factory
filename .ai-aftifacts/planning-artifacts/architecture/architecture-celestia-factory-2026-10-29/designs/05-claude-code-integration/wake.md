# Wake — how the runner rings an Agent

A wake is only a doorbell. It carries no work; the Agent runs `celestia inbox` to fetch it (AD-12, D10). The runner
sends `WakeAgentCommand`; its handler tries four steps in order and stops at the first that works.

The doorbell line, exactly (the hook schema checks it):

``[factory-wake id=<wake id>] New work is waiting. Run `celestia inbox`. Do not reply to this message.``

`<wake id>` is `w-<n>`, counted per Agent. MVP: no wake ledger, so a forged wake is an accepted risk; post-MVP a
`UserPromptSubmit` hook drops ids the runner did not issue (AD-12).

## Gates before any step

| Gate | Source | If it fails |
| --- | --- | --- |
| The session is `idle` | `claude agents --json` ([`../04-egress-api/claude-cli.md`](../04-egress-api/claude-cli.md)) | `busy`: no wake needed, the Agent reads its inbox at turn end when the Role skill says so; `waiting`: mark `blocked`, never wake |
| The Factory is not paused, unless the item is a `notice` | `control.json` | wait |

## Steps

| # | Step | How | Proof it worked | Then |
| --- | --- | --- | --- | --- |
| 1 | Inbox socket | Write one line to the session's `$CLAUDE_CODE_MESSAGING_SOCKET` (saved at `hook.session-start`): `{"type":"user","message":{"role":"user","content":"<doorbell line>"}}`. No auth line (R64) | `claude agents --json` shows `busy`, or the inbox item is acked, within 10 s | done |
| 2 | File doorbell | Append the doorbell line to `~/.celestia/<repo>/registry/doorbell/<fixed id>.bell`; the `FileChanged` hook (`asyncRewake`) exits 2 with it (R66) | same, within 10 s | done |
| 3 | `send-keys` | Only when all hold: no human key press for 5 min (`client_activity`), `pane_in_mode` is `0`, no draft on the prompt line, the Agent's `hold` flag is off ([`../04-egress-api/tmux.md`](../04-egress-api/tmux.md)) | same, within 10 s | done |
| 4 | Resume | Stop the session at a safe point and resume it with the doorbell line as its first prompt (`LaunchSessionCommand`) | the new session acks | done; else a `health.digest` problem |

The same path carries the checkpoint doorbell of an active compaction ([`compaction.md`](compaction.md)):
``[factory-wake id=<wake id>] Your context is near its compaction point. Save a state checkpoint with `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.``
After the compaction, the same path carries the restore message:
``[factory-wake id=<id>] This session was just compacted. Restore your state: read checkpoint <checkpoint id> with `celestia records show --record handover --id <checkpoint id>` and your recent Diary with `celestia records tail --record diary --agent-id <fixed id> --n 20`, then continue your task. Do not reply to this message.``
The `/compact <focus note>` line itself also goes through steps 1 and 3 (socket first, then gated `send-keys`; R83).

## Recovery

A lost wake costs a minute, never a stuck record: the runner's tick re-wakes every idle Agent with an unacked inbox
item older than one tick (D16).
