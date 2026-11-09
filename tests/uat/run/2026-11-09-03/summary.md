# UAT run 2026-11-09-03 — Story 7.5, TC-7.5-01

Fourth run for Story 7.5. Branch `docs/epics-6-7-design-batch`, clean. VM `factory-lab`, headless
(`tart-box start`). No `cua-vm` call and no desktop step: every assertion reads a record, a file, the
Claude Code transcript or the CLI's own answer. Host tree synced with the `AGENTS.md` §15 `rsync`
command before the run. Guest local time is UTC; the start ran at `07:20:2xZ`.

No case file was edited. `case-7501.sh` was regenerated from the case with `build-case.py`, so every
bash block ran verbatim. The case now carries its own waits (PO idle, OD idle plus finished turn,
answer file, ack), so no wait was injected and nothing was retyped.

The guest holds a real Claude subscription login (`authMethod: claude.ai`, `subscriptionType: team`).
The scratch product's profiles name `claude-opus-5-5` and `claude-sonnet-5-5` in the worktree, and
`~/claude/settings.json` carries no `ANTHROPIC_DEFAULT_*_MODEL`.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | BLOCKED | 17 of the 19 checks reached PASS and 2 FAIL, but neither FAIL is about the case. Every session launched with `--model copilot-opus-5.5` and every turn answered `model_not_found`: the profile commit `5f8b584` is local only, and `control.start` deploys the `.factory-runtime` of `origin/main` (`ab0c819`), where the profiles still name the LiteLLM ids. The live ack, the paused leg and the resume leg cannot run without a working turn. |

The case's own fixes are confirmed up to the point a live turn is needed: the header is exact, the OD
was idle with a finished turn before the line was typed, the question wrote its item and rang one
wake, and the item's facts are exact.

## Harness gate

- Control YES — the real `celestia start` on the product repo, the real `celestia channel post` inside
  the Operations Director's own pane, and the real `celestia pause` (block 4 started before the run
  was stopped; the teardown resumed and stopped).
- Observation YES — the Channel file, the PO inbox, the PO's Claude Code transcript and the CLI's
  answers. The product's own report is not the observation.
- Real GitHub: read only through the start's fetch of the gate clone. No branch and no PR was created.

## Preconditions

The guest held a runner left by an earlier session (`celestia status` read `Stopped. No Agent runs.`,
the launchd job was loaded, `interviews.jsonl` was the header of run `2026-11-09-02`). The runner was
stopped with `celestia stop`, which booted the job out, and `interviews.jsonl` was removed. Both are
precondition state, not case steps.

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box status` | `tart-box: factory-lab is running (pid 75820) at 192.168.64.50` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"` | exit `0` |
| Factory stopped | `celestia status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` |
| product repo | `git log --oneline -1` | `5f8b584 config: use subscription model ids in Agent Profiles`, tracked tree clean |
| guest login | `CLAUDE_CONFIG_DIR=<home>/claude claude auth status` | `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: team` |
| product profiles | `grep -H '^model' .factory-runtime/config/profiles/*.toml` | `claude-opus-5-5`, `claude-sonnet-5-5` |

## Defect that blocks the PASS

**Environment (test bed), not the product and not the case.** The scratch product's worktree is one
commit ahead of its remote, so the deploy never sees the new profiles:

```
$ git -C /Users/admin/uat/celestia-factory-test status -sb | head -1
## main...origin/main [ahead 1]
$ git -C /Users/admin/uat/celestia-factory-test rev-parse HEAD
5f8b5841d8b048297febc5bfdaa59e2ea384254b
$ git -C <home>/gate/merge rev-parse refs/remotes/origin/main
ab0c81936d3f63ee021b71ae13abe353330a5695
$ git -C <home>/gate/merge show refs/remotes/origin/main:.factory-runtime/config/profiles/po.toml | grep ^model
model = "copilot-opus-5.5"
$ grep -H "^model" <home>/runtime/93ba21128c…/config/profiles/po.toml
model = "copilot-opus-5.5"
$ ls -ld <home>/runtime/*
dr-xr-xr-x  6 admin  staff  192  2 Nov 07:11 …/runtime/8eda3c9c8e02b400a87e7a0304b2f5942f682408
dr-xr-xr-x  6 admin  staff  192  7 Nov 18:20 …/runtime/93ba21128c8ebd9608a928cafc408c2dcdc588fa
```

`DeployRuntimeUseCase.execute` fetches the gate clone and takes the tree SHA of
`refs/remotes/origin/main:.factory-runtime` (`runtime/celestia/modules/control/usecases/deploy_runtime_usecase.py:62-63`).
No runtime was deployed today: the newest deploy is `7 Nov 18:20`. The sessions therefore launch the
ids of `origin/main`, and each turn answers in 0.7 s:

```
$ ps -eo args | grep "[c]laude --session-id" | head -1
claude --session-id 41bbd3d2-… --name Nahida … --model copilot-opus-5.5 … Load the factory-po skill …
```

```
transcript 2026-11-09T07:20:30.655Z assistant
"There's an issue with the selected model (copilot-opus-5.5). It may not exist or you may not have
 access to it. Run /model to pick a different model."
```

The PO transcript marks the row `"error": "model_not_found"`, `"apiErrorStatus": 404`, and the runner
logs `the turn failed with 'model_not_found'` for all five sessions.

The case text still carries the old test-bed mapping (`ANTHROPIC_DEFAULT_{OPUS,SONNET}_MODEL`). It was
not used: this run was asked to prove that the profiles alone carry the models, and `start` does not
deploy an unpushed commit. `settings.json` was not touched, so nothing needs restoring.

Two ways to unblock, both for the User to choose:

1. Push `5f8b584` to `bmad-labs/celestia-factory-test` `main`; the next `celestia start` fetches it and
   deploys a new runtime whose profiles name `claude-opus-5-5` and `claude-sonnet-5-5`.
2. Re-add the `ANTHROPIC_DEFAULT_*_MODEL` mapping to the guest `~/.claude/settings.json` for the run
   and restore it after, as run `2026-11-09-02` did.

## TC-7.5-01 — values

The start answered with its plain success line and wrote one header:

```
Started on /Users/admin/uat/celestia-factory-test/.ai-aftifacts/planning-artifacts. Agents running:
Nahida, Zhongli, Domain Keeper, Neuvillette, Asmoday. Warning: the Blueprint has no spec and no
Holdout Scenarios; the Factory goes on without them. Health problems: po messaged
"uds:/tmp/cc-socks/12297.sock", but no Agent has that display name; the message is not recorded; po
started no compaction within 30 s of the typed focus note. Opened the Factory view in iTerm2 (one tab
per Agent).
```

```
created 1
channel interviews
owner operations-director
visibility public
members po,architect,delivery-manager,review-lead,operations-director
writer runner
```

Both readiness gates held:

```
po-idle True
[('po', 'idle'), ('architect', 'idle'), ('delivery-manager', 'idle'), ('review-lead', 'idle'),
 ('operations-director', 'idle')]
od-ready True
od-idle True
od-turn-done True
```

The post answered, and the PO took the item:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id":
 "01a1bf2e-3ee7-7784-b643-ead957fd0ec0", "delivered_to": ["po"]}}
```

```
delivered ['po']
topic interview
to po
message-id True
items 1
item-kind message
item-copies-no-text True
item-acked 0
```

PO inbox, the one item for this message and its neighbours:

```
07:20:41 inbox.item message ref=01a1bf2e-3ee7-7784-b643-ead957fd0ec0
         summary='New message in interviews from operations-director: interview'
07:23:49 inbox.item notice  ref=control.json  summary='The Factory is pausing: …'
```

PO transcript, wakes by id:

```
07:20:35 w-1   (boot focus note)
07:20:42 w-2   (the question item at 07:20:41)
07:21:11 w-3   (re-armed w-2, see below)
07:23:50 w-4   (pause notice at 07:23:49)
```

No ack followed, because every assistant row is the model error. The wake reader therefore kept its
window open from the item to `now`, and collected the pause text's own wake inside it:

```
$ cat evidence/tc-7501-wakes-question.txt
wakes 3
question-wake-id w-2,w-3
question-wakes 2
pause-wakes 0
paused-wakes 0
```

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 78 | start success line | `1` | `1` | PASS |
| 79 | `created 1` | `1` | `1` | PASS |
| 80 | `channel interviews` | `1` | `1` | PASS |
| 80 | `owner operations-director` | `1` | `1` | PASS |
| 80 | `visibility public` | `1` | `1` | PASS |
| 80 | five members | `1` | `1` | PASS |
| 81 | `writer runner` | `1` | `1` | PASS |
| 105 | PO registry `idle` | `1` | `po-idle True`; all five sessions `idle` | PASS |
| 308 | OD idle, turn finished | `1` | `od-ready True` | PASS |
| 309 | `delivered ['po']` | `1` | `1` | PASS |
| 310 | `topic interview` | `1` | `1` | PASS |
| 310 | `to po` | `1` | `1` | PASS |
| 310 | `message-id True` | `1` | `1` | PASS |
| 311 | `items 1` | `1` | `1` | PASS |
| 311 | `item-kind message` | `1` | `1` | PASS |
| 311 | `item-copies-no-text True` | `1` | `1` | PASS |
| 312 | `question-wake-id w-` | `1` | `1` attention: `w-2,w-3` | PASS |
| 312 | `question-wakes 1` | `1` | `0` | FAIL |
| 313 | `item-acked 1` | `1` | `0` | FAIL |
| 403-408, 435-436 | paused and resume legs | — | did not run | NOT RUN |

17 PASS, 2 FAIL, 8 did not run. Every PASS is a product leg working on a live start; the two FAILs
and the eight unrun checks are downstream of one cause: no turn completes, so the PO never acks.

## Observations, not defects

- **Wake re-arm.** `po: wake w-2 stayed unproven after its last rung; the next tick starts again`
  (07:21:05) re-arms the wake and the doorbell reaches the PO again with a new id, `w-3` at 07:21:11;
  the runner then logs `po: wake w-3 reached no rung` every ~6 s until the pause. This is the designed
  retry, and it is what made `question-wakes 2`. With a healthy turn the ack lands in seconds (14 s in
  run `2026-11-09-02`) and the window closes before a re-arm. Worth a look if a slow ack of more than
  ~30 s is expected in normal use.
- The start, pause and stop answers carry the same two health problems as run `2026-11-09-02`:
  `po messaged "uds:/tmp/cc-socks/12297.sock", but no Agent has that display name` and
  `po started no compaction within 30 s of the typed focus note`. This case does not check them.

## Execution mechanics

`case-7501.sh` is the executed script, built by `build-case.py` from the case file: every bash block
verbatim, each prose verify command after its block. It ran once and was stopped when the model defect
was clear, after block 3's verifies and at the start of block 4 (the pause was issued at 07:23:49 and
`control.json` was copied). The case's cleanup did not run, because the script was stopped; the same
steps were run by hand: `resume`, then `stop`, then the Channel removal. The stop took 3:17 (each
session waited its 180 s final-save timeout).

## Evidence

`tests/uat/run/2026-11-09-03/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.log` | The executed script and its full output, 19 verify results |
| `build-case.py`, `preflight.sh` | The builder and the preconditions |
| `evidence/tc-7501-preflight.txt` | The preconditions and the state before the start |
| `evidence/tc-7501-start.txt` | The start's plain answer, with its health problems |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-po-idle.txt`, `…-od-ready.txt` | The two readiness gates |
| `evidence/tc-7501-answer.json` | The post's answer: `delivered_to ["po"]`, record id |
| `evidence/tc-7501-facts.txt` | `delivered`, `topic`, `to`, `message-id`, `items`, `item-kind`, no text |
| `evidence/tc-7501-ack.txt` | `item-acked 0` |
| `evidence/tc-7501-wakes-question.txt` | `wakes 3`, `question-wake-id w-2,w-3`, `question-wakes 2` |
| `evidence/tc-7501-session-argv.txt` | The five session command lines, each `--model copilot-*-5.5` |
| `evidence/tc-7501-model-source.txt` | Local `main` ahead 1, `origin/main` at `ab0c819`, its profile id, the deployed ids |
| `evidence/tc-7501-pause.json`, `…-control-paused.json` | The pause issued before the run was stopped |
| `evidence/attempt-1-teardown-{resume,stop}.txt` | The hand-run teardown |
| `evidence/attempt-1-model-not-found/` | The attempt's copies: log, start, header, facts, wakes, ack, argv, model source, PO transcript (with the `model_not_found` rows), runner wake-retry log |

## VM and guest

- `tart-box stop` after the run; `tart-box status` reads `tart-box: factory-lab is off` and
  `tart list` reads `stopped`. The VM was booted a second time only to read the runner log, then
  stopped again.
- Restored: nothing needed restoring. `~/.claude/settings.json` was never edited; the deployed
  runtimes and every profile file are untouched; the product worktree stays at `5f8b584` with the
  pre-existing untracked `.github/` and `_bmad/`.
- Guest state clean: no runner, no `registry/runner.sock`, launchd job out, `tmux -L celestia` server
  gone, `control.json` `paused: false`, `sessions.json` empty, `channels/interviews.jsonl` removed.
  The guest copy of the run folder is deleted.
- The guest key was never printed, copied or written to evidence.
- Host: only this run folder is new. No source edit, no case edit, no commit, no push, no GitHub
  object.
