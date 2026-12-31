# 02 — Factory Records

Every line in a `.factory/` log is one record: the envelope [`_envelope.schema.json`](_envelope.schema.json)
(`id`, `time`, `agent`, `kind`, `request_id`, D6) plus the kind's own fields at the top level (spine Conventions).
Records are the blackboard's state, not messages on a bus: a writer appends one under a file lock before its tool
call returns (AD-5). A reader ignores kinds and fields it does not know.

## Index

<!-- index:start -->
| Kind | Name | File (in `.factory/`) | Writer | Schema | Doc |
| --- | --- | --- | --- | --- | --- |
| `diary.journal` | Diary Journal | `<agent-dir>/diary/entries.jsonl` | owner Agent (`celestia diary add`) | `P_DIARY` | [diary.journal](diary.journal.md) |
| `diary.decision` | Diary Decision | `<agent-dir>/diary/entries.jsonl` | owner Agent (`celestia diary add`) | `P_DIARY` | [diary.decision](diary.decision.md) |
| `diary.lesson` | Diary Lesson | `<agent-dir>/diary/entries.jsonl` | owner Agent (`celestia diary add`) | `P_DIARY` | [diary.lesson](diary.lesson.md) |
| `memory.added` | Memory Added | `<agent-dir>/memory/entries.jsonl` | owner Agent (`celestia memory add`) | `P_MEMORY_ADDED` | [memory.added](memory.added.md) |
| `memory.retired` | Memory Retired | `<agent-dir>/memory/entries.jsonl` | owner Agent (`celestia memory retire`) | `P_MEMORY_RETIRED` | [memory.retired](memory.retired.md) |
| `handover.written` | Handover Written | `<agent-dir>/handover/notes.jsonl` | owner Agent (`celestia handover write`) | `P_HANDOVER` | [handover.written](handover.written.md) |
| `session.started` | Session Started | `<agent-dir>/sessions.jsonl` | runner | `P_SESSION_STARTED` | [session.started](session.started.md) |
| `session.ended` | Session Ended | `<agent-dir>/sessions.jsonl` | runner | `P_SESSION_ENDED` | [session.ended](session.ended.md) |
| `inbox.item` | Inbox Item | `<agent-dir>/inbox.jsonl` | runner (for the sender's command, or its own notice) | `P_INBOX_ITEM` | [inbox.item](inbox.item.md) |
| `inbox.acked` | Inbox Acked | `<agent-dir>/inbox.jsonl` | owner Agent (`celestia inbox`) | `P_INBOX_ACKED` | [inbox.acked](inbox.acked.md) |
| `hold.draft-cleared` | Hold Draft Cleared | `<agent-dir>/inbox.jsonl` | runner (`celestia hold <agent> --clear-draft`) | `P_HOLD_DRAFT_CLEARED` | [hold.draft-cleared](hold.draft-cleared.md) |
| `turn.ended` | Turn Ended | `<agent-dir>/turns.jsonl` | runner, for the owner's `celestia turn done`, or for the Stop contract when it lets an unsettled turn go | `P_TURN_ENDED` | [turn.ended](turn.ended.md) |
| `channel.created` | Channel Created | `channels/<name>.jsonl;` | runner, for the creator's command (`celestia channel create`) | `P_CHANNEL_CREATED` | [channel.created](channel.created.md) |
| `channel.member-added` | Channel Member Added | `channels/<name>.jsonl;` | runner, for the owner's or joiner's command (`celestia channel add-member`) | `P_CHANNEL_MEMBER` | [channel.member-added](channel.member-added.md) |
| `channel.message` | Channel Message | `channels/<name>.jsonl;` | runner, for `celestia channel post`; for `dm-*`, from the `PostToolUse` hook | `P_CHANNEL_MESSAGE` | [channel.message](channel.message.md) |
| `help.opened` | Help Opened | `help/requests.jsonl` | requester (`celestia help-request open`) | `P_HELP_OPENED` | [help.opened](help.opened.md) |
| `help.replied` | Help Replied | `help/requests.jsonl` | helper (`celestia help-request reply`) | `P_HELP_REPLIED` | [help.replied](help.replied.md) |
| `help.moved-up` | Help Moved Up | `help/requests.jsonl` | runner (clock) or requester (`celestia help-request move-up`) | `P_HELP_MOVED_UP` | [help.moved-up](help.moved-up.md) |
| `escalation.opened` | Escalation Opened | `escalations.jsonl` | DM, Review Lead or Operations Director (`celestia escalation open`) | `P_ESCALATION_OPENED` | [escalation.opened](escalation.opened.md) |
| `escalation.answered` | Escalation Answered | `escalations.jsonl` | the Agent that recorded the User's answer (`celestia decision record`) | `P_ESCALATION_ANSWERED` | [escalation.answered](escalation.answered.md) |
| `escalation.default-used` | Escalation Default Used | `escalations.jsonl` | runner | `P_ESCALATION_DEFAULT` | [escalation.default-used](escalation.default-used.md) |
| `escalation.closed` | Escalation Closed | `escalations.jsonl` | opener, or the Operations Director for an Escalation the runner opened (`celestia escalation open` with `close`) | `P_ESCALATION_CLOSED` | [escalation.closed](escalation.closed.md) |
| `decision.recorded` | Decision Recorded | `decisions.jsonl` | the Agent that heard the User (`celestia decision record`) | `P_DECISION` | [decision.recorded](decision.recorded.md) |
| `run.state-changed` | Run State Changed | `runs/<story-id>/state.jsonl` | the writer of the target state (canon Status transitions) | `P_RUN_STATE` | [run.state-changed](run.state-changed.md) |
| `run.build-result` | Run Build Result | `runs/<story-id>/state.jsonl` | runner | `P_BUILD_RESULT` | [run.build-result](run.build-result.md) |
| `branch.pushed` | Branch Pushed | `pushes.jsonl` | the caller's bound id, appended by the runner for its `celestia push` | `P_BRANCH_PUSHED` | [branch.pushed](branch.pushed.md) |
| `holdout.result` | Holdout Result | `runs/<story-id>/holdouts.jsonl` | App Validator (`celestia holdout result`) | `P_HOLDOUT_RESULT` | [holdout.result](holdout.result.md) |
| `cost.reading` | Cost Reading | `runs/<story-id>/cost.jsonl` | runner | `P_COST_READING` | [cost.reading](cost.reading.md) |
| `cost.summary` | Cost Summary | `runs/<story-id>/cost.jsonl` | runner | `P_COST_SUMMARY` | [cost.summary](cost.summary.md) |
| `grade.pr` | PR Graded | `runs/<story-id>/grades.jsonl` | runner | `P_GRADE_PR` | [grade.pr](grade.pr.md) |
| `grade.readiness` | Readiness Graded | `grades/readiness.jsonl` | runner | `P_GRADE_READINESS` | [grade.readiness](grade.readiness.md) |
| `review.verdict` | Review Verdict | `reviews/<pr>/<sha>.json` | Review Lead (`celestia review verdict`) | `P_VERDICT` | [review.verdict](review.verdict.md) |
| `blueprint.review` | Blueprint Review | `blueprint-reviews/<pr>/<sha>.json` | Operations Director (`celestia blueprint review`) | `P_BLUEPRINT_REVIEW` | [blueprint.review](blueprint.review.md) |
| `request.submitted` | Request Submitted | `requests.jsonl` | runner, on the request of the DM, the Operations Director or the PO (`celestia request`, `celestia board status`) | `P_REQUEST_SUBMITTED` | [request.submitted](request.submitted.md) |
| `request.done` | Request Done | `requests.jsonl` | runner | `P_REQUEST_DONE` | [request.done](request.done.md) |
| `request.refused` | Request Refused | `requests.jsonl` | runner | `P_REQUEST_REFUSED` | [request.refused](request.refused.md) |
| `lab.created` | Lab Created | `labs.jsonl` | runner, on the DM's `lab-create` | `P_LAB_CREATED` | [lab.created](lab.created.md) |
| `lab.destroyed` | Lab Destroyed | `labs.jsonl` | runner, on the DM's `lab-destroy` | `P_LAB_DESTROYED` | [lab.destroyed](lab.destroyed.md) |
| `wiki.proposed` | Wiki Proposed | `wiki-proposals/index.jsonl` | any Agent (`celestia wiki propose`) | `P_WIKI_PROPOSED` | [wiki.proposed](wiki.proposed.md) |
| `wiki.proposal-closed` | Wiki Proposal Closed | `wiki-proposals/index.jsonl` | Librarian (`celestia wiki write`, `celestia wiki decline`) | `P_WIKI_CLOSED` | [wiki.proposal-closed](wiki.proposal-closed.md) |
| `health.digest` | Health Digest | `health.jsonl` | runner | `P_HEALTH` | [health.digest](health.digest.md) |
| `obligation.overdue` | Obligation Overdue | `obligations.jsonl` | runner (the obligation sweep, every loop) | `P_OBLIGATION_OVERDUE` | [obligation.overdue](obligation.overdue.md) |
| `guard.alert` | Guard Alert | `alerts.jsonl` | runner, from a hook report | `P_ALERT` | [guard.alert](guard.alert.md) |
| `runner.sleep` | Runner Sleep | `runner/sleeps.jsonl` | runner | `P_SLEEP` | [runner.sleep](runner.sleep.md) |
<!-- index:end -->

## Payload schemas

One `P_*.schema.json` per shape. Kinds that share a shape share a schema (`diary.*` → `P_DIARY`); `dataRequired` in
the catalog adds what one kind needs more (`diary.decision` needs `reason`). Conditional rules (`if` / `then`) cover
fields that depend on another field, such as `reply: wait` needs `wait_minutes`.

## Rules every record follows

| Rule | Why |
| --- | --- |
| `agent` is the caller's fixed id, bound by its process tree, or `runner`. Never command input | AD-2: no Agent writes as another |
| `request_id` is the idempotency key. A repeat with the same fields returns the first record; with other fields it is refused (`CF104`) | AD-5: a call cut by a kill may already have taken effect |
| A record points to files with `refs`; it never pastes file content | FR-19, spine Conventions |
| No record carries Holdout Scenario text. `holdout.result` holds a scenario id and pass or fail; `guard.alert` holds a path or a command name | AD-10 |
| No field inside a record is named like an envelope field (`id`, `time`, `agent`, `kind`, `request_id`) | Records are flat; validation found two clashes, renamed to `story_kind` and `escalation_kind` |
| Times are ISO-8601 UTC; record ids are UUIDv7 | spine Conventions |

## How a writer is checked

The runner is the only writer (D20). Before it appends a record, for an Agent command or for itself, it validates the
record against `<kind>.schema.json` and refuses with `CF101`. At commit time it checks each diff against its own write
journal (AD-5), so a stray write by anything else is caught.

## Files and how to change them

| File | Role |
| --- | --- |
| `_catalog.json` | **Source**: kinds, names, files, writers, when, readers, examples, errors |
| `_envelope.schema.json`, `P_*.schema.json` | **Source**: envelope and payload schemas |
| `<kind>.schema.json`, `<kind>.examples.json`, `<kind>.md`, the Index above | **Generated**: `python3 tools/render_records.py` |

Payload schemas carry no `additionalProperties`: a record is flat, so each generated record schema closes the object
with `unevaluatedProperties: false` instead. This is the one difference from the skill's payload-schema rule.

## Checks

```sh
python3 tools/render_records.py
uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 \
  python <skill>/scripts/validate_json.py 02-factory-records .
uv run --with jsonschema --with referencing --with rfc3339-validator --with rfc3987 \
  python tools/check_records_negative.py
```
