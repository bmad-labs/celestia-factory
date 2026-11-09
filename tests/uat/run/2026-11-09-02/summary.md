# UAT run 2026-11-09-02 — Story 7.5, TC-7.5-01

Third run for Story 7.5. Branch `docs/epics-6-7-design-batch`, clean. VM `factory-lab`, headless
(`tart-box start`). No `cua-vm` call and no desktop step: every assertion reads a record, a file, the
Claude Code transcript or the CLI's own answer. Host tree synced with the `AGENTS.md` §15 `rsync`
command before the run. Guest local time is UTC; the start ran at `06:08:41Z`.

No case file was edited. `case-7501.sh` was regenerated from the case with `build-case.py`, so every
bash block ran verbatim; `inject-waits.py` added the PO idle wait and the ack wait, and no assertion.

This run had a real Claude subscription login in the Factory config dir (`authMethod: claude.ai`,
`subscriptionType: team`), so the live turns ran.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | BLOCKED | 17 of 24 checks PASS and 7 FAIL, all 7 from two defects in the case's own tooling. The product legs held: the header is exact, the question wrote one `message` item whose `ref` is the message id and which copies no text, the PO woke once and acked in 14 s, the second question wrote its item and rang nobody, and the resume made the PO ack it. The case is reported BLOCKED, not patched. |

The four legs the earlier runs could not reach all ran on live turns. No product defect found.

## Harness gate

- Control YES: the real `celestia start` on the product repo, the real `celestia channel post` inside
  the Operations Director's own pane, and the real `celestia pause`/`resume`.
- Observation YES: the Channel file, the PO inbox, the PO's Claude Code transcript and the CLI's
  answers. The product's own report is not the observation.
- Real GitHub: read only through the start's Blueprint and deploy. No branch and no PR was created.

## Preconditions

The guest held no runner. `interviews.jsonl` was removed first: it was the header left by run
`2026-11-09-01`, condition met after removal.

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box status` | `tart-box: factory-lab is running (pid 91812) at 192.168.64.50` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"` | exit `0` |
| Factory stopped | `celestia status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` |
| product repo | `git log --oneline -1` | `ab0c819 chore: install the Story 7.5 runtime and skills for the interviews UAT`, clean tracked tree |
| guest login | `CLAUDE_CONFIG_DIR=<home>/claude claude auth status` | `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: team` |

The preconditions say `tart-box status` prints `tart-box: factory-lab is on`. The wrapper prints
`tart-box: factory-lab is running (pid …) at …`; the intent, a running VM, held.

## Environment repair before the run

The product repo's installed runtime names LiteLLM proxy model ids in
`.factory-runtime/config/profiles/*.toml`: `copilot-opus-5.5` and `copilot-sonnet-5.5`. So does the
deployed copy under `<home>/runtime/93ba21128c…/config/profiles/`. With the subscription login, the
sessions launched as `claude … --model copilot-opus-5.5` and every turn answered:

```
There's an issue with the selected model (copilot-opus-5.5). It may not exist or you may not have
access to it. Run /model to pick a different model.
```

The runner logged the same as `the turn failed with 'model_not_found'` (five sessions). That is
attempt 1, kept at `evidence/attempt-1-model-not-found/`: 7 PASS, 0 FAIL, 17 did not run.

The run then used the designed provider mapping instead of a product edit: `~/.claude/settings.json`
gained `ANTHROPIC_DEFAULT_OPUS_MODEL=claude-opus-5-5` and
`ANTHROPIC_DEFAULT_SONNET_MODEL=claude-sonnet-5-5`, so the profiles' family names resolved to real
models. Two direct turns with `--model claude-opus-5-5` answered `PONG` and `READY`.

The product repo, the deployed runtime and every profile file are unchanged. `~/.claude/settings.json`
was restored from its backup after the run; the backup folder is deleted.

## TC-7.5-01 — values

The start answered with its plain success line and wrote one header:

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

The post answered, and the PO took the item:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id":
 "01a1beed-cac3-71bc-afbe-1386aac6075c", "delivered_to": ["po"]}}
```

PO inbox, read from `agents/po/inbox.jsonl`:

```
06:10:17 inbox.item message ref=01a1beed-cac3-71bc-afbe-1386aac6075c
         summary='New message in interviews from operations-director: interview' text-key=False
06:10:31 inbox.acked items=['01a1beed-cac6-7208-bec1-b6a58f50a3ac']
06:10:33 inbox.item notice  ref=control.json  summary='The Factory is pausing: …'
06:10:59 inbox.acked items=['01a1beee-14f4-7694-9a7a-010b4936bf5c']
06:11:13 inbox.item message ref=01a1beee-a588-71bf-a69a-2bac9b12b58e
         summary='New message in interviews from operations-director: interview' text-key=False
06:11:43 inbox.item notice  ref=control.json  summary='The Factory is running again: …'
06:11:48 inbox.acked items=['01a1beee-a58b-7624-8693-a2f636f09a24', '01a1beef-1cf4-…']
```

PO transcript, one wake per wake-eligible event and none for the paused question:

```
06:10:29 w-1   (first question, item at 06:10:17)
06:10:57 w-2   (pause notice at 06:10:33)
06:11:44 w-3   (resume notice at 06:11:43)
—      none   (second question at 06:11:13)
```

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 69 | start success line | `1` | `1` | PASS |
| 70 | `created 1` | `1` | `1` | PASS |
| 71 | `channel interviews` | `1` | `1` | PASS |
| 71 | `owner operations-director` | `1` | `1` | PASS |
| 71 | `visibility public` | `1` | `1` | PASS |
| 71 | five members | `1` | `1` | PASS |
| 72 | `writer runner` | `1` | `1` | PASS |
| 99 | PO registry `idle` | `1` | `po-idle True`; other sessions still `starting` | PASS |
| 162 | `delivered ['po']` | `1` | `0` — `tc-7501-facts.txt` empty (`answer.json` absent at the 5 s mark) | FAIL |
| 163 | `topic interview` | `1` | `0` — same | FAIL |
| 163 | `to po` | `1` | `0` — same | FAIL |
| 163 | `message-id True` | `1` | `0` — same | FAIL |
| 164 | `items 1` | `1` | `0` — same | FAIL |
| 164 | `item-kind message` | `1` | `0` — same | FAIL |
| 164 | `item-copies-no-text True` | `1` | `0` — same | FAIL |
| 165 | one more wake in the PO pane | baseline + 1 = 1 | `0` (pane counter read `0` before and after) | FAIL |
| 166 | `item-acked 1` | `1` | `1` (ack at 06:10:31, item id in the ack) | PASS |
| 242 | `control.json` `paused` | `True` | `True`, `paused_at 06:10:33Z` | PASS |
| 243 | `settled True` | `1` | `1` | PASS |
| 244 | `second-items 1` | `1` | `1` | PASS |
| 245 | `second-unacked True` | `1` | `1` (unacked from 06:11:13 to 06:11:48) | PASS |
| 246 | `wake-delta 0` | `1` | `1` — but the counter read `0`/`0`, so the check is vacuous | PASS (not probative) |
| 273 | resume answer `running` | `1` | `"state": "running"` | PASS |
| 274 | `resumed True` | `1` | `1` | PASS |

17 PASS, 7 FAIL, 0 did not run. The product legs behind the 7 FAILs read correct in the records:
`answer.json` says `delivered_to ["po"]` and its `record_id` is the item's `ref`; the item's summary
names `interviews` and `interview` and carries no `text` key; the transcript holds wake `w-1` at
06:10:29 and the ack at 06:10:31.

## Defects

**Case, blocks the PASS (case lines 113-119; checks 162-164).** The post is typed into the Operations
Director's own pane, then read after a fixed `sleep 5`. The OD's boot turn was still running (the
registry read `delivery-manager`, `review-lead` and `operations-director` as `starting` at that
moment), so Claude Code queued the `!sh` line and ran it about 25 s later: `tc-7501-answer.json` is
written at `06:10`, the item at `06:10:17`. The facts script ran before the answer existed, wrote a
0-byte `tc-7501-facts.txt`, and the three checks read 0. The fix is to wait for the OD session `idle`
before the post and to wait for the answer file or the Channel message, not for 5 s.

**Case, blocks the PASS (case line 165).** `tmux capture-pane -S -300 | grep -c factory-wake` read `0`
before the post and `0` after it. Claude Code redraws its TUI, and the typed wake line is not kept in
the pane's scrollback, so the count cannot rise. The wake did arrive: the PO transcript holds `w-1`
and the item was acked 14 s after it was written. The fix is to count wakes in the PO transcript or in
the runner's wake records.

**Case, weak check (case line 246).** The same pane counter, so `wake-delta 0` holds even if a wake had
rung. The probative fact is the transcript: no wake row between the second post at `06:11:13` and the
resume at `06:11:43`.

**Environment, fixed for the run.** The product repo's installed runtime and the deployed copy name
LiteLLM proxy model ids (`copilot-opus-5.5`, `copilot-sonnet-5.5`), so the subscription login fails
`model_not_found` on every turn. The run used the `~/.claude/settings.json`
`ANTHROPIC_DEFAULT_{OPUS,SONNET}_MODEL` mapping and restored the file. Not a product defect: the
shipped `runtime/config/profiles/*.toml` name `claude-opus-5-5` and `claude-sonnet-5-5`.

**Observation, outside this case.** The start, pause and resume answers all carry two health problems:
`po messaged "uds:/tmp/cc-socks/12297.sock", but no Agent has that display name; the message is not
recorded` and `po started no compaction within 30 s of the typed focus note`. This case does not check
them; they are recorded in `tc-7501-start.txt` and `tc-7501-pause.json`.

## Execution mechanics

`case-7501.sh` is the executed script. `build-case.py` copies every bash block from the case and puts
each prose verify command after its block; `inject-waits.py` adds the PO idle wait and the ack wait.
The script ran once to completion. Its cleanup block ran: `resume`, then `stop`, then the Channel
removal. The stop took about three minutes: each session waited its 180 s final-save timeout.

Attempt 1 (model ids) was stopped when the panes showed the model error. Its files are in
`evidence/attempt-1-model-not-found/` and are not part of the verdict.

## Evidence

`tests/uat/run/2026-11-09-02/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.generated.sh`, `case-7501.log` | The executed script, the generated script, and the full output |
| `build-case.py`, `inject-waits.py` | The builder and the two inserted state waits |
| `preflight.sh`, `evidence/tc-7501-preflight.txt` | The preconditions and the state before the start |
| `evidence/tc-7501-start.txt` | The start's plain answer, with its health problems |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-answer.json`, `…-answer-2.json` | The two posts' answers: `delivered_to ["po"]`, record id |
| `evidence/tc-7501-facts.txt` | Empty: the facts script ran before the answer file existed |
| `evidence/tc-7501-inbox-items.txt` | The PO inbox timeline: two `message` items, their summaries, acks, notices |
| `evidence/tc-7501-po-wake-transcript.txt` | Wakes `w-1`, `w-2`, `w-3` with timestamps; none at `06:11:13` |
| `evidence/tc-7501-post-timing.txt` | Answer file times and the 0-byte facts file |
| `evidence/tc-7501-po-wakes-{before,paused,after-paused}.txt` | The pane counter: `0`, `0`, `0` |
| `evidence/tc-7501-ack.txt`, `…-settle.txt`, `…-resumed.txt`, `…-paused-facts.txt` | The four leg facts |
| `evidence/tc-7501-control-paused.json`, `…-pause.json`, `…-resume.json` | The paused state and the two answers |
| `evidence/tc-7501-po-idle*.py/.txt` | The PO idle wait |
| `evidence/tc-7501-panes-before-stop.txt` | The capture attempt after the tmux server was gone |
| `evidence/attempt-1-model-not-found/` | Attempt 1: `start`, header, post answer, `model_not_found` run |

## VM and guest

- `tart-box stop` after the run; `tart-box status` reads `tart-box: factory-lab is off` and
  `tart list` reads `stopped`.
- Restored: `~/.claude/settings.json` back to its original env, `/tmp/uat-model-backup` deleted.
- Guest state clean: no runner process, no `registry/runner.sock`, launchd job out, `tmux -L celestia`
  server gone, `control.json` `paused: false`, `sessions.json` empty, `channels/interviews.jsonl`
  removed. The guest copy of the run folder is deleted.
- Product repo unchanged at `ab0c819`, clean tracked tree. The untracked `.github/` and `_bmad/`
  folders were there before the run.
- The guest key was never printed, copied or written to evidence.
- Host: only this run folder is new. No source edit, no case edit, no commit, no push, no GitHub
  object.
