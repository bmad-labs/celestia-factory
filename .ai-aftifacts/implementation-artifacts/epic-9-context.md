# Epic 9 context pack — the court runs without a babysitter

Every later builder, verifier and reviewer brief links here. Story files stay under
`.ai-aftifacts/implementation-artifacts/`; this file holds the shared facts so a Story file can stay short.

## 1. Goal and success signal

**Goal.** Make the four failure shapes of the 2026-12-03 runs impossible, each with a test that fails
before the fix: a court that stops silently, a resumed Agent that reads an old shutdown notice, a build
accepted with no PR, a screen or budget that disagrees with the records (`SPEC.md:16-27`).

**Success signal.** A fresh court on `factory-lab` runs the documented demo end to end — plan, claim,
build, validate, review, merge — with no manual state edit; a `stop` then `start` mid-run resumes it; the
Labs tab, the Story state and the budget total match the records (`SPEC.md:208-212`).

**Scope guard.** Epic 9 executes an existing contract. Only files commit `003bdec` already changed are
design-approved; anything else is a `bmad-correct-course` item *before* code (`SPEC.md:183-196`).

## 2. Story table

All Story acceptance criteria: `.ai-aftifacts/planning-artifacts/epics.md:2211-2540`. Capability text:
`SPEC.md:29-181`. Findings: `.ai-aftifacts/specs/spec-factory-reliability/issue-map.md:7-54`.

| Story | Title | Cap. | FR / AD | Findings closed | One-line scope |
| --- | --- | --- | --- | --- | --- |
| 9.1 | A stop notice ends with its session | CAP-1 | FR-36, NFR-4; AD-1, AD-10 | D1, D5, D17, J18 | Scope a shutdown notice to its session; relaunch each open Lab's App Validator on `start`; an exclude pathspec is no holdout read |
| 9.2 | A `celestia` call never waits on its own input | CAP-2 | FR-34 | D2 (V1) | Flags never read stdin; no flags reads ready input only; open silent stdin is `{}` |
| 9.3 | The build-result waits for the PR and wakes the App Validator | CAP-3 | FR-8, FR-30; AD-6, AD-1 | D4, D5, J11, J12, J19, J20 | No `in-review` result and no Dev stop until remote branch and PR hold `HEAD`; `blocked` after `build_pr_wait_min`; wake DM and Lab App Validator; a turn end is not a run end |
| 9.4 | A setup Story reaches `main` | CAP-4 | FR-1; AD-23, AD-7 | D18, J13, J14, J10, J1 | `kind: setup` Story on `setup/<slug>` from `main`, PR to `main`, product files only, one Escalation on a refused sync, `celestia request sync-staging` |
| 9.5 | No work waits on an Agent that cannot take it | CAP-5 | FR-27, FR-34; AD-12, AD-3 | D6, J6, J15, J19 | One health problem per stranded owner, absent recipient or busy Agent with no progress; PO asks for Plan PR review; Lab contacts at `lab-create`; kills nothing |
| 9.6 | Start refuses a missing named skill | CAP-6 | FR-1, FR-42 | D3 | `install-check` and `start` refuse with a `CF` code naming the missing skill, the product path and the BMAD install command |
| 9.7 | The Labs tab and the budget tell the truth | CAP-7 | FR-45, NFR-3; AD-13 | D7, D8, D9, D19 | Placeholder found by tmux pane option; ended session keeps its pane with an end line; destroyed Lab closes panes; first-seen old meter reading is $0 today; status line names Role, model, effort, subagent count |
| 9.8 | Every command ends with a sentence | CAP-8 | FR-43, NFR-7 | D10, D11, D12 | `stop` prints a progress line and a terminal sentence; `status` answers `stopped` with exit 0; `open` judges the iTerm2 window and reports failures with a `CF` code |
| 9.9 | Small failures speak once | CAP-9 | FR-27 | D13, D14, D15 | No `depends_on changed from none` rows; one onboarding item per missing board; `stop` names each Agent it terminated; a cleared draft stays in a record |
| 9.10 | Agents address each other correctly | CAP-10 | FR-37 | D20 | Every Term Set name carries pronouns; `lab.created` records them; the User's pronouns come only from the User's value, else `they/them` |
| 9.11 | The User's words reach the Agent | CAP-11 | FR-5, FR-17, FR-20, FR-33 | J5, J6, J8, J24 | `inbox.item.text` carries GitHub words; `AskUserQuestion` denied `CF208`; the PO's split question is a draft Plan PR assigned to the User; Silver Escalation quotes the code |
| 9.12 | Gates judge the real thing | CAP-12 | FR-9, FR-31, FR-33, NFR-5 | J16, J17, J21, J22, J23, J25 | `criterion` results accepted; quality value from stdout only; only an unplanned package flagged; quick-flow Retro PR merges; `CF304` carries the failing check's output |
| 9.13 | The runner runs the code it deployed | CAP-13 | FR-25; AD-1 | J7, J26 | launchd job names the deployed runtime from the first `start`; the runner restarts itself after a deploy and adopts live sessions |
| 9.14 | Guards judge the command, not its text | CAP-14 | AD-9, AD-10, D12 | J2, J3, J4 | `gh` read only in command position; heredoc bodies are data; an unparsable command gets its own refusal; `gh run list/view` are reads; an outside-worktree write says so |

## 3. Build order

Approved order (`sprint-change-proposal-2026-12-04-journey-findings.md:46-50`): **9.2, 9.3, 9.11, 9.12,
9.4, 9.13, 9.1, 9.5, 9.14, 9.6, 9.7, 9.8, 9.9, then 9.10.** The proposal writes "then 9.6-9.9"; the
individual IDs follow the epic's own numbering, and 9.10 stays last because it touches every Role skill and
the contacts display that 9.5 settles.

| Step | Story | Why it cannot move earlier |
| --- | --- | --- |
| 1 | 9.2 | `agent_command.py:49` reads stdin before it looks at flags, so a call inside any command holding `<` can freeze. Every later Story is observed through the CLI; nothing else is measurable while a call can hang. |
| 2 | 9.3 | It is the only Story that produces a `validating` run and wakes the App Validator. 9.5's health row for "a `building` Story with no live Validator" would fire falsely before it. |
| 3 | 9.11 | It adds `inbox.item.text`. 9.3's `blocked` item and 9.12's `CF304` item both end in a User answer; without `text` that answer is a link. |
| 4 | 9.12 | Its gates decide the merge that 9.4's setup PR needs, and its `CF304` output is what 9.11's inbox item carries. |
| 5 | 9.4 | Setup Stories are how config and workflow changes reach `main` (AD-23), which 9.13's deploy and later Epic 9 Stories may need. |
| 6 | 9.13 | After it, every later Story's fix takes effect in the same run instead of waiting for a manual `start` — exactly what J26 showed. |
| 7 | 9.1 | Depends on 9.13 for the fix to reach the running runner, and on 9.3 for a real `start`/`stop` cycle to observe. |
| 8 | 9.5 | Its health rows need 9.1's relaunch and 9.3's validator wake, or every row would be a true symptom of an unbuilt owner. |
| 9 | 9.14 | Independent of the rest, but guards judge commands that 9.11 and 9.12 write as prose, so it is cheapest after them. |
| 10-13 | 9.6, 9.7, 9.8, 9.9 | Preflight, surfaces, terminal answers and noise: no other Story consumes them. |
| 14 | 9.10 | Changes every shipped Term Set and every Role skill; it must see 9.5's final contacts shape (`Neuvillette (he/him)`) and 9.7's status-line shape. |

**Settled, not a blocker.** 9.3 wakes the Lab's App Validator with a `build-result` item (same kind,
different `to`), which `skills/factory-validator/SKILL.md:56` already reads; no `inbox.item` value is
added (Q1). The order's only hard prerequisite is that 9.3's wake reaches the Validator before 9.5's
"no live Validator" row exists.

## 4. Per Story

Test files below exist unless marked *new*; test names follow `test_should_<outcome>_when_<condition>`.
"Design done" means commit `003bdec` already changed the file; "correct-course" means it did not.

### 9.1 — A stop notice ends with its session
- **Code.** `modules/talk/usecases/read_inbox_usecase.py` (reads and acks unacked items; no session
  scoping), `shared/domain/rules/shutdown_notice.py` (notice text, no `session_id`),
  `modules/control/usecases/stop_factory_usecase.py` (writes the notice),
  `modules/control/usecases/start_factory_usecase.py:152-155` (`running = self._launch_shared_agents(pin)`
  — no read of `labs.jsonl`, so an open Lab's App Validator is never relaunched),
  `modules/guarding/usecases/check_tool_use_usecase.py` + `shared/domain/rules/holdout_path.py` (the
  `:!`/`:(exclude)` pathspec).
- **Design done.** `P_INBOX_ITEM.schema.json` `session_id` (added by `003bdec`);
  `02-factory-records/inbox.item.md`; `AD-1` restart wording
  (`ARCHITECTURE-SPINE.md:106-130`) and `RD-4` (`reliability-decisions.md:44-53`).
- **Correct-course.** none.
- **First failing test.** `modules/talk/usecases/test_read_inbox_usecase.py` —
  `test_should_return_the_next_item_and_ack_the_old_notice_when_a_resumed_session_meets_a_shutdown_notice`.
  Second: `modules/control/usecases/test_start_factory_usecase.py` —
  `test_should_launch_the_app_validator_of_an_open_lab_when_start_runs`.
- **AC → test.** AC1 `session_id` on each notice → stop-factory test; AC2 old notice hidden, acked, next
  item returned, accepted within one tick → inbox test; AC3 notice after latest start returned → inbox
  test; AC4 open Lab validator relaunched before `start` answers and named → start test; AC5 exclude
  pathspec allowed, no `guard.alert`, no `holdout_read` → `test_check_tool_use_usecase.py`.

### 9.2 — A `celestia` call never waits on its own input
- **Code.** `shared/transports/cli/agent_command.py:47-52` (`params_from` calls `object_on_stdin` before
  any flag check) and `:55-68`, where `:59` is `text = source.read().strip()` — an unbounded read to EOF.
- **Design done.** `03-ingress-api/agent-commands.md` Input row states the new rule (`003bdec`).
- **Correct-course.** none.
- **First failing test.** `shared/transports/cli/test_agent_command.py` —
  `test_should_answer_without_reading_stdin_when_a_call_has_flags_and_an_open_silent_socket`. Keep a
  heredoc case and an `isatty` case green.
- **AC → test.** AC1 flags + open silent stdin answers → the test above (a socket pair or a pipe held
  open; assert the call returns and `read` was never called); AC2 heredoc object still the input →
  existing heredoc test; AC3 no flags + open empty stdin is `{}` → new case; AC4 the design row → a
  design-text test if the repo has one for `agent-commands.md`, else read-back only.

### 9.3 — The build-result waits for the PR and wakes the App Validator
- **Code.** `modules/delivery/usecases/read_build_result_usecase.py:104-106`
  (`if outcome is not None: self._bus.execute(StopSessionCommand(session.agent_id, STORY_END))` — any
  outcome, `blocked` included, ends the session), `:257-273` `_ring` (one `build-result` item to the DM,
  no PR check, no App Validator), `:137-170` `_read` (no remote-branch or PR read at all),
  `shared/domain/rules/build_result.py` (`build_outcome` from spec status only).
- **Design done.** `07-sequences/01-claim-and-build.puml:92-108` already orders push → PR →
  build-result → wake DM and App Validator; `designs/README.md:166` gives `building → validating` to the
  result.
- **Correct-course.** none. 9.3 rings the Lab's App Validator with a `build-result` item and a
  `WakeAgentCommand`; the validator skill already reads it (Q1).
- **First failing test.** `modules/delivery/usecases/test_read_build_result_usecase.py` —
  `test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head`.
- **AC → test.** AC1 no result, session keeps running → first test; AC2 remote branch + open PR hold
  `HEAD` → result with that head, session ends `story-end`, DM and Validator woken → one test with a
  fake `GitHubApi`; AC3 `build_pr_wait_min` passes → `blocked` with `no PR at <head>`; AC4 turn end at
  `draft`/`ready-for-dev`/`in-progress` writes nothing; AC5 PR appears later for a recorded head → one
  ring each to DM and Validator (idempotent by head); AC6 `final-save` with no stop → `story-end` and the
  record keeps it; AC7 Validator start moves the run to `validating` and `reviewing` still refuses
  `CF304` → `modules/story/usecases/test_set_run_state_usecase.py`.

### 9.4 — A setup Story reaches `main`
- **Code.** `modules/delivery/usecases/dispatch_story_usecase.py:223`
  (`branch = story_branch(command.story_id, slug)` — always a `story/` branch) and `:257`
  (`"kind": "story"` in `worktrees.json`); `shared/domain/rules/protected_path.py` already allows the
  setup row (`AD-23`, `:76-84`); `execute_request_usecase.py` for `pr open` target and the merge;
  `modules/delivery/commands/handlers/sync_staging_handler.py:34` (no `done_diff_only` caller).
- **Design done.** AD-23 setup row (`ARCHITECTURE-SPINE.md:558`); AD-7 branch list (`:244-255`).
- **Correct-course.** none. AD-6/AD-7 already own the sync's status-only `done`; the contradictory
  `modules.md` row is a tier-detail doc fix (§9.5, Q4).
- **First failing test.** `modules/delivery/usecases/test_dispatch_story_usecase.py` —
  `test_should_branch_from_main_on_a_setup_branch_and_record_kind_setup_when_the_story_kind_is_setup`.
- **AC → test.** AC1 branch + `kind` → first test; AC2 Protected hook allows config and workflows, `push`
  accepts, `pr open` targets `main` → `test_check_tool_use_usecase.py` + `celestia push`/`pr open` tests;
  AC3 product files only, `done` on `staging` after the merge → merge-path test; AC4 refused sync opens
  one Escalation naming conflicting paths and `celestia request sync-staging` retries → sync handler test;
  AC5 `feature`/`fix` unchanged → existing dispatch tests stay green.

### 9.5 — No work waits on an Agent that cannot take it
- **Code.** `shared/domain/rules/health_digest.py` (`stuck_labs:50`, `stale_claims:80` — no row for a
  run state with no live owner, no help request to an absent Agent, no busy-without-progress row);
  `modules/sessions/commands/handlers/wake_agent_handler.py:101-104`
  (`if status == SessionStatus.BUSY: return self._done(...)` — sends nothing to a busy Agent, by design);
  `shared/domain/rules/contacts_seed.py:5` (`seed_lists(term_set, started)` — no Lab member pairs);
  `skills/factory-po`, `skills/factory-delivery-manager`, `skills/factory-review-lead` (timed recheck
  promises).
- **Design done.** AD-3 adds Lab contacts at `lab-create` (`ARCHITECTURE-SPINE.md:152-160`); AD-12 fixes
  the wake ladder and the no-wake-to-busy rule (`:358-372`); `configuration.md` holds
  `busy_no_progress_min` (`RD-1`, `reliability-decisions.md:7-19`).
- **Correct-course.** none.
- **First failing test.** `shared/domain/rules/test_health_digest.py` —
  `test_should_report_one_problem_naming_the_lab_and_story_when_a_building_run_has_an_in_review_result_and_no_live_validator`.
- **AC → test.** AC1 stranded next owner → first test; AC2 help request to an absent Agent → help-request
  rule test; AC3 busy + unacked + no transcript growth → row names Agent, oldest item, oldest child
  command, and no process is killed; AC4 in-Epic Plan PR review → skill-text test + PO wake; AC5
  `lab-create` contacts → `test_contacts_seed.py`; AC6 `waiting` Agent → one row and one User notice.

### 9.6 — Start refuses a missing named skill
- **Code.** `shared/transports/cli/install_check.py:62-78` (`run_install_check` iterates
  `REQUIRED_TOOLS` only: no skill read) and `modules/control/usecases/start_factory_usecase.py:118-131`
  (blueprint, pin, login, sync, runtime — no skill preflight).
- **Design done.** none needed; FR-1 and AD-22 give the refusal form
  (`SPEC.md:93-100`).
- **Correct-course.** none.
- **First failing test.** `shared/transports/cli/test_install_check.py` —
  `test_should_refuse_with_a_cf_code_naming_the_skill_and_the_product_path_when_a_role_skill_is_missing`.
- **AC → test.** AC1 exit 3 + `CF` code + one sentence naming skill and path → first test; AC2 fallback
  also missing → names both; AC3 the sentence names the BMAD-METHOD 6.12.4 install command and installs
  nothing → assert the message and that no install command runs; AC4 both exist → one line per checked
  skill group.

### 9.7 — The Labs tab and the budget tell the truth
- **Code.** `shared/api/impl/tmux_cli_api.py:40` and `:130`
  (`self._placeholders[tab] = fields[0]` — the placeholder id lives in CLI process memory, so the runner
  never sees it), `:132-135` (`_drop_placeholder` only from the instance that made it);
  `modules/sessions/usecases/stop_session_usecase.py` (kills the pane today);
  `modules/metering/usecases/sum_meters_usecase.py:158-164`
  (`if old is None: return MeterBaseline(reading.cost_usd, 0.0, today, role)` — first-seen old reading
  counts in full); `apps/statusline_app.py` (line without Role, model, effort, subagent count).
- **Design done.** `04-egress-api/tmux.md` keep-pane and close-pane rows plus the
  `@celestia-placeholder 1` option; `05-claude-code-integration/status-line.md` new line format; AD-13
  first-seen-old-reading rule (`ARCHITECTURE-SPINE.md:375-382`); `RD-3`, `RD-5`.
- **Correct-course.** none for the shape. Q2 is settled: measure the real status-line input on
  `factory-lab` first, then fall back to the transcript subagent count and `session.started` effort.
- **First failing test.** `modules/metering/usecases/test_sum_meters_usecase.py` —
  `test_should_add_zero_to_today_when_a_first_seen_session_has_a_reading_from_an_earlier_day`. Then
  `shared/api/impl/test_tmux_cli_api.py` —
  `test_should_kill_the_placeholder_pane_opened_by_another_instance_when_the_first_lab_agent_opens`.
- **AC → test.** AC1 placeholder killed by option, one pane per Agent → tmux test across two instances;
  AC2 ended session keeps `session ended <reason> at <time>` → stop-session test; AC3 `lab-destroy`
  closes panes → destroy test; AC4 old reading $0 and Role from `sessions.jsonl` → meter test; AC5 new
  session counts in full → meter test; AC6 the exact status-line string with `0 sub` → `test_statusline_app.py`.

### 9.8 — Every command ends with a sentence
- **Code.** `shared/transports/cli/runner_commands.py:215-243` (`stop`), `:246-252` (`_status`),
  `shared/transports/cli/iterm_view.py:56-70` (`view_attached` judges a tmux control client, so a stale
  client answers "already open" while iTerm2 is closed), `macos_iterm_api.py` (raw AppleScript error path).
- **Design done.** `tmux.md` and `AD-1` D26 (`ARCHITECTURE-SPINE.md:106-130`); `CF` codes in
  `error-codes.md` (`003bdec` added `CF208` only).
- **Correct-course.** `CF613 VIEW_FAILED` for a view that cannot open — pending §9.2.
- **First failing test.** `shared/transports/cli/test_iterm_view.py` —
  `test_should_open_a_window_when_iterm2_is_closed_and_a_stale_tmux_client_exists`.
- **AC → test.** AC1 progress every 5 s and `Stopped. No Agent runs.` exit 0 → `test_runner_commands.py`;
  AC2 `status` answers `stopped` exit 0 → runner-commands test; AC3 `open` opens despite a stale client →
  first test; AC4 a failed view carries a `CF` code and one sentence, no raw AppleScript → fault test.

### 9.9 — Small failures speak once
- **Code.** `shared/domain/rules/health_digest.py:159-166` (`dependency_changed` turns every open
  `plan:depends-on:<id>:<digest>` key into a row; the producer is
  `modules/clocks/usecases/run_health_digest_usecase.py:139`, which keys on a digest with no previous
  revision to diff); `shared/domain/rules/board.py` (a missing board raises a row per sync);
  `modules/sessions/usecases/stop_session_usecase.py` + stop summary (no per-Agent terminated list);
  no `celestia hold <agent> --clear-draft` exists (grep of `runtime/celestia` finds no `clear-draft`).
- **Design done.** `RD-2` (`reliability-decisions.md:21-31`) fixes the command and its record; `RD-5`
  fixes the end line.
- **Correct-course.** none for the record. `hold.draft-cleared` and the `--clear-draft` flag are pending
  §9.4 (Q5); build the command inside this Story.
- **First failing test.** `shared/domain/rules/test_health_digest.py` —
  `test_should_report_no_dependency_row_when_a_plan_merge_only_changes_a_depends_on_from_none`.
- **AC → test.** AC1 no `depends_on changed from none` row, diff against the previous plan revision →
  first test; AC2 one onboarding item per missing board → board test; AC3 `stop` names every terminated
  Agent and why → stop test; AC4 cleared draft text in a record → `hold --clear-draft` test.

### 9.10 — Agents address each other correctly
- **Code.** `runtime/config/term-sets/teyvat.toml:9-13` and `enterprise.toml` (`[names]` maps Role to a
  bare string); `shared/domain/entities/config.py:101` (`names: Mapping[str, str]` — no pronouns);
  `shared/domain/rules/display_names.py`; `lab_naming_prompt` (asks for names only); the `lab-create`
  path in `execute_request_usecase.py` (writes `lab.created` without pronouns).
- **Design done.** `06-data-modeling/term-set.schema.json` `$defs.nameEntry` (string **or** object with
  `pronouns`); `P_LAB_CREATED.schema.json` `dev_pronouns`/`validator_pronouns`; `lab.created.md`.
- **Correct-course.** none. The shipped sets ship objects, so `teyvat.toml` and `enterprise.toml` gain
  `pronouns`; the schema keeps its `oneOf` (Q3).
- **First failing test.** `shared/domain/rules/test_display_names.py` —
  `test_should_read_they_them_when_a_term_set_name_has_no_pronouns`, plus a shipped-set test that fails on
  each name without pronouns.
- **AC → test.** AC1 every shipped name has pronouns and a test fails without → shipped-set test over
  both `.toml` files; AC2 Lab prompt returns pronouns and `lab.created` records them → lab-create test;
  AC3 the User's entry with no pronouns reads `they/them`, never inferred → display-names test.

### 9.11 — The User's words reach the Agent
- **Code.** `modules/talk/usecases/read_inbox_usecase.py` + `modules/talk/models/presenters/inbox_presenter.py`
  (item carries `ref` only); `shared/domain/rules/render_settings.py:54-80` (deny rules for holdout,
  secrets, login — none for `AskUserQuestion`) and `runtime/settings/*.json` `PreToolUse` blocks;
  `skills/factory-po` (split question in the pane); `execute_request_usecase.py:403` and
  `shared/domain/rules/silver_review.py` (Silver text).
- **Design done.** `P_INBOX_ITEM.schema.json` `text` (max 4000); `error-codes.md` `CF208`
  (`PANE_QUESTION_DENIED`); `hooks.md` (deny `AskUserQuestion`); `designs/README.md:223` D12 wording.
- **Correct-course.** none.
- **First failing test.** `modules/talk/usecases/test_read_inbox_usecase.py` —
  `test_should_carry_the_users_words_in_text_and_keep_the_link_in_ref_when_a_user_reply_arrives`.
- **AC → test.** AC1 `text` + `ref` on reply/review/issue → first test (replay Escalation #44 text from
  `tests/uat/run/2026-12-03-journey/evidence/uj2-escalation-44.txt`); AC2 `AskUserQuestion` denied
  `CF208` → `test_render_settings.py` + hook test; AC3 Plan PR as draft with read-back and question at
  top, assigned to the User → PO skill test / PR body test; AC4 Silver Escalation quotes each code and a
  real recommendation → `test_silver_review.py`.

### 9.12 — Gates judge the real thing
- **Code.** `modules/story/models/requests/holdout_result_request.py:19-26` (fields end at `story_id`;
  no `criterion`), `apps/quality_app.py:223`
  (`return completed.returncode, f"{completed.stdout}\n{completed.stderr}"` — stderr reaches the value),
  `shared/domain/rules/risk_flags.py:84-102` (`dependency_flags` flags every added name; no planned list),
  `shared/domain/rules/retro_pr_only.py:46-47`
  (`if DM_SPRINT_STATUS not in tree: return DM_SPRINT_STATUS` — a quick unit has no such file, so every
  quick-flow retro is refused), `shared/domain/rules/review_packet.py:28` (the `CF304` detail).
- **Design done.** `designs/README.md:108` already allows `{scenario_id or criterion, ...}`;
  `06-data-modeling/factory-plan.schema.json` `dependencies` (`003bdec`); `RD-8`.
- **Correct-course.** none for the code. `inbox.item.detail` is pending §9.3 (Q6); `CF304`'s sentence
  carries the summary and the tail either way.
- **First failing test.** `shared/domain/rules/test_retro_pr_only.py` —
  `test_should_accept_a_quick_unit_retro_pr_when_it_adds_only_the_retrospective_document`. Then
  `test_risk_flags.py` and an `apps/test_quality_app.py` stderr case.
- **AC → test.** AC1 uncovered Story accepted on `criterion` records → story request test +
  `test_record_holdout_result_usecase.py`; AC2 value from stdout only → quality app test; AC3 only a
  package outside `dependencies` flagged → risk-flags test; AC4 quick-flow Retro PR merges → retro test;
  AC5 `CF304` and DM item carry the check summary and last lines → review-packet test.

### 9.13 — The runner runs the code it deployed
- **Code.** `apps/cli_app.py:18` (`RUNTIME = Path(__file__).resolve().parents[2]` — the User's checkout)
  passed at `:210` (`runner_job(repo(), home, RUNTIME, uv)`); `shared/transports/cli/runner_commands.py:62-80`
  (`runner_job` already takes a `runtime` path, so the defect is the caller);
  `modules/control/usecases/deploy_runtime_usecase.py:59-97` (deploy and digest; no runner restart),
  `:89-97` (`execute_for_start`, compares SHA and digest).
- **Design done.** AD-1 now states the self-restart and the deployed-runtime path
  (`ARCHITECTURE-SPINE.md:106-130`, added by `003bdec`).
- **Correct-course.** none.
- **First failing test.** `shared/transports/cli/test_runner_commands.py` —
  `test_should_name_the_deployed_runtime_in_the_launchd_job_when_start_writes_the_plist`.
- **AC → test.** AC1 first `start` after install names the deployed runtime → first test; AC2 a `main`
  merge that changes the runner restarts it after the sessions restart, adopts live sessions, and the next
  request runs new code → `test_deploy_runtime_usecase.py` + one adoption test.

### 9.14 — Guards judge the command, not its text
- **Code.** `shared/domain/rules/gh_write_command.py:8-15` (`READ_SUBCOMMANDS` has no `run` group, so
  `gh run list` is a write), `:34-39` (any `ValueError` is a write), `:42-46`
  (`shlex.shlex(command)` over the whole line, heredoc body included). Verified today:
  `is_gh_write("gh run list") is True`, `is_gh_write("gh run view 12") is True`, and
  `is_gh_write("celestia wiki write <<'MD'\nThe User's board\nMD") is True`.
  `shared/domain/rules/protected_path.py:129-131` (outside-worktree refusal says Protected).
- **Design done.** `AD-9` (`ARCHITECTURE-SPINE.md:291-306`) and `AD-10` (`:309`); `guard.alert` codes in
  `error-codes.md`.
- **Correct-course.** `CF209 GUARD_UNPARSEABLE` for a command the parser cannot read, in place of
  `CF204` — pending §9.1 (Q7).
- **First failing test.** `shared/domain/rules/test_gh_write_command.py` —
  `test_should_allow_a_wiki_write_with_a_heredoc_body_when_the_body_holds_an_apostrophe`.
- **AC → test.** AC1 heredoc body allowed → first test; AC2 unparsable refused with its own code and
  message, not `CF204` → new code test; AC3 `gh run list`/`gh run view` allowed → read-table test; AC4 an
  outside-worktree `Write` refusal names the worktree → `test_check_tool_use_usecase.py`.

## 5. Cross-Story shared resources and collisions

| Shared thing | Stories | Collision rule |
| --- | --- | --- |
| `P_INBOX_ITEM.schema.json` (`session_id`, `text`; `detail` pending §9.3) | 9.1, 9.3, 9.11, 9.12 | One record schema, four Stories. `session_id` and `text` already landed; `detail` waits for §9.3. Never edit the generated `P_*` render by hand. |
| `inbox.item` writers | 9.1 (ack/hide), 9.3 (`_ring`, two items: DM and Lab Validator), 9.5/9.9 (health), 9.11 (`text`) | Serialise 9.1 then 9.3 then 9.5/9.11 on `inbox.py` rules; each Story adds its own request id key. |
| `shared/domain/rules/health_digest.py` | 9.5, 9.9 | 9.5 adds rows, 9.9 removes noise. Build 9.5 first or the 9.9 diff will conflict on the same functions (`stuck_labs`, `dependency_changed`, `new_problems`). |
| `modules/delivery/usecases/execute_request_usecase.py` (1,654 lines, 73 methods per `deferred-work.md:465`) | 9.4, 9.11, 9.12 | Highest-collision file in the Epic. One Story per round; a rebase after each merge. Do not "clean up" while editing. |
| `shared/transports/cli/iterm_view.py` + `shared/api/impl/tmux_cli_api.py` | 9.7, 9.8 | 9.7 changes the placeholder option and pane lifetime; 9.8 changes `view_attached`. Build 9.7 first (order says 9.8 later), then 9.8 reads the new pane shape. |
| `shared/domain/rules/render_settings.py` + `runtime/settings/*.json` | 9.10, 9.11 | 9.11 adds the `AskUserQuestion` deny; 9.10 makes every Role skill read pronouns. Both touch the same templates and the `broken_pins` check. |
| `modules/control/usecases/start_factory_usecase.py` | 9.1, 9.6, 9.13 | 9.1 adds the Lab validator relaunch, 9.6 a skill preflight, 9.13 a job reload. Order keeps them apart (9.13, 9.1, then 9.6). |
| `factory.toml` `[timeouts]` | 9.3 (`build_pr_wait_min`), 9.5 (`busy_no_progress_min`) | Both keys are already in `configuration.md`; add each in its own Story, never hard-code. |
| `runtime/config/term-sets/*.toml` and every `skills/factory-*` | 9.5, 9.10, 9.11 | 9.10 is last for this reason: 9.5 changes DM/PO/Review Lead behaviour, 9.11 the PO split question. |
| `modules/delivery/commands/handlers/sync_staging_handler.py` | 9.4 only | 9.4 owns both the `done` write and the Escalation; keep it one Story. |
| `shared/domain/rules/gh_write_command.py` | 9.14 only | Isolated; safe to build in parallel if the runner has capacity. |

## 6. Deferred work this Epic closes, and what it does not

Closes:

- `deferred-work.md:483` — the `CF412` Retro refusal's false "PR changes sprint-status.yaml" clause: 9.12's
  AC4 makes it fire only on a real deletion, so the message must change with it.
- `deferred-work.md:222` — answered as not needed: 9.3 rings the App Validator with the existing
  `build-result` item kind and a wake (Q1), so no new `inbox.item` value is added.
- `deferred-work.md:105` (partly) — `modules.md:165` drift list vs the sync: 9.4 rewrites the sync handler.
- The 2026-11-02 stop silence (`deferred-work.md:82-84`) — 9.8 AC1 asks for a progress line every 5 s.

Does not close:

- `deferred-work.md:495` — `install-check` does not run `auth status`. 9.6 adds a skill preflight, not an
  auth read. It is adjacent (`install_check.py`) but outside 9.6's acceptance criteria.
- `deferred-work.md:474` — `install-check` cannot prove an installed `_bmad/custom` file landed. Same
  reason: 9.6 checks skills the Role skills name.
- `deferred-work.md:465` — `ExecuteRequestUseCase` size. 9.4, 9.11 and 9.12 all touch it, so the risk
  grows; the split needs its own refactor Story and must not be folded into an Epic 9 Story.
- `deferred-work.md:508` — publishing runs before the state commit in `publishing_controller.py:27-32`.
  9.13 restarts the runner and 9.4 adds a sync, but neither isolates the publish step.
- `deferred-work.md:16,28-29` — wake step 4 and the unproven-wake ledger. 9.5 reports a stuck Agent; it
  does not build the resume rung.
- `deferred-work.md:9-10` — a detached grandchild `celestia` call binds as the User. 9.2 removes the hang,
  not the identity gap (AD-2).

## 7. Leader decisions (settled)
**Q1. No new `inbox.item` value.** 9.3 writes one `build-result` item to the Lab's App Validator (same
kind, different `to`) plus a `WakeAgentCommand`, and the DM keeps its own `build-result` item. The
validator skill already reads it: `skills/factory-validator/SKILL.md:56` — "An `in-review`
`run.build-result` item means the Story is ready to check"; the order is
`07-sequences/01-claim-and-build.puml:108`. No schema change; `deferred-work.md:222` is answered as
not needed.

**Q2. Measure first.** 9.7 starts with one captured status-line input on `factory-lab`. If the input
lacks the subagent count, count subagent starts with no end in the session transcript; if it lacks
effort, read it from `session.started` (`SPEC.md:234-240`).

**Q3. Shipped sets ship objects.** `term-set.schema.json` keeps its `oneOf`, so a product file may still
write a bare string; the shipped-set test is the gate, so `teyvat.toml` and `enterprise.toml` must carry
`pronouns`.

**Q4. Resolved by canon, no behaviour change.** AD-6 (`ARCHITECTURE-SPINE.md:238-245`) and AD-7 (`:252-258`)
already give the setup Story's status-only `done` to the runner during the `main` → `staging` sync.
`modules.md` "SyncStagingCommand" row (`:190`) contradicts them and is a tier-detail doc fix (§9.5).

**Q5. Build RD-2's command inside 9.9**, pending the design clause for the `--clear-draft` flag and its
record kind (§9.4). AC4 cannot be observed otherwise.

**Q6. No design change.** `04-egress-api/github.md:37` already reads `output.title` and `output.summary`,
and the Factory's own check body writes the failing reason to both
(`shared/domain/rules/quality_contract.py:294-305`). The `request.refused` message has no length cap, so
`CF304` carries the summary and the tail in its one sentence, and the DM item points at the record.

**Q7. Pending the `CF209` design clause** (§9.1).

**Q8. Environment.** The first live court turn proves the guest auth. An auth fault is `NOT RUN`, never a
Story result.

## 8. Environment and gates

### Gate commands (run after every implementation or fix, in this order, from the repo root)

1. `uv run --no-project --with ruff==0.17.3 ruff format --check`
2. `uv run --no-project --with ruff==0.17.3 ruff check`
3. `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`
4. `node --test "installer/**/test_*.mjs"`

Story 9.6 also needs the installer test, because `installer/install.mjs:268` runs `celestia install-check`.
Story 9.12 also needs the `quality_app` tests under `runtime/celestia/apps/test_quality_app.py`.

### Working rules

- Work on a branch, never on `main` or `staging`; branch names `<type>/<slug>`. Never commit, merge or
  push without the User's approval in the session. No `Co-Authored-By` trailer; Conventional Commits
  (`AGENTS.md` §6, §11).
- Never edit `epics.md`, the PRD, the spine or `designs/` during a build; a needed change goes through
  `bmad-correct-course` first. Never build a `[POST-MVP]` rule (sandbox profiles, rulesets, AD-24).
- Design sources: `designs/README.md` (naming canon), then the folder the Story touches.

### VM facts for UAT

- Every UAT runs on the Tart VM `factory-lab`, never on the host and never in a Linux container. The agent
  starts it with `tart-box start`, stops it with `tart-box stop`, and writes the result only after
  `tart-box status` reports `tart-box: factory-lab is off` (`AGENTS.md` §15).
- A run that needs a visible window uses `tart-box gui` (headless `start` leaves `cua-vm` with no window).
  Enable `cua-vm` tools once per agent session with `tart-box start-mcp`.
- Guest paths: Factory checkout `/Users/admin/celestia-factory`, scratch product
  `/Users/admin/uat/celestia-factory-test`, CLI shim
  `~/.celestia/bmad-labs-celestia-factory-test/bin/celestia`, Claude Code 2.1.308 at
  `~/.celestia/tools/claude/2.1.308/claude`.
- Evidence is observed, never the product's own report: copy pane captures, records, logs and meter files
  into `tests/uat/run/<date>-<nn>/evidence/`. Read an Agent's own words from
  `$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl` (map `agent_id` to `session_id` through
  `registry/sessions.json`); a pane capture scrolls, so it is evidence beside the record, never the pass
  condition.
- Wait on a fact with `tests/uat/harness/wait_until.sh <timeout> <interval> -- <check>`; never a bare
  `sleep` and never a blocking foreground command.

### Credentials caveat

The guest's Claude auth is **unverified this session**. An SSH `claude auth status` answers
`loggedIn: false` on the guest by design: the login keychain is locked to the SSH process, while the
court's Agents read the GUI session's keychain through the launchd runner. Test the court, not the SSH
shell (`AGENTS.md` §15). A guest turn that answers "Your organization has disabled Claude subscription
access for Claude Code" is an environment fault: stop the case `NOT RUN`, quote the line, and tell the
User.

### UAT convention

- Cases: `tests/uat/test-plan.md` and `tests/uat/testcases/TC-<story>-<nn>-<slug>.md`, Given/When/Then,
  one scenario per case, commands using `$PROJECT_ROOT` and `$RUN_DIR`. Write them during the build and
  run them at the end of the Story, after the four gate commands pass.
- Record the result in the Story spec's `## Verification`: case id, PASS/FAIL/BLOCKED, run folder. State
  the harness gate first; when the agent cannot drive and observe, write the case and mark it BLOCKED with
  the missing harness.
- A Story with no user-visible behaviour (9.2's stdin rule, proved by a unit test) needs no UAT; say so in
  its spec.

## 9. Design clauses pending the User's approval

None of these is approved yet. No Story may code against one until `bmad-correct-course` lands it. Tier is
the design package's own: the record schemas and the `CF` table are contract changes, a row correction is
detail.

| # | File | Current text | Intended text | AC | Tier |
| --- | --- | --- | --- | --- | --- |
| 9.1 | `01-project-structure/error-codes.md`, after `CF208` (`:25`) | `CF208 PANE_QUESTION_DENIED` is the last refused row before `CF301` | New refused row `CF209 GUARD_UNPARSEABLE`: the command cannot be parsed, so the guard refuses it and names that; the `PreToolUse` hook answers this instead of `CF204` | 9.14-2 | contract |
| 9.2 | same file, after `CF612` (`:58`) | `CF612 LOGIN_REQUIRED` is the last failed row | New failed row `CF613 VIEW_FAILED`: the iTerm2 view cannot open; one sentence, no raw AppleScript error | 9.8-4 | contract |
| 9.3 | `02-factory-records/P_INBOX_ITEM.schema.json` + `inbox.item.md` | no `detail` field (`:43-58` holds `summary`, `session_id`, `text`) | Optional `detail`, string, max 4000: the failing check's summary and last output lines on the DM's item about a red check. Chosen over `text`, which the schema defines as the User's own words | 9.12-5 | contract |
| 9.4 | `03-ingress-api/user-control.md`, the `control.hold` request schema, `02-factory-records/_catalog.json` + new `P_HOLD_DRAFT_CLEARED.schema.json` | `control.hold` takes the Agent and the hold flag only; the catalog has no `hold.draft-cleared` kind | Add `--clear-draft` to the command and its request; add record kind `hold.draft-cleared` with the cleared text, agent id, session id and time. Behaviour stays as `RD-2` decides | 9.9-4 | contract |
| 9.5 | `01-project-structure/modules.md` | `:178` ends "`WakeAgentCommand` to the DM"; `:190` says the sync "writes no `done` commit"; `05-claude-code-integration/hooks.md` holdout row says nothing about pathspecs | `:178` adds the Lab App Validator `build-result` wake; `:190` removes the no-`done` sentence, since AD-6/AD-7 own it; the holdout row states that a `Bash` exclude pathspec (`:!`, `:(exclude)`) is no read and sets no `holdout_read` | 9.1-5, 9.3-2 | detail |
