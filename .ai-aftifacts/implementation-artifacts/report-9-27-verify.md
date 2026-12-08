# Verify: Story 9.27 — No Agent waits on a permission prompt

Verifier session `verifier-9-27`, round 1. No product code was edited.

- Branch: `story/9-27-no-agent-waits-on-a-permission-prompt`, base `c3955cc1`, head `0caf001f`.
- Code commit: `75ae38eb`. Head adds only the Story spec and `report-9-27.md`.
- Exported copy: `$TMPDIR/celestia-verify-9-27/`, from `git archive 0caf001f`; the builder's tree was never
  patched. `git diff --stat 0caf001f -- runtime/celestia runtime/settings runtime/VERSION` is empty.
- `factory-lab` was not started, stopped or touched. UAT is batched and NOT RUN.

## 1. Four gates at `0caf001f`

Run in the exported copy, in the `AGENTS.md` §9 order.

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | **1185 files already formatted** |
| 2 | `ruff check` | **All checks passed!** |
| 3 | `pytest` | **7178 passed in 469.57s** |
| 4 | `node --test "installer/**/test_*.mjs"` | **37 pass, 0 fail**, 0 cancelled, 0 skipped |

All four match the spec's `## Verification` counts (1185 / all / 7178 / 37). Durations differ with host
load; the counts are the same.

## 2. Mutants — each kills its named test

Each mutant was applied to the exported copy, run, then reverted. Every restored file was re-checked
against `git show 0caf001f:<path>` (`diff -q` says same).

| # | Mutant | Result | Red test |
| --- | --- | --- | --- |
| a | `AnswerPermissionRequestUseCase.execute` returns `permission_allow()` first (deny branch removed) | 5 failed, 3 passed | `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` (`test_answer_permission_request_usecase.py:165`), plus the other four deny tests |
| b | `except Exception` changed to `except ZeroDivisionError` (the hook raises instead of failing closed) | 1 failed, 7 passed | `test_should_answer_deny_when_the_guard_raises` (`:116`) |
| c | `"PermissionRequest"` removed from `runtime/settings/dev.json` | 3 failed, 105 passed | `test_should_carry_the_holdout_and_secrets_deny_rules_when_a_non_validator_template_is_rendered[dev]`; `test_should_record_the_story_a_dev_agent_builds_when_the_launch_names_one`; `test_should_kill_the_placeholder_pane_when_the_first_lab_agent_opens` (CF608 via `HOOK_PINS`) |
| c2 | `("PermissionRequest", "celestia-hook permission-request")` removed from `HOOK_PINS` | 5 failed, 68 passed | `test_should_name_the_permission_request_hook_when_a_rendered_file_has_none` (`test_render_settings.py:437`) and 4 `test_should_name_every_missing_hook_…` params |
| d | `PERMISSION_REQUEST` removed from `hook_app.EVENTS` | 1 failed, 32 passed | `test_should_route_permission_request_to_the_guarding_controller` (`test_hook_app.py:682`) |
| e | `guarding_module.refused("permission-request")` returns `HookDecisionResponse.stopped(CF207)`, i.e. `{"continue": false}` | 1 failed, 4 passed | `test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` (`test_guarding_module.py:61`): `assert {'continue': ...} == {'hookSpecificOutput': ...}` |

Mutant (a) leaves the Dev deny as `allow`; mutant (b) leaves a raw exception; mutant (c) makes the launch
refuse a Role whose settings lost the hook; mutant (d) prints usage and exits 1; mutant (e) restores the
old wrong shape. Each is the failure the plan predicted.

## 3. AC map at `0caf001f`

| AC | Proving test | `file:line` |
| --- | --- | --- |
| 1 allow | `test_should_answer_allow_when_the_guard_allows_the_write` | `runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py:57` |
| 1 deny with a code | `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role` | `…/test_answer_permission_request_usecase.py:79` |
| 1 non-write deny names the tool | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` | `…/test_answer_permission_request_usecase.py:95` |
| 1 fail closed (inside the use case) | `test_should_answer_deny_when_the_guard_raises` | `…/test_answer_permission_request_usecase.py:116` |
| 1 one alert per path deny | `test_should_report_one_alert_when_it_denies` | `…/test_answer_permission_request_usecase.py:130` |
| 1 no alert for a non-write deny | `test_should_not_report_an_alert_when_the_deny_names_no_rule` | `…/test_answer_permission_request_usecase.py:186` |
| 1 hook routing | `test_should_route_permission_request_to_the_guarding_controller` | `runtime/celestia/apps/test_hook_app.py:682` |
| 1 fail closed before the use case | `test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` | `runtime/celestia/modules/guarding/test_guarding_module.py:61` |
| 1 every Role settings renders the hook | `test_should_hold_a_permission_request_hook_when_any_role_settings_render` | `runtime/celestia/shared/domain/rules/test_render_settings.py:416` |
| 1 the pin refuses a stale file | `test_should_name_the_permission_request_hook_when_a_rendered_file_has_none` | `…/test_render_settings.py:437` |
| 2 OD edits `.claude/skills/<skill>/SKILL.md` | `test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree` | `…/test_answer_permission_request_usecase.py:145` |
| 3 Dev edits `.claude/settings.json` | `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` | `…/test_answer_permission_request_usecase.py:165` |

Supporting implementation:

- `hook_decision_response.py:35` `permission_allow`, `:48` `permission_deny`.
- `guarding_module.py:34` `PERMISSION_EVENTS`, `:75` the CF209 deny path.
- `hook_app.py:42` `PERMISSION_REQUEST`, `:113` the `_decide` branch before the `PreToolUse` fall-through.
- `render_settings.py:28` the `HOOK_PINS` pair; `runtime/settings/operations-director.json:76` and
  `runtime/settings/dev.json:75` the entry (all 7 files hold it, `grep -c` = 1 each).
- Guard rules: `.claude/**` in the OD row `protected_path.py:86`; `GUARD_FILES` `.claude/settings*.json`
  `:46`, checked before the row `:216`.

### Spot checks, against the deployed hook process

From the exported copy, one `celestia-hook permission-request` call each, exit 0:

- OD `Edit` of `<worktree>/.claude/skills/factory-dev/SKILL.md` →
  `{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}`
- Dev-shape `Edit` of `<worktree>/.claude/settings.json` →
  `{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "deny", "message": "CF202 <path>: This path is Protected for your Role and PR kind; …"}}}`

The second case ran as `operations-director`: `GUARD_FILES` refuses the settings path for every Role
before the row, so the deny is not accidental.

`Bash` is not a write: `check_tool_use_request.py:12` `WRITE_TOOLS = frozenset({"Write", "Edit",
"MultiEdit", "NotebookEdit"})`, `:61` `return self.tool_name in WRITE_TOOLS`; the use case's
`is_write is False` branch denies it with the tool named. The existing `test_check_tool_use_usecase.py`
Bash cases prove the `PreToolUse` side; no separate Bash test exists in the new file, which is a test
coverage gap but not an AC gap (the plan chose the generic branch).

## 4. Layer rule of the hook

`grep -rn "shared\.api\.impl\|shared\.files\|shared\.transports\|requests\|subprocess\|httpx"
runtime/celestia/modules/guarding --include='*.py' | grep -v test_` finds one hit:

```
runtime/celestia/modules/guarding/guarding_module.py:25:from celestia.shared.files.repositories.json_compaction_state_repository import (
```

That line is pre-existing (same hit at `c3955cc1`) and belongs to `NoteCheckpointDueUseCase`, not to this
Story. The new files comply:

- `answer_permission_request_usecase.py:8-11` imports only its request/response models, `WriteGuard` and
  `celestia.utils.error_codes`.
- `write_guard.py:14-25` imports the request model, `shared.domain.{apis,constants,rules,types}`,
  `utils.error_codes` and `utils.factory_error`. No third-party module, no `shared.files`, no transport,
  no `shared.api.impl`.
- No `RunnerRpcApi`/socket code under `modules/guarding`; the allow path calls no runner
  (`runner.calls == []` in the tests). The only runner call is the existing `hook.alert`, on a write deny.

## 5. UAT case `TC-9.27-01`

Verdict: **ready, NOT RUN** (the UAT pass is batched). Eight edits:

1. Added `**Story under test**: commit 0caf001f (code 75ae38eb) … base c3955cc1`, with the deployed-symbol
   check.
2. Added `**Run folder**: $RUN_DIR is $PROJECT_ROOT/tests/uat/run/2026-12-09-02/`.
3. Added the tools list and an exit-status bullet to the harness gate.
4. Added a deployed-runtime Precondition: the deployed `hook_app.py` must hold
   `PERMISSION_REQUEST = "permission-request"`, and every deployed
   `.factory-runtime/settings/*.json` must hold `"PermissionRequest"`. `VERSION` alone cannot prove the
   Story (it is `0.1.0` at base and at head).
5. Added a court precondition (shared Agents and a live Dev, `work/operations-director` exists).
6. Added **Step 0**: pipe one allow and one deny `PermissionRequest` to the deployed
   `$FACTORY_HOME/bin/celestia-hook`, write each exit code and validate each answer with `jq -e`. This is
   the exit-code capture the old case lacked; it also proves the answer shape the case now depends on.
7. Scenario 1: replaced the fixed `for i in $(seq 30); sleep 4` sampling (a guessed duration that can end
   before the Agent finishes) with `wait_until.sh 600 5` on the transcript fact, sampling
   `claude agents --json` once per poll; added the OD branch record (`not blueprint/*`; a Blueprint Change
   row would refuse `.claude/**`) and a `jq -e` transcript check for the `Edit` call on the path.
8. Scenario 2: derives the Dev worktree from the transcript's `cwd` (falls back to `ls -dt`), seeds
   `.claude/settings.json` so the "unchanged" assertion is real, and waits on a line added **after** a
   transcript offset so an old `CF20` line cannot pass. Added the honest note: the live deny is
   `PreToolUse` (`.claude/settings*.json` is `GUARD_FILES`, so no `PermissionRequest` is raised); Step 0
   proves the `PermissionRequest` deny of the same path. Cleanup removes the seeded file only when this
   case created it.

No command or check is wrong now. `zsh -n` passes on all four bash blocks; every GWT line keeps its two
trailing spaces.

## 6. Findings

1. **Design still marks the input fields `[ASSUMPTION]`.** `designs/05-claude-code-integration/hooks.md:34`
   reads `tool_name`, `tool_input` `[ASSUMPTION]`. The plan and the spec say do not edit designs during the
   build; both corrections go to the epic-close correct-course. So the contract's parenthetical "(now
   measured, no `[ASSUMPTION]`)" is not true of the file at `0caf001f`; the probe is measured, the marker is
   not removed. Not a code defect.
2. **One branch's deny message is outside the design schema.** `hook-io.schema.json` `permissionDecision`
   deny requires `message` to match `^CF2[0-9]{2} `. The non-write branch
   (`answer_permission_request_usecase.py:26-29`, pinned by `test_…naming_the_tool…:95`) sends
   "`<tool>` is not in this Role's allowed tools; …", which has no code. The plan chose this text
   (`plan:325`) and `report-9-27.md` records it as deviation 1. The measured probe only tested a `CF202`
   deny message. Action for the leader: correct the schema (allow a code-less tool-not-allowed message) or
   carry a code in that message. The AC ("deny with a reason") is still met.
3. `report-9-27.md` says `test_render_settings.py` went "red 7 failed" before `HOOK_PINS` and the settings
   files. This round, removing the dev entry fails 3 tests and removing the pin fails 5; the builder's
   number likely counted both edits together. Not a correctness issue, a count in the report.
4. Spec `## Verification` matches this round: same four counts at the code commit, UAT NOT RUN, both drift
   notes present (CF209 for an error before the use case; AC3 is a `PreToolUse` proof).

## 7. Verdict

**PASS.** Four gates green with real counts at `0caf001f`; all five required mutants (plus the pin-only
mutant) kill exactly the test they should; every AC has a test with `file:line`; the new code obeys the
layer rule (the only `shared.files` import is pre-existing); the UAT case is corrected and ready.
UAT `TC-9.27-01` is NOT RUN. Two findings go to the leader: the design `[ASSUMPTION]` marker is still in
the file (deferred by policy), and the non-write deny message does not match the design schema's `CF2NN`
pattern.
