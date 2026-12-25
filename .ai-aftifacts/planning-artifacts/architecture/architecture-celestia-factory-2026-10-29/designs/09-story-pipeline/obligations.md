# Obligations — every piece of open work has an owner and a deadline

Source rule: AD-26 (`ARCHITECTURE-SPINE.md`). Decisions RD-10, RD-14, RD-15
(`.ai-aftifacts/specs/spec-factory-reliability/reliability-decisions.md`). Evidence:
`research/technical-reliable-agent-handoffs-2026-12-06/research.md`.

Agents choose the next step. The runner never picks the next Agent for a Story. The runner only makes sure
that every open piece of work has an owner who acts before a deadline, and that a miss becomes visible.

## What an obligation is

An obligation is a row the runner derives from the records on every loop. Nothing stores it: a restart
rebuilds the same rows with the same deadlines from the same records. A row opens with one record, names one
owner, and closes with the first settling record. A record that arrives after the deadline still closes the
row, and the runner then does nothing more.

| Key | Opened by | Owner | Settled by | Deadline |
| --- | --- | --- | --- | --- |
| `item:<item id>` | `inbox.item` | the item's `to` | an outcome of the owner's session after `inbox.acked` for this item, or at most 2 min before it (see below) | `item_outcome_wait_min` after the item, or after the start of the Lab Agent's session when that is later; the unacked part is the existing tick re-wake (D16) |
| `run:<story>:claimed:<record id>` | `run.state-changed` `to: claimed` | the Delivery Manager | `to: building`, `to: parked` (also the runner's park of a claim whose dispatch a live session refused; the park names the holder) | `claim_wait_min` after the claim |
| `run:<story>:building:<push record id>` | the newest `branch.pushed` of a Story with no `run.build-result` at its `sha` | the Lab's Dev Agent | `run.build-result` at that `sha`, or a newer `branch.pushed` of the same Story | `build_result_wait_min` after the push record |
| `run:<story>:validating:<record id>` | `run.state-changed` `to: validating` | the App Validator until every result at the SHA is in; then the Delivery Manager | the Validator: a `holdout.result` for each check; the DM: `to: reviewing`, `to: claimed`, `to: parked`, or an Escalation on the Story | the Validator: `busy_no_progress_min`; the DM: `review_wait_min` after the last result |
| `run:<story>:reviewing:<record id>` | `run.state-changed` `to: reviewing` | the Review Lead | `review.verdict` at that SHA | `review_verdict_wait_min` |
| `run:<story>:grading:<record id>` | `run.state-changed` `to: grading` | the Delivery Manager | `to: merging`, `to: claimed`, `to: parked` | `grade_wait_min` |
| `run:<story>:parked:<record id>` | `run.state-changed` `to: parked` with no open Escalation on the Story | the Delivery Manager | `to: claimed`, `to: merging`, or an open Escalation | `parked_wait_min` |
| `plan:<repo>` | a loop that finds no `factory-plan.yaml` at `staging`'s head and no `branch.pushed` on a `plan/` branch since the Factory start | the PO | a `branch.pushed` on a `plan/` branch, or `decision.recorded` with subject `split` | `plan_wait_min` after the start |

An item opens no row when nobody can answer it: its Lab is closed, its Lab Agent has no session now, or it is a stop
notice of an earlier session. An item of a Lab Agent opens its row again when the next session starts.

The runner's own question about a late owner (step 3 of the sweep) names the Story too, but it settles no row: it
would hide the late row, close as caught up, and open again in the next loop.

A parked Story with an open Escalation is owned by the User. Its deadline and default are the Escalation's own
(FR-17), so it opens no row here.

## What counts as an outcome

An outcome is any of these, between the session's last `Stop` and now (RD-14). The runner marks each one in the
session's registry entry as it happens, because some writes (`pr open`, `comment`, `issue open`) leave no
`.factory` record:

- a successful `celestia` write call: a run move, `request`, `help-request`, `escalation`, `decision`,
  `handover`, `push`, `pr open`, `comment`, `issue open`, `holdout result`, `review verdict`, `wiki` write or
  proposal;
- a `channel.message` from the session's `SendMessage` to another Agent;
- `turn.ended` with `next: none`, from `celestia turn done --reason`.

An `item:` row settles on a record of the owner after the ack, or on the owner's registry outcome mark after
the ack, so an item answered by `pr open`, `comment` or `issue open` closes too.

An Agent may do the work first and ack the item last. An outcome before the ack also settles the item when it came
after the item arrived and at most 2 min before the ack. Measured case: a push came 57 s before the ack, and the
User was asked about work that was done. A longer bound would hide an item the Agent never handled.

The Agent decides which outcome is right. The runner judges only that there is one.

## The turn-end contract

The `Stop` hook calls `hook.turn-check` for every Role (`05-claude-code-integration/hooks.md`). The runner answers:

| Condition | Answer |
| --- | --- |
| `background_tasks` is not empty | nothing: the session waits on its own work |
| the turn has an outcome, and `last_assistant_message` asks the User nothing, or an Escalation was opened in the turn | nothing |
| the turn has no outcome | `block`, with the open rows the session owns, the Role's outcome commands and `celestia turn done` |
| `last_assistant_message` asks the User a question and no Escalation was opened in the turn | `block`: ask the Agent that owns the answer, or open an Escalation |
| this is the eighth block in the turn, counted by the runner | nothing; the runner writes `turn.ended` `next: unsettled` and every row the session owns is overdue at once (RD-15) |

The runner counts its own blocks, because Claude Code's cap of 8 restarts at every tool call.

## The sweep

On every runner loop, for each overdue row:

1. Ring the owner again with one `inbox.item` that names the row and what settles it, and write
   `obligation.overdue` `action: rering`. Repeat on later loops up to `rering_cap` rings.
2. After the last ring, write one `obligation.overdue` `action: health` and one `obligation-overdue` problem in the
   next health digest. The digest's item goes to the Delivery Manager, as every digest item does; when the
   Delivery Manager owns the obligation, the item goes to the Operations Director instead.
3. If the row is still open `escalate_after_min` after its deadline, write one `obligation.overdue`
   `action: escalation` and open one Escalation to the User that names the Story by its title, the owner by name and
   job, what is missing and the default. For a message it names the sender and quotes the message. Row keys and ids
   go in its `Technical details` only (`04-egress-api/github.md`). An owner has at most one open Escalation: a later overdue row of the same owner is added to that
   question, not asked again.
   A question about an `item:` row waits while its owner still reads the inbox: the session is `busy`, or `idle` for
   less than `deaf_wake_min`, and its launch has no `session.ended`. No doorbell rings in a busy session, and a
   message once waited 75 minutes behind a helper with long tests. The wait ends 2 hours of awake time after the first
   deadline of the item (`CATCH_UP_LIMIT`). The rings and the health problem do not wait.
4. When the owner of an open owner question has no overdue row left and reached no restart limit, close the question
   with one comment that says why. A loop in which the records, the plan or the health file did not read closes
   nothing.

## A session that cannot act

A row can be overdue because its owner's session cannot act, not because the owner chose to wait. The runner
knows two such states from its own checks:

- `blocked-session`: the session waits on a prompt in its pane.
- `deaf-session`: the session is `idle` and its wake stays unproven for `deaf_wake_min`.

A session in either state for `blocked_session_restart_min` is restarted by the runner, inside AD-1's restart
limits and the `hold` flag, at most `session_restart_cap` times per session per Factory start. A restart is session health, not routing (AD-26): the restarted Agent reads its
inbox and decides. Only when `session_restart_cap` is reached does the runner open one Escalation, and it names
the cause it knows (`blocked-session`, `deaf-session`, or `claude-login` from `05-claude-code-integration/hooks.md`)
instead of "the owner has not acted".

Every write is keyed `runner:obligation:<key>:<attempt>`, so a replayed loop writes nothing twice. A ring is a
reminder: the owner still decides what to do.

## Settings

The deadlines and caps are named settings in `factory.toml` `[timeouts]` and in
`01-project-structure/configuration.md`: `item_outcome_wait_min`, `dispatch_refusal_loops`,
`build_result_wait_min`, `busy_no_progress_min`, `review_wait_min`, `review_verdict_wait_min`, `grade_wait_min`,
`parked_wait_min`, `claim_wait_min`, `plan_wait_min`, `deaf_wake_min`, `blocked_session_restart_min`,
`session_restart_cap`, `rering_cap` and `escalate_after_min`.
