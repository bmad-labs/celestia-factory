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
| 1 | Inbox socket | Write one line to the session's `$CLAUDE_CODE_MESSAGING_SOCKET` (saved at `hook.session-start`): `{"type":"user","message":{"role":"user","content":"<doorbell line>"}}`, after the `auth` line that carries the session's `$CLAUDE_CODE_MESSAGING_TOKEN`, saved with the socket on the same connection. Measured on 2.1.308 (Story 1.18): a line sent without the auth line is dropped in silence | `claude agents --json` shows `busy`, or the inbox item is acked, within 10 s | done |
| 2 | File doorbell | Append the doorbell line to `~/.celestia/<repo>/registry/doorbell/<fixed id>.bell`; the `FileChanged` hook (`asyncRewake`) exits 2 with it (R66) | same, within 10 s | done |
| 3 | `send-keys` | Only when all hold: no human key press for 5 min (`client_activity`), `pane_in_mode` is `0`, no draft on the prompt line, the Agent's `hold` flag is off ([`../04-egress-api/tmux.md`](../04-egress-api/tmux.md)) | same, within 10 s | done |
| 4 | Resume | Stop the session at a safe point and resume it with the doorbell line as its first prompt (`LaunchSessionCommand`) | the new session acks | done; else a `health.digest` problem |

Story 1.12 builds steps 1 to 3. Step 4 (resume) arrives with Story 1.14, because a live `idle` session holds its
own lock: `LaunchSessionHandler._check_free` refuses the session id, and stopping it needs `StopSessionCommand`.
The 10-minute `[ASSUMPTION]` also belongs to Story 1.14, which owns the stop and the resume.

The bell of step 2 arrives as a task notification, not as a user turn. Measured 2026-11-01 on 2.1.308: the session
goes `idle` → `busy`, and the transcript records `<task-notification> … Stop hook blocking error from command
"FileChanged": [factory-wake …`, never a `user` message. The wake is right; an Agent that reads only user turns sees
no prompt, so it must read the notification too.

A wake never waits. One `WakeAgentCommand` sends at most one rung and returns: the runner's one worker thread must
stay free so `celestia inbox` can run and its ack can prove the rung. The `tick` proves the landed rung (`busy`, or
one of the items it rang for acked) and escalates to the next rung only after `WAKE_PROOF_WINDOW` 10 s. A rung that
could not be sent at all (socket raises, bell not writable) falls through to the next rung in the same call. The
wake id stays the same across the rungs of one wake; after the last rung stays unproven the runner forgets the wake
and the next tick starts again.

The same path carries the checkpoint doorbell of an active compaction ([`compaction.md`](compaction.md)):
``[factory-wake id=<wake id>] Your context is near its compaction point. Save a state checkpoint with `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.``
After the compaction, the same path carries the restore message:
``[factory-wake id=<id>] This session was just compacted. Restore your state: read checkpoint <checkpoint id> with `celestia records show --record handover --id <checkpoint id>` and your recent Diary with `celestia records tail --record diary --agent-id <fixed id> --n 20`, then continue your task. Do not reply to this message.``
The `/compact <focus note>` line itself goes through step 3 only (gated `send-keys`): a socket line reaches the model as
text and runs no command.

## Recovery

A lost wake costs a minute, never a stuck record: the runner's tick re-wakes every idle Agent with an unacked inbox
item older than one tick (D16).
