# UAT run 2026-11-09-05 — Story 7.5, TC-7.5-01

Sixth run for Story 7.5. Repo `main` clean at `803baa1`, with one uncommitted case edit: the wake
reader now matches its two questions by `request_id` (`operations-director:uat:tc-7-5-01` and `…-01b`).
VM `factory-lab`, headless (`tart-box start`). No `cua-vm` call and no desktop step: every assertion
reads a record, a file, the Claude Code transcript or the CLI's own answer. Host tree synced with the
`AGENTS.md` §15 `rsync` command before the run. Guest local time is UTC; the start ran at `16:12:5xZ`.

The case file was not edited. `case-7501.sh` was regenerated from the case with `build-case.py`, so
every bash block ran verbatim. Nothing was waited for by hand and nothing was retyped.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | PASS | 27 of 27 checks PASS, 0 FAIL. Every product leg held on live turns: the header, the question's `message` item, one wake, the paused item with no wake, the pause notice's wake and the resume ack. The `request_id` reader now names the case's own messages, and the wake ids line up with the records read independently by id. |

## Preconditions

The guest held a runner left by an earlier session and the inbox items of runs `2026-11-09-03`/`-04`.
Both are precondition state, not case steps. The runner was stopped with `celestia stop` (which boots
the launchd job out). The inboxes held 16 items whose `ref` named messages of deleted Channels; they
were pruned with the harness script before the start, because the case's own cleanup now prunes too and
this run starts from a clean channel state.

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box start` | `factory-lab is up at 192.168.64.50` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"; echo $?` | `0` |
| Factory stopped | `"$FACTORY_HOME/bin/celestia" status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` |
| orphans pruned | `prune-orphan-items.py "$FACTORY_HOME/gate/state/.factory"` | `orphan-items-removed=16` |
| control | `cat …/control.json` | `paused: false`, `updated_at 07:51:23Z` |
| sessions | `cat …/registry/sessions.json` | `{"sessions": []}` |
| product repo | `git log --oneline -1` | `5f8b584 config: use subscription model ids in Agent Profiles`, tracked tree clean |
| guest login | `CLAUDE_CONFIG_DIR=<home>/claude claude auth status` | `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: team` |
| no model mapping | `python3 -c '…["env"]' ~/.claude/settings.json` | `{'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1'}` |

The first preflight read `Stopped. No Agent runs.` (the runner's own summary while it is up) and an
active launchd job. That runner was stopped before the case ran; the values above are the state the
case started from.

## Deploy check

The runner deploys the `.factory-runtime` tree of `origin/main` of the gate clone. All agree:

| Fact | Command | Value |
| --- | --- | --- |
| gate clone `origin/main` | `git -C $FACTORY_HOME/gate/merge rev-parse refs/remotes/origin/main` | `5f8b5841d8b048297febc5bfdaa59e2ea384254b` |
| tree SHA of `.factory-runtime` | `git -C … rev-parse refs/remotes/origin/main:.factory-runtime` | `8e0dcd19c7b73eefa4a3e42c1fc66c5bc7134a14` |
| deployed runtime | `cat $FACTORY_HOME/registry/runtime.json` | `sha 8e0dcd19…`, `deployed_at 2026-11-09T07:41:32Z` |
| profiles the runner reads | `grep -H '^model' $FACTORY_HOME/runtime/8e0dcd19…/config/profiles/*.toml` | `po`, `architect`, `operations-director`, `review-lead` → `claude-opus-5-5`; `delivery-manager`, `dev`, `validator` → `claude-sonnet-5-5` |
| product worktree profiles | `grep -H '^model' $PRODUCT_ROOT/.factory-runtime/config/profiles/*.toml` | same |

Turns completed on the pinned model: 33 assistant rows on `claude-opus-5-5` in the PO transcript, no
`error` row.

## TC-7.5-01 — values

The start wrote one header:

```
created 1
channel interviews
owner operations-director
visibility public
members po,architect,delivery-manager,review-lead,operations-director
writer runner
```

The `interviews` Channel held these messages during the run, read from gate/state commit `976a020`:

| Time | Sender | Request id | To | Subject |
| --- | --- | --- | --- | --- |
| `16:12:55.405` | runner | `runner:channel:interviews` | — | `channel.created` |
| `16:13:57.133` | operations-director | `operations-director:uat:tc-7-5-01` | po | the case's question |
| `16:14:12.469` | po | `po:uat:tc-7-5-01:reply` | operations-director | the PO's live answer (TC-7.5-02's subject) |
| `16:14:24.941` | operations-director | `operations-director:uat:tc-7-5-01b` | po | the case's paused question |
| `16:15:14.670` | po | `po:uat:tc-7-5-01b:reply` | operations-director | the PO's live answer after the resume |

Both readiness gates held:

```
po-idle True
[('architect', 'idle'), ('operations-director', 'busy'), ('delivery-manager', 'idle'),
 ('review-lead', 'idle'), ('po', 'idle')]
od-ready True
od-idle True
od-turn-done True
```

The post answered, and the PO took the item:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id":
 "01a1c116-760d-71be-b681-66949bf23496", "delivered_to": ["po"]}}
delivered ['po']
topic interview
to po
message-id True
items 1
item-kind message
item-copies-no-text True
item-acked 1
```

The pause and the second question:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "paused", …}}
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id":
 "01a1c116-e2ad-761e-83a2-6d533143142c", "delivered_to": ["po"]}}
settled True
second-items 1
second-unacked True
```

The resume answered `running`, and the PO acked the item it had left waiting:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "running", …}}
resumed True
```

### The wake reader, and the same records read by id

The case reader now picks its two messages by `request_id`. Its output:

| When written | `wakes` | `question-wake-id` | `question-wakes` | `pause-wakes` | `paused-wakes` |
| --- | --- | --- | --- | --- | --- |
| after the question | 1 | `w-1` | 1 | 0 | 0 |
| after the paused question | 2 | `w-1` | 1 | 1 | 0 |

`evidence/tc-7501-attribution.py` reads the same transcripts, Channel and inbox by `request_id`; its
output is `evidence/tc-7501-attribution.txt`:

| Window | Item | Ack | Wakes inside |
| --- | --- | --- | --- |
| case question → its ack | `16:13:57.135` | `16:13:59.356` | `['w-1']` |
| case paused question → resume notice | `16:14:24.942` | `16:15:06.501` | `['w-3']`, which is the resume notice's wake at `16:15:04.693`; the pause window ends at the notice's own `16:15:04.327`, so the case's `paused-wakes 0` matches |
| pause notice → its ack | `16:14:02.421` | `16:14:19.650` | `w-2` at `16:14:17.922`, the positive control |
| resume notice → its ack | `16:15:04.327` | `16:15:06.501` | `w-3` at `16:15:04.693` |

Two earlier PO transcript rows (`16:13:09.302`, `16:13:11.301`) contain the words `factory-wake` in
tool results; neither has the `[factory-wake id=…]` pattern, so the reader does not count them. All
five wake rows and the three doorbells agree with the records above.

### Checks

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 78 | start success line | `1` | `1` | PASS |
| 79 | `created 1` | `1` | `1` | PASS |
| 80 | `channel interviews`, `owner operations-director`, `visibility public`, five members | `1` ×4 | `1` ×4 | PASS |
| 81 | `writer runner` | `1` | `1` | PASS |
| 105 | PO registry `idle` | `1` | `po-idle True` | PASS |
| 315 | OD idle, turn finished | `1` | `od-ready True` | PASS |
| 316 | `delivered ['po']` | `1` | `1` | PASS |
| 317 | `topic interview`, `to po`, `message-id True` | `1` ×3 | `1` ×3 | PASS |
| 318 | `items 1`, `item-kind message`, `item-copies-no-text True` | `1` ×3 | `1` ×3 | PASS |
| 319 | `question-wake-id w-`, `question-wakes 1` | `1` ×2 | `1` ×2, on the case's own message | PASS |
| 320 | `item-acked 1` | `1` | `1` | PASS |
| 410 | `paused` is `True` | `True` | `True` | PASS |
| 411 | `settled True` | `1` | `1` | PASS |
| 412 | `second-items 1` | `1` | `1` | PASS |
| 413 | `second-unacked True` | `1` | `1` | PASS |
| 414 | `paused-wakes 0` | `1` | `0` | PASS |
| 415 | `pause-wakes 1` | `1` | `1` | PASS |
| 442 | resume `"state": "running"` | `1` | `1` | PASS |
| 443 | `resumed True` | `1` | `1` | PASS |

Totals from `case-7501.log`: `VERIFY … PASS` 27, `VERIFY … FAIL` 0. Line 80 and 317/318/319 each
carry more than one command, which is why 19 case lines give 27 results.

## Defects

### 1. The cleanup reads `$HARNESS`, which no precondition defines

`tests/uat/testcases/TC-7.5-01-the-interviews-channel-and-a-question-that-wakes.md:455` runs
`python3 "$HARNESS/prune-orphan-items.py" …`. The case names `RUN_DIR`, `PRODUCT_ROOT` and
`FACTORY_HOME` and exports them in its blocks; `HARNESS` is never set and its Preconditions do not
list it. Unset, the line becomes `python3 "/prune-orphan-items.py"` and fails, and no `set -e` stops
the block, so the prune would be skipped with only a stderr line. This run exported it:

```
export HARNESS=/Users/admin/celestia-factory/tests/uat/harness/story-3-7
```

and the cleanup printed `orphan-items-removed=7`. Not a blocker for this case's assertions, but the
next runner cannot prune without inventing the value. Proposed fix: add the export to the cleanup
block, or name the script by its repo path.

### 2. The Agents' worktrees still carry a stale Role skill (not this case's subject)

The PO read `~/.celestia/bmad-labs-celestia-factory-test/work/po/.claude/skills/factory-po/SKILL.md`
at worktree HEAD `9446dbb`. That file has no interview step (`grep -c interview` → `0`,
sha `91af6921…`). The product repo at `5f8b584` has it at line 26 (`2` matches, sha `e5e7e488…`). The
clone's `main` ref stays at `31b2d03` and its five Role worktrees at `9446dbb`; only `work/staging`
moves to `origin/main` `5f8b584` (`start_factory_usecase.py:224`). Story 7.5 AC 2 — "its Role skill
answers open interview questions" — is therefore still not provable from the skill text the Agent
reads. The PO answered from the wake and the `inbox.item` at `16:14:12`.

### 3. Orphan inbox items were left by the two earlier runs (precondition, now pruned)

The pre-run prune removed 16 `message` items whose Channels no longer existed, 7 of them from run
`2026-11-09-04`. The case's new cleanup prunes its own items, so this is a one-off cleanup of earlier
state, not a new defect. Recorded because it is the cause of the extra Channel traffic in run
`2026-11-09-04`.

## Observations, not defects

- The start, pause and resume answers carry two health problems: `po started no compaction within 30 s
  of the typed focus note` and `po messaged "operations-director", but no Agent has that display name;
  the message is not recorded`. The display name does exist (the OD pane is `factory:Asmoday`), so the
  second line names a message rather than a pane. This case does not check either.
- The Channel carried the PO's two live replies during the run. The old position reader counted them;
  the `request_id` reader does not, which is the fix this run confirms.
- The stop took 3:13 (`control.json` pause at `16:15:10`, last session term at `16:18:31`). The case's
  own cleanup ran it.

## Execution mechanics

`case-7501.sh` is the executed script, built by `build-case.py` from the case file: every bash block
verbatim, each prose verify command after its block. It ran once, all six blocks. Block 6 (cleanup)
printed `orphan-items-removed=7`.

## Evidence

`tests/uat/run/2026-11-09-05/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.log` | The executed script and its full output, 27 verify results (`27 PASS`, `0 FAIL`) |
| `build-case.py`, `preflight.sh` | The builder and the preconditions |
| `evidence/tc-7501-preflight.txt` | The preconditions, the orphan prune, the deploy record, the profiles, the login |
| `evidence/tc-7501-preconditions-after-stop.txt` | The state the case started from, after the leftover runner was stopped |
| `evidence/tc-7501-start.txt` | The start's plain answer, with its health problems |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-channel.jsonl` | The Channel file, recovered from gate/state commit `976a020` after the case's cleanup removed it |
| `evidence/tc-7501-po-idle.txt`, `…-od-ready.txt` | The two readiness gates |
| `evidence/tc-7501-answer.json`, `…-answer-2.json` | The two posts' answers: `delivered_to ["po"]`, record ids |
| `evidence/tc-7501-facts.txt` | `delivered`, `topic`, `to`, `message-id`, `items`, `item-kind`, no text |
| `evidence/tc-7501-ack.txt` | `item-acked 1` |
| `evidence/tc-7501-wakes-question.txt`, `…-wakes-paused.txt` | The case reader's output: `question-wake-id w-1`, `question-wakes 1`, `pause-wakes 1`, `paused-wakes 0` |
| `evidence/tc-7501-attribution.py`, `…-attribution.txt` | The same records read by `request_id`: `w-1` for the question, `w-2` for the pause notice, `w-3` for the resume notice, none in the pause window |
| `evidence/tc-7501-po-inbox-run.jsonl`, `find-inbox-snapshot.py` | The PO inbox at gate/state `976a020`, before the cleanup pruned it |
| `evidence/tc-7501-pause.json`, `…-control-paused.json` | The pause answer and the paused `control.json` |
| `evidence/tc-7501-settle.txt` | `settled True` |
| `evidence/tc-7501-paused-facts.txt` | `second-items 1`, `second-unacked True` |
| `evidence/tc-7501-resume.json`, `…-resumed.txt` | The resume answer (`running`) and `resumed True` |
| `evidence/tc-7501-session-argv.txt`, `…-transcript-facts.txt` | `runtime_sha 8e0dcd19…`, 33 assistant rows on `claude-opus-5-5`, no `error` row, the five wake rows |
| `evidence/tc-7501-skill-text.txt`, `…-skill-text-head.txt` | The skill the PO read (no interview step) and the product repo's (step 6); the `po-skill-steps` line inside the first file is a failed `sed` (quoting), and the head is in the second file |
| `evidence/tc-7501-sessions-before.json`, `…-po-inbox-before.jsonl` | The state before the start, after the precondition prune |

## VM and guest

- `tart-box stop` after the run; `tart-box status` reads `tart-box: factory-lab is off` and
  `tart list` reads `stopped`.
- Restored: nothing needed restoring. `~/.claude/settings.json` was never edited, the product worktree
  stays at `5f8b584` with its pre-existing untracked `.github/` and `_bmad/`, and every deployed runtime
  and profile file is untouched.
- Guest state clean: no runner, no `registry/runner.sock`, launchd job out, `tmux -L celestia` server
  gone, `control.json` `paused: false`, `sessions.json` empty, no `interviews.jsonl`, inboxes pruned.
- The guest keeps its copy of the run folder; the host copy above is the record of the run. The guest
  key was never printed, copied or written to evidence.
- Host: only this run folder is new. No source edit, no case edit, no commit, no push, no GitHub object.
