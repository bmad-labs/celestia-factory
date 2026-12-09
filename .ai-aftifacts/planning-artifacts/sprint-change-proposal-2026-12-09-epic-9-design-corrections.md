# Sprint Change Proposal — Epic 9 design corrections

Date: 2026-12-09
Epic: 9 (reliability)
Status: proposed. No file listed here is edited.
Scope: design package only. No PRD, spine, or intent change is proposed.

Evidence base: `baafb5dd` (`feat/epic-9-reliability`) for R1-R10. R11-R14 read the RETRO-9-05 journey
run `tests/uat/run/2026-12-10-01/`, whose source is `6c8cfe5e`. The current `story/9-27` worktree does
not yet carry the 9.26 and 9.28 code, so every code citation below reads `baafb5dd`. Design paths are
under `designs/` =
`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`.

Intent check: the proposal serves the intent goal — the Factory reports each finished feature and asks
the User only when documents and the team cannot answer — and contradicts nothing in
`intent/ai-software-factory/intent.md`.

Tiers: 11 `detail`, 3 `approval` (R10, R11, R14). Tier `detail` edits a design artifact. Tier `approval`
asks the User a question and edits nothing.

---

## 1. Issue summary

Epic 9 changed five behaviors after the design package was written:

- Story 9.21 deleted the dispatch-refusal reader but kept its setting.
- Story 9.25 stopped flagging the project's own `uv.lock` root.
- Story 9.26 added `CF202` and `CF604` to `celestia push` on a `setup/` branch.
- Story 9.27 made both hooks read `FACTORY_WORKTREE`.
- Story 9.28 made metering open and close the login Escalation.

The code is correct for each Story. The design package still describes the older behavior. Nine rows
below give the exact edit. One question (R10) needs the User.

The RETRO-9-05 journey run passed and left four Low findings that do not change a journey result. They
add four rows: R11 to R14. R11 and R14 ask the User; R12 and R13 edit an artifact. None blocks a merge.

## 2. Impact analysis

- **Epic scope:** unchanged. No Epic 9 Story is added, removed, or resequenced. R14 needs a new Story
  after 9.28 for the readiness defect.
- **Stories:** unchanged. Story 9.24 remains built to unit scope until the User answers R10. R13 needs a
  Story for its code change.
- **Artifacts:** two render sources (`03-ingress-api/_api.json`, `02-factory-records/P_BUILD_RESULT.schema.json`)
  and these documents: `error-codes.md`, `configuration.md`, `obligations.md`, `shared-domain.md`,
  `modules.md`, the `01-project-structure/README.md` map cell in R9, `02-factory-records/grade.readiness.md`
  (R14), and the `factory-delivery-manager` and `factory-review-lead` skills (R11 to R13).
- **Tests:** no test breaks. Several tests already pin the new behavior and will refute the old design
  text if a reader trusts the design over the code. R13 and R14 change tests.
- **Technical:** R9 needs one small code change: one internal command in `help`, sent by `metering`. R13
  removes a second ask from the grade path. R14 changes the readiness loop. Every other row is a
  document or skill edit.

## 3. Recommended approach

Direct adjustment. Apply R1-R9, and R12-R13 after approval. Put R10, R11 and R14 to the User as approval
questions. No rollback and no MVP change: every row records behavior already merged, a run finding, or a
Story already approved.

## 4. Detailed change proposals

### R1 — `agent.push` lists two refusals it does not declare

- **tier:** detail
- **Boundary:** `ARCHITECTURE-SPINE.md` AD-23, Setup row: “The setup PR carries product files only,
  never a Ticket Tree file.” AD-7 gives `main` the same protection. `03-ingress-api/` is the call
  contract (`03-ingress-api/README.md` “Failure” row).
- **Evidence:** `03-ingress-api/_api.json:3664-3693`; `push_own_branch_usecase.py:57-58,86-112` at
  `baafb5dd`; `review-9-26-blind-r1.md:61-71` (M2).
- **OLD:** the complete current list, `_api.json:3664-3694`, exact:
  ```json
      "errors": [
        [
          "CF207",
          "The caller is not inside a session the runner started"
        ],
        [
          "CF101",
          "Input does not match the schema"
        ],
        [
          "CF104",
          "Request id reused with other input"
        ],
        [
          "CF206",
          "Not your branch"
        ],
        [
          "CF503",
          "Push rejected"
        ],
        [
          "CF501",
          "GitHub did not answer"
        ],
        [
          "CF301",
          "The record file stayed locked"
        ]
      ],
  ```
- **NEW:** insert the two rows after `CF206`, in the order the handler checks them:
  ```json
      [
        "CF206",
        "Not your branch"
      ],
      [
        "CF604",
        "origin has no `main` branch"
      ],
      [
        "CF202",
        "A Ticket Tree file on a setup branch"
      ],
      [
        "CF503",
        "Push rejected"
      ],
  ```
  `_refuse_ticket_tree_commit` checks `CF604` first (`push_own_branch_usecase.py:94-97`), then `CF202`
  (`:98-112`). The M2 note fixed `CF202` after `CF206` and before `CF503`; it left `CF604` unplaced.
  This order follows the code and M2 at once.
- **Impact:** the rendered `rpc/agent.push.md:35-43` and `rpc/openrpc.json` are stale until the
  renderer runs. `celestia push --help` prints the stale list. No test reads the error rows.
- **If not applied:** the ingress contract omits two refusals a Dev Agent meets, and the contract order
  stays false. The Dev skill points the Agent at this command as its only legal push.
- **After the edit:** from `designs/`:
  `python3 tools/render_api.py`, then `V tools/check_api.py`, then
  `V <skill>/scripts/validate_json.py 03-ingress-api .` (`V` as defined in `tools/README.md`).
  Do not hand-edit the rendered files.

### R2 — `error-codes.md` “Used by” omits `celestia push`

- **tier:** detail
- **Boundary:** `01-project-structure/error-codes.md` is the one table of codes and messages
  (`03-ingress-api/README.md` “Failure” row). AD-23 Setup row again defines the two refusals.
- **Evidence:** `error-codes.md:19,52`; `review-9-26-blind-r1.md:107-111` (L5).
- **OLD (CF202):**
  ```markdown
  | refused | CF202 | `PROTECTED_PATH` | This path is Protected for your Role and PR kind; propose the change through the right PR | `PreToolUse` hook (AD-9) |
  ```
- **NEW (CF202):**
  ```markdown
  | refused | CF202 | `PROTECTED_PATH` | This path is Protected for your Role and PR kind; propose the change through the right PR | `PreToolUse` hook (AD-9); `celestia push` on a `setup/` branch (AD-23) |
  ```
- **OLD (CF604):**
  ```markdown
  | refused | CF604 | `CONFIG_MISSING` | A required setting or Blueprint part is missing; the message names it | `start` |
  ```
- **NEW (CF604):**
  ```markdown
  | refused | CF604 | `CONFIG_MISSING` | A required setting or Blueprint part is missing; the message names it | `start`; `celestia push` on a `setup/` branch when `origin/main` is missing |
  ```
- **Impact:** `utils/test_error_codes.py` compares only status, code, name and message, so the test
  still passes. The “Used by” cells do not reach any test. The rendered method docs do not use this
  cell either, so `render_api.py` should produce no diff.
- **If not applied:** a reader looking for who raises `CF202` or `CF604` finds only the hook and
  `start`, and cannot reconcile the push contract with the code.
- **After the edit:** `python3 tools/render_api.py` (input file; no output change expected), then
  `V tools/check_api.py`, then `uv run --no-project --with pytest==9.2.0 ... pytest runtime/celestia/utils/test_error_codes.py`.

### R3 — `dispatch_refusal_loops` is an orphan setting

- **tier:** detail
- **Boundary:** Story 9.21 decision Q1(a) in `plan-9-21.md:8,115-128`: keep the key in the schema,
  delete the reader. AD-26 moves the claim deadline to `claim_wait_min`; this key still has no reader.
- **Evidence:** `configuration.md:102`; `obligations.md:95-99`; `report-9-21-verify.md:100` (“a
  schema-only key with no reader”).
- **OLD (configuration table):**
  ```markdown
  | Dispatch refusal loops | 3 loops (`dispatch_refusal_loops`) | A dispatch refused this many runner loops in a row is one health problem naming the Story and the refusal (R11, R12); about 3 min at the 60 s loop |
  ```
- **NEW (configuration table):**
  ```markdown
  | Dispatch refusal loops | 3 loops (`dispatch_refusal_loops`) — reserved, no reader | Kept in the schema when Story 9.21 deleted the dispatch-refusal check; nothing reads it today, and the next schema change removes it |
  ```
- **OLD (obligations Settings paragraph):**
  ```markdown
  The deadlines and caps are named settings in `factory.toml` `[timeouts]` and in
  `01-project-structure/configuration.md`: `item_outcome_wait_min`, `dispatch_refusal_loops`,
  `build_result_wait_min`, `busy_no_progress_min`, `review_wait_min`, `review_verdict_wait_min`, `grade_wait_min`,
  `parked_wait_min`, `claim_wait_min`, `plan_wait_min`, `deaf_wake_min`, `blocked_session_restart_min`,
  `session_restart_cap`, `rering_cap` and `escalate_after_min`.
  ```
- **NEW (obligations Settings paragraph):** one word removed, because this list names live settings:
  ```markdown
  The deadlines and caps are named settings in `factory.toml` `[timeouts]` and in
  `01-project-structure/configuration.md`: `item_outcome_wait_min`,
  `build_result_wait_min`, `busy_no_progress_min`, `review_wait_min`, `review_verdict_wait_min`, `grade_wait_min`,
  `parked_wait_min`, `claim_wait_min`, `plan_wait_min`, `deaf_wake_min`, `blocked_session_restart_min`,
  `session_restart_cap`, `rering_cap` and `escalate_after_min`.
  ```
  Smallest honest choice: keep the key in the schema (already approved) and mark it reserved in the one
  table that describes every setting. Do not remove the schema key in a documentation edit.
- **Impact:** no test reads either row. The config table currently promises a deadline the runner does
  not enforce, which is a false promise to the User.
- **If not applied:** the orphan stays invisible, and a later reader may retune or debug a key that
  nothing reads.
- **After the edit:** `designs/tools/` has no checker for `configuration.md` or `obligations.md`; no
  renderer runs. `python3 tools/check_states.py` is unrelated (no state table changes).

### R4 — `spec_path` does not say “never a glob”

- **tier:** detail
- **Boundary:** Story 9.21 AC 3, `epics.md:2729`: “its `spec_path` is a real path or empty, never a
  glob”. `02-factory-records/` is the record canon (AD-6: the runner reads the result, never model text).
- **Evidence:** `02-factory-records/P_BUILD_RESULT.schema.json:25-28`; `epics.md:2727-2729`.
- **OLD:**
  ```json
      "spec_path": {
        "type": "string",
        "minLength": 1
      },
  ```
- **NEW:**
  ```json
      "spec_path": {
        "type": "string",
        "minLength": 1,
        "description": "The spec file the build ran, a real path, never a glob"
      },
  ```
- **Impact:** the generated `02-factory-records/run.build-result.schema.json` and
  `run.build-result.md` are stale until the renderer runs. `check_records_negative.py` still passes.
- **If not applied:** the record contract permits a glob, and the design text contradicts Story 9.21
  AC 3 and the runner that writes the field.
- **After the edit:** `render_records.py` **must** run, because this schema is a render input. From
  `designs/`: `python3 tools/render_records.py`, then `V tools/check_records_negative.py`, then
  `V <skill>/scripts/validate_json.py 02-factory-records .`.

### R5 — `FACTORY_WORKTREE` is missing from the session env table

- **tier:** detail
- **Boundary:** AD-9 (both hooks judge a write by the write matrix) and AD-23. Story 9.27 AC 1
  (`epics.md:2841-2843`) makes `PermissionRequest` answer from the same matrix as `PreToolUse`; both
  hooks need the launch worktree. AD-2 keeps `FACTORY_AGENT_ID` and `FACTORY_ROLE` display-only.
- **Evidence:** `configuration.md:158`; `session_environment.py:55`;
  `guarding/models/requests/check_tool_use_request.py:124,152`;
  `guarding/models/requests/test_answer_permission_request_usecase.py:305,326`;
  `rules/test_session_environment.py:73,112`.
- **OLD (identity row, and no `FACTORY_WORKTREE` row):**
  ```markdown
  | `FACTORY_AGENT_ID`, `FACTORY_ROLE` | string | fixed id, Role | Display and logs only; nothing trusts them (AD-2) |
  ```
- **NEW:** keep the identity row as AD-2 wrote it, and add the worktree row after it:
  ```markdown
  | `FACTORY_AGENT_ID`, `FACTORY_ROLE` | string | fixed id, Role | Display and logs only; nothing trusts them (AD-2) |
  | `FACTORY_WORKTREE` | path | the session's worktree root, as the launch set it | Both hooks judge every write against it: a path outside it is `CF210`, and the holdout scan uses it (AD-9, AD-23); the launch sets it, not the process cwd (Story 9.27) |
  ```
- **Impact:** `test_session_environment.py:73,112` and the two permission-request tests already pin
  the value; only the design table is stale. No test reads `configuration.md`.
- **If not applied:** the table implies the whole launch identity is display-only. A reader cannot see
  that one launch value is trusted, nor why a relative path outside the worktree is refused.
- **After the edit:** no renderer and no checker reads `configuration.md`.

### R6 — risk-flag row omits the skipped project root

- **tier:** detail
- **Boundary:** Story 9.25 AC 2 (`epics.md:2808-2809`: “no `unplanned-dependency` flag names
  it”); FR-33 and AD-18 make a Silver flag a fact the diff shows.
- **Evidence:** `shared-domain.md:49`; `risk_flags.py:358-384` at `baafb5dd` (`_is_project_root`);
  `spec-9-25-the-silver-ask-reads-in-30-seconds.md:60-67`.
- **OLD:**
  ```markdown
  | `risk_flags` | diff, `always_review` globs, Quality Contract diff, and the Story's planned packages (`factory-plan.yaml` `stories[].dependencies`) → list of flags; an added package inside that list raises nothing, and one outside it raises `unplanned-dependency` (RD-8) | FR-33, AD-18, RD-8 |
  ```
- **NEW:**
  ```markdown
  | `risk_flags` | diff, `always_review` globs, Quality Contract diff, and the Story's planned packages (`factory-plan.yaml` `stories[].dependencies`) → list of flags; an added package inside that list raises nothing, and one outside it raises `unplanned-dependency` (RD-8); the project's own `uv.lock` root (`source = { editable = "." }` or `{ virtual = "." }`) raises nothing (Story 9.25) | FR-33, AD-18, RD-8 |
  ```
- **Impact:** `shared/domain/rules/test_risk_flags.py` pins the skip
  (`test_should_not_flag_a_virtual_root_when_uv_lock_marks_it_virtual`), so the test contradicts the
  old design text and supports the new one.
- **If not applied:** a reader plans a Silver ask for the product's own package on every new lock, the
  false flag AD-18 exists to prevent.
- **After the edit:** no renderer and no checker reads `shared-domain.md`.

### R7 — metering Writes omits the Escalation it closes

- **tier:** detail
- **Boundary:** Story 9.28 AC 1 and AC 3 (`epics.md:2860-2868`), AD-13 “Lost login”, AD-25, and
  `designs/README.md` D31 (“a lost Claude login pauses waking and dispatch and asks the User once”).
- **Evidence:** `modules.md:143`; `sum_meters_usecase.py:399-434` at `baafb5dd` (calls
  `close_resolved`); `handle_rate_limit_usecase.py:131-147` (opens the Escalation).
- **OLD:**
  ```markdown
  | Writes | meter files (status line app); `cost.reading`, `cost.summary`, `budget.json` (runner app) |
  ```
- **NEW:**
  ```markdown
  | Writes | meter files (status line app); `cost.reading`, `cost.summary`, `budget.json` (runner app); `escalation.closed` (the login Escalation it closes, Story 9.28) |
  ```
  The Escalation is opened through `OpenEscalationCommand`, so its `escalation.opened` record belongs
  to `help`, not to this cell.
- **Impact:** `modules/metering/usecases/test_sum_meters_usecase.py`
  (`test_should_resume_and_close_the_escalation_when_auth_status_is_logged_in_again`) pins the write;
  only the table is stale.
- **If not applied:** a reader auditing metering's writes misses one record, and the module table and
  `help` Writes row both omit the cross-module close.
- **After the edit:** no renderer and no checker reads `modules.md`.

### R8 — the sweep names a `claude-login` cause it does not classify

- **tier:** detail
- **Boundary:** Story 9.28 AC 1 and AC 3; AD-25 (the runner detects, relays and verifies the login);
  D31. The sweep's causes are only `blocked-session` and `deaf-session` (D31, first clause).
- **Evidence:** `obligations.md:85-89`; `sweep_obligations_usecase.py:155-184` (opens the
  obligation Escalation and names no login cause); `handle_rate_limit_usecase.py:131-147` writes the
  `claude-login` health problem and its own Escalation; `sum_meters_usecase.py:399-434` closes it.
- **OLD:**
  ```markdown
  inbox and decides. Only when `session_restart_cap` is reached does the runner open one Escalation, and it names
  the cause it knows (`blocked-session`, `deaf-session`, or `claude-login` from `05-claude-code-integration/hooks.md`)
  instead of "the owner has not acted".
  ```
- **NEW:**
  ```markdown
  inbox and decides. Only when `session_restart_cap` is reached does the runner open one Escalation, and it names
  the cause it knows (`blocked-session` or `deaf-session`) instead of "the owner has not acted". A lost Claude
  login is not this sweep's case: `HandleRateLimitUseCase` writes the `claude-login` health problem and opens its
  Escalation when the login goes, and closes both when it returns (Story 9.28).
  ```
- **Impact:** `modules/clocks/usecases/test_sweep_obligations_usecase.py` pins the two causes; no test
  names `claude-login` on this path. The design text alone is false.
- **If not applied:** a reader expects the sweep to raise the login Escalation after
  `escalate_after_min`, but the hook path raises it at once and the sweep never classifies it. That
  invites a duplicate or missing Escalation in a later change.
- **After the edit:** no renderer and no checker reads `obligations.md`.

### R9 — metering imports the help module's close use case

- **tier:** detail
- **Boundary:** `01-project-structure/README.md:16-19`, dependency rules 2 and 3: “A use case depends on
  … the command bus only”, and “Commands … carry cross-module calls”. D18.
- **Evidence:** `sum_meters_usecase.py:8` (`from celestia.modules.help.usecases.close_escalation_usecase
  import CloseEscalationUseCase`), constructor `:92`, field `:104`, call `:430` at `baafb5dd`;
  `modules.md:145-171` (metering tables).
- **OLD (metering table shape, which has no cross-module command table), exact headers and the two
  rows this edit touches:**
  ```markdown
  ### Use cases

  | Use case | Called by | Does | Returns |
  | --- | --- | --- | --- |
  | `SumMetersUseCase` | timer `tick` | Sums readings per Role, Story and day into `budget.json`; at 100 % sends `WakeAgentCommand` with a `finish-step` notice to all | `MeterResponse` |

  ### Commands owned (handled here)

  | Command | Sent by | Handler pattern | Payload |
  | --- | --- | --- | --- |
  | `RecordRunCostCommand` | `story`, `delivery` | Delegates to `RecordRunCostUseCase`; the reading's request id is `runner:cost:<request_id>`, so a replay of the move writes no second reading | `{story_id, state, request_id}` |
  ```
  (The `…` between those tables is not in the file; other use-case and command rows sit there.)
- **NEW (two exact edits):**
  1. Add the table after metering's use-case table and before “Commands owned”:
     ```markdown
     ### Commands sent (owned elsewhere)

     | Command | Owner | When |
     | --- | --- | --- |
     | `CloseEscalationCommand` | `help` | a login that is back, from `SumMetersUseCase` (timer `tick`) |
     ```
  2. Change metering's registration cell in `01-project-structure/README.md:155`:
     ```markdown
     | `metering` | business | runner, status line | timer `tick`; JSON-RPC `hook.stop-failure`; status line | `sessions`, `help` by command |
     ```
  Code change that makes this real (not a design edit): add `CloseEscalationCommand` and its handler in
  `help`, payload `{key, request_id, outcome}`, delegating to `CloseEscalationUseCase`; in metering,
  replace the import at `:8` and the field at `:104` with `CommandBus.execute(CloseEscalationCommand(...))`
  at `:430`. The composition root `apps/runner_app.py` then stops passing the use case into
  `SumMetersUseCase`.
- **Impact:** `modules/metering/usecases/test_sum_meters_usecase.py` and
  `modules/help/test_help_module.py` change; `apps/runner_app.py` wiring and its tests change. No design
  checker reads `modules.md`. `apps/test_module_map.py` reads the `README.md` map but pins only the
  `auth` row, so it still passes.
- **If not applied:** the code keeps a module-boundary breach and the design hides it. A later module
  copies the direct-use-case import, and commands stop carrying cross-module calls as rule 3 requires.
- **After the edit:** no renderer. Run `uv run --no-project --with pytest==9.2.0 ... pytest` (especially
  `modules/metering/usecases/test_sum_meters_usecase.py`, `modules/help/test_help_module.py`,
  `apps/test_runner_app.py`) after the code change.

### R10 — E9-6, approval tier: is the Setup dependency plan-wide or per work unit?

- **tier:** approval. No edit. The User decides.
- **Boundary:** Story 9.24 AC 1 (`epics.md:2789-2790`) built unit scope; `epic-9-decisions.md:10`
  records E9-6 as open. `epics.md` is the planning artifact, so only the User can change this rule.
- **Question:** should every feature or fix Story depend on every Setup Story the plan lists before it
  (plan-wide), instead of only the Setup Stories of its own work unit (today, D5 and Story 9.24 AC 1)?
- **Evidence:** `review-9-24-blind-r1.md:18-29` (B1) and `review-9-24-edge-r1.md:84-101` (F3);
  `plan-9-24.md`; `skills/factory-po/SKILL.md:347-349`.
- **Option A — keep unit scope (today).** Exact cost, measured: a Setup merge in one unit moves
  `staging` for every open Story PR, so the next merge refuses `CF402`; recovery is one rebase, one
  re-grade, and one second Silver ask per affected PR (B3). A unit-2 Story cannot be made to depend on a
  unit-1 Setup Story by the current rule, and the Plan PR review is the only gate that could catch it.
- **Option B — plan-wide.** Every feature or fix Story lists every Setup Story listed before it. Exact
  cost: no Story of any unit claims until every Setup Story merges, so all units serialise behind the
  setup work; the benefit is that no cross-unit `CF402` follows a Setup merge. `plan_check.py:54-66`
  already accepts earlier dependencies, so the mechanic exists.
- **What the User is choosing:** pay one rebase + one re-grade + one Silver ask occasionally (A), or
  delay every unit until all setup work lands (B). No time measurement exists for either; the counts
  above are the measured unit.
- **If not decided:** Story 9.24 stays as approved (unit scope), and the cross-unit `CF402` remains a
  known, accepted cost. No design edit happens in this proposal.
- **After a decision:** a `bmad-correct-course` change to `epics.md` Story 9.24 AC 1, the PO skill rule,
  and `test_po_skill_setup_stories.py`. Design check: none.

### R11 — a “no board” answer never reaches the Protected setting

- **tier:** approval. The User chooses the route; no file is edited until then.
- **Boundary:** AD-23 Proposal row (`ARCHITECTURE-SPINE.md:572`): the Operations Director writes
  `.factory-runtime/**`, the PR targets `main`, and the User merges it. RD-13
  (`reliability-decisions.md:127`) and `configuration.md:20-22` define `board_project_number = 0`. A
  Protected write is refused with `CF202` (AD-9), so no Role but the User's own merged Proposal changes
  the setting.
- **Evidence:** `findings.md:9-21` (F1); `issue-203.txt:19`; `sync_board_handler.py:117-143` (one DM
  notice per absent board) and `:148-150` (only `0` clears the problem);
  `toml_config_repository.py:10` (the config is read again on every load, so a merged change needs no
  restart).
- **OLD (the DM's answer list, `skills/factory-delivery-manager/SKILL.md:502-507`):**
  ```markdown
  Give each problem one of three answers:

  1. Fix it yourself, when the work is yours: re-dispatch a claim whose Dev Agent session is gone, park a
     Story that waits for the User, or ask the right Agent to look at a failing `staging`.
  2. Ask the PO Agent for Stories, when the fix is work nobody planned.
  3. Open one Escalation, only when you cannot fix it yourself.
  ```
- **NEW:** add the Protected-change answer before the Escalation answer:
  ```markdown
  Give each problem one of four answers:

  1. Fix it yourself, when the work is yours: re-dispatch a claim whose Dev Agent session is gone, park a
     Story that waits for the User, or ask the right Agent to look at a failing `staging`.
  2. Ask the PO Agent for Stories, when the fix is work nobody planned.
  3. Ask the Operations Director for one Proposal PR, when the fix is a change to a Protected file
     (AD-23). A User answer that needs that change becomes one Proposal PR the User merges, never a second
     Escalation; ack the problem when the change reaches the runner, which reads the config on every load.
  4. Open one Escalation, only when no Role can make the change and the User must choose.
  ```
- **Question:** the User said “Run without a board”. That answer cannot change `factory.toml`. Route it
  (A) by asking the Operations Director for one Proposal PR that sets `board_project_number = 0`, which
  the User merges (AD-23 as written), or (B) by extending AD-23 so the DM itself may author a Proposal PR.
- **Recommendation:** A. It changes no write matrix and no Role's globs. The DM records the User's words
  as a Decision Record, writes one inbox item to the Operations Director, opens no second Escalation, and
  acks `board:sync` when the change lands.
- **Owner Story:** a new Story after 9.28, “An answer that needs a Protected change opens a Proposal PR”
  (it also closes R12).
- **Blocks:** nothing. `board:sync` stays one Low health problem in every digest until the User merges the
  Proposal PR.

### R12 — Escalation #200 offered a Protected write no Role can make

- **tier:** detail.
- **Boundary:** AD-23 Proposal row again: the Review Lead may not write `.factory-runtime/**`, and
  `quality.toml` is Protected (AD-9). The DM skill names the Operations Director for “how the Factory
  works” (`skills/factory-delivery-manager/SKILL.md:531-534`).
- **Evidence:** `findings.md:23-34` (F2); `issue-200.txt:30`; `issue-200-comments.txt`;
  `records/alerts.jsonl` (`guard.alert`, rule `protected-path`).
- **OLD (`issue-200.txt:30`):**
  ```markdown
  - Change the command to compare against the PR's merge base (`--compare-branch "${MERGE_BASE:-origin/main}"`), in a PR of yours or one you ask the Factory to open.
  ```
- **NEW:**
  ```markdown
  - Change the command to compare against the PR's merge base (`--compare-branch "${MERGE_BASE:-origin/main}"`), in a Proposal PR the Operations Director opens for you to merge. `quality.toml` is Protected: the Factory refuses every Role's write to it with `CF202`.
  ```
- **NEW (one rule, in both skills' “Ask the User” section, after the options paragraph):**
  ```markdown
  An option that changes a Protected file names one Proposal PR by the Operations Director. Never offer
  a PR the asker opens, because the guard refuses its write (AD-23).
  ```
- **Impact:** skill text only; no code change. The `factory-review-lead` and
  `factory-delivery-manager` skill tests pin sections, not these sentences.
- **If not applied:** the User's “yes” cannot be executed, the issue stays open with a recorded answer, and
  every Protected-file question repeats the dead offer.
- **After the edit:** no renderer and no design checker reads a skill.
- **Owner Story:** the R11 Story (one rule covers both).
- **Blocks:** nothing. The coverage gate keeps comparing against `origin/main`.

### R13 — one Silver decision was asked twice

- **tier:** detail. The fix is a code change, so R13 needs a Story.
- **Boundary:** FR-33 (`epics.md:65`): “For Silver, the DM asks the User on the PR with the grade, the
  flags and the code quoted.” D21 (`designs/README.md:238`) watches PR comments and open Escalations.
  Story 9.17 AC 2 (`epics.md:2612-2614`) keeps one open Silver question per PR.
- **Evidence:** `findings.md:36-45` (F3); `pr-198-comments.txt`; `issue-201.txt:1`;
  `execute_request_usecase.py:509-510` (both calls on every Silver grade); `silver_review.py:115-121`
  (the two texts quote the same lines by design);
  `skills/factory-delivery-manager/SKILL.md:225-227`.
- **OLD (the DM's Silver bullet, `skills/factory-delivery-manager/SKILL.md:225-227`):**
  ```markdown
  - `silver`: the PR waits for the User. The runner posts one PR comment that names the grade, every
    `risk_flags` entry with its path, and the code each flag is about quoted from the graded diff, and it
    opens one `silver-review` Escalation. Park the Story, then follow `## Wait for the User's review`.
  ```
- **NEW:**
  ```markdown
  - `silver`: the PR waits for the User. The runner posts one PR comment that names the grade, every
    `risk_flags` entry with its path, and the code each flag is about quoted from the graded diff. That
    comment is the one ask (FR-33). Park the Story, then follow `## Wait for the User's review`. Open one
    `silver-review` Escalation only after `review_wait_min` passes with no User reply, as one rescue.
  ```
- **OLD (the grade path, `execute_request_usecase.py:509-510`):**
  ```python
              self._ask_silver(request, grade, quotes)
              self._escalate_silver(request, grade, quotes, now)
  ```
- **NEW:**
  ```python
              self._ask_silver(request, grade, quotes)
  ```
  Delete `_escalate_silver` and `_reopen_silver` from the grade path, and `escalation_context` and
  `ESCALATION_HEADING` from `silver_review.py`. The DM skill's wait section then opens the one rescue
  Escalation after `review_wait_min`; the Decision Record still comes from the User's PR answer.
- **Impact:** `modules/delivery/usecases/test_execute_request_usecase.py` (the Silver cases),
  `shared/domain/rules/test_escalation.py:336`, `test_silver_review.py`, and
  `skills/factory-delivery-manager/SKILL.md` skill tests change. No design checker reads the text.
- **If not applied:** the User gets two copies of one question and two places to answer, on every Silver
  PR.
- **After the edit:** run the four `AGENTS.md` section 9 checks, especially
  `pytest runtime/celestia/modules/delivery/usecases/test_execute_request_usecase.py`.
- **Owner Story:** a new Story after 9.28, “One Silver decision, one ask” (amends Story 9.17 AC 2 and
  Story 9.25).
- **Blocks:** nothing. Both answers were recorded and the merge ran once in the run.

### R14 — a merge's readiness grade never settles

- **tier:** approval. A design edit does not fix it; the User must approve one new Story in `epics.md`.
- **Boundary:** `02-factory-records/grade.readiness.md:25` already promises “One record per merge PR: the
  loop grades each merge whose record is absent, so two merges inside the settle window get two records
  and a drop names its own merge.” FR-32 (`epics.md:66`) and `shared-domain.md:50` state the same rule.
  The code does not do it.
- **Evidence:** `findings.md:47-57` (F4); `records/runner.err.log:26211-26229` (`2b80bee` waits at PR
  202) and `:26279-26324` (`9d5b0fb` at PR 207, then `132d9b7` at PR 208); `grades/readiness.jsonl`
  holds only the 20:46 start record; `spec-5-9-readiness-grade-after-every-merge.md:47-51` records the
  same defect as deferred work (“Two merges inside the settle window leave only the tip graded”).
- **Likely code:**
  - `grade_readiness_usecase.py:140-203`: `_execute_loop` grades one SHA, the current `origin/staging`
    tip. It returns at `:189-192` while the reason stands; a later merge moves the tip, so the older SHA
    is never revisited and its 30-minute window never closes.
  - `staging_readiness.py:54-66`: `staging_results` keeps only records whose `sha` equals the graded SHA,
    so a result the Validator wrote for a later tip never counts for the earlier merge.
- **OLD (design row, `shared-domain.md:50`):**
  ```markdown
  | `readiness_grade` | repo file checks, CI on `staging`, holdout results on the `staging` SHA → `bronze`, `silver` or `gold` | FR-32 |
  ```
- **NEW:**
  ```markdown
  | `readiness_grade` | repo file checks, CI on `staging`, holdout results at the merge SHA being graded → `bronze`, `silver` or `gold`; a result for a later tip does not satisfy an earlier merge, and a merge the next merge replaced is still graded | FR-32 |
  ```
  Add the same sentence to `grade.readiness.md` after its conditional rules: “A merge whose tip a later
  merge replaced is graded from the results at its own SHA, or forced when its own window closes.”
- **Exact change:** a Story that writes one grade per merge PR. The loop reads every merged PR whose
  `grade.readiness` record is absent, grades each at its own SHA, and settles or forces each at its own
  window, independent of the current tip.
- **Impact:** `test_grade_readiness_usecase.py` and `test_staging_readiness.py` change. Nothing gates a
  merge on readiness, so no journey result changes.
- **If not applied:** the readiness signal stops after the first merge. A real drop is never reported to
  the PO or the DM, and the log repeats one unsolvable wait per tip.
- **After the edit:** run the four `AGENTS.md` section 9 checks, especially
  `pytest runtime/celestia/modules/delivery/usecases/test_grade_readiness_usecase.py`.
- **Owner Story:** a new Story 9.29, “Every merge gets its readiness grade” (builds the deferred item in
  `spec-5-9-readiness-grade-after-every-merge.md`).
- **Blocks:** nothing today. R14 is a product defect, not a journey failure.

## 5. Implementation handoff

- **Scope:** minor to moderate. R1-R8, R11 and R12 are documentation and skill edits. R9 is one small
  code change with tests. R13 and R14 are code changes with tests and one new Story each. R10, R11 and
  R14 wait on a User answer.
- **Recipient:** Developer agent for R1-R9 and R12-R13 after approval. Product Owner and User for R10,
  R11, R14.
- **Order:** R1 and R4 are render sources. Apply the source edit, run the renderer, and commit source
  plus rendered output together. R2 uses the same renderer as R1. R9 changes code after the design
  row lands. R11 and R12 are one rule in two skills; apply them together. R13 and R14 each need their
  Story before code.
- **Success criteria:** `check_api.py`, `check_records_negative.py`, the JSON validators, the four repo
  checks in `AGENTS.md` section 9, and the changed tests pass. No rendered file is hand-edited.
