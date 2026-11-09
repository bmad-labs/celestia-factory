# UAT run 2026-11-09-04 — Story 7.5, TC-7.5-01

Fifth run for Story 7.5. Branch `docs/epics-6-7-design-batch`, clean. VM `factory-lab`, headless
(`tart-box start`). No `cua-vm` call and no desktop step: every assertion reads a record, a file, the
Claude Code transcript or the CLI's own answer. Host tree synced with the `AGENTS.md` §15 `rsync`
command before the run. Guest local time is UTC; the start ran at `07:45:5xZ`.

No case file was edited. `case-7501.sh` was regenerated from the case with `build-case.py`, so every
bash block ran verbatim. Nothing was waited for by hand and nothing was retyped.

The guest holds a real Claude subscription login (`authMethod: claude.ai`, `subscriptionType: team`).
The product profile commit `5f8b584` is on `origin/main`, so this run needed no `settings.json`
mapping and none was written.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.5-01 | BLOCKED | 26 of 27 checks PASS and 1 FAIL. Every product leg held on live turns: the header, the question's `message` item, one wake, the paused item with no wake, the pause notice's wake and the resume ack. The one FAIL is line 407 `paused-wakes 0`, read as `1`. The case's own wake reader indexes the questions by position (`questions[0]`, `questions[1]`), and a live Operations Director message addressed to the PO landed in the Channel before the case's question. The reader therefore measured the wrong messages. The same cause makes line 312's PASS name wake `w-1` (the Operations Director's own message) instead of `w-2` (the case's question). The product facts are correct; the case text is wrong. Not patched: a wrong case is BLOCKED. |

## Deploy check, before the run

The runner deploys the `.factory-runtime` tree of `origin/main` of the gate clone. All three agree:

| Fact | Command | Value |
| --- | --- | --- |
| gate clone `origin/main` | `git -C $FACTORY_HOME/gate/merge rev-parse refs/remotes/origin/main` | `5f8b5841d8b048297febc5bfdaa59e2ea384254b` |
| tree SHA of `.factory-runtime` | `git -C … rev-parse refs/remotes/origin/main:.factory-runtime` | `8e0dcd19c7b73eefa4a3e42c1fc66c5bc7134a14` |
| deployed runtime | `cat $FACTORY_HOME/registry/runtime.json` | `sha 8e0dcd19…`, `deployed_at 2026-11-09T07:41:32Z` |
| profiles the runner reads | `grep -H '^model' $FACTORY_HOME/runtime/8e0dcd19…/config/profiles/*.toml` | `po`, `architect`, `operations-director`, `review-lead` → `claude-opus-5-5`; `delivery-manager`, `dev`, `validator` → `claude-sonnet-5-5` |
| gate clone profiles | `git show refs/remotes/origin/main:.factory-runtime/config/profiles/{po,delivery-manager}.toml \| grep ^model` | `claude-opus-5-5`, `claude-sonnet-5-5` |

The running runner was still the old tree (`93ba21…`). `celestia start` reloads launchd when the
runner answers another `runtime_sha` than `registry/runtime.json`
(`runner_commands.py:105-110`), so the start reloaded it and every session of this run ran
`runtime_sha 8e0dcd19…`. Proof that turns completed: 57 assistant rows on `claude-opus-5-5` in the PO
transcript, no `error` row, and no `model_not_found` in the runner log after `07:45`.

## Preconditions

The guest held a runner left by an earlier session and one `interviews.jsonl` from run
`2026-11-09-03`. Both are precondition state, not case steps: the runner was stopped with
`celestia stop` (which boots the job out) and the Channel file was removed before the case started.

| Precondition | Command | Observed |
| --- | --- | --- |
| VM up | `tart-box status` | `tart-box: factory-lab is running (pid 95083) at 192.168.64.50` |
| roots exist | `test -d "$PRODUCT_ROOT" && test -d "$FACTORY_HOME"; echo $?` | `0` |
| Factory stopped | `"$FACTORY_HOME/bin/celestia" status` | `The Factory runner is not running; run the command again in a minute` |
| launchd job out | `launchctl print gui/501/dev.celestia….runner` | `Could not find service "…runner" in domain for user gui: 501` |
| no socket | `test ! -S "$FACTORY_HOME/registry/runner.sock"` | `no-socket` |
| no Channel yet | `test ! -e …/channels/interviews.jsonl` | `no-interviews` |
| product repo | `git log --oneline -1` | `5f8b584 config: use subscription model ids in Agent Profiles`, tracked tree clean |
| guest login | `CLAUDE_CONFIG_DIR=<home>/claude claude auth status` | `loggedIn: true`, `authMethod: claude.ai`, `subscriptionType: team` |
| no model mapping | `python3 -c '…["env"]' ~/.claude/settings.json` | `{'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1'}` |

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
[('delivery-manager', 'idle'), ('architect', 'idle'), ('review-lead', 'idle'),
 ('operations-director', 'busy'), ('po', 'idle')]
od-ready True
od-idle True
od-turn-done True
```

The post answered, and the PO took the item:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"record_id":
 "01a1bf48-f36e-71a8-bb2c-b508ba8afc85", "delivered_to": ["po"]}}
```

```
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
 "01a1bf49-b7d8-7393-b6d5-479b19a4b201", "delivered_to": ["po"]}}
settled True
second-items 1
second-unacked True
```

The resume answered `running`, and the PO acked the item it had left waiting:

```
{"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "running", …}}
resumed True
```

### The wake reader and the live Channel traffic

The Channel the case created holds six messages, not two. Before the case posted, the Operations
Director answered a stale PO item of run `2026-11-09-03` (`01a1bf2e-3ee7`, which answers `CF102` in the
Channel created at `07:45`). That produced two `channel.message` rows the case does not post, one of
them addressed to the PO ahead of the case's question:

| Time | Sender | To | What the case counts it as |
| --- | --- | --- | --- |
| `07:49:33.009` | operations-director | po | `questions[0]` |
| `07:49:51.598` | the case's post | po | `questions[1]`, the reader's "second" |
| `07:50:41.880` | the case's paused post | po | `questions[2]`, never read |

Wake and item times from the PO transcript and inbox:

| Row | Time | Wake |
| --- | --- | --- |
| OD message item `01a1bf48-aad4…` | `07:49:33.012` | `w-1` at `07:49:33.241` |
| case question item `01a1bf48-f370…`, acked `07:50:08.848` | `07:49:51.600` | `w-2` at `07:50:01.563` |
| pause notice item `01a1bf49-3a9e…`, acked `07:50:38.266` | `07:50:09.218` | `w-3` at `07:50:36.459` |
| paused item `01a1bf49-b7d9…` | `07:50:41.881` | none until the resume |
| resume notice item `01a1bf4a-4342…` | `07:51:17.173` | `w-4` at `07:51:17.770`; its ack at `07:51:19.557` names this item and the paused one |

Read by record id instead of by position, the product facts are:

| Fact | Expected | Observed |
| --- | --- | --- |
| wakes between the case question's item and its ack | 1 | `w-2` only |
| wakes between the pause notice and its ack | 1 | `w-3` only |
| wakes between the paused item and the resume notice | 0 | `[]` |
| paused item acked before the resume | no | acked at `07:51:19.557`, `1.4 s` after `w-4` |

`evidence/tc-7501-attribution.py` is that reading, over the same records; its output is
`evidence/tc-7501-attribution.txt`.

| Case line | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 78 | start success line | `1` | `1` | PASS |
| 79 | `created 1` | `1` | `1` | PASS |
| 80 | `channel interviews`, `owner operations-director`, `visibility public`, five members | `1` ×4 | `1` ×4 | PASS |
| 81 | `writer runner` | `1` | `1` | PASS |
| 105 | PO registry `idle` | `1` | `po-idle True` | PASS |
| 308 | OD idle, turn finished | `1` | `od-ready True` | PASS |
| 309 | `delivered ['po']` | `1` | `1` | PASS |
| 310 | `topic interview`, `to po`, `message-id True` | `1` ×3 | `1` ×3 | PASS |
| 311 | `items 1`, `item-kind message`, `item-copies-no-text True` | `1` ×3 | `1` ×3 | PASS |
| 312 | `question-wake-id w-`, `question-wakes 1` | `1` ×2 | `1` ×2 | PASS, on the wrong message: `w-1`, not `w-2` |
| 313 | `item-acked 1` | `1` | `1` | PASS |
| 403 | `paused` is `True` | `True` | `True` | PASS |
| 404 | `settled True` | `1` | `1` | PASS |
| 405 | `second-items 1` | `1` | `1` | PASS |
| 406 | `second-unacked True` | `1` | `1` | PASS |
| 407 | `paused-wakes 0` | `1` | `0` | FAIL |
| 408 | `pause-wakes 1` | `1` | `1` | PASS |
| 435 | resume `"state": "running"` | `1` | `1` | PASS |
| 436 | `resumed True` | `1` | `1` | PASS |

## Defects

### 1. The case reads the questions by position (blocks the PASS)

`tests/uat/testcases/TC-7.5-01-the-interviews-channel-and-a-question-that-wakes.md:268-294` takes
`questions[0]` and `questions[1]` of every `channel.message` with `topic == "interview"` and
`to == ["po"]`. It assumes the case's two posts are the first two. Any other interview message the
Operations Director posts in the same Channel shifts both indexes, so:

- `first` becomes a foreign message. Line 312 then proves "one wake" of that message, not of the case's.
- `second` becomes the case's *first* question, and `resume` the pause notice. `paused_wakes` then
  measures the window of the first question, which carries `w-2`, so line 407 reads `1`.

Two fixes for the User to choose:

1. Address the case's messages by record: match `text` starting with `UAT TC-7.5-01` in the order the
   case posted them, or match `request_id` `operations-director:uat:tc-7-5-01` and `…-01b`.
2. Keep a per-run Channel id: the header's id is `evidence/tc-7501-channel.txt`'s first record, and
   read only messages created after it. This does not help; the OD messages are after the header too.

Fix 1 is the small one. Both are case changes, so this run leaves the case untouched.

### 2. The Agents' worktrees carry a stale Role skill (not this case's subject)

The PO read `~/.celestia/bmad-labs-celestia-factory-test/work/po/.claude/skills/factory-po/SKILL.md`
at worktree HEAD `9446dbb` ("chore: carry the Epic 1-2 runtime"). That file has no interview step
(`grep -c interview` → `0`). The product repo at `5f8b584` has it at line 26 (`2` matches, added by
`d343bde`). The Agents' clone fetches `origin/main` (`5f8b584`) but its `main` ref and its five Role
worktrees stay at `9446dbb`; only `work/staging` moves, because `start` resets it to `origin/staging`
(`start_factory_usecase.py:224`). So Story 7.5 AC 2 — "its Role skill answers open interview questions"
— is not provable from the skill text the Agent actually reads. The PO answered anyway, from the wake
and the `inbox.item`, at `07:50:25`.

### 3. Guest state carried into this run (cause of the extra traffic)

The PO inbox keeps items across a stop. The `2026-11-09-03` cleanup removed `interviews.jsonl` but left
the item naming message `01a1bf2e-3ee7` in the inbox. On this start the PO tried to read it, got `CF102`
(the Channel was recreated), and asked the Operations Director about it, which is where the two extra
messages came from. A run that deletes the Channel should also clear the items that name it, or the
next start wakes the Agents on a dead reference.

## Observations, not defects

- The start, pause and resume answers carry the same two health problems as runs `2026-11-09-02` and
  `-03`: `po messaged "uds:/tmp/cc-socks/12297.sock", but no Agent has that display name` (a socket of a
  session that ended before this run) and `po started no compaction within 30 s of the typed focus
  note`. This case does not check them.
- The pause answer names `po messaged "operations-director"` instead of the socket path, because by then
  the PO had messaged an Agent that exists.
- The stop took 3:06 (`stop.json` `started_at 07:51:27Z`, last `term_at 07:54:33Z`; each session waits
  its final-save timeout). The case's own cleanup ran it.

## Execution mechanics

`case-7501.sh` is the executed script, built by `build-case.py` from the case file: every bash block
verbatim, each prose verify command after its block. It ran once, all six blocks, `EXIT=0`; the case's
cleanup (resume, stop, remove the Channel) is block 6 and it ran.

## Evidence

`tests/uat/run/2026-11-09-04/`

| Path | Holds |
| --- | --- |
| `case-7501.sh`, `case-7501.log` | The executed script and its full output, 27 verify results (`26 PASS`, `1 FAIL`) |
| `build-case.py`, `preflight.sh` | The builder and the preconditions |
| `evidence/tc-7501-preflight.txt` | The preconditions, the deploy record, the profiles, the login |
| `evidence/tc-7501-deploy.txt` | `runtime.json`, the worktree HEAD and the deployed profiles |
| `evidence/tc-7501-start.txt` | The start's plain answer, with its health problems |
| `evidence/tc-7501-channel.txt` | The `channel.created` header facts |
| `evidence/tc-7501-channel.jsonl` | The Channel file, recovered from `gate/state` commit `6da80d7` after the case's cleanup removed it |
| `evidence/tc-7501-po-idle.txt`, `…-od-ready.txt` | The two readiness gates |
| `evidence/tc-7501-answer.json`, `…-answer-2.json` | The two posts' answers: `delivered_to ["po"]`, record ids |
| `evidence/tc-7501-facts.txt` | `delivered`, `topic`, `to`, `message-id`, `items`, `item-kind`, no text |
| `evidence/tc-7501-ack.txt` | `item-acked 1` |
| `evidence/tc-7501-wakes-question.txt`, `…-wakes-paused.txt` | The case reader's output: `question-wakes 1`, `pause-wakes 1`, `paused-wakes 1` |
| `evidence/tc-7501-attribution.py`, `…-attribution.txt` | The same records read by id: `w-2` for the question, `w-3` for the pause, `[]` before the resume |
| `evidence/tc-7501-pause.json`, `…-control-paused.json` | The pause answer and the paused `control.json` |
| `evidence/tc-7501-settle.txt` | `settled True` |
| `evidence/tc-7501-paused-facts.txt` | `second-items 1`, `second-unacked True` |
| `evidence/tc-7501-resume.json`, `…-resumed.txt` | The resume answer (`running`) and `resumed True` |
| `evidence/tc-7501-session-argv.txt` | `runtime_sha 8e0dcd19…`, 57 assistant rows on `claude-opus-5-5`, the verify totals |
| `evidence/tc-7501-model-rows.txt` | The PO transcript's model rows and `error-rows 0` |
| `evidence/tc-7501-skill-text.txt` | The skill the PO read (no interview step) and the product repo's (step 6) |
| `evidence/tc-7501-worktree-sha.txt` | The Agents' worktrees at `9446dbb` against `origin/main` `5f8b584` |
| `evidence/tc-7501-sessions-before.json`, `…-po-inbox-before.jsonl` | The state before the start |

## VM and guest

- `tart-box stop` after the run; `tart-box status` reads `tart-box: factory-lab is off` and
  `tart list` reads `stopped`.
- Restored: nothing needed restoring. `~/.claude/settings.json` was never edited, the product worktree
  stays at `5f8b584` with its pre-existing untracked `.github/` and `_bmad/`, and every deployed runtime
  and profile file is untouched. The Channels and the PO inbox are the state the case left, except the
  `interviews.jsonl` the case's own cleanup removed.
- Guest state clean: no runner, no `registry/runner.sock`, launchd job out, `tmux -L celestia` server
  gone, `control.json` `paused: false`, `sessions.json` empty.
- The guest copy of the run folder is deleted. The guest key was never printed, copied or written to
  evidence.
- Host: only this run folder is new. No source edit, no case edit, no commit, no push, no GitHub object.
