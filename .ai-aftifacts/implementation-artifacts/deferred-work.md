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
