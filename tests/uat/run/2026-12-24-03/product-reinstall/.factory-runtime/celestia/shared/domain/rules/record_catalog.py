"""Generated from `designs/02-factory-records/_catalog.json` and `designs/03-ingress-api/_api.json`
by `tools/render_record_catalog.py`.

`celestia records tail`, `celestia records search` and `celestia records show` read this file, so the
runner needs no design package at run time (D3, AD-5). Edit the design and run the script; do not edit
this file.
"""

# fmt: off
RECORDS: tuple[dict[str, object], ...] = (
    {
        "name": "diary",
        "kinds": ("diary.journal", "diary.decision", "diary.lesson",),
        "root": "agent",
        "path": "diary/entries.jsonl",
    },
    {
        "name": "memory",
        "kinds": ("memory.added", "memory.retired",),
        "root": "agent",
        "path": "memory/entries.jsonl",
    },
    {
        "name": "handover",
        "kinds": ("handover.written",),
        "root": "agent",
        "path": "handover/notes.jsonl",
    },
    {
        "name": "sessions",
        "kinds": ("session.started", "session.ended",),
        "root": "agent",
        "path": "sessions.jsonl",
    },
    {
        "name": "inbox",
        "kinds": ("inbox.item", "inbox.acked", "hold.draft-cleared",),
        "root": "agent",
        "path": "inbox.jsonl",
    },
    {
        "name": "channel",
        "kinds": ("channel.created", "channel.member-added", "channel.message",),
        "root": "channel",
        "path": "channels/{channel}.jsonl",
    },
    {
        "name": "help",
        "kinds": ("help.opened", "help.replied", "help.moved-up",),
        "root": "factory",
        "path": "help/requests.jsonl",
    },
    {
        "name": "escalations",
        "kinds": ("escalation.opened", "escalation.answered", "escalation.default-used", "escalation.closed",),
        "root": "factory",
        "path": "escalations.jsonl",
    },
    {
        "name": "decisions",
        "kinds": ("decision.recorded",),
        "root": "factory",
        "path": "decisions.jsonl",
    },
    {
        "name": "run-state",
        "kinds": ("run.state-changed", "run.build-result",),
        "root": "story",
        "path": "runs/{story_id}/state.jsonl",
    },
    {
        "name": "holdouts",
        "kinds": ("holdout.result",),
        "root": "story",
        "path": "runs/{story_id}/holdouts.jsonl",
    },
    {
        "name": "staging-holdouts",
        "kinds": ("holdout.result",),
        "root": "factory",
        "path": "grades/staging-holdouts.jsonl",
    },
    {
        "name": "cost",
        "kinds": ("cost.reading", "cost.summary",),
        "root": "story",
        "path": "runs/{story_id}/cost.jsonl",
    },
    {
        "name": "grades",
        "kinds": ("grade.pr",),
        "root": "story",
        "path": "runs/{story_id}/grades.jsonl",
    },
    {
        "name": "readiness",
        "kinds": ("grade.readiness",),
        "root": "factory",
        "path": "grades/readiness.jsonl",
    },
    {
        "name": "threads",
        "kinds": ("review.thread",),
        "root": "story",
        "path": "runs/{story_id}/threads.jsonl",
    },
    {
        "name": "requests",
        "kinds": ("request.submitted", "request.done", "request.refused",),
        "root": "factory",
        "path": "requests.jsonl",
    },
    {
        "name": "labs",
        "kinds": ("lab.created", "lab.destroyed",),
        "root": "factory",
        "path": "labs.jsonl",
    },
    {
        "name": "wiki-proposals",
        "kinds": ("wiki.proposed", "wiki.proposal-closed",),
        "root": "factory",
        "path": "wiki-proposals/index.jsonl",
    },
    {
        "name": "health",
        "kinds": ("health.digest",),
        "root": "factory",
        "path": "health.jsonl",
    },
    {
        "name": "alerts",
        "kinds": ("guard.alert",),
        "root": "factory",
        "path": "alerts.jsonl",
    },
    {
        "name": "sleeps",
        "kinds": ("runner.sleep",),
        "root": "factory",
        "path": "runner/sleeps.jsonl",
    },
    {
        "name": "turns",
        "kinds": ("turn.ended",),
        "root": "agent",
        "path": "turns.jsonl",
    },
    {
        "name": "obligations",
        "kinds": ("obligation.overdue",),
        "root": "factory",
        "path": "obligations.jsonl",
    },
    {
        "name": "pushes",
        "kinds": ("branch.pushed",),
        "root": "factory",
        "path": "pushes.jsonl",
    },
)
