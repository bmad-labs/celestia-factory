# Run 2026-12-06-03 — user journey re-run after Epic 9

Host `factory-lab` (Tart, headless), real court, Claude Code 2.1.308, real GitHub App, scratch repo
`bmad-labs/celestia-factory-test`. Factory source `main` at `cdfe3e17` (Epic 9 closed), installed with the
packed installer. The journey is the one in `../2026-12-03-journey/journey-map.md`: the operator acts as the
User only, through GitHub answers and typed lines in an Agent pane.

**Verdict: FAIL against RETRO-9-05 (journey PASS with no babysitter).** The court built and merged the
whole Todo CLI to `staging` (3 setup Stories, 3 features, 1 fix from a User issue) in 2 h 33 min, with
no hung call. But it needed **3 operator workarounds**, against 17 on 2026-12-03. 6 findings are blockers (R10, R11, R14, R18, R21, R24); `findings.md` has all 24.

## Start state

| Item | Value |
| --- | --- |
| Product `main` = `staging` | `05addacf`: tree of `e359b53` (2026-12-03 start) plus the fresh install from `cdfe3e17` |
| GitHub | 0 open PRs, 0 open issues, branches `main` and `staging` only |
| Factory home | no state branch, no Lab, no Role worktree; `runtime.json` and `meter.json` kept |
| Deployed runtime | `93b349da` at 02:22:39Z |

## Journey

| Step | Result | Time | Notes |
| --- | --- | --- | --- |
| 1.1 Install | PASS | 02:14 | 5 tools pass, 10 config files kept (D28) |
| 1.2 Start | PASS | 02:22 | 5 Agents, skill check, view opened; text slip R2 |
| 1.3 Plan PR | PASS | 02:27 | Draft #78, assigned, read-back, gaps, one question, `depends_on` listed |
| 1.4 User `yes` | PASS | 02:29 | Decision recorded, merged 90 s after the answer |
| 2.1 Lab and claim | PASS with R6 | 02:30 | Lab 1, Dev Xiangling, Validator Keqing |
| 2.2 Story loop | FAIL | 02:31-04:24 | R10, R11, R14, R17, R19, R21 stalls; #91 and #92 later ran clean: Gold, no User step |
| 2.3 Escalations | PARTIAL | | #79, #85, #86 clear and correct; #83 stale (R14b); #84/#89/#90 repeat (R16, R22); one reply lost (R18) |
| 2.4 Setup PR merge | PASS with R8 | 02:39, 02:49 | `main` → `staging` sync wrote `done` for both |
| 3.1 Release report | FAIL | | Never opened (R24) |
| 3.2 User tries `staging` | PASS | 04:44 | Every PRD command works; 48 tests pass (`uj3-customer-test.txt`) |
| 3.3 User issue to Story | PASS | 04:44-04:55 | #94 → Plan #95 → PR #96 Gold, merged in 10 min; DM answered the issue |
| 4.x Proposal | NOT RUN | | The daily review ran at 02:23; the next is tomorrow |

## Workarounds (each is a finding)

1. 03:04 R11: the User ran the two cleanup commands from Escalation #85.
2. 03:18 R18: the User typed the #86 answer into the Operations Director pane.
3. 03:51 R21: the User told the Delivery Manager in its pane that PR #81 had a new head.

Plus R24: the User tried `staging` without a Release report.

## Compared with 2026-12-03

| Measure | 2026-12-03 | 2026-12-06-03 |
| --- | --- | --- |
| Operator workarounds | 17 | 3 |
| Stuck `celestia` calls killed | 8 | 0 |
| Features merged to `staging` | 1 (folded) | 3 + 1 fix |
| Stories merged with no User step | 0 | 3 (#91, #92, #96, all Gold) |
| Release report | none | none |

## Budget

`budget.json` 61.78 USD for 2026-12-06, equal to the Role sum. About 48 USD is this run; the rest is
the 2026-12-06-02 run earlier today.

## Cleanup

- Closed the answered Escalations #84, #89, #90 and the fixed issue #94 as the User.
- `celestia stop` in 75 s: "Stopped. No Agent runs."; no runner, launchd job or tmux server left.
- Merged branches stay on the scratch repo; the next reset removes them.
- Guest credential helper and temp clone removed. Evidence copied to the host; no secret in it.
- `tart-box stop`; `tart-box status` says `factory-lab is off`.

## Evidence

`log.md` (timeline), `findings.md`, `evidence/` (install, start, Plan PR, Escalations, setup PR,
customer test, `pre-reset/`, `final/` records, reviews, runner log tail, redacted sessions).
