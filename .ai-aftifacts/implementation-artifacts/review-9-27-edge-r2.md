# Story 9.27 round 2: edge cases

Lens: forgotten corner cases in `0caf001f...eca5bebb`. Base `0caf001f`, head `eca5bebb` (code
`eaf52f60`). Read at `eca5bebb`. Tests run in a copy of `eca5bebb` at
`$TMPDIR/celestia-review-edge-9-27-r2/tree` (261 MB, `git archive`). No VM, no `tests/uat/`, no
planning edit. Nothing left running.

Verdict: **FAIL**. 5 findings: **0 high, 1 medium, 4 low**. Thirteen of the fifteen named corners are
handled with a test or a proven code path; corner 1 carries F2 and corner 15 carries F4.

## Findings

### F1 (medium) — a `cwd` at or above `work/<role>` turns an ancestor into the guard root

`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:124-140`
(`_worktree_root`), read at `write_guard.py:61` and `:70`.

`_worktree_root` takes the first 1-2 segments under `FACTORY_HOME/work`. When `cwd` is *fewer* than
that, it returns the parent: `work` itself for `cwd = work`, and `cwd` itself when `relative_to` raises
(`:134-135`, `:137-138`). Containment and `may_write` then judge every path relative to that parent, so a
sibling worktree's files are no longer "Protected" and `.claude/settings*.json` no longer matches
`GUARD_FILES`.

Input (measured through `apps/hook_app.py` `main` at `eca5bebb`):

```
FACTORY_HOME=<home>  FACTORY_ROLE=dev  FACTORY_AGENT_ID=lab-1-dev
cwd=<home>/work      tool_name=Write  tool_input.file_path=review-lead/.claude/settings.json
```

- `permission-request` → `{"behavior":"allow"}`.
- `pre-tool-use` → `{}` (no decision, call goes on).
- `cwd=<home>/work/lab-1`, `file_path=story-4-3/.claude/settings.json` → `allow`.
- `cwd=<home>`, `file_path=work/review-lead/.claude/settings.json` → `allow`.

Failure: the live-settings rule (AD-9, `GUARD_FILES`) and worktree containment both pass a write into
another worktree once `cwd` sits at or above the layout root. The relative path gains a leading segment
(`review-lead/…`), so `.claude/**` and `GUARD_FILES` stop matching. `Cd` is not in any Role `allow`
list, so the route needs an ungated cwd change on 2.1.308 (unproven); the guard must not depend on that.
The round-1 shape had the same answer with `cwd` as the root; T1's "whatever cwd says" does not close it.

Fix: return no root (fail closed) when `cwd` is not under `work`, or is fewer than `depth` segments
below it; verify the first segment is the session's own worktree folder. The robust form is to put the
worktree root in the hook environment at launch (`FACTORY_WORKTREE`) and read it here.

Test: **none**. `test_should_judge_the_path_against_the_worktree_root_when_the_cwd_varies`
(`test_answer_permission_request_usecase.py:241-258`) covers `cwd=/tmp/elsewhere`, which denies only
because it is not an *ancestor* of the worktree.

### F2 (low) — a symlinked `FACTORY_HOME` plus a subdirectory `cwd` denies a relative write `CF210`

`check_tool_use_request.py:131-137`, `write_guard.py:66`.

`work = self.project_root / "work"` is compared textually with `cwd`. When `FACTORY_HOME` is reached
through a symlink and Claude reports the physical `cwd` (probe 1 measured a physical path:
`/private/tmp/...`), `relative_to` raises, the root becomes `cwd`, and a `../` write back inside is
outside that root.

Input (measured): `FACTORY_HOME` = a symlink to `<home>`; `cwd=<home>/work/review-lead/src`;
`Edit file_path=../docs/README.md` → `deny CF210 ../docs/README.md: This path is outside your
worktree…`, while the same input with a real `FACTORY_HOME` → `allow` and `cwd=<root>` → `allow`.

Failure: T1's defect (a relative write back inside denied) reappears for a symlinked Factory home. The
Factory creates `~/.celestia/<repo>` itself, so this needs a User symlink; fail-closed, not a hole.

Fix: resolve `project_root / "work"` and `worktree` before `relative_to`, and take `cwd`'s physical
path as the base.

Test: **none**.

### F3 (low) — a session's own scratchpad is refused after a `cwd` change

`write_guard.py:68` (`is_own_scratchpad(located, request.worktree, …)`), rule at
`shared/domain/rules/protected_path.py:126-146`.

The scratchpad slug is computed from the hook's *current* `cwd`. Claude names the folder from the
session's slug at launch. T1 now treats a subdirectory `cwd` as normal, so the two can differ.

Measured at the rule: `is_own_scratchpad(<root>/<launch-slug>/<session>/scratchpad/x.md, cwd=<root>/src,
…)` → `False`; with `cwd=<root>` → `True`.

Input: `cwd=<worktree>/src`, `Write file_path=/private/tmp/claude-501/-Users-…-review-lead/<session>/
scratchpad/x.md` → `deny CF210`.

Failure: a temporary write the Factory tells the Agent to make is refused; the Agent must find another
temp folder. Carried from round 1 (same call), but the new subdirectory support makes it reachable.

Fix: judge the own-scratchpad case from the hook input's `scratchpad_dir` (probe 1 records it) or from
the session's launch `cwd`, not from the current one.

Test: **none**.

### F4 (low) — nothing tests the smoke settings entry T8 added

`runtime/celestia/shared/api/impl/claude_smoke_probes.py:154`.

Mutan: delete the `"PermissionRequest"` line and run
`test_claude_smoke_test_api.py`, `test_claude_smoke_probes.py` → **17 passed**. The new test
`test_should_fail_the_waiting_check_when_no_permission_request_arrives` fakes the log entry
(`FakeSmokeApi.start`), so it never reads the settings file.

Failure: the smoke run would not fire the hook, the check would fail with
"no PermissionRequest input arrived…" on the real run only. Not silent, but the line is unprotected.

Fix: in `test_claude_smoke_probes.py`, assert `settings(...)["hooks"]["PermissionRequest"]` holds
`command` and `timeout == 5`, ideally derived from `HOOK_PINS`.

Test: **none**.

### F5 (low) — `AskUserQuestion` on `PermissionRequest` answers `CF201`, not `CF208`

`modules/guarding/usecases/answer_permission_request_usecase.py:27-30`, against
`check_tool_use_usecase.py:29-31`.

`CheckToolUseUseCase` special-cases `PANE_QUESTION_TOOL` before the write branch. The new use case has
no such branch, so the same tool answers `CF201 AskUserQuestion needs a permission this Role does not
grant…` (measured through `hook_app.main`). Reachable when a session prompts for it and its PreToolUse
matcher does not name it: the smoke settings' matcher is `Bash|Write|Edit|MultiEdit`
(`claude_smoke_probes.py:152`).

Failure: wrong code and no `CF208` text for the same tool on the two hook events; still a deny, so the AC
holds.

Fix: return `HookDecisionResponse.permission_deny(f"{PANE_QUESTION_DENIED.code} …")` for that tool
before the non-write branch.

Test: **none**.

## The fifteen corners

| # | Input | Result | Test |
| --- | --- | --- | --- |
| 1 | worktree root is a symlink; `cwd` physical; absolute and relative paths | handled: the root comes from `cwd`, not from the configured path, so both allow. A symlink inside the worktree that points out is denied `CF210`. The symlinked *home* case is **F2** | `test_should_refuse_a_ticket_tree_file_when_a_symlink_in_the_worktree_reaches_it` (`test_protected_path.py:616`); root-symlink: none |
| 2 | `file_path` is exactly the root, or `.`, or the root plus `/` | handled: `allow`. A write to a directory path fails at the OS; no path outside the root can result | none, no effect |
| 3 | `cwd` deleted | handled: root comes from the layout, `resolve(strict=False)` does not raise; a relative write resolves under the deleted folder or up into the worktree | none, no effect |
| 4 | relative `..` that lands inside | handled: `allow` (measured) | `subdirectory-relative-up` (`test_answer_permission_request_usecase.py:241-258`), `test_should_allow_a_write_when_the_cwd_is_a_subdirectory_of_the_worktree` |
| 5 | `file_path` with a trailing slash | handled: `posixpath.normpath` strips it; `docs/README.md/` allows, `.claude/settings.json/` denies `CF202` | none; rule-level only |
| 6 | uppercase on a case-insensitive volume | handled: `_below` casefolds; `.CLAUDE/settings.json` and `.Claude/Settings.JSON` deny `CF202` (measured) | `test_should_refuse_a_guard_file_to_every_role_when_the_path_is_a_guard` (`test_protected_path.py:75`) |
| 7 | `MultiEdit` with several paths | handled: every `PATH_FIELDS` value is judged, in order; `edits`-only input raises, answers `CF209` | `MultiEdit` row at `test_check_tool_use_usecase.py:114` |
| 8 | `NotebookEdit` | handled: `notebook_path` is a `PATH_FIELDS` entry; a guard path denies `CF202`; no path answers `CF209` | `NotebookEdit` row at `test_check_tool_use_usecase.py:120` |
| 9 | a Bash command that writes, and Bash is in `allow` | handled: no prompt is raised (all seven Role files allow `Bash`), so the hook is not consulted; AD-23 covers file tools, not Bash (design, `hooks.md:33`). The spec's "or a Bash command the guard reads as a write" is not implemented and is stale | `Bash` rows in `test_check_tool_use_usecase.py` |
| 10 | a Bash prompt for a command outside `allow` | handled: `CF201 Bash needs a permission…` (measured). A prompt that appears *despite* `allow` (unmeasured) is also denied `CF201`; message then states the tool is not granted when it is — D7 accepted this | `test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write`; `Bash`-named: none |
| 11 | a read tool prompt | handled: `CF201 Read needs a permission…` (measured) | generic non-write test; `Read`-named: none |
| 12 | hook stdin with `tool_input` as a string | handled: `from_hook_input` raises, `hook_io.answer` answers `CF209`, exit 0 (measured for string, null, list, missing `tool_name`, missing `cwd`, missing `session_id`) | `test_should_deny_with_cf209_when_a_permission_request_input_is_unparsable` covers `{` only |
| 13 | two settings files with the same hook | handled: the pin requires one entry with the command *and* timeout 5. Render writes one entry; a User hook in `~/.claude` is outside Factory control and cannot cause a pane wait | `test_should_name_the_permission_request_hook_when_its_timeout_is_not_five`, `test_should_hold_a_permission_request_hook_when_any_role_settings_render` |
| 14 | 5 s hook timeout with a slow keychain | handled, and the guard reads **no keychain**: no keychain module on the hook path (`hook_app` → `RunnerRpcApi`, `SpoolFileApi`, `config_paths` (tomllib), `worktree_branch` (`.git/HEAD`), `scratchpad`); the deny-path RPC is capped at `HOOK_ANSWER_TIMEOUT` = 2 s (`timings.py:76`) | none needed |
| 15 | smoke probe when the pinned Claude Code lacks the event | handled: `_waiting` fails `agent-statuses` with "no PermissionRequest input arrived…" | `test_should_fail_the_waiting_check_when_no_permission_request_arrives`; the settings line is untested (**F4**) |

## Verified / not verified

- Gates in the copy: the six touched test files → **417 passed**. Full suite not run (695 s; the
  verifier owns it).
- Behaviour probes: `hook_app.main` for malformed stdin, non-write tools, above-root `cwd`, symlinked
  home, trailing slash, uppercase, `..` masking, symlink out, NotebookEdit, MultiEdit, scratchpad slug.
- Not verified: whether 2.1.308 raises a `PermissionRequest` in `default` mode for the smoke waiting
  Write (probe 1 measured `acceptEdits` + protected path only). The first real smoke run is the first
  proof; a false failure there blocks the pin with a `claude-smoke` health problem.
- Not verified: whether `Cd` (or any cwd change above the worktree) is reachable on 2.1.308; F1 holds
  either way because the guard infers the root from `cwd`.
