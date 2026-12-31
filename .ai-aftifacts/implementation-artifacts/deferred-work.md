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
  summary: The daily run has a notice text but no sender, because the run's own session end is not built.
  evidence: medium. The Story end sends its own line (`StopSessionUseCase._notify` reads `notice_for(end_reason)`), and Story 6.4 added the Epic restart's sender. `shared/domain/rules/shutdown_notice.py` already holds the `daily-run` line with its table test, so Story 7.3's sender passes that line and Story 2.7's "no second notice" rule holds when it lands.

- source_spec: `tests/uat/run/2026-11-03-01/summary.md`
  summary: `claude agents --json` appeared to list only the User's own session, not the five Factory sessions, while the tick still wrote their statuses.
  evidence: answered 2026-11-02 on `factory-lab` (`tests/uat/run/2026-11-02-07/evidence/c7-agents.txt`). The list is scoped to one `CLAUDE_CONFIG_DIR`: a real 2.1.308 session started on the Factory folder appeared with that folder and not with the User's, while it ran (`[]`); `ClaudeCliProcessApi.agents` (`claude_cli_process_api.py:57-63`) sets that folder itself. The 2026-11-03 line was measured by hand outside the Factory with the User's `~/.claude`, and the Factory `claude/projects/` holds the five Role folders, so the sessions did run on the Factory config. No code change. What stays: the tick writes statuses from the tmux windows when the list is empty, and the list holds only sessions that wrote `sessions/<pid>.json`, so a status source that reads it is worth its own Story.


- source_spec: `.ai-aftifacts/implementation-artifacts/spec-3-4-setup-stories-first-when-the-repo-is-not-ready.md`
  summary: The `holdouts-on-staging` Gold readiness check answers no: Story 4.7 writes the `holdout.result` records, and Story 5.9 is the first reader that grades them.
  evidence: medium. `GradeReadinessUseCase` answers the six Bronze and Silver checks from the `staging` tree and the config, and `grade_readiness_usecase.py:78-85` still answers six checks, so both Gold checks fall to `answers.get(check, False)`. After Story 4.7 the records exist at `grades/staging-holdouts.jsonl`; grading them is Story 5.9 (`epic-4-context.md:602`), and `ci-green` still needs the CI results of a SHA (Epic 5). A repo that is truly Gold is recorded as `silver` with `failed_checks: [ci-green, holdouts-on-staging]`, which is what the record can prove today.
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
  summary: Closed by Story 5.7 — `ReconcileRunsUseCase` replays every `request.submitted` record that no outcome names.
  evidence: closed 2026-11-08 by the Epic 5 merge path. `_replay` (`reconcile_runs_usecase.py:117`) walks `REQUESTS_LOG`, skips a request a `request.done` or `request.refused` names and one whose action is not built, and re-runs the rest through `ExecuteRequestUseCase`. The request keeps its own id, so the second write is the first record. Tests `test_reconcile_runs_usecase.py:481`, `:499`, `:512`, `:524`, `:540`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: A session whose `cwd` is a subdirectory is still refused `CF202` on paths it may write.
  evidence: medium. `check_tool_use_request.py:45` passes the hook's `cwd` to `may_write`; closing it needs the launched worktree in the session's own data (a `cwd` on `registry/sessions.json` or a `FACTORY_WORKTREE` env var), because bounding the root at the nearest `.git` would let an Agent create a nested `.git` and pick its own branch (`deferred-work.md:104`). Blocker: a design change to `06-data-modeling/registry-sessions.schema.json` or `05-claude-code-integration/README.md`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: Closed by Story 4.10 for the `head` and `dirty` refresh — `worktrees.json` is now rewritten on every `loop`; only the remove half stays open.
  evidence: closed 2026-11-04 by `spec-4-10-shared-agents-can-see-lab-work-in-progress.md`. `RefreshWorktreesUseCase` is the first entry of the `loop` map, so `head` and `dirty` follow git, and an entry whose folder or Lab is gone drops. The remove belongs to Epic 5's merge path and is registered against Story 4.10.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: Closed by Story 5.7 — a Story worktree is removed at the merge when it holds no work and no live Dev Agent session.
  evidence: closed 2026-11-08 by `spec-5-7-gold-prs-merge-to-staging.md`. `_remove_story_worktree` (`execute_request_usecase.py:1471`) runs on the merge (`:1066`) and on the already-merged answer (`:1100`); it keeps the worktree when git reports work, when an ignored file exists, when the Dev Agent still lives, or when the registry does not read. `TC-5.7-05` proves the keep-on-dirty half.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-3-dispatch-a-fresh-dev-agent-per-story.md`
  summary: Closed by Story 4.11 — a dispatch that keeps failing now reaches the Delivery Manager as one `stale-claim`, because the digest reports a `claimed` Story that holds no live Dev Agent.
  evidence: closed 2026-11-04 by `spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`. `stale_claims` (`health_digest.py:77`) reports a `claimed` run past `HEALTH_STALL_WINDOW` with no live Dev as `stale-claim` (`:108-115`), and `RunHealthDigestUseCase` writes one `health` item and one wake for it. The claim record and the per-loop retry are unchanged; the missing part was the signal.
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
  summary: `epics.md:1285-1286` says a `claimed` Story with no live Dev Agent session is re-dispatched, and the code also re-dispatches a `building` one that has no result for its HEAD.
  evidence: low, and a planning finding. The criterion was written before Story 4.3's boot move existed, and the state's next move after a result is the DM's. Blocker: the planning artifacts are read-only during build; a `bmad-correct-course` pass must add `building` and its result gate to the criterion.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A run that ends with no commit writes a `run.build-result` whose `head` is git's null id, so the record names no commit.
  evidence: accepted (fix round 2). `P_BUILD_RESULT` needs a full SHA and a run can end with no commit, so the record keeps its shape and its `reason` names the missing fact. Schema-legal, one per Story, and idempotent on retry, so no reader trips on it today. Consumer: Epic 5's merge gate is the first reader that must handle a null `head`, because it grades and merges by commit.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A Dev Agent `Stop` that lands mid-build writes a `blocked` result, and no field tells that turn end apart from a failed build, so a harmless turn end spends one Lab loop.
  evidence: medium. AD-6 reads the result at every `Stop` and counts a missing flip as `blocked` (`ARCHITECTURE-SPINE.md:236-238`), so a turn that ends before the build does writes that record and rings the DM. One record per HEAD means the next turn end of that session writes nothing and sends no stop. Story 4.8 now ends the session at `blocked` and the DM's re-dispatch spends one `lab_loop`, so the two kinds of turn end differ in cost only. Blocker: a field in `P_BUILD_RESULT` that says the turn ended before the build finished.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: A second spec file or a Ticket Tree path a Story branch already pushed to an open PR is recorded `blocked`, but the PR stays open: nothing closes it.
  evidence: blocker-level. The result read sees the commit `HEAD` names and refuses both cases, so the DM gets a reason it can act on (`build_result.py`), yet the remote branch and its pull request carry the offending path until the merge gate. Blocker: `shared/domain/apis/github_api.py` has no close-PR path, so the Factory cannot withdraw one; the DM's rejection of that PR is Epic 5's review.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-5-read-the-build-result-and-open-the-story-pr.md`
  summary: The saved `intent gap` patch is named by the model, so only `.patch` files move to `runs/<story-id>/`; a patch saved under another suffix stays in the worktree and would enter the Story PR.
  evidence: low. `.claude/skills/bmad-build-auto/step-04-review.md:71` tells the run to "save the attempted change as a patch file" without naming it, and the only files-only rule available is the suffix. Blocker: a `bmad-custom/bmad-build-auto.toml` fact that pins the patch path.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: `holdout_read` marks a denied attempt, not a read: a `Bash` read that succeeds writes no alert, so its transcript may be resumed by a non-Validator Role.
  evidence: medium. AD-10 sets the flag from a `guard.alert` with `rule: holdout-read` (`ARCHITECTURE-SPINE.md:321`), and only a deny writes that alert (`guard.alert.md:26`). A successful `Bash` read is an accepted MVP risk (`ARCHITECTURE-SPINE.md:318`) and leaves no trace. Blocker: a holdout-text detector in a transcript, which no Story owns; the Epic 4 proposal took this conservative reading (`sprint-change-proposal-2026-11-03-epic-4-open.md:364-371`).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: The settings deny rule covers the `Read` tool only; a `Grep` or `Glob` call that names the holdout folder is refused by the hook alone.
  evidence: low. AD-10 names one rule, `Read(//<abs>/holdouts/**)`, for the `Read` tool and subagents (`ARCHITECTURE-SPINE.md:317`); `configuration.md:150` repeats it. Whether 2.1.308 applies it to `Grep` and `Glob` is unverified, so the hook is their only proven guard (`hooks.md:33`). Blocker: a measured behavior, then a design clause naming those rule forms.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: A replayed `hook.alert` marks the session and wakes the DM a second time.
  evidence: low. `DrainSpoolUseCase` replays a spooled report through `RecordAlertUseCase` (`modules.md:213`); the record is idempotent by `request_id`, but the registry write and the wake run again, and the wake proof window swallows the second ring (`wake_agent_handler.py:60-70`). Blocker: an "appended" flag on `RecordRepository.append`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: A spooled `hook.alert` records the alert and wakes the DM but never sets `holdout_read`, so an alert replayed after a runner crash leaves its session unflagged.
  evidence: medium. The spool file is writable by any process that reaches it, and a line names its own `agent_id` and `session_id`, so a replay binds no caller (AD-2). A flag from it would let a forged line flag a real peer and drop that peer's transcript; the live `hook.alert` path binds the caller and owns the flag (AD-10). A genuine alert spooled while the runner was down therefore loses its flag until that session's next denied call. Blocker: a spool line that proves its caller, which needs an authenticated writer the hook does not have.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: `configuration.md:150` and `ARCHITECTURE-SPINE.md:317` write the deny rule as `Read(//<abs>/holdouts/**)`, one absolute path, while the rendered rule must cover worktrees that do not exist yet.
  evidence: medium. A settings file is written once, at launch, and a Lab or Story worktree appears after it (`session_worktree.py:16-22`, `story_worktree.py:17-19`), so the shipped rule uses two worktree globs (`work/<role>`, `work/<lab>/<story-…>` or `work/<lab>/validator`). Blocker: a `bmad-correct-course` pass that says `<abs>` may be a worktree pattern.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-6-hide-holdout-scenarios-from-everyone-but-the-app-validator.md`
  summary: `modules.md:205` does not list the registry `holdout_read` write under `observing`.
  evidence: low. AD-10 gives the flag to the alert path (`ARCHITECTURE-SPINE.md:321`) and the write lands in `RecordAlertUseCase`, but `modules.md:205` names only the alert record and the wake. Blocker: the same `bmad-correct-course` pass as the wildcard rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: The two Gold readiness checks still answer no: `holdouts-on-staging` has no reader of the `holdout.result` records this Story writes.
  evidence: medium. `readiness_grade.py:14` lists the check and `grade_readiness_usecase.py:78-85` answers six checks only, so the two Gold ones fall to `answers.get(check, False)`. This Story makes the records exist (`grades/staging-holdouts.jsonl`); grading them is Story 5.9 (`epic-4-context.md:602`). Blocker: the grading path, which no Epic 4 Story builds.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: `holdout_read` never carries the App Validator's own reads, so nothing records that its transcript holds holdout text.
  evidence: medium. AD-10 sets the flag from a denied call (`ARCHITECTURE-SPINE.md:321`), and the guard exempts the Validator (`check_tool_use_usecase.py:51-55`), so its allowed reads write no alert; `relaunch.py:30-33` then resumes it, which is correct for the one Role that may read them. What is missing is a carrier for "this transcript holds holdout text" that does not depend on the Role. Blocker: a per-transcript flag or a design clause; AD-10 names the session flag as the only carrier.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: The app lifecycle — clean checkout, start, drive, stop, port kill, cleanup — is skill text, so only a UAT and the skill-text test can prove it.
  evidence: medium. The design's API list holds no app command (`designs/README.md:137-146`), AD-16 keeps the runner out of product code (`ARCHITECTURE-SPINE.md:424`), and `app-under-test.md:5` puts every step in the Validator's own `Bash`. Blocker: a runner-side lifecycle command, which the design does not have.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: A Validator session that dies mid-run leaves its `.app` checkout, its `.runs/<sha12>/` output and the app process behind.
  evidence: medium. Cleanup is the Validator's own last step (`app-under-test.md:16`), and nothing on `session.ended` removes a Lab worktree's folders (`stop_session_usecase.py`, AD-1). The next run recovers: the port kill frees the range and `rm -rf .app .runs` clears the folders. Blocker: an owner for a dead Lab session's leftovers, which the design gives to no Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: Ringing the App Validator from the runner, instead of relaying through the Delivery Manager, needs a new `inbox.item` value.
  evidence: medium. `ReadBuildResultUseCase._ring` writes one `build-result` item to the DM and wakes it (`read_build_result_usecase.py:234-251`); ringing `lab-<n>-validator` the same way needs a `validation` value in `P_INBOX_ITEM.schema.json`'s `item` enum (`:17-33`) and a re-render. That is a design change for `bmad-correct-course`, so this Story relays through the DM skill instead. Blocker: the record schema, not this code.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: `agent.holdout.result` declares no `CF103`, yet the RPC layer refuses a holdout path in every `agent.*` input with it, so the method's error table and its response schema are narrower than the code.
  evidence: medium. `rpc_server.py:215-229` checks `first_holdout` for every agent method, and `agent.holdout.result.schema.json`'s failure `code` enum holds six codes without `CF103`. TC-4.7-02 therefore proves `CF101` for a bad `scenario_id`, and the holdout-path refusal stays with TC-2.1-03, which runs a `channel post`. Blocker: the design package, which this Story may not change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: The app's environment, including every `app.env` secret, stays visible in `ps -E` for the life of the app process.
  evidence: medium. `set -a; . secrets/app.env` exports the names into the app's own process, and no MVP step scrubs that environment before `app_start_command` runs. AD-22's MVP accepts the exposure (`ARCHITECTURE-SPINE.md:556`) and passes the secrets only into the app under test. Blocker: a design clause that names how the app reads its secrets without the process environment.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-7-the-app-validator-checks-the-app-like-a-user.md`
  summary: `app-start-<sha12>.log` is kept at the worktree root and never scrubbed, so a failed start's log can hold a value the app echoed.
  evidence: medium. The start log sits outside `.runs/<sha12>/`, and `app-under-test.md:15` deletes the run output only, so the design names the kept log; the Help Request at step `lab` needs that path. Blocker: a design clause that says when the log is removed and how a secret it echoed is redacted.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops-replan-and-rescue.md`
  summary: The claim refusal at the Lab loop cap is `CF413`, and no design row names it as a claim check.
  evidence: medium. `can_claim` answers the claim refusals and `CF413`'s message already "names the failed check" (`error-codes.md:40`), but the canon claim row names seven checks only (`designs/README.md:163`), so the cap is a check the design does not carry. Blocker: the design package, which this Story may not edit; the clause is one line in `designs/README.md:163` and one in `error-codes.md:40`, for `bmad-correct-course`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops-replan-and-rescue.md`
  summary: Closed by Story 4.11 — a Dev Agent that ends turns forever without committing now reaches the Delivery Manager as one `stuck-lab`.
  evidence: closed 2026-11-04 by `spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`. `stuck_labs` (`health_digest.py:47`) reports a `building` run whose live Dev Agent wrote nothing for `HEALTH_STALL_WINDOW` as `stuck-lab` (`:72`), so the Lab that stopped moving gets one `health` item and one wake. The read path still writes no result for that turn end; the digest is what names it.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops-replan-and-rescue.md`
  summary: Closed by Story 4.9 — the DM parks a Story that carries an open Escalation, so a rescue no longer leaves it in `building` or `validating`.
  evidence: closed 2026-11-04 by `spec-4-9-park-a-waiting-story-and-pull-the-next.md`. The `parked` move is built (`set_run_state_usecase.py` sends `ParkStoryCommand`), the park marks the worktree and ends the Dev session, and `skills/factory-delivery-manager/SKILL.md` tells the DM to park on an open Escalation. The canon row it follows is `designs/README.md:180`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-8-lab-loops-replan-and-rescue.md`
  summary: Closed by Story 4.9's D5 — the Escalation trigger stays skill text, and a `parked → claimed` resume spends no Lab loop.
  evidence: closed 2026-11-04 at leader approval of `spec-4-9-park-a-waiting-story-and-pull-the-next.md` D5. No other Trigger cell in the canon park row is a code precondition (`designs/README.md:180`), so a gate would need a new `CF4xx` code for "no open Escalation"; the `--reason` and the cap bound a park instead. `LAB_LOOP_MOVES` keeps `parked → claimed` out (`run.py:45`), which is the canon's resume rule (`designs/README.md:175`), and Story 4.9 pins that resume. The `merging → claimed` half stays Epic 5's.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-9-park-a-waiting-story-and-pull-the-next.md`
  summary: The parked-Stories cap is a `can_claim` check, and neither the canon claim row nor `CF413`'s message list names it.
  evidence: medium. The canon claim row names plan membership, `approved_by`, `depends_on`, `touches` and another Lab (`designs/README.md:163`), and `CF413` lists the same four checks (`error-codes.md:40`). AD-20 sets the cap (`ARCHITECTURE-SPINE.md:519`) and `configuration.md:86` gives it the value 2, so the rule is designed but the claim row is not. Blocker: the design package, which this Story may not edit; one clause in `designs/README.md:163` and one in `error-codes.md:40`, for `bmad-correct-course`. It is the same gap Story 4.8's loop cap left open, and one clause closes both.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-9-park-a-waiting-story-and-pull-the-next.md`
  summary: Closed by Story 4.10 for the `head` and `dirty` refresh — the park mark keeps its last values and the next `loop` makes them true; a Story that merges from `parked` still keeps a `parked: true` entry until Epic 5 removes the worktree.
  evidence: closed 2026-11-04 by `spec-4-10-shared-agents-can-see-lab-work-in-progress.md`. `RefreshWorktreesUseCase` rewrites `head` and `dirty` on every `loop` and drops an entry whose worktree folder or Lab is gone. The `parked → merging → merged` remove stays Epic 5's and is registered against Story 4.10.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-9-park-a-waiting-story-and-pull-the-next.md`
  summary: Closed by Story 4.11 — a runner that dies between a `parked` record and its park command now reaches the Delivery Manager as one `stale-claim`, because the digest reports a `parked` Story whose Dev Agent still lives.
  evidence: closed 2026-11-04 by `spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`. `stale_claims` (`health_digest.py:77`) reports a `parked` run past `HEALTH_STALL_WINDOW` with a live Dev as `stale-claim` (`:99-107`), so the DM hears that the record and the process disagree while the Story holds one of the Lab's two parked slots. The park is still not retried, and the slot frees only when the DM resumes or parks the Story; the missing part was the signal.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-9-park-a-waiting-story-and-pull-the-next.md`
  summary: A resume reuses the parked worktree on its old head while the claim records today's staging SHA, so the Story can build on a stale base.
  evidence: medium. `DispatchStoryUseCase` keeps a worktree on `story/<id>-*` and does not reset it (`dispatch_story_usecase.py:96-105,251-277`), and `SetRunStateUseCase` records the current `origin/staging` commit at the claim (`set_run_state_usecase.py:256-257,266-274`). Nothing rebases or merges the parked branch onto that commit, so the two SHAs can differ. Blocker: a design decision on the resume base in AD-6 (`ARCHITECTURE-SPINE.md:221`) and AD-8 (`:285`); this Story may not edit the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-9-park-a-waiting-story-and-pull-the-next.md`
  summary: Closed by Story 4.10 — `agent.worktree.list` now carries `parked`, so a parked entry validates against the contract.
  evidence: closed 2026-11-04 by `spec-4-10-shared-agents-can-see-lab-work-in-progress.md`. The approved detail change added `parked` to `03-ingress-api/_api.json` and re-rendered; `03-ingress-api/rpc/agent.worktree.list.schema.json:86-88` declares it and `agent.worktree.list.md` shows the parked example.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-10-shared-agents-can-see-lab-work-in-progress.md`
  summary: Closed by Story 5.7 — `worktree_remove` has its merge-path caller, so a clean Story worktree leaves the disk at the merge and its `worktrees.json` entry drops on the next `loop`.
  evidence: closed 2026-11-08 by `spec-5-7-gold-prs-merge-to-staging.md`. `self._git.worktree_remove(worktree)` (`execute_request_usecase.py:1491`) runs from `_remove_story_worktree` at the merge (`:1066`) and on the already-merged answer (`:1100`); `RefreshWorktreesUseCase` then drops the entry whose folder is gone.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-10-shared-agents-can-see-lab-work-in-progress.md`
  summary: A Story that merges from `parked` keeps a `parked: true` entry in `worktrees.json` until its folder goes, because nothing removes it at the merge.
  evidence: medium. The canon merge path takes `parked → merging → merged` (`designs/README.md:176`), and no Epic 4 path removes a worktree, so the entry stays readable after the merge. Blocker: Epic 5's remove.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-10-shared-agents-can-see-lab-work-in-progress.md`
  summary: `agent.worktree.list` names Lab worktrees only: `work/staging` and the five `work/<role>` worktrees have no `owner` and no Lab, so no call can list them.
  evidence: medium. The RPC output requires `owner`, and the record cannot mark which entries are listable: `06-data-modeling/worktrees.schema.json:19-25` requires `kind` while `owner` and `lab_id` stay optional (`:39-44`). Listing them would also need a writer at `control.start` and at each shared session launch. Blocker: a design change to `worktrees.schema.json` that says which entries are listable, outside this Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-10-shared-agents-can-see-lab-work-in-progress.md`
  summary: `01-project-structure/modules.md` gains no writer row for `RefreshWorktreesUseCase`, so the design package does not name the `loop` writer of `worktrees.json`.
  evidence: low. AD-11 makes the runner the one writer and the code follows it, but the `delivery` use-case table lists no refresh pass, so a reader of the design package cannot see what keeps `head` and `dirty` true. Blocker: the design package; one row in the `delivery` use-case table for `bmad-correct-course`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-10-shared-agents-can-see-lab-work-in-progress.md`
  summary: `agent.worktree.list`'s published error table keeps `CF611` after the method is built, so the contract still offers an answer the code can no longer give.
  evidence: low. `03-ingress-api/rpc/agent.worktree.list.md:46` keeps the `CF611` row while `story_module.py` registers the method and answers `CF201`, `CF101` or `ok`. Blocker: the design package; drop the row from `_api.json` and re-render, outside this Story's approved change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: `dependency-changed` answers empty, so the digest names no Story whose Blueprint dependency a Blueprint Change PR changed.
  evidence: medium. AD-19 lists the affected Stories after each `main` → `staging` sync, and `epics.md:1454` names the check, but the drift list itself is Story 6.6's (`epic-4-context.md:570`, G25). `health_digest.dependency_changed` answers `()` so the check exists without guessing. Blocker: Story 6.6.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: `HEALTH_STALL_WINDOW` (30 min) has no row in `configuration.md` and no clause in the `clocks` row of `modules.md`.
  evidence: low. The design package gives the digest period 15 minutes (`configuration.md:85`) and nothing for the stall window, so the value lives in `shared/domain/constants/timings.py` with the measurement that justifies it. Blocker: the design package; one row in `configuration.md` and one clause in `modules.md:99`, for `bmad-correct-course`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: `GitHubApi.check_runs` is in code and in the egress contract, but not in the `GitHubApi` row of `shared-domain.md`.
  evidence: low. `github_api.py:80` and `04-egress-api/github.md:36` carry the method; `shared-domain.md:123` lists the interface's methods without it, so a reader of that table cannot see the read the digest makes. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: A destroyed Lab whose App Validator session never ends stays unreported, because no check names a hung or blocked session.
  evidence: medium. `health.digest.md:28` allows `blocked-session` and `hung-session`, but `epics.md:1454` names five checks and neither of them, so the digest answers what the AC names. A session that answers nothing is adopted by the restart path (AD-1) instead. Blocker: an AC that names those two checks.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: The design names no document for `registry/health.json`: `06-data-modeling/registry-health.jsonc` does not exist and `shared-domain.md:109` names the file only.
  evidence: low. `HealthProblemRepository` is implemented and read by the digest and `celestia status`, so the shape (`problems[]` of `key`, `message`, `since`, plus `updated_at`) is code-only. Blocker: the design package, for `bmad-correct-course`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: The `health.digest.md` example shows `request_id: runner:health:2026-11-02T09:15`; the code writes microseconds, so two passes in one minute do not share an idempotency key.
  evidence: low. A minute-granular key with a differing problem set is refused as `CF104` and that digest is lost, so `digest_record` writes `runner:health:<iso seconds.microseconds>`. The record kind and its fields are unchanged. Blocker: the design package, for `bmad-correct-course`; the example is illustrative, not a field rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: A read fault is reported once per digest and `registry/health.json` gets no entry for it, so `celestia status` does not show it.
  evidence: medium. The digest adds one `health-problem` naming the unreadable input, so the Delivery Manager hears of it, and a fault that clears drops out of the next digest. `HealthProblemRepository` is not written by a check (AD-11 keeps the digest a reader), so the fault never reaches `celestia status`. Blocker: an AC that names the read fault as a `registry/health.json` problem.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-4-11-the-delivery-manager-health-check-every-15-minutes.md`
  summary: The frozen Boundaries line "A check that cannot read its input reports nothing and never raises out of the digest" conflicts with the `health-problem` fault report review round 1 required.
  evidence: low. The check still answers nothing and nothing raises, but the digest now adds one `health-problem` whose subject is the unreadable input, because the timer's own problem only opens after three failed runs and a digest never fails. Recorded in the spec's Spec Change Log. Blocker: the User's sign-off on the frozen intent.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: `CheckRun` carries `name`, `status` and `conclusion` only, so the PR Grade can read the `quality-weakened` carrier by name and conclusion but not the `weakened-test` against `loosened-quality` kind.
  evidence: high. `github_objects.py:50-55` and `04-egress-api/github.md:36` name no output field. Story 5.6 must reuse `quality_contract.weakenings()` on the diff or the design must widen the read. Blocker: Story 5.6 and the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: The check-run names (`factory-quality`, `factory-quality/<check>`, `factory-quality/contract`, `quality-weakened`) are this Story's interface with Story 5.6, and no design row names them.
  evidence: medium. The sequence diagram shows `factory-quality` only (`07-sequences/02-validate-and-review.puml:68`). Blocker: `bmad-correct-course` on `04-egress-api/github.md` and `designs/README.md` (a D-number for the CI check-run contract).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: `configuration.md:69-74` lists `checks.<name>.command` and `threshold` and omits `rule`, which the schema requires, and names no read contract for a command's output.
  evidence: low. `quality.schema.json` requires `rule`, and `quality_contract.py` reads the last number on a command's output as the measured value. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: `01-project-structure/README.md:76-82` lists four apps; `quality_app.py` is a fifth.
  evidence: low. The app is the only I/O of the Quality Contract and the workflow runs it. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: The workflow posts a check run per result, so a re-run on one SHA leaves two runs of one name; `CheckRun` carries no id or start time, so a reader cannot pick the newer one.
  evidence: medium. The workflow sets a `concurrency` group per head SHA, which cancels an older run but cannot be proved here. Blocker: the same `CheckRun` widening as the first entry.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-1-quality-contract-runs-in-ci-on-every-pr.md`
  summary: `npx jscpd` writes `report/` into the checkout, so the CI workspace gains an untracked folder per run.
  evidence: low. The preset appends `jq -r '.statistics.total.percentage' report/jscpd-report.json` because the tool prints nothing with `--reporters json`. Blocker: a `--output` path that is not a CI variable; no design row names one.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: `CF304` cannot prove the App Validator passed every acceptance criterion, because no record kind holds a criterion result; the gate reads at least one holdout result and the SHA the last `validating` move itself recorded.
  evidence: high. `02-factory-records/_catalog.json` holds 33 kinds and none of them is a criterion result; the Validator skill records only Scenarios (`skills/factory-validator/SKILL.md` step 10), and `designs/README.md:168` and `epics.md:1500` both demand every criterion. A criterion that fails without a Scenario failing is invisible to the runner. Blocker: `02-factory-records/_catalog.json` must add a criterion-result kind, or an AC that folds criteria into `holdout.result`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: `CheckRun` carries `name`, `status` and `conclusion` only, so the review packet names each check's conclusion but not the `quality-weakened` carrier's per-kind lines.
  evidence: medium. `shared/domain/types/github_objects.py:50-55` and `04-egress-api/github.md:36` name no output field, so a packet cannot show `loosened-quality: <name> 80 -> 60` or `weakened-test: <path>`. The reviewer sees that a check was weakened, not which one or how. Blocker: the design package, which Story 5.6 inherits too (5.1's first `deferred:` entry).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: The review packet has no design row: `agent.run.set`'s Result table names three fields, so the packet travels as a fourth one that only this code knows.
  evidence: medium. `03-ingress-api/rpc/agent.run.set.md:36-40` lists `record_id`, `from` and `to`, and no design page names a packet shape. The RPC validates request params only (`rpc_server.py:224`), so the field works today, but the published contract does not carry it. Blocker: `bmad-correct-course` on `03-ingress-api/_api.json` and `agent.run.set.md`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: Nothing turns the `quality-weakened` carrier into a `risk_flags` entry, so a weakened PR is reviewable but not yet Silver.
  evidence: medium. `shared/domain/rules/` holds no `risk_flags` and `pr_grade`; `ExecuteRequestUseCase`'s `BUILT_ACTIONS` (`:87`) omits `grade`. This Story reads the carrier as a passing conclusion, which is what `lesson_evidence.PASSING` already answers. Blocker: Story 5.6.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: `04-egress-api/github.md:36` names `SubmitVerdictUseCase` as the only `CF304` reader of check runs, so the contract does not show that `SetRunStateUseCase` reads them too.
  evidence: low. `modules.md:283` already gives `reviewing` the `CF304` check through `GitHubApi`, so the behaviour is designed and only the egress row is short one caller. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: `configuration.md:58` says the Review Lead's model differs from the Dev Agent's but no design row says config load refuses a shared model.
  evidence: low. `configuration.md:34-58` describes the Profiles and their models; `error-codes.md`'s `CF608` row speaks of "a setting has a wrong value". The refusal is this Story's AC (`epics.md:1509-1510`) and the message names the file and key. Blocker: the design package, one sentence in `configuration.md`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: `shared-domain.md:123` lists the `GitHubApi` methods and omits `check_runs`, which this Story and Story 5.6 both read.
  evidence: low. `shared/domain/apis/github_api.py:80` and `04-egress-api/github.md:36` carry the method; the interface table does not. Inherited from Story 4.11's `deferred:` list. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-2-the-review-lead-reviews-each-pr-with-fresh-eyes.md`
  summary: The reviewer subagent is named in AD-21 and the Review Lead skill but has no page in `05-claude-code-integration/`, and no check proves a subagent's tokens reach the meter.
  evidence: low. `05-claude-code-integration/README.md:11-18` lists six exchanges and no subagent; `status-line.md:20` states `cost.total_cost_usd` includes subagents, which is an assumption until the smoke test runs. Blocker: the design package, and R5's measurement.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: On `HTTP 422` the retry demotes every inline comment of that review, not only the finding GitHub refused, because GitHub's answer names no comment index.
  evidence: medium. Platform fact: GitHub's 422 body for a review names `pull_request_review_thread.line` and `pull_request_review_thread.diff_hunk`, never which entry of `comments[]` failed, so per-finding mapping from the answer is not implementable. `04-egress-api/github.md:85` says "one retry with that finding moved to an issue comment"; `:62` builds `comments[]` one per finding. The bounded design: one retry, one review without inline comments, one PR comment per finding. Blocker: `04-egress-api/github.md:85` must say "one retry with that review's inline comments moved".
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: The verdict file holds only `review_url`, so no record names the comment (or thread id) of one finding; Story 5.4 cannot answer a finding in its own thread from the record.
  evidence: high. `02-factory-records/P_VERDICT.schema.json` requires `review_url` and gives `findings[]` only `n`, `path`, `line`, `severity`, `cites` and `text`; `modules.md:285` names the review, not its comments. Story 5.4 needs a thread id per finding (`epics.md:1536-1542`). Blocker: `02-factory-records/P_VERDICT.schema.json` must carry each finding's comment id or url.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: `github.md` gives two shapes for a review body: the common Marker row starts every Agent body with the display-name header, and the Review row sources the body as `summary` + marker only.
  evidence: low. `04-egress-api/github.md:15` versus `:61`. The AC (`epics.md:1524`) and the frozen design both say the body holds the verdict and the finding count and nothing else, so the code follows `:61` and a review carries no header. Blocker: `04-egress-api/github.md`, one clause that excepts a review body.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: A PR + SHA that already has a verdict file answers `CF104` for a second, different call, which the design describes as a request id reused with other input.
  evidence: medium. `review.verdict` is `snap, written once` (`designs/README.md:112`) and D5 keys it by PR + SHA (`:214`). A retry with the same `request_id` and the same input is answered, never refused; only a different `request_id` on that PR + SHA, or the same id with other input, is refused as `CF104` (`error-codes.md:17`), because silently answering with the first verdict would tell the Review Lead its new verdict was posted. Blocker: `02-factory-records/review.verdict.md` has no row for "this SHA already has its verdict".
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: `shared-domain.md` lists the `GitHubApi` methods and omits `check_runs`, `find_review` and `create_review`, so the interface table does not carry what two Stories read and write.
  evidence: low. `04-egress-api/github.md:31` and `:36` name the calls; `shared/domain/apis/github_api.py` carries them. Inherited from Story 5.2's last-but-one `deferred:` entry. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: The runner refuses a `summary` that is not the rendered verdict line, and no design row says the field must be that line.
  evidence: low. `03-ingress-api/rpc/agent.review.verdict.md` describes `summary` as "Short overall message: verdict and finding count" and its two examples ("Send back: 2 findings.", "Approve.") are exactly what the rule renders; the refusal is `CF101`. Blocker: `03-ingress-api/rpc/agent.review.verdict.md`, one sentence naming the exact line.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: A retried call whose posted review holds the same verdict and count but different finding text is adopted, and the repair writes a file whose findings the posted review does not carry.
  evidence: medium. The lookup proves a review by `commit_id` and the rendered body (`Approve.` / `Send back: N findings.`), and neither a record nor a GitHub read returns a review's inline comment text per finding, so two calls with the same verdict and count are indistinguishable. This is the residual risk of the cut-after-post repair. Blocker: `02-factory-records/P_VERDICT.schema.json` has no per-comment id or url to compare.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-3-one-verdict-one-inline-comment-per-finding.md`
  summary: A verdict on a SHA that is no longer the PR head is accepted, because nothing reads the head and GitHub accepts a review on an older commit of the PR.
  evidence: medium. `error-codes.md` has no code for "the SHA is not the PR head", and `agent.review.verdict.md` names none; `github.md:59-62` posts the review at the caller's `sha` without reading the head. Refusing would need a new code. Blocker: `01-project-structure/error-codes.md` must name a code for a SHA that is not the PR head, and `agent.review.verdict.md` must add it to the error table.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: No record holds that every review thread of a PR is agreed, so "a PR with any thread not yet agreed does not get a grade" is the DM's reading of the thread text, and Story 5.6's `request grade` cannot check it.
  evidence: high. `02-factory-records/_catalog.json` holds 33 kinds and none is a thread or its answer; `P_VERDICT` carries the findings and no per-thread state; `epics.md:1577` makes "every thread is agreed" a precondition of the grade. Blocker: `02-factory-records/_catalog.json` must add a thread-agreement kind, or `epics.md` Story 5.6 must read the threads from GitHub itself.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: The DM learns of a verdict through an `inbox.item` of `item: verdict`, and no design row names the use case that writes it or what its `ref` holds.
  evidence: medium. `02-factory-records/P_INBOX_ITEM.schema.json:17-35` already lists `verdict` in the enum and `review.verdict.md:12` says "Read by: the DM (inbox)", but `01-project-structure/modules.md:285` gives `SubmitVerdictUseCase` only the review and the file. Story 5.3 wrote neither. Blocker: `02-factory-records/review.verdict.md` "Read by", one clause that names the item and its `ref`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: A review GitHub refused with `HTTP 422` has no inline thread at all (Story 5.3 demoted every comment to a PR comment), so those findings are answered as PR comments, and no design row says so.
  evidence: low. `04-egress-api/github.md:32` gives the reply a review-comment id, `:85` the one retry that moves them, and `epics.md:1549` assumes a thread exists. Blocker: `01-project-structure/modules.md`, one clause on the demoted case.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: The DM's Story Handover Note is written to the DM's own log, and a Dev Agent's boot read reads its own, so the fix list reaches the Lab only when the Dev reads another Agent's note.
  evidence: medium. `WriteHandoverUseCase` writes `record_source("handover", agent_id=<caller>)`, and `03-ingress-api/rpc/agent.handover.write.md:7` says "your next session reads it first". Story 4.8's skill wrote the fix list there and stated the fresh Dev reads it at boot; that read names no Agent. This Story gives the Dev one `--agent-id delivery-manager` read. Blocker: `03-ingress-api/rpc/agent.handover.write.md` must say a Role may read another Role's note for its Story, or the fix list needs a record of its own.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: D12's read half is not built: no Agent session carries `GH_TOKEN` and `secrets/` is denied to every Role but the App Validator, so no Agent can run a `gh` read today.
  evidence: medium. `designs/README.md:221` says agents read GitHub with `gh` and the token from `secrets/app-token`; `session_environment.py:36-40` drops every secret-looking name and `render_settings.py:60-67` denies `secrets/` to the other Roles, so 5.4 reads the thread from the record. Blocker: `designs/README.md` D12 and AD-22 must agree, one sentence each.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: The DM cannot hear a thread answer: no watch turns a new review-comment reply into a DM inbox item, and `review_comments` is runner-internal, so AC 2's reply and AC 4's ten-exchange count are half-served.
  evidence: high. `review_comments` is a `GitHubApi` read the runner calls for one review (`github_api.py:102`), and `WatchGitHubUseCase` polls `pulls/<n>/comments` (issue comments) and reviews, never a reply in a review thread; no `inbox.item` kind names a review reply. Blocker: `02-factory-records/P_INBOX_ITEM.schema.json` needs a reply kind and `04-egress-api/github.md:45` needs the Story-PR scope.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: No total cap across threads is enforced: the per-thread 10 is text only, and nothing counts exchanges of any thread.
  evidence: low. `DISAGREEMENT_EXCHANGE_CAP` is a constant with no consumer (`timings.py:7`), and no record stores a thread or an exchange count. Blocker: a thread record or a GitHub thread read.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: A Lab destroyed while its fix list waits is not caught: the claim's `_check_lab` compares Lab ids and never checks that the Lab still exists.
  evidence: medium. `SetRunStateUseCase._check_lab` (`set_run_state_usecase.py`) compares the run's `lab_id` with the request's and reads no Lab record, so a claim after `lab-destroy` is accepted. Blocker: the lab registry read in `delivery`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`
  summary: `01-project-structure/shared-domain.md:123` still names no `review_comments` row, so the interface table does not carry the read this Story widens.
  evidence: low. `github_api.py:102` and `04-egress-api/github.md:31` carry the call; the interface table omits it. Story 5.3 carries the same deferral for `check_runs`, `find_review` and `create_review`. Blocker: the design package.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-5-rescue-after-five-review-cycles.md`
  summary: `CF413`'s message names four readiness checks and not the three checks that also refuse a claim now, so an Agent that reads the code table cannot learn which check refused it.
  evidence: medium. `01-project-structure/error-codes.md:41` lists `approved_by`, `depends_on`, `touches` and another Lab; `designs/README.md:163` lists the same four. `can_claim` answers three more details (`lab_loop` since Story 4.8, `parked` since 4.9, `review_cycle` now). Blocker: `01-project-structure/error-codes.md:41` and `designs/README.md:163`, one clause each, for `bmad-correct-course`; this Story may not edit the design package. It is the same fix the two earlier entries name (`deferred-work.md:235,247`).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-5-rescue-after-five-review-cycles.md`
  summary: Nothing reports a Story that sits in `reviewing` at the cap because the DM never claims again, so the fifth cycle can end in silence.
  evidence: medium. The whole trigger is the DM's refused sixth claim: `health_digest.py` reports `stuck-lab` (`building`), `stale-claim` (`parked`), `staging-failing` and `health-problem` only, and `modules.md` names those four. Blocker: a `stuck-review` check in `01-project-structure/modules.md` and `shared/domain/rules/health_digest.py`, a design change at tier contract.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-5-rescue-after-five-review-cycles.md`
  summary: The `pr` field of an Escalation is described as a Silver review field, yet a rescue Escalation carries the Story's PR and the design's own example does so.
  evidence: low. `P_ESCALATION_OPENED.schema.json:60-62` and `escalation.opened.md:35` say "Silver review: the PR", while `escalation.opened.md` "Rescue after 5 cycles" holds `"pr": 42`. The code writes what the example shows. Blocker: one description clause in each of the two files, tier doc.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-6-pr-grade-before-any-merge.md`
  summary: The PR Grade judges only the Holdout results a Story wrote; no record names the Scenarios the Story must run, so a Story that planned three and recorded one can grade Gold.
  evidence: high. `epics.md:1581` requires every Holdout Scenario, but `02-factory-records/_catalog.json` holds 33 kinds and none is a Story's expected Scenario set. `pr_grade` fails closed on zero results and requires every recorded result to pass, so it proves what the Validator wrote and no more. Blocker: a kind that names a Story's planned Scenarios, or an AC that folds the set into `holdout.result`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-6-pr-grade-before-any-merge.md`
  summary: The answered `grade.pr` carries no diff identity, so after `staging` moves the same SHA answers a grade computed against an older base.
  evidence: medium. `P_GRADE_PR.schema.json` has no merge-base field. Answering the stored record keeps the SHA's fact stable, and Story 5.7's `CF402` still refuses a merge when `staging` moved since the grade. Blocker: a merge-base field in `P_GRADE_PR.schema.json`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-6-pr-grade-before-any-merge.md`
  summary: AC 4's "a dependency the Blueprint plans raises no flag" is the Delivery Manager's judgement: no record holds the Blueprint's dependency list, so every added dependency raises `unplanned-dependency` and grades Silver.
  evidence: high. `epics.md:1587` and `prd.md:283` say a planned dependency is not a risk flag, but `06-data-modeling/factory-plan.schema.json` carries no dependency list and `factory.toml` carries none (`configuration.md:15`); the architecture review records the same gap (`reviews/review-rubric-v2.md:317,415`). The User decided on 2026-11-05 that the question is the AI's and the leader's call, not configuration: no key is added, the flag fires, the grade is Silver, and the Delivery Manager says in the PR thread why the dependency is planned. Blocker: a dependency list in `06-data-modeling/factory-plan.schema.json`, or an AC that names the judgement explicitly.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: The UAT harness's `pr merge` points `staging` at the merged head instead of making a squash commit, so a case cannot show the merged tree carrying `staging`'s earlier commits.
  evidence: low. `tests/uat/harness/story-3-7/fake-gh.py:195-212` sets `refs/heads/staging` to the head named in `--match-head-commit`. TC-5.7-02 therefore proves the harmless move by the absent `CF402`, and the unit test proves the rule. Blocker: the harness, tier: test bed; a faithful stand-in would squash the PR tree onto `staging`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: `01-project-structure/shared-domain.md:124` lists `commit(path, message, trailers)`, and the merge needs the trailer on `commit_all`, so the interface table names a method the code does not have.
  evidence: low. `git_api.py` carries `commit_all(worktree, message, author, trailers)` and no `commit`. Blocker: one row of `shared-domain.md`, tier: doc.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: A GitHub refusal writes `merging → claimed`, a move the canon gives to the Delivery Manager, and the runner writes it as the refused request's last step.
  evidence: low. `designs/README.md:178` and `shared/domain/entities/run.py:40` name the DM as the writer; without the move a refused merge strands the Story at `merging`, where no allowed move reaches `grading` again. Blocker: one clause in `designs/README.md:178` and `ARCHITECTURE-SPINE.md` AD-16, tier: contract.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: `GitApi` gained `worktree_ignored(path)` and a `paths` argument on `diff`, and `01-project-structure/shared-domain.md:124` names neither.
  evidence: low. Both serve the `done` commit's two block checks and the fail-closed worktree removal. Blocker: one row of `shared-domain.md`, tier: doc.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: Closed — `04-egress-api/github.md` carries the PR `title`: the read row asks for it and the merge's `--subject` row builds the subject from it.
  evidence: closed 2026-11-08. `github.md:31` reads `--json …,title` and its Reads column names `title`; `github.md:70` sources `--subject` as `<Factory Story id>: <PR title> (#<n>)` from `read_pr`'s `title`. The code sends that subject at the merge (`execute_request_usecase.py` `_merge_story_pr`).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: `04-egress-api/github.md:38` gives the merge a `--body <body>`, and no row names the text.
  evidence: low. The Field sources table (`github.md:51-69`) names `--match-head-commit` and `--subject` only, so the merge sends no body and GitHub composes one from the commits. Blocker: a field-source row for `--body`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: `01-project-structure/modules.md:150` lists four commands after a Story merge (cost summary, readiness grade, Wiki publish, Epic restart) that belong to other Stories.
  evidence: low. `epics.md:1807-1810` gives `cost.summary` to Story 7.1; `epics.md:1651-1660` gives the readiness grade to Story 5.9; the Wiki publish is `epics.md:1920-1932` (Story 7.7) and the Epic restart is `epics.md:1717-1743` (Story 6.3). Story 5.7 sends none of them, and the ACs that own them add them. Blocker: Stories 5.9, 6.3 and 7.1/7.7.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: `07-sequences/03-grade-and-merge.puml:70-78` writes `grading→merging` after the `stale-base` check, which leaves the canon's `merging→claimed` row unreachable.
  evidence: medium. `designs/README.md:178` gives `merging → claimed` to the DM "Merge refused `stale-base`; the Lab rebases (no Review Cycle)", and AD-16's closed list of two-step refusals (`ARCHITECTURE-SPINE.md:476`) refuses at `merging`. The code writes `grading→merging` before the stale check, so the DM's claim spends no Review Cycle. Blocker: the puml's step order (`bmad-correct-course`, tier: detail).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-7-gold-prs-merge-to-staging.md`
  summary: A quick-flow Story's `done` commit changes its spec's `status:` line only, because the flow keeps no second status copy.
  evidence: low. AD-6 (`ARCHITECTURE-SPINE.md:212-221`) mirrors status in `sprint-status.yaml` for the project flow only ("in the project flow, that Story's line"), and `epics.md:1606` says the same. Blocker: none; AD-6 decides it, so no design change is owed.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: `pull_reviews` and the `silver_review` rule are not named in the design's interface tables.
  evidence: low. `01-project-structure/shared-domain.md:121-122` lists `GitHubApi`'s main methods and the rule table above it; both are approximations that already miss 5.6/5.7's `read_pr`, `check_runs` and `merge_pr`. Blocker: one row each in `shared-domain.md` (tier: doc), additive only.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: A `user-review` item's `ref` for a review is the PR URL, not that review's permalink.
  evidence: low. `gh pr view <n> --json reviews` on the pinned gh 2.103.0 answers `id` (a GraphQL node id such as `PRR_kwDO…`), `author.login`, `state` and `submittedAt`, and no URL, so `#pullrequestreview-<databaseId>` cannot be built. `PullReview.pull_url` carries the PR link the adapter composes from its repo. Blocker: the read row, or a REST `pulls/<n>/reviews` read that answers `html_url` (tier: detail).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: The DM cannot close the `silver-review` Escalation that the runner opened for its PR.
  evidence: medium. `CloseEscalationUseCase` refuses a caller that is not the opener (`close_escalation_usecase.py:63-66`) and 5.6 opens it as `runner` (`execute_request_usecase.py:481-484`), so the issue stays open after the merge. AC 3 does not ask for a close. Blocker: a decision on whether the DM may close a runner-opened Escalation, or the runner closes it when the Decision Record lands (tier: contract).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: `04-egress-api/github.md:45` names one read for a waiting Silver PR, and the watch makes two.
  evidence: low. The port has `pull_comments(number)` and `pull_reviews(number)`, so a waiting PR costs two `gh` calls, one more than the cost line counts (`github.md:95`). Blocker: the read row and its cost line (tier: detail).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: `07-sequences/03-grade-and-merge.puml:55-58` shows the DM opening the Escalation, parking, and quoting the code; the runner opens the Escalation (5.6) and posts the comment (5.8).
  evidence: low. `execute_request_usecase.py:477-499` already opens `silver-review` as the runner, because the grade is the runner's fact. The puml's actor and both writes now differ. Blocker: the puml (tier: detail).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: A User's inline review comment that was never submitted as a review reaches no `user-review` item.
  evidence: low. AC 2 says "each new User review or comment" (`epics.md:1633-1635`); `gh pr view --json reviews` lists submitted reviews only, and `reviews[].comments` is not read, so a draft inline comment waits until the User submits the review. Blocker: one more read and a rule (tier: detail).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-5-8-silver-prs-wait-for-the-user.md`
  summary: Closed — the UAT fake `gh` answers `pr view --json reviews` from `state["reviews"]`, and a posted review's `event` fills `state` while `submittedAt` falls back to `createdAt` then now.
  evidence: closed 2026-11-08. `_pull_view` (`tests/uat/harness/story-3-7/fake-gh.py:128-135`) maps each review to `id`, `author`, `state` and `submittedAt`; `_review_post` (`:321-331`) keeps the posted `event`. A replayed `pr view 51 --json reviews` over a seed that named no `submittedAt` answered the review with a filled time. A hand seed that names neither `state` nor `event` still answers an empty `state`; that is the seed's own field to name.
- source_spec: `.ai-aftifacts/sprint-change-proposal-2026-11-05-epic-5-close.md`
  summary: Story 5.9 writes one `grade.readiness` per `staging` tip; the approved design (C22–C24) makes it one record per merge PR with `lowered_by_pr` and `fix_pr`.
  evidence: high. `grade_readiness_usecase.py` latches on `runner:readiness:merge:<sha12>` and reads `previous` from the last record; the approved `P_GRADE_READINESS` adds `lowered_by_pr` and `fix_pr`, and the proposal's decision D10 chose one record per merge PR so a middle merge in a three-merge window is not lost. The fields are optional, so the current records stay valid, but the record unit differs. Blocker: a follow-up Story that walks the merges between the last graded SHA and the tip and writes one record per PR.
- source_spec: `.ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06.md`
  summary: `ExecuteRequestUseCase` grew to 1,654 lines and 73 methods; split it one class per action before the next feature Story that touches the merge path.
  evidence: high. `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` at `62c6385`; the Epic 5 retro reports +916/−59 across the Epic and calls the class a Large Class. Blocker: a dedicated refactor Story; the split must keep `agent.request` behaviour and the existing 176 use-case tests.
- source_spec: `.ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06.md`
  summary: Story 5.4's reply intake is half-built: no watch turns a review-thread reply into a DM inbox item, so AC 2 and AC 4 of 5.4 are only half-served.
  evidence: high. `spec-5-4:322-323`; the approved design now carries `review-reply` (C26) and the `review.thread` kind (C28), but no code writes either. Blocker: a Story that owns the watch and the thread record; RETRO-5-06.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-6-6-blueprint-drift.md`
  summary: The same drift content that diverges again after a heal reuses one DM ask, because the item key is the Story and the section-content digest.
  evidence: low. `blueprint_drift.py:70` keys `Drift.digest` on the sorted section hashes, so a section that returns to a previously reported content answers the earlier item id and the real append returns the old record. The next new content writes a new ask, so the Story still hears of every distinct drift. Blocker: a drift identity that includes the heal and re-divergence, or an ack marker.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md`
  summary: `install-check` cannot tell whether an existing product received the Story 6.3 retrospective override: it validates the toolchain, not the installed files, so an upgrade that never re-ran the installer leaves `_bmad/custom/bmad-retrospective.toml` absent and the check still passes.
  evidence: medium. `installer/install.mjs:268` runs `celestia install-check`, and `shared/transports/cli/install_check.py` checks `REQUIRED_TOOLS` and the Factory's Claude install only. A re-install copies `bmad-custom/` (`installer/install.mjs:17`) and overwrites it, but nothing proves that copy landed, and `installer/test_install.mjs` asserts the shipped tree, not an existing product. Blocker: an installed-file manifest or an upgrade check, which no Story owns.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md`
  summary: The GitHub watch reads new User comments on `plan/*` PRs only, so a comment on a `retro/*` PR raises no DM item and the Delivery Manager must read the Retro PR on GitHub.
  evidence: medium. `watch_github_usecase.py:277-278` skips every open PR whose branch does not start with `PLAN_BRANCH_PREFIX`, and `watch_document` stores one `plan_prs` cursor (`github_watch.py:91-104`). A Retro PR's review is the Review Lead's verdict at the head, so the gap is the DM's own reading of a User comment, not the merge gate. Blocker: a `retro/*` cursor in `github-watch.json`, which is a `06-data-modeling` schema change plus the watch loop.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md`
  summary: The quick-unit form `bmad-retrospective -H <spec folder path>` is unverified against a live run: no UAT starts a Claude Code turn, so only the argument the runner writes is proved, not that the installed skill reads a folder after `-H` as stories mode.
  evidence: medium. `epics.md:1730` and AD-6 both name `-H <spec folder path>`, and `plan_retro.retro_target` follows them, while the installed skill's handling of a folder after `-H` is a claim about 2.1.308's BMAD install that no test can observe. Blocker: a UAT or a recorded live run of `bmad-retrospective -H .ai-aftifacts/specs/<unit>`; a `bmad-correct-course` clause against `epics.md:1730` lands the answer if the installed skill needs the folder without `-H`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-6-3-retrospective-at-the-end-of-each-epic.md`
  summary: A Retro PR that omits `sprint-status.yaml` from its head is refused with "PR <n> changes .ai-aftifacts/implementation-artifacts/sprint-status.yaml", though the PR does not touch that path.
  evidence: low. `retro_pr_only` answers `DM_SPRINT_STATUS` when the head tree lacks the file (`retro_pr_only.py:36-37`), and `_check_retro_paths` opens its `CF412` with "PR <n> changes <path>" (`execute_request_usecase.py:1804`) before naming the rule the PR broke. The refusal is right and the merge gate is unaffected; only the opening clause states a false cause, so a DM reading it hunts a path it never changed. Blocker: a `bmad-correct-course` clause on the `CF412` message of the Retro row; no new error code is needed.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-2-po-asks-before-the-plan-pr.md`
  summary: `P_DECISION.schema.json` requires only `work_unit` for a `subject: split` record, while `approves_plan` needs `pr` and `sha`; a `split` record with no PR is schema-valid but approves no merge.
  evidence: medium, and a design change. `P_DECISION.schema.json:75-91` requires `work_unit` alone for `split`; `decision.py:60-72` matches `pr`, `sha` and `work_unit`, so the gate refuses such a record as `CF401` (`execute_request_usecase.py:1857-1868`). The behaviour is safe, because no merge lands on it. Blocker: the design file, which Epic 8 may not edit; `spec-8-2:339` and `spec-8-3:311` carry the same row. Unblock: one `bmad-correct-course` clause that requires `pr` and `sha` for `split`, and one test that a record without them is schema-invalid.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-4-stop-names-the-agent-it-waits-for.md`
  summary: `TC-8.4-02`, the 205 s limit message, has no live observation: the only reachable limit is a runner tick stuck past 180 s + 10 s + 3 ticks, and no supported harness freezes the worker thread.
  evidence: medium. `advance_stop_usecase.py:99-131` always reaches `done` from a killed or timed-out step, so the limit is unreachable in a live run; the unit test `test_should_name_the_saving_agents_and_the_retry_command_and_keep_the_exit_code_when_the_wait_passes_the_limit` is the evidence. Blocker: a harness that holds one `control.status` answer past the limit (`spec-8-4:309-313`). Unblock: that harness and a PASS row for `TC-8.4-02`, or a recorded accept that the case stays unit-only.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-4-stop-names-the-agent-it-waits-for.md`
  summary: The `stop` e2e case fails intermittently under host load: the test read no ended session, while the same case passed alone and on the rerun.
  evidence: medium. At `26236a2` a full run answered `1 failed, 5984 passed`; the failing case is `tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops`, left side `[]` at `:134`, with `tmux list-panes failed … No such file or directory` and `runner socket call dropped: OSError(57)` in the log. It passes alone in 27.70 s and in the rerun (`report-verify-po-step6-r3.md:25`, `:178-193`), and the diff under test cannot reach it. Blocker: a race between the stop's session end and the test's read of the session records; the root cause is read from the log, not fixed. Unblock: the case waits on the ended record through `wait_until.sh` or a bounded poll, then a stress run under load passes.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-5-auth-before-first-start.md`
  summary: `install-check` judges the pinned Claude Code by `--version` only, so a binary that answers the version but fails `auth status` passes the check.
  evidence: medium. `triage-8-5-r2:19`; `shared/transports/cli/install_check.py` runs `REQUIRED_TOOLS` version checks and has no auth read. `celestia start`'s own smoke test is the check that catches it (`prepare_claude_code_usecase.py:45-50`), which is why Story 8.5's `CF607` sentence names `start`. Blocker: the depth of `install-check` predates Epic 8 and no Epic 8 AC owns it. Unblock: one Story that adds the auth read to `install-check`, with a test whose stub binary answers the version and refuses `auth status`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-5-auth-before-first-start.md`
  summary: A second `celestia start` while an install runs can remove the live staging folder.
  evidence: medium. `triage-8-5-r2:18`. The install writes the staging folder and the second start's cleanup treats it as a stale leftover. Installer concurrency lives in `control`'s install API, not in the CLI's message. Blocker: it needs its own Story with a lock, and Story 8.5 could not prove a fix for it. Unblock: a Story that serialises the install, with one test that starts two installs at once and leaves the live folder and one runtime.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-6-one-window-two-tabs.md`
  summary: iTerm2 preferences loaded from a custom folder (`PrefsCustomFolder`, `LoadPrefsFromCustomFolder`) are not read, so the CLI answers `TABS_NOT_SET` for a pair that is already right.
  evidence: medium, and a harness limit. `spec-8-6:194-196`. The read is `defaults export` against the standard preference domain, and a custom folder is a per-machine path the CLI cannot know without reading that same setting first. It never writes and never fails. Blocker: a read of the two keys from `com.googlecode.iterm2` before the settings read. Unblock: that read and a case with a custom-folder preference set, or a recorded accept.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-8-6-one-window-two-tabs.md`
  summary: No structural test forbids `subprocess` in `shared/transports/`, so a transport can start a process even though a transport is a driver into a module controller.
  evidence: medium, and a design gap. `report-build-8-6-r2.md:61` and `report-verify-8-6-final.md:164`. Story 8.6 briefly added `import subprocess` to `shared/transports/cli/iterm_view.py` only to name `subprocess.TimeoutExpired` in a fault tuple; the micro round removed it (`report-verify-8-6-micro.md:78`). The import guard, `test_domain_imports.py`, walks `shared/domain/` only, while D18 puts third-party imports in `shared/transports/` too. The bars are no process call from a transport, and `shared/api/impl/` keeps the ones that exist (`macos_iterm_api.py:79,106`). Blocker: the rule is unwritten in the design package. Unblock: one clause in `01-project-structure/README.md` and an import test over `shared/transports/` that fails on `subprocess`, `os.system` and `os.popen`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: `control.hold --clear-draft` is design-only on the 9.2 branch; the CLI flag, the request field and the use case come with Story 9.9.
  evidence: medium. `designs/03-ingress-api/user-control.md:14` and `rpc/control.hold.schema.json` carry the flag, while `cli_app.py` has no `--clear-draft` parser and `set_hold_usecase.py` does not clear a draft. Blocker: Story 9.9 owns RD-2. Unblock: 9.9 ships the command and its record.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: The `CF608` refusal for a nameless Term Set entry in `load_config.py` is a second guard: `term-set.schema.json` already requires a string `name`, so the validator refuses such a document before the loop runs.
  evidence: low. Blocker: none for 9.2; Story 9.10 may delete the guard when it settles the Term Set shape. Unblock: 9.10.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: Two Term Set entries may share a display name; `display_names.py:35` keeps the last fixed id and `set_hold_usecase.py:92` resolves the first, so the schema should refuse a duplicate as `CF608`.
  evidence: medium. Blocker: Story 9.10 owns the Term Set shape and its validation. Unblock: 9.10.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: The UTF-8 decode fallback in `_drained_text` has no test, and a stream whose encoding is ASCII refuses a valid non-ASCII object as "not JSON".
  evidence: low. A stdin stream's encoding is UTF-8 in every supported shell; no run has produced another. Owner: a 9.2 follow-up Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: The 1 MiB stdin limit and the bounded read are absent from `celestia <command> --help`.
  evidence: low. `help_text` prints the flags, the schema and the errors, not the stdin rule. Owner: a 9.2 follow-up Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-2-a-celestia-call-never-waits-on-its-own-input.md`
  summary: A regular-file stdin counts characters against the 1 MiB cap while a pipe counts bytes, so a multi-byte file can pass the file cap slightly above 1 MiB of bytes.
  evidence: low. The cap bounds memory, and 1 MiB of characters is at most 4 MiB of UTF-8 bytes; every Factory request is far smaller. Owner: a 9.2 follow-up Story.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md`
  summary: A chain of crashed Dev attempts, each shorter than `build_pr_wait_min`, never writes a build verdict, because the wait belongs to one Dev session (Story 9.3 G1/H1) and the reconcile path has no attempt budget.
  evidence: medium. Each re-dispatch starts a new `session.started` and a fresh wait; nothing counts the chain, and the crash retry budget lives in runner memory (spec-1-11 deferral). Blocker: a reconcile/health owner. Unblock: 9.5's health rows and a reconcile attempt count.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md`
  summary: `runtime/config/factory.toml` holds no `[timeouts]` table, so every install uses RD-1 defaults (5/15/5) until a User writes the table; the schema and `FactorySettings` accept it.
  evidence: low. The defaults are the accepted values; a User who wants other values adds the table. Owner: installer/config follow-up.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-3-the-build-result-waits-for-the-pr-and-wakes-the-app-validator.md`
  summary: In UAT run `2026-12-05-01` the App Validator's own wake reached no rung (`w-3`), so it acted only after the Delivery Manager's message and left its `build-result` item unacked. A Validator that is busy or mid-turn needs the health row and a re-wake, not silence.
  evidence: medium. `tests/uat/run/2026-12-05-01/summary.md`; the item stayed unacked while the run moved to `validating`. Blocker: 9.5 owns the stranded-owner health row and the wake ladder. Unblock: 9.5 reports a busy/no-progress Agent and the re-wake reaches the socket or the bell.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-11-the-users-words-reach-the-agent.md`
  summary: In UAT run `2026-12-05-02` the Delivery Manager never delivered a verdict request to the Review Lead after the Plan PR merged; only one logged pane nudge exists, so the review never started.
  evidence: medium. `tests/uat/run/2026-12-05-02/summary.md`. A silent wait is exactly the 9.5 health row (a busy Agent with unacked items and no progress) and the wake ladder. Blocker: 9.5. Unblock: the health row names the DM and the Review Lead, and the wake reaches one rung.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-14-guards-judge-the-command.md`
  summary: A `#` that follows a subshell-closing `)` (`(echo a)#x <<EOF`) is not read as a comment, so the tripwire can invent a heredoc and drop a following write. The exact fix needs paren-context tracking (a subshell `)` versus a command substitution `)$`).
  evidence: medium. `review-blind-hunter-r3-s9-14.md`; bash/zsh/dash/ksh all treat `#x` after the subshell as a comment, while `$(date)#x` keeps `#x`. A one-character patch fails closed on the substitution form. AD-9 already accepts that the tripwire stops honest mistakes, not a sandbox; the post-MVP sandbox is the real fix. Blocker: a design-sized shell lexer or the sandbox. Unblock: a paren-context scanner with a table test, or `[POST-MVP]` sandbox coverage.
- source_spec: `tests/uat/run/2026-12-05-04/summary.md` (Epic 9 court sweep)
  summary: The full-court sweep planned, built, validated and opened PR #60, then stopped at the App Validator → Delivery Manager handoff: a wedged DM, a PO wake that typed without submitting, a placeholder pane that was never killed, and an open Lab that blocked the runner reload until an operator killed the Validator.
  evidence: high, observed live. `report-uat-epic-9.md`; fix batch `fix/epic-9-court-sweep`. The Stories' unit tests pass because each defect needs the live court's ordering and a wedged process. Blocker: the sweep rerun after the fixes. Unblock: a PASS journey with no operator workaround.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-20-every-obligation-has-an-owner-and-a-deadline.md`
  summary: A `branch.pushed` append that fails after a successful push leaves no record and no health problem; the push is reported as done and the loss is logged with the branch and SHA (R1-6). A `push-record-lost` health check would make the missing building trigger visible.
  evidence: high. `push_own_branch_usecase.py` keeps the push success authoritative and logs the append fault; the ledger cannot open a building row without the record. Blocker: a new health check value is a design contract and needs the User's approval. Unblock: a correct-course after Story 9.20.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-20-every-obligation-has-an-owner-and-a-deadline.md`
  summary: The health TTL skips every `runner:obligation:` problem, so an obligation problem whose sweep stops running neither archives nor routes; `recorded_problems` excludes the key and the digest never names it.
  evidence: medium. `archive_stale_health_usecase.py` keeps the problem forever on the premise that the sweep removes it; a config fault or a rule raise before `_maintain_health` leaves it silent. Blocker: the lifetime of an obligation problem needs a design decision (keep forever, a longer TTL, or a sweep-liveness log). Unblock: a correct-course that states the lifetime and the liveness rule.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-19-every-turn-ends-with-an-outcome.md`
  summary: The two hook request models carry their own `_background_count`, and `turn_outcome` and the registry repository carry their own moment parser; the models must agree with `_api.json` field by field, so the copies will drift (BH F9).
  evidence: low. `report_stop_request.py` and `check_turn_outcome_request.py` read the same `Stop` / `hook.turn-check` inputs from two API entries, and the record `time` and the registry moments follow two different formats (milliseconds for a record, seconds or milliseconds by key). Blocker: a shared rule must read the same API schema, which means one generated shape for both hook inputs and one documented time format in `_api.json` / `06-data-modeling`. Unblock: a correct-course that names the shared shape, then one helper in `shared/domain/rules/`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-9-19-every-turn-ends-with-an-outcome.md`
  summary: An `unsettled` append that fails after the turn state reset leaves the stop allowed with no ledger row and no retry, so the obligation sweep never sees that turn (BH F13).
  evidence: medium. `check_turn_outcome_usecase.py` sets `last_stop_at` and `turn_blocks = 0` before `_write_unsettled`, and `_write_unsettled` logs a failing append and returns; the plan accepted that fail-open path. A retry needs a durable marker of the unwritten turn. Blocker: a retry marker is a design change — a new field on `Session`, a new record kind, or a health check that names the lost turn. Unblock: a correct-course that chooses the marker, then a test that the next check or the sweep writes the missing `turn.ended`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-20-worktree-refresh.md`
  summary: A Role worktree whose commit reached `main` through a User-merged PR (Blueprint Change or Proposal PR) stays on `worktree-stale:<role>`, because the runner records no merged head SHA for a merge it did not make.
  evidence: high for the PO, Architect and Operations Director. `ARCHITECTURE-SPINE.md:260`, `:403`; the start's remedy names `git -C <path> checkout --detach origin/staging`. Blocker: a recorded fact (for example the `main` sync or the GitHub watch writing the merged head) is a new record or outside call, a design-contract change. Unblock: a correct-course that adds that record.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-20-worktree-refresh.md`
  summary: The start runs one `git merge-base` per recorded merged head for each Role that holds an unmerged commit, capped at the newest 50 heads; a batch `git rev-list HEAD --not <heads>` would need one call.
  evidence: medium. Round 2 probe: 300 records and five stale Roles took 22 s (CLI waits 30 s). Blocker: a new `GitApi` method is a design-listed git operation (`designs/04-egress-api/git.md`). Unblock: the Epic 1 correct-course that fixes `git.md:26` also lists the method.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: "The User" is any process outside a registered session chain (`bind_caller.py:15-20`), so an Agent can detach a process or open a `tmux -L celestia` window, bind as the User, and read the sign-in URL with `control.auth` or cancel the User's login (BH5).
  evidence: medium. `review-1-19-blind-hunter-r1.md` BH5; a property of AD-2 "binding by process tree" (`ARCHITECTURE-SPINE.md:146`), not of Story 1.19. Blocker: changing the caller binding is an architecture-tier change that needs the User's approval. Unblock: a `bmad-correct-course` proposal for caller binding (the sandbox profiles are `[POST-MVP]`).
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: `celestia login --code <code>` puts the code in the User's argv and shell history, and `open <url>` puts the URL in argv, readable by `ps` (BH10).
  evidence: low. `review-1-19-blind-hunter-r1.md` BH10; `--code <code>` is the canon CLI form (`designs/README.md:155`) and the Story 1.21 clipboard path never puts the code in argv. Blocker: a CLI contract change. Unblock: a `bmad-correct-course` clause for reading `--code` from stdin.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: Nobody reads the login child's PTY between the URL and the code, so a child that prints more than the PTY buffer holds blocks on its write and never takes the code (BH7). The refusal now reads the child's output only after the child ended.
  evidence: low. `review-1-19-blind-hunter-r1.md` BH7; the code step was proved only with a stand-in that exits on the code, and `TC-1.19-03` with the real Claude Code 2.1.308 is BLOCKED. Blocker: no measurement of what the real TUI prints after the URL. Unblock: one `TC-1.19-02` run with the real pinned binary shows the output size; if it nears the buffer, drain the master in a reader thread.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: The `login` answers have no margin inside `RUNNER_ANSWER_TIMEOUT` (`LOGIN_CODE_TIMEOUT` 20 s + status 10 s = 30 s; `start` is status 10 s + URL 20 s), so the CLI can time out first (BH8). The CLI message no longer says the runner is not running (B7), but the User still sees a timeout.
  evidence: low. `review-1-19-blind-hunter-r1.md` BH8, `review-1-19-edge-cases-hunter-r1.md` EC4; `timings.py` holds `LOGIN_CODE_TIMEOUT` and `RUNNER_ANSWER_TIMEOUT`. Blocker: the margin and a per-method CLI timeout are tuned numbers in `designs/01-project-structure/configuration.md`. Unblock: a correct-course that names the margin, or a live run that measures the real child's time to end.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: A refused code to a child that asks again instead of ending holds the runner's one worker thread for `LOGIN_CODE_TIMEOUT` (20 s), and "did not accept the code" is also answered when the child is only slow (EC10).
  evidence: low. `review-1-19-edge-cases-hunter-r1.md` EC10; the fix (wait for the end or new PTY output) needs the child's real behaviour after a wrong code. Blocker: same as BH7, the real binary is unmeasured. Unblock: the `TC-1.19-02` run with the real pinned binary.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: A runner restart leaves the old `claude auth login` child running: it has its own session, and `login.json` holds no pid (EC6, BH9). The new runner clears the file on its first tick, but it cannot stop the old child.
  evidence: low. `review-1-19-edge-cases-hunter-r1.md` EC6; the real child probably ends on `EIO` when the master closes, not proved. Blocker: the fix saves the child pid in `login.json`, a change to the `LoginSession` stored-record contract in `shared-domain.md`. Unblock: a correct-course that adds the pid field.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: The `CF211` guard matches a word that names `registry/login.json` under the Factory home; it passes a scan of the `registry` folder (`grep -r`, Grep or Glob with that path), a glob such as `registry/log*.json`, and `cd` then `cat login.json`.
  evidence: medium. `review-1-19-edge-cases-hunter-r2` and `review-1-19-blind-hunter-r2`; the holdout rule fails closed for a folder scan, the login rule is literal on purpose, because `registry/` also holds `sessions.json` that Agents may read. Blocker: closing the scan means deciding which `registry/` files an Agent may read, a design decision (D-n). Unblock: a correct-course that names the readable `registry/` files, or the `[POST-MVP]` sandbox.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: A graceful runner stop (`celestia stop`, a launchd reload, `restart_runner`) leaves the pending `claude auth login` child running: `Runner.serve` never calls the coordinator (BH r2).
  evidence: medium. `apps/runner_app.py` `Runner.serve` `finally` cancels timers, closes the server and the executor only. No stored-record change is needed (this differs from the crash case of EC6); the `Runner` has no shutdown-hook list to hang `LoginCoordinator` on. Blocker: a `Runner` shutdown hook is a change to the runner's composition contract. Unblock: add the hook list with its test in a Story that owns the runner lifecycle.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-19-login-protocol.md`
  summary: The refusal names the last non-empty line the child printed, cleaned by character pattern; a URL or code that the terminal wraps can leave short fragments, and a redrawing TUI can make the last line a border or a key hint (BH r2).
  evidence: low. The test input is made up; no measured Claude Code 2.1.308 output backs the "last line" choice. Blocker: the real child's output after a wrong code is unmeasured. Unblock: the `TC-1.19-02` run with the real pinned binary; then match the real error line by its form.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-1-21-login-clipboard.md`
  summary: `MacosClipboardApi` captures the whole `pbpaste` output every second with no byte cap, so a huge clipboard value churns memory/CPU during the login wait; `login_code_shape` rejects values over 512 characters only after buffering.
  evidence: low. `review-1-21-edge-cases-hunter-r1.md` E4; triage R13. Blocker: a tuned clipboard byte cap is not in `designs/04-egress-api/macos-host.md` `## Clipboard` or `configuration.md`. Unblock: a correct-course detail row that names the cap, then stream/cap `pbpaste` output and add a large-value test.
- source_spec: none
  summary: A product setting (for example `main_branch = "idea/x"` in `factory.toml`) makes another branch play the role of `main` everywhere: runtime deploy source, `staging` cut point, Setup/Blueprint/Proposal PR base and branch-point checks, with `main` itself untouched.
  evidence: Split from the SSH-alias remote fix (spec-ssh-alias-remote); the User needs both to run the Factory on a product whose working branch is not `main`, but each ships on its own PR.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-ssh-alias-remote.md`
  summary: `designs/04-egress-api/git.md` has no row for the `ssh -G <host>` call that `GitCliApi.remote_url` now makes, and `shared-domain.md:135` does not say that `remote_url` writes an SSH alias of github.com as `github.com`.
  evidence: medium. The code is ahead of the design package; AGENTS.md routes design edits through `bmad-correct-course`. Unblock: a correct-course detail row for the call, its 10 s timeout and its fallback.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-ssh-alias-remote.md`
  summary: The SSH-alias fix has no UAT case; the observable is `celestia` and the installer accepting an alias remote on a real product repo.
  evidence: low. Unit tests fake `ssh -G`; a read-only host check against a real alias remote answered `git@github.com:<owner>/<name>.git` in both Python and the installer, but a host run is not UAT evidence. Unblock: a TC on the VM with a `Host work.github.com` entry in the guest `~/.ssh/config`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-main-branch-setting.md`
  summary: Changing `main_branch` on a product that already runs is not handled: the `github-watch.json` head cursor has no branch name, so the first loop after a switch sends a sync that merges the new branch into a `staging` cut from the old one, and a Setup PR open against the old base never gets its `done`.
  evidence: medium. `main_cursor(stored)` keys nothing by branch; the runner reads the name once at build. Unblock: key the cursor by branch name and refuse a mismatch with a health problem, or document a stop / reset `staging` / start procedure in the setup guide.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-main-branch-setting.md`
  summary: The `main_branch` name rule lives in Python `MainBranch` and installer `mainBranchProblem` with no shared fixture, and `factory-config.schema.json` states no pattern for the key.
  evidence: low. Both tables now cover every rule branch; a drift would show only where one side's table misses a case. Unblock: one JSON fixture of names both test suites read.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-test-command-setting.md`
  summary: A PR that changes `test_command` (for example to `true`) is not reported as a weakening, and the `app-start` readiness check does not look at `test_command`.
  evidence: medium. `quality_app.py` reads `test_command` from the head worktree only, while `quality.toml` checks are compared head to base by `weakenings()`; `grade_readiness_usecase.py` `_app_start_set` reads `app_start_command` only. `factory.toml` is Protected and only a setup Story or the User writes it, which limits the risk.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-clear-user-messages.md`
  summary: The sweep never sees a lost Claude Code login as the cause of a late Agent, so the login words of the overdue question never show.
  evidence: medium. `sweep_obligations_usecase.py` `LOGIN_KEY` is `claude-login:` plus an owner; the only writer, `handle_rate_limit_usecase.py`, adds the health key `claude-login` with no owner. The separate login question still reaches the User. Unblock: decide one key shape and add a test that runs the writer and the reader together.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-pr-questions-on-the-pr.md`
  summary: A Silver question stays open when the next grade of the PR is Gold or Bronze.
  evidence: `_grade` in `execute_request_usecase.py` closes earlier Silver records only on a Silver grade; the behaviour is older than this change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-pr-questions-on-the-pr.md`
  summary: After 24 awake hours with no answer, another Agent's question can replace the Silver question on the PR.
  evidence: `Escalation.is_open` is false when the default was used, so `ask_once` protects the comment no longer, while the PR still waits for the User.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-pr-questions-on-the-pr.md`
  summary: The new GitHub calls have no live proof.
  evidence: The label, assign, edit and author-match paths ran only against a stand-in `gh`; one Silver PR on a real scratch repository settles it.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-installer-guards-local-changes.md`
  summary: A first install replaces a product-owned file with the same path as a shipped one, and names nothing.
  evidence: With no `VERSION` and no manifest, `install` skips the check; a product's own `_bmad/custom/bmad-build-auto.toml` is overwritten. The behaviour is older than this change.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-installer-guards-local-changes.md`
  summary: A relaunch leaves a Role worktree on its named branch after that branch was squash-merged, and logs nothing; a crash resume does not refresh the worktree at all.
  evidence: `RelaunchSession._refresh_worktree` returns on a named branch, while `StartFactoryUseCase._refresh_role_worktree` also knows the merged heads; `RefreshSessionStatusUseCase._resume` does not call `RelaunchSession`.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-installer-guards-local-changes.md`
  summary: A live Dev that ends its turn with no committed spec and no push gets no result and opens no obligation until its session ends.
  evidence: `build_outcome` answers None while the Dev is live, and `obligations.py` opens the `building` row from a `branch.pushed` record only. A spec at `draft` behaves the same way today.

- source_spec: `spec-product-fixes.md`
  summary: A `/compact` line that the gate refuses is typed later with the same checkpoint, and nobody is told when the gate refuses it every time.
  evidence: `compact_session_usecase.py` `_await_pre_compact` types `state.last_checkpoint_id` and reports only after a typed line; a draft of the User in the pane keeps the gate shut.

- source_spec: `spec-product-fixes.md`
  summary: A typed `/compact` line can still start no compaction.
  evidence: In one product the runner log held 61 "still a draft; Enter sent again" lines on 2026-12-25, and one session stayed at `compact-sent`; the cause is not known.

- source_spec: `spec-product-fixes.md`
  summary: A new session of a Lab Agent gets no ring for an old item when the earlier session used up the rings.
  evidence: `obligations.py` `overdue_actions` counts rings from `opened_at`, and the ring request ids carry no session, so the next step is a question to the User.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-whole-disk-search-guard.md`
  summary: Example 13 of `designs/05-claude-code-integration/hook-io.examples.json` (`Stop`) does not match its schema.
  evidence: `validate_json.py 05-claude-code-integration .` reports `BAD 1` for `hook-io.examples.json[13]`, on `main` at 0.9.1 too.
- source_spec: `.ai-aftifacts/implementation-artifacts/spec-agents-finish-prs-1-own-prs.md`
  summary: An Agent cannot withdraw a plain question, so a PR with a question that nobody needs any more waits for one word of the User before it closes.
  evidence: `question_waits` ends for a word of the User or an ended Escalation; a `celestia comment` with `question: true` has no Escalation.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-11-5-work-of-the-same-kind-shares-one-pr.md`
  summary: The limit of one open Plan PR per work unit and one Blueprint Change PR per Role and grade is checked at `pr open` only, so a later push to an open PR can break it.
  evidence: medium. `push_own_branch_usecase.py` runs no unit or grade check; only the skill text keeps one unit and one grade in a PR. Blocker: the Story names `pr open`; a refusal at push is new behavior. Unblock: a decision by the User, then one clause in AD-16 or D34 and the same check at push.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-11-5-work-of-the-same-kind-shares-one-pr.md`
  summary: No test goes red when the call of `same_but_hashes` in `_push` of `refresh_refs_usecase.py` is deleted.
  evidence: low. `report-11-5-verify.md`, finding 1: no input reaches the guard today, and the compare of the parsed plan after it has a test.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-11-4-every-agent-can-research.md`
  summary: The stand-in `tests/uat/harness/story-3-7/claude-stand-in.py` does not answer `claude auth status`, so older cases that launch Agents can fail.
  evidence: low. `report-11-4.md`, "Found, not changed". The new cases answer it in their own setup.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-11-4-every-agent-can-research.md`
  summary: The smoke test of a new Claude Code version does not try `WebSearch` and `WebFetch`.
  evidence: medium. `claude_smoke_probes.py:143` has its own allow list with no web tools, so a new version that breaks them passes. Unblock: the next Story that touches the smoke test.

- source_spec: `.ai-aftifacts/implementation-artifacts/spec-clear-github-messages.md`
  summary: The summary, the picture and the table of a Story PR stay at the first version when the Dev Agent changes the behavior after a send-back.
  evidence: medium. `open_pr_usecase.py` answers an open PR early, and `github_api.py` has no call that edits a PR body. The approval question shows the newer words of the Review Lead.
