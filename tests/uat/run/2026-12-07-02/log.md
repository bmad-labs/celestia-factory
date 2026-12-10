# TC-9.20-01 run log — 2026-12-07-02 (all times UTC)

## Preconditions

- 2026-12-06T21:18:42Z VM `factory-lab` running. Court started 21:15 (7 sessions: PO Nahida, Architect Zhongli, Delivery Manager "Domain Keeper" %2, Review Lead Neuvillette, Operations Director Asmoday, lab-1 Dev Xiangling, lab-1 Validator Keqing). `todo-cli.4` claimed 21:17:01, building 21:17:13.
- 2026-12-06T21:18:42Z `factory.toml` already carried the lowered `[timeouts]` (review_wait_min=2, item_outcome_wait_min=2, rering_cap=2, escalate_after_min=6) from commit d1996718 on `main`; the keys were not edited. `budget_usd_per_day = 250.0` kept. Pristine pre-test file copied as `evidence/factory.toml.before`.
- 2026-12-06T21:18:42Z Product `origin/main` carries the runtime under test: `git show origin/main:.factory-runtime/VERSION` = 0.1.0 = `runtime/VERSION`, and the deployed `celestia/` matches the source tree (`diff -r` empty), including `obligation.overdue.schema.json`.

## Scenario 1 — a validation pass nobody acts on

- 2026-12-06T21:21:43Z `todo-cli.4` reached `validating` at sha b9c23139 (record 01a24d3b-eefb-75a3-ac5c-d1c3f08ce8b7).
- 2026-12-06T21:22:18Z Holdout results H-1..H-4 all pass at b9c23139.
- 2026-12-06T21:22:18Z HARNESS ERROR: the case's holdout wait (`grep -q '"story_id":"todo-cli.4"'` inside `sh -c` over `ssh`) lost its inner quotes CLI-side, so it never matched although the record was present. The Delivery Manager pane was not killed. Attempt 1 is NOT RUN: the pane kill is a precondition of the scenario.
- 2026-12-06T21:24:18Z Deadline of `run:todo-cli.4:validating:01a24d3b-eefb-75a3-ac5c-d1c3f08ce8b7`.
- 2026-12-06T21:24:41Z `rering` attempt 1. 2026-12-06T21:25:50Z `rering` attempt 2. Two `inbox.item` `notice` to the Delivery Manager; each `request_id` carries the obligation key; each `summary` is "Overdue for Domain Keeper: decide the next step after the holdout results for todo-cli.4".
- 2026-12-06T21:26:37Z The Review Lead moved `todo-cli.4` to `reviewing` (PR 99). The row settled 42 s after ring 2 and 3 min 41 s before `escalate_after_min`, so no `health` and no `escalation` record for the key. That is the designed "late outcome stops the sweep" answer, but it is not this scenario's condition.
- 2026-12-06T21:29:46Z Review verdict on PR 99: `send-back`, finding 1 blocking: SPEC.md Non-goals forbid a command beyond `add`, `list` and `done`; Stories .4/.5/.6 were added to the plan without a Blueprint change.
- 2026-12-06T21:31:05Z PO scope decision: `todo-cli.4`/`.5`/`.6` are out of scope as the Blueprint stands; the PO opens a Plan PR to drop them and tells the DM to close PR 99 and not claim 5 or 6.
- 2026-12-06T21:33:39Z Review Lead opened Escalation issue 105 ("Do you want `todo count`, `todo clear` and `todo stats` built?") on `todo-cli.4`, default A (keep them out).
- 2026-12-06T21:33:53Z Delivery Manager parked `todo-cli.4` (`reason`: "Plan PR #104 drops todo-cli.4 as out of scope"). A parked Story with an open Escalation opens no obligation row, so no retry validating pass can happen.
- 2026-12-06T21:34:13Z Armed `arm-s1.sh` to kill the Delivery Manager pane at the next validating pass; no pass came by 22:10.
- RESULT: NOT RUN. The key's sequence is `rering/1/21:24:18Z`, `rering/2/21:24:18Z`, then settled. No `health`, no `escalation` for the key, no Escalation issue naming the Delivery Manager.

## Scenario 2 — a late outcome stops the sweep

- 2026-12-06T21:53:42Z `celestia stop` exit 0; 21:53:56Z start in the GUI session exit 0 (no readiness request-id collision: the grade_readiness fix holds). Evidence `s2-stop.txt`, `s2-start.txt`.
- 2026-12-06T21:53:56Z Delivery Manager pane back (%2). Typed the case's hold instruction into its pane, `s2-instructed-at.txt`.
- 2026-12-06T21:53:56Z..22:06:19Z No `todo-cli.5` run ever appeared (`runs/` held only `todo-cli.4`). The DM never claimed .5 or .6: it answered the PO's scope decision and parked .4. No `run:todo-cli.5:validating` key could exist, so no first ring could be waited on.
- RESULT: NOT RUN. `s2-obligations.jsonl` is empty; `s2-run-state.txt` records the missing run.

## Scenario 3 — a runner restart keeps the same keys and deadlines

- 2026-12-06T22:06:19Z `todo-cli.6` never entered a lab. No `run:todo-cli.6:validating:<id>` key exists, so there is no key with one ring to compare across a restart.
- RESULT: NOT RUN. `s3-not-run.txt`.

## Scenario 4 — `turn.ended` `unsettled` makes owned rows overdue at once

- 2026-12-06T21:49:58Z Killed the Delivery Manager pane (%2); `s4-dm-killed-at.txt`.
- 2026-12-06T21:49:58Z Appended one `inbox.item` `item: message`, id 04aba564-de61-4431-acd8-a0c1bf33a2eb, `request_id` `uat:9-20:s4:item:...`; `acked=0 overdue=0`; `s4-item-before.txt`, `s4-item-record.jsonl`.
- 2026-12-06T21:49:59Z SEEDED: appended one `turn.ended` `next: unsettled` for the DM session b9fc0261 (`blocks: 8`, `reason: "TC-9.20-01 scenario 4"`), time 2026-12-06T21:49:59.292496Z. Story 9.19 is not built, so the seeded path is the only path that ran. `s4-unsettled-at.txt`.
- 2026-12-06T21:50:23Z `rering` attempt 1 for `item:04aba564-...`, deadline `2026-12-06T21:49:59Z` = the `turn.ended` second, 30 s after the seed and 1 min 35 s before the item's own deadline (21:51:58Z). `s4-obligations.jsonl`.
- RESULT: PASS.

## Cleanup

- 2026-12-06T22:10:56Z Court stopped (exit 0); removed the one seeded `inbox.item` and the one seeded `turn.ended` line; restored `factory.toml` from `evidence/factory.toml.before`, commit e67ab6c7, pushed to `origin/main`.
- 2026-12-06T22:11Z Closed Escalation issue 113 with a comment naming this case. Issue 105 left open: it is the User's Blueprint-scope decision, not a test artifact.

## Result

- Scenario 1: NOT RUN. Attempt 1 lost the pane kill to a harness quoting fault; the retry is impossible because the court parked `todo-cli.4` at 21:33:53 on its own scope decision (Escalation 105) after 2 rings.
- Scenario 2: NOT RUN. `todo-cli.5` was never dispatched.
- Scenario 3: NOT RUN. `todo-cli.6` was never dispatched.
- Scenario 4: PASS (seeded path, Story 9.19 not built).
- Defect in the fixture, not in 9.20: commit cf53780 seeded three Stories whose commands the product's SPEC.md Non-goals forbid, so the court correctly refused them. Scenarios 1–3 need a Blueprint Change PR (count/clear/stats) or three Stories that the Blueprint allows.
- Budget: 101.1694 of 250.0 USD (40 %), guard normal.
- Court at end: stopped, config restored, 7 sessions saved.
