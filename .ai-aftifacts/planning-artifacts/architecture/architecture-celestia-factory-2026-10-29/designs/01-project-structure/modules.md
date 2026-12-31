# Modules

Business modules under `celestia/modules/`, shaped as the team guide says (D18). Rules for every module:

- **One controller per module** (guide §7.6). It holds every entry of the module, whatever the transport: JSON-RPC
  method (Agent commands, control, hooks), timer, status line.
- A use case is called only by its module's controller or by a command handler, never by another use case.
- A command is owned by the module that **handles** it; the sender imports only the command class (guide §3.3).
  - Shared logic (guide Pattern 2): the handler holds the logic itself.
  - Cross-module call (guide Pattern 3): the handler delegates to its module's use case and returns that use case's
    Presenter.
- Return types (guide §1.5): a use case that changes state returns a `…Response`; a read, or a use case behind a
  command, returns a `…Presenter`. Never a raw entity.
- Every business module except `guarding` runs in the runner app, so cross-module calls are in-process commands.
  The hook app reaches the runner through the `RunnerApi` interface, whose implementation sends a JSON-RPC method
  ([`../03-ingress-api/runner-socket.md`](../03-ingress-api/runner-socket.md)) to a runner module's controller. The
  `celestia` CLI holds no use case: it forwards each command to its `agent.*` method (D20).
- The runner's JSON-RPC transport resolves the caller from the socket peer's process tree (AD-2) and hands each
  controller a `Caller` (fixed id, Role, session id), or the User for `control.*`.
- Each record kind has one writing module (canon Record catalog).
- "After commit" means after the record is appended under its lock. Each such step ends with "If lost:" and what
  re-runs it when the process dies first.

Domain, repository and API interfaces: [`shared-domain.md`](shared-domain.md).

---

## `control` — runner app

Start, stop and steer the whole Factory for the User.

| Item | Value |
| --- | --- |
| Controller | `ControlController`: JSON-RPC `control.start`, `control.status`, `control.pause`, `control.resume`, `control.stop`, `control.hold` |
| Writes | `control.json`, `hold.draft-cleared` |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `StartFactoryUseCase` | `control.start` | Validates the Blueprint parts (`blueprint_parts`; `CF101`, `CF604`, one warning), config (`CF604`, `CF608`), the Claude Code pin (`CF605`) and the smoke test on a new version (`CF606`); runs `SyncStagingCommand` (`CF609`); prepares the work clone, its `staging/` and Role worktrees (a clean Role worktree resets to `origin/staging`; a dirty one, or one holding a commit `origin/staging` lacks, stays and opens the health problem `worktree-stale:<role>`, removed by the start that resets it); sends `LaunchSessionCommand` for the five shared Agents; holds `caffeinate` | `FactoryStatusResponse` |
| `GetStatusUseCase` | `control.status` | Reads registry, `control.json`, `budget.json`, the stop record and open Escalations into a plain-words summary; one `ended` line per Agent the current or last stop terminated prints before the terminal sentence | `FactoryStatusPresenter` |
| `PauseFactoryUseCase`, `ResumeFactoryUseCase` | `control.pause`, `control.resume` | Sets `paused`; after commit sends `WakeAgentCommand` with a `notice` item to every Agent. If lost: `RewakeInboxesUseCase` (clocks) wakes owners of unacked items | `FactoryStatusResponse` |
| `StopFactoryUseCase` | `control.stop` | Sends `StopSessionCommand` to every session in shutdown order (AD-1) | `FactoryStatusResponse` |
| `SetHoldUseCase` | `control.hold` | Sets or clears one Agent's `hold` flag (AD-12); with `--clear-draft` it clears the prompt line of an `idle` Agent and writes one `hold.draft-cleared` (RD-2) | `FactoryStatusResponse` |

### Commands sent (owned elsewhere)

| Command | Owner | When |
| --- | --- | --- |
| `RequireLoginCommand` | `auth` | start, before the staging sync |
| `LaunchSessionCommand`, `StopSessionCommand`, `WakeAgentCommand` | `sessions` | start, stop, pause, resume |
| `SyncStagingCommand` | `delivery` | start |
| `SeedContactsCommand` | `talk` | start, before `LaunchSessionCommand` |

## `auth` — runner app, CLI

Tell the User whether Claude Code is logged in, and run the one login of the Factory config folder (FR-39,
AD-25). The User's shell is the only caller: an Agent gets `CF201`.

| Item | Value |
| --- | --- |
| Controller | `AuthController`: JSON-RPC `control.auth`, `control.login`; CLI entries `auth.status`, `login.clipboard` |
| Writes | `registry/login.json` (runner only, mode `0600`); no Factory record |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `LoginCoordinator` | `control.auth`, `control.login`, `RequireLoginHandler`, every launch; timer `tick` (`auth.expire-login`) | Reads `claude auth status --json`; keeps at most one supervised `claude auth login` child with a PTY and the Factory config folder; parses the first `https://claude.com/cai/oauth/authorize` line; writes `registry/login.json`; feeds the pasted code to the child; verifies with `auth status` and clears the state on success; stops the child and clears the state at `login_timeout_min` or on `cancel`; the tick timer calls `expire()`, which stops a past-deadline child and clears an unusable or orphaned state. Only `start` (the User's call) names the URL; a launch refusal names no URL and starts no child. No URL, code or token reaches a log or a record | `LoginPresenter` (`state`, `url?`) |
| `ReadAuthStatusUseCase` | `auth.status` (CLI, no runner) | Reads `claude auth status --json` through `ClaudeAuthApi.status`; reads no `registry/login.json`; starts no child; returns no `url` | `LoginPresenter` (`state`, `url?`) |
| `WaitForLoginCodeUseCase` | `login.clipboard` (CLI) | Calls `control.login start` through `RunnerApi` (idempotent: a second start returns the same URL, or `verified`); reads the baseline with `ClipboardApi.read` (`""` empty or text is a valid baseline; `None` is unreadable); while the baseline is `None`, retries every 1 s and checks `control.login status` every 5th retry, and opens the URL only after a readable baseline; polls `ClipboardApi.read` every 1 s and `control.login status` every 5 s; sends a new code-shaped value once with `control.login code`; stops on `verified`, on state `none` (expired or cancelled: the runner's `login_timeout_min` is the only bound), or on `CF612` for the code. Prints `Sign in at <url>` before waiting when `open_browser` is false or opening the URL fails (the authorize URL is not the clipboard value or the code, and it never reaches a log or a record), and otherwise prints only `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `Claude Code is logged in.`, `The code was rejected; run \`celestia login --clipboard\` again.` or `The login ended.`; stdout, stderr, exit message and logs never hold the clipboard value or the code, so the starter (the User or the User's assistant session in the background) learns the outcome, plus the authorize URL when the URL was not opened. Exit status follows `celestia login`. A Factory Agent caller is refused `CF201` by the runner | `LoginPresenter` (`state`, `url?`) |

### Commands handled

| Command | Sender | Does |
| --- | --- | --- |
| `RequireLoginCommand` | `control` (start) | Delegates to `LoginCoordinator.require_login`: from `start` (the User's call) it refuses `CF612` with the pending URL, or starts one login and names its URL; a launch refusal names no URL and starts no child |

## `sessions` — runner app

Every Claude Code session's life: launch, resume, wake, stop, restart (AD-1, AD-12).

| Item | Value |
| --- | --- |
| Controller | `SessionsController`: JSON-RPC `hook.session-start`, `agent.final-save`; timers `tick`, `loop` (`sessions.epic-restart`) |
| Writes | `session.started`, `session.ended`, `turn.ended`, `inbox.item` (runner notices); registry |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `RegisterSessionStartUseCase` | `hook.session-start` | Binds the `claude` pid from the socket's process tree and checks the settings marker; saves the messaging socket path; on source `compact`, moves the session's compaction to the restore step (D23). A `clear` report rebinds its Agent's session id | `SessionStartPresenter` (`{decision: "allow"}`, or `CF207`), because a use case does not depend on another module's model (D18) |
| `ConfirmFinalSaveUseCase` | `agent.final-save` (`celestia final-save`) | Marks the shutdown step done, so the stop goes on before its timeout; a Dev session's final save with no stop in progress writes `session.ended` with `story-end`, so the reconcile pass may re-dispatch that Story, and with a stop in progress the stop's reason is kept; on an `epic-restart` step with no `handover.written` of scope `epic` since its notice (`epic_handover_written`), logs the missed Epic Handover Note and never refuses the save | `NotifyResponse` |
| `CheckTurnOutcomeUseCase` | `hook.turn-check` | The turn-end contract (AD-26): blocks a turn with no outcome or with a question to the User and no Escalation, naming the session's open obligations; after the eighth block in a turn writes `turn.ended` `next: unsettled` (RD-15) | `TurnCheckResponse` |
| `EndTurnUseCase` | `agent.turn.done` (`celestia turn done`) | Writes `turn.ended` `next: none` with the Agent's reason, so the Stop contract lets the turn end (RD-14) | `RecordResponse` |
| `RefreshSessionStatusUseCase` | timer `tick` | Reads `claude agents --json`; marks `waiting` sessions `blocked`; resumes a closed window (`window-closed`) or a crashed one (`crash`) | `TickResponse` |
| `RecoverAfterSleepUseCase` | timer `tick`, on a sleep gap | Writes `runner.sleep`; checks each `claude` pid and status; resumes sessions that died or hang (AD-12) | `TickResponse` |
| `RestartOnSignalUseCase` | timer `tick` | At a safe point, restarts a session past its compaction, RSS or age limit (`signal-restart`); relaunches each ended step of a `restart` record, with no `--resume` when the step's `relaunch.fresh` is true (Epic restart). Before a shared Role's relaunch it fetches the work clone and moves the Role's worktree to `origin/staging`, when that worktree is on no branch, has no change and holds no commit `staging` lacks; a git failure never stops the relaunch. Also restarts a session in `blocked-session` or `deaf-session` for `blocked_session_restart_min`, inside AD-1's restart limits and the `hold` flag; at the limit, one Escalation names the cause (D31) | `TickResponse` |
| `CompactSessionUseCase` | timer `tick` | Active compaction (D23): when a session passes `active_compact_at`, or its idle limit with at least `active_compact_idle_min_tokens` tokens and new activity since its last compaction (D27), and is `idle`, rings the checkpoint doorbell; when the checkpoint record arrives and the session is idle again, types `/compact <focus note>` through gated `send-keys`; after the `SessionStart` report with source `compact` (also after an unplanned one), sends the restore message: read the checkpoint and the recent Diary, then continue; saves `quiet_baseline_cost_usd` when the session first goes idle after a restore (D27); writes the session's `meter/<session_id>.state.json` (`checkpoint_due`) for the hooks. If lost: the next tick sees the same trigger and the same step | `TickResponse` |
| `EpicRestartUseCase` | `EpicRestartHandler`; timer `loop` (`sessions.epic-restart`, retries each pending ask) | FR-35, AD-1. Waits while the unit still runs a Story (`unit_still_running`), a Story is in `validating` or `reviewing` (`review_in_flight`), a Role is not idle, the plan does not read, or another stop owns `registry/stop.json`; a waiting ask is saved to `registry/epic-restart.json`. Else sends one `notice` per Role (Delivery Manager, Review Lead) keyed `runner:notice:epic-restart:<unit>:<last story>:<role>` (`epic_restart_key`), whose text names `celestia handover write --scope epic` before the final save; then writes one `restart`-mode record with a `NOTICE` step per Role, `end_reason: epic-restart` and `relaunch.fresh: true`. The tick's stop order ends each session (AD-1) and `RestartOnSignalUseCase` relaunches it. Drops the ask when every Role shows a landed restart (`epic_session_ended`); after 20 tries (`ATTEMPT_CAP`) opens the health problem `epic-restart:<unit>` and drops the ask. If lost: the `loop` entry retries the ask | — |

### Commands owned (handled here)

| Command | Sent by | Handler pattern | Payload |
| --- | --- | --- | --- |
| `LaunchSessionCommand` | `control`, `delivery`, this module's restarts | Logic in handler: one launch function for start and resume — AD-17 flags, `factory-exec` lock, pre-trust, display name (a launch that brings none reads a Lab member's own name from `lab.created`), `--strict-mcp-config` with no server; registers the `claude` pid for caller binding; writes `session.started` | `{agent_id, role, cwd, resume_session_id?, first_prompt}` |
| `StopSessionCommand` | `control`, `delivery` | Logic in handler: `shutdown` notice → final save or 180 s → SIGTERM → SIGKILL after 10 s; writes `session.ended` | `{agent_id, end_reason}` |
| `WakeAgentCommand` | `control`, `clocks`, `delivery`, `metering`, `observing`, `knowledge`, `talk`, `help`, `story`, this module | Logic in handler: doorbell order inbox socket → file doorbell → gated `send-keys` → resume (AD-12). A wake that stays unproven while the session is `idle` for `deaf_wake_min` writes one `deaf-session` health problem naming the session and its last proven wake (D31). No live session: nothing to wake (dispatch starts Dev Agents) | `{agent_id, item?}` |
| `EpicRestartCommand` | `delivery` (Retro PR merged, also on a replay) | Delegates to `EpicRestartUseCase`; each new session reads its Handover Note first (FR-35) | `{work_unit}` |

## `clocks` — runner app

Every timer of the Factory (AD-12). Agents keep no timers.

| Item | Value |
| --- | --- |
| Controller | `ClocksController`: timers `loop` (60 s), `tick` (inbox re-wake part) |
| Writes | `help.moved-up` (clock moves), `escalation.default-used`, `health.digest`, `obligation.overdue`, `inbox.item` (re-rings) |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `AdvanceHelpClocksUseCase` | timer `loop` | Moves every Help Request whose 5-min step (or its wait reply) ran out, skipping sleep, and every one whose helper replied `cannot-help`; after commit `WakeAgentCommand` to the next helper. If lost: the next loop re-checks open requests | `ClockResponse` |
| `ApplyEscalationDeadlinesUseCase` | timer `loop` | Uses the safe default of each Escalation past its deadline; after commit `WakeAgentCommand` to the opener. If lost: next loop | `ClockResponse` |
| `RewakeInboxesUseCase` | timer `tick` | Sends `WakeAgentCommand` for each idle Agent with an unacked `inbox.item` older than one tick (D16) | `ClockResponse` |
| `RunHealthDigestUseCase` | timer `loop`, every 15 min | Runs the digest script; writes `health.digest`; on a problem `WakeAgentCommand` to the DM (FR-27). The checks are `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `health-problem` and `stuck-review`: a Story in `reviewing` whose `review_cycle` is at the cap and whose run has not moved for `HEALTH_STALL_WINDOW`. The Agent rows run every loop and also write `hung-session` for a `busy` Agent when neither its transcript nor a helper's has a new line for `busy_no_progress_min`, or `COMMAND_LIMIT_MIN` while a child command runs, and an unacked inbox item or that command is as old. A digest between two scheduled ones repeats only the earlier problems that still stand (`still_open`). A problem that still stands after its item is acked writes its next item at the next scheduled digest, not in the next loop. Six kinds of `health-problem` stay quiet after the ack (`may_stay_quiet`): `battery`, `blueprint:drift`, `dm-recipient`, `origin/staging`, `timer:<name>` and `worktree-stale:<role>`. Such a problem writes its next item when its detail changed, when it was gone and came back, or `HEALTH_REMINDER_INTERVAL` of awake time after the last item that named it. If lost: the next digest | `ClockResponse` |
| `SweepObligationsUseCase` | timer `loop` | Derives the open obligations from the records (`09-story-pipeline/obligations.md`); an inbox item that nobody can answer opens none; for each overdue row rings the owner again up to `rering_cap`, then raises one `obligation-overdue` problem, then opens one Escalation after `escalate_after_min` (a question about an item waits while its owner still reads the inbox), and closes it when the owner caught up before the User answered; writes `obligation.overdue` for each action (AD-26) | `ClockResponse` |

### Commands sent (owned elsewhere)

| Command | Owner | When |
| --- | --- | --- |
| `WakeAgentCommand` | `sessions` | clock moves, deadlines, digests |

## `metering` — runner app, status line app

Cost and limits (AD-13).

| Item | Value |
| --- | --- |
| Controller | `MeteringController`: status line entry; timer `tick`; JSON-RPC `hook.stop-failure` |
| Writes | meter files (status line app); `cost.reading`, `cost.summary`, `budget.json` (runner app) |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `WriteMeterReadingUseCase` | status line | Writes the status-line JSON atomically to `meter/<session_id>.json` | `StatusLinePresenter` (the visible line) |
| `SumMetersUseCase` | timer `tick` | Sums readings per Role, Story and day into `budget.json`; a higher `budget_usd_per_day` counts in the next tick, a lower one on the next day; at 100 % sends `WakeAgentCommand` with a `finish-step` notice to all | `MeterResponse` |
| `HandleRateLimitUseCase` | `hook.stop-failure` (`rate_limit`, `authentication_failed`) | `rate_limit`: pauses all Agents until the earliest `resets_at`; never a crash (AD-13). `authentication_failed`: reads `claude auth status --json`; when `loggedIn` is false, pauses waking and dispatch, writes one `claude-login` health problem and opens one Escalation "Run `celestia login`" keyed by the outage start; the pause ends when `auth status` says `loggedIn: true` (D31) | `MeterResponse` |
| `RecordRunCostUseCase` | `RecordRunCostHandler` | Writes `cost.reading` for every session working on the Story | `CostPresenter` |
| `SummarizeStoryCostUseCase` | `SummarizeStoryCostHandler` | Writes `cost.summary`: cost per Role, loops, cycles, Profiles, size, kind (AD-13) | `CostPresenter` |

### Commands owned (handled here)

| Command | Sent by | Handler pattern | Payload |
| --- | --- | --- | --- |
| `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase`; the reading's request id is `runner:cost:<request_id>`, so a replay of the move writes no second reading | `{story_id, state, request_id}` |
| `SummarizeStoryCostCommand` | `delivery` | Delegates to `SummarizeStoryCostUseCase` | `{story_id}` |

## `delivery` — runner app

Story dispatch, privileged actions and grades (AD-6, AD-16, AD-20).

| Item | Value |
| --- | --- |
| Controller | `DeliveryController`: JSON-RPC `agent.request`, `agent.board.status`, `agent.blueprint.review`, `hook.stop`; timer `loop` |
| Writes | `run.build-result`, `run.state-changed` (`building`, `grading`, `merging`, `merged`), `grade.pr`, `grade.readiness`, `blueprint.review`, `change-issues.json`, `request.done`, `request.refused`, `lab.created`, `lab.destroyed`, `inbox.item` (PO and DM notices: `main` moved, Blueprint drift, retrospective due, Release report), `worktrees.json`; `done` commits, and the `approved_by` commit of a Plan PR |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `ExecuteRequestUseCase` | `agent.request` (`celestia request <action>`), `agent.board.status` | DM only, the Operations Director for `merge-proposal` alone, and the PO for `refresh-refs` alone (`CF201`); writes `request.submitted`, answers `accepted`, then checks preconditions itself (AD-16) and runs the action below; writes `request.done` or `request.refused`; after commit `WakeAgentCommand` to the DM. If lost: `ReconcileRunsUseCase` replays `request.submitted` records with no outcome | `RequestOutcomeResponse` |
| — `grade` | inside `ExecuteRequestUseCase` | PR Grade from results keyed by SHA (`pr_grade`, `risk_flags`); writes `grade.pr` and `grading`; sets the grade label (`gold`, `silver`, `bronze`) on the PR, also on a repeated request; a grade that waits for the User (`user_approves`) sends the `silver-review` Escalation to the PR, with the `explanation` of the verdict first and the code in a closed block; a repeated request sends it when the key changed after the grade. A label that fails is logged and never blocks the grade | |
| — `merge` | inside `ExecuteRequestUseCase` | Gold or Silver at the graded SHA, with a Decision Record when that grade waits for the User (`gold_approver`, `silver_approver`), and never against a "no" of the User at that SHA; `stale-base` check (`staging_move_harmless`); `done` commit (`done_diff_only`); `factory/graded`; squash merge; writes `merging`, `merged`; removes the Story worktree. After commit: `RecordRunCostCommand` for `merging` and `merged`, `AnnounceRetroCommand` `{story_id, ending: merged}` (also on a replayed merge; its key writes nothing twice) and `SummarizeStoryCostCommand`; a refused send is logged and never fails the merge. The readiness grade belongs to the `delivery` loop (Story 5.9). If lost: `ReconcileRunsUseCase` replays from the last record; outside-action keys find done work. A Plan PR takes AD-16's Plan branch: a Decision Record at the head SHA instead of a grade (`CF401`), `plan_pr_only` (`CF412`), one `approved_by` commit, no `done` commit; after the merge it reads the Blueprint drift at the fetched `origin/staging` tip (`blueprint_drift`). A `retro/*` PR takes AD-23's Retro row: `retro_pr_only` (`CF412`), `staging_move_harmless` (`CF402`), the Review Lead's `approve` verdict at the head SHA, and no Decision Record, grade, `approved_by` commit or `done` commit; after the merge, and again on a replay of a merged PR, it sends `EpicRestartCommand` `{work_unit}`, and a refusal of it is logged, never raised. The board sync is not sent from this path: `publishing`'s loop timer runs it when the board is behind the last Plan merge, so board writes never hold the DM's answer | |
| — `sync-staging` | inside `ExecuteRequestUseCase` | Runs `SyncStagingCommand` | |
| `MergeProposalUseCase` | `ExecuteRequestUseCase` (`merge-proposal`) | Operations Director only (`CF201`); the AD-16 checks of a Proposal or Blueprint merge in their order; `factory/graded`; squash merge; records each change, with the diagram of a Blueprint change, for `ReportChangesUseCase`. A merged PR answers done, so a replay merges once | the outcome text |
| `ReviewBlueprintUseCase` | `agent.blueprint.review` (`celestia blueprint review`) | Operations Director only (`CF201`); the PR is open, changes a Blueprint file, and its head is `sha` (`CF101`); writes `blueprint.review`, then shows it in the one review comment of the PR, with before, after, why and the Mermaid diagram: it posts the comment, or edits the one of an earlier head; sets the grade label of a Blueprint Change PR. The key finds a comment that a cut call wrote | `{pr, sha, grade, url}` |
| `RefreshRefsUseCase` | `ExecuteRequestUseCase` (`refresh-refs`) | PO only (`CF201`); `story_ids` and `sha` are required; writes into `factory-plan.yaml` on `staging` the hashes that the sections of the named Stories have at `sha`, one commit, no PR (AD-19); before a write, a named section that differs at the tip of `staging` answers `CF402`; a commit that finds nothing to change answers done | the outcome text |
| `ReportChangesUseCase` | timer `loop` (`delivery.changes`) | Opens or edits the day's `Blueprint Changed` issue from `change-issues.json`; writes one `user-reply` item per new User comment on it to the Operations Director; drops a closed issue. A GitHub failure keeps the rows, and the next loop tries again | — |
| — `lab-create`, `lab-destroy` | inside `ExecuteRequestUseCase` | Checks `max_labs`, name reuse (`lab_name_free`), active or parked Stories; writes `lab.*`; launches or stops the App Validator | |
| — `board-status` | inside `ExecuteRequestUseCase` | Writes one Story's status on the Progress Board (D15) | |
| `ReadBuildResultUseCase` | `hook.stop` (Dev Agent), timer `loop` | Reads spec status (from the file with the Story's spec prefix that holds a `status:` line), `git status` and `HEAD` vs `baseline_revision`, for every `building` run and for a `claimed` run whose Dev session is live (R21); for a `claimed` run the head is the newest `branch.pushed` after the claim, and the runner writes that run's `building` move before the result; for a `kind: setup` Story it reads the spec status from the **worktree**, where the `in-review` flip stays uncommitted, and the committed spec on `main` stays `ready-for-dev` until the sync's `done` (AD-23); writes `run.build-result` (`head` and the spec path stay recorded; `pr`, the PR number it proved, when `in-review`, D31); moves evidence to `runs/<story-id>/`. While the Dev session is live it writes no result for a commit with no spec, nor for a commit whose result an earlier claim already holds: a Story sent back needs a new commit. `WakeAgentCommand` to the DM, and one to the Lab's App Validator with a `build-result` item naming the SHA to validate. If lost: the next loop reads it again | `BuildResultResponse` |
| `AnnounceSetupReadyUseCase` | timer `loop` | For a `kind: setup` Story whose every result at its PR head passed: assigns the Setup PR to `user_github_login` and posts one "validated at `<sha>`, ready for you to merge" comment, keyed `setup-ready:<story>:<sha>`. From the move that sends a validated Story back until its next `validating` move, it posts one "do not merge yet" comment keyed `setup-sent-back:<story>:<sha>` and makes the PR a draft at any head; the next validated head lifts that draft. The newest of the two comments decides whose draft it is: a draft after no comment or after a `setup-ready` comment is the User's and stays. It tells the User a fact and routes no Agent (AD-23, AD-26) | — |
| `ReconcileRunsUseCase` | timer `loop` | Re-dispatches a `claimed` Story with no live Dev Agent session; replays `request.submitted` records with no outcome | `ReconcileResponse` |
| `DispatchStoryUseCase` | `DispatchStoryHandler` | Creates or reuses the Story worktree (for a reused one it fetches the work clone, so the Dev can merge the claim's commit after a `CF402`), touches epic context, sends `LaunchSessionCommand` for `lab-<n>-dev` with a first prompt of two lines: `Load the factory-dev skill and follow its boot read order.` (`first_prompt`), then AD-6's dispatch line — the flow form on a first run, the story spec path on a later run | `DispatchPresenter` |
| `GradeReadinessUseCase` | `GradeReadinessHandler`; the `delivery` `loop` entry `readiness` on the fetched `origin/staging` tip | Grades `staging` (`readiness_grade`) after the check runs and the staging Holdout results settle, or after `READINESS_SETTLE_WINDOW`; writes `grade.readiness`; on a settled drop `WakeAgentCommand` to the DM | `GradePresenter` |
| `AnnounceRetroUseCase` | `AnnounceRetroHandler` | FR-31: when the Story is its unit's last (`last_story_of_unit`), writes one `notice` to `delivery-manager` keyed `runner:retro:<unit>:<story-id>:<ending>`, naming `bmad-retrospective <target>` and the previous unit's retrospective that `origin/staging` holds; after commit one `WakeAgentCommand`, only when the item is new. A plan that does not read writes nothing | — |
| `AnnounceReleaseUseCase` | timer `loop` (`delivery.release`) | FR-13: when every feature and fix Story of a work unit is `done` on `staging`, while a setup Story of that unit may still be open, writes one `notice` to `delivery-manager` keyed `runner:release:<unit>:<story_count>`, naming the tip's short SHA, the unit path and each open setup Story with its PR (from the Story's newest run record, omitted when none). A unit that holds only setup Stories is not ready. A repeat loop finds the key and writes no second notice, so a later setup merge writes nothing. A plan or tree that does not read writes nothing | — |

### Commands owned (handled here)

| Command | Sent by | Handler pattern | Payload |
| --- | --- | --- | --- |
| `DispatchStoryCommand` | `story` (a `claimed` move) | Delegates to `DispatchStoryUseCase` | `{story_id, lab_id}` |
| `GradeReadinessCommand` | `control` at start, after `SyncStagingCommand`; this module's `loop` entry `readiness` after a merge | Delegates to `GradeReadinessUseCase`; the handler names the SHA it graded from the merge tree's `HEAD`, and the loop entry fetches `origin` and grades each merge whose record is absent | `{trigger, blueprint?, previous?, merge_pr?}` |
| `SyncStagingCommand` | `control`, `observing`, this module | Logic in handler: merges `main` into `staging`; a conflict on Ticket Tree paths only keeps `staging`'s side for them and completes the merge (`04-egress-api/git.md`); after a clean merge sends `WakeAgentCommand` with a `notice` item to `po`, whose `summary` names the old and the new `main` SHA; on `CF609` opens the health problem `sync:main-staging` with the conflicting paths, and the next clean sync removes it. It writes the status-only `done` of each Story whose run is `merged` and whose spec does not say so, because a PR that the User merged by hand carries none. After a clean merge it also reads the plan and every referenced Blueprint section at the merged tree and runs `blueprint_drift` (Story 6.6): the health problem `blueprint:drift` lists each affected Story with its changed `<doc>#<anchor>` sections; a `done` Story gets one `notice` to the Delivery Manager keyed `runner:blueprint-drift:<story-id>:<digest>`, the content digest of its drifted sections; with drift, the PO `notice` also names the affected Stories and its id adds that digest; a failed read opens the health problem `blueprint:drift:unreadable` instead of claiming no drift | `{}` |
| `AnnounceRetroCommand` | `delivery` (merge path), `story` (a `parked` move) | Delegates to `AnnounceRetroUseCase` | `{story_id, ending}` |

### Commands sent (owned elsewhere)

| Command | Owner | When |
| --- | --- | --- |
| `LaunchSessionCommand`, `StopSessionCommand`, `WakeAgentCommand`, `EpicRestartCommand` | `sessions` | dispatch, Labs, outcomes, Retro PR merged |
| `RecordRunCostCommand`, `SummarizeStoryCostCommand` | `metering` | runner-written states, merge |
| `SyncBoardCommand` | `publishing` | the board is behind the last Plan merge |

## `publishing` — runner app

What the runner pushes on its own schedule.

| Item | Value |
| --- | --- |
| Controller | `PublishingController`: timers `loop`, `token` (55 min) |
| Writes | `factory/state` commits; `secrets/app-token`; Progress Board text; `factory_wiki_path` on `staging` |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `CommitStateUseCase` | timer `loop` | Checks each diff against the runner's own write journal and the class rules; moves refused changes to `archive/rejected/`; commits and pushes `factory/state` (AD-5) | `PublishResponse` |
| `RenewAppTokenUseCase` | timer `token`, a `401` | Mints an installation token with the key from the keychain; writes `secrets/app-token` | `PublishResponse` |
| `PrepareStateUseCase` | timer `loop`, before `CommitStateUseCase` (a no-op once `gate/state/` exists; the first loop runs one minute after start) | Clones the repo to `gate/` when absent; excludes `*.tmp`; prunes stale worktrees; checks out `factory/state` in `gate/state/` (local branch, else from `origin`, else a new parentless branch) | `PublishResponse` |
| `PublishWikiUseCase` | timer `loop`, after `PrepareStateUseCase` | Sends `PublishWikiCommand` when `registry/wiki-publish.json` holds a pending publish, or when the `.factory/wiki/` digest (`wiki_digest`) differs from the last published one and no publish merged on this local day; an unchanged Wiki writes nothing. It runs before `knowledge.daily-review` on the same loop (AD-4) | `PublishResponse` |

### Commands owned (handled here)

| Command | Sent by | Handler pattern | Payload |
| --- | --- | --- | --- |
| `PublishWikiCommand` | `publishing` (timer `loop`) | Logic in handler: when `.factory/wiki/` changed since the last publish, Wiki publish PR on `wiki/<date>`; a day's branch that exists first merges `origin/staging`, and a pending publish runs again on its open PR; path check (`wiki_publish_only`), `factory/graded`, squash merge (D17). It sets the category label `Memory Update` right after the open. If lost: the next sender; key `wiki:<date>:<sha>` finds an open PR | `{reason}` |
| `SyncBoardCommand` | `publishing` (timer `loop`) | Logic in handler and use case: nothing when `board_project_number` is `0` — no board runs, no board call is made and `board:sync` is cleared (RD-13); else only when `board.json` is absent or its `synced_at` is older than the last `request.done` of a `merge` (a board that is behind, which is how a failed sync retries); reads `factory-plan.yaml`, `epics.md`, `SPEC.md`, `stories.yaml`; one issue per Story (label `factory:story`), one board item, and the project fields `Epic` (text, `<unit id> · <unit title>`) and `Order` (number, the Story's 1-based index in `factory-plan.yaml`); takes the field id from `field-list` and creates the field when the board has none, then caches both ids in `board.json`; writes board text and structure, never status (AD-11) | `{}` |

## `observing` — runner app

Records what hooks report (D9, D13) and what the User writes on GitHub (D21).

| Item | Value |
| --- | --- |
| Controller | `ObservingController`: JSON-RPC `hook.message-sent`, `hook.alert`, `hook.pre-compact`; timer `loop` |
| Writes | `channel.message` (`dm-*` Channels), `guard.alert`, `inbox.item` (`user-*`), `github-watch.json`, the rows of `change-issues.json` for a Blueprint Change PR that the User merged; compaction counts in the registry |

### Use cases

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `RecordSentMessageUseCase` | `hook.message-sent` | Maps display names to fixed ids (`contacts.json`); appends to `dm-<id-a>-<id-b>`; then writes the receiver's `message` `inbox.item` with the message id as `ref`, idempotent by that id, and sends `WakeAgentCommand` so an idle or wedged receiver is covered | `ObserveResponse` |
| `RecordAlertUseCase` | `hook.alert` | Appends `guard.alert`; a holdout alert also sends `WakeAgentCommand` to the DM | `ObserveResponse` |
| `RecordCompactionUseCase` | `hook.pre-compact` | Counts the compaction for `RestartOnSignalUseCase` | `ObserveResponse` |
| `WatchGitHubUseCase` | timer `loop` | Polls comments on open Escalations and on open Plan PRs, reviews and comments on waiting Silver PRs and on PRs that hold an open Escalation, new issues by the User (D21), and the head of `main`; adds an open `plan/*` PR to `plan_prs` on sight and drops it when the PR merges or closes; keeps the open Blueprint Change PRs in `blueprint_prs`, and adds a row to `change-issues.json` for one that merged and has none, on the day of its merge; writes one `inbox.item` per new User message and moves the cursor; closes the record of an Escalation whose PR merged or closed, and never closes a PR; adds a missing category label to an open Factory PR (`needs_category_label`); adds the label `Manual` to an open Factory PR that only the User can merge (`needs_manual_label`); ends an approval question that a changed `gold_approver` or `silver_approver` makes needless, with one `notice` to the DM; ends the User's assignment on a Factory PR whose question has its answer (`question_waits`), but not on a `Manual` PR or a draft; when the `main` head differs from `main_sha`, after commit sends `SyncStagingCommand` and moves `main_sha` to that head in the same step, so one new head gets exactly one sync whatever its outcome (a missing `main_sha` sends the command once and stores the head); a `CF609` refusal reaches the DM as a health problem, never as a retry from this loop; after commit `WakeAgentCommand` to the owner (the DM, or the PO for a Plan PR). If lost: the next loop reads from the same cursor | `ObserveResponse` |
| `DrainSpoolUseCase` | app start, timer `loop` | Replays `spool/hooks.jsonl` through the use cases above, then truncates the replayed lines. The one use case that calls another: it replays each report through `RecordAlertUseCase` | `ObserveResponse` |

---

## `memory` — runner app

| Item | Value |
| --- | --- |
| Controller | `MemoryController`: JSON-RPC `agent.diary.add`, `agent.memory.add`, `agent.memory.list`, `agent.memory.retire`, `agent.handover.write` (`agent.final-save` is served by `sessions`) |
| Writes | `diary.*`, `memory.*`, `handover.written` (own Agent only) |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `AddDiaryEntryUseCase`, `AddMemoryUseCase`, `RetireMemoryUseCase`, `WriteHandoverUseCase` | the tool of the same name | Appends one record, stamped with the bound id | `RecordWrittenResponse` |
| `ListMemoryUseCase` | `agent.memory.list` | Reads the caller's Memory log and answers the active notes, added minus retired, newest first | `MemoryPresenter` |

## `knowledge` — runner app

| Item | Value |
| --- | --- |
| Controller | `KnowledgeController`: JSON-RPC `agent.wiki.propose`, `agent.wiki.write`, `agent.wiki.decline`; timer `loop` |
| Writes | `wiki.proposed`, `wiki.proposal-closed`; `inbox.item` (lint notices, the `daily-review` item); Wiki pages and `log.md` (Curator, Librarian); `registry/wiki-lint.json` (the lint day) |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `ProposeWikiChangeUseCase` | `agent.wiki.propose` | Writes the proposal file and `wiki.proposed`; refuses holdout refs (`CF103`) | `RecordWrittenResponse` |
| `WriteWikiPageUseCase` | `agent.wiki.write` | Factory Wiki: Librarian only; a Lab Wiki: that Lab's Agents and the DM (`CF201` otherwise): replaces a page, keeps the old one in `archive/`, appends to `log.md`, closes each named proposal as `merged` with its page (`CF101` when it is unknown or closed already) | `RecordWrittenResponse` |
| `DeclineWikiProposalUseCase` | `agent.wiki.decline` | Librarian only: writes one `wiki.proposal-closed` with `result: declined` and the reason, keyed `<agent>:wiki-close:<proposal id>`; `CF101` when the proposal is unknown or closed already | `RecordWrittenResponse` |
| `LintWikisUseCase` | timer `loop` | Once a local day: lints the Factory Wiki and every Lab Wiki — `index.md` missing, extra or duplicate entries, a relative `.md` link with no page, two pages with the same first H1 case-folded; one `notice` per finding to the Operations Director for the Factory Wiki and to the Delivery Manager for a Lab Wiki, at most 10 per wiki per run; then records the day | `WikiLintPresenter` |
| `AnnounceDailyReviewUseCase` | timer `loop` (`knowledge.daily-review`) | FR-23: once a local day, appends one `inbox.item` `item: daily-review` to the Operations Director keyed `runner:daily-review:<local day>`, `ref` the Factory Wiki folder, its summary naming `reports/<day>.md` and its `detail` listing the open shared PRs that wait to merge (`open_pr_limit`; none, or a failed GitHub read, adds no list); after commit one `WakeAgentCommand`. If lost: the next loop finds no item for the day and writes it | — |

## `talk` — runner app

| Item | Value |
| --- | --- |
| Controller | `TalkController`: JSON-RPC `agent.channel.create`, `agent.channel.add-member`, `agent.channel.post`, `agent.inbox`, `agent.contacts.set` |
| Writes | `channel.*`, `inbox.item`, `inbox.acked`, `contacts.json` (seed at `start`; DM) |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `CreateChannelUseCase`, `AddChannelMemberUseCase` | the tool | Writes the Channel header or a member line | `RecordWrittenResponse` |
| `PostToChannelUseCase` | `agent.channel.post` | Members only (`CF205`); writes the message and one `inbox.item` per receiver; after commit `WakeAgentCommand` per receiver. If lost: `RewakeInboxesUseCase` | `RecordWrittenResponse` |
| `ReadInboxUseCase` | `agent.inbox` | Returns the caller's unacked items and acks them; a shutdown `notice` carries the `session_id` it was written for, and one written before the caller's latest `session.started` is hidden and acked in the same call, whose answer then holds the next item (RD-4) | `InboxPresenter` |
| `SetContactsUseCase` | `agent.contacts.set` | DM only; replaces `contacts.json` | `RecordWrittenResponse` |
| `SeedContactsUseCase` | `SeedContactsCommand` | Writes one `may_message` list per started Role from the Term Set and the Role map; adds only the Roles that are missing and writes nothing when none is missing | `RecordWrittenResponse` |

## `help` — runner app

| Item | Value |
| --- | --- |
| Controller | `HelpController`: JSON-RPC `agent.help-request.open`, `agent.help-request.reply`, `agent.help-request.move-up`, `agent.escalation.open`, `agent.decision.record` |
| Writes | `help.*` (requester, helper), `escalation.opened`, `escalation.answered`, `escalation.closed`, `decision.recorded` |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `OpenHelpUseCase` | `agent.help-request.open` | Requires `looked` (FR-15); writes `help.opened` at the caller's start step and `inbox.item` to the helpers. At step `lab` the only helper is the Lab's other Agent; the Delivery Manager is asked at its own step; after commit `WakeAgentCommand` per receiver. If lost: `RewakeInboxesUseCase` | `RecordWrittenResponse` |
| `ReplyHelpUseCase` | `agent.help-request.reply` | Answer, "working on it, N min", or "I cannot help" (`HelpRequest.reply`); `inbox.item` to the requester. `cannot-help` runs `AdvanceHelpClocksUseCase` at once, so the request moves up without a wait. If lost: the next loop moves it | `RecordWrittenResponse` |
| `MoveHelpUpUseCase` | `agent.help-request.move-up` | Requester moves early, before the helper replies (`HelpRequest.move_up`) | `RecordWrittenResponse` |
| `OpenEscalationUseCase` | `agent.escalation.open` | DM, Review Lead, Operations Director only; asks on the PR the Escalation names (`ask_once`, the PR assigned to the User), else opens the GitHub issue (FR-17 fields, code quoted inline), then writes `escalation.opened`. Refuses `CF101` a merged or closed PR, and a second open question on one PR; the runner's Silver question is never refused. If lost: retry with the same request id; the key finds the comment or the issue | `EscalationResponse` |
| `CloseEscalationUseCase` | `agent.escalation.open` with `close: true` | Opener only; writes `escalation.closed`; closes the issue. A question on a PR closes its record only, never the PR | `EscalationResponse` |
| `RecordDecisionUseCase` | `agent.decision.record` | Posts the copy on the issue or PR, then writes `decision.recorded` (the answer carries its `copy_url`), and writes `escalation.answered` for a linked Escalation. A retry finds the copy by its outside-action key | `DecisionPresenter` |

## `story` — runner app

| Item | Value |
| --- | --- |
| Controller | `StoryController`: JSON-RPC `agent.run.set`, `agent.holdout.result`, `agent.review.verdict`, `agent.worktree.list` |
| Writes | `run.state-changed` (Agent-owned states), `holdout.result`, `review.verdict` |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `SetRunStateUseCase` | `agent.run.set` | `Run.move` checks the move and the writer; `claimed` also runs `can_claim`, with the pending asks of `registry/epic-restart.json` (a file that does not read refuses `CF413` `epic-restart`); `reviewing` also needs CI green and the App Validator passed at that SHA (`CF304`, read through `GitHubApi`), and its review packet also lists the repo's own workflow jobs (`repo_check_runs`), which no gate reads; after commit `RecordRunCostCommand`, on `claimed` `DispatchStoryCommand` (a `CF602` refusal because a live session holds the Lab writes the runner's `claimed` → `parked` move naming the holder, D31), and on `parked` `AnnounceRetroCommand` `{story_id, ending: parked}` (a `FactoryError` or `OSError` from that send is logged and does not fail the park). If lost: `ReconcileRunsUseCase` (delivery) | `RecordWrittenResponse` |
| `RecordHoldoutResultUseCase` | `agent.holdout.result` | App Validator only; `{scenario_id, sha, result}` | `RecordWrittenResponse` |
| `SubmitVerdictUseCase` | `agent.review.verdict` | Review Lead only; refuses before CI and validation passed (`CF304`), an `approve` while an earlier finding is open (`CF415`), a send-back with no finding while none is open (`CF101`), and an `approve` of a Story PR with no `explanation` (`CF101`); posts one GitHub review with one inline comment per finding (a finding with no line, or a review GitHub refused with `HTTP 422`, becomes a PR comment), then writes the verdict file (D5) and one `inbox.item` of `item: verdict` whose `ref` is the verdict file, to the DM, or to the Operations Director for a `proposal/` or `blueprint/` PR. If lost: retry; the key finds the review | `VerdictResponse` |
| `ListWorktreesUseCase` | `agent.worktree.list` | Reads `worktrees.json` | `WorktreeListPresenter` |

### Commands sent (owned elsewhere)

| Command | Owner | When |
| --- | --- | --- |
| `DispatchStoryCommand` | `delivery` | a `claimed` move |
| `RecordRunCostCommand` | `metering` | every run-state move |
| `AnnounceRetroCommand` | `delivery` | a `parked` move |
| `WakeAgentCommand` | `sessions` | a move that hands work to another Agent (also sent by `talk` and `help` for new inbox items) |

## `github_writes` — runner app

| Item | Value |
| --- | --- |
| Controller | `GithubWritesController`: JSON-RPC `agent.push`, `agent.pr.open`, `agent.pr.show`, `agent.pr.close`, `agent.comment`, `agent.issue.open` |
| Writes | GitHub objects with the bound id marker; one `branch.pushed` for each successful `agent.push` (`pushes.jsonl`) |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `PushOwnBranchUseCase` | `agent.push` | Own branch only (`CF206`); on a `setup/` branch a commit that touches a Ticket Tree path is refused (`CF202`), and a branch with no `origin/main` is refused (`CF604`), with no `branch.pushed`; `HEAD:refs/heads/<branch>`; appends one `branch.pushed` keyed by the call's `request_id` | `PushResponse` |
| `OpenPrUseCase`, `PostCommentUseCase`, `OpenIssueUseCase` | the tool | Adds the `**[<display name> · <Role>]**` prefix and the hidden marker with the outside-action key; checks the key first (AD-16). `OpenPrUseCase` then sets the category label of the head branch (`label_category`); a label that fails blocks nothing. For a `story` or `setup` PR it draws the picture and the table of `explanation` above the Agent's `body`. Before it opens, `OpenPrUseCase` fetches and applies D34: a `plan/`, `blueprint/` or `proposal/` branch with a merged PR is `CF101`, except a repeat of the request that opened that PR; a second Plan PR of a work unit, and a second Blueprint Change PR of one Role and grade, are `CF101` naming the open PR (`open_pr_limit`). `PostCommentUseCase` with `question: true` uses `ask_once`: it edits the open question comment while the User has not answered, else posts a new one. An answer to a comment at PR level becomes a PR comment that links it. `resolves` (Review Lead only) writes the reply, then resolves the thread or hides the PR comment. A PR text, an issue, or a comment that is no question, may not mention the User (`mention_problem`, `CF101`) | `GitHubObjectResponse` |
| `ShowPrUseCase` | `agent.pr.show` | Reads one PR from GitHub: state, head, base, labels, title, text and the open findings, each with who wrote last. No Agent has a GitHub login, so the Review Lead gets the text to judge from here, never from the Agent who asks | `PullRequestTextPresenter` |
| `ClosePrUseCase` | `agent.pr.close` | Closes a PR without a merge. The Factory opened it and the last marker of its text names the caller; the DM also closes a `story/*` or `setup/*` PR, because a Dev session ends before its PR; else `CF303`. A merged PR, or a question that waits for the User, is `CF101`. Posts the reason with the outside-action key, then closes; a closed PR gets no write | `ClosedPullRequestPresenter` |

## `reading` — runner app

| Item | Value |
| --- | --- |
| Controller | `ReadingController`: JSON-RPC `agent.records.tail`, `agent.records.search`, `agent.records.show`, `agent.session-log` |
| Writes | nothing |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `TailRecordsUseCase`, `SearchRecordsUseCase`, `ShowRecordUseCase` | the tool | Reads one record file by canon name (`CF102` if unknown); never a holdout path. A `tail` or a `show` whose answer holds the restore checkpoint of the caller ends its restore phase (`RestoreRead`) | `RecordsPresenter` |
| `ReadSessionLogUseCase` | `agent.session-log` | Operations Director only; with `story_id`, slices each session to that Story's run-state windows (AD-5) | `TranscriptSlicePresenter` |

---

## `guarding` — hook app

One process per hook event. Contracts: [`../05-claude-code-integration/hooks.md`](../05-claude-code-integration/hooks.md).

| Item | Value |
| --- | --- |
| Controller | `GuardingController`: hook events `SessionStart`, `PreToolUse`, `PermissionRequest`, `PostToolUse`, `Stop`, `PreCompact`, `StopFailure`, `FileChanged`, `CwdChanged` |
| Writes | `spool/hooks.jsonl` only, when the runner is down (D13) |

| Use case | Called by | Does | Returns |
| --- | --- | --- | --- |
| `CheckSessionStartUseCase` | `SessionStart` | Ends a session without the Factory marker (`CF207`); reports to the runner; registers the doorbell `watchPaths` | `HookDecisionResponse` |
| `CheckToolUseUseCase` | `PreToolUse` | Denies Protected writes (`protected_path`), holdout reads (`holdout_path`), `gh` writes (`gh_write_command`), stops by name (`kill_by_name`) and searches of the whole Mac (`whole_disk_search`); fails closed; reports a deny as an alert, but not `CF208`, `CF209`, `CF212` and `CF213` | `HookDecisionResponse` |
| `AnswerPermissionRequestUseCase` | `PermissionRequest` | Answers a permission prompt from the same guard as `CheckToolUseUseCase` (`protected_path`, AD-23): `allow` when the Role's row allows the write, `deny` with the guard's code otherwise; never leaves the prompt to the pane (D31); reports each deny as an alert | `HookDecisionResponse` |
| `ReportMessageSentUseCase` | `PostToolUse` on `SendMessage` | Reports sender, receiver, text | `HookDecisionResponse` |
| `NoteCheckpointDueUseCase` | `PostToolUse` on any tool | Reads `meter/<session_id>.state.json`; when `checkpoint_due`, returns the "checkpoint due" note (D23) | `HookDecisionResponse` |
| `ReportStopUseCase` | `Stop` | Dev Agent only: asks the runner to read the build result | `HookDecisionResponse` |
| `ReportPreCompactUseCase` | `PreCompact` | Reports the compaction (`manual` = active, `auto` = unplanned, D23) | `HookDecisionResponse` |
| `ReportStopFailureUseCase` | `StopFailure` | Reports the failure kind and `resets_at` | `HookDecisionResponse` |
| `RingDoorbellUseCase` | `FileChanged` | Exit 2 with the doorbell line (AD-12 step 2) | `HookDecisionResponse` |
| `WatchDoorbellUseCase` | `CwdChanged` | Re-registers the doorbell `watchPaths` | `HookDecisionResponse` |

Every report goes through `RunnerApi` (JSON-RPC `hook.*`); when the socket is down it goes to `SpoolApi` (D13).
