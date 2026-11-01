# Deferred work register

Each story spec also lists what it accepted in its `deferred:` frontmatter when the build could not
resolve it without a design change; those entries are part of this register and are read the same way.
A Story that fixes an item removes it here and from the spec it came from.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md gives two lint orders (line 25 "ruff check, then ruff format --check"; lines 240-241 the reverse).
  evidence: Both lines were written by Story 1.1; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: AGENTS.md lines 6, 293 and 317 still say no Factory code exists and the code tree is planned.
  evidence: Story 1.1 created the code tree; the fix edits an agent-context file.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`
  summary: Pin the pytest and ruff versions used by the test and lint commands.
  evidence: `--with pytest` and `--with ruff` resolve the newest release each run, so lint or format results can change with no code change; the fix edits AGENTS.md.- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-3-validated-factory-settings.md`
  summary: Pin `jsonschema` in the test command to the version the runner app's PEP 723 header pins (`4.26.0`).
  evidence: medium. Three tests assert jsonschema's English messages; a new release can reword them. The fix edits AGENTS.md.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-6-runner-control-socket-and-celestia-cli.md`
  summary: A process whose parent exits is reparented to launchd (pid 1), so an Agent that runs `celestia` in a detached grandchild (`sh -c 'celestia stop &'`) binds as the User and may call `control.*`.
  evidence: high for AD-2 ("an Agent cannot fake its own process tree"). The parent chain is the only binding input; a fix needs another signal (process group or session id, tty, the post-MVP sandbox) and a spine decision.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-6-runner-control-socket-and-celestia-cli.md`
  summary: `celestia start` does not notice a running runner built from older runtime code; report the runner's runtime version in `control.status` and restart on a mismatch.
  evidence: medium. After an upgrade the old runner keeps running and `start` reports success. Fits the locked runtime deploy (Story 1.17).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-7-start-checks-before-any-agent-runs.md`
  summary: Check the Blueprint parts on `origin/main` (or in `work/staging/` after the sync), not only in the User's local folder; refuse when the Blueprint is not committed and pushed.
  evidence: medium. Agents read `staging`; a local-only Blueprint passes the start check and the Agents start without it. Needs the CLI to send a path relative to the repo root.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-8-launch-agent-sessions-in-tmux-with-their-profiles.md`
  summary: After a launch, confirm the session still runs (launch crash window 10 s, retry once) before reporting it as running.
  evidence: medium. A pane that dies at once (CF602 race, failed exec, unknown resume id) is still registered and reported as running. Story 1.11 owns the crash window.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`
  summary: A crash records no pane tail and tells the Delivery Manager nothing; the tick writes `session.ended` with `end_reason: crash` and opens `claude-agents` only.
  evidence: low. `04-egress-api/claude-cli.md` asks for the window's last lines and a notice; this Story makes no `capture-pane` call and no messaging call. Sprint change proposal §4.3 moves both to a later Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`
  summary: The crash retry budget lives in runner memory, so a restart gives every Agent a fresh retry.
  evidence: accepted (AD-1). A restart adopts or resumes cleanly; a budget on disk would need a new record kind. Sprint change proposal §4.3 records the rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`
  summary: A Lab Role's session is skipped, not resumed: its worktree is not `work/<role>`.
  evidence: medium. `refresh_session_status_usecase.py` leaves an entry whose Role is not in `SHARED_ROLES` alone and logs it once; Epic 4 owns Lab worktrees and their recovery.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`
  summary: The dead-window kill now happens in Story 1.11, before the resume; the post-launch check of the Story 1.8 entry above stays open.
  evidence: `refresh_session_status_usecase.py` calls `tmux.kill_window` on a `crash`, so `factory` no longer collects one dead window per crash. The launch path still reports a session running without checking its pane.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`
  summary: Wake step 4 (stop and resume with the doorbell as its first prompt) is not built; the ladder ends after the gated `send-keys`.
  evidence: accepted (spec decision 2026-10-31). A live `idle` session holds its own lock, so `LaunchSessionHandler._check_free` refuses its session id, and stopping it needs `StopSessionCommand` (Story 1.14). `wake_agent_handler.py` logs a wake that reached no rung, or one that stayed unproven after its last rung, and the next tick starts again. Sprint change proposal §4.1 records the rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`
  summary: A `SessionStart` report can be lost while `control.start` holds the runner's one worker for longer than the hook's 2 s answer timeout, so that session keeps no messaging socket.
  evidence: medium. The hook answers locally with `watchPaths` and, as the spec asks, does not spool the report (a stale socket path is worthless). Every later wake of that session falls back to the bell, which still works; the socket step is lost until the session restarts and reports again.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`
  summary: A wake that reaches no proven rung leaves no `.factory/` record; only a runner-log warning carries it.
  evidence: low. The canon record catalog has no `wake.*` kind and the MVP has no wake ledger (AD-12). A retried wake is visible as the next tick's `clocks.rewake-inboxes` call and the next doorbell line.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`
  summary: `last_client_activity` counts every tmux client's key press, so a programmatic control client would also hold the `send-keys` gate for 5 minutes.
  evidence: low. `tmux.md` names `#{client_control_mode}` in the format but the User's iTerm2 view itself attaches with `-CC`; filtering by mode would ignore the typing the gate protects. Sprint change proposal §4.4 records the rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-14-pause-resume-hold-and-stop.md`
  summary: The pause gate `CF410` has no reader: the claim path that must refuse a new Story while paused is Story 4.2's `can_claim`.
  evidence: accepted. Story 1.14 writes and clears `paused` in `control.json` and answers `CF410` from `ErrorCode.PAUSED`, but no use case claims a Story yet (`epics.md` Story 4.2 owns claims). Story 4.2 reads `ControlState.paused` from the same `JsonSnapshotRepository` in `can_claim`; its test must pin pause → `CF410`, resume → allowed.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-14-pause-resume-hold-and-stop.md`
  summary: Wake step 4 (stop the session at a safe point and resume it with the doorbell as its first prompt) is still not built.
  evidence: medium. `epics.md` Story 1.12 says "resume moves to Story 1.14", and `05-claude-code-integration/wake.md` gives the 10-minute assumption to this Story, but Story 1.14's own acceptance criteria do not ask for it and the runner's stop sequence is a different state machine (it ends sessions for good, while a wake resume keeps them). `wake_agent_handler.py` still stops after the gated `send-keys` and logs an unproven wake.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-14-pause-resume-hold-and-stop.md`
  summary: The stop's progress lives in `registry/stop.json`, a runner-only file AD-1 does not name.
  evidence: medium for the design canon. `control.json` cannot hold it (06-data-modeling `control.schema.json` has `additionalProperties: false`), `.factory/` snapshots are the committed record class, and AD-1 says only "Sends `StopSessionCommand` to every session in shutdown order". A `bmad-correct-course` pass should either name the file in AD-1 and `01-project-structure/shared-domain.md`, or move the record into `control.json` with a schema change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-14-pause-resume-hold-and-stop.md`
  summary: `control.status` answers `state: running` while a stop is in progress, because the design enumerates only `running`, `paused` and `stopped`.
  evidence: low. `celestia stop` polls that state and waits for `stopped`, so the CLI is correct; the summary line says "Stopping." while `state` says running. Story 1.16 owns the status wording and can add a `stopping` value to `control.status.schema.json` and the presenter.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: The meter pass keeps per-session cost baselines in `registry/meter.json`, a runner-only file AD-13 does not name.
  evidence: medium. `budget.json` has a closed schema (`additionalProperties: false`) and `.factory/` holds the committed records, so the baselines have no design vessel; a restart that forgot them would lose today's spend. Precedent: Story 1.14's `registry/stop.json`. A `bmad-correct-course` pass should name the file in AD-13 and `01-project-structure/shared-domain.md`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: `budget.json` `updated_at` moves only when a meter pass changes something, so it is not a freshness stamp.
  evidence: medium. `06-data-modeling/budget.jsonc` calls the runner the writer of every pass; a faithful write per 5 s tick adds about 17,000 snapshot versions a day under `.factory/archive/budget/`. Nothing reads `updated_at` as freshness (the guards read the meter files). A `bmad-correct-course` pass should state the write rule or give `budget.json` a rollover policy.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: The 5-minute meter rule governs the plan windows only; every reading of today still counts toward the spend guard.
  evidence: low. AD-13 and `status-line.md` say readings older than 5 minutes "are ignored for the guards". Ignoring a dead session's last reading for the spend would raise the budget the claims see, which is unsafe; staleness matters for `rate_limits`, which a reset makes meaningless. AD-13 should say "for the plan windows".
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: `budget.json` `guard` cannot say whether the budget or the plan limit stopped the claims.
  evidence: low. The enum has one `claims-stopped` value and the numbers beside it are the "why"; the pure rule answers `CF408` or `CF409` exactly. A field would need `budget.schema.json` to change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: A rate-limit pause with no known `resets_at` ends only when a fresh reading shows both plan windows below 90 %, or when the User resumes.
  evidence: low. The hook's `resets_at` is a `[ASSUMPTION]` (DQ-3) and a plan that never reported `rate_limits` has no window either, so no rule in the design names the end of that wait; inventing a duration is worse than waiting for the User.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-15-cost-meter-and-budget-guard.md`
  summary: The claim guard `CF408`/`CF409` has no caller until Story 4.2 builds the claim path.
  evidence: accepted. `shared/domain/rules/budget_guard.py` answers the refusing code in the design's order (`CF410`, `CF408`, `CF409`) from `budget.json` and `control.json`, and `budget.json` records the guard, but no use case claims a Story yet (`epics.md` Story 4.2 owns `can_claim`). Story 4.2 must call `claim_refusal(budget, paused)` and map its string to `ErrorCode`; its tests should pin 90 % → `CF408`, a window at 90 % → `CF409`, 100 % → `CF408`, and paused before both.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-16-status-in-plain-words.md`
  summary: `control.status` answers `guard` and `health_problems`, which the design's closed output schema does not name.
  evidence: medium for the design canon. `03-ingress-api/_api.json` `control.status.output` lists `state`, `summary`, `agents`, `budget_used`, `open_escalations` with `additionalProperties: false`, and Story 1.16's AC needs the budget guard and the open health problems as data for `--json`. The summary carries both in words. A `bmad-correct-course` pass should add the two properties, and `held` and `working` to `agents[].status`, or state that plain words are the only status surface.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-16-status-in-plain-words.md`
  summary: The status summary groups working and idle Agents as counts and names only a blocked Agent.
  evidence: low. "Each Agent's state" reads per Agent, but five shared Agents with the `enterprise` Term Set need 127 characters for one per-Agent line, and Lab members add two more, so three short lines hold every fact only as counts. `--json` carries one `agents` entry per Agent with its own status and hold flag.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-16-status-in-plain-words.md`
  summary: `control.json` `pause_reason` is not shown by `celestia status`, although `06-data-modeling/control.jsonc` calls it "plain words for status".
  evidence: low. The reasons that exist today are the default "User asked" (no information for the User) and the rate-limit reason, whose fact the budget guard already states as "Guard on: rate limited."; a full sentence would grow line one past the short-line reading.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: A repeated runtime mismatch opens health problem `runtime`, not the `guard.alert` record Story 1.17's acceptance criterion names.
  evidence: medium for the design canon. `02-factory-records/P_ALERT.schema.json` closes `rule` to `protected-path`, `holdout-read`, `gh-write` and `not-factory-session`, and requires an `agent_id` (`^(po|architect|…)$`) and a `session_id` (UUID); a runner-side deploy alert has neither. A `bmad-correct-course` pass should add a `runtime-mismatch` rule and make the two ids optional for it, or add a `runner.alert` kind.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: `registry/sessions.json` entries hold the whole launch `Profile`, and `06-data-modeling/registry-sessions.schema.json` does not name it.
  evidence: medium for the design canon. AD-1 says a session's Profile never changes while it runs, and the launch Profile is the only record of what it started with; the schema closes the entry shape with `additionalProperties: false`. The same `bmad-correct-course` pass should add `profile` to the entry, or name another vessel for the launch Profile.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: `registry/stop.json` now holds two sequences: the factory stop and the per-session restarts, told apart by `mode`, `end_reason` and `relaunch`.
  evidence: medium. Story 1.14 already asked for the file to be named; AD-1 still describes only the factory stop, and a restart record is `stopping: true`, so `control.status` reads `stopping` while a session restarts. One `bmad-correct-course` pass can settle both: name the file and its two modes, and decide whether the status word is `restarting`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: The runner deploys a new runtime but keeps running the code it started with; nothing restarts the runner process itself.
  evidence: low, and the same item Story 1.6 recorded. AD-9 puts the runner in the locked deploy, and a process cannot replace its own code; sessions, the CLI, the hooks and the shims move at once, so the next `launchctl` start runs the new runner. The fix is a `control.status` field naming the runner's own SHA, and `celestia start` refusing or restarting on a mismatch.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: Deployed runtime folders are never removed, so `~/.celestia/<repo>/runtime/` grows by one tree per runtime change.
  evidence: low. A session still running an old SHA needs its tree for its shims and for a `celestia` call already in flight; a removal rule has to wait for the last session on that SHA. The runtime is about 1 MB; the cleanup belongs with Story 1.18, which also prunes `~/.celestia/tools/claude/<version>/`.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-18-claude-code-pin-and-smoke-test.md`
  summary: A `FileChanged` `asyncRewake` wake delivers the bell text as a task notification, not as a user turn.
  evidence: medium for the design canon. Measured 2026-11-01 on 2.1.308: the session goes `idle` → `busy`, and the transcript records `<task-notification> … Stop hook blocking error from command "FileChanged": [factory-wake …]`, never a `user` message. `wake.md` says "exit `2`, stderr = the doorbell line"; the wake is right and the turn shape is not, so an Agent that reads only user turns sees no prompt. The smoke test records `bell_as_user_turn: false`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-18-claude-code-pin-and-smoke-test.md`
  summary: `StopFailure.error` is `unknown` for an API rejection, so Story 1.15's `rate_limit` match rests on a value no run has produced.
  evidence: medium. Measured 2026-11-01 on 2.1.308: an interactive turn the stub endpoint rejected with 400 fired `StopFailure` with `error: "unknown"`, `last_assistant_message` and `prompt_id`; a `-p` turn fires no `StopFailure` at all. `HandleRateLimitUseCase` matches the exact string `rate_limit`. A real plan limit is the only source of that value, and no run can arrange it.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-18-claude-code-pin-and-smoke-test.md`
  summary: Installed Claude Code versions are never pruned, so `~/.celestia/tools/claude/` grows by about 270 MB per upgrade.
  evidence: low. Story 1.17's deferred item named this Story for the cleanup. A version folder may still be the one a session runs, and a running session reads its executable from disk, so a removal rule waits for the last session on that version, the same wait a runtime GC needs. The Story's acceptance criteria do not ask for it, and a wrong removal breaks a live Agent.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-1-each-role-sees-only-its-own-commands.md`
  summary: `celestia <command>` for a command no module serves yet answers `CF999` through the CLI, because the runner replies JSON-RPC `-32601` and the CLI maps a protocol fault to `CF999`.
  evidence: medium. Story 2.1 forwards all 31 Agent commands of `_api.json`, but only `agent.inbox` and `agent.final-save` have a handler until Stories 2.2-2.13. `celestia records tail --record diary` from a bound session printed `{"status": "failed", "code": "CF999", "message": "The runner refused the call (-32601): Method not found: agent.records.tail"}`. Each Epic 2 Story closes one command; a build-era refusal that names the Story would read better, and `03-ingress-api/agent-commands.md` has no code for it.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-1-each-role-sees-only-its-own-commands.md`
  summary: `control.hold` accepts a display name, but its `_api.json` schema requires `common:agentId`, which a display name cannot match.
  evidence: low. Nothing validates `control.*` input, so the mismatch is invisible today; a later Story that validates every method would refuse the User's `celestia hold Neuvillette`. `03-ingress-api/user-control.md` and the `factory` skill both promise the display name. The design owns the fix.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-3-read-factory-records.md`
  summary: `<agent-dir>` follows D25, so a Lab Agent's files are read under `.factory/labs/<lab-id>/agents/<agent-id>/`, but every writer built before Story 2.3 still writes `.factory/agents/<agent-id>/`.
  evidence: medium. `launch_session_handler.py:177`, `refresh_session_status_usecase.py:190` and `advance_stop_usecase.py:147` append to `f"agents/{agent_id}/sessions.jsonl"`, and `shared/domain/rules/inbox.py:12` returns `f"agents/{agent_id}/inbox.jsonl"`; `designs/README.md` D25 puts a Lab Agent's folder inside its Lab. No Lab Agent exists before Epic 4, so a Lab Agent's own `records tail --record sessions` or `inbox` reads an empty file until those writers move to `agent_dir`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-3-read-factory-records.md`
  summary: `celestia records show --path` answers one file whole and is not capped by the 25,000-token rule; a Wiki page or snapshot can be larger than a record.
  evidence: low. `03-ingress-api/rpc/agent.records.show.md` has no page field, and Story 2.4 requires the full Handover Note. Records are safe because `text` is at most 20,000 characters in every schema; a `.md` page has no bound.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-3-read-factory-records.md`
  summary: A records page is a name plus `n` or `limit`, with no offset or cursor, so a page the 25,000-token cap cuts cannot be continued; the Agent can only narrow the search or ask for a smaller page.
  evidence: low. `designs/03-ingress-api/_api.json` `agent.records.tail` carries `record`, `agent_id`, `channel`, `story_id` and `n`; `agent.records.search` adds `query` and `limit`. Nothing carries a position. The answer names the cut in `message`, which is the only recovery the contract allows.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-7-final-save-before-every-shutdown.md`
  summary: A pause asks for no final save: its notice still says "finish your current step, then wait", because a pause stops no process and the design's pause notice names no save.
  evidence: medium. PRD FR-36 names pause among the four ends, while `designs/01-project-structure/modules.md` line 43 gives `PauseFactoryUseCase` a plain `notice` item and `pause_factory_usecase.py:20` holds the design wording. `shared/domain/rules/shutdown_notice.py` leaves pause out on purpose. A `bmad-correct-course` pass must say which document wins before a pause asks for a save; the fix is one entry in `CAUSES` and one test.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-7-final-save-before-every-shutdown.md`
  summary: The Epic restart, the Story end and the daily run have a notice text but no sender, because `StopSessionCommand` and `EpicRestartCommand` are not built.
  evidence: medium. `epics.md` Stories 3.x, 4.x and 7.3 own those ends; `shared/domain/rules/shutdown_notice.py` holds their lines and its table test proves them, so the path that starts a step sends the same line and Story 2.7's "no second notice" rule holds when it lands.
