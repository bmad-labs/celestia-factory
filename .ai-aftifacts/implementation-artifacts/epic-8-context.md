# Epic 8 Context: The court survives a live run

<!-- Compiled from planning artifacts at c178d0e (2026-11-10): `epics.md` Epic 8 (Stories 8.1–8.6),
     `sprint-status.yaml`, `tests/uat/run/2026-11-10-04/summary.md`, the spine ADs, the design package
     and the code tree at that commit. Source of the defects: the UAT run summary, not this file. -->

## Goal

A live run (`tests/uat/run/2026-11-10-04/`) found seven defects that every headless run missed. The court must
start with the contacts every Agent needs, ask the User before it opens a Plan PR, name a spec the PO can
write, report progress while it stops, answer the sign-in check before the first `start`, and show as one
iTerm2 window with two tabs. Six Stories cover FR-40 to FR-45 and NFR-7.

## Stories

Order below is the build order. See "Build order" for the reason and the dependencies.

### Story 8.1: Every Agent has its contacts from the first minute

**Requirement:** FR-41 (`epics.md:101`). Defect D4 in `tests/uat/run/2026-11-10-04/summary.md:35`.

**Acceptance criteria** (`epics.md:2048-2063`):

> **Given** a court with no `.factory/contacts.json`
> **When** `start` brings the session up
> **Then** the runner writes the file before the first Agent's first turn, with one `may_message` list per started Role taken from the Term Set and the Role map
>
> **Given** that file
> **When** an Agent reads it in its first turn
> **Then** it finds its own entry and its contacts, and no Agent reports the file missing
>
> **Given** `.factory/contacts.json` already holds lists the Delivery Manager wrote with `celestia contacts set`
> **When** the Factory starts again
> **Then** the runner keeps the DM's lists, seeds only the Roles that are missing, and writes no change when nothing is missing
>
> **Given** the file changed in a run
> **Then** it is committed on `factory/state` like every other `.factory/` record

**Modules and files.** The seed runs in `control.start` **before** the first `LaunchSessionCommand`, so the file
exists before any Agent turn.

| File | Change |
| --- | --- |
| `runtime/celestia/modules/talk/usecases/seed_contacts_usecase.py` | New. Reads the current snapshot, adds one `may_message` list of fixed ids per started Role, writes only when a list is missing |
| `runtime/celestia/modules/talk/commands/seed_contacts_command.py` | New, empty command |
| `runtime/celestia/modules/talk/commands/handlers/seed_contacts_handler.py` | New, delegates to the use case |
| `runtime/celestia/modules/talk/commands/__init__.py` | Register the handler in `COMMAND_HANDLERS` |
| `runtime/celestia/shared/domain/rules/contacts_seed.py` | New pure rule: started fixed ids plus the Term Set → `{agent_id: [agent_id…]}`; standard library only |
| `runtime/celestia/modules/control/usecases/start_factory_usecase.py` | Send the command after `EnsureInterviewsChannelCommand` and before `_launch_shared_agents` |
| `runtime/celestia/modules/talk/usecases/test_seed_contacts_usecase.py` | New unit tests |
| `runtime/celestia/modules/talk/commands/handlers/test_seed_contacts_handler.py` | New handler test |
| `runtime/celestia/shared/domain/rules/test_contacts_seed.py` | New pure-rule tests |
| `runtime/celestia/modules/control/usecases/test_start_factory_usecase.py` | One order test |
| `tests/e2e/test_factory_lifecycle.py` | Start test asserts the file and its five entries |

The Term Set is read through `ConfigRepository` (`runtime/celestia/shared/domain/entities/config.py`,
`TermSet.names`); the fixed ids come from `SHARED_ROLES` in
`runtime/celestia/shared/domain/enums/role.py:15`.

**Tests by level.**

- **Unit:** `test_should_write_one_may_message_list_per_started_role_when_the_file_is_absent`;
  `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one`;
  `test_should_write_no_change_when_every_started_role_has_a_list`;
  `test_should_store_fixed_ids_when_the_active_term_set_names_differ`.
- **Integration:** `test_start_factory_usecase` proves seed-then-launch order with the recording bus.
- **e2e:** `test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory` reads
  `.factory/contacts.json` from the scratch state worktree.
- **UAT:** `TC-8.1-01` fresh court; `TC-8.1-02` a DM list survives a restart; `TC-8.1-03` the file is on
  `factory/state`.

**Design clause it must not break:** AD-3 (`ARCHITECTURE-SPINE.md:158`) gives the Delivery Manager the only
write after the seed; AD-5 (`:181-203`) keeps the runner the only writer and requires a whole-document
snapshot replace with the old version archived; AD-11 (`:344`) names the owner. The seed **adds** a missing
list and never rewrites an existing one; that is the rule the third acceptance criterion tests.

### Story 8.2: The PO asks before the Plan PR opens

**Requirement:** FR-40 (`epics.md:100`). Defect D3 in `summary.md:34`.

**Acceptance criteria** (`epics.md:2071-2085`):

> **Given** the PO has finished the split
> **When** it is ready to write the plan
> **Then** it asks the User one question naming the work units and Stories, and opens no Plan PR
>
> **Given** the User answered in plain words
> **Then** one `decision.recorded` is written with `subject: split`, the User's own `user_words`, the `work_unit`, and a `copy_url` naming the Plan PR
> **And** the Plan PR opens, or is updated, so its head is the commit the record covers
>
> **Given** the User has not answered
> **Then** no Plan PR exists and `celestia status` reports `1 question for you.`
>
> **Given** the PR head moved after the record
> **Then** the merge refuses `CF412`, and the PO asks again rather than reusing the old answer

**Modules and files.**

| File | Change |
| --- | --- |
| `skills/factory-po/SKILL.md` | `## Plan` and `### The User's approval of the plan`: ask first, then open the PR, then record, then ask the DM to merge |
| `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | Assert the ask-before-PR order and the question's contents |
| `runtime/celestia/modules/help/usecases/record_decision_usecase.py` | No change expected: it already writes `subject`, `user_words`, `work_unit`, `copy_url` |
| `runtime/celestia/modules/help/models/requests/record_decision_request.py` | No change expected: `subject`, `work_unit`, `pr` exist |
| `runtime/celestia/modules/control/usecases/get_status_usecase.py` | Only if the question needs a new count: it reads open Escalations today (`:98-104`) |

**Tests by level.**

- **Unit:** `test_should_name_the_question_before_the_plan_pr_when_the_po_reads_the_plan_section`;
  `test_should_record_subject_split_and_the_plan_pr_as_copy_url_when_the_user_answers`;
  `test_should_count_the_po_question_when_no_plan_pr_exists` in `test_get_status_usecase.py`.
- **Integration:** `test_record_decision_usecase.py` keeps the `copy_url` and idempotency behaviour.
- **e2e:** none new; the merge gate already has `test_execute_request_usecase.py`.
- **UAT:** `TC-8.2-01` no Plan PR before the answer; `TC-8.2-02` one record at the approved head;
  `TC-8.2-03` a moved head is refused and the PO asks again.

**Design clause it must not break:** AD-14 Decision Records (`:411-417`) — the Agent that heard the User
records one record, with the User's words and a copy the User can see; AD-16 Plan PR merge (`:455-474`) —
the record must carry the PR and that head SHA, and a head move needs a new record; AD-6 Plan PR contents
(`:229`).

**Open contract question.** The last criterion says `CF412` for a moved head. `error-codes.md:40` defines
`CF412` as `PLAN_PATH_REFUSED` (a path outside the PR kind), and AD-16 step 2 (`:460-463`) refuses a missing
decision at the head with `CF401`. The adopted contract is `CF401` (or `CF402` when `staging` moved); the
Story's text is wrong. Do not build `CF412` for a head move.

### Story 8.3: The plan names a spec the PO can write

**Requirement:** FR-42 (`epics.md:102`). Defect D5 in `summary.md:36`.

**Acceptance criteria** (`epics.md:2093-2106`):

> **Given** BMAD is not installed in the product repo
> **When** the PO plans
> **Then** the plan names the spec path it will write and says where `bmad-spec` comes from, before it asks for approval
>
> **Given** the approved plan
> **Then** the Plan PR already contains the files the plan names, `SPEC.md` included, and no later commit is needed for the spec alone
>
> **Given** a plan whose `spec.path` the PO cannot write
> **Then** `celestia pr open` refuses `CF101` naming that path, and the PO corrects the plan instead of asking again
>
> **Given** the User approved a Plan PR head
> **Then** the merged commit is that head, and any later commit needs a new answer

**Modules and files.**

| File | Change |
| --- | --- |
| `skills/factory-po/SKILL.md` | Write the spec path and the `bmad-spec` source in the read-back; commit `SPEC.md` before the PR |
| `runtime/celestia/shared/domain/rules/read_back.py` | One new section for the spec path and the skill source, if the body carries it |
| `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` | New check for `kind: plan`: the named spec path must be writable by AD-23's Plan row |
| `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py` | A `spec_path` (or `spec_paths`) field, only for `kind: plan` |
| `runtime/celestia/shared/domain/rules/plan_pr_only.py` | Reuse `plan_pr_only` for the writable-path test, so the check has one source |
| `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` | Allowed and refused spec paths |
| `runtime/celestia/shared/domain/rules/test_read_back.py` | The new section |
| `runtime/celestia/shared/files/repositories/test_po_skill_plan_approval.py` | The spec instruction before the ask |
| `tests/uat/testcases/TC-8.3-*.md` | New cases |

**Tests by level.**

- **Unit:** `test_should_refuse_the_plan_when_the_spec_path_is_outside_the_plan_globs`;
  `test_should_open_the_plan_when_the_spec_path_is_writable`;
  `test_should_name_the_spec_and_its_skill_when_the_body_is_built`.
- **Integration:** `test_open_pr_usecase.py` with a real worktree; the branch must carry `SPEC.md`.
- **e2e:** none new.
- **UAT:** `TC-8.3-01` no BMAD in the product repo: the plan names the path and the source; `TC-8.3-02` the
  approved head already holds `SPEC.md`; `TC-8.3-03` an unwritable path is `CF101` and no PR opens.

**Design clause it must not break:** AD-23 Plan row (`:567`) lists the writable globs — a Plan PR writes
`.ai-aftifacts/specs/**`, `epics.md`, and four implementation files only; AD-16 Plan merge (`:469`) makes the
approved head the merged head; AD-6 (`:214-229`) says a Story spec reaches `staging` in the Story PR, not the
Plan PR.

**Open contract question.** `factory-plan.schema.json` sets `additionalProperties: false` on a Story and has
no `spec` field; `skills/factory-po/SKILL.md:138` says a Story entry has no optional field; and
`03-ingress-api/rpc/agent.pr.open.md:17-25` has no spec field. The Story's `spec.path` therefore does not
exist in any adopted contract. Either the path lives in the Plan PR body (a `read_back` section, no schema
change) or the plan and the `agent.pr.open` request gain a field (schema change). The leader must choose and
add a clause before 8.3 code starts.

### Story 8.4: Stop says which Agent it waits for

**Requirement:** FR-43 (`epics.md:103`) and NFR-7 (`epics.md:115`). Defect D6 in `summary.md:37`.

**Acceptance criteria** (`epics.md:2114-2127`):

> **Given** five live sessions
> **When** `celestia stop` runs
> **Then** it prints `Stopping. Each Agent saves its work first.`, then one line at least every 5 s naming how many Agents are still saving and how long it has waited
>
> **Given** one Agent's save finishes
> **Then** the next progress line counts one fewer
>
> **Given** the wait passes the shutdown limit
> **Then** the message names the Agents still saving and the retry command, and the exit code is unchanged
>
> **Given** no Agent is still saving
> **Then** it prints `Stopped. No Agent runs.` and exits 0

**Modules and files.**

| File | Change |
| --- | --- |
| `runtime/celestia/shared/transports/cli/runner_commands.py` | `stop` and `_wait_until_stopped` print a line every ≤5 s; the timeout message names the Agents |
| `runtime/celestia/modules/control/usecases/get_status_usecase.py` | `control.status` exposes the Agents still saving, read from `registry/stop.json` |
| `runtime/celestia/modules/control/models/presenters/status_presenter.py` | The new `data` field |
| `runtime/celestia/shared/domain/entities/shutdown.py` | A pure helper: the Agent ids whose phase is not `done` |
| `runtime/celestia/shared/transports/cli/test_runner_commands.py` | Progress cadence, count drop, limit message |
| `runtime/celestia/apps/test_cli_app.py` | `stop` output and exit code |
| `runtime/celestia/modules/control/usecases/test_get_status_usecase.py` | The saving list |
| `tests/e2e/test_factory_lifecycle.py` | Stop still ends every session and boots the job out |

The limit is `STOP_WAIT` in `runtime/celestia/shared/domain/constants/timings.py:82`
(180 s final save + 10 s grace + 3 ticks = 205 s), which matches the 205 s wait in the defect.

**Tests by level.**

- **Unit:** `test_should_print_one_line_at_least_every_five_seconds_when_a_stop_waits`;
  `test_should_count_one_fewer_agent_when_a_final_save_arrives`;
  `test_should_name_the_agents_and_the_retry_command_when_the_limit_passes`;
  `test_should_print_stopped_no_agent_runs_when_the_factory_is_already_stopped`.
- **Integration:** `test_cli_app.py` with a scripted runner and a fake clock.
- **e2e:** the existing stop test must stay green; it reads the CLI answer, the session records, tmux and
  `registry/stop.json`.
- **UAT:** `TC-8.4-01` five Agents, a line every 5 s and a dropping count; `TC-8.4-02` the limit message;
  `TC-8.4-03` an empty stop.

**Design clause it must not break:** AD-1 shutdown order (`:136`) — notice, final save or 180 s, SIGTERM,
SIGKILL after 10 s — and `registry/stop.json` stays runner-only and never committed. NFR-7 is the 5 s line.
The exit code stays as today: `CF601` (exit 1) when the wait runs out.

### Story 8.5: The sign-in can be read before the first start

**Requirement:** FR-44 (`epics.md:104`). Defect D1 in `summary.md:32`.

**Acceptance criteria** (`epics.md:2135-2148`):

> **Given** no runner is running
> **When** `celestia auth` runs
> **Then** it answers the sign-in state from the Factory's own `claude auth status`, exits 0, and never answers `CF601`
>
> **Given** no runner and no sign-in
> **Then** it answers `CF612` with the authorize URL and `celestia login --code <code>`
>
> **Given** a runner is running
> **Then** it answers from `control.auth` as it does today, and the two paths agree on the same machine
>
> **Given** the design change is approved by `bmad-correct-course`
> **Then** `designs/01-project-structure/README.md` no longer lists `auth` as a runner-only method

**Modules and files.**

| File | Change |
| --- | --- |
| `runtime/celestia/apps/cli_app.py` | `_auth_command`: try `control.auth`; when the socket does not answer, read the status locally |
| `runtime/celestia/modules/auth/usecases/read_auth_status_usecase.py` | New: calls `ClaudeAuthApi.status`, reads no `registry/login.json`, starts no child |
| `runtime/celestia/modules/auth/models/presenters/login_presenter.py` | Reuse `LoginPresenter` for the CLI path |
| `runtime/celestia/shared/api/impl/claude_auth_api.py` | Already has `status(pin)` at `:62-87`; no change expected |
| `runtime/celestia/shared/transports/cli/login_command.py` | `auth_summary` for the signed-out answer |
| `runtime/celestia/modules/auth/test_auth_socket.py` | `control.auth` unchanged |
| `runtime/celestia/apps/test_cli_app.py` | Runner-down paths |
| `runtime/celestia/modules/auth/usecases/test_read_auth_status_usecase.py` | New unit tests |

The Factory config folder and the pin come from `FactoryHome` /
`celestia.shared.domain.types.factory_home.claude_tools`, and `pin_of` in
`runtime/celestia/shared/transports/cli/claude_pin.py`.

**Tests by level.**

- **Unit:** `test_should_answer_the_login_state_when_no_runner_answers`;
  `test_should_answer_cf612_with_a_next_step_when_no_runner_and_no_login`;
  `test_should_read_no_login_file_when_the_cli_answers`.
- **Integration:** `test_auth_socket.py` keeps `control.auth` and `control.login` User-only.
- **e2e:** none.
- **UAT:** `TC-8.5-01` fresh machine, signed in, exit 0; `TC-8.5-02` fresh machine, not signed in;
  `TC-8.5-03` runner up, both paths agree.

**Design clause it must not break:** AD-25 (`:594-606`) — the login child, the URL and
`registry/login.json` belong to the runner; the CLI reads only `claude auth status`; an Agent must still
get `CF201`. C2 (`designs/01-project-structure/README.md:148`, `modules.md:55-70`,
`03-ingress-api/user-control.md:22`) is the clause that makes the CLI path legal.

**Open contract question (E3).** The second criterion cannot pass as written: `claude auth status --json`
prints no URL (`claude_auth_api.py:62-87`), and `celestia login --code` is a runner method, so with no runner
there is no URL to print and no child to take the code. The proposal's options are A (change the criterion to
`CF612` naming `celestia start`) and B (boot the runner on demand). The User must choose before 8.5 code.

### Story 8.6: The court opens as one window with two tabs

**Requirement:** FR-45 (`epics.md:105`). Defect D7 in `summary.md:38`.

**Acceptance criteria** (`epics.md:2156-2169`):

> **Given** iTerm2 3.7.x with the tmux integration
> **When** `celestia open` runs
> **Then** the session's two windows appear as two tabs in one window, named `Factory` and `Labs`
>
> **Given** iTerm2 cannot be told to do it
> **Then** the CLI prints the exact setting path, still opens the view, and exits 0
>
> **Given** a view is already attached
> **Then** nothing new opens, and the command says the view is already there
>
> **Given** an iTerm2 version without the feature
> **Then** the command still opens the view and names the manual step, and never fails

**Modules and files.**

| File | Change |
| --- | --- |
| `runtime/celestia/shared/api/impl/macos_iterm_api.py` | Read `OpenTmuxWindowsIn` and `AutoHideTmuxClientSession`; no `defaults write` |
| `runtime/celestia/shared/domain/apis/iterm_api.py` | The protocol returns the two settings |
| `runtime/celestia/shared/transports/cli/iterm_view.py` | Print both setting paths and the attach command when the pair is not set; still exit 0 |
| `runtime/celestia/shared/domain/rules/tmux_tabs.py` | One sentence naming both settings, if the text lives in the rule |
| `runtime/celestia/shared/api/impl/test_macos_iterm_api.py` | Read, missing key, unreadable defaults |
| `runtime/celestia/shared/transports/cli/test_iterm_view.py` | Settings off, already attached, old version |
| `runtime/celestia/apps/test_cli_app.py` | `open` exit code and summary |

The two settings and the values are: `OpenTmuxWindowsIn = 2` and `AutoHideTmuxClientSession = on`
(`sprint-change-proposal-2026-11-10-epic-8-contracts.md:315-346`). The guest's `1` is why the run showed
two windows.

**Tests by level.**

- **Unit:** `test_should_print_both_setting_paths_when_the_pair_is_not_set`;
  `test_should_open_one_view_when_a_view_is_already_attached`;
  `test_should_name_the_manual_step_when_iterm2_has_no_such_setting`.
- **Integration:** `test_macos_iterm_api.py` with a fake `defaults` runner.
- **e2e:** none; the view is a desktop fact.
- **UAT:** `TC-8.6-01` two tabs with both settings on (VM with the window up); `TC-8.6-02` settings off:
  the paths print and the exit is 0; `TC-8.6-03` attached view; `TC-8.6-04` iTerm2 without the feature.

**Design clause it must not break:** D26 (`designs/README.md:237`) as C3 corrects it; FR-45's fallback;
`04-egress-api/macos-host.md:20-32`; the CLI never writes the User's iTerm2 settings.

## Build order and why

1. **Story 8.4** — the only Story with no design blocker. It touches the CLI stop path and
   `control.status`, files no other Story needs. Build it while the contract approval waits.
2. **Story 8.1** — after C1. It must land before a live `start` is used to test any later Story, because
   every Agent's first turn fails without the file.
3. **Story 8.2** — after the question vessel and the `CF412` text are settled. It edits the plan flow in
   `skills/factory-po/SKILL.md`.
4. **Story 8.3** — after the `spec.path` clause. Build it **after** 8.2, then update the ask 8.2 introduced
   so the spec path is named before the question. The two Stories edit the same two skill sections; they
   never run at the same time.
5. **Story 8.5** — after C2 and the E3 answer. Its CLI path is independent of the other Stories.
6. **Story 8.6** — after the C3 text lands. Its UAT is the only proof the two-tab claim is real, and it
   needs the VM window.

If the leader keeps the `epics.md` order strictly, that order is 8.1, 8.2, 8.3, 8.4, 8.5, 8.6. No Story
between 8.1 and 8.6 has a code dependency on another; the only shared-file pressure is 8.2 and 8.3 on
`skills/factory-po/SKILL.md`. Build one at a time in the single working tree.

**Dependency that is real:** 8.2 and 8.3 are serial because both change the same Plan PR and approval
sections of one skill file. **Not a dependency:** 8.4, 8.5 and 8.6 touch different files and different
processes; they may be built in any order once unblocked.

## Blockers

The proposal `sprint-change-proposal-2026-11-10-epic-8-contracts.md` is **drafted, not approved**
(`:5`). No clause is applied. The leader applies the edits after the User answers.

| Story | Blocker | Evidence |
| --- | --- | --- |
| 8.1 | **C1** must be approved: AD-3 forbids the runner from writing `contacts.json` | proposal `:68-194`; `ARCHITECTURE-SPINE.md:158` |
| 8.5 | **C2** must be approved: the module map runs `auth` on the runner only | proposal `:196-313`; `designs/01-project-structure/README.md:148` |
| 8.5 | **E3** must be answered: the second criterion needs a URL and `login --code` with no runner, which the design cannot produce | proposal `:421` |
| 8.6 | The brief lists it as blocked; the proposal says C3 needs no answer (`:31`, `:320`). Its two-tab UAT cannot use the old D26 text, so treat the C3 edit as the gate | proposal `:315-393`; `designs/README.md:237` |
| 8.2 | **No clause covers the question vessel.** `celestia status` counts open Escalations only (`get_status_usecase.py:98-104`), and the PO may not open one (`escalation.py:62-64`; `agent-commands.md:44`). The criterion "no Plan PR exists and `celestia status` reports `1 question for you.`" has no legal writer today | `error-codes.md:40`; AD-16 `:460-463`; `epics.md:2082` |
| 8.2 | **The `CF412` text is wrong** for a moved head; the contract says `CF401` (missing record at that head) or `CF402` (`staging` moved) | `epics.md:2085`; AD-16 `:460-463`; `error-codes.md:29-30` |
| 8.3 | **No clause covers `spec.path`.** The plan schema has no spec field (`factory-plan.schema.json` Story `additionalProperties: false`), the PO skill says no optional Story field (`SKILL.md:138`), and `agent.pr.open` has no spec field (`agent.pr.open.md:17-25`) | this file's Story 8.3 section |
| 8.1 | **C1 leaves `contacts.schema.json:16` wrong:** `updated_by` is `const: "delivery-manager"`, so a runner-seeded file contradicts the schema | `designs/06-data-modeling/contacts.schema.json:16` |

The last four rows are findings from this compilation, not from the proposal. The leader should extend the
proposal (or route a second `bmad-correct-course`) before 8.2 or 8.3 code starts. Do not let a builder write
a plan field, a request field, an Escalation rule or a schema const on its own authority.

**Scope note:** `sprint-status.yaml` action item `RETRO-7-05` (`:341-347`) assigns
"Split `ExecuteRequestUseCase`" to Story 8.1. Epic 8.1 is the contacts seed. Do not fold that refactor into
8.1; it needs its own Story or a later action.

## Gate commands

Run from the repo root after every Story, in this order:

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

When a Story changes a design file (the C1, C2 or C3 edit, or a plan/API schema), also run from `designs/`:

```sh
python3 tools/render_records.py
python3 tools/render_api.py
uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py
```

A contract edit is the leader's commit, not a builder's.

## UAT harness

- **Plan:** `tests/uat/test-plan.md`, section 5 test case index. Add one row per case with the run result.
- **Cases:** `tests/uat/testcases/TC-8.<story>-<nn>-<slug>.md`, Given/When/Then, one scenario per case,
  every Given/When/Then/And line ends with two spaces, `$PROJECT_ROOT` and `$RUN_DIR` only.
- **Run folder:** `tests/uat/run/<YYYY-MM-DD>-<nn>/` with `evidence/`. Never reuse a folder.
- **VM:** `factory-lab` only. Start with `tart-box start` (headless) or `tart-box gui` for 8.6, which reads
  the screen. Stop with `tart-box stop` before the summary, and confirm with `tart-box status` and
  `tart list`.
- **Wait on a fact:** `tests/uat/harness/wait_until.sh <timeout> <interval> -- <check>`. Never a bare
  `sleep`.
- **Evidence:** pane captures, `.factory/` records, `git log factory/state`, CLI output, and one screenshot
  for 8.6. The product's own report is never the observation.
- **Environment:** the guest paths and the login-shell rule are in
  `current-situation-epic-8.md:25-36` and `AGENTS.md` section 15.

## Risks

| Story | Most likely break | Test that catches it |
| --- | --- | --- |
| 8.1 | The seed rewrites a DM list on the next start, or writes after the first session launched | `test_should_keep_a_delivery_manager_list_when_a_role_already_has_one`; `test_start_factory_usecase` order test |
| 8.1 | The seeded document fails the schema because `updated_by` is not `delivery-manager` | `designs/tools/check_data.py`; the schema test the leader adds with C1 |
| 8.2 | The PO still opens the PR first, so the User sees a plan before the question | `test_po_skill_plan_approval.py` ask-before-PR test; `TC-8.2-01` |
| 8.2 | The question is invisible to `status`, so the User is never told | `test_get_status_usecase.py` question count |
| 8.3 | The new path check refuses a valid Plan PR, blocking all planning | `test_should_open_the_plan_when_the_spec_path_is_writable`; `test_open_pr_usecase.py` |
| 8.3 | The plan reader rejects an existing plan after a schema change | `test_yaml_plan_repository.py`; `designs/tools/check_data.py` |
| 8.4 | `stop` prints progress but changes the exit code or boots the job out early | `test_should_keep_the_job_loaded_and_answer_cf601_when_the_stop_never_finishes`; `tests/e2e/test_factory_lifecycle.py::test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops` |
| 8.4 | The progress line reads a half-written `stop.json` and shows a wrong count | `test_should_count_one_fewer_agent_when_a_final_save_arrives`; the e2e stop run |
| 8.5 | The CLI path reads `registry/login.json`, or reports signed in when the status command failed | `test_should_read_no_login_file_when_the_cli_answers`; `test_should_answer_cf612_with_a_next_step_when_no_runner_and_no_login` |
| 8.5 | A second login child starts from the CLI, against AD-25 | `test_auth_socket.py`; the read use case has no spawn |
| 8.6 | The CLI writes the User's iTerm2 defaults instead of printing them | `test_macos_iterm_api.py` asserts no `defaults write` |
| 8.6 | A second window opens on every `celestia open` | `test_should_open_one_view_when_a_view_is_already_attached`; `TC-8.6-03` |
| 8.6 | The two-tab claim is accepted from tmux alone, with no screen observation | `TC-8.6-01` needs the VM window and a screenshot in `evidence/` |
