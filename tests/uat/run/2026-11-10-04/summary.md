# Run 2026-11-10-04 — TC-E2E-01, the whole User workflow

Case: `tests/uat/testcases/TC-E2E-01-the-user-workflow-from-the-tool-gate-to-a-clean-stop.md`
Boot: `tart-box gui` (the window was up, because the case reads the screen)
Verdict: **PARTIAL** — 7 of 8 scenarios PASS; the approval-gate scenario passed only after three User
corrections, and the defects below are the reason.

## Result per scenario

| Scenario | Result | Evidence |
| --- | --- | --- |
| The tool gate passes | PASS — 5 tool lines `ok`, `All 5 tools pass.`, the `claude` line names the Factory's own binary | `evidence/tc-e2e01-install-check.txt` |
| `start` launches five Agents and opens the view | PASS — five names, the two-tab view line, no `CF6` code | `evidence/tc-e2e01-start.txt` |
| The view is two tabs, five panes and one placeholder | PASS for the tmux shape; **unverified** for the iTerm2 presentation | `evidence/tc-e2e01-tmux-windows.txt`, `-tmux-panes.txt`, `-labs-placeholder.txt`, `-view.png` |
| `status` answers in plain words | PASS — 3 lines, `Running.`, the budget line, one question line | `evidence/tc-e2e01-status.txt` |
| Claude Code is signed in | PASS — `Claude Code is logged in (claude.ai).`, no URL | `evidence/tc-e2e01-auth.txt` |
| The approval gate closes with one Decision Record | PASS after three corrections — `subject: split`, `user_words: "Approved."`, `copy_url` on PR #11 | `evidence/tc-e2e01-po-question.txt`, see D3 |
| The records are the audit trail | PASS — 14 `state:` commits, one per minute; `channel.created` once; `status --json` carries 5 Agents | `evidence/tc-e2e01-*.json`, `-state-log.txt` |
| `stop` saves and leaves nothing running | PASS — 4 `claude` panes → 0 in 40 s, runner gone, `no server running` | `evidence/tc-e2e01-stop.txt` |

## What the screen showed

`evidence/tc-e2e01-view.png` is the `Factory` window: five panes, one per shared Agent, each a live Claude
Code session. The PO pane holds the report that names PR #11 and the missing `SPEC.md`; the four other panes
hold the same finding about `.factory/contacts.json`. That matches `tc-e2e01-tmux-panes.txt`, which reads
`Factory claude` five times and `Labs sleep` once.

## Defects

| # | Defect | Where |
| --- | --- | --- |
| D1 | `celestia auth` is a runner method (`control.auth`), so a first-time User cannot check the sign-in before the first `start`; the demo runbook's Act 3 order works only when a runner is already up | `celestia auth` answered `The Factory runner is not running; run the command again in a minute` |
| D2 | The case's reset recipe deleted only the local `factory/state`, so `start` rebuilt the branch from `origin` and the new court inherited the last run's records, its open Escalation and its `1 question for you.` | stale `escalations.jsonl` line stamped `09:23:07`, this run started `09:41` |
| D3 | The PO planned and opened Plan PR #11 without asking for the split approval, so no Decision Record existed and the merge could not be approved. It asked only after the User restated the protocol twice, then recorded the answer | PO pane, three User turns between `9:48` and `9:57` |
| D4 | `.factory/contacts.json` is missing on a fresh court, so no Agent can message another. Four of the five Agents reported it independently | repeat of run `2026-11-10-01` |
| D5 | The PO cannot write `SPEC.md` because BMAD is not installed in the product repo and the plan points at it, so the Plan PR is incomplete and its head changes after the approval | PO pane `9:58`; PR #11 |
| D6 | `celestia stop` gives no progress for its ~205 s wait and then tells the User to run it again | `evidence/tc-e2e01-stop.txt` and the earlier call |
| D7 | iTerm2 rendered the two tmux windows as two windows (`[↣ tmux bash]`, `↣ Labs [bash]`), and after the `Factory` window took focus the `Labs` window left iTerm's window list. The two-tab presentation stays unverified | `osascript` window list; `tc-e2e01-view.png` |

D1 and D2 are case defects and are fixed in the case file. D3 to D7 are product defects; D7 is the open item
already recorded in `sprint-change-proposal-2026-11-10-iterm-two-tabs.md`.

## Cost

Budget 68 % at start, 69 % at stop. Ten PO turns, about `$2.10` on the PO's meter.

## Cleanup

Court reset, VM stopped with `tart-box stop`; `tart-box status` printed `tart-box: factory-lab is off`.
