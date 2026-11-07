# UAT run 2026-11-08-01 — Story 7.5, TC-7.5-01 and TC-7.5-02 Part A

First run for Story 7.5. Branch `feat/7-5-interviews`, uncommitted. VM `factory-lab`, headless
(`tart-box start`); no `cua-vm` call and no desktop step, because every assertion reads a record, a
file or a pane capture. Host tree synced with the `AGENTS.md` §15 `rsync` command before the run.
Guest local time is UTC. `case-7501.sh` and `case-7502a.sh` were generated from the case files with
`build-case.py`, so every bash block ran verbatim.

TC-7.5-02 Part B is declared BLOCKED by the leader and was not run.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | BLOCKED | 7 of 22 checks PASS, 1 FAIL on a case defect, 14 could not run. The `interviews` header is written exactly as the case specifies. The live legs — the OD's post, the PO's item and wake, its ack, the paused leg and the resume ack — need one Claude Code turn, and the guest's LiteLLM key is over its budget: every session answers `429 Budget has been exceeded!`, so no turn ever ran. |
| TC-7.5-02 Part A | PASS | 3 of 3 checks PASS on the installed copy in the product repo: the Operations Director section and its three commands, and the six Role Boot steps. |
| TC-7.5-02 Part B | BLOCKED | Declared BLOCKED by the leader; not run. |

No product defect found. One environment defect blocks TC-7.5-01; four case defects are named below.

## Harness gate

- Control: YES for TC-7.5-02 Part A (it reads files). YES for TC-7.5-01's channel step: the real
  `celestia start` ran, deployed the branch's runtime and wrote the header. NO for TC-7.5-01's live
  legs: the guest's model credential is exhausted, so the case cannot make an Agent act.
- Observation: YES. Verdicts read the Channel file, the inbox files, `registry/sessions.json`,
  `control.json`, the runner log, the Claude Code transcript and the tmux panes. The product's own
  report is not the observation.
- Real GitHub: the product repo on the guest only, `bmad-labs/celestia-factory-test`. One commit was
  pushed to its `main` to deploy the branch's runtime (see "Guest"). Nothing was written to
  `bmad-labs/celestia-factory`.

## Environment that made the run possible

A stopped Factory is a precondition, and the guest held a leftover runner from 7 Nov. It was stopped
before the run (`celestia stop`), and the preconditions were then read:

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box status` | `tart-box: factory-lab is on` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"` | exit `0` |
| Factory stopped | `celestia status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` |

Story 7.5's runtime and skills were then installed into the product repo from the synced checkout
(`node /Users/admin/celestia-factory/installer/cli.mjs install --stack python`, five tools pass,
`install_exit=0`, 10 config files kept) and pushed as `ab0c819` on the product's `main`, because
`control.start` runs the `.factory-runtime/` tree of `main` (`deploy_runtime_usecase.py:63`).

## Values the cases assert

### TC-7.5-01, the part that ran

The start answered with the presenter text, and the Channel holds one header:

```
Started on /Users/admin/uat/celestia-factory-test/.ai-aftifacts/planning-artifacts. Agents running:
Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday. …
```

```
created 1
channel interviews
owner operations-director
visibility public
members po,architect,delivery-manager,review-lead,operations-director
writer runner
```

The deployed runtime is `93ba21128c8ebd9608a928cafc408c2dcdc588fa`, the `.factory-runtime` tree of
`ab0c819`, so the header comes from the branch's `EnsureInterviewsChannelCommand` step.

### TC-7.5-01, the blocked part

| Fact | Observed |
| --- | --- |
| PO status before the post, 60 polls over 300 s | `po-status busy` × 60 |
| Registry at the case's **Given** | `[('architect', 'busy'), ('po', 'busy'), ('delivery-manager', 'busy'), ('review-lead', 'busy'), ('operations-director', 'busy')]` |
| PO pane, `factory-wake` count before | `0` |
| PO pane, `factory-wake` count after the pause settled | `0` |
| PO pane, `factory-wake` count after the paused question | `0` |
| `channel.message` lines in `interviews.jsonl` | none, so `tc-7501-facts.txt` is empty |
| `inbox.item` for the question | none; the inbox gained 4 `notice` items and no `message` |
| Acks, case's own sum | `acks-before 23`, `acks-after 23` |
| `tc-7501-settle.txt` | `settled False` |
| `control.json` after `celestia pause --json` | `{"paused": true, …}`; answer `"state": "paused"` |
| `celestia resume --json` | `{"status": "ok", …, "state": "running"}` |
| PO transcript, cost line | `"totalCostUSD":0 … "modelUsage":{}`, `totalDuration` 1197080 ms |

Why no turn ran, read from both panes during the run (`evidence/tc-7501-panes-during-run.txt`):

```
✻ 429 Budget has been exceeded! Key=factory-… · Retrying in 5s · attempt 9/300        (Nahida, PO)
✻ 429 Budget has been exceeded! Key=fac… · Retrying in 3m 24s · attempt 10/300        (Asmoday, OD)
```

Asmoday's pane read `❯ Press up to edit queued messages`: the case's `!sh … channel post` line was
queued and never executed, so no question was posted. The absent `channel.message` and the unchanged
ack count follow from that, not from the wake policy. `wake-delta 0` therefore cannot distinguish a
paused Factory from a Factory whose Agents never woke.

### TC-7.5-02 Part A

| Check | Command | Observed |
| --- | --- | --- |
| OD section present | `grep -c '## Interviews' …/factory-operations-director/SKILL.md` | `1` |
| post command named | `grep -c 'celestia channel post'` | `1` |
| Channel read named | `grep -c 'celestia records tail --record channel --channel interviews'` | `1` |
| report summary named | `grep -c 'next daily report'` | `1` |
| six Roles answer | `grep -c 'Answer your interview questions'` per Role | `po 1, architect 1, delivery-manager 1, review-lead 1, dev 1, validator 1` |

The installed text (`evidence/tc-7502-od-interviews-section.txt`,
`evidence/tc-7502-po-boot6.txt`) is the branch's text, read from
`/Users/admin/uat/celestia-factory-test/.claude/skills/`, so the installer copied it.

## Verify lines, TC-7.5-01

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 65 | `grep -Ec '"status": ?"ok"' …/tc-7501-start.json` | `1` | `0` | FAIL (case defect C1) |
| 66 | `grep -c '^created 1$' …/tc-7501-channel.txt` | `1` | `1` | PASS |
| 67 | `grep -c '^channel interviews$'` | `1` | `1` | PASS |
| 67 | `grep -c '^owner operations-director$'` | `1` | `1` | PASS |
| 67 | `grep -c '^visibility public$'` | `1` | `1` | PASS |
| 67 | `grep -c '^members po,architect,delivery-manager,review-lead,operations-director$'` | `1` | `1` | PASS |
| 68 | `grep -c '^writer runner$'` | `1` | `1` | PASS |
| 121 | `grep -c "^delivered \['po'\]$" …/tc-7501-facts.txt` | `1` | `0` | BLOCKED (no post) |
| 122 | `grep -c '^topic interview$'` | `1` | `0` | BLOCKED |
| 122 | `grep -c '^to po$'` | `1` | `0` | BLOCKED |
| 122 | `grep -c '^message-id True$'` | `1` | `0` | BLOCKED |
| 123 | `grep -c '^items 1$'` | `1` | `0` | BLOCKED |
| 123 | `grep -c '^item-kind message$'` | `1` | `0` | BLOCKED |
| 123 | `grep -c '^item-copies-no-text True$'` | `1` | `0` | BLOCKED |
| 124 | `tmux … grep -c 'factory-wake'`, one more than baseline | `1` | `0` | BLOCKED |
| 125 | PO acks the item within 180 s | `1` | item never written; ack sum `23 → 23` | BLOCKED, and case defect C3 |
| 185 | `…["paused"]` of `control.json` | `True` | `True` | PASS |
| 186 | `grep -c '^settled True$' …/tc-7501-settle.txt` | `1` | `0` (`settled False`) | BLOCKED, and case defect C2 |
| 187 | `grep -c '^second-items 1$'` | `1` | file empty | BLOCKED |
| 188 | `grep -c '^second-unacked True$'` | `1` | file empty | BLOCKED |
| 189 | `grep -c '^wake-delta 0$'` | `1` | file empty | BLOCKED |
| 211 | the block prints `resumed=ok` | printed | printed; resume state `running`; the waiting item never existed | FAIL as prose, case defect C4 |

7 PASS, 1 FAIL, 14 BLOCKED. Blocks 3, 4 and 5 also show `IndexError` in three fact printers, because
each prints `[… if kind == "channel.message"][-1]` and the Channel holds no message: a consequence of
the block, not a separate defect.

## Defects

**Environment (blocks TC-7.5-01).** The guest's LiteLLM key is over its budget. Every session, on
every model, answers `429 Budget has been exceeded! · Retrying in 5s · attempt 9/300`. The five
sessions stayed `busy` for the whole run, spent `$0.00`, and recorded `"modelUsage":{}`. The Story
needs one live Agent turn, so the case cannot pass until the key has budget again. No product defect:
the header, the pause record and the resume answer are all correct.

**Case defects, not patched.**

| Id | Case line | Defect | Evidence |
| --- | --- | --- | --- |
| C1 | 65 | `celestia start` without `--json` prints `plain_summary`, never the response object, so `"status": "ok"` cannot appear. The start did succeed: it printed `Started on …` and wrote the header. | `cli_app.py:319`; `tc-7501-start.json` |
| C2 | 186 | The `settled` predicate spans every `notice` in the inbox's whole history. The guest held 4 unacked notices from 1 Nov before the run, so `settled True` is unreachable even with a live Agent. Scope it to notices created after the pause. | `tc-7501-preflight.txt` `po-notices-unacked 4 of 24`; after the run `8 of 28` |
| C3 | 125 | The ack verify sums every `inbox.acked` line's items and expects `1`. The inbox already held 23 acked items, so the count can never be 1. Count the ack whose `items` names the message's item. | `tc-7501-ack.txt` `acks-before 23 / acks-after 23` |
| C4 | 211 | `echo resumed=ok` sits outside the wait loop, so the "verify" passes whether or not the item was acked. Assert the ack, as block 5's loop already computes. | `case-7501.log:176`; `tc-7501-resume.json` |
| C5 | Given, line 70 | The **Given** "the PO Agent is idle" has no wait, and `celestia start` returns before the sessions finish booting. The executed script waits for `idle` (max 300 s, `tc-7501-po-idle-wait.txt`); no assertion changed. | this run |

## Execution mechanics

`case-7501.sh` is the executed script: `case-7501.generated.sh` holds the blocks and verify commands
`build-case.py` extracted from the case file, and `inject-waits.py` adds the idle wait (C5) and the
ack wait that line 125's prose implies. Neither adds or changes an assertion. Two verify forms needed
a computed expectation: line 124 ("one more than the baseline") and line 125 (an item-level ack).
`case-7502a.sh` runs Part A's block alone; Part B's blocks were dropped, not edited.

A first launch at 01:12 stopped at block 1 with `PRODUCT_ROOT: export PRODUCT_ROOT`, because the case
expects the runner to export it and the generator did not. `build-case.py` now exports it and the run
restarted at 01:20. No product state was written by the failed launch.

## Evidence

`tests/uat/run/2026-11-08-01/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.log` | The executed TC-7.5-01 script and its full output, one verify block per assertion |
| `case-7501.generated.sh`, `build-case.py`, `inject-waits.py` | The generated script, the builder, and the two inserted state waits |
| `case-7502a.sh`, `case-7502a.log` | Part A's script and output |
| `preflight.sh`, `preflight.log`, `evidence/tc-7501-preflight.txt` | The preconditions and the state before the start |
| `evidence/tc-7501-start.json` | The start's answer |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-facts.txt`, `…-paused-facts.txt`, `…-ack.txt` | Empty or zero, because no `channel.message` was written |
| `evidence/tc-7501-po-wakes-before.txt`, `…-paused.txt`, `…-after-paused.txt` | `0`, `0`, `0` `factory-wake` lines in the PO's tab |
| `evidence/tc-7501-po-idle-wait.txt` | 60 polls, every one `po-status busy` |
| `evidence/tc-7501-settle.txt` | `settled False` |
| `evidence/tc-7501-pause.json`, `…-resume.json`, `…-control-after.json` | The pause, the resume, and the settled control record |
| `evidence/tc-7501-po-inbox-before.jsonl`, `…-after.jsonl` | The PO inbox before (45 lines, 24 notices, 4 unacked) and after (49, 28 notices, 8 unacked) |
| `evidence/tc-7501-panes-during-run.txt` | The tmux windows and the two panes' `429` lines |
| `evidence/tc-7501-po-transcript-cost.json` | The PO transcript's cost line: no model use |
| `evidence/tc-7501-runner-log.txt` | The runner log from the start to the final stop |
| `evidence/tc-7501-sessions-before.json`, `…-channels-after.txt`, `…-doorbell.txt` | Sessions, Channels and doorbells around the run |
| `evidence/tc-7502-od-section.txt`, `…-roles.txt`, `…-od-interviews-section.txt`, `…-po-boot6.txt` | Part A's counts and the installed text |

## VM and guest

- `tart-box start` before the run, `tart-box stop` after the case; `tart-box status` reads
  `tart-box: factory-lab is off` and `tart list` reads `stopped`.
- Guest restored: the run folder copy, `/tmp/case-7501.log`, `/tmp/uat-askpass.sh` and the two
  `/tmp/uat-litellm-*` files are deleted; the runner is stopped, `registry/runner.sock` is absent, the
  launchd job is booted out, the `tmux -L celestia` server is gone, `control.json` reads
  `paused: false`, and the cleanup removed `channels/interviews.jsonl`.
- Left in place on purpose: one commit on the product repo's `main` (`ab0c819`, the branch's runtime
  and skills) — the deploy reads `main`, so the case cannot run without it; the guest source checkout
  is the synced branch tree.
- No config value was lowered, no profile changed. The guest credential was read only by the sessions
  through `apiKeyHelper`; no key was printed, copied or written to evidence.
- Host: only this untracked run folder is new. No source edit, no commit, no push, no GitHub object.
