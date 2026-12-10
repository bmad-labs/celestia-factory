# Review 9.27 — Blind Hunter, round 1

Target: `c3955cc1...0caf001f` (23 files, +747 / −89; diff 49,682 B).
Lens: find what is missing or wrong. No product edit. No VM. Tests only in
`$TMPDIR/celestia-review-blind-9-27/`.

Finding floor: `min(floor(sqrt(49.7) + 1), 10) = 8`. Found **13**.

Verdict: **FAIL**.

## Severity counts

| High | Medium | Low |
| --- | --- | --- |
| 1 | 7 | 5 |

## Findings

### BH-1 — High — a write in the worktree is denied when the session cwd is a subdirectory

`runtime/celestia/modules/guarding/write_guard.py:66`

```python
            if not inside_worktree(request.worktree, Path(path)):
```

`request.worktree` is `Path(cwd)` (`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:55`),
not the worktree root. `CheckToolUseRequest._worktree_root()` (`:115-131`) exists because the hook's `cwd` may be a
subdirectory. When `cwd` is `…/work/review-lead/src` and the write is `…/work/review-lead/docs/README.md`, the guard
answers `CF210` even though AD-23 allows that path. This is a pre-existing `PreToolUse` defect, but the extraction
puts it in the new shared guard and `AnswerPermissionRequestUseCase` inherits it; no test covers `cwd ≠ worktree root`.
The new Story claims AC1 for every allowed write, so this is a blocking gap.

**Fix:** resolve the worktree root once (`request._worktree_root()`, made public as `worktree_root`) and pass it to
`inside_worktree` and `may_write`; keep `request.worktree` for `is_own_scratchpad`, which must see the cwd slug. Add
a regression test with a subdirectory cwd.

Reproduced in the exported copy:

```text
worktree /Users/u/.celestia/acme-shop/work/review-lead/src
root     /Users/u/.celestia/acme-shop/work/review-lead
verdict  GuardRefusal(code=CF210, target='…/work/review-lead/docs/README.md')
```

### BH-2 — Medium — an empty or whitespace path is allowed, not refused

`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:70`

```python
        found = [self.tool_input[name] for name in PATH_FIELDS if isinstance(self.tool_input.get(name), str)]
```

`""` and `"   "` pass `isinstance(..., str)` and become a path. `WriteGuard.verdict` then treats them as the worktree
root (`Path("") == Path(".")`), so `may_write` allows a malformed write instead of failing closed. The new use case
claims “a write tool that names no path is a refusal, not a pass”; an empty path names no valid path.

Reproduced:

```text
{'file_path': ''}     paths ['']      verdict None
{'file_path': '   '}  paths ['   ']   verdict None
```

**Fix:** require a non-empty, non-whitespace value (`if isinstance(value, str) and value.strip()`) in `paths()`, or
reject the empty path in `verdict` before `inside_worktree`. Add both cases to the use-case test.

### BH-3 — Medium — the non-write deny is outside the design’s `permissionDecision` schema

`runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:27-29`

```python
                return HookDecisionResponse.permission_deny(
                    NOT_ALLOWED_MESSAGE.format(tool=request.tool_name)
                )
```

`NOT_ALLOWED_MESSAGE` (`:13-15`) starts with the tool name, not `CF2NN`. The design schema requires
`"pattern": "^CF2[0-9]{2} "` on a deny `message`
(`.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hook-io.schema.json:469-470`).
`jsonschema` rejects the answer:

```text
INVALID ['hookSpecificOutput', 'decision'] {'behavior': 'deny', 'message': 'WebFetch is not allowed'} is not valid under any of the given schemas
```

The probe only accepted a `CF202 …` deny (`probe-report-2026-12-08-epic-9-followup.md` §Probe 1). The code-less
message is unproven on 2.1.308 and violates the Factory’s own contract. The report records this (`report-9-27.md:121-123`),
but the code and test still ship it.

**Fix:** give the non-write deny a `CF2NN` code. The design has no code for “tool not allowed”; choose one with
`bmad-correct-course` (do not invent a code silently), then assert the message against the schema. If the leader keeps
the code-less message, correct `hook-io.schema.json` first and record the probe.

### BH-4 — Medium — the test locks the schema-invalid message and no test validates either PermissionRequest answer

`runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py:106-111`

```python
    message = "WebFetch is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"
    assert decision.stdout == {
```

The test pins the exact code-less string, so a later schema check cannot be added without changing the test. Neither
`permission_allow()` nor `permission_deny()` (`runtime/celestia/modules/guarding/models/responses/hook_decision_response.py:34-58`)
is validated against `hook-io.schema.json`; both are only compared to hand-written dicts. A typo in a key would pass.

**Fix:** add one schema test that loads `hookSpecificOutput` from `hook-io.schema.json` and validates
`permission_allow()` and every `permission_deny()` branch. Change the non-write test to a code-bearing message.

### BH-5 — Medium — `HOOK_PINS` proves the command but not the timeout that keeps the hook alive

`runtime/celestia/shared/domain/rules/render_settings.py:104-109`

```python
        if not _runs_command(hooks, event, command)
```

`_runs_command` (`:131-140`) checks only that the command text contains `celestia-hook permission-request`. A Role
settings file with `"timeout": 0` (or a missing timeout) still passes `broken_pins` and launches; the hook never
answers, so the pane prompt returns. The exact-dict test (`test_render_settings.py:424-434`) checks the shipped files,
but the launch gate itself does not. The new hook makes the timeout safety-critical.

**Fix:** include the expected timeout in `HOOK_PINS` (or in `_runs_command`), and add a test that a zero timeout is
reported as a broken pin.

### BH-6 — Medium — no test drives a PermissionRequest failure through `hook_app.main`

`runtime/celestia/apps/test_hook_app.py:682-704`

```python
    exit_code, stdout, calls = _main("permission-request", hook_input, home, with_runner=False)
```

This tests the allow route only. The fail-closed claim in the spec covers missing `FACTORY_HOME`, missing/invalid
`FACTORY_ROLE`, and unparsable stdin, but the only test is
`runtime/celestia/modules/guarding/test_guarding_module.py:61-77`, which calls `refused("permission-request")`
directly. It does not prove `hook_io.answer` reaches `refused` for a permission hook, nor that the answer is a legal
`PermissionRequest` deny.

**Fix:** add `hook_app.main(["permission-request"], …)` tests for: no `FACTORY_HOME`, no `FACTORY_ROLE`, and
`stdin="not json"`. Assert exit 0 and the exact `permission_deny(CF209)` body for each.

### BH-7 — Medium — `celestia smoke-test` omits the new hook, and its settings claim otherwise

`runtime/celestia/shared/api/impl/claude_smoke_probes.py:121`

```python
    """The scratch `--settings` file: every pin a Role file carries, plus the probes' two scripts."""
```

The `hooks` block (`:145-154`) has `SessionStart`, `CwdChanged`, `PreToolUse`, `StopFailure`, `FileChanged`, and
`PreCompact`; it has no `PermissionRequest`. `celestia smoke-test` therefore cannot detect a Claude Code upgrade that
breaks the new hook. The UAT (`TC-9.27-01`) is **NOT RUN** (`spec:146`), so the only live proof is the pre-build probe.
The smoke omission is deliberate for the `_waiting` check (a permission hook would deny the Write that must wait), but
the docstring is now false and the new pin has no smoke coverage.

**Fix:** add a separate smoke probe/settings for the permission hook, or record a deferred item and change the
docstring to name which pins the smoke file does not carry.

### BH-8 — Medium — the non-write branch denies `Task`/`Agent` subagent prompts; no probe covers it

`runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:26-28`

```python
            if not request.is_write:
                return HookDecisionResponse.permission_deny(
```

Every Role’s `permissions.allow` (`runtime/settings/dev.json:14-20`) lists `Bash`, `Edit`, `Write`, `Read`, `Grep`,
`Glob`; none lists `Task` or `Agent`. If Claude Code 2.1.308 raises a permission prompt for a subagent call, this
branch denies every subagent, including the BMAD skills. The probe tested `Write`/`Edit` only. This is an intent gap
the plan does not name (it names `WebFetch`, `WebSearch`, and MCP tools).

**Fix:** probe a `Task` call on 2.1.308. If it prompts, either add `Task` to the Role allow lists (a Proposal) or
allow it in the use case with a reason; otherwise document that subagents never prompt on 2.1.308.

### BH-9 — Low — the `Bash` deny names the tool, but the prompt is for a command

`runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:13-15`

```python
NOT_ALLOWED_MESSAGE = (
    "{tool} is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"
)
```

`Bash` **is** in every Role’s allow list (`runtime/settings/dev.json:15`). A `Bash` permission prompt means the
command falls outside the allow rules, not that the `Bash` tool is absent. The Agent reads a false reason and may ask
the owning Agent instead of changing the command.

**Fix:** distinguish tool and command, e.g. “This `Bash` command is outside this Role’s allowed commands; …”, or name
the refused command in the message.

### BH-10 — Low — no test for `MultiEdit`, `NotebookEdit`, or `Bash` in the new use case

`runtime/celestia/modules/guarding/usecases/test_answer_permission_request_usecase.py:95-112`

The only non-write test is `WebFetch`. The plan’s branch rule is “a write is chosen by tool name first” and names
`MultiEdit`/`NotebookEdit` as writes absent from `permissions.allow`; no test pins either. A later change to
`WRITE_TOOLS`, or a `Bash` tool-input shape, can alter the answer without a red test.

**Fix:** add a parametrized test over `Edit`, `Write`, `MultiEdit`, `NotebookEdit` (write branch) and `Bash`, `Read`,
`WebFetch` (non-write branch), asserting the branch and the message.

### BH-11 — Low — an unknown event exits 1 with no answer

`runtime/celestia/apps/hook_app.py:77-79`

```python
    if len(argv) != 1 or argv[0] not in EVENTS:
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE
```

A `PermissionRequest` hook invoked with a wrong event name writes no answer; Claude Code then falls back to the pane
prompt. `HOOK_PINS` catches a typo in the shipped command, so this is a residual risk for a hand-edited settings file or
a future event rename, not a current shipped path.

**Fix:** decide the fail-closed answer for a hook command the Factory does not know; at minimum add a test that the
`permission-request` command is the only accepted spelling and that `broken_pins` refuses any other.

### BH-12 — Low — the spec still says every deny is reported through `hook.alert`

`.ai-aftifacts/implementation-artifacts/spec-9-27-no-agent-waits-on-a-permission-prompt.md:68-69`

```text
  (`hook-io.schema.json` `permissionDecision`). A deny is reported through `hook.alert` as `PreToolUse`
  reports one (`check_tool_use_usecase.py:100`, `_report`).
```

Leader decision Q1(a) is “a non-write deny writes no alert” (`plan-9-27.md:8-9`), and the code follows it. The spec’s
`## Verification` (`:145-153`) records the fail-closed and AC3 drift notes but not this one. A future reader sees a
contract the code deliberately does not keep.

**Fix:** add the Q1 drift note to the spec’s `## Verification` and carry the design correction (`hooks.md:34`,
“reports each deny” → “reports each path deny”) to the epic-close correct-course.

### BH-13 — Low — the new shared guard is not in the design package

`runtime/celestia/modules/guarding/write_guard.py:1`

The file sits at the module root. `designs/01-project-structure/README.md` shows only `usecases/`, `commands/`,
`events/`, `models/`, `{module}_controller.py`, and `{module}_module.py` under a module; `modules.md:372` lists
`AnswerPermissionRequestUseCase` but not `WriteGuard`. A design reader cannot find the one rule both hooks share.
The plan names the file (`plan-9-27.md:113`), and AGENTS §Policy forbids editing designs during build, so this is a
correct-course item, not a code move in this Story.

**Fix:** add `write_guard.py` and its rule to `01-project-structure/README.md`/`modules.md` at the epic close.

## Verification performed

- Exported `0caf001f` to `$TMPDIR/celestia-review-blind-9-27/repo` with `git archive`.
- `pytest -q runtime/celestia/modules/guarding runtime/celestia/apps/test_hook_app.py runtime/celestia/shared/domain/rules/test_render_settings.py` → **269 passed**.
- `ruff check` → **All checks passed**; `ruff format --check` → **1185 files already formatted**.
- `jsonschema` validation of the non-write `permission_deny` body against `hook-io.schema.json` → **invalid** (BH-3).
- Reproduced the subdirectory-cwd deny (BH-1) and the empty/whitespace-path allow (BH-2) with the exported code.

## Not verified

- Full `pytest` (7178) and the installer suite: not re-run in this review; the report’s numbers are the author’s.
- UAT `TC-9.27-01`: NOT RUN, by the Story report and the UAT Runner’s ownership of `factory-lab`. No VM was started.
- Claude Code 2.1.308 with a code-less deny message, or with a `Task`/`Agent` prompt: not probed. The pre-build probe
  covers `allow` and a `CF202` deny only.

## Verdict

**FAIL.** BH-1 is a blocking AC1 defect: the new shared guard denies a write that AD-23 allows whenever the session’s
cwd is a subdirectory. BH-3/BH-4 leave one reachable deny outside the Factory’s own answer schema and lock it in a
test. BH-2 is a fail-open on a malformed write path. Fix BH-1, BH-2, BH-3, and BH-4 before the Story is called done;
BH-5 to BH-8 are follow-ups that should be tracked, not silently deferred.
