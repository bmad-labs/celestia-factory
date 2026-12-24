# Reliability decisions

Accepted settings and rules for this spec. Each entry names its status.

## Accepted

### RD-1 Liveness keys

The runner reports work that cannot move; it kills nothing. The only unbounded wait in a `celestia` call
was its stdin read, which CAP-2 removes; the socket call already ends at `RUNNER_ANSWER_TIMEOUT`.

| Key | Default | Meaning |
| --- | --- | --- |
| `busy_no_progress_min` | `5` | A `busy` Agent with unacked inbox items whose transcript has not grown for this long is one health problem naming the Agent, the oldest item and its oldest child command. Matches the 5-minute ladder of `FR-34`. |
| `build_pr_wait_min` | `15` | After a Dev spec reaches `in-review`, how long the runner waits for the remote branch to hold `HEAD` and an open Story PR to have it, before it writes a `blocked` result with the reason `no PR at <head>`. |
| `metric_reading_stale_min` | `5` | A meter reading older than this is ignored for the plan windows only, as `AD-13` says. |
| `review_wait_min` | `10` | A Story PR whose head passed validation with no `reviewing` move for this long is one health problem naming the Story (R10, R12). |
| `build_result_wait_min` | `10` | A Story whose Dev pushed a head with no build result for this long is one health problem naming the Story (R21, R12). |
| `dispatch_refusal_loops` | `3` | A dispatch refused this many runner loops in a row is one health problem naming the Story and the refusal (R11, R12). |

All six live in `factory.toml` under a `[timeouts]` table and in `configuration.md`; no module
hard-codes them.

### RD-2 Draft clearing

A draft in an Agent's prompt line blocks the `send-keys` rung, so a stuck draft stalls that rung.

- The wake order stays as `AD-12` fixes it: inbox socket, then file doorbell, then gated `send-keys`.
  The first two never touch a draft, so a draft alone never blocks a wake.
- `celestia hold <agent> --clear-draft` clears the prompt line with an interrupt and a line kill, and
  records one `hold.draft-cleared` line in `.factory/agents/<id>/inbox.jsonl`. It refuses when the Agent
  is not `idle`.
- The User sees the cleared text in the record, so a destructive line (`delete the old plan branches`)
  cannot be lost silently or fire later.

### RD-3 Meter baseline for a session first seen

`AD-13` keys every reading by `session_id`. A meter file stays on disk after its session ends, so the
runner can meet an old file for the first time on a later day.

- A session first seen with a reading written before the current local midnight starts its baseline at
  that reading: it adds $0 to today.
- A session first seen with a reading of today starts at $0: its whole cost counts today.
- The Role of a session no longer in the registry comes from its `sessions.jsonl` line.
- Test: one old reading file plus one new session; the day total equals the new session's cost.

### RD-4 End of a shutdown notice

A shutdown notice belongs to the session run it was written for.

- `inbox.item` carries `session_id` on a `notice` whose text is a shutdown. `P_INBOX_ITEM` and the record
  schema hold the field.
- `agent.inbox` returns no shutdown notice written before the caller's latest `session.started`, fresh or
  resumed with the same id, and acks it in the same call. The runner decides; the Agent never judges a
  notice's age.
- A notice written after the caller's latest start is returned, and the Agent does its final save.

### RD-5 End of a session's pane

A pane closes when its session finished its work. It stays after any other end, with one line that says
what happened.

- **A finished session closes its pane.** `story-end` and `epic-restart` save the work first, and the Agent's
  next session has a new id, so no relaunch would replace the pane.
- Any other end leaves the pane and prints `session ended <reason> at <time>` as the last line.
  The reason is the `end_reason` of the session record (`stop`, `crash`, `window-closed`,
  `runtime-update`, `signal-restart`).
- **A destroyed Lab closes its panes.** When the Delivery Manager's `lab-destroy` request succeeds, the
  runner ends the Lab's remaining sessions and closes their panes; the placeholder pane returns only when
  the tab is rebuilt for a later Lab. The Labs tab therefore holds a pane per live session or per session
  that ended before its work was finished, never a pane for a destroyed Lab.
- A resumed session (`window-closed`) replaces its pane as `AD-1` already says.

### RD-6 The split question goes in a draft Plan PR

- The PO opens the Plan PR as a draft, with the read-back and the question at the top, and assigns it to
  the User, so GitHub notifies the User (`intent.md`, C12; `FR-5`). The User answers on the PR; the
  `user-reply` item carries the words (CAP-11). The rule "ask in your own pane" is withdrawn.

### RD-7 The Progress Board owner is a setting

- `board_owner` in `factory.toml`, default `user_github_login`. For an org-owned repo the User sets the
  org and its board number (J1).

### RD-8 A planned dependency is listed in the plan

- The PO lists each Story's planned packages in `factory-plan.yaml` (`stories[].dependencies`), taken
  from the Blueprint. The risk rule flags only a new package outside that list (`FR-33`, J23).

### RD-9 One Lab per work unit

- `AD-1` stands: one Lab per work unit. Two Labs in v1 means two work units at once (look-ahead). The
  Delivery Manager skill changes (J9).

### RD-10 The Delivery Manager decides after a pass; the ledger makes sure it does

- Replaced on 2026-12-06 (sprint-change-proposal-2026-12-06-no-silent-stop.md). When every Holdout Scenario
  or criterion result at a Story PR's head passes, the Delivery Manager decides the next step: ask the Review
  Lead, send the Story back, park it, or escalate. The runner sends no review request. The `validating` state
  is a DM obligation with the deadline `review_wait_min` (AD-26), so a skipped decision is rung again, then
  made visible (R10).

### RD-14 What counts as a turn outcome

- Since the session's last `Stop`: a successful `celestia` write call, a `channel.message` from its
  `SendMessage`, or `turn.ended` `next: none` from `celestia turn done --reason`. The runner marks each in the
  session's registry entry, because `pr open`, `comment` and `issue open` leave no `.factory` record; `push`
  writes `branch.pushed`. The Agent chooses which; the runner judges only that one exists (AD-26).

### RD-15 Eight blocks per turn, counted by the runner

- The turn-end contract blocks a turn at most 8 times, Claude Code's default cap. The runner counts its own
  blocks per turn, because Claude Code's count restarts at every tool call. On the eighth, it lets the turn
  end and writes `turn.ended` `next: unsettled`; the obligation sweep then takes over (AD-26).

### RD-11 The Release report waits for features, not setup

- The Release report fires when every feature and fix Story of a work unit is merged; a setup Story does
  not hold it. It lists any setup Story still open, with its PR. The retro notice keeps its own trigger. Setup work reaches `main` on its own path
  (`AD-7`), so it never holds a Feature back (R24).

### RD-12 Ticket Tree commits keep a grade

- A graded Story PR stays mergeable when `staging` moved only by status-only `done` lines or by commits
  that change only Ticket Tree files: `factory-plan.yaml`, Story specs and retro files. A commit that brings a
  product file, such as a `main` → `staging` setup sync, still needs the rebase (R17).

### RD-13 No board is a setting

- `board_project_number = 0` in `factory.toml` means the product has no Progress Board: no board sync and no
  health problem. The Operations Director's board Escalation names this setting and `board_owner` (R13).

## Awaiting a decision

None.
