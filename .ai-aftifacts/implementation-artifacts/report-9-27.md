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
