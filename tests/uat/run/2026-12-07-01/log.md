# TC-9.20-01 run log — 2026-12-07-01 (all times UTC)

- 2026-12-06T19:53:07Z Preconditions: copied factory.toml to evidence/factory.toml.before; appended [timeouts] review_wait_min=2, item_outcome_wait_min=2, rering_cap=2, escalate_after_min=6.
- 2026-12-06T19:53:39Z Pushed commit d1996718 (timeouts) to origin/main; stopped the court.
- 2026-12-06T19:53:53Z Started the court in the GUI session (evidence/start.txt).
- 2026-12-06T19:54:56Z todo-cli.4 reached validating (state.jsonl).
- 2026-12-06T19:55:25Z Holdout results H-1..H-4 all pass at sha c151a7df.
- 2026-12-06T19:55:40Z Scenario 1: killed the Delivery Manager pane (evidence/s1-dm-killed-at.txt). DM had acked the pass at 19:55:32; no outcome recorded.
- 2026-12-06T20:15:53Z Scenario 1: escalation wait timed out after 1201s; no obligation.overdue record can be written. obligations.jsonl never created.
- 2026-12-06T20:17Z Scenario 1 FAIL: product warning "obligation-overdue is not a known record kind" (79 occurrences, first 19:40:35, last 20:15:35). Evidence: s1-sweep-errors.log, s1-sweep-errors-story.log, s1-*.jsonl.

- 2026-12-06T20:17:27Z Scenario 2: restart started; `celestia stop` first refused because cwd was not the product repo ("Run celestia inside the product repo..."). Retried from $PRODUCT_ROOT.
- 2026-12-06T20:22:33Z Scenario 2: start BLOCKED: "grades/readiness.jsonl: request id runner:readiness:start:102ff614d5ce was used with different input; use a new request id". The staging CI check flipped ci-green fail->pass between the 19:53:46 and 20:22 grades.
- 2026-12-06T20:26:20Z Scenario 2: clean stop (191 s), start failed with the same readiness collision.
- 2026-12-06T20:29:01Z Scenario 2: recovered the start by deleting the stale readiness line (evidence/s2-readiness-before.jsonl, s2-readiness-conflict.jsonl) and stopping the 20:26 runner that had cached it. Court restarted; DM pane %2 back.

- 2026-12-06T20:29:32Z Scenario 4: SEEDED path (Story 9.19 not built). Killed DM pane; appended one inbox.item item:0584738f-4795-497d-9c30-e3a1a8ef4d39 and one turn.ended next=unsettled at 2026-12-06T20:29:33.517561Z. acked=0 overdue=0 before the sweep.
- 2026-12-06T20:32:34Z Scenario 4 FAIL: no rering for item:0584738f after 181 s; same sweep error "obligation-overdue is not a known record kind" (evidence/s4-sweep-errors.log).

## Result

- Scenario 1: FAIL. The validating row `run:todo-cli.4:validating:01a24cec-7abb-74fa-a7e2-beb486e7afd2` was rung (notice at 19:57:28) but no `obligation.overdue` record was written. 79 sweep errors "obligation-overdue is not a known record kind". No health problem, no Operations Director item, no Escalation.
- Scenario 2: BLOCKED. Restart failed twice on `runner:readiness:start:102ff614d5ce` request-id reuse (staging CI ci-green flipped fail->pass). Recovered by removing the stale readiness line. `todo-cli.5` never dispatched; no rering possible.
- Scenario 3: NOT RUN. `todo-cli.6` never dispatched (runs/ holds only `todo-cli.4`, stuck at validating). Restart also blocked.
- Scenario 4: FAIL (seeded path, 9.19 not built). Item `item:0584738f-4795-497d-9c30-e3a1a8ef4d39` and a seeded `turn.ended next=unsettled` at 20:29:33.517561Z; acked=0 overdue=0 before; no rering after 181 s; same record-kind error.
- Budget at end: spent 78.8638 of 250.0 USD (32 %), guard normal.
- Court at end: running, 6 agents (DM pane %2 live), runner alive; obligations.jsonl absent (defect above). Health problems: seeded item, worktree-stale:po, timer:publishing.loop.

- 2026-12-06T20:37:45Z Court restored: stop (all agents saved), removed the seeded inbox.item and turn.ended, start succeeded. Agents: Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday, Jean. DM pane live.
