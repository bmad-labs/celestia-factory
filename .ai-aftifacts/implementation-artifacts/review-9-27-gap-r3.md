# Review 9.27 — verification gap, round 3 (final)

Target: `eca5bebb...7ccb7a81` on `story/9-27-no-agent-waits-on-a-permission-prompt`. All reads at
`7ccb7a81`. Copy: `$TMPDIR/celestia-review-gap-9-27-r3/`, made with `git archive 7ccb7a81`. Mutants were
applied and reverted inside that copy; `diff -r` against a second fresh archive says the copy equals
`7ccb7a81`, and the targeted suite is green (327 passed). No VM, no `tests/uat/`, no planning edits.

Lens: can each round-3 fix fail a test? Method: revert the fix, run the test that the report names, show
red, restore, compare sha256 with the pristine file.

## Y1–Y6 revert evidence

| Row | Revert applied | Test run | Result |
| --- | --- | --- | --- |
| Y1 (env write) | delete `"FACTORY_WORKTREE": str(worktree),` at `session_environment.py:55` | `test_session_environment.py`, `test_launch_session_handler.py`, the guard files | RED — 10 failed (`KeyError: 'FACTORY_WORKTREE'` in the launch test) |
| Y1 (launch thread) | pass `command.cwd.parent` at `launch_session_handler.py:141` | `test_launch_session_handler.py` | RED — 1 failed (`assert '/…/work' == '/…/work/po'`) |
| Y1 (guard refusal) | delete `write_guard.py:62-63` | `test_answer_permission_request_usecase.py`, `test_check_tool_use_usecase.py` | RED — 1 failed. **Only** `…is_missing` failed; see F2 |
| Y2 | `is_own_scratchpad(located, root, …)` → `request.worktree` at `write_guard.py:70` | the two guard files | RED — 1 failed (`test_should_allow_a_scratchpad_write_when_the_session_changed_directory`) |
| Y3 (`CF208`) | delete the `PANE_QUESTION_TOOL` branch at `answer_permission_request_usecase.py:28-31` | the two guard files | RED — 1 failed (`test_should_answer_cf208_when_the_agent_asks_the_user_a_question`) |
| Y3 (wording) | restore `CF201 {tool} needs a permission this Role does not grant; ` | the two guard files | RED — 2 failed (WebFetch and Task wording) |
| Y4 (duplicate entry) | restore the permissive `_runs_command` loop | `test_render_settings.py` | RED — 1 failed (`…when_the_file_lists_it_twice`) |
| Y4 (one hook per entry) | drop `len(hook_list) != 1` at `render_settings.py:140` | `test_render_settings.py` | **GREEN — survived.** See F5 |
| Y5 (probe registration) | delete the `PermissionRequest` line at `claude_smoke_probes.py:157` | `test_claude_smoke_probes.py` | RED — 2 failed (registration and `acceptEdits` copy) |
| Y5 (settings mode) | `waiting_settings` `"acceptEdits"` → `"default"` | `test_claude_smoke_probes.py` | RED — 1 failed |
| Y5 (launch mode) | `_waiting` `"acceptEdits"` → `"default"` at `claude_smoke_test_api.py:273` | `test_claude_smoke_test_api.py` | **GREEN — survived** (16 passed). See F3 |
| Y1 (scan root) | `if False` at `check_tool_use_request.py:129` | the two guard files | **GREEN — survived** (127 passed). See F4 |
| Y6 | pre-fix emulation: no `FACTORY_WORKTREE` + `root = request._worktree_root()` | the row set, measured directly | Row `cwd-outside-relative-escape` answers `CF210` **both** before and after. See F1 |

Checks that the leader asked for:

- Env-var coverage: `test_should_name_the_worktree_when_any_role_environment_is_built`
  (`test_session_environment.py:89-106`) has nine ids — the five shared Roles, `dev`, `validator`,
  `lab-2-dev`, `lab-2-validator`. Every `Role` member and both Lab kinds are covered.
- Missing variable is a test, not only a code path: `test_should_refuse_cf210_when_the_launch_worktree_is_missing`
  (`test_answer_permission_request_usecase.py:302`). It is red when the refusal is removed.
- Smoke probe registration fails when the entry is deleted: yes (Y5 row).
- Duplicate-entry pin fails when a second entry is added: yes (Y4 row). Probe of the fixed code: a
  second **valid** entry is also named, and two hooks inside one entry are named.

## Findings

### F1 — the Y6 row passes on the pre-fix code, so the stated defect can return

- **Changed surface:** a relative write path is resolved from the hook `cwd` and then tested against the
  launch root — `write_guard.py:61-74`, `located = named if named.is_absolute() else request.worktree / named`.
- **Impacted consumer or site:** the parametrized row set at
  `test_answer_permission_request_usecase.py:265-282`, consumed by `AnswerPermissionRequestUseCase.execute`.
- **Existing test evidence:** the row named `cwd-outside-relative-escape` is
  `("/tmp/elsewhere", "../../etc/passwd", "CF210")` (`test_answer_permission_request_usecase.py:273`).
  With the pre-fix behaviour (no `FACTORY_WORKTREE`, `root = request._worktree_root()`), that row still
  answers `CF210`, because `../../etc/passwd` leaves the `cwd` either way. The row that changes under the
  pre-fix code is `cwd-outside-absolute-inside` (`:272`), which exercises absolute paths, not the
  relative-path fix. A grep for `elsewhere` in `modules/guarding` and `apps/test_hook_app.py` finds only
  `:271-273`.
- **Missing verification:** a relative path from an outside `cwd` that stays under that `cwd`, for
  example `("/tmp/elsewhere", "src/auth/lock.py", "CF210")`.
- **Demonstration:** measured on the copy — pre-fix: `cwd=/tmp/elsewhere`, path `src/auth/lock.py` →
  `allow`; at `7ccb7a81` → `CF210`. Y6's own sentence in `triage-9-27-r2.md:16` names this case
  ("relative-path-from-outside"), and no test contains it.
- **Consequence:** a regression that judges a relative path by the `cwd` alone (the pre-fix rule) ships
  with every test green; an Agent that `cd`s out of its worktree can write under that `cwd`.
- **Disposition:** `patch` — add the row above to
  `test_should_judge_the_path_against_the_launch_worktree_when_the_cwd_varies`.

### F2 — the "not absolute" test passes without the non-absolute refusal

- **Changed surface:** `write_guard.py:62-63`,
  `if root is None or not root.is_absolute(): return GuardRefusal(OUTSIDE_WORKTREE, str(request.worktree))`.
- **Impacted consumer or site:** `test_should_refuse_cf210_when_the_launch_worktree_is_not_absolute`
  (`test_answer_permission_request_usecase.py:317-328`), through `WriteGuard.verdict`.
- **Existing test evidence:** the mutant that deletes the whole clause leaves 126 passed and 1 failed;
  only `…is_missing` fails. `…is_not_absolute` stays green because `_below`
  (`protected_path.py:281-288`) joins the relative root textually with the absolute located path, and
  `relative_to` raises `ValueError` → `CF210`. The assertion checks only
  `message.startswith("CF210 ")`, which both branches satisfy.
- **Missing verification:** an assertion that distinguishes the missing/unusable-root refusal from the
  outside-worktree path refusal — for example that the message names the worktree
  (`CF210 {REVIEW_WORKTREE}:`) and not the path.
- **Demonstration:** remove `not root.is_absolute()` only; the test still passes, even though a relative
  `FACTORY_WORKTREE` would then be used as a containment root.
- **Consequence:** Y1's "unusable value refuses `CF210`" half is unverified; a relative root reaches
  `inside_worktree` and `may_write` unchecked.
- **Disposition:** `patch` — make `:328` assert that the refusal names the worktree, e.g.
  `decision_body["message"].startswith(f"CF210 {REVIEW_WORKTREE}:")`.

### F3 — the smoke waiting launch can drop back to `default` with no test failing

- **Changed surface:** `_waiting` starts the session with `"acceptEdits"` —
  `claude_smoke_test_api.py:272-274`.
- **Impacted consumer or site:** `ClaudeSmokeTestApi._waiting`, the proof that a protected-path Write
  waits under the real settings (AD-12, Y5).
- **Existing test evidence:** `test_should_keep_accept_edits_when_the_waiting_settings_are_written`
  (`test_claude_smoke_probes.py:36-49`) reads the copied settings file only. `FakeSmokeApi.start`
  (`test_claude_smoke_test_api.py:58-64`) branches on the prompt text and never reads
  `launch.permission_mode`; no test in the file mentions it.
- **Missing verification:** an assertion on the launch the waiting check starts, e.g.
  `launch.permission_mode == "acceptEdits"` (the fake keeps the launch in `_launch`), or the
  `--permission-mode acceptEdits` pair in `SmokeLaunch.argv` (`shared/domain/types/smoke_launch.py:41`).
- **Demonstration:** mutant `"acceptEdits"` → `"default"` at `claude_smoke_test_api.py:273`:
  `test_claude_smoke_test_api.py` — 16 passed. The settings file still says `acceptEdits`, so the test
  named for `acceptEdits` still passes.
- **Consequence:** the check Y5 called "unprobed" (`defaultMode: default`) can return, and the smoke run
  still reports PASS while proving the wrong mode.
- **Disposition:** `patch` — assert the recorded `permission_mode` of the waiting launch in
  `test_should_log_every_agent_status_it_saw_when_the_checks_pass` or a sibling test.

### F4 — the scan root from `FACTORY_WORKTREE` is not exercised

- **Changed surface:** `_worktree_root()` prefers an absolute launch root —
  `check_tool_use_request.py:129-130`, used by `_scan_target` (`:113`).
- **Impacted consumer or site:** `holdout_target()` for `Grep`/`Glob`, through
  `CheckToolUseUseCase.execute`.
- **Existing test evidence:** every scan test sets `FACTORY_WORKTREE` to `WORKTREE`
  (`test_check_tool_use_usecase.py:19-25`), and `WORKTREE` is exactly the path the layout guess
  (`work/<role>`) yields. The scan tests at `:390-460` therefore read the same root through either
  branch.
- **Missing verification:** a scan whose hook `cwd` is outside the launch worktree and whose `path` is
  the launch worktree root, expecting the holdout deny (`CF203`, `holdout-read`).
- **Demonstration:** with `cwd=/tmp/elsewhere`, `Grep path=/…/work/review-lead`, `holdout_target()`
  answers the worktree path at `7ccb7a81` and `None` under the mutant. Mutant `if False` at `:129`:
  the two guard files — 127 passed.
- **Consequence:** a `cd` out of the worktree plus a scan of the worktree root reads the holdout folder
  after a regression, and no test fails.
- **Disposition:** `patch` — add a case to
  `test_should_deny_a_scan_from_a_subdirectory_when_it_reaches_the_worktree_root` with
  `cwd="/tmp/elsewhere"` and `path=WORKTREE`.

### F5 — `_runs_command` pins one entry, not one hook per entry

- **Changed surface:** `render_settings.py:140`,
  `if len(hook_list) != 1 or not isinstance(hook_list[0], dict):`.
- **Impacted consumer or site:** `broken_pins`, the check that every shipped settings file holds the
  `PermissionRequest` pin (Y4).
- **Existing test evidence:** `test_should_name_the_permission_request_hook_when_the_file_lists_it_twice`
  (`test_render_settings.py:488-501`) appends a second **entry**. No fixture has an entry with two hooks.
- **Missing verification:** a case that appends a second hook to `hooks.PermissionRequest[0]["hooks"]`
  and expects the same message.
- **Demonstration:** mutant that keeps `len(entries) != 1` but drops `len(hook_list) != 1`:
  `test_render_settings.py` — 75 passed. The fixed code does name such a file (measured: `broken_pins`
  returns the message), so the behaviour exists and only the test is absent.
- **Consequence:** a settings file that gains a second, arbitrary hook inside the single
  `PermissionRequest` entry passes the pin; "exactly one entry per event and its timeout" is not fully
  enforced by a test.
- **Disposition:** `patch` — add the two-hook fixture case beside the duplicate-entry test.

## Other findings

- `write_guard.py:62-63` returns the refusal before `self.report(...)`, so a session with a missing or
  unusable `FACTORY_WORKTREE` is denied on every write with no `hook.alert` record. The two `CF210`
  tests read the message only and assert nothing about `runner.calls`; no test pins either the presence
  or the absence of the alert. The other refuses (`:73`, `:84`) do report.

## Not covered here

- UAT `TC-9.27-01` stays NOT RUN; this round used no VM and no `tests/uat/` file.
- Groups above 5 similar sites were not expanded: only the guard, settings and smoke sites carry the
  round-3 change.
