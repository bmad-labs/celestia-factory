# Hooks

Claude Code runs a Factory hook script on 9 events. Each script is `~/.celestia/<repo>/bin/celestia-hook <event>`
(the `guarding` module in the hook app). It reads one JSON object on stdin, may call the runner socket, and answers
with an exit code, stdout JSON or stderr. Contract per exchange: [`hook-io.schema.json`](hook-io.schema.json), examples
[`hook-io.examples.json`](hook-io.examples.json). Registered by the Role's `--settings` file
([`settings/dev.settings.json`](settings/dev.settings.json)).

## Rules for every hook

| Rule | Detail |
| --- | --- |
| Answer form | Exit `0` with JSON on stdout for a decision (PreToolUse deny, SessionStart, CwdChanged); exit `2` with stderr only for the doorbell. Never both: Claude Code ignores JSON on exit 2 |
| Time | 5 s (10 s for SessionStart). The runner call inside a hook has a 1 s connect and 2 s answer limit |
| Fail closed | A deny hook that crashes or times out denies (AD-9). Report-only hooks never block on a failure |
| Runner down | Deny hooks decide from local data (the rules in `shared/domain/rules/`, the role in env, the paths in config); reports go to `spool/hooks.jsonl` (D13) |
| Runner busy | A hook that got no answer in 2 s goes on by itself. The runner still records its report. A late `hook.turn-check` is refused (`CF207`), because its answer reaches nobody |
| No writes | A hook never writes `.factory/` (D9); the runner writes the records it reports |
| Identity | The hook sends `session_id` and its own pid; the runner finds the registered `claude` ancestor (AD-2) |

A `hook.alert` carries `rule`, `agent_id`, `session_id`, `tool`, `target` and the `request_id` the hook minted for
that deny. The spool line is one JSON object `{"method": "hook.alert", "params": {…}}`; a replay writes the same
`request_id`, so a report that arrives twice is one `guard.alert` (`CF104`), and a report the runner could not record
goes back into the spool for the next drain. While `gate/state/` does not exist, the record is refused (`CF601`): it
would create `gate/state/.factory/`, and a non-empty `gate/` stops the first `git clone` of
`PrepareStateUseCase`. The runner replays the spool only when `gate/state/` exists.

## Events

| Event | Matcher | Reads from input | Does | Answers | Runner method |
| --- | --- | --- | --- | --- | --- |
| `SessionStart` | — (all sources) | `session_id`, `source`, `cwd`; env `FACTORY_SETTINGS_MARKER`, `CLAUDE_CODE_MESSAGING_SOCKET`, `CLAUDE_CODE_MESSAGING_TOKEN` | Registers the session, its messaging socket and the socket's token; on `compact`, the report lets the runner send the restore message ([`compaction.md`](compaction.md)) | `watchPaths: [<bell>]`, or `continue: false` with `CF207` | `hook.session-start` |
| `CwdChanged` | — | `cwd` | Registers the bell again: `CwdChanged` replaces the watch list (R66) | `watchPaths: [<bell>]` | none |
| `PreToolUse` | one regex over Bash, Read, Edit, Write, MultiEdit, NotebookEdit, Grep, Glob, AskUserQuestion | `tool_name`, `tool_input.file_path`, `.path`, `.pattern`, `.command` | Denies a Protected write (`protected_path`, `CF202`), a holdout read (`holdout_path`, `CF203`), a `gh` write (`gh_write_command`, `CF204`), a command the guard cannot parse (`CF209`), a write outside the session's worktree, unless it is the session's own Claude Code scratchpad (`CF210`), any use of the login file `registry/login.json` (`CF211`, any Role), a stop by name with `pkill` or `killall` (`kill_by_name`, `CF212`, any Role), a recursive search of the whole Mac, the whole home folder, `~/Library`, photos or other apps' data (`whole_disk_search`, `CF213`, any Role; a scan that also reaches the holdouts answers `CF203` first), or any `AskUserQuestion` call (`CF208`): no User watches a pane; reports each deny but `CF208`, `CF209`, `CF212` and `CF213` | nothing (no decision), or `permissionDecision: deny` with the code and message | `hook.alert` |
| `PermissionRequest` | — | `tool_name`, `tool_input`, `permission_mode`, `permission_suggestions` (probe 1, 2026-12-08, 2.1.308) | Every Role. Answers a permission prompt in place of the User, from the same guard as `PreToolUse` (`protected_path`, AD-23): `allow` when the Role's AD-23 row allows the write (the Operations Director's `.claude/**` Proposal row among them), `deny` with the guard's code and message otherwise. Claude Code still prompts for a protected path in `acceptEdits` whatever the `allow` rules say, so without this hook a prompt reaches the pane and the session waits on a User who never comes (J6, N3); reports each deny | `hookSpecificOutput.decision`: `{"behavior":"allow"}`, or `{"behavior":"deny","message":"CF2NN …"}`; never no answer | `hook.alert` (deny only) |
| `PostToolUse` | `*` (every tool) | `tool_name`; for `SendMessage`: `tool_input.to`, `tool_input.message`; the session's `meter/<session_id>.state.json` | `SendMessage`: reports the delivered message so the runner records it in `dm-<a>-<b>` (AD-3). Any tool: when `checkpoint_due` is true, adds the "checkpoint due" note (D23) | nothing, or `additionalContext` with the note | `hook.message-sent` |
| `Stop` | — | `session_id`, `stop_hook_active`, `last_assistant_message`, `background_tasks` | Every Role. Dev Agent sessions: asks the runner to read the Lab run result (AD-6). Every session: the turn-end contract (AD-26) — the runner checks that the session has an outcome since its last `Stop` (a successful `celestia` write call, a `SendMessage`, or `turn.ended` from `celestia turn done`, each marked in the session's registry entry); the hook timeout is 10 s because it may call the runner twice, and that `last_assistant_message` asks the User nothing without an Escalation opened in the turn; a non-empty `background_tasks` passes | nothing, or `{"decision":"block","reason":…}` naming the open obligations, the Role's outcome commands and `celestia turn done`; after 8 blocks in one turn, counted by the runner, nothing, and the runner writes `turn.ended` `next: unsettled` (RD-15) | `hook.stop` (Dev), then `hook.turn-check` |
| `PreCompact` | — | `trigger` | Reports the compaction: `manual` confirms an active compaction, `auto` counts as unplanned (D23) | nothing | `hook.pre-compact` |
| `StopFailure` | — | `error` (`authentication_failed`, `server_error`), `last_assistant_message` (probe 4, 2026-12-08, 2.1.308) | Reports the failure; `rate_limit` pauses the Factory until the reset (AD-13). `authentication_failed`: the runner reads `claude auth status --json`; when `loggedIn` is false it pauses waking and dispatch as the rate-limit pause does, writes one `claude-login` health problem, opens one Escalation to the User "Run `celestia login`" with the default "the Factory stays paused" (keyed by the outage start), and `celestia status` names it in its first line. The pause ends when `auth status` says `loggedIn: true` | nothing | `hook.stop-failure` |
| `FileChanged` | — (`asyncRewake`, 30 s) | `file_path`, `event` (probe 3, 2026-12-08, 2.1.308) | Reads the last line of the bell file | exit `2`, stderr = the doorbell line ([`wake.md`](wake.md)) | none |

`protected_path` denies `.claude/settings*.json` to every Role, whatever its AD-23 row says: a live session runs an
edited `--settings` file at once (AD-9). `.factory-runtime/**` stays inside the Operations Director's Proposal row,
as AD-23 writes it: the deployed runtime a session runs lives in `~/.celestia/<repo>/runtime/<sha>/`, not in the
worktree. The rest of that row keeps `.claude/**`, `_bmad/custom/**` and `.github/workflows/**`.

Until Story 1.12 brought the doorbell, the `SessionStart` answer of a Role hook was nothing at all; it now carries
`watchPaths: [<bell>]`.

`MultiEdit` and `NotebookEdit` are covered because they write files. Holdout reads through `Bash` are matched on the
`command` text, never the `description` (AD-10); `git show` and `git log -p` of holdout history stay an accepted MVP
risk. A `Bash` exclude pathspec (`:!`, `:(exclude)`) is not a holdout read: it denies nothing, writes no
`guard.alert` and sets no `holdout_read` (AD-10, Story 9.1).

## The project guard (`settings/project.settings.json`)

A `claude` started in a Factory worktree **without** the Factory `--settings` (for example a hand-run
`claude --resume`) would run with no Factory hooks. So the product repo's own `.claude/settings.json` (Protected)
carries one `SessionStart` hook, `~/.celestia/bin/celestia-guard session-start`:

| Case | Answer |
| --- | --- |
| `cwd` is not under `~/.celestia/*/work/` (the User's own sessions in the checkout) | allow, no output |
| `cwd` is under a Factory worktree and `FACTORY_SETTINGS_MARKER` is set | allow (the Role hook does the full check) |
| `cwd` is under a Factory worktree and the marker is missing | `continue: false`, `CF207` |
| the guard binary is missing (Factory not installed on this Mac) | allow |
