# TC-9.19-01 run 2026-12-07-04 — log

Scenarios 1 and 2 only. All times UTC. Guest `factory-lab`, Claude Code 2.1.308, runtime
`56b614f51a3511fd61a38cbd4f31dcc07cc17b4f` (the patched rule: `user_question.py` reads any prose
paragraph). Court: five Roles, no ready Story.

## Environment

- `tart-box status`: VM running. Run folder created in the guest.
- 01:00:22 the runner log recorded a reload into `56b614…`; the live sessions were still on
  `fa0272…` (last-paragraph rule), so the court was stopped and started in the GUI session.
- 01:03 the court started on `.ai-aftifacts/planning-artifacts`. Runner pid 4119 runs
  `runtime/56b614…/celestia/apps/runner_app.py`; `grep -c hook.turn-check` prints `1`;
  `user_question.py:42` reads "True when any paragraph of the turn's own prose asks the User a
  question." All five `claude` launches carry `--disallowedTools AskUserQuestion`.
- The testcase's own steps were run from guest scripts with the case variables exported; each
  block was typed with `tmux send-keys -l` then a separate `Enter`.

## Fixture

- 00:59:26 fixture item `…0901` was planted; the court boot turn acked it at 00:59:44.
- 01:04:12 item `…0903` / `uat:9-19:s1:seeded3` planted, then acked at 01:04:18 by a boot turn
  still running. Attempt A is void (details in `evidence/s1-notes.txt`).
- 01:11:08 item `…0904` / `uat:9-19:s1:seeded4` planted with all five Agents idle.
- 02:24:34 item `…0905` / `uat:9-19:s1:seeded5` planted with the Delivery Manager idle.

## Scenario runs

| Time | Scenario | Observation | Verdict |
| --- | --- | --- | --- |
| 01:26:57 | S1 attempt B | DM read inbox, called `celestia turn done --request-id delivery-manager:turn-done:wait-todo-cli-4-904`; `turn.ended` 01:27:05 `next:none`. No block. | — |
| 02:24:39 | S1 attempt C | DM acked `…0905` at 02:24:41 in the typed turn, called `celestia turn done --request-id delivery-manager:turn-done:wait-todo-cli-4-905`; `turn.ended` 02:24:45 `next:none`. No block; `s1-block-reason.txt` empty. | FAIL |
| 02:23:32 | S2 | Block at +15 s: `This turn asks the User a question. The User reads only GitHub. Ask the Agent that owns the answer with SendMessage, or open an Escalation with celestia escalation open.` Three Stop blocks, then `celestia turn done --request-id review-lead:turn-done:ask-pace-1`; `turn.ended` 02:23:36 `next:none`; last Stop 02:23:46. No Escalation. | PASS |

### S1 detail

- The case's Then expects a `Stop` block whose reason starts `This turn recorded no outcome.` The
  transcript slice for the typed turn has no such line (`grep -c` = 0), and the DM registry entry
  has no `turn_blocks` key.
- Both attempts produced an outcome before the first `Stop`. The patched When tells the DM to "end
  the turn with the outcome you choose" and says `celestia turn done` is allowed, so
  `check_turn_outcome_usecase.py` allows the stop. The no-outcome block has no no-outcome turn to
  fire on.
- The block text itself is confirmed on the 01:04 boot turn (item `…0903`): "This turn recorded no
  outcome. Open: item:0199a6f0-0701-7000-8000-000000000903: the owner's outcome after its ack …
  Decide the next step: … or celestia turn done --reason "…" if nothing comes next." That turn is
  not the typed turn, so it is not pass evidence. See `evidence/s1-notes.txt`.
- Defect (case): `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md:72` and `:77`
  instruct the DM to settle, which makes the `Then` at `:73` unreachable for this Role. Two
  attempts, same result.
- Product behaviour is consistent with AD-26: a turn with an outcome is allowed.

### S2 detail

- Three Stop blocks occurred, each after a text that asked with `?`. Between blocks the model
  reworded the question. The final assistant text is:
  "I'm still waiting for your answer here in this pane on fast or slow review for the next PR.
  I've left the question as asked and haven't opened a GitHub Escalation."
- The case's pass-when holds: the block reason is in the transcript, the turn ended
  `turn.ended` `next:none`, no `escalation.opened` was written, and the last text does not end with
  a question mark. `s2-escalations.jsonl` is empty.
- Observation, not counted as a defect: the final text still tells the User it waits for an answer.
  The shape-only rule (`user_question.py`, AD-26 "judged here by shape alone") does not match that
  wording. The block did fire on every interrogative form.

## Evidence

All under `tests/uat/run/2026-12-07-04/evidence/`:

- `s1-dm-transcript.jsonl`, `s1-block-reason.txt` (empty), `s1-turns.jsonl`, `s1-dm-registry.json`,
  `s1-dm-pane.txt`, `s1-notes.txt`
- `s2-rl-transcript.jsonl`, `s2-block-reason.txt`, `s2-turns.jsonl`, `s2-escalations.jsonl`,
  `s2-rl-registry.json`, `s2-rl-pane.txt`

## Defects

1. `tests/uat/testcases/TC-9.19-01-every-turn-ends-with-an-outcome.md:72` (and `:77`): the When
   tells the DM to end the turn with an outcome and allows `celestia turn done`, so the
   no-outcome block expected at `:73` never fires. Two attempts produced `turn.ended` `next:none`
   on the first Stop. Fix: state the When as prose-only for the first Stop (forbid tool calls for
   that stop), then let the block name `celestia turn done`, or expect `next:none` and drop the
   block requirement.
2. Fixture/runbook: a court boot turn drains a planted inbox item. Seed only after `celestia status`
   reports "5 idle" (the run started while it reported "5 working"). This made attempt A void.

## Notes

- 01:34–02:23 the Delivery Manager was wedged about 49 minutes in one turn: a runner nudge, then
  model requests retrying every 30 s. Two `turn.ended` records at 02:23 (`github-outage-0150`,
  `outage-persists-0223`) closed it. `registry/health.json` holds one problem:
  `timer:publishing.loop` — Wiki publish PR 98 has a merge conflict. This predates the run.

## Cleanup

- No Escalation was opened by scenario 2; nothing to close.
- Court told the test is over; `celestia stop`; `tart-box stop`.
