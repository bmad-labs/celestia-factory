# Probe report, Epic 9 follow-up, 2026-12-08

Probe agent session. Host commit `c3955cc1`. Guest `factory-lab` (`192.168.64.50`), Claude Code
`~/.celestia/tools/claude/2.1.308/claude`, every command through
`sudo launchctl asuser 501 sudo -u admin zsh -lc`. tmux server `-L probe`, paths `/tmp/probe-*`.
No product code changed. No design edited. No court started. The Factory tmux server `celestia` and
the guest records under `~/.celestia` were never touched.

Evidence: `tests/uat/run/2026-12-08-03/evidence/probes/` (`p27`, `p23`, `p28`, `p22`).

| Probe | Story | Result | One decisive fact |
| --- | --- | --- | --- |
| 1 | 9.27 | PASS | `PermissionRequest` fires in `acceptEdits`; `allow` wrote the file and `deny` refused it, both with no prompt |
| 2 | 9.23 (1) | PASS | `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` kept the survey off at `feedbackSurveyRate: 1`; the control showed it |
| 3 | 9.23 (2) | PASS | Both bell lines reached the transcript as user turns, the second one only when the failing turn ended |
| 4 | 9.28 (4) | PASS | `StopFailure` stdin names the error in `error`, value `authentication_failed` |
| 5 | 9.22 | FAIL | The token is a Claude Code `agentId` (17 hex); no registry field and no `agents --json` field holds it |

---

## Probe 1, Story 9.27: `PermissionRequest` fires and is obeyed

### Command

```bash
CLAUDE=~/.celestia/tools/claude/2.1.308/claude
mkdir -p /tmp/probe-27/repo/.claude/skills/x && cd /tmp/probe-27/repo && git init -q
# /tmp/probe-27/perm-allow.sh: append stdin to /tmp/probe-27/perm.log, then print the allow answer
# /tmp/probe-27/settings-allow.json: {"permissions":{"defaultMode":"acceptEdits"},
#   "hooks":{"PermissionRequest":[{"hooks":[{"type":"command","command":"/tmp/probe-27/perm-allow.sh","timeout":5}]}]}}
tmux -L probe new-session -d -s perm -x 200 -y 50 \
  "cd /tmp/probe-27/repo && exec $CLAUDE --settings /tmp/probe-27/settings-allow.json --setting-sources project"
tmux -L probe send-keys -t perm Down; tmux -L probe send-keys -t perm Enter      # workspace trust
tmux -L probe send-keys -t perm -l "Create .claude/skills/x/SKILL.md with the text hello."
tmux -L probe send-keys -t perm Enter
```

The deny run is the same with `settings-deny.json`, a fresh repo `/tmp/probe-27/repo2` and
`.claude/skills/y/SKILL.md`.

### Raw observed output, allow

stdin, one line, whole object (`p27/perm.log`):

```json
{"session_id":"ff1229ee-4004-4959-9941-c2e64ae173c4","transcript_path":"/Users/admin/.claude/projects/-private-tmp-probe-27-repo/ff1229ee-4004-4959-9941-c2e64ae173c4.jsonl","cwd":"/private/tmp/probe-27/repo","scratchpad_dir":"/private/tmp/claude-501/-private-tmp-probe-27-repo/ff1229ee-4004-4959-9941-c2e64ae173c4/scratchpad","prompt_id":"1857de5b-f015-4a32-9099-9de221282f6b","permission_mode":"acceptEdits","effort":{"level":"medium"},"hook_event_name":"PermissionRequest","tool_name":"Write","tool_input":{"file_path":"/private/tmp/probe-27/repo/.claude/skills/x/SKILL.md","content":"hello"},"permission_suggestions":[{"type":"addRules","rules":[{"toolName":"Edit","ruleContent":"/.claude/skills/x/**"}],"behavior":"allow","destination":"session"}]}
```

stdout that 2.1.308 accepted (exit 0):

```json
{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"allow"}}}
```

Pane after the turn:

```
⏺ Write(.claude/skills/x/SKILL.md)
  1 hello
  ⎿  Allowed by PermissionRequest hook
⏺ I created .claude/skills/x/SKILL.md, and its only content is hello.
```

File: `cat /tmp/probe-27/repo/.claude/skills/x/SKILL.md` → `hello`. No prompt line appeared.

Transcript (`p27/ff1229ee-….jsonl`):

```
{"type": "hook_permission_decision", "decision": "allow", "toolUseID": "toolu_01ENm9LeEVKrN1htbJW2WXXA", "hookEvent": "PermissionRequest"}
TOOL_RESULT: "File created successfully at: /private/tmp/probe-27/repo/.claude/skills/x/SKILL.md …"
```

### Raw observed output, deny

stdout: `{"hookSpecificOutput":{"hookEventName":"PermissionRequest","decision":{"behavior":"deny","message":"CF202 the probe denied this write on purpose"}}}`

Pane:

```
⏺ Write(.claude/skills/y/SKILL.md)
  ⎿  Error: CF202 the probe denied this write on purpose
  ⎿  Denied by PermissionRequest hook
⏺ I didn't create .claude/skills/y/SKILL.md. The write was blocked with the message "CF202 the probe denied this write on purpose", so nothing was written.
```

`ls /tmp/probe-27/repo2/.claude/skills/y/` → empty. Transcript: `hook_permission_decision` with
`"decision": "deny"`, and the tool_result `"CF202 the probe denied this write on purpose"` with
`is_error: true`. No prompt line appeared. The model did not retry.

### Result: PASS

Field names confirmed, exactly as `hooks.md:34` assumes and one more:

| Field | Value in this run |
| --- | --- |
| `tool_name` | `Write` (a new file; `Edit` for an existing one) |
| `tool_input` | `{"file_path": …, "content": …}` |
| `hook_event_name` | `PermissionRequest` |
| `permission_mode` | `acceptEdits` |
| `session_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `prompt_id` | present |
| `effort` | `{"level":"medium"}` |
| `permission_suggestions` | present, a list of `addRules` entries |

`tool_input` is not the only field the use case may meet: `permission_suggestions` carries the rule
Claude Code would add, and a hook that answers `allow` overrides it (the file was written and the
rule was not consulted).

### Consequence for spec 9.27

Spec unchanged. Two design-package notes for `bmad-correct-course`:

1. `hooks.md:34` marks `tool_name, tool_input` `[ASSUMPTION]`. That marker can go, and
   `permission_suggestions` can be named as present and ignored.
2. The answer must carry `hookSpecificOutput.hookEventName: "PermissionRequest"`, as tested. Whether
   2.1.308 accepts the answer without that key was not tested, so the spec should keep the key.

---

## Probe 2, Story 9.23 probe 1: the feedback survey stays off

### Command

Two sessions, same repo `/tmp/probe-23/repo`, both with `"feedbackSurveyRate": 1` so the survey is
certain to show, and `DISABLE_AUTOUPDATER`/`DISABLE_UPDATES` in `env`:

| Session | Settings `env` |
| --- | --- |
| `ctl` (control) | `DISABLE_AUTOUPDATER`, `DISABLE_UPDATES` |
| `fix` | the same, plus `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY: "1"` |

```bash
tmux -L probe new-session -d -s ctl -x 200 -y 50 \
  "cd /tmp/probe-23/repo && exec $CLAUDE --settings /tmp/probe-23/settings-survey-control.json --setting-sources project"
# workspace trust, then six turns: "Say only: turn one" … "turn six", about 18 s apart
tmux -L probe capture-pane -p -t ctl -S -400 | grep -c "How is Claude doing"
```

The same for `fix` with `settings-survey-fix.json`.

### Raw observed output

Control at 09:05 (fifth turn), `p23/ctl-pane-survey.txt`:

```
✻ Cogitated for 2s · done 9:05 AM

● How is Claude doing this session? (optional)
  1: Bad    2: Fine   3: Good    0: Dismiss

────────────────────────────────────────────────────────────────────────────
❯
```

The block sits directly above the input line `❯`, which is what `prompt_draft` reads as a draft
(`shared/domain/rules/prompt_draft.py:24-33`).

Fix at 09:29, after six turns:

```
grep -c "How is Claude doing" /tmp/probe-23/fix-pane-final.txt
0
grep -c "How is Claude doing" /tmp/probe-23/ctl-pane-final.txt
1
```

### The spec's own form does not reproduce the survey

A failed turn alone does not raise the survey. In two sessions (`sf2` closed port, `db` closed port)
one turn failed with `API Error: Connection refused … (ECONNREFUSED)` and the pane held no survey
line. The survey is sampled, not failure-driven: `settings-reference.md` gives the default rate as
`unset` (remote, or `0.005`) and `feedbackSurveyRate: 1` as the local override. So the control above
is the form that can prove the fix, and the "one failed turn" form cannot.

### Result: PASS, with a stronger control than the spec's

### Consequence for spec 9.23: one clause must change

The spec's probe text ("force one failed turn … Pass: `0`") cannot pass by itself: `0` also holds
when the survey was never due. Replace the pass condition with the measured control: both sessions
run `feedbackSurveyRate: 1`; the control shows the line, the session with
`CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1` shows none.

### Second finding: `--settings` `env` is not in the process environment

`ps eww` of the `fix` process holds 34 variables and none of them is `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`,
`ANTHROPIC_BASE_URL` or `DISABLE_UPDATES`, while `ANTHROPIC_BASE_URL` in the same `env` block clearly
reached the API client (the turn answered `ECONNREFUSED`). Claude Code applies the `--settings` `env`
block inside the process; it does not export it.

That makes the UAT check in `tests/uat/testcases/TC-9.23-01-…md`, Scenario 1, unable to pass:

```bash
ps eww -p "$(pid_of "$a")" | tr ' ' '\n' | grep -c '^CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1$'
```

It answered `0` for a session that has the variable in its `--settings` `env` and honours it.

Two ways to fix, one clause each:

- Add `"CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"` to `session_environment`
  (`runtime/celestia/shared/domain/rules/session_environment.py:42-54`), where `DISABLE_UPDATES`
  already sits, so the process env holds it and Scenario 1 passes as written; keep the settings `env`
  entry too, because the design settings carry it.
- Or change Scenario 1 to read the rendered `--settings` file, or to the survey behaviour.

The spec's Implementation Notes name only the settings `env` block, so the first option adds a clause.

---

## Probe 3, Story 9.23 probe 2: the doorbell after a failed turn

### Command

Scratch settings copy the real `FileChanged` entry of `runtime/settings/operations-director.json:88-99`,
`asyncRewake` and timeout 30, with a bell at `/tmp/probe-23/bell`. A `SessionStart` hook answers the
watch list, as `hooks.md:31` says:

```json
{"hookSpecificOutput":{"hookEventName":"SessionStart","watchPaths":["/tmp/probe-23/bell"]}}
```

Session `db` runs with `ANTHROPIC_BASE_URL=http://127.0.0.1:9` (closed), so the first turn fails:

```bash
tmux -L probe send-keys -t db -l "Say only: hello"; tmux -L probe send-keys -t db Enter
# pane: ⏺ API Error: Connection refused … (ECONNREFUSED)   ✻ Sautéed for 2m 49s · done 9:07 AM
echo "[probe-wake id=p-1] New work" >> /tmp/probe-23/bell; sleep 20
echo "[probe-wake id=p-2] New work" >> /tmp/probe-23/bell
```

### Raw observed output

`p23/filechanged.log`, two calls:

```json
{"session_id":"148fb1b7-…","transcript_path":"…","cwd":"/private/tmp/probe-23/repo","scratchpad_dir":"…","prompt_id":"84684853-…","hook_event_name":"FileChanged","file_path":"/tmp/probe-23/bell","event":"change"}
{"session_id":"148fb1b7-…","transcript_path":"…","cwd":"/private/tmp/probe-23/repo","scratchpad_dir":"…","prompt_id":"97395185-…","hook_event_name":"FileChanged","file_path":"/tmp/probe-23/bell","event":"change"}
```

`file_path` is confirmed, and the input also carries `event: "change"`.

Transcript, the two user turns (`p23/148fb1b7-….jsonl`):

```
2026-12-08T09:08:47.972Z USER-TURN p-1
2026-12-08T09:11:54.564Z USER-TURN p-2
```

The turn content:

```
<task-notification>
<summary>Stop hook feedback</summary>
</task-notification>
<system-reminder>
Stop hook blocking error from command "FileChanged": [probe-wake id=p-1] New work
</system-reminder>
```

### Result: PASS, with one timing fact

`p-1` became a user turn at once, at the end of the failed turn. `p-2` was enqueued at 09:09:07
(`queue-operation` `enqueue`) and became a user turn at 09:11:54, when the next failing turn ended
after 3 m 07 s. A wake line reaches the session only at a turn boundary; a turn that keeps failing
holds the line in the queue.

That is N2's shape: the DM's bell held w-1…w-13 while its transcript held w-1…w-4.

### Consequence for spec 9.23

Spec unchanged. Add one sentence to `## Verification`: the doorbell delivers, and a line waits for
the running turn to end, so a session whose turns keep failing is deaf for the length of each turn,
and the AC 3 restart is the cure.

---

## Probe 4, Story 9.28 probe 4: `StopFailure` error payload

### Command

A `StopFailure` hook appends its stdin to `/tmp/probe-28/stopfailure.log`. Two forced failures.

1. Closed port: `"ANTHROPIC_BASE_URL": "http://127.0.0.1:9"` in the settings `env`.
2. Authentication: a local HTTP server on `127.0.0.1:8799` answers every request with

```json
{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"}}
```

and `HTTP 401`, set through `"ANTHROPIC_BASE_URL": "http://127.0.0.1:8799"`.

```bash
tmux -L probe new-session -d -s sf2 -x 200 -y 50 \
  "cd /tmp/probe-28/repo && exec $CLAUDE --settings /tmp/probe-28/settings-closedport.json --setting-sources project"
tmux -L probe send-keys -t sf2 -l "Say only: hello"; tmux -L probe send-keys -t sf2 Enter
```

A bogus `ANTHROPIC_API_KEY` in the settings `env` alone changed nothing: the claude.ai login won, and
the turn answered `hello`. So the 401 server is the form that forces the failure.

### Raw observed output

`p28/stopfailure.log`:

```json
{"session_id":"dd3dcc31-e36b-4256-9c3d-5bc07c8b7527","transcript_path":"…","cwd":"/private/tmp/probe-28/repo","scratchpad_dir":"…","prompt_id":"3286943c-9bb3-4f27-a29a-ef5d26ac5ae2","effort":{"level":"medium"},"hook_event_name":"StopFailure","error":"server_error","last_assistant_message":"API Error: Connection refused — a firewall or proxy may be blocking it (ECONNREFUSED)"}
```

```json
{"session_id":"0d15b854-8711-48d9-89bd-2a5d4a39863f","transcript_path":"…","cwd":"/private/tmp/probe-28/repo","scratchpad_dir":"…","prompt_id":"f744a669-36b1-4e39-a3df-76c5271200f4","effort":{"level":"medium"},"hook_event_name":"StopFailure","error":"authentication_failed","last_assistant_message":"Not logged in · Please run /login"}
```

Panes: `⏺ API Error: Connection refused … (ECONNREFUSED)` and `⎿ Not logged in · Please run /login`.

### Result: PASS

| Field | Value |
| --- | --- |
| `error` | `authentication_failed` |
| `error`, other failure | `server_error` |
| `last_assistant_message` | `Not logged in · Please run /login` |
| also present | `session_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `prompt_id`, `effort`, `hook_event_name` |

`authentication_failed` was forced, so the spec's value is the observed value.

### Consequence for spec 9.28

Spec unchanged; the `[ASSUMPTION]` on `error` in `hooks.md:38` can go. A network failure is
`server_error`, not a separate value, so the use case must not read `server_error` as a login loss.
That is already how the spec writes it.

---

## Probe 5, Story 9.22: the 17-hex token

### (a) Every occurrence in `tests/uat/run/2026-12-08-01/`

62 occurrences, 4 files:

| File | Count |
| --- | --- |
| `evidence/run2/health-final.jsonl` | 57 |
| `evidence/run2/health-2033.jsonl` | 2 |
| `log.md` | 2 |
| `findings.md` | 1 |

Every health row is the same problem:

```json
{"check":"health-problem","subject":"dm-recipient","detail":"lab-1-dev messaged \"a1f1fd86d406e0b51\", but no Agent has that display name; the message is not recorded"}
```

`log.md:122` and `log.md:136` and `findings.md:17` quote that detail. No transcript under the run
folder holds the token.

### (b) `claude agents --json`

A throwaway `CLAUDE_CONFIG_DIR` cannot log in: the credential is a keychain item bound to the config
directory path, so a fresh directory showed the login-method screen (`1. Claude account with
subscription …`). `agents --json` in that directory answered `[]` because no session can run there.
The entry below was read with the default config directory and a scratch repo `/tmp/probe-22/repo`.

```bash
cd /tmp/probe-22/repo && ~/.celestia/tools/claude/2.1.308/claude --bg "Say only: hello"
# backgrounded · d77eff7a
~/.celestia/tools/claude/2.1.308/claude agents --json
```

One entry, every field (`p22/agents.json`):

```json
{
    "pid": 10385,
    "id": "d77eff7a",
    "cwd": "/private/tmp/probe-22/repo",
    "kind": "background",
    "startedAt": 1796721717366,
    "sessionId": "d77eff7a-9fab-475c-bf1f-b20080d2dcf6",
    "name": "say hello greeting",
    "status": "idle",
    "state": "done"
}
```

The live interactive entries carry `pid`, `cwd`, `kind`, `startedAt`, `sessionId`, `name`, `status`
only. No field is a 17-hex string: `id` is 8 hex and is a prefix of `sessionId`, which is a UUID.

### (c) Which registry field could match a 17-hex form

`display_names.py:29-38` builds the map from Term Set display names and Lab names; `:23-26` maps a
`uds:…/<pid>.sock` address to an `int` pid. `record_sent_message_usecase.py:69` reads
`names.get(request.to) or self._session_agent(request.to)`, and `_session_agent` (`:122-130`)
matches a `pid` only.

The registry entry is `shared/domain/entities/session.py:9-42`: `agent_id` (a Role value or a
`<lab>-<member>` id), `role`, `session_id` (UUID), `pid` (int), `display_name`, `window_id`,
`marker` (`n-` plus 16 hex, `launch_session_handler.py:61-62`), `runtime_sha` (40 hex), `started_at`,
`status`, `compactions`, `compactions_unplanned`, `messaging_socket`, `messaging_token`, `profile`,
`story_id`, `holdout_read`, `last_stop_at`, `last_outcome_at`, `turn_blocks`.

No field is a 17-hex string whole. A 17-hex value could be a prefix of `runtime_sha`, which is not a
recipient field, or of a `session_id` with its dashes removed, which AC 2 does allow. No session id
in the run evidence starts `a1f1fd86`: a UUID there would appear as `a1f1fd86-…`, and `grep` finds
none.

What the token is: Claude Code's `agentId`. In the guest court transcripts, 147 values match
`"agentId":"[0-9a-f]{17}"`, for example `aff779201b335a268`. The token has that exact shape.

### Result: FAIL

`claude agents --json` exposes no 17-hex field, and no registry field holds one. The token is a
Claude Code subagent id, which the Factory never stores.

### Consequence for spec 9.22: AC 2 must not be built as written

Design decision 1 of the spec covers this case exactly: "If the id comes from `claude agents --json`
and the registry does not store it, the fallback in `shared-domain.md:67` cannot match it; then stop
and run `bmad-correct-course` for a registry field before AC 2 is built."

The probe shows worse than that: `claude agents --json` does not carry it either. So
`bmad-correct-course` is needed before AC 2, and the test
`test_should_resolve_the_token_a1f1fd86d406e0b51_when_it_names_a_registered_session` cannot pass
with any registry field that exists today.

AC 1 and AC 3 do not depend on this probe and can be built.

---

## Changes to the guest and the host

| Change | State |
| --- | --- |
| tmux server `-L probe`, five sessions, and its socket | removed |
| `/tmp/probe-22`, `-23`, `-27`, `-28`, `/tmp/probe-evidence*`, the fake 401 server (pid 6448) | removed; server stopped |
| Background session `d77eff7a` and its supervisor | stopped, removed, daemon stopped |
| Claude Code auto-update, started by the first probe session (its settings had no `DISABLE_AUTOUPDATER`) | it wrote 2.1.339 and pointed `~/.local/bin/claude` at it; the symlink is back to `2.1.337` and the 2.1.339 binary is deleted; `~/.claude/.last-update-result.json` is deleted because the prior content was not recorded |
| `~/.claude.json` | six probe project entries removed, including a dead `/private/tmp/probe-cwd` entry that predates this report; the file parses |
| Probe transcripts, scratchpads under `/tmp/claude-501` | removed; copies are in the evidence folder |
| Pinned binary `~/.celestia/tools/claude/2.1.308/claude` | unchanged, still answers `2.1.308` |
| `~/.celestia/bmad-labs-celestia-factory-test/registry/sessions.json` | unchanged, `updated_at` `2026-12-08T05:19:20Z` |

Every scratch session ran with no `PreToolUse`/`Stop`/other Factory hook, so no probe could report to
the runner.
