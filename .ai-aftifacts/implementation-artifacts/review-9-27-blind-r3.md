# Story 9.27 round 3: Blind Hunter review

Scope: `eca5bebb...7ccb7a81` (Story base `c3955cc1`). Read and tested in a detached worktree at
`7ccb7a81` under `$TMPDIR/celestia-review-blind-9-27-r3/`. No product code was edited.

Lens: is the worktree-root fix (triage rows Y1-Y6) complete and safe?

Method: read every changed runtime file and the design rows the fix touches, then drive the real
`CheckToolUseRequest`, `AnswerPermissionRequestUseCase`, `CheckToolUseUseCase`, `WriteGuard`,
`hook_app.main`, `session_environment`, `broken_pins` and the smoke probe builder from a probe script
outside the repo. Targeted suites re-run in the copy: guarding + hook app + session env + render
settings + smoke + launch handler (387 passed), sessions + control (564 passed); `ruff check` and
`ruff format --check` clean on the changed folders. No VM, no UAT.

## Verdict

**PASS — 0 high, 1 medium, 2 low.** Every behaviour the triage named holds. No Y-row is still open, and
no old finding is repeated: the two lows are new directions of the same guard, not the Y-row defects.

## The behaviours the triage named, proved independently

| # | Behaviour | Result | Evidence |
| --- | --- | --- | --- |
| 1 | `FACTORY_WORKTREE` set for every Role, both Lab kinds | PASS | `test_session_environment.py:90-112` pins nine ids (five shared, `dev`, `validator`, `lab-2-dev`, `lab-2-validator`); `session_environment.py:55` writes it unconditionally; only launch caller is `launch_session_handler.py:140-142` with `command.cwd`, which every launch path supplies (`start_factory_usecase.py:643-657`, `relaunch.py:27-38`, `dispatch_story_usecase.py:493-501`, `execute_request_usecase.py:1904-1912`) |
| 2 | Env reaching the hook process | PASS | `factory_exec.py:53` `execve(command[0], command, {**own, **environment})`; `hook_app.py:68` defaults `environment` to `os.environ`; end-to-end `hook_app.main` with and without the var answered `allow` and `CF210` |
| 3 | A session whose env lacks it is refused `CF210` (both events) | PASS | Probe: missing, empty and relative values all answer `CF210` on `PermissionRequest` and on `PreToolUse`; `write_guard.py:61-63` |
| 4 | Value is a symlink | PASS (same alias) / LOW F1 (mixed alias) | Env = symlink path, path = symlink path → allow. Env = symlink, path = real → `CF210`. See F1 |
| 5 | Value relative / empty / another Story's worktree | PASS | Relative and empty → `CF210`; Lab Dev with `lab-1/story-4-3` writing `…/story-4-4/src/a.py` → `CF210` |
| 6 | Hook `cwd` = `work/`, `/`, a subdirectory, outside | PASS | `work/` + `review-lead/.claude/settings.json` → `CF202`; `/` + `etc/passwd` → `CF210`; `<wt>/src` + `../docs/ok.md` → allow; `<wt>/src` + `../../escape.md` → `CF210`; `/tmp` + absolute path inside `<wt>` → allow; `/tmp` + `../../etc/passwd` → `CF210` |
| 7 | Scratchpad after a `cd` | PASS | Write to `scratch/<slug-of-launch-root>/<session>/scratchpad/note.md` with `cwd=<wt>/src` → allow; slug of `cwd` → `CF210`; another session's folder → `CF210`. `write_guard.py:70` passes `root` |
| 8 | `AskUserQuestion` answers `CF208` | PASS | Both events answer `CF208` with `PANE_QUESTION_DENIED`'s message; also with the env var missing. `answer_permission_request_usecase.py:28-31`, `check_tool_use_usecase.py:29-31` |
| 9 | Exactly one hook entry per event, its timeout | PASS | All seven `runtime/settings/*.json` hold one `PermissionRequest` entry, timeout 5; a duplicate is named by `broken_pins` (`render_settings.py:131-143`), and launch refuses `CF608` on it (`launch_session_handler.py:336-341`) |
| 10 | Smoke check registered and under `acceptEdits` | PASS | `claude_smoke_probes.py:169-180` builds the `PermissionRequest` probe line; `waiting_settings` keeps `acceptEdits`; `claude_smoke_test_api.py:270-273` launches with `acceptEdits`; two tests pin both |
| 11 | AC2 / AC3 paths | PASS | OD `Edit` of `<od-wt>/.claude/skills/factory-dev/SKILL.md` → allow; Dev `Edit` of `.claude/settings.json` → `CF202` on both events |

## Findings

### F1 — LOW: a path whose real location is inside the worktree is refused `CF210` when the path and the launch value use different symlink aliases

- `runtime/celestia/modules/guarding/write_guard.py:61`
  `root = request.worktree_root`
- `runtime/celestia/shared/domain/rules/protected_path.py:268-270`
  `written = _below(worktree, path)` / `resolved = _below(worktree.resolve(strict=False), (worktree / path).resolve(strict=False))` / `return resolved if written is not None and resolved is not None else None`

Wrong behaviour: `_relative` requires the path to be below the root **as written** and **once
resolved**. When `FACTORY_WORKTREE` is a symlinked form of the worktree and the tool names the real
path (or the reverse), the written compare fails although the resolved compare matches, so a write
inside the worktree answers `CF210`. Measured:

```
symlink-value/path-via-link: PermissionRequest=allow
symlink-value/path-via-real: PermissionRequest=deny CF210
real-value/path-via-link:    PermissionRequest=deny CF210
```

This is fail-closed and pre-existing in `_relative`; the round-3 value only makes the alias pair
possible through the launch. It cannot arise from a launch alone while the Agent writes relative paths
or paths in the same alias as its `cwd`, so it is low, not the old BH2-1 defect (that one denied every
write under a symlinked home).

Fix: resolve both sides once in `WriteGuard.verdict`, before the guard rules, and pass the resolved
pair to `inside_worktree` / `may_write` (`root = root.resolve()`, `located = located.resolve()`). A
symlink that leaves the worktree still resolves outside it, so the AD-9 escape rule stays. Keep
`_relative` unchanged for PR grading.

### F2 — LOW: a deny for a missing or non-absolute launch worktree writes no `guard.alert`

- `runtime/celestia/modules/guarding/write_guard.py:62-63`
  `if root is None or not root.is_absolute():` / `return GuardRefusal(ErrorCode.OUTSIDE_WORKTREE, str(request.worktree))`

Wrong behaviour: every other refuse branch calls `self.report(...)` before it returns
(`write_guard.py:73,84`). This branch does not, so the deny reaches the Agent and leaves no record,
against `hooks.md:34` "reports each deny" and the spec's "A deny is reported through `hook.alert` as
`PreToolUse` reports one". The state is reachable: a session launched before this change, or a hand
run with the Factory `--settings`, gets `CF210` on every write with nothing in `guard.alert`.

Fix: report before the return, with the first named path (`target = request.paths()[0]`, or
`str(request.worktree)` when there is none), as the other branches do.

### F3 — MEDIUM: the design package does not hold the variable the guard now trusts, and the deferred row this change closes is still open

- `runtime/celestia/shared/domain/rules/session_environment.py:55`
  `"FACTORY_WORKTREE": str(worktree),`
- `designs/01-project-structure/configuration.md:158`
  `` | `FACTORY_AGENT_ID`, `FACTORY_ROLE` | string | fixed id, Role | Display and logs only; nothing trusts them (AD-2) | ``
- `designs/05-claude-code-integration/hooks.md:33`
  `` | `PreToolUse` | one regex over … | `tool_name`, `tool_input.file_path`, `.path`, `.pattern`, `.command` | … ``
- `.ai-aftifacts/implementation-artifacts/deferred-work.md:146-148`
  `summary: A session whose `cwd` is a subdirectory is still refused `CF202` on paths it may write.` /
  `evidence: … closing it needs the launched worktree in the session's own data (a `cwd` on `registry/sessions.json` or a `FACTORY_WORKTREE` env var) … Blocker: a design change to … 05-claude-code-integration/README.md.`

Wrong behaviour: `write_guard.py:61` now decides the AD-23 root from `FACTORY_WORKTREE`, but the
design package has no such variable. `configuration.md:158` still says the launch identity variables
are "Display and logs only; nothing trusts them (AD-2)", and `hooks.md:33` names only input fields as
what `PreToolUse` reads. The deferred-work row that blocked exactly this change is still listed open
with its design blocker unresolved. AGENTS.md: "Code that disagrees with the design is a finding …
propose a design correction with `bmad-correct-course`."

The code answer is right (the triage ordered it, and the value cannot be changed by the Agent: the
hook process inherits the runner-written env). Only the record is wrong.

Fix: propose with `bmad-correct-course` — add `FACTORY_WORKTREE` to `configuration.md`'s environment
table (value `command.cwd`, used by the write guards, set at launch, refused `CF210` when missing), add
it to the `PreToolUse` and `PermissionRequest` "reads" columns in `hooks.md`, and mark the
deferred-work row closed by Story 9.27. No product code change.

## Smells checked on the diff

No new smell. `WriteGuard.verdict` keeps one rule for both events (no Duplicated Code); the launch root
is read once and passed (no Data Clumps added: the request already carries the session's values); the
removed `worktree_root` property leaves the private `_worktree_root()` used only by the holdout scan,
which is Dead-Code-free. Pre-existing, not this diff: `hooks.md` describes `PreToolUse` from input
fields only, and `configuration.md:158` calls the env identity untrusted while `FACTORY_ROLE` already
picks the AD-23 row — both covered by F3.
