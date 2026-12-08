# Review: Story 9.27 round 2 — verification gaps

Base `0caf001f`. Head `eca5bebb` (`eaf52f60` code + triage record). Lens: can each round-2 fix fail a
test? Read-only: every mutant ran in `$TMPDIR/celestia-review-gap-9-27-r2/` (a `git archive` of
`eca5bebb`); each file was restored and compared byte for byte with a second, untouched extraction.
No product file, planning artifact, `tests/uat/` or VM was touched.

Method: one mutant per triage row, then the named test file. Baseline for the five touched test files at
`eca5bebb`: `242 passed`. Four gates were not re-run here; the builder's counts are not re-verified.

## T1–T9: mutant, red test, restore

| # | Fix under test | Mutant applied in the copy | Red test | Result |
| --- | --- | --- | --- | --- |
| T1 | `write_guard.py:61` `root = request.worktree_root` | `root = request.worktree` (round-1 rule, judge against `cwd`) | `test_should_judge_the_path_against_the_worktree_root_when_the_cwd_varies[subdirectory-relative-up]`; `test_should_allow_a_write_when_the_cwd_is_a_subdirectory_of_the_worktree` | 2 failed, 116 passed |
| T2 | `check_tool_use_request.py:75-79` blank path ignored | drop `and value.strip()` (round-1 list) | `test_should_answer_deny_when_the_guard_raises[empty-path]`, `[blank-path]`; `test_should_deny_cf209_when_a_write_tool_names_no_usable_path[empty-path]`, `[blank-path]` | 4 failed, 114 passed |
| T3 | `answer_permission_request_usecase.py:13-16` `CF201` prefix | drop `"CF201 "` from `NOT_ALLOWED_MESSAGE` | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write` (+ Task test, + schema `non-write-deny`) | 3 failed, 17 passed |
| T4 | `test_answer_permission_request_usecase.py:287` schema check | (a) `hook-io.schema.json` `hookEventName` const renamed; (b) `hook_decision_response.py:55` deny gains an extra `code` key while `message` stays byte-identical | (a) all four `[…schema_valid…]` ids; (b) `[protected-deny]`, `[non-write-deny]`, `[fail-closed-deny]` | (a) 4 failed; (b) 3 of 4 schema ids failed |
| T5 | `answer_permission_request_usecase.py:34-35` full `CF202 <path>: <message>` | drop `": {refused.code.message}"` | `test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role`; `test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason` | 2 failed, 18 passed |
| T6 | `render_settings.py:141` `hook.get("timeout") == timeout` | (a) drop the timeout conjunct; (b) `HOOK_PINS` `PermissionRequest` 5 → 10 | (a) `test_should_name_the_permission_request_hook_when_its_timeout_is_not_five`; (b) 25 failed, incl. `…keep_every_pin_when_a_shipped_template_is_rendered` (`broken_pins(...) == []`) and `…hold_a_permission_request_hook…` (`timeout: 5`) | (a) 1 failed; (b) 25 failed |
| T7 | `test_hook_app.py:706` fail closed through `main` | `guarding_module.py:75-78` answer `stopped(CF209)` (`{"continue": false}`) instead of a legal deny | `test_should_deny_with_cf209_when_a_permission_request_input_is_unparsable` | 1 failed, 1 passed |
| T8 | `claude_smoke_test_api.py:278-284` waiting check needs the input | (a) delete the `if not inputs: return SmokeResult(...)` branch; (b) delete `claude_smoke_probes.py:154` `"PermissionRequest": [_entry(command("permission-request"), 5)]` | (a) `test_should_fail_the_waiting_check_when_no_permission_request_arrives`; (b) **no test failed** | (a) 1 failed; (b) 17 passed → gap |
| T9 | `test_answer_permission_request_usecase.py:134` `Task` denied `CF201` | `answer_permission_request_usecase.py:27` allow `Task` before the non-write deny | `test_should_answer_deny_with_cf201_when_a_task_prompt_is_not_a_write` | 1 failed |

Checks the leader named:

- T1 uses a real relative path: yes, `f"{REVIEW_WORKTREE}/src", "../docs/README.md"`, and the PreToolUse
  copy uses `../docs/README.md` (`test_check_tool_use_usecase.py:773`). Both went red.
- T2 names a write tool: yes, `_request("Write", {"file_path": ""})` and `CheckToolUseRequest` gets
  `Write`. Only the blank/empty half of `paths()` went red; `no-path` was red in round 1 already.
- T4 loads the real file: yes. Mutating the schema at
  `designs/05-claude-code-integration/hook-io.schema.json` turned all four ids red, so the test reads the
  shipped schema, not a fixture. Mutating one answer (extra key, same `message`) also turned the three
  deny ids red.
- T6 asserts the value: yes, in both directions. 30 breaks it, and pinning 10 breaks the shipped-template
  test, so 5 is pinned against the real templates.
- T7 is not a copy of T4: T4 runs the use case and validates stdout against `$defs/permissionDecision`;
  T7 runs `main(["permission-request"], stdin="{"")` and asserts `exit_code == 0`, the exact `CF209`
  deny body, and `"continue" not in answer`. Different entry, different assertion.
- T8's smoke assertion when the probe is removed: **(b) stayed green** — see M1.

## Findings

### M1 — the probe half of T8 has no test; only the check half does

- **Changed surface:** `claude_smoke_probes.py:154` adds `"PermissionRequest": [_entry(command("permission-request"), 5)]`
  to the smoke run's `--settings` document, and `claude_smoke_probes.py:46-48` adds the
  `elif event == "permission-request": pass` branch.
- **Impacted consumer or site:** `ClaudeSmokeTestApi._waiting` at
  `claude_smoke_test_api.py:278-284`, which reads `folders.hooks / "permission-request.jsonl"` and
  fails `agent-statuses` when no input arrived. The only place that file is written is the smoke probe
  script, launched from the settings entry at `claude_smoke_probes.py:154`.
- **Existing test evidence:** `test_claude_smoke_test_api.py:313`
  (`test_should_fail_the_waiting_check_when_no_permission_request_arrives`) drives `FakeSmokeApi`, whose
  `start` at `test_claude_smoke_test_api.py:62-63` calls `self._hook(launch, "permission-request", …)`
  itself. The fake never reads the settings document, so the real registration is never on the path.
  `test_claude_smoke_probes.py` (the only test that imports `prepare`) asserts `apiKeyHelper` alone
  (`:17`); I searched the repo for `smoke_probes`, `SmokeFolders`, `waiting_settings` and found no other
  assertion on the smoke `hooks` document. Removing the line at `:154` left `17 passed`.
- **Missing verification:** an assertion that the run's settings (or `waiting_settings`'s copy) carry a
  `PermissionRequest` entry whose command names `permission-request` with timeout 5, or a `prepare`-based
  test that the probe script records a `permission-request` line.
- **Demonstration:** delete `claude_smoke_probes.py:154`. Every test passes. A real
  `celestia smoke-test` then never fires the hook, `_waiting` finds no input and reports
  `agent-statuses` failed on every run, with the message about the waiting Write.
- **Consequence:** the fix's probe half ships unverified: a regression that drops it makes `celestia
  smoke-test` fail permanently for the User, and no test in the normal gate says so.
- **Disposition:** `patch` — one assertion in `test_claude_smoke_probes.py` on
  `json.loads(folders.settings.read_text())["hooks"]["PermissionRequest"]`, and the same against
  `waiting_settings(...)`.

### M2 — the T1 `cwd-outside` case passes without observing the branch it names

- **Changed surface:** `check_tool_use_request.py:132-135` — a `cwd` outside `<FACTORY_HOME>/work` makes
  `_worktree_root` return that `cwd`, so `WriteGuard.verdict` (`write_guard.py:61-66`) judges the path
  against `cwd`.
- **Impacted consumer or site:** `AnswerPermissionRequestUseCase.execute` and
  `CheckToolUseUseCase.execute` for any write whose `cwd` is outside the AD-8 layout, e.g.
  `/tmp/elsewhere`.
- **Existing test evidence:** `test_answer_permission_request_usecase.py:248` — the param row
  `("/tmp/elsewhere", f"{REVIEW_WORKTREE}/src/auth/lock.py", "CF210")`. The path is absolute, so
  `inside_worktree` fails whichever root is used: this row also stayed green under the T1 mutant
  (`root = request.worktree`), so it cannot detect a regression in the root lookup. No test names a
  relative path with a `cwd` outside the layout.
- **Missing verification:** a row `("/tmp/elsewhere", "lock.py", …)` stating the expected answer for a
  relative write from an outside `cwd`, and the same for a subdirectory that leaves the layout.
- **Demonstration:** I ran the use case in the copy with `cwd=/tmp/elsewhere`, `Edit {"file_path":
  "lock.py"}`, for `review-lead` and for `lab-1-dev`: both returned
  `{"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}`.
  The path resolves to `/tmp/elsewhere/lock.py`, outside every worktree. No test would fail.
- **Consequence:** a session whose `cwd` left the layout can write outside its worktree, and the case
  whose id is `cwd-outside` gives assurance it cannot.
- **Disposition:** `patch` (test) + decision. Add the relative row; decide whether `_worktree_root`
  should refuse a `cwd` outside `work/` instead of answering it. The docstring at
  `check_tool_use_request.py:129` calls the fallback deliberate for the scan; for a write it is a
  fail-open.

## Other findings

- `check_tool_use_request.py:134-135` returns the `cwd` as the root when the hook's `cwd` is outside
  `<FACTORY_HOME>/work`. For a write that is fail-open: `WriteGuard.verdict` then treats everything under
  that `cwd` as inside the worktree, and `may_write(role, cwd, …)` applies the Role row to it. The probe
  above shows `allow` for `review-lead` and `dev`. Round 1 behaved the same (it judged against `cwd`
  always), so this is not a round-2 regression; it is the boundary T1 named and did not close.

## Counts and verdict

- T1–T9: 9 rows read; 8 fully pinned by a test that goes red; 1 half pinned (T8).
- High: 0. Medium: 2 (M1, M2). Other: 1.
- Verdict: **FAIL** — T8's probe registration passes the suite when removed, and the T1 `cwd-outside`
  case cannot fail while a relative write from outside `cwd` is allowed.
