# Active compaction

The runner decides when a session compacts, so every Agent saves its state while its context is still whole (D23,
spine AD-1). Use case: `CompactSessionUseCase` (`sessions`, every tick). Claude Code's own auto-compaction at the
Profile `autocompact_window` and its idle compaction stay on, as the backstop.

## Settings per Role (`profiles/<role>.toml`)

| Key | Meaning | Default |
| --- | --- | --- |
| `autocompact_window` | Claude Code's own threshold (unchanged, `--autocompact`) | per Role (spine Profiles) |
| `active_compact_at` | share of the window at which the runner starts a planned compaction | 0.70 PO, Architect, Operations Director, Review Lead; 0.75 DM, App Validator; 0.80 Dev Agent |
| `active_compact_idle_min` | idle minutes before the idle trigger (D27 conditions in Quiet sessions) | 40 (Claude Code's idle compaction comes at about 54) |
| `active_compact_idle_min_tokens` | minimum context for the idle trigger (D27) | 100000 |
| `late_checkpoint_at` | share of the window at which a busy session is told a checkpoint is due | 0.90 |
| `checkpoint_wait_min` | how long the runner waits for the checkpoint | 10 |

## Flow

```text
tick: context_tokens >= active_compact_at × window      (from meter/<session_id>.json)
      or idle >= active_compact_idle_min
         and context_tokens >= active_compact_idle_min_tokens
         and activity since the last compaction           (D27: cost > quiet_baseline_cost_usd, or no baseline)
  │
  ├─ session busy? ── wait for idle (the next ticks)
  │                    past late_checkpoint_at: state.json checkpoint_due = true
  │                    → PostToolUse hook adds the "checkpoint due" note after each tool call
  │
  ├─ 1. no checkpoint since the last compaction → checkpoint doorbell (wake.md)
  │      Agent: celestia handover write --scope checkpoint
  │      runner waits ≤ checkpoint_wait_min for the handover.written record
  │      no record → one more doorbell; then a health.digest problem; no compaction (the backstop stays)
  │
  ├─ 2. checkpoint present and session idle → type "/compact <focus note>" through gated keys:
  │      type `/compact`, Tab to select the command, the note, Enter; a line still in the prompt 2 s
  │      later gets Enter again, at most twice; a line the gate refuses is typed on an idle tick 3 min later
  │      no compaction within 3 min of the typed line → a health.digest problem, which a finished
  │      compaction removes
  │
  ├─ 3. PreCompact report (trigger manual) → compactions + 1
  │
  └─ 4. SessionStart report (source compact) → restore message through the wake path (wake.md):
         read the checkpoint and the recent Diary, then continue
         the runner serves that checkpoint to the Agent (`celestia records show` or `records tail`) → phase normal
         not seen within 5 min → one more restore message; then a health.digest problem
         state.json checkpoint_due = false
         the first tick that sees the session idle with phase normal
         → state.json quiet_baseline_cost_usd = meter cost.total_cost_usd (D27)
```

Before it types, the runner clears a focus note of its own that a failed submit left in the prompt, row by row (one
Ctrl-U removes the wrapped row before the cursor and Ctrl-K the rest behind it, at most 20 times). It clears, and
presses Enter again, only when the prompt holds that note or its bare command and nothing else, so words of the User
stay. A low pane can show only a part of the note: the part counts when it holds the id behind `--id`. It does not
clear a pane in copy mode.

The runner never sends `/compact` over the inbox socket: the model got that line as text 19 of 19 times, and Claude
Code ran no command. The wait is 3 min because the step moves on only when the compaction is done, and 24 compactions
took 19 to 57 s.

The focus note is fixed text plus the checkpoint id:
`/compact Keep the current task, open threads and decisions in progress. The full state is in checkpoint <record id> (celestia records show --record handover --id <record id>).`

## Quiet sessions (D27)

A session that compacted, restored and then got no new work is not compacted again (User, 2026-10-30). When the
session first goes `idle` after its restore (phase back to `normal`), the runner saves the meter's
`cost.total_cost_usd` as `quiet_baseline_cost_usd` in the state file. Any new turn (a wake, a `SendMessage`, the User
typing) raises that cost. The idle trigger fires only when the cost is above the baseline, or when the session has no
baseline yet (no compaction in this session). The cost is exact and already read every tick; `claude agents --json`
is polled and can miss a short turn. The `active_compact_at` trigger has no such check: reaching it already means new
work.

Trade-offs:
- A quiet session between `active_compact_idle_min_tokens` and 200K tokens keeps its context past the one-hour prompt
  cache, so its next wake pays one cold cache write. Accepted: smaller than a wasted checkpoint, compact and restore.
- Claude Code's own idle compaction (backstop, about 54 minutes, 200K+ tokens) can still compact a quiet session. After
  a compaction a session is almost always far below 200K, so this is rare; it is logged as unplanned.

## What the Agent sees

| Moment | Text | Source |
| --- | --- | --- |
| Checkpoint doorbell | ``[factory-wake id=<id>] Your context is near its compaction point. Save a state checkpoint with `celestia handover write --scope checkpoint`, then stop. Do not reply to this message.`` | runner (wake path) |
| Busy past `late_checkpoint_at` | `Context is at <n> % of its compaction point and no state checkpoint exists yet. The checkpoint command is celestia handover write --scope checkpoint.` | `PostToolUse` hook `additionalContext` |
| After the compaction | ``[factory-wake id=<id>] This session was just compacted. Restore your state: read checkpoint <checkpoint id> with `celestia records show --record handover --id <checkpoint id>` and your recent Diary with `celestia records tail --record diary --agent-id <fixed id> --n 20`, then continue your task. Do not reply to this message.`` | runner (wake path), on the `SessionStart` report with source `compact` |

The hook note is a statement, not a command, as the Claude Code docs advise for `additionalContext`. The doorbell and
restore messages are runner messages in the user turn, so they may instruct.

## State file for the hooks

The runner writes `~/.celestia/<repo>/meter/<session_id>.state.json` each tick; the hooks only read it (no socket call
on the hot path). Shape: [`compaction-state.schema.json`](compaction-state.schema.json), example
[`compaction-state.example.json`](compaction-state.example.json).

## Unplanned compactions

A `PreCompact` report with `trigger: auto`, or a compaction with no checkpoint before it, is logged as unplanned
(`compactions_unplanned` in the registry) and shows in the daily review. It means the thresholds are too late for that
Role, or the Agent ignored the note. The runner still sends the restore message, naming the latest checkpoint if one
exists, else only the Diary and the Handover Note.
