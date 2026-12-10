# Blind review, Story 9.27, round 2

Base `0caf001f`, head `eca5bebb` (code commit `eaf52f60`), branch
`story/9-27-no-agent-waits-on-a-permission-prompt`. Read at `eca5bebb` in my own detached worktree.
No product edit, no `tests/uat/`, no VM, no planning edit.

Scope: triage `triage-9-27-r1.md` T1–T9, ACs `epics.md:2833-2849`, `spec-9-27-…md`, `report-9-27.md`
`## Round 2`, `designs/05-claude-code-integration/hook-io.schema.json`.

Counts: **0 high, 1 medium, 4 low. Verdict FAIL** (the medium leaves triage row T1 unfixed on one axis).

| # | Severity | Where | One line |
| --- | --- | --- | --- |
| BH2-1 | medium | `check_tool_use_request.py:133` | The worktree root is a textual prefix guess, so a symlinked Factory home still denies a lawful `../` write (T1 unchanged there). |
| BH2-2 | low | `check_tool_use_request.py:139-140` | The same guess, one level too high, turns off every Protected and guard-file glob. |
| BH2-3 | low | `answer_permission_request_usecase.py:13-16` | `CF201` says the Role grants no permission, which is false for `Read`, `Grep`, `Bash`; the docstring still states the retracted rule. |
| BH2-4 | low | `render_settings.py:138-144` | One correct entry satisfies the pin, so a duplicate `PermissionRequest` entry passes; the triage's "closed by T6" is false. |
| BH2-5 | low | `claude_smoke_test_api.py:278-286` | The waiting check now depends on `PermissionRequest` under `defaultMode: "default"`, which no probe measured. |

## BH2-1 (medium): the root is still a guess, and a symlinked home fails it

`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:133`

```python
            relative = self.worktree.relative_to(work)
```

and `:140`:

```python
        return work.joinpath(*parts[:depth])
```

**Wrong behaviour.** `work` and `self.worktree` are compared as written. They differ in form whenever the
Factory home is reached through a symlink: `$TMPDIR` is `/var/folders/…`, and Claude Code reports `cwd`
resolved as `/private/var/folders/…` (measured on the probe: `"cwd":"/private/tmp/probe-27/repo"`). Then
`relative_to` raises, the `except ValueError` at `:134-135` returns `self.worktree` — the **cwd** — and the
session is judged against `cwd` again. That is exactly the round-1 defect T1 was opened for.

**Input, run in my copy** (`_probe/probe_r2.py` section J):

```
FACTORY_HOME as configured: /var/folders/…/T/bh-alias-real
cwd as Claude Code reports:  /private/var/folders/…/T/bh-alias-real/work/review-lead/src
Edit ../docs/README.md  ->  root = …/work/review-lead/src
                            deny: CF210 ../docs/README.md: This path is outside your worktree; …
```

A lawful write inside the worktree is refused. The same fallback fires for any home below `/tmp` or `/var`
(a UAT scratch home, a probe home, a home on a symlinked volume), and for `FACTORY_HOME` given with a
different spelling than the session's `cwd`.

**Fix.** Resolve both sides before the split:

```python
        work = (self.project_root / "work").resolve()
        try:
            relative = self.worktree.resolve().relative_to(work)
```

Simulated on the same input (section L): root `…/work/review-lead`, path inside → `True`. Add one test with
a symlinked home (`home_alias -> home`, `cwd` from the real path) to `test_answer_permission_request_usecase.py`
beside the five rows at `:241-274`.

## BH2-2 (low): the same guess, one level high, allows a guard-file write

`check_tool_use_request.py:139-140`

```python
        depth = 2 if lab_of(self.agent_id) is not None else 1
        return work.joinpath(*parts[:depth])
```

**Wrong behaviour.** The depth slice is correct only for a cwd at or below the worktree root. When `cwd` is
one level high, the root is one level high, every Protected glob is compared against a path that carries an
extra folder, and the guard files stop matching.

**Input** (section K): agent `lab-1-dev`, cwd `work/lab-1`, `Write story-4-3/.claude/settings.json` → root
`work/lab-1`, answer **allow**. `GUARD_FILES` is `.claude/settings*.json` (`protected_path.py:46`), so the
nested path is not matched.

Not a regression: before this round the root *was* `cwd`, so the answer was the same. It stays because the
new helper hides the shape. Reachability needs a session whose cwd is the Lab folder; the documented launch
never does that.

**Fix.** Name the root instead of counting parts: reuse `session_worktree(work, agent_id, role)` for the
non-Lab Roles and the `work/<lab>/story-<id>` shape (`story_worktree.py:17`) for a Dev, and refuse a cwd that
does not match either (fail closed). Add one test with a cwd above the worktree.

## BH2-3 (low): the `CF201` sentence is false for three of the four tools

`runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:13-16`

```python
NOT_ALLOWED_MESSAGE = (
    "CF201 {tool} needs a permission this Role does not grant; "
    "use a `celestia` command or ask the owning Agent"
)
```

and `:3-4`:

```python
is outside the Role's `allow` list, so it is denied with the tool's name. No branch leaves the prompt to
```

**Wrong behaviour.** Every shipped settings file grants `Bash`, `Edit`, `Write`, `Read`, `Grep`, `Glob`
(`runtime/settings/review-lead.json` `permissions.allow`). When the hook answers this text for `Read`,
`Grep` or `Bash`, it names a Role refusal that does not exist, and "use a `celestia` command" cannot satisfy
a file read. The module docstring still asserts the rule T3 retracted ("a prompt means the tool is outside
the allow list"), which is the same false claim.

**Input** (section C), all four give the same sentence:

```
Read     -> CF201 Read needs a permission this Role does not grant; use a `celestia` command or ask the owning Agent
Grep     -> CF201 Grep needs a permission this Role does not grant; …
Bash     -> CF201 Bash needs a permission this Role does not grant; …
Task     -> CF201 Task needs a permission this Role does not grant; …      (true: Task is in no allow list)
```

Today the `Read`/`Grep`/`Bash` rows do not arise with these templates (bare `Read`, `Grep`, `Bash` rules
suppress the prompt), so the branch is dead for them; it becomes live — and wrong — as soon as a Role
template narrows its allow list. `Task` is truthful.

**Fix.** Word the refusal at the call, not at the Role, e.g.
`CF201 this Role is not allowed to make this {tool} call; use a \`celestia\` command or ask the owning Agent`,
and delete the `:3-4` sentence that says the prompt proves the tool is outside `allow`.

## BH2-4 (low): a duplicate `PermissionRequest` entry passes the pin

`runtime/celestia/shared/domain/rules/render_settings.py:138-144`

```python
        if any(
            isinstance(hook, dict)
            and command in str(hook.get("command", ""))
            and hook.get("timeout") == timeout
            for hook in entry["hooks"]
        ):
```

**Wrong behaviour.** `_runs_command` returns `True` on the first matching hook in the first matching entry.
A second `PermissionRequest` entry with a wrong or absent timeout is not reported. `triage-9-27-r1.md:24`
states "The duplicate-hook case is closed by T6's pin"; it is not.

**Input** (section E), the rendered `review-lead` settings plus
`{"hooks":[{"type":"command","command":"celestia-hook permission-request","timeout":1}]}` appended:

```
duplicate PermissionRequest, wrong timeout -> []
```

The single-entry mutants are caught (`timeout 6` and no timeout both report the pin), so the round-2 pin
works; only the count is unchecked.

**Fix.** Reject a second entry for a pinned event, or require every entry that names the command to carry the
timeout. Assert it in `test_render_settings.py`.

## BH2-5 (low): the waiting check rests on an unprobed permission mode

`runtime/celestia/shared/api/impl/claude_smoke_test_api.py:278-286`

```python
        inputs = _inputs(folders.hooks / "permission-request.jsonl")
        …
        if not inputs:
            return SmokeResult(
                AGENT_STATUSES, False, "no PermissionRequest input arrived for the waiting Write"
            )
```

**Wrong behaviour.** `waiting_settings` (`claude_smoke_probes.py:171-177`) sets
`"defaultMode": "default"`. The only measurement of `PermissionRequest` (`probe-report-2026-12-08-…` Probe
1) ran `"defaultMode": "acceptEdits"`. If 2.1.308 fires the hook only for the protected-path prompt of
`acceptEdits` and not for a `default`-mode Write, this check fails on every run and `celestia smoke-test`
reports a bad Claude version that is good. The check is also no longer diagnosed: a run that never reaches
`waiting` reports the same "no PermissionRequest input" text.

**Fix.** Measure the `default` mode once and record it in the spec's probes, or keep the hook input as
evidence and fail only when neither the input nor the prompt appears.

## What I ran, and what passed

`uv run --no-project --with jsonschema==4.26.0 --with pyyaml==6.0.2 python _probe/probe_r2.py`
in `$TMPDIR/celestia-review-blind-9-27-r2` (worktree at `eca5bebb`). Output saved to
`_probe/probe_r2.out`.

| Proof | Result |
| --- | --- |
| cwd = root, absolute path inside | allow |
| cwd = root, relative path inside | allow |
| cwd = subdirectory, `../` back inside | allow |
| cwd = root, `../` escape | deny CF210 |
| cwd = subdirectory, `../../` escape | deny CF210 |
| absolute path outside | deny CF210 |
| symlink inside the worktree, relative and absolute form | deny CF210 (resolved check holds) |
| path equal to the root | allow (a `Write` to a folder path; harmless) |
| trailing slash on the path, and on the cwd | allow |
| Lab worktree, cwd at root and in a subdirectory | allow |
| symlinked Factory home (`/var` vs `/private/var`) | **deny CF210 — BH2-1** |
| `ToolInput = {}`, `{"file_path": ""}`, `{"file_path": "   "}`, `{"file_path": "\t\n"}` | deny CF209, no alert |
| `CF201` present for `Read`, `Grep`, `Bash`, `Task`, `WebFetch` | yes, `^CF2[0-9]{2} ` holds for all |
| four answers vs `$defs/permissionDecision` | all validate |
| four answers as a full envelope vs the root schema (`event`, `input`, `exit_code 0`, `stdout`) | all validate |
| `HOOK_PINS` on the 7 rendered templates | `broken_pins == []` for each |
| mutant: `PermissionRequest` timeout 6, or absent | reported by `broken_pins` |
| mutant: duplicate entry with timeout 1 | **not reported — BH2-4** |
| `main(["permission-request"], "{")` | exit 0, legal CF209 deny, no `continue` |
| `main` with `{}`, with no `FACTORY_HOME`, with no `cwd` | exit 0, CF209 deny, no `continue` |
| smoke `PermissionRequest` entry vs the real one | same keys, timeout 5, no matcher, event in the command |
| `waiting_settings` keeps the `PermissionRequest` hook | yes, `defaultMode: "default"` |

Targeted gate in my copy: `pytest runtime/celestia/modules/guarding
runtime/celestia/shared/domain/rules/test_render_settings.py runtime/celestia/apps/test_hook_app.py
runtime/celestia/shared/api/impl/test_claude_smoke_test_api.py` → **302 passed**. I did not run the full
suite or the three other gates.

Triage rows T2, T4, T5, T7, T8, T9 verified fixed; T3 is fixed for the schema but wrong for three tools
(BH2-3); T6 is fixed for a single entry (BH2-4); T1 is fixed for a subdirectory cwd but not for a Factory
home whose path form differs from the reported cwd (BH2-1).

## Smell check on the reviewed diff

- **Duplicated Code** at `check_tool_use_request.py:124-140`: the worktree layout is derived a third time,
  beside `story_worktree.py:17` and `session_worktree.py:16`, by counting path parts. BH2-1 and BH2-2 are its
  two failure modes.
- **Long Method** none; **Primitive Obsession** none new; **Dead Code** none new.
- **Claim, falsified**: commit `eaf52f60` says "test containment in the worktree root"; it tests containment
  in a root guessed from `cwd`, which is the wrong answer for the input in BH2-1.
