# Reliability decisions

Accepted settings and rules for this spec. Each entry names its status.

## Accepted

### RD-1 Step watchdog and timeout keys

The runner supervises a child that outlives its turn, the way `AD-1` already supervises leftover
children at shutdown.

| Key | Default | Meaning |
| --- | --- | --- |
| `step_watchdog_min` | `5` | A session that holds a live child with no output for this long is a stuck step. Matches the 5-minute ladder of `FR-34`. |
| `step_kill_grace_s` | `10` | Grace between SIGTERM and SIGKILL, as `AD-1` already uses at shutdown. |
| `metric_reading_stale_min` | `5` | A meter reading older than this is ignored for the plan windows only, as `AD-13` says. |

All three live in `factory.toml` under a `[timeouts]` table. `configuration.md` gains the rows through
`bmad-correct-course`; no module hard-codes them.

### RD-2 Draft clearing

A draft in an Agent's prompt line blocks the `send-keys` rung, so a stuck draft stalls every wake.

- The wake order stays as `AD-12` fixes it: inbox socket, then file doorbell, then gated `send-keys`.
  The first two never touch a draft, so a draft alone never blocks a wake.
- `celestia hold <agent> --clear-draft` clears the prompt line with an interrupt and a line kill, and
  records one `hold.draft-cleared` line in `.factory/agents/<id>/inbox.jsonl`. It refuses when the Agent
  is not `idle`.
- The User sees the cleared text in the record, so a destructive line (`delete the old plan branches`)
  cannot be lost silently or fire later.

## Proposed

### RD-3 Meter baseline per session

`AD-13` already says a reading is keyed by `session_id` and that a reading which drops for the same id
starts a new baseline. D9 says the sum reached 110 % of a raised cap, so the running code counts one
reading more than once.

- Each `meter/<session_id>.json` contributes its latest reading once.
- A resumed session keeps its id and its cumulative `total_cost_usd`; no second baseline unless the
  reading drops.
- A reconciliation test: feed the same reading twice and assert the day total is unchanged.

## Accepted

### RD-4 End of a shutdown notice — Option A

A shutdown notice is scoped to the session id it was written for.

- `inbox.item` gains `session_id` on a `notice` whose text is a shutdown. `P_INBOX_ITEM` and the record
  schema change in the same Story; no field is added in code alone.
- A resumed session ignores a notice written for another session id, so `start` needs no cleanup step
  and a crash between `stop` and `start` leaves no stale notice behind.
- The refusal reason is recorded once, so a resumed Agent that reads a scoped-out notice logs why it took
  no action.

### RD-5 End of a session's pane — Option A

A pane stays after its session ends, with one line that says what happened.

- `StopSessionCommand` leaves the pane and prints `session ended <reason> at <time>` as the last line.
  The reason is the `end_reason` of the session record (`story-end`, `stop`, `crash`, `window-closed`,
  `runtime-update`, `lab-destroyed`).
- **A destroyed Lab closes its panes.** When the Delivery Manager's `lab-destroy` request succeeds, the
  runner ends the Lab's remaining sessions and closes their panes; the placeholder pane returns only when
  the tab is rebuilt for a later Lab. The Labs tab therefore holds a pane per live or ended-but-not-destroyed
  session, never a pane for a destroyed Lab.
- A resumed session (`window-closed`) replaces its pane as `AD-1` already says.

## Awaiting a decision

None. All four settings are accepted.

