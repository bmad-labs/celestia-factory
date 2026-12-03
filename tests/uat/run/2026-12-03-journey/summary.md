# User journey run — 2026-12-03 — summary

A real use of the Factory on `factory-lab`, product `bmad-labs/celestia-factory-test`, Todo CLI Blueprint.
Operator acted as the User. Start 14:45 UTC, stop 17:07 UTC (2 h 22 min). Plan: `journey-map.md`.
Findings with evidence: `findings.md`. Timed operator actions and workarounds: `log.md`. Records, panes,
GitHub state and runner log at the end: `evidence/final/`.

## Result

| Journey | Result | Notes |
| --- | --- | --- |
| UJ-1 Hand over a Blueprint | PASS with defects | Start in 21 s; plan approved and merged (Plan PR #35). The PO asked the split question only in its pane (J8) |
| UJ-2 Answer only real decisions | PASS with defects | Escalation #33 (board) and Silver Escalation #44; Blueprint Change PRs #36, #39; Setup PRs #37, #41; refresh Plan PRs #38, #42 |
| UJ-3 Test the Release on `staging` | PARTIAL | The Todo CLI at `staging` `4f43362` works as the PRD says; 35 tests and all four Holdout Scenarios pass. Issue #46 (empty task) became fix Plan PR #47 (FR-14). No Release report arrived (FR-13) |
| UJ-4 Review a Proposal | PASS | The Operations Director found two runner bugs and opened Proposals #43 and #48; the User merged both |

The Feature merged into `staging` at 16:40:59 (PR #40). It needed 17 logged operator workarounds (`log.md`,
`WORKAROUND` lines): kills of stuck calls, nudges in panes, one hand merge of `main` into `staging`, and one
second `celestia start`. The two answers typed into the PO's pane (J8) are User answers, not counted.

## Findings

| Id | Severity | Finding |
| --- | --- | --- |
| V1 | Blocker | A `celestia` call waits forever when its command holds any `<` (heredoc, quoted `<title>`, file redirect): 9 calls on 6 Agents |
| J1 | Medium | The board owner is always the User's account; an org repo has no working board |
| J2 | Low | The gh tripwire blocks `gh run list` |
| J3 | High | A heredoc with an apostrophe is refused as a GitHub write (`CF204`) |
| J4 | Low | A write outside the worktree is reported as a Protected path |
| J5 | High | A User reply on GitHub reaches the Agent without the User's words (seen twice) |
| J6 | High | An Agent asks the User with `AskUserQuestion` in its pane and waits there |
| J7 | Medium | After a first install the runner runs from the User's checkout |
| J8 | High | The PO asks the split question only in its pane; nothing reaches GitHub |
| J9 | Low | DM skill "one or two Labs" against spine "one Lab per work unit" |
| J10 | Low | Claims fail for about 40 s after a Plan merge; `sync-staging` is not built (`CF611`) |
| J11 | Blocker | A Dev turn end is judged as a build end; the build is killed after 180 s |
| J12 | Low | A `story-end` stop is recorded as `window-closed` |
| J13 | High | A setup PR to `main` carries the whole `staging` state |
| J14 | Blocker | Merging a setup PR breaks the `main` → `staging` sync, and only the runner log says so |
| J15 | High | No Role asks the Review Lead to review an in-Epic Plan PR |
| J16 | Blocker | A Story no Holdout Scenario covers cannot pass the review gate |
| J17 | Blocker | The runner refuses a `criterion` result against its own contract |
| J18 | Medium | An exclude pathspec counts as a holdout read and marks the session for good |
| J19 | High | After a PR-only Dev session nothing tells the DM; Lab Agents have no contacts; Agents promise timed rechecks |
| J20 | High | A Dev session that ran `final-save` stays alive and blocks the re-dispatch |
| J21 | Blocker | A Quality Contract value can come from a stderr warning; the gate passes or fails on a hash |
| J22 | High | No Agent can read why a CI check failed |
| J23 | High | Every added dependency is flagged "unplanned", so the PR turns Silver |
| J24 | Medium | The Silver Escalation quotes no code and recommends nothing |
| J25 | High | A quick-flow Retro PR can never merge |
| J26 | High | A merged runner fix never reaches the running runner |

Also seen: the Operations Director missed its final save twice (runtime update 16:55, stop 17:07); after
`celestia stop` (196 s, `Stopped. No Agent runs.`), `celestia status` still answers "The Factory runner is
not running" with exit 1 (D10).

## What went well

- Escalation #33 met the 30-second rule: point first, code quoted, options, recommendation, safe default.
- The Review Lead sent two Plan PRs back with real findings and approved the fixed heads.
- The App Validator refused to invent a `scenario_id`, and the DM refused to guess the User's words.
- The Operations Director diagnosed J11, J21 and J25 on its own and fixed two of them through Proposals.
- `staging` validation (AD-20) ran all four Holdout Scenarios after the merge, unasked.

## Not observed

The Release report (FR-13), the fix Story to merge, the unit-end restart (FR-35), a Gold auto-merge (J23
made every PR Silver), and the 90 % budget stop.

## Cost and state left behind

- Spend: 62.78 USD at 16:48, `Budget used today: 70 %` at the stop (100 USD cap); the run used about
  56 USD.
- Scratch repo `bmad-labs/celestia-factory-test`: `main` holds BMAD 6.12.4, the Factory, the Todo CLI
  Blueprint with holdouts and Proposals #43 and #48; `staging` holds the Todo CLI. Open: issues #44
  (answered, not closed) and #46; PRs #45 (Retro) and #47 (fix plan).
- Factory home on the guest is kept for investigation. The court is stopped; the VM is off.
- Harness added during the run: `tests/uat/harness/court_watch.sh`, `court_snapshot.sh`, and the guide
  section "Watching a live court for a stop, a hang or silence".
