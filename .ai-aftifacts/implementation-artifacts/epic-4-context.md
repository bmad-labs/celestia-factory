# Epic 4 Context: Labs build Stories into tested PRs

<!-- Compiled from planning artifacts at commit 6fc8008 (2026-11-03): `epics.md` Epic 4 (Stories 4.1–4.11),
     `sprint-status.yaml` (Epic 4 all backlog), the design package and the code tree at that commit.
     Every claim cites `file:line` in the current tree. Regenerate if the planning docs change. -->

## 1. Goal

The Delivery Manager opens one Lab per work unit and feeds it the next ready Story.
Each Lab has names from the User's Term Set, its own port range and its own working copies.
A fresh Dev Agent session builds the Story with `bmad-build-auto` and stops at `in-review` or `blocked`.
A second Agent, the App Validator, starts the app, uses it like a user, and runs the hidden Holdout Scenarios.
The result is a Story PR on `staging` with its checks recorded.
A failed loop goes round a few times, then a replan, then a rescue request to the User.
A Story that waits for the User is parked, and its Lab takes the next Story.
The Delivery Manager checks all Labs every 15 minutes and wakes only when something is wrong.

## 2. Glossary

| Term | Meaning |
| --- | --- |
| Lab | One work unit's working team: one App Validator session, a new Dev Agent session per Story, a Lab folder, a port range and a database name. Fixed id `lab-<n>`, `n` never reused (`designs/README.md:60`; AD-1, `ARCHITECTURE-SPINE.md:113`). |
| Work unit | The Factory's "Epic": a project-flow Epic (`epic-<N>`) or a quick-flow spec folder (`spec-<slug>`) (`designs/README.md:40`). One Lab per work unit. |
| Run state | The Factory's live state of one Story in `.factory/runs/<story-id>/`: `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged` (`designs/README.md:42,158`). |
| Story status | The BMAD value in the story spec frontmatter: `draft`, `ready-for-dev`, `in-progress`, `in-review`, `blocked`, `done` (`shared-domain.md:151`). Never a run state. |
| Claim | The DM moves a Story to `claimed` with `celestia run set`. The runner runs `can_claim` first (`epics.md:1254-1257`). |
| Dispatch | The runner creates the Story worktree and starts the Dev Agent session on it (`epics.md:1273-1276`). |
| Dev Agent | `lab-<n>-dev`, a new session per Story, from the `factory-dev` skill (`designs/README.md:58`; `skills/factory-dev/SKILL.md`). |
| App Validator | `lab-<n>-validator`, one session per Lab. It starts the app, uses it like a user, and runs the Holdout Scenarios (`skills/factory-validator/SKILL.md:8`). |
| Lab loop | One failed build or validation and the re-dispatch that follows. `Run.cycles()` counts it (`shared-domain.md:15`). |
| Holdout Scenario | A hidden acceptance check under `holdouts/`, readable only by the App Validator. Results leave as `{scenario_id, sha, pass\|fail}` (AD-10, `ARCHITECTURE-SPINE.md:309-326`). |
| Park | The Story waits for the User, keeps its worktree, and its Dev Agent session ends. The Lab pulls the next Story (AD-20, `ARCHITECTURE-SPINE.md:519`). |
| Term Set | The config file that names Labs and members. It holds `lab_naming_prompt` (`configuration.md:60-67`). |
| Lab isolation | Ports `4000 + 100·n`, database `lab-<n>`, container project `lab-<n>` (`04-egress-api/app-under-test.md:9`; AD-20, `ARCHITECTURE-SPINE.md:522`). |
| Lab folder | `.factory/labs/<lab-id>/`, holding the Lab's Channels, Lab Wiki and Lab Agent folders. Kept after the Lab closes (D24, `designs/README.md:233`; D25, `:234`). |
| Health digest | The 15-minute runner script. It writes `health.digest` and wakes the DM only on a problem (AD-12, `ARCHITECTURE-SPINE.md:365`). |
| `FACTORY_RESULT` | The one line the `bmad-build-auto` override prints. It is an echo; the runner reads files, never this line (AD-6, `ARCHITECTURE-SPINE.md:236`). |

## 3. Stories

### Story 4.1: Create and close named Labs

**Status.** `backlog` (`sprint-status.yaml:86-97`, `4-1-create-and-close-named-labs`). Not built: no Lab record is written, there is no Lab folder and no validator session.

**Outcome.** The DM opens a Lab for a work unit with names from the Term Set, and closes it only when it holds no Story.

**Testable statements.**
- On `celestia request lab-create` the runner checks `max_labs` (`CF406`) and that no name was used before in this project (`lab_name_free`, `CF407`) (`epics.md:1235`; `error-codes.md:34-35`; `shared-domain.md:59`; `configuration.md:13`).
- It writes `lab.created` with `lab_id` `lab-<n>`, `work_unit`, `term_set`, `lab_name`, `dev_name`, `validator_name`, `port_base` (`02-factory-records/lab.created.md:25-32`). The writer is the runner; the DM authors the names (D14, `designs/README.md:223`; PRD correction P2, `:257`).
- `port_base` is `4000 + 100·n` and no `n` is reused in a project (`lab.created.md:32`; `designs/README.md:60`; AD-20, `ARCHITECTURE-SPINE.md:522`).
- It creates `.factory/labs/lab-<n>/`, the `work/lab-<n>/validator/` worktree, and the Lab `general` Channel with the Dev Agent, the App Validator and the DM (`epics.md:1236`; AD-8, `ARCHITECTURE-SPINE.md:275`; layout, `06-data-modeling/README.md:76-79`).
- It launches `lab-<n>-validator` through `LaunchSessionCommand`; the App Validator has one session per Lab (`epics.md:1236`; `modules.md:78`; AD-1, `ARCHITECTURE-SPINE.md:113`).
- On `celestia request lab-destroy` with an active or parked Story the answer is `CF405`; otherwise the App Validator stops with `end_reason: lab-destroyed`, `lab.destroyed` is written, and the Lab folder stays (`epics.md:1238-1241`; `error-codes.md:33`; `shared-domain.md:157`; AD-16, `ARCHITECTURE-SPINE.md:447`).
- For v1 the DM runs one or two Labs until the User has tested the first Feature (`epics.md:1243-1244`; `configuration.md:13`).

**Produces.** `lab.created`, `lab.destroyed` in `.factory/labs.jsonl`; the Lab folder; the validator worktree; the Lab `general` Channel; one validator session. **Reads.** `factory.toml` (`max_labs`, `active_term_set`), the Term Set, `labs.jsonl` history.

**Load.** `modules.md:152` (`lab-create`, `lab-destroy`); `02-factory-records/lab.created.md`, `lab.destroyed.md`; `designs/README.md:59-60` (ids), `:223` (D14), `:233-234` (D24, D25); `06-data-modeling/README.md:61-83` (`.factory/` layout); `configuration.md:60-67` (Term Sets); AD-2 fixed ids (`ARCHITECTURE-SPINE.md:150`).

**Refs.** FR-37, FR-7; AD-1, AD-2, AD-8, AD-11, AD-16, AD-20; D14, D24, D25.

**Must NOT.** Do not let the DM write `lab.created`: the record's writer is the runner (AD-11, `ARCHITECTURE-SPINE.md:332-356`). Do not reuse a Lab id or a name (`lab.created.md:26`). Do not delete the Lab folder on destroy (D24, `designs/README.md:233`). Do not refuse a start because `max_labs` is 5 and v1 wants 1–2: that is a run policy, not a check (`configuration.md:13`).

### Story 4.2: Claim the next ready Story

**Status.** `backlog`. Not built: there is no `story` module, no `agent.run.set` handler, no `can_claim`.

**Outcome.** The DM claims Stories in plan order, and the runner refuses a claim that is not safe.

**Testable statements.**
- `celestia run set` with `to: claimed` needs `lab_id` (`03-ingress-api/rpc/agent.run.set.md:15-29`).
- `can_claim` answers yes or a refusing code (`shared-domain.md:49`): the Story is in `factory-plan.yaml` (`CF411`), its work unit has `approved_by`, every `depends_on` Story is `done`, no running Story has overlapping `touches` (`touches_overlap`), budget and plan limits are under 90 % (`CF408`, `CF409`), the Factory is not paused (`CF410`), and no other Lab holds it (`epics.md:1256`; `shared-domain.md:49-50`; `error-codes.md:36-39`).
- Pause is checked before the budget and the plan window: `claim_refusal` answers `CF410`, then `CF408`, then `CF409` (`budget_guard.py:22-34`; `agent.run.set.md:54-56`).
- The rules of a claim live in the canon transitions table, not in the record: `— → claimed` by the DM (`designs/README.md:163`).
- `Run.move` refuses a move outside the canon table (`CF302`) and a writer that does not own the target state (`CF303`) (`shared-domain.md:15`; `agent.run.set.md:51-52`).
- On success it writes one `run.state-changed` with `from: null`, `to: claimed`, `lab_id` and the loop counters (`epics.md:1257`; `02-factory-records/run.state-changed.md:26-34`).
- After the append it sends `DispatchStoryCommand` to `delivery` (`modules.md:283`; `07-sequences/01-claim-and-build.puml:52`).
- Every Story status change also runs `celestia board status`, which the runner executes (D15) (`epics.md:1262-1263`; `agent.board.status.md`; `designs/README.md:224`).
- The plan must pass `plan_problem` first, or the read answers `CF610` and names the fault (`error-codes.md:53`; `shared/domain/rules/plan_check.py:18-60`).

**Produces.** `run.state-changed` (`claimed`). **Reads.** `factory-plan.yaml` through `PlanRepository` (`shared-domain.md:110`), the running Stories' records, `budget.json`, `control.json`.

**Load.** `designs/README.md:158-179` (status transitions); `shared-domain.md:15` (`Run`), `:49-50` (`can_claim`, `touches_overlap`); `03-ingress-api/rpc/agent.run.set.md`; `02-factory-records/run.state-changed.md`; `modules.md:274-294` (`story` module); `budget_guard.py`; `configuration.md:76-113` (fixed limits); AD-11, AD-13, AD-20.

**Refs.** FR-7, FR-31; AD-11, AD-13, AD-16, AD-20; D15.

**Must NOT.** Do not put Story status in `factory-plan.yaml` (`factory-plan.example.yaml:47`). Do not let a Lab Agent claim: only the DM writes `claimed` (AD-11, `ARCHITECTURE-SPINE.md:339`). Do not let `celestia run set` skip `can_claim` on `claimed` (`modules.md:283`). Do not add the `story` records anywhere but `.factory/runs/<story-id>/` (`06-data-modeling/README.md:72`).

### Story 4.3: Dispatch a fresh Dev Agent per Story

**Status.** `backlog`. Not built: no `DispatchStoryUseCase`, no `lab-<n>/story-<id>/` worktree, no dev settings template.

**Outcome.** Each Story gets its own branch, working copy and Dev Agent session, so no Story inherits another Story's context.

**Testable statements.**
- On a `claimed` move the runner runs `DispatchStoryUseCase` (`epics.md:1273-1275`; `modules.md:156`).
- It creates or reuses `work/lab-<n>/story-<id>/` on branch `story/<id>-<slug>` from `origin/staging`, then touches every committed `epic-*-context.md` (`epics.md:1275`; AD-8, `ARCHITECTURE-SPINE.md:272,284`; AD-7 branch list, `:252`).
- A leftover worktree from a crash on another branch moves to `work/.trash/<time>/`, never deleted; a matching branch is reused (`epics.md:1276`; `04-egress-api/git.md:43`; `04-egress-api/README.md:21`).
- The first run's prompt names `bmad-build-auto` with the quick folder and id, or the project epic story id and its `### Story <N>.<M>` section; a later run is dispatched by the existing spec path (`epics.md:1278-1280`; AD-6 table, `ARCHITECTURE-SPINE.md:220-221`).
- It sends `LaunchSessionCommand` for `lab-<n>-dev` with that worktree as `cwd` (`modules.md:78,156`).
- The boot reads the last Handover Note first and moves the run to `building` (`epics.md:1282-1283`; AD-1, `ARCHITECTURE-SPINE.md:113,134`).
- `ReconcileRunsUseCase` re-dispatches a `claimed` Story with no live Dev Agent session on the loop (`epics.md:1285-1286`; `modules.md:155`).
- A Story whose spec is `done` is never dispatched again (`epics.md:1288-1289`; AD-6, `ARCHITECTURE-SPINE.md:238`).
- The session watch no longer skips a Lab Role silently: `refresh_session_status_usecase.py` leaves a non-`SHARED_ROLES` entry alone today, so the runner's re-dispatch is the only recovery (`deferred-work.md:14-15`; `shared-domain.md:16`).

**Produces.** The Story worktree, `worktrees.json` entries, `session.started` for `lab-<n>-dev`. **Reads.** The plan entry, the Story spec path, `staging` head.

**Load.** `modules.md:155-156,163`; AD-8 `:270-288`; AD-6 `:220-221`; `04-egress-api/git.md:43`; `worktrees.jsonc`; `sessions` `LaunchSessionCommand` (`modules.md:78`); `first_prompt.py:4-6`; `shared/domain/rules/record_files.py:79-83` (agent dir).

**Refs.** FR-4, FR-7, FR-30; AD-1, AD-6, AD-7, AD-8, AD-11, AD-20; D25.

**Must NOT.** Do not dispatch from `done` (AD-6, `ARCHITECTURE-SPINE.md:238`). Do not reuse a worktree on another branch: move it to `work/.trash/` (`epics.md:1276`). Do not delete work. Do not touch the User's checkout (AD-8, `ARCHITECTURE-SPINE.md:268`). Do not let a Lab Agent write `factory-plan.yaml` (AD-9, `ARCHITECTURE-SPINE.md:301`).

### Story 4.4: The Dev Agent builds with `bmad-build-auto` and stops at `in-review`

**Status.** `backlog`. Not built: `_bmad/custom/bmad-build-auto.toml` is absent (`_bmad/custom/` holds `config.toml` only); `protected_path.py` does not deny Lab Ticket Tree writes.

**Outcome.** The unattended build ends at `in-review` or `blocked`, never `done`. Only the merge path writes `done`.

**Testable statements.**
- `_bmad/custom/bmad-build-auto.toml` (Protected) has an `on_complete` that flips the final `done` to `in-review` in a second local commit and prints one `FACTORY_RESULT status=… spec=… head=…` line (`epics.md:1299-1301`; AD-6, `ARCHITECTURE-SPINE.md:232`; full file, `research/bmad-flows.md:231-274`).
- Its persistent facts make the run trust the committed epic context, halt `blocked` with `epic context missing` when it is absent or invalid, and ignore `factory-plan.yaml` (`epics.md:1301`; AD-6, `ARCHITECTURE-SPINE.md:233-234`; `research/bmad-flows.md:314`).
- It blanks the `blind-hunter` and `intent-alignment` self-review layers (`epics.md:1302`; AD-21, `ARCHITECTURE-SPINE.md:534`).
- The file is Protected and reaches the repo only by a Proposal PR the User merges (`ARCHITECTURE-SPINE.md:299`; AD-23 Proposal row, `:570`).
- The `factory-dev` skill tells the Dev Agent to write what it understood and what it will build in the Story before coding (NFR-6), to commit with `Factory-Agent` and `Factory-Role` trailers, and to write a Story Handover Note at the end (`epics.md:1304-1305`; `prd.md:498`; `ARCHITECTURE-SPINE.md:605`; `designs/README.md:99`).
- The Protected Files hook denies Lab writes to Ticket Tree files other than the Story's own spec, `epic-*-context.md` included (`epics.md:1306`; AD-9, `ARCHITECTURE-SPINE.md:301`). This closes Gap G13.
- The `FACTORY_RESULT` line is only an echo: the runner reads the spec status, `git status` and `HEAD` (AD-6, `ARCHITECTURE-SPINE.md:236`; `research/bmad-flows.md:92-94`).

**Produces.** The override file, the `factory-dev` skill text, the Lab Ticket Tree deny rule. No `.factory/` record. **Reads.** The story spec, `epics.md` section, the epic context.

**Load.** AD-6 `:231-239`; AD-9 `:299-303`; AD-21 `:533-536`; `research/bmad-flows.md:196-280` (renderer, layers, proposed file); `.claude/skills/bmad-build-auto/`; `skills/factory-dev/SKILL.md`; `protected_path.py:22-52,106-118`.

**Refs.** FR-30, FR-8; NFR-6; AD-6, AD-9, AD-17, AD-21, AD-23.

**Must NOT.** Do not let the Lab write `done` (AD-6, `ARCHITECTURE-SPINE.md:228,238`). Do not let the run compile epic context (AD-6, `:233`). Do not hand-edit `.claude/skills/bmad-*` or `_bmad/` outside `_bmad/custom/` (project Policy). Do not read `factory-plan.yaml` in the build (AD-6, `:234`).

### Story 4.5: Read the build result and open the Story PR

**Status.** `backlog`. Not built: `hook.stop` is not served (`apps/runner_app.py:568-578`), no `ReadBuildResultUseCase`, no `run.build-result` writer.

**Outcome.** The Story's state comes from files, and every built Story becomes a reviewable PR linked to its Story.

**Testable statements.**
- On the Dev Agent `Stop` hook, or on a loop, `ReadBuildResultUseCase` reads the spec frontmatter `status`, `git status` and `HEAD` against `baseline_revision`, then writes `run.build-result` with `status` `in-review` or `blocked` and wakes the DM (`epics.md:1316-1318`; `modules.md:154`; `hooks.md:35`; `02-factory-records/run.build-result.md:25-34`).
- A flip to `in-review` that did not happen counts as `blocked`, with a `reason` (`epics.md:1319`; AD-6, `ARCHITECTURE-SPINE.md:236`).
- Run evidence (`bmad-build-auto-result-*.md`, saved patches) moves to `.factory/runs/<story-id>/` and never enters the PR (`epics.md:1320`; AD-6, `:237`).
- On an `in-review` result the Dev Agent pushes `story/<id>-<slug>` and opens a Story PR to `staging` whose title starts with the Factory Story id and whose body says what was built, what was decided and why, plain summary first (`epics.md:1322-1323`; AD-23 Story row, `:566`; `modules.md:306`; `github.md:29,55,58`).
- The DM rejects a Story PR that adds a second `spec-<epic>-<story>-*` file or touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml` (`epics.md:1325-1326`; AD-6, `:228`).
- When the Dev Agent session ends at `in-review` or `blocked`, the runner writes `session.ended` with `end_reason: story-end` (`epics.md:1328-1329`; AD-1, `:130`; `modules.md:79`).
- `done` never comes from this path: only the merge writes it (`epics.md:1294`; AD-6, `:239`; AD-11, `:345`).
- The run stays at `validating` after validation: the move to `reviewing` belongs to Epic 5's Review Lead (`designs/README.md:168`; AD-11, `:342`).

**Produces.** `run.build-result`, `session.ended` (`story-end`), one Story PR, the evidence files. **Reads.** The story spec, the worktree, `baseline_revision`.

**Load.** `modules.md:154,171`; AD-6 `:236-239`; `02-factory-records/run.build-result.md`; `03-ingress-api/rpc/agent.pr.open.md`; `04-egress-api/github.md:29,57-58` (Open PR); `hooks.md:35`; `guarding` `ReportStopUseCase` (`modules.md:337`).

**Refs.** FR-30, FR-8; AD-6, AD-11, AD-16, AD-23.

**Must NOT.** Do not parse the model's text, including `FACTORY_RESULT` (AD-6, `ARCHITECTURE-SPINE.md:236`). Do not write `done` (`epics.md:1294`). Do not put evidence in the PR (AD-6, `:237`). Do not re-dispatch a `done` spec (AD-6, `:238`).

### Story 4.6: Hide Holdout Scenarios from everyone but the App Validator

**Status.** `backlog`. Not built: `CheckToolUseUseCase` denies Protected writes and `gh` writes only (`runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py:46-52`); no settings template carries a `permissions.deny` rule (`runtime/settings/po.json:11-22`).

**Outcome.** The Dev Agent cannot build to pass the hidden checks.

**Testable statements.**
- Every Role's `--settings` except the App Validator carries `permissions.deny: ["Read(//<abs>/holdouts/**)"]`, with the double slash, for every worktree (`epics.md:1339-1340`; `configuration.md:150`; AD-10, `ARCHITECTURE-SPINE.md:317`). A single slash is silently ignored.
- A `PreToolUse` hook denies a holdout path from a file tool, and a `Bash` command whose `command` text names the path, with `CF203`; it writes a `guard.alert` through the runner and wakes the DM (`epics.md:1342-1343`; `hooks.md:33`; `shared-domain.md:52`; `RULE_HOLDOUT_READ`, `constants/alerts.py:4`; `modules.md:213`; `error-codes.md:20`).
- The hook matches the `Bash` `command` field, never the `description`, and fails closed (`ARCHITECTURE-SPINE.md:319`; `hooks.md:15,48-49`).
- A transcript of a session that read holdout text is never resumed by a non-Validator Role (`epics.md:1345-1346`; AD-10, `:321`).
- The runner refuses any holdout path in a `celestia` command with `CF103` (`ARCHITECTURE-SPINE.md:320`; `holdout_path.py:15-26`).
- The App Validator reads holdouts from its own worktree and reports only `{scenario_id, sha, result}` (`ARCHITECTURE-SPINE.md:322,325`).
- The Role skills and docs state that git history still shows holdouts and that an on-purpose read is forbidden (`epics.md:1348-1349`; AD-10, `:315`).

**Produces.** The deny rule in the settings templates, the holdout branch of `CheckToolUseUseCase`, `guard.alert` (`rule: holdout-read`), one DM wake. **Reads.** The hook input, the settings file, the registry.

**Load.** AD-10 `:309-326`; `hooks.md:20-25,33`; `05-claude-code-integration/settings/dev.settings.json:16-18`; `02-factory-records/guard.alert.md`; `constants/alerts.py:1-8`; `modules.md:213,334`.

**Refs.** FR-9, FR-8; AD-9, AD-10; D9, D13.

**Must NOT.** Do not encrypt or move the holdouts: they stay plain files under `holdouts/` (`ARCHITECTURE-SPINE.md:314`). Do not block the App Validator's own read (`epics.md:1339`). Do not put holdout text in a record, Channel, Wiki, Diary, message or PR (`ARCHITECTURE-SPINE.md:326`). Do not claim the git-history leak is closed (`epics.md:1348-1349`).

### Story 4.7: The App Validator checks the app like a user

**Status.** `backlog`. Not built: `agent.holdout.result` is unserved, no `validator.json` settings template, no validator boot in `skills/factory-validator/SKILL.md`.

**Outcome.** Each PR already works the way the User asked before any reviewer sees it.

**Testable statements.**
- On an `in-review` result at a committed SHA the App Validator moves the run to `validating` (`epics.md:1359-1360`; `designs/README.md:165`; AD-11, `:341`).
- It starts the app with `app_start_command` on a clean checkout of that SHA, with `FACTORY_LAB_PORT_BASE` (`4000 + 100·n`), `FACTORY_LAB_DB` and `FACTORY_LAB_PROJECT` (`lab-<n>`), and the secrets the runner loaded from `app_env_keys` (`epics.md:1361`; `04-egress-api/app-under-test.md:8-10`; `configuration.md:23-24`; AD-22, `:556`).
- It drives the app with the Playwright CLI, `pexpect` or `curl`, as the product sets (`epics.md:1362`; `app-under-test.md:11-13`; AD-15, `:424`).
- It checks every acceptance criterion and runs every Holdout Scenario (`epics.md:1363`).
- Each Holdout run records `celestia holdout result` with `{scenario_id, sha, result}` only: `target` is `story` or `staging`, and `story_id` is absent for a staging run (`epics.md:1365-1366`; `agent.holdout.result.md:17-28`; `modules.md:284`).
- A failed criterion or holdout goes to the Dev Agent in plain words, with no holdout text (`epics.md:1368-1369`; `app-under-test.md:23`).
- When the run ends, traces, video and screenshots in `work/lab-<n>/validator/.runs/<sha>/` are deleted and the app and its containers stop (`epics.md:1371-1372`; `app-under-test.md:15-16`).
- An app that does not start gets one retry, then a Help Request at step `lab` with the start log path (`epics.md:1374-1375`; `app-under-test.md:22`; `designs/README.md:187`).
- A port in the Lab range in use kills only processes in that range, then one retry (`epics.md:1377-1378`; `app-under-test.md:24`).

**Produces.** `run.state-changed` (`validating`), `holdout.result` per Scenario. **Reads.** `factory.toml` (`app_start_command`, `app_env_keys`), `holdouts/`, the Lab worktree.

**Load.** `04-egress-api/app-under-test.md`; AD-10 `:322-326`; AD-20 `:522`; `03-ingress-api/rpc/agent.holdout.result.md`; `02-factory-records/holdout.result.md`; `modules.md:284`; `skills/factory-validator/SKILL.md`.

**Refs.** FR-8, FR-9; AD-10, AD-11, AD-15, AD-20, AD-22.

**Must NOT.** Do not change product code (FR-7, `prd.md:219`). Do not write holdout text anywhere but the result record (`ARCHITECTURE-SPINE.md:326`). Do not run the app from the validator's dirty tree: it is a clean checkout of a committed SHA (`app-under-test.md:8`). Do not leave a process or container running (`:16`).

### Story 4.8: Lab loops, replan and rescue

**Status.** `backlog`. Not built: no loop counter use, no replan path, no rescue Escalation from the DM skill.

**Outcome.** A Story goes round the Lab loop at most 3 times, gets one replan, then reaches the User.

**Testable statements.**
- A re-dispatch after a failed validation or a `blocked` build counts as one Lab loop (`epics.md:1388-1390`; AD-11 `:339-343`; `run.state-changed.md` `lab_loop`).
- The transitions that count it are canon: `building → claimed` and `validating → claimed` (`designs/README.md:167,169`).
- The cap is 3 loops, then one replan, then a rescue Escalation (`epics.md:1395-1396`; `configuration.md:84`; PRD `[ASSUMPTION]`, `prd.md:230`).
- A `blocked` build caused by an intent gap goes to the PO Agent or the Architect Agent on the help ladder, or becomes an Escalation (`epics.md:1392-1393`; `prd.md:149`; `help_ladder.py`; `designs/README.md:192`).
- The rescue Escalation says in plain words what was tried, the options and a recommendation (`epics.md:1396`; FR-17 fields, `designs/README.md:199`; `skills/factory-delivery-manager/SKILL.md:53-65`).
- Deferred work found in a build is dropped with a reason in the DM's Diary, or the DM asks the PO Agent for Stories (`epics.md:1398-1399`; `prd.md:150`; `modules.md:229`).
- A small Story or fix may use a lighter loop that still runs the App Validator and never skips review (`epics.md:1401-1402`; FR-8, `prd.md:231`).

**Produces.** `run.state-changed` moves with `lab_loop`, one `escalation.opened`, Diary entries. **Reads.** `run.build-result`, `holdout.result`, the run's state log.

**Load.** `designs/README.md:158-181` (transitions, caps); AD-20 `:519`; `configuration.md:76-90`; `modules.md:274-294`; `skills/factory-delivery-manager/SKILL.md:33-68`; `03-ingress-api/rpc/agent.escalation.open.md`.

**Refs.** FR-8, FR-30, FR-11; AD-11, AD-12, AD-16, AD-20.

**Must NOT.** Do not loop forever: the cap is 3 loops and one replan (`configuration.md:84`). Do not raise an Escalation the DM can settle itself (`epics.md:1457`). Do not skip the App Validator or a review step in the lighter loop (`epics.md:1402`). Do not reset the loop count on a new Dev Agent session (`shared-domain.md:15`).

### Story 4.9: Park a waiting Story and pull the next

**Status.** `backlog`. Not built: no `parked` move, no resume by spec path.

**Outcome.** One open question never stops the Factory.

**Testable statements.**
- An Escalation on a Story in `claimed`, `building` or `validating` makes the DM move it to `parked`; the worktree stays under `lab-<n>/`, the Dev Agent session ends, and the Lab claims the next ready Story (`epics.md:1412-1413`; `designs/README.md:179`; AD-20, `ARCHITECTURE-SPINE.md:519`).
- The canon also allows `reviewing → parked` (`designs/README.md:179`).
- A Lab that already holds 2 parked Stories claims no more until one resumes (`epics.md:1415-1416`; `configuration.md:86`; AD-20, `:519`).
- A parked Story keeps its worktree, marked in `worktrees.json` (`worktrees.jsonc:15`; AD-8, `:285`).
- When the User answered or the gap closed, the DM moves it back to `claimed` and a new Dev Agent session resumes it by its spec path (`epics.md:1418-1419`; `designs/README.md:175`; AD-6, `:221`).
- A Lab whose work unit is finished stays open while it holds a parked Story (`epics.md:1421-1422`; AD-20, `:519`).
- The session end is `story-end` or `lab-destroyed`; a park ends the Dev Agent session, not the Lab (`ARCHITECTURE-SPINE.md:125,130`).

**Produces.** `run.state-changed` (`parked`, then `claimed`), one `session.ended`. **Reads.** `escalations.jsonl`, the run state, `factory-plan.yaml`.

**Load.** `designs/README.md:158-179`; AD-20 `:519`; `configuration.md:86`; `worktrees.jsonc:8-16`; `modules.md:155` (`ReconcileRunsUseCase`); `run.state-changed.md`.

**Refs.** FR-17, FR-7; AD-1, AD-11, AD-20.

**Must NOT.** Do not destroy the Lab to park a Story (AD-16 `:447`; `CF405`). Do not delete a parked Story's worktree (`worktrees.jsonc:15`). Do not resume a parked Story without a new Dev Agent session (AD-1, `ARCHITECTURE-SPINE.md:113`). Do not count a park as a Lab loop (`Run.cycles`, `shared-domain.md:15`).

### Story 4.10: Shared Agents can see Lab work in progress

**Status.** `backlog`. Not built: no `worktrees.json` writer with `owner`, no `agent.worktree.list` handler.

**Outcome.** The DM, Review Lead, PO, Architect and Operations Director decide from the current state, not a stale one.

**Testable statements.**
- On worktree create, park and remove, and on every loop, the runner updates `.factory/worktrees.json` with owner, Lab, Story, branch, path, HEAD SHA and dirty flag (`epics.md:1432-1433`; AD-8, `:285`; `worktrees.jsonc:1-17`).
- A shared Agent runs `celestia worktree list` and gets that list (`epics.md:1435-1436`; `agent.worktree.list.md:7-34`; `modules.md:286`).
- A Lab Agent is refused with `CF201` (`epics.md:1436`; `agent.worktree.list.md:43`; `error-codes.md:18`).
- A shared Agent's `--settings` allows `Read(//<home>/.celestia/<repo>/work/lab-*/**)`, with the double slash, and never uses `--add-dir` (`epics.md:1438-1439`; AD-8, `:287`; AD-17, `:486`). The templates ship one slash today (`runtime/settings/po.json:20`), which Claude Code ignores.
- The Role skill forbids writing into a Lab worktree (`epics.md:1439`; AD-8, `:286`).
- A Lab Agent's skill tells it to read only its own Lab (`epics.md:1441-1442`; AD-8, `:288`).
- Shared Agents may read uncommitted work; they never write it (`ARCHITECTURE-SPINE.md:286`).

**Produces.** `worktrees.json`, the `agent.worktree.list` answer, the read rule in five settings templates. **Reads.** The registry, each worktree's `HEAD` and `git status`.

**Load.** AD-8 `:263-289`; `06-data-modeling/worktrees.jsonc`, `worktrees.schema.json`, `worktrees.example.json`; `03-ingress-api/rpc/agent.worktree.list.md`; `modules.md:286`; `runtime/settings/*.json:11-22`; `configuration.md:151`.

**Refs.** FR-7, FR-27; AD-8, AD-17.

**Must NOT.** Do not use `--add-dir`: it makes Lab paths writable (`ARCHITECTURE-SPINE.md:287`). Do not let a Lab Agent list another Lab (`agent.worktree.list.md:43`). Do not keep the list only in memory: the file is the record (AD-8, `:285`). Do not write `worktrees.json` from `story`: the runner owns it (AD-11, `:356`).

### Story 4.11: Delivery Manager health check every 15 minutes

**Status.** `backlog`. Not built: `RunHealthDigestUseCase` and the digest script.

**Outcome.** Stuck work is fixed early, without spending tokens when all is fine.

**Testable statements.**
- On a loop where 15 awake minutes have passed since the last digest, the runner runs the digest script and writes `health.digest` (`epics.md:1452-1453`; AD-12, `ARCHITECTURE-SPINE.md:365`; `modules.md:99`; `configuration.md:85`; sleep is skipped, AD-12 `:364`).
- The record carries `ok` and `problems[]` with `check`, `subject` and `detail` (`02-factory-records/health.digest.md:25-30`).
- The checks cover a Lab with no progress (`stuck-lab`), a claim with no live session (`stale-claim`), a Story whose dependency a Blueprint Change PR changed (`dependency-changed`), failing CI on `staging` (`staging-failing`), and health problems from other Stories (`epics.md:1454`; `P_HEALTH.schema.json:25-33`).
- The CI reader is `GitHubApi.check_runs(sha)` (`github_api.py:80`).
- On a problem the DM gets one `inbox.item` and a wake; it fixes what it can, asks the PO for Stories, or opens an Escalation (`epics.md:1456-1457`; `modules.md:99`).
- With no problem, no Agent is woken (`epics.md:1459-1460`).

**Produces.** `health.digest` in `.factory/health.jsonl`, one `inbox.item` and wake on a problem. **Reads.** `runs/` state logs, the registry, `registry/health.json`, CI check runs, `factory-plan.yaml`.

**Load.** AD-12 `:363-366`; `02-factory-records/health.digest.md`, `P_HEALTH.schema.json`; `modules.md:99`; `configuration.md:85`; `shared-domain.md:38,109` (`HealthProblem`); `GitHubApi.check_runs` (`shared-domain.md:123`).

**Refs.** FR-27; AD-12, AD-19; D16.

**Must NOT.** Do not wake an Agent when the digest is clean (`epics.md:1459-1460`). Do not keep a timer in an Agent (AD-12, `:363`). Do not report a problem twice in one digest. Do not treat a text change in the Blueprint as drift before Story 6.6 builds the drift list (`epics.md:1779`; Gap G25).

## 4. Data contracts

### 4.1 `.factory/labs.jsonl` (`lab.created`, `lab.destroyed`)

Path `.factory/labs.jsonl`; class log; writer the runner, on the DM's `lab-create` or `lab-destroy` (`designs/README.md:114`; `modules.md:142`). Schema `02-factory-records/lab.created.schema.json` and `lab.destroyed.schema.json`.

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `lab_id` | string | yes | `lab-<n>`, `n` never reused in a project (`lab.created.md:26`; `designs/README.md:60`). |
| `work_unit` | string | yes | `epic-<N>` or `spec-<slug>` (`lab.created.md:27`). |
| `term_set` | string | yes | The Term Set the names came from (`lab.created.md:28`). |
| `lab_name` | string | yes | The generated Lab name (`lab.created.md:29`). |
| `dev_name` | string | yes | The generated Dev Agent name (`lab.created.md:30`). |
| `validator_name` | string | yes | The generated App Validator name (`lab.created.md:31`). |
| `port_base` | integer | yes | `4000 + 100·n` (`lab.created.md:32`). |

`lab.destroyed` carries `lab_id` and the reason; the Lab folder stays (D24, `designs/README.md:233`).

### 4.2 `.factory/runs/<story-id>/state.jsonl`

Path `.factory/runs/<story-id>/state.jsonl`; class log; writer the Agent that owns the target state, or the runner (`designs/README.md:106-107`; `06-data-modeling/README.md:72`).

`run.state-changed` (`02-factory-records/run.state-changed.md:26-34`):

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `story_id` | string | yes | Factory Story id. |
| `from` | string or null | yes | Previous run state; null for the first claim. |
| `to` | string | yes | `claimed`, `building`, `validating`, `reviewing`, `grading`, `parked`, `merging`, `merged`. |
| `lab_id` | string | yes when `to` is `claimed` | The Lab that holds the Story. |
| `pr` | integer | no | GitHub PR number. |
| `sha` | string | no | The SHA the state is about, from `validating` on. |
| `reason` | string | no | One line. |
| `lab_loop` | integer | no | Lab loops after this move. |
| `review_cycle` | integer | no | Review Cycles after this move. |

`run.build-result` (`02-factory-records/run.build-result.md:25-34`):

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `story_id` | string | yes | Factory Story id. |
| `status` | string | yes | `in-review` or `blocked`. |
| `spec_path` | string | yes | The story spec the runner read. |
| `head` | string | yes | HEAD of the Story worktree. |
| `baseline_revision` | string | yes | The revision HEAD is compared with. |
| `dirty` | boolean | yes | `git status` shows uncommitted changes. |
| `reason` | string | no | Blocked reason, or why the flip is missing. |
| `evidence` | array of refs | no | Moved evidence under `runs/<story-id>/`. |

### 4.3 `.factory/worktrees.json`

Schema `06-data-modeling/worktrees.schema.json`; annotated `worktrees.jsonc`; snapshot; writer the runner, on worktree create, park, remove and every loop (AD-8, `ARCHITECTURE-SPINE.md:285`).

| Field | Type | Required | Meaning |
| --- | --- | --- | --- |
| `updated_at` | string | yes | ISO-8601 UTC of the last update. |
| `worktrees[].path` | string | yes | Absolute path of the worktree. |
| `worktrees[].kind` | string | yes | `staging`, `story`, `validator` or `role` (`worktrees.jsonc:9`). |
| `worktrees[].owner` | string | yes for `story`, `validator`, `role` | The fixed Agent id that writes it (`worktrees.jsonc:10`). |
| `worktrees[].lab_id` | string | yes for `story`, `validator` | Lab slot id. |
| `worktrees[].story_id` | string | yes for `story` | Factory Story id. |
| `worktrees[].branch` | string | yes | Branch name, for example `story/1-2-login-lockout`. |
| `worktrees[].head` | string | yes | HEAD commit SHA. |
| `worktrees[].dirty` | boolean | yes | `git status --porcelain` shows changes. |
| `worktrees[].parked` | boolean | no | A parked Story keeps its worktree (`worktrees.jsonc:15`). |

### 4.4 Records this epic writes or reads

| Record | Path | Writer | Schema | Used by |
| --- | --- | --- | --- | --- |
| `lab.created`, `lab.destroyed` | `labs.jsonl` | runner (`delivery`) | `02-factory-records/lab.created.schema.json` | Story 4.1. Fields in 4.1 above. |
| `run.state-changed` | `runs/<story-id>/state.jsonl` | the writer of the target state | `run.state-changed.schema.json` | Stories 4.2, 4.7, 4.9. Fields in 4.2 above. |
| `run.build-result` | `runs/<story-id>/state.jsonl` | runner (`delivery`) | `run.build-result.schema.json` | Stories 4.5, 4.8. Fields in 4.2 above. |
| `holdout.result` | `runs/<story-id>/holdouts.jsonl`; `grades/staging-holdouts.jsonl` for `target: staging` | App Validator, `celestia holdout result` | `holdout.result.schema.json` | Story 4.7. Fields: `story_id` (absent for staging), `target`, `scenario_id`, `sha`, `result` (`holdout.result.md:25-30`). |
| `health.digest` | `health.jsonl` | runner (`clocks`) | `health.digest.schema.json` | Story 4.11. Fields: `ok`, `problems[]` with `check`, `subject`, `detail` (`health.digest.md:25-30`). |
| `guard.alert` | `alerts.jsonl` | runner, from a hook report | `guard.alert.schema.json` | Story 4.6. A holdout read writes `rule: holdout-read` and wakes the DM (`modules.md:213`). |
| `session.started`, `session.ended` | `<agent-dir>/sessions.jsonl` | runner | `02-factory-records/session.*.schema.json` | Stories 4.1, 4.3, 4.5, 4.9. `end_reason` values at `shared-domain.md:157`. |
| `inbox.item` | `<agent-dir>/inbox.jsonl` | runner | `inbox.item.schema.json` | Stories 4.5, 4.11 (`build-result`, `health`). |
| `escalation.opened` | `escalations.jsonl` | DM | `escalation.opened.schema.json` | Story 4.8 (rescue), Story 4.9 (park trigger). |
| `diary.journal` | `<agent-dir>/diary/entries.jsonl` | the owning Agent | `diary.journal.schema.json` | Story 4.8 (a dropped deferred item keeps its reason). |

All records use the envelope `id`, `time`, `agent`, `kind`, `request_id` (`02-factory-records/_envelope.schema.json`). A second write with the same `request_id` and fields returns the first record; different fields are `CF104`.

## 5. Error and refusal catalogue

Catalogue text is quoted from `designs/01-project-structure/error-codes.md`.

| Code | Status | Catalogue message (short) | Raised by, in this epic |
| --- | --- | --- | --- |
| `CF101` | invalid | "The input does not match the command schema; fix the named field and call again" | `run set` with `to: claimed` and no `lab_id`; `request lab-create` with no `names`; `holdout result` with no `scenario_id`. |
| `CF103` | refused | "Holdout files are not served by Factory commands" | Any command that takes a path or text ref, the App Validator's `holdout result` included (`holdout_path.py:15-26`). |
| `CF104` | invalid | "This request id was used with different input; use a new request id" | Every write in this epic. |
| `CF201` | refused | "Your Role cannot use this command" | `worktree list` from a Lab Agent (Story 4.10); `holdout result` from a non-Validator (`agent.holdout.result.md:47`). |
| `CF202` | refused | "This path is Protected for your Role and PR kind; propose the change through the right PR" | `PreToolUse` on a Lab write to a Ticket Tree file other than its own spec (Story 4.4). |
| `CF203` | refused | "Holdout Scenarios are hidden from your Role" | `PreToolUse` on any non-Validator holdout read (Story 4.6). |
| `CF207` | refused | "This process is not inside a session the Factory runner started" | Every `agent.*` call from an unregistered process tree; a Lab session started outside the runner. |
| `CF301` | failed | "The record file is busy; call again with the same request id" | Every record append: `lab.*`, `run.*`, `holdout.result`, `health.digest`. |
| `CF302` | refused | "This state change is not allowed from the current state" | `celestia run set` for a move outside the canon table (Story 4.2). |
| `CF303` | refused | "Another Agent owns this record or state" | A move whose target state another Role owns (Story 4.2); a Lab that does not hold the Story (Gap G20). |
| `CF304` | refused | "CI and the App Validator have not passed at this SHA" | `run set reviewing` (Epic 5's move; Epic 4 supplies the validation results). |
| `CF405` | refused | "The Lab still holds an active or parked Story" | `request lab-destroy` (Story 4.1). |
| `CF406` | refused | "The Factory already runs the maximum number of Labs" | `request lab-create` over `max_labs` (Story 4.1). |
| `CF407` | refused | "A generated name was used before in this project; generate new names" | `request lab-create` when `lab_name_free` answers no (Story 4.1). |
| `CF408` | refused | "The daily budget is at 90 % or more; no new Story starts today" | `run set claimed` through `can_claim` (Story 4.2). |
| `CF409` | refused | "The plan rate limit is at 90 % or more; wait for the reset" | `run set claimed` through `can_claim` (Story 4.2). |
| `CF410` | refused | "The Factory is paused; finish your current step and wait" | `run set claimed`, and every `celestia request` (Stories 4.1, 4.2). |
| `CF411` | refused | "No Story with this Factory Story id is in `factory-plan.yaml`" | `run set`, `board status`, `request` (Story 4.2). |
| `CF501` | failed | "GitHub did not answer; call again with the same request id" | `pr open`, `issue open`, `check_runs` (Stories 4.5, 4.11). |
| `CF502` | failed | "GitHub refused the call; the message carries GitHub's reason" | `pr open` (Story 4.5), `check_runs` (Story 4.11). |
| `CF503` | failed | "The push was rejected; fetch, rebase and push again" | `celestia push` of `story/<id>-<slug>` (Story 4.5). |
| `CF601` | failed | "The runner does not answer; run the command again in a minute" | The CLI when the control socket is down; hooks spool instead (D13). |
| `CF602` | refused | "A live process already holds this session id" | Launch of a Lab session (Stories 4.1, 4.3, 4.9). |
| `CF603` | refused | "Another live session uses this display name" | A Lab name reused as a live display name (Story 4.1). |
| `CF610` | refused | "`factory-plan.yaml` breaks a rule: …" | The plan read behind `can_claim` (Story 4.2). |
| `CF611` | failed | "That command is not built yet; the message names the command" | Today `agent.run.set`, `agent.holdout.result` and `agent.worktree.list`; each Story removes one (`apps/runner_app.py:568-578`; `execute_request_usecase.py:112-118`). |
| `CF999` | failed | "Unexpected error; the runner log has the detail" | Any unhandled error. |

## 6. Commands and endpoints

Every command is one JSON-RPC call on the runner socket, `celestia <words>` ↔ `agent.<words joined by dots>` (`designs/README.md:130-131`). The caller is bound from the socket peer's process tree; no command takes an identity (`ARCHITECTURE-SPINE.md:145`).

| Command | Method | Caller Role | Request fields | Response `data` | Refusal codes |
| --- | --- | --- | --- | --- | --- |
| `celestia run set` | `agent.run.set` → `SetRunStateUseCase` | DM (`claimed`, `parked`), Dev (`building`), Validator (`validating`), Review Lead (`reviewing`) | `request_id`, `story_id`, `to`, `lab_id` (required for `claimed`), optional `pr`, `sha`, `reason` | `record_id`, `from`, `to` | `CF207`, `CF101`, `CF104`, `CF411`, `CF302`, `CF303`, `CF304`, `CF410`, `CF408`, `CF409`, `CF301`, `CF611` |
| `celestia holdout result` | `agent.holdout.result` → `RecordHoldoutResultUseCase` | App Validator | `request_id`, `target` (`story`, `staging`), `story_id` (required for `story`), `scenario_id`, `sha`, `result` (`pass`, `fail`) | `record_id` | `CF207`, `CF101`, `CF104`, `CF201`, `CF103`, `CF301`, `CF611` |
| `celestia worktree list` | `agent.worktree.list` → `ListWorktreesUseCase` | shared Agents only | optional `lab_id` | `worktrees[]`: `path`, `owner`, optional `lab_id`, `story_id`, `branch`, `head`, `dirty` | `CF207`, `CF201`, `CF611` |
| `celestia request` | `agent.request` → `ExecuteRequestUseCase` | `delivery-manager` | `request_id`, `action` (`lab-create`, `lab-destroy`, …), `lab_id`, `work_unit`, `names{lab,dev,validator}` | `request_record_id`, `state` (`accepted`), optional `outcome`, `code` | `CF207`, `CF101`, `CF104`, `CF201`, `CF410`, `CF411`, `CF601`, `CF301`; then `CF405`, `CF406`, `CF407` inside the Lab actions |
| `celestia push` | `agent.push` → `PushOwnBranchUseCase` | Dev Agent | `request_id`, `branch` | push result | `CF206`, `CF503` (`modules.md:305`) |
| `celestia pr open` | `agent.pr.open` → `OpenPrUseCase` | Dev Agent, `kind: story` | `request_id`, `kind`, `branch`, `title`, `summary`, `body`, `story_id` | `pr`, `url`, `base` | `CF101`, `CF104`, `CF206`, `CF501`, `CF502` |
| `celestia help-request open` | `agent.help-request.open` → `OpenHelpUseCase` | App Validator (start log) | `request_id`, `step`, `blocked`, `tried`, `looked`, `options`, `recommendation` | `record_id` | `CF101`, `CF104`, `CF301` |
| `celestia escalation open` | `agent.escalation.open` → `OpenEscalationUseCase` | DM, Review Lead, Operations Director | `request_id`, `escalation_kind`, `question`, options, `default`, `default_safe`, optional `deadline_hours`, `help_id` | `record_id`, `issue`, `url` | `CF101`, `CF104`, `CF201`, `CF501` |

Notes that bind the call:
- `run set` answers after the record is appended; the dispatch follows in the same call (`modules.md:283`).
- A Lab Agent refuses another Lab's list with `CF201`, and no Lab Role appears in `agent.worktree.list.md:9`.
- `lab-create` needs `lab_id`, `work_unit` and `names`, and `lab-destroy` needs `lab_id` (`agent.request.md:31-37`).
- `request` answers `accepted` before the runner checks anything (AD-16, `ARCHITECTURE-SPINE.md:447`).

## 7. Flows

### 7.1 A Lab claims, dispatches and builds one Story

1. DM reads `factory-plan.yaml` order and `depends_on` (AD-20, `ARCHITECTURE-SPINE.md:521`).
2. DM runs `celestia run set` with `story_id`, `to: claimed`, `lab_id` (`agent.run.set.md:68`).
3. Runner runs `can_claim`: plan membership (`CF411`), `approved_by` on the work unit, dependencies `done`, no `touches` overlap, budget and plan under 90 %, not paused, no other Lab (`epics.md:1256`).
4. It appends `run.state-changed` (`from: null`, `to: claimed`, `lab_id`) and sends `DispatchStoryCommand` (`modules.md:283`).
5. `DispatchStoryUseCase` creates `work/lab-<n>/story-<id>/` on `story/<id>-<slug>` from `origin/staging`, touches every `epic-*-context.md`, and launches `lab-<n>-dev` (`modules.md:156`; AD-8, `ARCHITECTURE-SPINE.md:284`).
6. The Dev Agent boots, reads its Handover Note first, and moves the run to `building` (`epics.md:1282-1283`).
7. It runs `bmad-build-auto`. The override flips `done` to `in-review` in a second commit and echoes one `FACTORY_RESULT` line (`ARCHITECTURE-SPINE.md:232`).
8. On `Stop`, `ReadBuildResultUseCase` reads the spec status, `git status` and `HEAD` against `baseline_revision`, writes `run.build-result`, moves the evidence, and wakes the DM (`modules.md:154`).
9. The Dev Agent pushes and opens the Story PR; the runner writes `session.ended` (`story-end`) (`epics.md:1322-1329`).
10. The run stays `validating`. Epic 5's Review Lead moves it to `reviewing` (`designs/README.md:168`).

### 7.2 Create and close a Lab

1. The DM generates a Lab name and two member names with `lab_naming_prompt` (`configuration.md:65`; D14, `designs/README.md:223`).
2. DM runs `celestia request lab-create` with `lab_id`, `work_unit` and `names` (`agent.request.md:33`).
3. Runner checks `CF410`, `max_labs` (`CF406`) and `lab_name_free` (`CF407`) (`epics.md:1235`).
4. It writes `lab.created`, creates `.factory/labs/lab-<n>/`, the validator worktree and the Lab `general` Channel, then launches `lab-<n>-validator` (`epics.md:1236`).
5. On `lab-destroy` it refuses with `CF405` while an active or parked Story remains (`epics.md:1238-1240`).
6. Otherwise the App Validator stops with `lab-destroyed`, `lab.destroyed` is written, and the folder stays (`epics.md:1241`; D24).

### 7.3 The App Validator checks the app

1. The run is `validating` at a committed SHA (`designs/README.md:165`).
2. The validator starts the app from a clean checkout with `app_start_command`, `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB`, `FACTORY_LAB_PROJECT` and the `app_env_keys` secrets (`app-under-test.md:8-10`).
3. It drives the app with the Playwright CLI, `pexpect` or `curl` (`app-under-test.md:11-13`).
4. It checks each acceptance criterion and runs each Holdout Scenario (`epics.md:1363`).
5. Each Scenario writes one `holdout.result` with `{scenario_id, sha, result}` (`epics.md:1365-1366`).
6. A failure goes to the Dev Agent in plain words, with no holdout text (`app-under-test.md:23`).
7. It deletes `.runs/<sha>/` output and stops the app and its containers (`app-under-test.md:15-16`).
8. On a failed validation the DM re-dispatches: `validating → claimed`, one Lab loop (`designs/README.md:169`).

### 7.4 Park and pull

1. An Escalation opens on a Story in `claimed`, `building` or `validating` (`epics.md:1412`).
2. DM moves it to `parked`; the worktree stays under `lab-<n>/` and the Dev Agent session ends (`designs/README.md:179`; AD-20, `ARCHITECTURE-SPINE.md:519`).
3. The Lab claims the next ready Story. At 2 parked Stories it claims no more (`epics.md:1415-1416`).
4. The User answers, or the gap closes. DM moves it to `claimed`, and a new Dev Agent session resumes it by its spec path (`epics.md:1418-1419`).
5. A Lab whose unit is finished stays open while a parked Story remains (`epics.md:1421-1422`).

### 7.5 The 15-minute health digest

1. The loop checks awake time since the last digest, sleep intervals skipped (`configuration.md:85`; AD-12, `ARCHITECTURE-SPINE.md:364`).
2. It runs the digest script and writes `health.digest` (`modules.md:99`).
3. It reads: `runs/` state logs (stuck Labs, stale claims), the drift list (dependency changed), `GitHubApi.check_runs(staging)` (failing CI), `registry/health.json` (open problems) (`epics.md:1454`).
4. On a problem it writes one `inbox.item` to the DM and wakes it; it does not wake an Agent when clean (`epics.md:1456-1460`).

## 8. Decisions that bind this epic

- **AD-1** — "The App Validator has one session per Lab. The Dev Agent gets a new session for each Story, with its working directory set to that Story's worktree. At the end of each Story session it writes a Handover Note, which the next Story session reads first (Boot). That session ends when the Story reaches `in-review` or `blocked`, or is parked." (`ARCHITECTURE-SPINE.md:113`)
- **AD-1** — A `SessionStart` hook ends any session that lacks the Factory settings marker; a resume keeps no guard by itself (`:128`). Every session id holds one process, through `factory-exec` (`:129`).
- **AD-2** — Fixed ids: "`lab-<n>-dev` keeps one fixed id across its per-Story sessions" (`:150`). Identity is bound by the peer's process tree; no command takes an identity (`:144-145`).
- **AD-4** — The only copy of `.factory/` is `gate/state/` on `factory/state`; a Lab folder is part of it and never merges to `staging` (`:171-173`).
- **AD-5** — Writers use `celestia` commands; the runner is the only writer and committer of `.factory/` (`:181-203`).
- **AD-6** — "A Lab run ends at `in-review` or `blocked`. A Story PR never touches `sprint-status.yaml`, `epics.md`, epic context or `factory-plan.yaml`." (`:228`)
- **AD-6** — Run result: "The runner reads the result from the spec frontmatter `status`, `git status` and `HEAD` against `baseline_revision` in the Story worktree. … The `FACTORY_RESULT` line is only an echo. The runner never parses model text." (`:236`)
- **AD-6** — "Run evidence files … go to `.factory/runs/<story-id>/`. The runner moves them there. They never enter a Story PR." (`:237`)
- **AD-6** — "The Factory never re-dispatches a `done` spec" (`:238`).
- **AD-7** — Branches: `story/<id>-<slug>`, `setup/<slug>`; no deletion (`:252-257`). The runner merges `main` into `staging`, not a Lab (`:260`).
- **AD-8** — `lab-<n>/story-<id>/` and `lab-<n>/validator/` are the session working directories (`:272-275`).
- **AD-8** — "After it creates a worktree, the runner touches the committed `epic-*-context.md` files, so BMAD's file-time check sees them as current" (`:284`).
- **AD-8** — `worktrees.json` holds owner, Lab, Story, branch, path, HEAD SHA and dirty flag, updated on create, park, remove and every loop (`:285`).
- **AD-8** — Shared Agents "may **read** every Lab worktree, including uncommitted work … They never write to it." Read access is `Read(//<home>/.celestia/<repo>/work/lab-*/**)`, never `--add-dir` (`:286-287`).
- **AD-9** — "The Protected Files hook denies Lab `Write` and `Edit` calls on every Ticket Tree file except the Story's own spec, `epic-*-context.md` included" (`:301`).
- **AD-10** — Guards: the deny rule `Read(//<abs>/holdouts/**)`; `PreToolUse` matches `Bash` `command`, denies, logs, alerts, fails closed; the runner refuses a holdout path in a command; a transcript with holdout text is never resumed by a non-Validator (`:317-321`).
- **AD-10** — The App Validator reads holdouts from its own worktree, runs them in every Lab loop, and reports `{scenario_id, sha, pass|fail}` (`:322-325`).
- **AD-11** — Run state owners: `claimed`, `parked` → DM; `building` → Dev Agent; `validating` → App Validator; `reviewing` → Review Lead; `grading`, `merging`, `merged` → runner (`:339-343`).
- **AD-11** — Holdout results → App Validator; `worktrees.json` → runner; Story status up to `in-review`/`blocked` → Dev Agent (`:338,350,356`).
- **AD-12** — "Every 15 minutes, the runner runs the health digest script. It wakes the Delivery Manager only when the digest finds a problem" (`:365`). Clocks skip logged sleep (`:364`).
- **AD-13** — At 90 % of the daily budget or of either plan window the runner refuses new claims (`CF408`, `CF409`); at 100 % it tells every Agent to finish its current step and wait (`:391-392`). `budget_guard.claim_refusal` answers in the design's order (`budget_guard.py:24-32`).
- **AD-16** — "A Lab is destroyed only when it has no active or parked Story" (`:447`). The runner never executes product code (`:448`).
- **AD-18** — The Quality Contract runs in CI on every PR SHA ([ASSUMPTION], `:494-502`). CI runs it; no Agent and no Lab does.
- **AD-20** — "Park and pull … A Lab holds at most 2 parked Stories. A Lab lives for one work unit (AD-1) and stays open while it holds a parked Story" (`:519`).
- **AD-20** — "Stories with overlapping `touches` globs never run at the same time." (`:521`)
- **AD-20** — "Each Lab gets its own port range (`4000 + 100·n`), database name and container project name, `lab-<n>`." (`:522`)
- **AD-20** — "After each merge to `staging`, the Delivery Manager asks an idle App Validator to run all Holdout Scenarios on the new `staging` SHA." (`:523`; Epic 5 Story 5.9)
- **AD-21** — "The review starts only after CI is green and the App Validator has passed for that SHA." (`:530`)
- **AD-22** — `factory.toml` holds `max_labs`, `active_term_set`, `app_start_command` and `app_env_keys` (`:544-548`). The app secrets are passed only into the app under test (`:556`).
- **AD-23** — Story row: the Dev Agent writes everything except Protected globs and other Ticket Tree files, and its own Story spec; target `staging`; merged by the gate (`:566`).
- **D14** — "The DM generates Lab names and passes them in `celestia request lab-create`; the runner writes `lab.created` with them." (`designs/README.md:223`)
- **D15** — "`celestia board status` is executed by the runner, like every board write" (`:224`).
- **D24** — One folder per Lab holds its Channels and its Lab Wiki; the folder is kept after the Lab closes (`:233`).
- **D25** — A Lab Agent's folder is `.factory/labs/<lab-id>/agents/<agent-id>/` (`:234`).
- **D28** — A not-set `app_start_command` never refuses the start; the PO plans a `kind: setup` Story (`:237`). The App Validator fails its start until that Story merges.

## 9. Cross-Story dependencies

| Story | Needs | Gives |
| --- | --- | --- |
| 4.1 | Epic 1 `sessions` launch and registry; Epic 2 `talk` Channel writer (`channel.created`); Term Set config; `labs.jsonl` reader. | Lab ids, names, `port_base`, the Lab folder, the validator worktree and session. Every later Story needs a Lab. |
| 4.2 | 4.1 (`lab_id`); Epic 3 plan and `approved_by`; `budget_guard`; `control.json`. | `claimed` and `can_claim`; the dispatch trigger; the `story` module. |
| 4.3 | 4.2 (a `claimed` move); `GitApi.worktree_add`; `LaunchSessionCommand`. | The Story worktree, the Dev Agent session, `worktrees.json` entries, re-dispatch on crash. |
| 4.4 | Nothing inside the epic: `_bmad/custom/` and `skills/factory-dev/` only. | The `in-review` flip, the `blocked` halt, the Lab Ticket Tree deny (G13), the dev commit rules. |
| 4.5 | 4.3 (worktree and session); 4.4 (a build that flips to `in-review`); `hook.stop`; `github_writes` `pr open`. | `run.build-result`, the Story PR, `session.ended` (`story-end`), the evidence move. |
| 4.6 | 4.3 (dev settings template) and 4.1 (validator template) so the deny list has five files to change. | The deny rule, `CF203`, `guard.alert` (`holdout-read`), the DM wake. Story 3.7's PO draft becomes write-only. |
| 4.7 | 4.1 (validator session and worktree); 4.5 (an `in-review` result at a SHA); 4.6 (only the Validator may read). | `validating`, `holdout.result` per Scenario, the app-start proof for readiness. |
| 4.8 | 4.5 and 4.7 (a failure to loop on); `help` and `escalation` (Epic 2). | Loop counting, the replan, the rescue Escalation, the deferred-work route. |
| 4.9 | 4.2 (claim and re-claim); 4.5 (a result); `escalation.opened` (Epic 2). | `parked`, the 2-parked cap, resume by spec path. |
| 4.10 | 4.3 (Story worktrees); 4.1 (validator worktree); `worktrees.json`. | The list, the five settings read rules, the Lab-read boundary. |
| 4.11 | 4.2 (claims), 4.5 and 4.9 (progress and parks), 4.1 (Labs); `GitHubApi.check_runs`; `registry/health.json`. | The digest, one DM wake, the early-warning path. |

Consumers outside this epic:
- **Epic 5** — Story 5.2's Review Lead moves `validating → reviewing`; Story 5.6 grades from the App Validator results; Story 5.9 runs the Holdout Scenarios on each new `staging` SHA and reads them in the Readiness Grade (`epics.md:1652`; AD-20, `:523`). Story 5.1's CI supplies `CF304`'s CI half.
- **Epic 6** — Story 6.6 builds the drift list that Story 4.11's `dependency-changed` check reads (`epics.md:1779`); Story 6.4 restarts the DM and the Review Lead at an Epic end (`epics.md:1734`); Story 6.2 adds a `fix` Story through a Plan PR (`epics.md:1699`).
- **Epic 7** — Story 7.1 reads `cost.summary` per Story (`epics.md:1795`); Story 7.4 reads Lab session logs, which the App Validator's runs feed (`epics.md:1854`).
- **From Epic 1** — runner, timers, `sessions`, registry, `worktrees.json` writer path, config, `guarding`.
- **From Epic 2** — help ladder, Escalations, Decision Records, Channels, Diary, Handover Note.
- **From Epic 3** — `factory-plan.yaml`, `PlanRepository`, `approved_by`, board status.

**Epic 4's exit state.** A Story this epic builds and validates stays at run state `validating` with spec status `in-review` and an open Story PR. Epic 5's Review Lead owns `validating → reviewing` (`designs/README.md:168`; AD-11, `ARCHITECTURE-SPINE.md:342`). No Epic 4 Story merges a Story PR.

## 10. Known design gaps

### Open

**G13 — The Protected Files hook does not enforce the Lab Ticket Tree rule.** AD-9 states the rule (`ARCHITECTURE-SPINE.md:301`), and the code does not: `may_write` answers True for any path outside `PROTECTED` before it reads the Role row (`protected_path.py:116-117`), so a Lab reaches `epic-*-context.md` and every spec. Story 3.2 recorded the PO side (`deferred-work.md:89-91`). **Closes at Story 4.4**, whose AC names this hook rule (`epics.md:1306`); it blocks nothing else. Open detail: the rule needs the Lab's Story id to allow its own spec, and no input names it (`shared-domain.md:51`); the branch `story/<id>-<slug>` carries it (AD-7, `ARCHITECTURE-SPINE.md:252`).

**G19 — A Lab `general` Channel with the DM cannot exist under D24.** `epics.md:1236` gives the Lab `general` Channel the Dev Agent, the App Validator and the DM. D24 defines a Lab Channel as one where "every member in that Lab" (`designs/README.md:233`; spine Conventions, `ARCHITECTURE-SPINE.md:602`), and the layout repeats it (`06-data-modeling/README.md:78`). `channel.name_problem` refuses the name when one member is shared (`channel.py:60-78`), and the record catalog gives `channel.created` to the runner only "for the sender's `celestia channel post`" (`designs/README.md:102`), which no Lab create is. **Blocks build (Story 4.1).** Smallest correction: one clause in D24 and `ARCHITECTURE-SPINE.md:602` that a Lab Channel may carry the DM as an extra member while every Lab member belongs to that Lab, plus one clause in the catalog that the runner writes the Lab's `general` header when it creates the Lab.

**G20 — The claim checks have no refusing code and no canon row.** `can_claim` "answers `yes` or the refusing code" (`shared-domain.md:49`), and `epics.md:1256` lists seven checks. The catalogue names a code for three of them only: `CF411`, `CF408`, `CF409`, `CF410` (`error-codes.md:36-39`). The plan check, `approved_by`, an unfinished dependency, an overlapping `touches` list and another Lab holding the Story have no code. The canon claim row lists only dependencies, `touches`, budget and plan limits (`designs/README.md:163`), so `approved_by`, plan membership and the other-Lab rule have no design carrier. `agent.run.set.md:45-58` lists no code for them either. **Blocks build (Story 4.2).** Smallest correction: one row in `designs/README.md` beside `:163` that names every check in order, and one code in `error-codes.md` (for example `CF413` `STORY_NOT_READY`, "This Story is not ready to start; the message names the failed check"), added to the `agent.run.set` error table.

**G21 — `can_claim` has no Story statuses as input.** The input list is "Story, plan, running Stories, budget, plan limits, `paused`" (`shared-domain.md:49`), but `epics.md:1256` requires "every `depends_on` Story is `done`". `done` is a BMAD story status (`shared-domain.md:151`), and `factory-plan.yaml` carries no status (`factory-plan.example.yaml:47`). Nothing names the reader. **Blocks build (Story 4.2).** Smallest correction: add "each dependency's story status, from the spec frontmatter and `sprint-status.yaml` through `PlanRepository`" to the `can_claim` input list at `shared-domain.md:49`.

**G22 — `baseline_revision` has no writer.** `ReadBuildResultUseCase` compares `HEAD` with `baseline_revision` (`epics.md:1317`; AD-6, `ARCHITECTURE-SPINE.md:236`), and `run.build-result` requires the field (`02-factory-records/run.build-result.md:30`). No record carries it at dispatch time: `run.state-changed` has an optional `sha` "from `validating` on" (`run.state-changed.md:31`), and `worktrees.json.head` moves on every loop (`worktrees.jsonc:13`). **Blocks build (Story 4.5).** Smallest correction: require `run.state-changed.sha` on the `claimed` move, holding the `origin/staging` commit the worktree started from, and widen the field's description in `run.state-changed.md:31`.

**G23 — The holdout-read transcript rule has no carrier.** `epics.md:1345-1346` and AD-10 (`ARCHITECTURE-SPINE.md:321`) say a transcript that read holdout text is never resumed by a non-Validator Role. Nothing records that a session read holdout text: the registry entry has `story_id` and no holdout flag (`06-data-modeling/registry-sessions.schema.json`), and `relaunch.py:24` resumes a session without a check. **Blocks build (Story 4.6).** Smallest correction: one boolean on the registry session entry (`holdout_read`), set by `hook.alert` with `rule: holdout-read`, and one check in the relaunch path.

**G24 — `health.digest` has no `check` value for another Story's health problem.** `epics.md:1454` asks the digest to carry "health problems recorded by other stories". The `check` enum closes the list to `stuck-lab`, `stale-claim`, `dependency-changed`, `staging-failing`, `blocked-session`, `hung-session` (`P_HEALTH.schema.json:25-33`; `health.digest.md:28`). `registry/health.json` problems such as `board:sync` or `sync:main-staging` fit none. **Blocks build (Story 4.11).** Smallest correction: add `health-problem` to the enum in `P_HEALTH.schema.json` and to the field table in `health.digest.md:28`.

**G25 — `dependency-changed` reads a list Story 6.6 owns.** Story 4.11 must report "Stories whose dependencies a Blueprint Change PR changed" (`epics.md:1454`), but AD-19's listing is Story 6.6's (`epics.md:1779`), and the `main` → `staging` sync builds no drift list (`modules.md:165`). **Record only; the check waits on Epic 6.** Smallest correction: one clause in `modules.md:99` and `health.digest.md` that `dependency-changed` answers empty until Story 6.6 lands, so Story 4.11 builds the other four checks now.

**G26 — `agent.request` requires `work_unit` on every merge.** The conditional rules say "When `action` is `merge`: `work_unit` required" (`agent.request.md:37`), while Epic 3's merge takes `work_unit` only for a Plan PR (`epics.md:1133`; `modules.md:150`) and a Story PR merge names `story_id` instead (`agent.request.md:7`). **Record only for Epic 4; blocks Epic 5.** Smallest correction: make it conditional on the PR head branch, "When `action` is `merge` and the branch is `plan/*`: `work_unit` required; otherwise `story_id`".

**G27 — The claim refusal order disagrees.** `epics.md:1256` lists budget and plan limits before "the Factory is not paused", so `CF408`/`CF409` would answer before `CF410`. The RPC error table and the built rule answer `CF410` first (`agent.run.set.md:54-56`; `budget_guard.py:24-32`). **Record only.** Smallest correction: reorder the clause at `epics.md:1256` to match `budget_guard`, which Story 1.14's test already pins.

**G28 — The dispatch prompt has no carrier.** AD-6 fixes its content (`ARCHITECTURE-SPINE.md:220-221`) and `modules.md:156` says `DispatchStoryUseCase` sends it, but no document holds its text and `first_prompt(role)` builds only "Load the factory-<role> skill and follow its boot read order." (`first_prompt.py:4-6`). **Record only.** Smallest correction: one sentence in AD-6 or in `05-claude-code-integration/` that the first prompt holds both lines, Role skill first.

**G29 — `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB` and `FACTORY_LAB_PROJECT` have no setter.** `app-under-test.md:9` says they are "passed as" these values, and the AC repeats it (`epics.md:1361`), but the "Environment variables set in every Agent session" table names none (`configuration.md:119-134`). **Record only.** Smallest correction: one sentence in `app-under-test.md:9`, or three rows in `configuration.md`, naming the runner's launch environment for `lab-<n>-validator` as the writer.

**G30 — `worktree list` states two different refusals.** The AC says "Lab Agents are refused with `CF201`" (`epics.md:1436`); the contract says "Lab Agents cannot list other Labs" (`agent.worktree.list.md:43`), which allows a Lab to list its own. **Record only.** Smallest correction: reword `agent.worktree.list.md:43` to "every Lab Agent is refused".

**G31 — "Links the Story's GitHub issue" has no body rule.** `epics.md:1323` asks the Story PR to link the Story's issue. `OpenPrUseCase` builds the body as `summary` + blank line + `body` + marker (`github.md:58`; `modules.md:306`), and no document names a closing or reference keyword. **Record only.** Smallest correction: one clause on the `github.md:58` body row that `pr open` for `kind: story` appends `Story: #<issue>`.

**G32 — The shared read rule ships one slash, and AD-8 needs two.** AD-8: "`Read(//<home>/.celestia/<repo>/work/lab-*/**)` (double slash; a single slash is silently ignored)" (`ARCHITECTURE-SPINE.md:287`). All five templates carry `Read(/{{home}}/work/lab-*/**)` (`runtime/settings/po.json:20` and the four others). **Code finding; Story 4.10's AC already requires the double slash.** Smallest correction: fix the five templates in Story 4.10 and add a test that the rendered rule starts `Read(//`.

### Closed

**G15 — `touches` may be empty.** Closed in the design and the schema before this epic: `factory-plan.schema.json:85-91` now has `"minItems": 1`, and `shared-domain.md:50` says "`touches` holds at least one glob: a docs-only Story names the document it writes, never an empty list". What remains is code: no `touches_overlap` rule or claim caller exists yet (Story 4.2).

**G18 — The `SyncStagingCommand` drift list has no named carrier.** Closed in the design by the Epic 3 correct-course: the handler row now says "It writes no `done` commit and builds no drift list: … the Blueprint drift list is Story 6.6's" (`modules.md:165`). The register entry `RETRO-3-03` still reads open (`sprint-status.yaml:201`), although the correction landed at `6fc8008`.

**Epic 3 deferred items closed by the same commit.** `blueprint_refs[].doc` now has a pattern limited to the planning folder (`factory-plan.schema.json:118-121`), which closes `deferred-work.md:83-85`. `06-data-modeling/README.md:48-53` now names the BMAD skill that writes each project-flow file, which closes `deferred-work.md:92-94`.

### Deferred register items Epic 4 owns

| Item | Register line | Closes at |
| --- | --- | --- |
| A Lab Role's session is skipped, not resumed: its worktree is not `work/<role>`. | `deferred-work.md:14-15` | Story 4.3 (dispatch and recovery), Story 4.9 (resume by spec path). |
| The pause gate `CF410` has no reader: the claim path is Story 4.2's. | `:29-30` | Story 4.2. |
| The claim guard `CF408`/`CF409` has no caller until Story 4.2. | `:47-48` | Story 4.2. |
| The Story-end notice has a text but no sender. | `:72-73` | Story 4.5 (`session.ended`, `story-end`). |
| The two Gold readiness checks answer no. | `:96-97` | Story 4.7 writes the holdout results; Story 5.9 runs them on `staging` and grades. |
| Remove the three closed entries at `deferred-work.md:80-88` and add Gap G15 as its own entry. | `:80-88` (owner: Epic 4 Story 4.1) | Story 4.1. Note: G15 is closed (`factory-plan.schema.json:85-91`), so the entry becomes a closed line, not an open one. |
| Give Epic 3's specs `deferred:` frontmatter, or name their prose sections at `deferred-work.md:3-4`. | `:3-4` (owner: Epic 4 Story 4.1) | Story 4.1. |
| A session whose cwd is a subdirectory is refused on paths it should be allowed to write. | `:119-121` | Story 4.3 touches the worktree root; the register names no owner. |

## 11. Definition of done for the epic

- [ ] `lab.created` writes a fresh `lab-<n>`, the three generated names and `port_base` `4000 + 100·n`; `max_labs` is `CF406`, a used name is `CF407`, and a second create with one `request_id` adds nothing.
- [ ] `request lab-destroy` answers `CF405` while a Story is active or parked; otherwise the validator stops `lab-destroyed`, `lab.destroyed` is written, and the Lab folder stays.
- [ ] `run set claimed` runs every `can_claim` check and refuses with a named code: plan membership, `approved_by`, dependency `done`, `touches` overlap, `CF408`, `CF409`, `CF410`, another Lab.
- [ ] `run set` refuses a move outside the canon table with `CF302` and a foreign writer with `CF303`, and writes one `run.state-changed` per accepted move.
- [ ] A `claimed` Story gets `work/lab-<n>/story-<id>/` on `story/<id>-<slug>` from `origin/staging`, every `epic-*-context.md` is touched, and `lab-<n>-dev` starts on it.
- [ ] A leftover worktree on another branch moves to `work/.trash/<time>/`; nothing is deleted.
- [ ] A `done` spec is never dispatched, and a `claimed` Story with no live Dev Agent is re-dispatched on the loop.
- [ ] `_bmad/custom/bmad-build-auto.toml` flips `done` to `in-review` in a second commit, prints one `FACTORY_RESULT` line, halts `blocked` with `epic context missing`, ignores `factory-plan.yaml`, and blanks the two self-review layers.
- [ ] The Protected Files hook denies a Lab write to `epic-*-context.md` and to another Story's spec with `CF202`, and allows its own spec.
- [ ] `run.build-result` comes from the spec status, `git status` and `HEAD` against `baseline_revision`; a missing flip is `blocked`; the evidence files move to `runs/<story-id>/`.
- [ ] The Dev Agent pushes and opens a Story PR to `staging` whose title starts with the Story id; the runner writes `session.ended` (`story-end`).
- [ ] Every Role's `--settings` except the Validator carries `Read(//<abs>/holdouts/**)`; a non-Validator holdout read or a `Bash` command naming the path is `CF203`, with one `guard.alert` and one DM wake.
- [ ] A session that read holdout text is never resumed by a non-Validator Role.
- [ ] The App Validator moves the run to `validating`, starts the app from a clean SHA with its Lab environment, checks the criteria and the Scenarios, records `holdout.result` per Scenario, and deletes its run output.
- [ ] A failed validation or a `blocked` build counts one Lab loop; 3 loops get one replan, then one rescue Escalation that names what was tried, the options and a recommendation.
- [ ] A Story with an open Escalation is `parked`, keeps its worktree, ends its Dev Agent session, and the Lab claims the next Story; at 2 parked Stories it claims no more; the User's answer returns it to `claimed` and a new session resumes it by its spec path.
- [ ] `worktrees.json` carries owner, Lab, Story, branch, path, head and dirty on every create, park, remove and loop; a shared Agent reads it with `celestia worktree list`, and a Lab Agent is refused with `CF201`.
- [ ] A shared Agent's `--settings` allows `Read(//<home>/.celestia/<repo>/work/lab-*/**)` and no `--add-dir` appears in the launch.
- [ ] `health.digest` runs every 15 awake minutes, carries the five checks, wakes the DM on a problem and wakes nobody when clean.
- [ ] `ruff format --check`, `ruff check`, `pytest` and the installer tests pass for all of Stories 4.1–4.11.
- [ ] Each done Story has a UAT case in `tests/uat/testcases/`, run on the VM, with the result in its spec's `## Verification`; a Story with no user-visible surface records that instead.
