# Report: Story 9.27 — No Agent waits on a permission prompt

Builder session `builder-9-27`, round 1. Implement phase only; reviewers are the leader's.

Branch: `story/9-27-no-agent-waits-on-a-permission-prompt`, cut from `feat/epic-9-reliability` @
`c3955cc1`.
Implementation commit: `75ae38ebef3ea04c589955192369f5914e35fa05`.
Verification record commit: this file's commit.

## What changed

New files:

- `runtime/celestia/modules/guarding/write_guard.py` — `WriteGuard` and `GuardRefusal`. The write rule
  `_check_write` moved out of `CheckToolUseUseCase`, not copied: scratchpad skip, `inside_worktree`,
  `may_write`. The alert report and the spool follow it. One decision, one place.
- `runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py` —
  `AnswerPermissionRequestUseCase`. Order: a non-write tool is denied with the tool named; a write goes to
  `WriteGuard.verdict`; `None` is `allow`; a refusal is `deny` with `CF202`/`CF210` and the path; any raise
  is `deny` with `CF209`. One `try`, no empty answer.
- `runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py` — 8 tests.

Edited:

- `hook_decision_response.py` — `permission_allow()` and `permission_deny(message)`.
- `check_tool_use_usecase.py` — takes the shared `WriteGuard`; `_check_write`, `_report`, `_spool_alert`,
  `ALERT_METHOD`, `logger` and the orphan imports are gone. Existing answers unchanged.
- `guarding_controller.py` — `answer_permission_request` method and constructor argument.
- `guarding_module.py` — one `WriteGuard` for both use cases; `PERMISSION_EVENTS`; `refused` answers a
  legal `PermissionRequest` deny with `CF209`.
- `apps/hook_app.py` — `PERMISSION_REQUEST` in `EVENTS` and a `_decide` branch before the `PreToolUse`
  fall-through.
- `shared/domain/rules/render_settings.py` — `("PermissionRequest", "celestia-hook permission-request")`
  in `HOOK_PINS`, after `PreToolUse`.
- `runtime/settings/*.json` (7) — the `PermissionRequest` entry, timeout 5, no matcher. `defaultMode`
  stays `acceptEdits`.
- Tests: `test_check_tool_use_usecase.py` helper wiring; `test_guarding_module.py` fail-closed test;
  `test_hook_app.py` routing test; `test_render_settings.py` fixtures, exact hook dict, two new tests.

## TDD evidence

### AC1 / AC2 / AC3, first failing test

The test file was written first, with the use case imported first. Red:

```
$ pytest runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py -q
ERROR collecting .../test_answer_permission_request_usecase.py
ImportError while importing test module ...
E   ModuleNotFoundError: No module named 'celestia.modules.guarding.usecases.answer_permission_request_usecase'
1 error in 0.09s
```

### AC2 — the OD edit of `.claude/skills/factory-dev/SKILL.md`

Test:
`test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree`.
Role and agent `operations-director`, worktree `.../work/operations-director`, `Edit` of
`.claude/skills/factory-dev/SKILL.md`. The guard answers `allow`, and `runner.calls == []`.

Red: the collection error above (test file absent). Green:

```
$ pytest .../test_answer_permission_request_usecase.py -q -k "od_edit or claude_settings_json" -v
collected 8 items / 6 deselected / 2 selected
...test_answer_permission_request_usecase.py . [ 50%]
.                                            [100%]
2 passed, 6 deselected in 0.04s
```

### AC3 — the Dev edit of `.claude/settings.json`

Test: `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason`. Role `dev`, worktree
`.../work/lab-1/story-4-3`. `GUARD_FILES` matches `.claude/settings*.json` before the Role row, so the
answer is `deny`; the message starts `CF202 ` and holds `.claude/settings.json`; one `hook.alert` with
`rule: protected-path`.

Red: the collection error above. Green: the same 2-test run.

### Fail-closed before the use case

`test_guarding_module.py::test_should_deny_with_cf209_when_a_permission_hook_cannot_decide`. Red before
the module change:

```
E   AssertionError: assert {'continue': False, 'stopReason': 'CF207 ...'} ==
    {'hookSpecificOutput': {'decision': {'behavior': 'deny', ...}}}
1 failed, 4 passed
```

### Hook routing and settings pin

- `test_hook_app.py::test_should_route_permission_request_to_the_guarding_controller`: red `assert
  (1, []) == (0, [])` plus `usage: celestia-hook ...`; green after `EVENTS` and `_decide`.
- `test_render_settings.py`: red 7 failed (`KeyError`/missing pin message); green after `HOOK_PINS` and
  the seven files.

## Gates

`AGENTS.md` §9, in order, on `75ae38eb`:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1185 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7178 passed in 487.81 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

## Decisions applied

- **Q1 (a).** A non-write deny writes no alert; `P_ALERT.rule` has no value for it. Pinned by
  `test_should_not_report_an_alert_when_the_deny_names_no_rule`.
- **Q2 (a).** The internal-error deny uses `CF209` verbatim.
- **Bash.** Only `Edit`, `Write`, `MultiEdit`, `NotebookEdit` are writes. A `Bash` prompt is denied with
  the tool named.
- `defaultMode` stays `acceptEdits`; `dontAsk` appears nowhere.
- No runner call for the decision, no new record kind, no new RPC method, no new error code.

## Deviations and findings

1. The non-write deny message has no `CF2NN ` prefix, per the plan. The design schema's deny `message`
   pattern is `^CF2[0-9]{2} `, so that one branch is outside the schema pattern. Claude Code 2.1.308 was
   not probed with a code-less deny message. A design correction or a code choice is the leader's.
2. `GOOD` in `test_render_settings.py` also needed the `PermissionRequest` entry, not only `EVERY_HOOK` and
   the exact hook dict: `test_should_name_each_broken_pin...` compares the whole broken list and would
   otherwise report the new pin. This is a fixture completion, not a behavior change.
3. `tests/uat/run/2026-11-10-01/product*` submodule pointers were already modified before this session;
   they are untouched and not staged.
4. UAT `TC-9.27-01` is NOT RUN. The UAT Runner owns `factory-lab` this round; the VM was not started or
   stopped here.

## Open questions

None for the build. One design correction is queued for the epic close (from the plan): the
`PermissionRequest` row no longer needs the `[ASSUMPTION]` marker, and "reports each deny" means each path
deny.

## Round 2

Base: `0caf001f`. Triage: `triage-9-27-r1.md`. Head:
`eaf52f6026921944927bc91907010a63fb7f447f` on `story/9-27-no-agent-waits-on-a-permission-prompt`.

### T1 — worktree root, not the session `cwd` (high)

Fixed. `CheckToolUseRequest.worktree_root` names the root the AD-8 layout gives `cwd`, and
`WriteGuard.verdict` resolves a relative path from `cwd`, an absolute path as itself, then tests
containment in that root. `may_write` and the branch read the root too.

Tests:
`test_should_judge_the_path_against_the_worktree_root_when_the_cwd_varies` (root-absolute,
root-relative, subdirectory-relative-up, absolute-outside, cwd-outside) and
`test_should_allow_a_write_when_the_cwd_is_a_subdirectory_of_the_worktree`.

Red: `subdirectory-relative-up` and the PreToolUse subdirectory test failed; the `../docs` write answered
`CF210`, which is the reported defect. Green: the two use-case files pass, 118 tests.

### T2 — an empty write path fails closed

Fixed. `CheckToolUseRequest.paths()` ignores a blank path, so a write with no usable path raises
`INPUT_INVALID`; `CheckToolUseUseCase` turns that raise into `CF209`, and
`AnswerPermissionRequestUseCase` already answers `CF209`.

Tests: `test_should_deny_cf209_when_a_write_tool_names_no_usable_path` (no-path, empty-path, blank-path)
and `test_should_answer_deny_when_the_guard_raises` (same three ids).

Red: empty and blank answered `None` (allowed); no-path raised instead of answering. Green: both files,
118 tests.

### T3 + T5 — `CF201` and the full deny texts

Fixed. A non-write deny now reads
`CF201 <tool> needs a permission this Role does not grant; use a \`celestia\` command or ask the owning Agent`.
The CF202 and CF201 messages are pinned in full.

Tests: `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write`,
`test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`,
`test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason`.

Red: both text tests failed on the old sentence; the CF202 exact text already matched. Green: 118 pass.

### T4 — the design schema

Fixed. `test_should_answer_a_schema_valid_permission_decision_when_any_path_answers` loads
`designs/05-claude-code-integration/hook-io.schema.json` `$defs/permissionDecision` and validates allow,
protected deny, non-write deny and fail-closed deny.

Red: the non-write row failed the `^CF2[0-9]{2} ` pattern. Green: all four ids pass.

### T6 — the `PermissionRequest` timeout

Fixed. `HOOK_PINS` carries `(event, command, timeout)`; `_runs_command` requires the timeout. The value is
5 s for `PermissionRequest`, 10/5/5/5/5/30/5/10/5 for the rest.

Test: `test_should_name_the_permission_request_hook_when_its_timeout_is_not_five`.

Red: `assert [] == ["hooks.PermissionRequest must run a command that names celestia-hook permission-request"]`.
Green: `test_render_settings.py` and the launch handler, 109 pass.

### T7 — fail closed through `hook_app.main`

Fixed as coverage. `test_should_deny_with_cf209_when_a_permission_request_input_is_unparsable` sends `{`
and asserts a legal `CF209` deny with no `continue` key.

This test passed on its first run: round 1's `refused("permission-request")` already answered `CF209`.
The gap was the missing end-to-end test, not a code defect.

### T8 — the smoke probe

Fixed. The smoke `--settings` file carries `PermissionRequest` (timeout 5). The probe script logs the
event and answers nothing, so the waiting check still sees `waiting`. `_waiting` now requires a
`permission-request` input, records it as evidence and fails `agent-statuses` without it.

Test: `test_should_fail_the_waiting_check_when_no_permission_request_arrives`.

Red: `assert None is not None` (the run passed with the hook withheld). Green: the smoke API file, 16 pass.

### T9 — a `Task` prompt

Fixed. `test_should_answer_deny_with_cf201_when_a_task_prompt_is_not_a_write` asserts the full `CF201`
sentence naming `Task`. Red with the old sentence; green with T3.

### Round 2 gates

| Command | Result |
| --- | --- |
| `ruff format --check` | 1185 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7196 passed in 695.88 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

The "Not fixed" list in the triage is untouched.

## Round 3

Base: the round-2 docs commit (`eca5bebb`); branch head before this pass `4bfba790`. Triage:
`triage-9-27-r2.md`. Head: `1286e15068211ffe0ff79cc92e542e16e1fdfa16` on
`story/9-27-no-agent-waits-on-a-permission-prompt`.

**How the root reaches the hook.** The launch caller passes `command.cwd` to `session_environment`, which
now writes `FACTORY_WORKTREE` for every Role. `factory_exec` sources the env file into the session, so the
hook process inherits it; `CheckToolUseRequest.from_hook_input` reads it into `worktree_root`.
`WriteGuard.verdict` refuses `CF210` when the value is missing or not absolute. The old `cwd`/agent-id
guess is no longer used for a write; a holdout scan still falls back to it.

### Y1 — the launch worktree

Fixed. Tests:
`test_session_environment.py::test_should_name_the_worktree_when_any_role_environment_is_built` (nine
ids: five shared Roles, Dev, Validator, Lab Dev, Lab Validator);
`test_launch_session_handler.py` asserts the env file carries `FACTORY_WORKTREE == str(cwd)`;
`test_answer_permission_request_usecase.py::test_should_judge_the_path_against_the_launch_worktree_when_the_cwd_varies`
(root absolute/relative, subdirectory `../`, absolute outside, `cwd` outside with an absolute inside path,
`cwd` outside with a relative escape);
`test_should_refuse_cf210_when_the_launch_worktree_is_missing`;
`test_should_refuse_cf210_when_the_launch_worktree_is_not_absolute`;
`test_should_refuse_cf202_when_a_relative_path_from_above_the_worktree_names_a_guard_file`;
`test_should_refuse_cf210_when_a_lab_dev_writes_another_storys_worktree`;
`test_should_allow_an_absolute_write_inside_a_symlinked_home_when_the_launch_worktree_is_set`.

Red: 50 failed. The session-env tests raised `TypeError` (the new argument) and the launch test raised
`KeyError: 'FACTORY_WORKTREE'`; the above-worktree `review-lead/.claude/settings.json` write was allowed
(old guess) instead of `CF202`; the symlinked-home write answered `CF210` (false); the missing and
non-absolute cases answered `allow`. Green: the combined targeted run, 387 passed.

### Y2 — the scratchpad from the launch root

Fixed. `WriteGuard` passes the launch root to `is_own_scratchpad`, so the slug no longer comes from a
later `cd`. Test:
`test_should_allow_a_scratchpad_write_when_the_session_changed_directory` (cwd `<worktree>/src`, path
under the root's slug).

Red: `CF210`. Green: allow, in the 387 pass.

### Y3 — truthful `CF201`, and `CF208` for a question

Fixed. The message is
`CF201 <tool> prompted for a permission this Role does not hold (AD-23); use a \`celestia\` command or ask the owning Agent`,
and `AskUserQuestion` answers `CF208` on this event. Tests:
`test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write`,
`test_should_answer_deny_with_cf201_when_a_task_prompt_is_not_a_write`,
`test_should_answer_cf208_when_the_agent_asks_the_user_a_question`, and the schema case
`pane-question-deny`.

Red: the two wording tests and the new `CF208` test failed; the schema's `CF208` row was not covered.
Green: the 387 pass.

### Y4 — exactly one entry per event, with its timeout

Fixed. `_runs_command` requires exactly one entry and one hook whose command and timeout match. Test:
`test_should_name_the_permission_request_hook_when_the_file_lists_it_twice`.

Red: a duplicate entry with timeout 1 passed (`[]`). Green: the duplicate is named.

### Y5 — the smoke probe registration and `acceptEdits`

Fixed. `test_claude_smoke_probes.py::test_should_register_the_permission_request_probe_when_the_smoke_settings_are_built`
pins the probe line (`permission-request <hooks> <bell>`, timeout 5). `waiting_settings` keeps
`acceptEdits`, the waiting prompt writes `.claude/skills/x/waiting-skill.md`, and `_waiting` starts the
session with `acceptEdits`.

Red: `test_should_keep_accept_edits_when_the_waiting_settings_are_written` failed on `default`; the
registration test passed on its first run because round 2 added the probe (coverage, not a defect).
Green: both pass.

### Y6 — relative path from outside

Fixed with Y1's `cwd-outside-relative-escape` row (`../../etc/passwd` → `CF210`) and the
`cwd-outside-absolute-inside` row (the launch root decides: allow). The round-2 expectation that an
absolute inside path from an outside `cwd` is refused changed on purpose: the path location, not `cwd`,
is what the guard reads.

### Round 3 gates

| Command | Result |
| --- | --- |
| `ruff format --check` | 1185 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7217 passed in 618.78 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Untouched: the triage's "Not fixed" list, and the unrelated modified artifacts in the tree
(`report-9-27-verify.md`, `review-9-24-edge-r1.md`, the UAT submodule pointers).

## Round 4

Base: `4bfba790` (branch head after round 3 docs). Head:
`8dbaebb8e8a134ec5c3fc63112dbd2f0f406f0c4` on `story/9-27-no-agent-waits-on-a-permission-prompt`.

1. **Relative path from outside, landing inside → `CF210`.** Fixed in `WriteGuard.verdict`: a relative
   path is judged only when `cwd` is inside the launch worktree. Test:
   `test_should_refuse_cf210_when_a_relative_path_from_outside_would_land_inside` (`cwd`
   `<home>/work`, path `review-lead/src/auth/lock.py`). Red: `allow`. Green: `CF210`.
2. **The `is_absolute` guard.** Pinned. The relative-root test now uses a relative `cwd` and path, which
   the old fall-through would allow. Test:
   `test_should_refuse_cf210_and_report_it_when_the_launch_worktree_is_relative`. Red on the missing
   alert; green with the guard and the report.
3. **The waiting check under `acceptEdits`.** Pinned. `FakeSmokeApi` records each launch's permission
   mode; `test_should_start_the_waiting_check_in_accept_edits_when_the_run_reaches_it` asserts the last
   one. A revert to `default` fails.
4. **The scan root.** Pinned. `test_should_deny_cf203_when_a_scan_below_the_launch_worktree_can_reach_the_holdouts`
   scans from `cwd = <home>/work` into `review-lead`; the launch root makes the holdouts reachable. The
   layout guess alone would allow it.
5. **One hook per entry.** Pinned.
   `test_should_name_the_permission_request_hook_when_its_entry_holds_two_hooks` fails when the
   `len(hook_list) != 1` clause is removed.
6. **Missing-root deny reports.** Fixed. `WriteGuard.verdict` writes one `hook.alert`
   (`rule: protected-path`, target the session `cwd`) before answering `CF210` for a missing or relative
   root. Tests: `test_should_refuse_cf210_and_report_it_when_the_launch_worktree_is_missing` and the
   relative-root test. Red: zero runner calls. Green: one.

### Round 4 gates

| Command | Result |
| --- | --- |
| `ruff format --check` | 1185 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 7220 passed in 749.79 s |
| `node --test "installer/**/test_*.mjs"` | 37 pass, 0 fail |

Untouched: other sessions' modified artifacts and the UAT submodule pointers.
