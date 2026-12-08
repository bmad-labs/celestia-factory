# Review 9.27 — verification gaps, round 1

Lens: is this covered by tests? Read at `0caf001f` (`c3955cc1...0caf001f`). Mutants only in
`$TMPDIR/celestia-review-gap-9-27/`, removed after; product tree not edited. No VM.

## Coverage map

| AC / new branch | Test that fails if the line is wrong |
| --- | --- |
| AC1 allow, guard passes | `test_should_answer_allow_when_the_guard_allows_the_write` (exact dict, `runner.calls == []`) |
| AC1 write deny, CF202 | `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role` (prefix only) |
| AC1 write deny, alert | `test_should_report_one_alert_when_it_denies` |
| AC1 non-write deny names the tool | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` (exact dict) |
| AC1 non-write deny writes no alert | `test_should_not_report_an_alert_when_the_deny_names_no_rule` |
| AC1 internal error in the use case → CF209 | `test_should_answer_deny_when_the_guard_raises` (`paths()` raises) |
| AC1 error before the use case → CF209 | `test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` |
| AC1 `permission-request` routing | `test_should_route_permission_request_to_the_guarding_controller` |
| AC1 no runner call | `runner.calls == []`, `spool.reports == []` in the fakes; `calls == []` in the routing test |
| AC1 no record read | **none** (finding 3) |
| AC1 legal answer shape vs `hook-io.schema.json` | **none** (finding 1) |
| AC2 OD `.claude/skills/.../SKILL.md` allow | `test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree` |
| AC3 Dev `.claude/settings.json` deny | `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` |
| Seven settings files | 6 roles: `test_should_hold_a_permission_request_hook_when_any_role_settings_render`; `dev`: `test_should_carry_the_holdout_and_secrets_deny_rules...[dev]` and `test_should_record_the_story_a_dev_agent_builds...` (M4) |
| `HOOK_PINS` pair | `test_should_name_the_permission_request_hook_when_a_rendered_file_has_none`, `test_should_name_every_missing_hook...` (M6) |
| `EVERY_HOOK` / exact hooks dict | `test_should_register_the_guards_and_the_doorbell_with_their_timeouts...` |

Gaps below. Counts: 0 high, 2 medium, 1 low.

### The `PermissionRequest` answer is never validated against `hook-io.schema.json`, and the non-write deny breaks it

- **Changed surface:** `runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:13-15` —
  `"NOT_ALLOWED_MESSAGE = ("` / `"{tool} is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"`.
- **Impacted consumer or site:** Claude Code reads the hook's stdout as `hookSpecificOutput.decision`. The
  contract is `designs/05-claude-code-integration/hook-io.schema.json:471` —
  `"pattern": "^CF2[0-9]{2} "`, under `"message"`.
- **Existing test evidence:** `runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py:106`
  asserts the exact non-conforming sentence:
  `message = "WebFetch is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"`.
  No test in the repo loads `hook-io.schema.json`: `grep -rn 'hook-io.schema' runtime tests` finds only
  docstrings, and `JsonschemaValidator` (`runtime/celestia/shared/api/impl/jsonschema_validator.py`) is
  never given that schema. The four output assertions are exact-dict or `startswith` compares.
- **Missing verification:** one test that validates each `PermissionRequest` stdout (allow, CF202 deny,
  non-write deny, CF209 deny) against `#/$defs/permissionDecision`.
- **Demonstration:** the non-write deny ships a `message` that fails the design pattern. The suite is green
  (`304 passed` at `0caf001f`), so no check would flag it. The report records the deviation
  (`report-9-27.md:121-123`) but no test enforces the contract, and the next schema reader is Claude Code.
- **Consequence:** Claude Code may reject the answer and show the pane prompt — the exact failure AC1
  forbids — and nothing in the suite notices.
- **Disposition:** `patch` — add `test_should_validate_every_permission_answer_when_the_design_schema_is_read`
  that loads the design schema and runs `JsonschemaValidator` over the four answers. It fails today on the
  non-write branch, so the declared deviation must be settled (design correction or a `CF2NN` message).

### The deny reason text is unpinned; deleting it keeps every test green

- **Changed surface:** `runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:33-35` —
  `f"{refused.code.code} {refused.target}: {refused.code.message}"`.
- **Impacted consumer or site:** the Agent's transcript, which reads the deny `message` (AC1 "deny with a
  reason"; plan answer table `plan-9-27.md:324` states `CF202 <path>: <CF202 text>`).
- **Existing test evidence:** `test_answer_permission_request_usecase.py:92` asserts only
  `decision_body["message"].startswith("CF202 ")`; `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason`
  asserts only `"CF202"` and the path. Neither asserts `refused.code.message`.
- **Missing verification:** an assertion on the full message, or at least on `ErrorCode.PROTECTED_PATH.message`
  being present.
- **Demonstration:** mutant M7 replaced the message with `f"{refused.code.code} {refused.target}"`. All
  `304` tests still passed, so the reason text can vanish unnoticed.
- **Consequence:** a deny the Agent cannot act on ("CF202 /path") replaces the coded reason, and no test fails.
- **Disposition:** `patch` — extend `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`
  to assert the full `f"CF202 {written}: {ErrorCode.PROTECTED_PATH.message}"`.

### "The hook reads no record" has no test at all

- **Changed surface:** the new use case's import graph,
  `runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:8-11` — no repository
  module today.
- **Impacted consumer or site:** the hook process (`apps/hook_app.py:118-129` builds
  `JsonRegistryRepository` but the permission path never reads it); the spec states the constraint at
  `spec-9-27-no-agent-waits-on-a-permission-prompt.md:85` — "the hook process reads no records".
- **Existing test evidence:** the runner-call half is covered by a recording fake
  (`runner.calls == []` at `test_answer_permission_request_usecase.py:76,162`; `calls == []` in the routing
  test). The record-read half has no check: the only import scan is
  `runtime/celestia/shared/domain/test_domain_imports.py`, which covers `shared/domain` only, and
  `runtime/celestia/apps/test_app_dependencies.py` checks third-party dependencies only.
- **Missing verification:** an import/layer test on the guarding module, or a repository fake that raises
  on any read.
- **Demonstration:** adding `from celestia.shared.files.repositories.json_registry_repository import ...`
  and one `.sessions()` call to `AnswerPermissionRequestUseCase` would leave all `304` tests green; the
  use-case tests pass a `FakeRunner`/`FakeSpool` only, so nothing observes a record read.
- **Consequence:** the answer starts depending on on-disk state while the spec says it depends on the
  request and the AD-23 rules alone; a future hook then blocks or answers differently when the registry is
  busy.
- **Disposition:** `defer` — no AC outcome changes and the repo has no layer test for any module; record it
  for the epic close rather than add a one-off check here.

## Mutants run (own copy, `$TMPDIR/celestia-review-gap-9-27/`)

| # | Mutation | Tests that failed |
| --- | --- | --- |
| M1 | `hook_app._decide` branch for `PERMISSION_REQUEST` deleted | `test_hook_app.py::test_should_route_permission_request_to_the_guarding_controller` (1 failed) |
| M2 | `guarding_module.refused` `PERMISSION_EVENTS` branch deleted | `test_guarding_module.py::test_should_deny_with_cf209_when_a_permission_hook_cannot_decide` (1) |
| M3 | `WriteGuard.verdict` `may_write` check replaced by `if True:` | 28 failed, incl. `test_should_deny_with_cf202...`, `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` |
| M4 | `PermissionRequest` block removed from `runtime/settings/dev.json` | 3 failed: `test_should_carry_the_holdout_and_secrets_deny_rules...[dev]`, two `test_launch_session_handler.py` dev launches |
| M5 | non-write branch returns `permission_allow()` | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` (1) |
| M6 | `("PermissionRequest", "celestia-hook permission-request")` removed from `HOOK_PINS` | 5 failed, incl. `test_should_name_the_permission_request_hook_when_a_rendered_file_has_none` |
| M7 | CF202 message changed to `f"{code} {target}"` | **none — 304 passed** (finding 2) |

Baseline on the same copy: `304 passed in 26.71s`. M1-M6 are killed; M7 survives.

## Verdict

FAIL — 2 medium and 1 low gap, 0 high. Both mediums are contract drift the suite currently green-lights:
the answer is not checked against the design schema, and the deny reason can be deleted with no failure.
The seven settings files, `HOOK_PINS`, the routing, the CF209 fail-closed path and the three AC scenarios
are covered by tests that a mutant kills.
