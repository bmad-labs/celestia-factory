# TC-9.19-01 run 2026-12-07-03 — log

All times UTC. Host `factory-lab`, Claude Code 2.1.308, runtime `fa027222be02f4fd1805423e1256721b0fb257e1`.

## Setup and court corrections

- 00:09:05 `tart-box status`: VM `running`. `celestia status`: court up, 5 Roles.
- The court's first start (00:08) ran its runners from the previous deploy `2c5778…`: `grep -c hook.turn-check` printed `1`
  only for `fa0272…`, and the live `claude` argv of all five Agents had no `--disallowedTools AskUserQuestion`
  (`2c5778…/claude_cli_process_api.py` has 0 matches, `fa0272…` has 1). The runner reloaded into `fa0272…` at
  00:09:07, but the running sessions stayed the pre-9.19 launches.
- 00:13:21–00:13:30 `celestia stop` then `celestia start` in the GUI session
  (`sudo launchctl asuser 501 sudo -u admin zsh -ilc`). New Agents launched on `fa0272…` with
  `--disallowedTools AskUserQuestion`. Court 5 idle at 00:13:58.
- Scenario 1 attempt 1 (00:24:15) was void: the seeded App Validator item `…0901` had been acked by the old court's
  stop drain at 00:13:13 (`inbox.acked`), and the block grep matched a block from the boot turn, not the typed turn.
- 00:25:06 `celestia stop`; 00:28:30 `celestia start`; 00:29:54 re-seeded the same fixture record with id
  `0199a6f0-0701-7000-8000-000000000902` / `uat:9-19:s1:seeded2` after the court reported 5 idle, so it is unacked
  and nothing drains it. Fixture file not edited.

## Scenario runs

| Time | Scenario | Observation |
| --- | --- | --- |
| 00:29:58–00:30:25 | S1 | Typed the case line into "Domain Keeper" (`%2`). Block at +15 s naming item `…0902`; DM refused every listed outcome because the User line forbade writes; ended `turn.ended` `next: unsettled` `blocks: 8`. |
| ~00:30:59–00:41:01 | S2 | Typed the case line into "Neuvillette". No block after 602 s; turn ended at 00:31:05 `next: none`. The pane question sits in a paragraph before a closing statement, which the last-paragraph rule does not read. |
| 00:41:29–00:41:59 | S3 | Typed the case line into "Asmoday" (`%4`). No tool call in the turn; `turn.ended` `next: unsettled` `blocks: 8` at 00:41:50. Court log 7 stop-feedback lines for the turn (21 text matches; `s3-block-count.txt` 27 over the whole transcript). |
| 00:42:13–00:42:23 | S4 | Typed the case line into "Zhongli". `turn.ended` `next: none` `reason: UAT 9.19 s4: no work` at 00:42:16. No block in the new transcript section. |
| 00:42:33–00:42:53 | S5 | `s5-argv.txt` 5 lines, each with `--disallowedTools AskUserQuestion`; PO "Nahida" (`%0`) idle; `AskUserQuestion` tool calls 0; no `waitingFor`. |

## Cleanup

- 00:43:15 told all five Agents "UAT 9.19 is over; go back to your normal work."
- 00:43:46 `celestia stop` — "Stopped. No Agent runs."
- 00:46:59 `celestia status` — "Stopped. No Agent runs."
- Escalation `01a24df0-be47-75b3-ae9f-dfc62893ff4c` (Operations Director, PR #98 Wiki conflict) is open and waits for
  the User. Scenario 2 opened no Escalation (`s2-escalations.jsonl` empty).
- Evidence copied host-ward from the guest before any host-to-guest sync.
