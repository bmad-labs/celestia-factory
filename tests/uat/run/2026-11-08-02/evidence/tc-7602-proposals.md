
A Proposal changes the Factory itself: a rule, an Agent Profile, a skill, `_bmad/custom/` or a workflow
(FR-25). You open it as a PR, and the User is the only approver. Nothing changes until the User merges.

Keep one Proposal to one small change. Work in your own worktree, on a `proposal/<slug>` branch, and
commit with your two trailers. The PR base is `main`, and the kind sets it, so never choose a base.

Write for a reader who has not seen your evidence. Open with a plain summary in the User's words, then
carry these sections. The runner checks every Proposal before it calls GitHub, and refuses a body with a
missing or an empty part with `CF101`, naming the part:

- `## Evidence`: the report, record, issue or PR the change stands on. Give at least one link or path,
  one line per item.
- `## Metric`: the one metric the change should move, as `SM-<n>`, with its direction — raise, lower, keep
  — and the amount: a percentage, a number, or `keep`.
- `## Past cases`: the result of running the change over past finished Stories: which Stories you used,
  and how each one ended.
- `## Cost`: a cost Proposal adds this section. It holds the expected cost per finished Story, from past
  Stories, and the expected effect on quality.

A cost Proposal changes what a finished Story costs: a stronger or cheaper model, a higher or lower
effort, a larger or smaller compaction window, or a script in place of LLM turns. It must not expect a
drop in SM-2, SM-3, SM-5 or SM-8, and its `## Cost` section must state that it keeps them.

Check the Proposal before you open it. Run the change over a few past finished Stories, and write the
result of each one in `## Past cases`. A Proposal the Factory cannot check is not ready for the User.

A finding in the Blueprint is not a Proposal. Ask the PO Agent to open a Blueprint Change PR for scope,
or the Architect Agent for design.

Run `celestia push`, then `celestia pr open` with `request_id`, `kind: proposal`, `branch`, `title`,
`summary` and `body`:

    celestia push --request-id "operations-director:push:cheaper-review" --branch proposal/cheaper-review
    celestia pr open <<'JSON'
    {"request_id": "operations-director:pr:cheaper-review", "kind": "proposal", "branch": "proposal/cheaper-review", "title": "Move the Review Lead to Sonnet", "summary": "One review costs about 10 % less, and the grade does not move.", "body": "<the summary and the four sections above>"}
    JSON

The User merges a Proposal. You never merge one; no Agent and no runner merges one. After the merge, the
locked deploy applies the change (Story 1.17), and the next daily reports say whether the metric moved.
When SM-2, SM-3, SM-5 or SM-8 drops after a merged Proposal, the next daily report says so, and you open
a rollback Proposal that names the change and the drop.

