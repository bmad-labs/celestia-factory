---
title: 'Story 4.6: Hide Holdout Scenarios from everyone but the App Validator'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'ebb5b766a058fa786a6a8db392b8549543c71284'
context:
  - '.ai-aftifacts/implementation-artifacts/epic-4-context.md'
deferred:
  - summary: >-
      `holdout_read` marks a denied attempt, not a read: a `Bash` read that succeeds writes no alert, so its
      transcript may be resumed by a non-Validator Role.
    evidence: >-
      AD-10 sets the flag from a `guard.alert` with `rule: holdout-read` (`ARCHITECTURE-SPINE.md:321`), and
      only a deny writes that alert (`guard.alert.md:26`). A successful `Bash` read is an accepted MVP risk
      (`ARCHITECTURE-SPINE.md:318`) and leaves no trace. Blocker: a holdout-text detector in a transcript,
      which no Story owns; the Epic 4 proposal took this conservative reading
      (`sprint-change-proposal-2026-11-03-epic-4-open.md:364-371`). Severity: medium.
  - summary: >-
      The settings deny rule covers the `Read` tool only; a `Grep` or `Glob` call that names the holdout
      folder is refused by the hook alone.
    evidence: >-
      AD-10 names one rule, `Read(//<abs>/holdouts/**)`, for the `Read` tool and subagents
      (`ARCHITECTURE-SPINE.md:317`); `configuration.md:150` repeats it. Whether 2.1.308 applies it to
      `Grep` and `Glob` is unverified, so the hook is their only proven guard (`hooks.md:33`). Blocker: a
      measured behavior, then a design clause naming those rule forms. Severity: low.
  - summary: >-
      A replayed `hook.alert` marks the session and wakes the DM a second time.
    evidence: >-
      `DrainSpoolUseCase` replays a spooled report through `RecordAlertUseCase` (`modules.md:213`); the
      record is idempotent by `request_id`, but the registry write and the wake run again, and the wake proof
      window swallows the second ring (`wake_agent_handler.py:60-70`). Blocker: an "appended" flag on
      `RecordRepository.append`. Severity: low.
  - summary: >-
      `configuration.md:150` and `ARCHITECTURE-SPINE.md:317` write the deny rule as `Read(//<abs>/holdouts/**)`,
      one absolute path, while the rendered rule must cover worktrees that do not exist yet.
    evidence: >-
      A settings file is written once, at launch, and a Lab or Story worktree appears after it
      (`session_worktree.py:16-22`, `story_worktree.py:17-19`), so the shipped rule uses two worktree globs
      (`work/<role>`, `work/<lab>/<story-…>` or `work/<lab>/validator`). Blocker: a `bmad-correct-course`
      pass that says `<abs>` may be a worktree pattern. Severity: medium.
  - summary: >-
      A spooled `hook.alert` records the alert and wakes the DM but never sets `holdout_read`, so an alert
      replayed after a runner crash leaves its session unflagged.
    evidence: >-
      The spool file is writable by any process that reaches it, and a line names its own `agent_id` and
      `session_id`, so a replay binds no caller (AD-2). A flag from it would let a forged line flag a real
      peer and drop that peer's transcript; the live `hook.alert` path binds the caller and owns the flag
      (AD-10). A genuine alert spooled while the runner was down therefore loses its flag until that
      session's next denied call. Blocker: a spool line that proves its caller, which needs an authenticated
      writer the hook does not have. Severity: medium.
  - summary: >-
      `modules.md:205` does not list the registry `holdout_read` write under `observing`.
    evidence: >-
      AD-10 gives the flag to the alert path (`ARCHITECTURE-SPINE.md:321`) and the write lands in
      `RecordAlertUseCase`, but `modules.md:205` names only the alert record and the wake. Blocker: the same
      `bmad-correct-course` pass as the wildcard rule. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Holdout Scenarios stay plain files under `.ai-aftifacts/planning-artifacts/holdouts/`, and nothing
hides them: no settings template carries a deny rule (`runtime/settings/dev.json:11-22`), the `PreToolUse` hook
denies Protected writes and `gh` writes only (`check_tool_use_usecase.py:47-53`), the registry schema has
`holdout_read` with no setter (`registry-sessions.schema.json:90`), and the relaunch path resumes any transcript
(`relaunch.py:26`). So the Dev Agent can build to pass the hidden checks.

**Approach:** Guard that one folder at three layers, for every Role but the App Validator: a rendered
`permissions.deny` rule, a `PreToolUse` tripwire (`CF203`, `guard.alert`, DM wake), and a registry flag that
stops a resume. The files do not move and are not encrypted.

## Boundaries & Constraints

**Always:** the Validator's own read passes; a `Bash` call is matched on `command` only, never `description`;
an uncertain case denies; an alert carries a path or the command's first word, never holdout text; the
Validator's settings carry no deny rule.

**Never:** encrypt or move the holdouts; stop the PO from writing holdout drafts, which stay write-only
(`skills/factory-po/SKILL.md:376`); claim the git-history leak is closed; refuse `CF203` on a write tool, which
`CF202` and the AD-23 row already answer (`protected_path.py:107-141`).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| SETTINGS | non-Validator Role launch | rendered file holds `Read(//<home>/work/*/…/holdouts/**)` and `Read(//<home>/work/*/*/…/holdouts/**)` | validator render holds no deny |
| FILE READ | non-Validator `Read` of a holdout path | deny `CF203`, one `guard.alert` `rule: holdout-read` | runner down: deny stands, alert spooled |
| BASH | `command` names a holdout path | deny `CF203`, alert `target` is `cat` | N/A |
| DESCRIPTION | `description` names a holdout, `command` does not | allow, no alert | never matched |
| VALIDATOR | `Read` of a holdout path | allow, no alert | N/A |
| RESUME | registry entry `holdout_read: true`, non-Validator | launch starts fresh: `resume_session_id` is `None` | Validator resumes |
| COMMAND | `celestia` command naming a holdout path | `CF103` | exists today: `rpc_server.py:227-228` |

</frozen-after-approval>

## Code Map

- `shared/domain/rules/render_settings.py:44-53` -- `broken_pins` gates every launch; the deny pin goes here.
- `runtime/settings/*.json` (seven) -- `permissions` block at `:11-22`; six get `deny`, `validator.json` does not.
- `modules/sessions/commands/handlers/launch_session_handler.py:229-256,265-300` -- renders and pins a launch; `_session` builds the entry.
- `shared/domain/rules/holdout_path.py:14-17` -- `is_holdout`, the one path test; `first_holdout` feeds `CF103`.
- `modules/guarding/models/requests/check_tool_use_request.py:48-64` -- `is_write`, `command`, `paths`; add the read-target accessor.
- `modules/guarding/usecases/check_tool_use_usecase.py:47-94` -- one `execute`, one `_report`; reuse `_report`.
- `modules/observing/usecases/record_alert_usecase.py:15-42` -- runner-side alert writer; `runner_app.py:868` builds it.
- `shared/domain/entities/session.py:9-33` -- registry entity; `story_id` shows the optional-field pattern.
- `shared/files/repositories/json_registry_repository.py:63-108` -- `_session`/`_entry`; `story_id` is written only when set.
- `modules/sessions/usecases/relaunch.py:11-54` -- the one resume decision.
- `modules/sessions/usecases/refresh_session_status_usecase.py:256-263` -- the tick's resume, `entry` in hand.
- `shared/domain/entities/shutdown.py:30-35,120-128,180-190` -- `Relaunch` carried after the entry is gone; `stop.json` has no schema (`06-data-modeling/README.md:34`).
- `modules/sessions/usecases/restart_on_signal_usecase.py:114-125` -- builds `Relaunch` from the entry.
- `modules/observing/usecases/fakes.py` -- `FakeRegistry` has no `save`; add it.
- Not to change: the `protected_path` rows, `first_holdout`'s nesting walk, `skills/factory-validator/SKILL.md:108`.

## Tasks & Acceptance

**Execution:**
- [x] `render_settings.py` -- add `holdout_deny_rules(home)` and a deny check in `broken_pins(settings, marker, required_deny=())` that accepts only `Read(//…/holdouts/**)` -- one rule per worktree depth, because a settings file is written once and later worktrees appear. Test `test_render_settings.py`.
- [x] `runtime/settings/{po,architect,delivery-manager,review-lead,operations-director,dev}.json` -- add `permissions.deny` with both `Read(//{{home}}/…)` entries -- the double slash is the only honored form. Test: the shipped-template render test.
- [x] `launch_session_handler.py` -- pass `()` for the Validator, the two rules otherwise -- a broken pin refuses the launch. Test `test_launch_session_handler.py`.
- [x] `holdout_path.py` -- also match the bare `holdouts/` segment -- a relative path names the folder too; fail closed. Test `test_holdout_path.py`.
- [x] `check_tool_use_request.py` + `check_tool_use_usecase.py` -- add `holdout_target()` (Read, Grep, Glob paths and `pattern`; Bash `command`, first word as target) and deny `CF203` for every Role but `Role.VALIDATOR`, before the `gh` branch -- one answer, one alert. Test `test_check_tool_use_usecase.py`.
- [x] `record_alert_usecase.py` + `runner_app.py:868` -- take `CommandBus` and `RegistryRepository`; on `RULE_HOLDOUT_READ` set `holdout_read` on the entry of that `session_id`, then `WakeAgentCommand(str(Role.DELIVERY_MANAGER), "notice")` -- AD-10 sets the flag from this alert; a failed wake keeps the record. Test `test_record_alert_usecase.py`.
- [x] `session.py` + `json_registry_repository.py` -- `holdout_read: bool = False`, written only when true -- the schema already allows it. Test `test_json_registry_repository.py`.
- [x] `relaunch.py`, `refresh_session_status_usecase.py`, `restart_on_signal_usecase.py`, `shutdown.py`, `launch_session_handler.py` -- carry the flag into `relaunch_command`; resume only for `Role.VALIDATOR`, else start fresh; copy it on a resume -- one decision, four carriers. Tests: `test_relaunch.py`, `test_refresh_session_status_usecase.py`, `test_restart_on_signal_usecase.py`, `test_shutdown.py`.
- [x] `skills/factory-*/SKILL.md` and `README.md:99` -- state that git history still shows the holdouts and that an on-purpose read is forbidden -- the accepted risk. No test.
- [x] `tests/uat/testcases/TC-4-6-*.md` and `tests/uat/test-plan.md` -- three cases: deny a Dev `Read`, deny a Dev `Bash` read, allow the Validator. No case needs `cua-vm`: a hook answer settles each one, and the settings file is read as a file on disk, so no case observes a visible surface (`AGENTS.md` §15).

**Acceptance Criteria:**
- Given every non-Validator `--settings` is rendered, when inspected, then `permissions.deny` holds both double-slash `Read` rules and `broken_pins` accepts it; the Validator's holds none.
- Given a non-Validator `Read`, `Grep` or `Glob` names a holdout path, or a `Bash` `command` names one, when the hook runs, then it denies `CF203`, reports `rule: holdout-read` with a path or the first word, and the DM is woken; a `description` alone allows.
- Given the Validator makes the same calls, when the hook runs, then it allows them and reports nothing.
- Given an entry has `holdout_read: true`, when its session relaunches by the tick or a restart, then a non-Validator Role starts fresh and the Validator resumes.
- Given any `celestia` agent command whose input names a holdout path, when the runner reads it, then it answers `CF103`.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

**Why a targeted read flags the session, and a refused scan does not.** Only a deny writes the
`holdout-read` alert (`guard.alert.md:26`), so the flag marks an attempt, as the Epic 4 proposal chose
(`sprint-change-proposal-2026-11-03-epic-4-open.md:364-371`): a false positive costs one fresh session, a
false negative leaks the checks. A `Grep` or `Glob` that names no path, `.` or the worktree root is
refused `CF203` because the scan can reach the folder, but the call names no holdout: its alert target is
the scan path, and `alert_names_holdout` leaves the flag clear. The flag stays for a call that names the
folder -- a `Read`/`Grep`/`Glob` path or pattern, or a `Bash` command, whose alert carries only the first
word, so its tool alone says it.

**Why a spooled alert sets no flag.** The spool file is writable, and a line names its own `agent_id` and
`session_id`, so a replay binds no caller. A flag from it would let a forged line drop a real peer's
transcript, so `DrainSpoolUseCase` passes `bound=False`: the alert records and wakes the DM, and the live
`hook.alert` path owns the flag (see `deferred`).

**Why the Delivery Manager notice names the tool, not the target.** A `Grep` or `Glob` target is an
Agent-authored pattern, so it can hold any text, a holdout name included. The notice carries the rule and
the tool; the alert record keeps the path `P_ALERT` requires.

**Why the deny rule is a wildcard.** One entry per worktree cannot be rendered: a Lab or Story worktree appears
after the shared Agent's settings file was written. The two entries cover every layout the code makes --
`work/<role>`, `work/<lab>/<story-…>`, `work/<lab>/validator` (`session_worktree.py:16-22`,
`story_worktree.py:17-19`). The two design corrections -- the `<abs>` wildcard in `configuration.md:150`
and `ARCHITECTURE-SPINE.md:317`, and the `observing` row for the registry write in `modules.md:205` --
wait for one `bmad-correct-course` pass (see `deferred`).

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- no file would be reformatted: 889 files already formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- no error: All checks passed
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- 3635 passed (baseline 3559 plus 76 new)
- `node --test "installer/**/test_*.mjs"` -- 36 pass

**Manual checks:**
- Render `runtime/settings/dev.json` for a test home and read `permissions.deny`: both strings start `Read(//` — proved by
  `test_launch_session_handler.py::test_should_render_both_holdout_deny_rules_when_a_non_validator_session_launches`
- Confirm `runtime/settings/validator.json` has no `deny` key and the Validator skill still lists `holdout result` — proved by
  `test_should_render_no_holdout_deny_rule_when_the_validator_session_launches` and `skills/factory-validator/SKILL.md`
- A `Grep` or `Glob` with no path, `.` or the worktree root is `CF203`, writes the alert and leaves `holdout_read` false; a
  targeted holdout read flags — proved by
  `test_check_tool_use_usecase.py::test_should_deny_a_scan_that_can_reach_the_holdouts` and
  `test_record_alert_usecase.py::test_should_record_the_alert_and_wake_without_flagging_when_a_scan_only_reached_the_holdouts`,
  `::test_should_flag_the_session_when_a_read_names_the_holdout_folder`
- From a subdirectory of the worktree, a scan of that subdirectory is allowed and a scan that reaches the worktree root is
  refused; a scan path whose `.resolve()` raises is `CF203` — proved by
  `test_check_tool_use_usecase.py::test_should_allow_a_scan_of_the_subdirectory_when_the_hook_cwd_is_that_subdirectory`,
  `::test_should_deny_a_scan_from_a_subdirectory_when_it_reaches_the_worktree_root` and
  `::test_should_deny_a_scan_when_its_path_resolve_hits_a_symlink_loop`
- `celestia start` and a launch that names a flagged non-Validator session start fresh; the Validator resumes; a registry that
  does not read starts fresh — proved by
  `test_start_factory_usecase.py::test_should_start_a_flagged_non_validator_fresh_when_it_is_registered`,
  `test_launch_session_handler.py::test_should_start_fresh_when_a_flagged_session_is_resumed` and
  `::test_should_start_fresh_when_the_registry_does_not_read_at_a_flagged_resume`
- A holdout alert writes the Delivery Manager one `notice` that names the rule and the tool, never the target, before the
  wake; a spooled line that names a real peer is recorded without flagging that peer — proved by
  `test_record_alert_usecase.py::test_should_name_the_rule_and_the_tool_when_the_target_looks_like_holdout_text` and
  `test_drain_spool_usecase.py::test_should_record_a_spool_line_naming_a_real_peer_without_flagging_the_peer`
- All seven Role skills and `README.md` name the git-history leak and the ban — proved by `test_skill_holdouts.py`

### UAT

Run `tests/uat/run/2026-11-04-05/` on the VM `factory-lab`, headless: 3 PASS, 0 FAIL, 0 BLOCKED; 29 checks
ran, 29 passed. No product defect and no case defect stopped an assertion. No real Claude Code turn ran:
each case ran the real `celestia-hook pre-tool-use` from a registered pane.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-4.6-01 | PASS | `tests/uat/run/2026-11-04-05/` | `PreToolUse deny True` with `CF203 Holdout Scenarios are hidden from your Role`, one `guard.alert` `holdout-read` on `…/holdouts/HS-07.md` with no holdout text, `holdout_read=True`, one `factory-wake` in the DM bell, holdout text intact (11/11) |
| TC-4.6-02 | PASS | `tests/uat/run/2026-11-04-05/` | `deny True` for `cat …/HS-07.md`, one `guard.alert` `holdout-read` with tool `Bash` and target `cat`; the `ls -la` call whose `description` names the holdout exits 0 with no output and writes no alert (8/8) |
| TC-4.6-03 | PASS | `tests/uat/run/2026-11-04-05/` | The Validator's `Read` and `Bash` exit 0 with empty output, no alert, `holdout_read=False`; the six non-Validator templates carry both deny rules and `validator.json` carries none (10/10) |

Two defects in the run's own driver were fixed before the result: TC-4.6-01 first ran its Given and When
blocks as one script, so two Given checks read the state after the deny, and a TC-4.6-03 check compared a
line with a trailing newline. Both were rerun and are excluded from the counts.

Gap that stays: a `Bash` read that succeeds writes no alert, so its transcript may be resumed by a
non-Validator Role (see `deferred`). It is an accepted MVP risk (`ARCHITECTURE-SPINE.md:318`).


