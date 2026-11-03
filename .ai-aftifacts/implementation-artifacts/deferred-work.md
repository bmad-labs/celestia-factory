# Deferred work register

Each story spec also lists what it accepted in its `deferred:` frontmatter when the build could not
resolve it without a design change; those entries are part of this register and are read the same way.
A Story that fixes an item removes it here and from the spec it came from. The Epic 3 specs carry no
`deferred:` frontmatter: `spec-3-1`, `spec-3-2`, `spec-3-3` and `spec-3-4` name their items in their
`## Implementation Notes`.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-6-runner-control-socket-and-celestia-cli.md`
  summary: A process whose parent exits is reparented to launchd (pid 1), so an Agent that runs `celestia` in a detached grandchild (`sh -c 'celestia stop &'`) binds as the User and may call `control.*`.
  evidence: high for AD-2 ("an Agent cannot fake its own process tree"). The parent chain is the only binding input; a fix needs another signal (process group or session id, tty, the post-MVP sandbox) and a spine decision.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-11-keep-sessions-alive-through-crashes-and-closed-tabs.md`
  summary: The crash retry budget lives in runner memory, so a restart gives every Agent a fresh retry.
  evidence: accepted (AD-1). A restart adopts or resumes cleanly; a budget on disk would need a new record kind. Sprint change proposal §4.3 records the rule.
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
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`
  summary: Wake step 4 (stop the session at a safe point and resume it with the doorbell as its first prompt) is still not built.
  evidence: medium. `epics.md` Story 1.12 says "resume moves to Story 1.14", and `05-claude-code-integration/wake.md` gives the 10-minute assumption to this Story, but Story 1.14's own acceptance criteria do not ask for it and the runner's stop sequence is a different state machine (it ends sessions for good, while a wake resume keeps them). `wake_agent_handler.py` still stops after the gated `send-keys` and logs an unproven wake.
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
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-16-status-in-plain-words.md`
  summary: The status summary groups working and idle Agents as counts and names only a blocked Agent.
  evidence: low. "Each Agent's state" reads per Agent, but five shared Agents with the `enterprise` Term Set need 127 characters for one per-Agent line, and Lab members add two more, so three short lines hold every fact only as counts. `--json` carries one `agents` entry per Agent with its own status and hold flag.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: A repeated runtime mismatch opens health problem `runtime`, not the `guard.alert` record Story 1.17's acceptance criterion names.
  evidence: medium for the design canon. `02-factory-records/P_ALERT.schema.json` closes `rule` to `protected-path`, `holdout-read`, `gh-write` and `not-factory-session`, and requires an `agent_id` (`^(po|architect|…)$`) and a `session_id` (UUID); a runner-side deploy alert has neither. A `bmad-correct-course` pass should add a `runtime-mismatch` rule and make the two ids optional for it, or add a `runner.alert` kind.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-17-locked-runtime-deploy-and-profile-restart-limits.md`
  summary: `registry/stop.json` now holds two sequences: the factory stop and the per-session restarts, told apart by `mode`, `end_reason` and `relaunch`.
  evidence: medium. Story 1.14 already asked for the file to be named; AD-1 still describes only the factory stop, and a restart record is `stopping: true`, so `control.status` reads `stopping` while a session restarts. One `bmad-correct-course` pass can settle both: name the file and its two modes, and decide whether the status word is `restarting`.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-18-claude-code-pin-and-smoke-test.md`
  summary: A `FileChanged` `asyncRewake` wake delivers the bell text as a task notification, not as a user turn.
  evidence: medium for the design canon. Measured 2026-11-01 on 2.1.308: the session goes `idle` → `busy`, and the transcript records `<task-notification> … Stop hook blocking error from command "FileChanged": [factory-wake …]`, never a `user` message. `wake.md` says "exit `2`, stderr = the doorbell line"; the wake is right and the turn shape is not, so an Agent that reads only user turns sees no prompt. The smoke test records `bell_as_user_turn: false`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-18-claude-code-pin-and-smoke-test.md`
  summary: `StopFailure.error` is `unknown` for an API rejection, so Story 1.15's `rate_limit` match rests on a value no run has produced.
  evidence: medium. Measured 2026-11-01 on 2.1.308: an interactive turn the stub endpoint rejected with 400 fired `StopFailure` with `error: "unknown"`, `last_assistant_message` and `prompt_id`; a `-p` turn fires no `StopFailure` at all. `HandleRateLimitUseCase` matches the exact string `rate_limit`. A real plan limit is the only source of that value, and no run can arrange it.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-3-read-factory-records.md`
  summary: A records page is a name plus `n` or `limit`, with no offset or cursor, so a page the 25,000-token cap cuts cannot be continued; the Agent can only narrow the search or ask for a smaller page.
  evidence: low. `designs/03-ingress-api/_api.json` `agent.records.tail` carries `record`, `agent_id`, `channel`, `story_id` and `n`; `agent.records.search` adds `query` and `limit`. Nothing carries a position. The answer names the cut in `message`, which is the only recovery the contract allows.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-7-final-save-before-every-shutdown.md`
  summary: A pause asks for no final save: its notice still says "finish your current step, then wait", because a pause stops no process and the design's pause notice names no save.
  evidence: medium. PRD FR-36 names pause among the four ends, while `designs/01-project-structure/modules.md` line 43 gives `PauseFactoryUseCase` a plain `notice` item and `pause_factory_usecase.py:20` holds the design wording. `shared/domain/rules/shutdown_notice.py` leaves pause out on purpose. A `bmad-correct-course` pass must say which document wins before a pause asks for a save; the fix is one entry in `CAUSES` and one test.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-2-7-final-save-before-every-shutdown.md`
  summary: The Epic restart and the daily run have a notice text but no sender, because `EpicRestartCommand` and the daily run's stop are not built.
  evidence: medium. The Story end now sends its own line (`StopSessionUseCase._notify` reads `notice_for(end_reason)`); `epics.md` Stories 3.x and 7.3 own the other two ends, and `shared/domain/rules/shutdown_notice.py` holds their lines with a table test, so the path that starts a step sends the same line and Story 2.7's "no second notice" rule holds when it lands.

- source_spec: `tests/uat/run/2026-11-03-01/summary.md`
  summary: `claude agents --json` appeared to list only the User's own session, not the five Factory sessions, while the tick still wrote their statuses.
  evidence: answered 2026-11-02 on `factory-lab` (`tests/uat/run/2026-11-02-07/evidence/c7-agents.txt`). The list is scoped to one `CLAUDE_CONFIG_DIR`: a real 2.1.308 session started on the Factory folder appeared with that folder and not with the User's, while it ran (`[]`); `ClaudeCliProcessApi.agents` (`claude_cli_process_api.py:57-63`) sets that folder itself. The 2026-11-03 line was measured by hand outside the Factory with the User's `~/.claude`, and the Factory `claude/projects/` holds the five Role folders, so the sessions did run on the Factory config. No code change. What stays: the tick writes statuses from the tmux windows when the list is empty, and the list holds only sessions that wrote `sessions/<pid>.json`, so a status source that reads it is worth its own Story.


- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-4-setup-stories-first-when-the-repo-is-not-ready.md`
  summary: The two Gold readiness checks answer no, so no repo grades `gold` yet.
  evidence: medium. `GradeReadinessUseCase` answers the six Bronze and Silver checks from the `staging` tree and the config; `ci-green` needs the CI results of a SHA and `holdouts-on-staging` needs the App Validator's `holdout.result` records on that SHA, and neither writer exists (Epic 4's App Validator and the AD-16 grading path own them). A repo that is truly Gold is recorded as `silver` with `failed_checks: [ci-green, holdouts-on-staging]`, which is what the record can prove today.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-4-setup-stories-first-when-the-repo-is-not-ready.md`
  summary: A readiness grade that drops after a merge does not wake the DM.
  evidence: low. `01-project-structure/modules.md` gives `GradeReadinessUseCase` "on a drop `WakeAgentCommand` to the DM", but only the `start` trigger is wired; `previous` exists only on a merge, so a start grade can never drop. The merge grading path in `delivery` (AD-16, Epic 5's `ExecuteRequestUseCase`) owns the comparison and the wake.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-4-setup-stories-first-when-the-repo-is-not-ready.md`
  summary: The `main` → `staging` sync does not write a merged setup Story's status-only `done` commit, although AD-6 and AD-7 say it does.
  evidence: medium. The merge and `done` path is Story 5.x; `sync_staging_handler.py:34` has no `done_diff_only` caller yet. Until it lands, a merged setup Story stays `in-review`, and the `factory-po` skill says so.
- source_spec: `tests/uat/run/2026-11-02-06/summary.md`
  summary: A `celestia stop` with five idle sessions takes about 192 s; a User who kills it at three minutes sees "still stopping" and live sessions, and the CLI prints nothing while it waits.
  evidence: reproduced 2026-11-02 on `factory-lab` (`tests/uat/run/2026-11-02-07/evidence/c8-elapsed.txt`, `runner.log`). Five live sessions, a real runner, a launchd label: `celestia stop` returned after 192 s; the log reads `stopping 5 session(s)` at 0 s, five `no final save within 180 s before stop` at 180 s, five `pid … ends` at 191 s, `every session ended` at 192 s, and `registry/sessions.json` ends empty. Accepted by Story 3.8 on 2026-11-02: the 192 s is the designed window (`FINAL_SAVE_TIMEOUT` 180 s + `SHUTDOWN_GRACE` 10 s + a tick; the CLI's `STOP_WAIT` is 205 s), measured on the VM, not a hang, so the stop keeps this timing. Residual risk: the wait is silent, so the User cannot tell slow from stuck; a progress line in the CLI or a shorter first-save window is a later UX decision.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-6-the-plan-on-the-github-progress-board.md`
  summary: One board sync costs four writes per Story (issue, item add, two field edits) plus two field creates, about 85 s for this repo's 21-Story plan, runs on the same executor as the RPC server, and repeats in full on every loop while it keeps failing.
  evidence: medium. `SyncBoardHandler._sync_story` calls `find_issue`, `open_issue`, `board_add_item` and `board_set` twice per Story, and `GitHubGhApi` paces every write one second apart (`GITHUB_WRITE_INTERVAL`). Approved decision 10 moved the send from the Plan merge to `publishing`'s `loop`, so the DM's answer no longer waits for it, but the loop entry runs on the runner's one worker thread — the same executor the RPC server uses — so a long sync still holds every `celestia` call, the 5 s tick and `commit_state`, and a call that arrives during it can answer `CF601` (30 s, `timings.py:64`). A refused sync leaves `synced_at` where it was, so the next loop repeats the whole cost with no backoff. A cap (skip while `board:sync` is open, or a retry interval) and a value cache (which needs fields `board.schema.json` closes to `items[]`) are both design choices, not patches. A plan merge is rare, so the cost is accepted for the MVP.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-6-the-plan-on-the-github-progress-board.md`
  summary: `last_plan_merge` reads and parses the whole `requests.jsonl`, and every archive rollover, on each 60 s loop, so the cost grows with history.
  evidence: low. `SyncBoardUseCase.execute` calls `self._records.records(REQUESTS_LOG)` every loop, and `JsonlRecordRepository.records` reads the live log and its archived versions whole. It is a small file today (one line per privileged request) and grows with every merge, grade and refusal for the life of the repo. A tail read, or a size and mtime cursor kept beside the cache, would bound it; neither exists today.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-6-the-plan-on-the-github-progress-board.md`
  summary: `request.done` carries no `work_unit` or `story_id`, so a Story merge cannot be told from a Plan merge, and every Epic 5 Story merge will trigger a full board sync.
  evidence: medium. `ExecuteRequestUseCase._done` writes `request_ref`, `action`, `outcome` and `outside_key`; a Plan merge and a Story merge both write `action: merge`. `last_plan_merge` therefore counts any merge, which is right while only Plan PRs merge; once Epic 5 merges Story PRs, each one costs an 85 s board sync for a board that has not changed, because the plan index does not move on a Story merge. Closing it needs either a field on the record (a `decision.recorded`-style design change to `request.done`) or a plan-merge marker the board rule can read.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-6-the-plan-on-the-github-progress-board.md`
  summary: `find_issue` reads the newest 50 Factory issues, so a lost board cache on this repo's 73-Story blueprint loses about 23 Stories and opens a second issue for them.
  evidence: medium. `GitHubGhApi.find_issue` runs `gh issue list --app <slug> --state all --limit 50`, and the blueprint's plan holds 73 Stories, so an issue opened for a Story outside the newest 50 is not found when `board.json` is lost. The lookup is the normal path's fallback only, because `board.json` spares it, but a lost or foreign cache makes it the only path. `--limit 50` is `github.md`'s own number on the Open issue row, so closing this needs a design decision (a body-key search, or a paged read), not a code patch here.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-7-blueprint-change-prs.md`
  summary: The branch rule reads the worktree root by walking up from the path, but containment still uses the hook's `cwd`, so a session whose cwd is a subdirectory is refused on paths it should be allowed to write.
  evidence: medium. `worktree_branch._root` finds `.git` for the branch, while `check_tool_use_usecase` passes `request.worktree` (the `cwd`, `check_tool_use_request.py:45`) to `may_write`, so `_relative` refuses a target outside that cwd. The answer fails closed, so nothing leaks; a legitimate write from a nested cwd is refused `CF202`. Closing it means resolving the root once for both consumers, and the root must be bounded at the session's registered worktree, not at the nearest `.git`: an Agent can create a nested `.git` file (not Protected), which would then select the branch. That needs the registry's worktree path, so it is a session-registry decision, not a patch here.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-7-blueprint-change-prs.md`
  summary: The PO's ordinary row still grants the Blueprint globs on `plan/*` and `story/*` branches; only the merge-time `plan_pr_only` check stops a Blueprint change reaching `staging` through a Plan PR.
  evidence: medium. `WRITABLE[Role.PO]` holds `PO_SCOPE` (`intent/**`, `prds/**`) on every branch, and AD-23 gives the Plan row the Ticket Tree only. The hook answers allow for a PO write to `prds/**` on `plan//x`; `plan_pr_only` then refuses the merge with `CF412` because the path is not a Plan glob, so the Blueprint never changes behind the User. Tightening the hook would mirror AD-9 `:306` (a Protected path outside the row is Bronze), which is not built; the same design pass owns both.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-7-blueprint-change-prs.md`
  summary: `designs/01-project-structure/modules.md:165` says the `main` → `staging` sync lists the Stories hit by Blueprint drift, while `epics.md:1779` gives that listing to Story 6.6 and Story 3.7 must not invent it.
  evidence: medium. The sync handler now wakes the PO with the old and new SHA and builds no drift list. One `bmad-correct-course` clause closes it: state that the drift list belongs to Story 6.6 and this sync only names the two SHAs.

- source_spec: `.ai-aftifacts/implementation-artifacts/epic-4-context.md`
  summary: Closed, Gap G15 — `touches` may be empty. The design now requires at least one glob, so this register holds no open item for it; the `touches_overlap` rule and its claim caller are Story 4.2's.
  evidence: closed before Epic 4: `factory-plan.schema.json:85-91` has `"minItems": 1`, and `shared-domain.md:50` says a docs-only Story names the document it writes, never an empty list.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A run-state move records no cost: `RecordRunCostCommand` (`modules.md:283`) has no class, handler or record kind.
  evidence: low. `metering` holds use cases only, and Epic 7 reads cost per Story (`epics.md:1795`). The move writes its record and nothing else; the closing Story adds the cost record.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: `to: reviewing` answers `CF611` until Epic 5, because its `CF304` guard is unbuilt.
  evidence: medium. `agent.run.set.md:51`; the CI half is Story 5.1 and the App Validator half Story 4.7 (`error-codes.md:39`). The canon move is checked first, then the build refuses.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A claim's `sha` is the gate's `origin/staging` at claim time, not the commit the worktree starts from.
  evidence: medium. `run.state-changed.md:31` and Gap G22; the worktree is Story 4.3's (`epics.md:1275`), which must branch from the recorded `sha`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: `agent.run.set`'s published error table lists the `CF413` checks last, not in the criterion's order.
  evidence: low, and a design finding. `03-ingress-api/rpc/agent.run.set.md:44-58` contradicts `epics.md:1256`; the code follows the criterion. A `bmad-correct-course` clause must reorder that table.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: `agent.run.set`'s published error table lacks the codes a real fault answers: `CF610` (the plan is invalid) and `CF604` (the gate clone has no `origin/staging`).
  evidence: medium for the design canon. `03-ingress-api/rpc/agent.run.set.md:44-58` lists neither, and `shared/files/repositories/yaml_plan_repository.py:69-107` answers `CF610` while `set_run_state_usecase.py:_staging_sha` answers `CF604`. The code fails closed, so no plan is read when it cannot be parsed. Blocker: the design package; a `bmad-correct-course` clause must add both rows.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A claim reads the plan from `gate/merge`, which only the board-sync and the `main`→`staging` timers refresh, so a fresh gate with no `merge/` worktree answers `CF411` until the first sync.
  evidence: medium, and a design choice. `SyncBoardHandler` resets `gate/merge` on its own loop and the claim only reads it; a refresh before the plan read would add a fetch and a worktree reset to every claim. Blocker: the timer path; that refresh is the owner's decision, not this Story's.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: Nothing creates the Status options on a new Project board, so `celestia board status` answers `CF101` until the User's board holds the run-state columns.
  evidence: medium, and a design change. `board.json`'s `status_options` is a lookup (`06-data-modeling/board.jsonc:7`), and `SyncBoardHandler` creates the Epic and Order fields only. Blocker: the board sync (Story 3.6 follow-up) or the DM skill; one of them must create the options or say who does.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A snapshot file that exists but holds no JSON object (`budget.json` with `null`, `[]`, a number, or a body that is not JSON) is refused as `CF408`; the design names no code for an unreadable snapshot.
  evidence: low, and a design finding. `01-project-structure/error-codes.md` has no code for a corrupt snapshot, and refusing the claim is the only safe answer (`Budget.from_document` answers None for any other shape, and `JsonSnapshotRepository.read` raises for a body that is not an object). Blocker: the design package; a `bmad-correct-course` clause must name the code this path answers.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: `agent.board.status` can answer `CF410` while a restart or a stop runs, and its published error table has no `CF410`.
  evidence: low, and a design finding. `03-ingress-api/rpc/agent.board.status.md:44-54` lists `CF207`, `CF101`, `CF104`, `CF201`, `CF411`, `CF601`, `CF301`, `CF611`. A pause still lets the write run, but a stop or a restart refuses it (`_check_running`). Blocker: the design package; the same `bmad-correct-course` clause that fixes `agent.run.set`'s order must add the row.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A `touches` entry is read as a glob whose bare literal path is a folder, and the design states no glob dialect: a regex such as `src/.*` matches only dotfiles, and a file-shaped entry also covers a subtree.
  evidence: low, and a design change. Globs are read with `fnmatch`, where `*` never crosses `/`, so `src/.*` names `src/.env` and not `src/auth/x.py`. A literal path covers its subtree, so `src/**/test_*.py` and `src/auth/login.py` overlap through `src/auth/login.py/test_a.py`. Both readings are the rule's documented dialect, and `06-data-modeling/factory-plan.schema.json` states none, so a plan author cannot know them. Blocker: the design package; a schema or `designs/README.md` clause must say which dialect a plan author writes. No code fix: the rule answers the dialect it documents, and a false "overlap" only keeps two Stories apart.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-2-claim-the-next-ready-story.md`
  summary: A `control.json` that exists but cannot be read has no code of its own, so the claim and `agent.request` both refuse it as `CF410` (paused).
  evidence: low, and a design finding. `01-project-structure/error-codes.md` gives `CF410` the meaning "the Factory is paused", and a corrupt control file is a different fault that must not let work start. `ControlState.from_document` fails closed for both paths; the report-only paths log and count the Factory as running. Blocker: the design package; a `bmad-correct-course` clause must name the code a corrupt control file answers.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: `ReconcileRunsUseCase` re-dispatches a `claimed` Story but does not replay `request.submitted` records that have no outcome.
  evidence: low. `modules.md:155` gives the replay to the same use case; the lost requests are the merge and Plan PR paths (`ExecuteRequestUseCase`), which are Epic 5's `merge` work. Blocker: Epic 5 Story 5.7/5.8, which own the merge path's outside-action keys.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: A session whose `cwd` is a subdirectory is still refused `CF202` on paths it may write.
  evidence: medium. `check_tool_use_request.py:45` passes the hook's `cwd` to `may_write`; closing it needs the launched worktree in the session's own data (a `cwd` on `registry/sessions.json` or a `FACTORY_WORKTREE` env var), because bounding the root at the nearest `.git` would let an Agent create a nested `.git` and pick its own branch (`deferred-work.md:104`). Blocker: a design change to `06-data-modeling/registry-sessions.schema.json` or `05-claude-code-integration/README.md`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: `worktrees.json` is written when a Story worktree is created; its `head`, `dirty`, park and remove updates are not.
  evidence: low. AD-8 asks the runner to update it on every create, park, remove and loop (`ARCHITECTURE-SPINE.md:284`). Park is Story 4.9 and the reader that needs `dirty` is `agent.worktree.list` for shared Agents (Story 4.10). Blocker: Story 4.9 and Story 4.10.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: A Story worktree is never removed: `lab-<n>/story-<id>/` stays after the Story merges.
  evidence: low. Removal belongs to the merge and park paths (`worktree_remove` has no caller yet, `shared-domain.md:118`). Blocker: Epic 5's merge path and Story 4.9's park.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: A dispatch that keeps failing leaves a `claimed` Story with no Dev Agent session and no health problem: the refusal is only a runner-log line.
  evidence: medium. The claim record stands and `ReconcileRunsUseCase` retries every loop, but nothing counts the retries, so a `settings/dev.json` or work-clone fault stays invisible. Blocker: Story 4.11, whose `health.digest` owns the stuck-Lab and stale-claim signals (`epics.md:1454`).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: The trash move keeps a leftover's commits on a local `trash/<time>-story-<id>` branch, but AD-7's branch list does not name `trash/*`.
  evidence: low, and a design finding. `epics.md:1276` says "a leftover worktree from a crash with another branch moves to `work/.trash/<time>/`, never deleted", and `04-egress-api/git.md:43` repeats it; AD-7 (`ARCHITECTURE-SPINE.md:252`) names every branch: "Branches: `main`, `staging`, `factory/state`, `story/<id>-<slug>`, `setup/<slug>`, `plan/<slug>`, `retro/<slug>`, `blueprint/<slug>`, `proposal/<slug>`, `wiki/<date>`." A `trash/*` branch is not in that list. It stays local and is never pushed, so no ruleset sees it. Blocker: a design change to AD-7's branch list and `04-egress-api/git.md:43`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds-with-bmad-build-auto.md`
  summary: A Lab can still write a Ticket Tree file through `Bash`, because the hook only inspects write tools.
  evidence: medium. AD-9 gives that half to the Lab sandbox profile (`ARCHITECTURE-SPINE.md:301`, "Post-MVP, the Lab sandbox profile also denies them, which covers `Bash`"), and AD-15's profiles are [POST-MVP]. Blocker: AD-15 sandbox profiles.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds-with-bmad-build-auto.md`
  summary: A Ticket Tree deny reports `guard.alert` with `rule: protected-path`, although AD-9 calls those files not Protected.
  evidence: low. `P_ALERT.schema.json:12-20` closes `rule` to five values and no Ticket Tree value exists; adding one is a Protected schema change (`02-factory-records/`). The epic context already gives this deny `CF202` (`epic-4-context.md:393`). Blocker: a design change to `P_ALERT.schema.json` and `AD-9`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds-with-bmad-build-auto.md`
  summary: `designs/05-claude-code-integration/hooks.md:33` still says `protected_path` denies a Protected write only, while after this Story it also denies a Ticket Tree write that AD-9 calls not Protected.
  evidence: low. `hooks.md:33` reads "Denies a Protected write (`protected_path`, `CF202`)", and AD-9 `:301` keeps Ticket Tree files out of `PROTECTED` while denying Lab writes to them. One clause closes it, and the planning artifacts are read-only during build. Blocker: `bmad-correct-course` on `hooks.md:33`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: `01-project-structure/modules.md:155` says `ReconcileRunsUseCase` re-dispatches a `claimed` Story only, while the pass keeps `building` and gates it on a build result.
  evidence: low, and a design finding. `test_reconcile_runs_usecase.py:179-201` pins both `building` rows; Story 4.3 added them because the Dev boot moves the run there and a killed Dev has no `Stop` hook. The canon gives every move after a result to the DM (`designs/README.md:165-167`), so the gate, not the narrowing, is the rule. Blocker: the design package; a `bmad-correct-course` clause must make the row read `claimed`, or `building` with no `run.build-result`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: `05-claude-code-integration/hooks.md:35` gives the `Stop` event to a Dev Agent session only, while every `--settings` template registers it and six Roles answer nothing.
  evidence: low, and a design finding. `shared/domain/rules/render_settings.py` `HOOK_PINS` is what proves a template keeps a hook, so the pin sits in all seven; the hook reads `FACTORY_ROLE` and calls nothing for the other six, so a shared Agent's turn end costs one local process. Blocker: the design package; a `bmad-correct-course` clause must add the registration rule to the event table.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: `epics.md:1285-1286` says a `claimed` Story with no live Dev Agent session is re-dispatched, and the code also re-dispatches a `building` one that has no result for its HEAD.
  evidence: low, and a planning finding. The criterion was written before Story 4.3's boot move existed, and the state's next move after a result is the DM's. Blocker: the planning artifacts are read-only during build; a `bmad-correct-course` pass must add `building` and its result gate to the criterion.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A run that ends with no commit writes a `run.build-result` whose `head` is git's null id, so the record names no commit.
  evidence: accepted (fix round 2). `P_BUILD_RESULT` needs a full SHA and a run can end with no commit, so the record keeps its shape and its `reason` names the missing fact. Schema-legal, one per Story, and idempotent on retry, so no reader trips on it today. Consumer: Epic 5's merge gate is the first reader that must handle a null `head`, because it grades and merges by commit.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A Dev Agent `Stop` that lands mid-build writes a `blocked` result, and the Dev session stays alive with no second turn to give it, so only a DM re-dispatch recovers the Story.
  evidence: blocker-level. AD-6 reads the result at every `Stop` and counts a missing flip as `blocked` (`ARCHITECTURE-SPINE.md:236-238`), so a turn that ends before the build does writes that record and rings the DM. One record per HEAD means the next turn end of that session writes nothing and sends no stop, and the reconcile skips the run because a result exists for its HEAD. Blocker: Story 4.8's replan and rescue path (`epics.md:1380-1400`), which owns the DM's send-back after a `blocked` result. Until it lands, the Story waits for the DM and the loop spends no second Dev session.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A second spec file or a Ticket Tree path a Story branch already pushed to an open PR is recorded `blocked`, but the PR stays open: nothing closes it.
  evidence: blocker-level. The result read sees the commit `HEAD` names and refuses both cases, so the DM gets a reason it can act on (`build_result.py`), yet the remote branch and its pull request carry the offending path until the merge gate. Blocker: `shared/domain/apis/github_api.py` has no close-PR path, so the Factory cannot withdraw one; the DM's rejection of that PR is Epic 5's review.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: The saved `intent gap` patch is named by the model, so only `.patch` files move to `runs/<story-id>/`; a patch saved under another suffix stays in the worktree and would enter the Story PR.
  evidence: low. `.claude/skills/bmad-build-auto/step-04-review.md:71` tells the run to "save the attempted change as a patch file" without naming it, and the only files-only rule available is the suffix. Blocker: a `bmad-custom/bmad-build-auto.toml` fact that pins the patch path.
