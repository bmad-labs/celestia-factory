# UAT run 2026-11-09-01 — Story 7.5, TC-7.5-01 and TC-7.5-02 Part A

Second run for Story 7.5. Branch `docs/epics-6-7-design-batch` (design documents only; the runtime is
the same tree as the 7.5 build). VM `factory-lab`, headless (`tart-box start`); no `cua-vm` call and no
desktop step, because every assertion reads a record, a file or a pane capture. Host tree synced with
the `AGENTS.md` §15 `rsync` command before the run. Guest local time is UTC; the run started at
`04:15:57Z`.

No case file was edited. `case-7501.sh` and `case-7502a.sh` were regenerated from the current case
files with `build-case.py`, so every bash block ran verbatim; `inject-waits.py` added the two state
waits the case prose implies (the PO idle wait and the ack wait) and no assertion.

TC-7.5-02 Part B is declared BLOCKED by the case and was not run.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | BLOCKED | 7 of 24 checks PASS and 0 FAIL; 17 did not run. `celestia start` wrote the `interviews` header exactly as the case specifies. The live legs need one Claude Code turn, and the guest key answers `429 Budget has been exceeded!` on all five sessions, so no turn ran. |
| TC-7.5-02 Part A | PASS | 3 of 3 checks PASS on the installed copy in the product repo: the Operations Director section and its three commands, and the six Role Boot steps. |
| TC-7.5-02 Part B | BLOCKED | Declared BLOCKED by the case; not run. |

No product defect found. The same environment defect as run `2026-11-08-01` blocks TC-7.5-01: the
guest LiteLLM key has no budget. No new case defect found.

## Harness gate

- Control: YES for TC-7.5-02 Part A (it reads files). YES for TC-7.5-01's channel step: the real
  `celestia start` ran, deployed the runtime and wrote the header. NO for TC-7.5-01's live legs: the
  guest model credential is exhausted, so the case cannot make an Agent act.
- Observation: YES. Verdicts read the Channel file, `registry/sessions.json`, the Claude Code
  transcript, the tmux panes and the installed skill files. The product's own report is not the
  observation.
- Real GitHub: the product repo on the guest only, `bmad-labs/celestia-factory-test`. Nothing was
  written to `bmad-labs/celestia-factory`; no branch and no PR was created.

## Environment and preconditions

The guest held a runner from the 7 Nov session and a stale `interviews` Channel. Both were cleared
before the preconditions were read.

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box status` | `tart-box: factory-lab is up at 192.168.64.50` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"` | exit `0` |
| Factory stopped | `celestia status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` (after the stale file was removed) |
| product repo | `git log --oneline -1` | `ab0c819 chore: install the Story 7.5 runtime and skills for the interviews UAT`, working tree clean |

The product repo was put back to `ab0c819` before the run: two uncommitted 7.6 files (the Operations
Director `## Proposals` section and `open_pr_usecase.py`) were reverted with
`git checkout -- …`, and `.factory-runtime` `__pycache__` folders were removed with
`git clean -fdq`. Deployed runtime: `93ba21128c8ebd9608a928cafc408c2dcdc588fa`, the `.factory-runtime`
tree of `ab0c819`.

## TC-7.5-01 — values

The start answered with the presenter text and wrote one header:

```
Started on /Users/admin/uat/celestia-factory-test/.ai-aftifacts/planning-artifacts. Agents running:
Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday. Warning: the Blueprint has no spec and no
Holdout Scenarios; the Factory goes on without them. …
```

```
created 1
channel interviews
owner operations-director
visibility public
members po,architect,delivery-manager,review-lead,operations-director
writer runner
```

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 69 | `grep -Ec '^Started on .*\. Agents running: ' …/tc-7501-start.txt` | `1` | `1` | PASS |
| 70 | `grep -c '^created 1$' …/tc-7501-channel.txt` | `1` | `1` | PASS |
| 71 | `^channel interviews$` | `1` | `1` | PASS |
| 71 | `^owner operations-director$` | `1` | `1` | PASS |
| 71 | `^visibility public$` | `1` | `1` | PASS |
| 71 | `^members po,architect,delivery-manager,review-lead,operations-director$` | `1` | `1` | PASS |
| 72 | `^writer runner$` | `1` | `1` | PASS |
| 99 | PO registry status `idle` | `1` | 16 polls, `starting` then `busy`; no verify line | BLOCKED |
| 162 | `^delivered \['po'\]$` | `1` | no post | BLOCKED |
| 163 | `^topic interview$`, `^to po$`, `^message-id True$` | `1` each | no message | BLOCKED |
| 164 | `^items 1$`, `^item-kind message$`, `^item-copies-no-text True$` | `1` each | no item | BLOCKED |
| 165 | one more `factory-wake` in the PO tab | one more | 0 before; no post | BLOCKED |
| 166 | `^item-acked 1$` | `1` | no item | BLOCKED |
| 242 | `control.json` `paused` | `True` | pause never ran | BLOCKED |
| 243 | `^settled True$` | `1` | pause never ran | BLOCKED |
| 244 | `^second-items 1$` | `1` | pause never ran | BLOCKED |
| 245 | `^second-unacked True$` | `1` | pause never ran | BLOCKED |
| 246 | `^wake-delta 0$` | `1` | pause never ran | BLOCKED |
| 273 | `"state": "running"` in the resume answer | `1` | pause never ran | BLOCKED |
| 274 | `^resumed True$` | `1` | pause never ran | BLOCKED |

7 PASS, 0 FAIL, 17 BLOCKED. The case was stopped at the PO idle wait, so no later block ran.

Why no turn ran, read from all five panes (`evidence/tc-7501-panes-during-run.txt`):

```
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 4s · attempt 7/300   (Nahida, PO)
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 6s · attempt 7/300   (Zhongli, Architect)
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 8s · attempt 7/300   (Domain Keeper)
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 2s · attempt 7/300   (Neuvillette)
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 2s · attempt 7/300   (Asmoday, OD)
```

The PO pane holds the typed prompt `Load the factory-po skill and follow its boot read order.` and no
turn: transcript rows `40`, no `result` row, `{"result": null, "totalCostUSD": 0}`
(`evidence/tc-7501-po-transcript-cost.json`). `runner.err.log` holds no budget line; the `429` text is
printed by the Claude Code CLI in the pane only.

## TC-7.5-02 Part A — values

| Check | Command | Observed |
| --- | --- | --- |
| OD section present | `grep -c '## Interviews' …/factory-operations-director/SKILL.md` | `1` |
| post command named | `grep -c 'celestia channel post'` | `1` |
| Channel read named | `grep -c 'celestia records tail --record channel --channel interviews'` | `1` |
| report summary named | `grep -c 'next daily report'` | `1` |
| six Roles answer | `grep -c 'Answer your interview questions'` per Role | `po 1, architect 1, delivery-manager 1, review-lead 1, dev 1, validator 1` |

The installed text is at `evidence/tc-7502-od-interviews-section.txt` and
`evidence/tc-7502-po-boot6.txt`, read from `/Users/admin/uat/celestia-factory-test/.claude/skills/`.

## Defects

**Environment (blocks TC-7.5-01, unchanged from `2026-11-08-01`).** The guest LiteLLM key is over its
budget: every session, on every model, answers `429 Budget has been exceeded! · Retrying … · attempt
7/300`. The five sessions stayed `busy`, spent `$0.00`, and wrote no `result` row. The Story needs one
live Agent turn, so the case cannot pass until the key has budget. No product defect: the header is
correct.

**Guest state, restored.** A stale `channels/interviews.jsonl` (one `channel.created`, timestamp
`2026-11-07T18:20:16.075Z`, file written 8 Nov 10:33) existed although run `2026-11-08-01` reports it
removed that Channel in cleanup. It was deleted before the run to restore the case's **Given**, and
again after the case. Not a product defect.

**Observation, no fix.** With the key exhausted, `celestia stop` takes about three minutes: each
session waits its 180 s final-save timeout and is stopped (`advance_stop_usecase`: `no final save
within 180 s before stop`). `celestia status` gives no answer while that stop runs. The case's cleanup
block was therefore run by hand after the script was stopped.

## Execution mechanics

`case-7501.sh` is the executed script; `case-7501.generated.sh` holds the blocks and verify commands
`build-case.py` extracted from the case file, and `inject-waits.py` adds the idle wait and the ack
wait. The script was stopped during the idle wait when the panes showed the budget error; its cleanup
block did not run, so `celestia resume`, `celestia stop` and the Channel removal were run by hand.
`case-7502a.sh` runs Part A's block alone.

## Evidence

`tests/uat/run/2026-11-09-01/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.generated.sh`, `case-7501.log` | The executed script, the generated script, and the full output |
| `case-7502a.sh`, `case-7502a.log` | Part A's script and output, 3 of 3 PASS |
| `build-case.py`, `inject-waits.py` | The builder and the two inserted state waits |
| `preflight.sh`, `evidence/tc-7501-preflight.txt` | The preconditions and the state before the start |
| `evidence/tc-7501-start.txt` | The start's plain answer |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-panes-during-run.txt`, `…-429-panes.txt` | Sessions, the five panes, and the five `429` lines |
| `evidence/tc-7501-po-idle-wait.txt` | 16 polls: `starting`, then `busy` |
| `evidence/tc-7501-po-inbox-before.jsonl` | The PO inbox before the start, 49 lines |
| `evidence/tc-7501-po-transcript-cost.json` | The PO transcript: no `result` row, `totalCostUSD 0` |
| `evidence/tc-7501-sessions-before.json` | No sessions before the start |
| `evidence/tc-7502-od-section.txt`, `…-roles.txt` | Part A's counts |
| `evidence/tc-7502-od-interviews-section.txt`, `…-po-boot6.txt` | The installed skill text |

## VM and guest

- `tart-box start` before the run, `tart-box stop` after; `tart-box status` reads
  `tart-box: factory-lab is off` and `tart list` reads `stopped`.
- Guest restored: the run folder copy and `/tmp/uat-keycheck.json` are deleted; the runner is stopped,
  `registry/runner.sock` is absent, the launchd job is booted out, the `tmux -L celestia` server is
  gone, `control.json` reads `paused: false`, `sessions.json` is empty, and `channels/interviews.jsonl`
  is removed.
- The product repo is back at `ab0c819` with a clean tracked tree; the two 7.6 files it held
  uncommitted were reverted. No branch and no PR was created, so none needed deleting.
- The guest key was never printed, copied or written to evidence; the pane lines name only the key's
  short prefix, as Claude Code prints it.
- Host: only this untracked run folder is new. No source edit, no case edit, no commit, no push, no
  GitHub object.
