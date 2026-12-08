# Build plan: Story 9.27 — No Agent waits on a permission prompt

**Approved by the build leader, 2026-12-08.** Plan checks pass against `epics.md:2833-2849`, AD-23
(`ARCHITECTURE-SPINE.md:565-590`), AD-26 (`:622`), `hooks.md:34`, the measured probe 1, and D7/D31.

Leader decisions:

- **Q1 → (a).** A non-write deny writes no alert: `P_ALERT.rule` has no value for it, and CF208/CF209 set the
  precedent. The deny message still names the tool; the transcript shows it.
- **Q2 → (a).** The internal-error deny uses `GUARD_UNPARSEABLE` (CF209) verbatim.
- The plan's four contradictions stand. In particular, fail closed must be fixed where the code is wrong:
  `guarding_module.refused` answering `{"continue": false}` for an unlisted event is not a legal
  `PermissionRequest` answer, so `permission-request` gets its own CF209 deny path with a test.
  `render_settings.HOOK_PINS` gains the `PermissionRequest` pair, so a stale shipped settings file fails.
- The `Bash` clause: only `Edit`, `Write`, `MultiEdit`, `NotebookEdit` are writes (`is_write`). A `Bash`
  prompt means the command is outside the Role's `allow` list, so it is denied with the tool named, as rule 2
  of the spec says. Do not add `Bash` to `is_write`.

Source: `spec-9-27-no-agent-waits-on-a-permission-prompt.md` (status `ready-for-dev`, the contract).
ACs: `epics.md:2833-2849` (AC1 `:2841-2843`, AC2 `:2845-2846`, AC3 `:2848-2849`). Spine: AD-23
(`ARCHITECTURE-SPINE.md:565-590`), AD-26 (`:622`). Proposal: §10.2 N3, decision D7. Design:
`hooks.md:34`, `hook-io.schema.json:428-467`, `hook-io.examples.json[8,9]`,
`settings/dev.settings.json`, `modules.md:372`, `designs/README.md:248` (D31).

Branch: `story/9-27-no-agent-waits-on-a-permission-prompt`, cut from `feat/epic-9-reliability` @
`c3955cc1`.

Baseline: every product file below was read with `git show c3955cc1:<path>`. The working tree holds
another Story's artifacts (`current-situation-epic-9-reliability.md`, `tests/uat/run/*`); no product
file is dirty. The pre-build probe is MEASURED and PASS (`probe-report-2026-12-08-epic-9-followup.md`
§Probe 1), so this plan uses the probe's field names, not the design's `[ASSUMPTION]`.

## Drift check

| Spec cites | Current | Symbol or quoted line | Verdict |
| --- | --- | --- | --- |
| `epics.md:2833-2849` | 2833-2849 | Story 9.27 block; ACs 2841-2843, 2845-2846, 2848-2849 | OK |
| `ARCHITECTURE-SPINE.md:622` | 622 | "no permission prompt reaches a pane: a `PermissionRequest` hook of every Role answers `allow` or `deny` from the Factory's write matrix (AD-23)" | OK |
| AD-23 `:565-590` | 565-590 | matrix rows; Proposal row "`.factory-runtime/**`, `.claude/**`, `_bmad/custom/**`, `.github/workflows/**`" | OK |
| `hooks.md:34` | 34 | the `PermissionRequest` row | OK |
| `modules.md:372` | 372 | `AnswerPermissionRequestUseCase` row | OK |
| `designs/README.md` D31 | 248 | "a `PermissionRequest` hook answers every permission prompt from the Factory guard" | OK (no line cited) |
| `apps/hook_app.py:40-59` | 40-59 | nine event constants 40-48, `EVENTS` 49-59 | OK |
| `apps/hook_app.py:49-59` | 49-59 | `EVENTS` tuple | OK |
| `check_tool_use_usecase.py:78-98` | 78-98 | `_check_write` | OK |
| `check_tool_use_usecase.py:100` | 100-116 | `_report` | OK |
| `protected_path.py:149` | 149-177 | `may_write` | OK |
| `protected_path.py:86` | 86 | `".claude/**"` in `WRITABLE[Role.OPERATIONS_DIRECTOR]` | OK |
| `utils/error_codes.py:79-80` | 79-86 | `GUARD_UNPARSEABLE = ("CF209", …)` | OK (range is the tuple's head; text runs to 86) |
| `runtime/settings/*.json:13` | 13 in all 7 | `"defaultMode": "acceptEdits",` | OK |
| `operations-director.json:64` | 64 | `"PreToolUse": [` (dev 63, validator 60) | OK (the other six differ by 1-4 lines) |
| `hook-io.schema.json` `permissionDecision` | 428-467 | requires `hookSpecificOutput.hookEventName == "PermissionRequest"` and `decision` | OK |
| `hook-io.examples.json` | [8], [9] | allow example; deny example with `CF202 … is Protected for the Dev Agent` | OK |
| `settings/dev.settings.json` | hooks block | `PermissionRequest` → `celestia-hook permission-request`, timeout 5, no matcher | OK |
| `TC-9.27-01…md` | exists | two scenarios | OK |
| `probe-report…§Probe 1` | PASS | stdin carries `tool_name`, `tool_input`, `hook_event_name`, `permission_mode`, `permission_suggestions`; the accepted answer carries `hookSpecificOutput.hookEventName` | OK |

### Claims the code contradicts, or cannot support

1. **"a `Bash` command the guard reads as a write"** (`spec:58-59`) has no referent.
   `CheckToolUseRequest.is_write` is `self.tool_name in WRITE_TOOLS` and `WRITE_TOOLS =
   frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})` (`check_tool_use_request.py:12,59-61`);
   `Bash` is judged by `gh_command` only (`check_tool_use_usecase.py:69-75`). A `Bash` prompt therefore
   falls in the "any other tool" branch. No behavior is lost: every Role's `permissions.allow` starts
   with `"Bash"`, so a `Bash` permission prompt cannot occur under the shipped settings.

2. **"An error inside the use case answers `deny` with `CF209` … never an empty answer"** is
   incomplete. `guarding_module.refused(event)` has exactly two sets —
   `TOOL_EVENTS = frozenset({"pre-tool-use"})` and `REPORT_EVENTS = {"cwd-changed", "file-changed",
   "stop", "stop-failure", "pre-compact", "post-tool-use"}` (`guarding_module.py:27-31`) — and any other
   event falls to `HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)`, i.e.
   `{"continue": false}` (`:58-64`). That answer is not a `PermissionRequest` answer: the schema
   requires `stdout` to match `#/$defs/permissionDecision` (`hook-io.schema.json:181-183`). An exception
   that escapes before the use case — `FACTORY_HOME` missing (`hook_app.py:128-135`), a malformed
   `tool_input` (`check_tool_use_request.py:41-48`) — reaches `refused`. Task 4 adds a third set.

3. **"reports each deny" (`hooks.md:34`) cannot be kept for the non-write branch.** `P_ALERT.rule` and
   `hook.alert.input.rule` are closed to `protected-path | holdout-read | gh-write |
   not-factory-session` (`P_ALERT.schema.json:13-21`, `_api.json` `hook.alert`). A denied `WebFetch`
   has none of them. `CheckToolUseUseCase` already writes no alert for `CF208` and `CF209` "for the same
   reason" (`check_tool_use_usecase.py:36-38`). Decision: no alert for the non-write branch; the design
   wording is a correct-course item (Q1).

4. **`test_render_settings.py` alone does not enforce the new hook.** The settings of a launching Role
   are checked by `broken_pins`, whose `HOOK_PINS` (`render_settings.py:24-33`) lists the 8 events and is
   read by `LaunchSessionHandler._render_settings` (`launch_session_handler.py:336-341`). Without a
   `("PermissionRequest", "celestia-hook permission-request")` pair there, a Role whose settings file
   lacks the entry still launches. Task 6 adds the pair; Task 7 updates all seven files, because the
   pair refuses the launch of any Role with a stale file (`CF608 CONFIG_INVALID`).

5. **AC3 cannot be observed through `PermissionRequest` in a live court.** `.claude/settings*.json` is
   `GUARD_FILES` and refused to every Role before the row check (`protected_path.py:46,216-217`), so
   `PreToolUse` denies that write first and no permission prompt is ever raised. TC-9.27-01 scenario 2 is
   therefore a `PreToolUse` proof; the `PermissionRequest` deny of the same path is proven by unit test
   only. State this in the Story spec's `## Verification`.

6. **`hookDecisionResponse` has no `PermissionRequest` constructor.** `denied()` hardcodes
   `"hookEventName": "PreToolUse"` and `"permissionDecision": "deny"` (`hook_decision_response.py:20-32`).
   A green `permission-request` answer needs two new classmethods (Task 2). Not a contradiction, a gap
   the spec's Implementation Notes do not name.

7. **The OD worktree is on a detached HEAD in both runs** ("gitBranch":"HEAD",
   `tests/uat/run/2026-12-08-02/evidence/final/transcripts/operations-director-5b1eb7da.jsonl:7`).
   `worktree_branch.read` answers `""` for a detached HEAD (`worktree_branch.py:15-24`), and `_row`
   keeps the Role's own row for `""` (`protected_path.py:254-259`), so AC2's allow holds. Do not write
   the AC2 test on a `blueprint/*` branch: that branch replaces the row
   (`protected_path.py:222-223`) and would refuse `.claude/**`.

## The shared guard, factored once

`CheckToolUseUseCase._check_write` (`check_tool_use_usecase.py:78-98`) moves; it is not copied.

- **New home:** `runtime/celestia/modules/guarding/write_guard.py`.
- **Moved code:**
  - `_check_write` → `WriteGuard.verdict(request) -> GuardRefusal | None`. Same order: own scratchpad
    skip, `inside_worktree`, `may_write`. It reports each refusal exactly as today and returns the code
    and the refused path instead of a response object.
  - `_report` (`:100-116`) → `WriteGuard.report(request, rule, target)` (public: the holdout and `gh`
    branches of `CheckToolUseUseCase` still report).
  - `_spool_alert` (`:118-123`) → `WriteGuard._spool(alert)`; `ALERT_METHOD` (`:23`) moves with it.
  - `GuardRefusal` is a `NamedTuple(code: ErrorCode, target: str)` in the same file.
- **Constructor:** `WriteGuard(runner, spool, paths, new_request_id=…, branch_of=…, *, scratchpad_root)`
  — the five arguments `CheckToolUseUseCase` takes today, unchanged, so the wiring in
  `guarding_module.controller` moves one level down.
- **Callers that must change:**
  1. `modules/guarding/guarding_module.py:47` — build one `WriteGuard` and pass it to both use cases.
  2. `modules/guarding/usecases/check_tool_use_usecase.py:41-56,62-63` — `__init__(self, guard)`;
     `execute` returns `denied(refused.code)` or `allow()`; the two `_report` calls become
     `self._guard.report(...)`.
  3. `modules/guarding/usecases/test_check_tool_use_usecase.py:39-47` — `_use_case` builds
     `WriteGuard(...)` then `CheckToolUseUseCase(guard)`; no assertion changes.
  4. `modules/guarding/usecases/answer_permission_request_usecase.py` (new) — takes the same guard.
  No other caller exists: `grep -n "CheckToolUseUseCase(" c3955cc1` returns exactly those two sites
  plus this helper.
- **Orphans the move creates, to delete:** `logging`, `uuid`, `Callable`, `Path`,
  `RunnerApi`, `SpoolApi`, `ALERT_TARGET_LIMIT`, `RULE_PROTECTED_PATH`, `inside_worktree`,
  `is_own_scratchpad`, `may_write`, `GuardPaths`, `FactoryError` leave `check_tool_use_usecase.py`;
  `logger` and `ALERT_METHOD` go with them. `RULE_HOLDOUT_READ`, `RULE_GH_WRITE`, `Role`, `gh_command`,
  `GhCommand`, `ErrorCode` stay.
- **Layers (D18):** `write_guard.py` imports `shared.domain.*` (`protected_path`, `alerts`,
  `guard_paths`), `shared.domain.apis.{runner,spool}_api` and `utils.error_codes` only — no third-party
  module, no `shared.files`, no transport. `shared/domain/test_domain_imports.py` stays green because no
  rule changes; `guarding_module.py` keeps its existing imports.

## Tasks

Each task is TDD. Test names are `test_should_<outcome>_when_<condition>`, bodies `# Arrange` / `# Act` /
`# Assert`, subject `target`, fakes `mock_<name>`.

### 1. The shared guard (prerequisite for AC1; AD-23, AD-26)

Refactor, not a behavior change. First run
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/guarding`
and keep it green before and after.

- `runtime/celestia/modules/guarding/write_guard.py` (new): `GuardRefusal`, `WriteGuard` as above.
  Docstring states the one decision: "the write rule both hook events read (AD-23, D31)".
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py`: `execute` and the two
  `report` calls use the guard; delete `_check_write`, `_report`, `_spool_alert`, `ALERT_METHOD`,
  `logger` and the orphan imports listed above. The class docstring keeps its current claims minus the
  moved code.
- `runtime/celestia/modules/guarding/usecases/test_check_tool_use_usecase.py:39-47`: `_use_case`
  builds `WriteGuard(runner, spool, paths, new_request_id=lambda: "a"*32, branch_of=lambda _: branch,
  scratchpad_root=scratchpad_root)` and returns `CheckToolUseUseCase(guard)`. Every existing test
  (CF208, CF202, CF203, CF204, CF209, CF210, allow, spool) must pass with no other edit: that is the
  proof the extraction kept the answers.
- Contract: AD-23 matrix, AD-26 "no permission prompt reaches a pane".

### 2. The `PermissionRequest` answer shape (AC1; `hook-io.schema.json:428-467`)

- `runtime/celestia/modules/guarding/models/responses/hook_decision_response.py`, after `denied`
  (line 32), add:
  - `permission_allow()` → `(0, {"hookSpecificOutput": {"hookEventName": "PermissionRequest",
    "decision": {"behavior": "allow"}}})`.
  - `permission_deny(message: str)` → the same with `{"behavior": "deny", "message": message}`.
  Docstrings say what each ends (D31).
- Contract: the schema requires `hookEventName` and `decision`; the probe accepted both keys
  (`probe-report…§Probe 1`), so `hookEventName` stays even though 2.1.308 might accept it without.

### 3. `AnswerPermissionRequestUseCase` (AC1, AC2, AC3)

- `runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py` (new):
  `__init__(self, guard: WriteGuard)`; `execute(request: CheckToolUseRequest) -> HookDecisionResponse`
  answers in this order, inside one `try` (`except Exception` with `# noqa: BLE001`, as
  `hook_io.py:30` does):
  1. `request.is_write is False` → `permission_deny(f"{tool} is not in this Role's allowed tools; use a
     `celestia` command or ask the owning Agent")`. No alert (drift item 3).
  2. `refused = self._guard.verdict(request)`; `None` → `permission_allow()`.
  3. `refused` → `permission_deny(f"{refused.code.code} {refused.target}: {refused.code.message}")`.
     The guard already wrote the one `hook.alert`.
  4. any raise (`request.paths()` names no path, `branch_of` fails) → `permission_deny(f"{CF209.code}
     {CF209.message}")`.
  Reuse `CheckToolUseRequest` — the probe shows the same `session_id`, `cwd`, `tool_name`, `tool_input`,
  and the environment carries `FACTORY_AGENT_ID` / `FACTORY_ROLE` / `FACTORY_HOME`. No new request model.
- `runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py` (new), using
  `WORKTREE = "/Users/u/.celestia/acme-shop/work/operations-director"`, `SESSION`, `ENVIRONMENT`,
  `PATHS = GuardPaths("docs/priorities.md", "docs/wiki/")`, `SCRATCHPAD_ROOT` as
  `test_check_tool_use_usecase.py:14-26` does:
  - `test_should_answer_allow_when_the_guard_allows_the_write` (AC1) — `Edit` of
    `<worktree>/docs/README.md` as `review-lead`; assert the whole `permission_allow()` dict and
    `runner.calls == []`.
  - `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role` (AC1) — `Write` of
    `<worktree>/.github/workflows/ci.yml` as `review-lead`; assert `behavior == "deny"` and
    `message.startswith("CF202 ")`.
  - `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` (AC1) — `WebFetch` with
    `{"url": …}`; assert the exact sentence names `WebFetch` and `runner.calls == []`.
  - `test_should_answer_deny_when_the_guard_raises` (AC1) — `Write` with `tool_input={}`; assert
    `message.startswith("CF209 ")`.
  - `test_should_report_one_alert_when_it_denies` (AC1) — the CF202 case; assert one `hook.alert` call
    with `rule == "protected-path"` and `target` the path.
  - `test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree`
    (AC2) — first test written, from the 04:38 path of 2026-12-08-02; role and agent
    `operations-director`, `Edit` of `<worktree>/.claude/skills/factory-dev/SKILL.md`.
  - `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` (AC3) — role `dev`, worktree
    `…/work/lab-1/story-4-3`, `Edit` of `<worktree>/.claude/settings.json`; assert `deny`, the message
    holds `CF202` and `.claude/settings.json`, and one alert.
- `runtime/celestia/modules/guarding/usecases/__init__.py`: add the import and the `USE_CASES` entry,
  as the other modules do.
- Contract: AD-23, AD-26 (`:622`), `hooks.md:34`, D31 (`designs/README.md:248`), D7.

### 4. Controller, module wiring and the fail-closed answer (AC1)

- `runtime/celestia/modules/guarding/guarding_controller.py`: constructor gains
  `answer_permission_request: AnswerPermissionRequestUseCase`; new method
  `answer_permission_request(self, hook_input, environment)` that builds
  `CheckToolUseRequest.from_hook_input(...)` and executes it, beside `pre_tool_use` (`:57-62`).
- `runtime/celestia/modules/guarding/guarding_module.py`:
  - `controller()` builds one `WriteGuard` (`:47`) and passes it to `CheckToolUseUseCase` and
    `AnswerPermissionRequestUseCase`.
  - add `PERMISSION_EVENTS = frozenset({"permission-request"})` with the comment that its answer is a
    permission decision, and in `refused()` return `HookDecisionResponse.permission_deny(f"{CF209.code}
    {CF209.message}")` for it — before the `TOOL_EVENTS` branch, since the two sets are disjoint.
  - `test_guarding_module.py`: add
    `test_should_deny_with_cf209_when_a_permission_hook_cannot_decide`; assert
    `stdout == permission_deny(CF209).stdout` exactly (today `refused("permission-request")` answers
    `{"continue": false, "stopReason": "CF207 …"}`).
- Contract: AD-9 fail-closed, AD-26, `hook-io.schema.json:181-183`.

### 5. The hook event (AC1)

- `runtime/celestia/apps/hook_app.py`: `PERMISSION_REQUEST = "permission-request"` beside `PRE_TOOL_USE`
  (`:40-48`), append it to `EVENTS` (`:49-59`), and in `_decide` (`:86-111`) add
  `if event == PERMISSION_REQUEST: return controller.answer_permission_request(hook_input, environment)`
  **before** the final `return controller.pre_tool_use(...)`, which is today's catch-all (`:111`) and
  would otherwise answer with the `PreToolUse` shape.
- `runtime/celestia/apps/test_hook_app.py`: add
  `test_should_route_permission_request_to_the_guarding_controller`; `_main("permission-request", …)` with
  a `Write` of `<CWD>/src/auth/lock.py` as `review-lead`; assert `json.loads(stdout) ==
  {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}` and
  `(exit_code, calls) == (0, [])`.
- No shim change: `bin/celestia-hook` ends with `exec … "$@"`
  (`file_cli_shim_repository.py:20-24`).
- Contract: `hooks.md:34`, `hook-io.examples.json[8]`.

### 6. The settings pin (AC1-3)

- `runtime/celestia/shared/domain/rules/render_settings.py:24-33`: add
  `("PermissionRequest", "celestia-hook permission-request")` to `HOOK_PINS`. This is the only place
  that makes a missing entry refuse a launch (`launch_session_handler.py:336-341`).
- `runtime/celestia/shared/domain/rules/test_render_settings.py`:
  - `EVERY_HOOK` (`:40-49`): add `"hooks.PermissionRequest must run a command that names
    celestia-hook permission-request"` as the fourth entry (order follows `HOOK_PINS`), else
    `test_should_name_every_missing_hook_when_a_rendered_file_has_no_working_hook` fails on the 9th
    message.
  - `test_should_register_the_guards_and_the_doorbell_with_their_timeouts_when_a_shipped_template_is_rendered`
    (`:282-385`): add the `"PermissionRequest": [{"hooks": [{"type": "command", "command":
    f"{HOME}/bin/celestia-hook permission-request", "timeout": 5}]}]` entry; the dict is compared whole.
  - new `test_should_hold_a_permission_request_hook_when_any_role_settings_render` (AC1) — render every
    shipped template (`(*SHARED_ROLES, Role.VALIDATOR)`), assert the entry above.
  - new `test_should_name_the_permission_request_hook_when_a_rendered_file_has_none` — render `GOOD`
    without the key, assert `broken_pins` returns the `HOOK_PINS` message. This is the test that proves
    the pin, not just the file.
- `test_render_settings.py` reads the **shipped** files: `TEMPLATES = Path(__file__).resolve().parents[4]
  / "settings"` (`:17`), i.e. `runtime/settings/*.json`. It reads the design template only in
  `test_should_hide_the_commit_trailer_when_a_design_settings_file_is_read` (`:416-437`,
  `05-claude-code-integration/settings/`), which needs no change. `permission_mode(result) ==
  "acceptEdits"` at `:180` stays as the D7 guard.
- Contract: D7 (no `dontAsk`), AD-23, AD-9 (a Role never runs unguarded).

### 7. The seven shipped settings files (AC1-3)

`runtime/settings/{architect,delivery-manager,dev,operations-director,po,review-lead,validator}.json`:
insert, directly after the `PreToolUse` block (`:64`; dev `:63`, validator `:60`), the design's entry
with no matcher:

```json
"PermissionRequest": [
  {
    "hooks": [
      {
        "type": "command",
        "command": "{{home}}/bin/celestia-hook permission-request",
        "timeout": 5
      }
    ]
  }
],
```

`"defaultMode": "acceptEdits"` (`:13`) is not touched. All seven land in one commit: Task 6's pin refuses
the launch of any Role whose file lacks the entry, so a partial change breaks `celestia start`.
- Verify with `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2
  pytest runtime/celestia/modules/sessions/commands/handlers/test_launch_session_handler.py`, which
  renders the real files (`TEMPLATES = RUNTIME / "settings"`, `:40`).
- Contract: D7, `hooks.md:34`, `settings/dev.settings.json`.

### 8. Gates, UAT and the spec's `## Verification` (all ACs)

- The four commands of `AGENTS.md` §9, in order.
- `tests/uat/testcases/TC-9.27-01-no-agent-waits-on-a-permission-prompt.md` on `factory-lab`, with
  `tart-box start` before and `tart-box stop` after. Scenario 1 is the AC2 proof; scenario 2 is the
  `PreToolUse` deny (drift item 5) — record that in the run summary, not as a `PermissionRequest` proof.
- Replace `## Verification` (`spec:133-135`) with: probe 1 PASS (field names), the four gate results,
  `TC-9.27-01` PASS/FAIL/BLOCKED with its run folder, and the two drift notes (items 2 and 5).
- Do not edit `hooks.md`; the two design corrections (drop the `[ASSUMPTION]` marker on `tool_name,
  tool_input`, name `permission_suggestions` as present-and-ignored; the "reports each deny" wording)
  go to the epic-close correct-course.

## The hook's answer rules

| Input | Answer | Alert | Test |
| --- | --- | --- | --- |
| write tool, every path passes `WriteGuard` | `{"behavior":"allow"}` | none | `test_should_answer_allow_when_the_guard_allows_the_write`; AC2 `test_should_allow_the_od_edit_…` |
| write tool, a path the matrix refuses | `{"behavior":"deny","message":"CF202 <path>: <CF202 text>"}` (`CF210` outside the worktree) | one `hook.alert`, `rule: protected-path` | `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`, `test_should_report_one_alert_when_it_denies`; AC3 `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` |
| any other tool (`WebFetch`, `MultiEdit` is a write, `AskUserQuestion`) | `deny`, message "`<tool>` is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent" | none (no `P_ALERT.rule` value) | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` |
| an error inside the use case | `deny` with `CF209` | none | `test_should_answer_deny_when_the_guard_raises` |
| an error before the use case (no `FACTORY_HOME`, malformed input) | `deny` with `CF209` | none | `test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` |

Never an empty answer: every branch returns a `hookSpecificOutput.decision`. `MultiEdit` and
`NotebookEdit` are writes in the guard but absent from `permissions.allow`, so their prompt is answered
by path, not denied as "not a write" — that is why the write branch is chosen by tool name first.

## First failing test per AC (verbatim from the spec's map)

| AC | Tests | Today's failure |
| --- | --- | --- |
| 1 | `test_answer_permission_request_usecase.py`: `test_should_answer_allow_when_the_guard_allows_the_write`, `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`, `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write`, `test_should_answer_deny_when_the_guard_raises`, `test_should_report_one_alert_when_it_denies`; `apps/test_hook_app.py`: `test_should_route_permission_request_to_the_guarding_controller`; `shared/domain/rules/test_render_settings.py`: `test_should_hold_a_permission_request_hook_when_any_role_settings_render` | the use-case file does not exist: collection raises `ModuleNotFoundError: No module named 'celestia.modules.guarding.usecases.answer_permission_request_usecase'`; the hook test gets `(1, "")` from `main` (event not in `EVENTS`); the render test raises `KeyError: 'PermissionRequest'` |
| 2 | `test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree` | same `ModuleNotFoundError` (write it first, from the 04:38 path) |
| 3 | `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` | same `ModuleNotFoundError` |

**Tests the spec misses, and why:**

1. `test_guarding_module.py::test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` — the
   spec covers only "an error inside the use case"; `refused()` answers `CF207 continue:false` today,
   which is not a legal permission answer (drift item 2).
2. `test_render_settings.py::test_should_name_the_permission_request_hook_when_a_rendered_file_has_none`
   — the named test proves the files hold the entry; only this one proves `HOOK_PINS` refuses a launch
   without it.
3. `test_answer_permission_request_usecase.py::test_should_not_report_an_alert_when_the_deny_names_no_rule`
   — pins the decision in drift item 3 so a later change cannot silently start writing a mislabelled
   `guard.alert`.

## Proof each check can go red

| Check | Today's exact failure |
| --- | --- |
| AC2 OD test (`<od-worktree>/.claude/skills/factory-dev/SKILL.md` in the OD worktree) | `pytest … -k od_edit` → `ERROR … ModuleNotFoundError: No module named 'celestia.modules.guarding.usecases.answer_permission_request_usecase'`. With the use case present but `guard.verdict` bypassed (a copy of `_check_write` that drops `may_write`), it also fails: `.claude/**` is not Protected for `review-lead`, so the allow assertion catches it. |
| AC3 Dev deny of `.claude/settings.json` | same collection error today; with a `may_write`-only implementation (no `GUARD_FILES` reading, `_allowed:216-217`) the test fails `assert "deny" == "allow"` — `GUARD_FILES` is what makes this path refused for the Dev whose row is empty. |
| allow/deny routing in `hook_app` | `main(["permission-request"], …)` today: `"permission-request" not in EVENTS` → `print(USAGE, file=sys.stderr)` and `return 1`; the test's `json.loads(stdout)` raises `json.JSONDecodeError` on `""`. With the constant added but the `_decide` branch forgotten, the fall-through `return controller.pre_tool_use(...)` (`:111`) answers `hookEventName: "PreToolUse"` and the test fails on that key. |
| the settings render test | before Task 7, `result["hooks"]["PermissionRequest"]` raises `KeyError: 'PermissionRequest'`, and `broken_pins` returns no PermissionRequest line. After Task 7 without Task 6's test edits, the exact-dict test (`:282-385`) fails with one extra key, and `test_should_name_every_missing_hook…` fails with a 9th message — the two ways the render test is a live guard rather than a snapshot. |

## Test plan

| AC | Level | Command |
| --- | --- | --- |
| 1 | unit (module + app + domain) | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/modules/guarding runtime/celestia/apps/test_hook_app.py runtime/celestia/shared/domain/rules/test_render_settings.py` |
| 2, 3 | unit (module) | same command, `-k "od_edit or claude_settings_json"` |
| 1-3 | integration (launch renders the real settings) | `… pytest runtime/celestia/modules/sessions/commands/handlers/test_launch_session_handler.py` |
| 1-3 | end-to-end (UAT, VM) | `tests/uat/testcases/TC-9.27-01-no-agent-waits-on-a-permission-prompt.md` on `factory-lab` |
| all | gates | `ruff format --check`, `ruff check`, full `pytest`, `node --test "installer/**/test_*.mjs"` (AGENTS.md §9) |

## Contract check

- **No new record kind.** The deny reuses `guard.alert` through the existing `hook.alert`.
- **No RPC method.** `hook.alert` is the only call, and only for a write deny — as `PreToolUse` already
  does. The decision never asks the runner; a denied alert spools when the socket is down
  (`WriteGuard._spool`, moved from `_spool_alert`).
- **No new error code.** `CF202` (protected path), `CF210` (outside the worktree), `CF209` (fail
  closed). The "not a write" deny carries no code, per the spec's message text.
- **No new request model, no new controller beyond `answer_permission_request`.**
- **`defaultMode` stays `acceptEdits`; `dontAsk` appears nowhere.** `test_render_settings.py:180`
  already asserts it for every shipped template.
- **Design files are not edited.** Two corrections are reported (Task 8).

## Risks

### Intent gaps

1. **The last in-pane escape hatch closes.** Any tool outside a Role's `permissions.allow`
   (`WebFetch`, `WebSearch`, an MCP tool) is now denied, where today a human could approve it in the
   pane that also blocked J6. D7 chose this ("`dontAsk` … denies every call that would prompt" was the
   rejected alternative, and the guard-based hook denies the same set minus legal writes), and the spec
   records it as decision 1. Consequence to state in the Story report: a Role that needs a web read must
   ask through its channel, or the User adds the tool to `allow` in a Proposal.
2. **Dialogs other than a tool permission stay.** The workspace-trust dialog and an MCP-server approval
   show before any tool runs; the `PermissionRequest` hook cannot answer them. The probe had to press
   `Down`+`Enter` for trust (`probe-report…§Probe 1`). This is not N3's path (trust is per repo path and
   already granted), but the AC's "no prompt reaches the pane" is true only for tool permissions. Put it
   in the deferred list for the epic close, not in this Story.
3. **A non-write deny leaves no `guard.alert`.** See Q1.

### Irreversibles

- The settings change takes effect at every Role's next launch (a config trigger, not code): a wrong
  entry denies or malforms every tool call in the court. Revert is a code change plus a relaunch.
- `HOOK_PINS` makes a stale settings file refuse a launch (`CF608`), so Tasks 6 and 7 must land
  together. That refusal is the safety net, not a hazard.
- Once merged, every new session answers prompts through the guard; there is no per-Role switch.

### Footprint

21 product files: 1 new module file, 1 new use case, 1 new test file; 7 shipped settings; 11 edited
files (`hook_app`, its test, `check_tool_use_usecase` + its test, `hook_decision_response`,
`guarding_controller`, `guarding_module` + its test, `render_settings` + its test). Plus the spec's
`## Verification` and the UAT run folder. No new dependency, no `pyproject.toml` change, no installer
change.

## Open questions

1. **Which `P_ALERT.rule` should a non-write deny report, if any?**
   - (a) **No alert** — recommended. Precedent: `CF208` and `CF209` write none "because `P_ALERT.rule`
     has no value for it" (`check_tool_use_usecase.py:36-38`); the alternative is a mislabelled
     `protected-path` row.
   - (b) Report it as `protected-path`: the deny appears in the ledger but claims a path refusal that
     did not happen; the digest then over-counts path denies.
   - (c) Add a rule value (e.g. `tool-not-allowed`): complete ledger, but `P_ALERT.schema.json` and
     `_api.json` `hook.alert` are design contracts, so it needs a `bmad-correct-course` first.
   Cost of (a): an incomplete deny ledger for a branch that cannot fire under the shipped `allow` lists.
   Cost of (c): a design change inside a low-risk Story.

2. **Should `CF209`'s text change for a permission deny?**
   - (a) **Use it verbatim** — recommended, contract-safe: the message is design-pinned in
     `error-codes.md`, and `HookDecisionResponse.denied` already pairs code and text.
   - (b) Use the `CF209` code with a permission-specific sentence ("the guard could not read this
     request") — clearer to the Agent, but the code's text no longer matches its meaning anywhere else.
   - (c) A new code — rejected by the Story's contract ("no new error code").

Both are wording/ledger choices, not behavior choices: the answer is `deny` either way, and neither
blocks the build. If the leader answers neither, build (a) and (a).

## Deferred items this Story unlocks

`deferred-work.md` holds no entry for 9.27, so nothing is removed there. The Story unblocks:

- **Story 9.23 / RETRO-9-05.** J6's blocker is gone: a `blocked-session` restart and the deaf-wake
  health row can now be validated without a permission prompt stopping the OD first.
- **Two design corrections for the epic-close correct-course** (do not edit the designs now):
  1. `hooks.md:34` — drop `[ASSUMPTION]` from `tool_name, tool_input` (probe PASS) and name
     `permission_suggestions` as present and ignored.
  2. `hooks.md:34` — "reports each deny" is not true for a non-write deny; say "reports each path deny".
- **One new risk for the register** (if the leader wants it recorded): the workspace-trust and
  MCP-server dialogs are outside a `PermissionRequest` hook, so "no prompt reaches the pane" holds for
  tool permissions only.
