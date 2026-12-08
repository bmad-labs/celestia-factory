# Review 9.27, edge-case hunter, round 1

Scope: `c3955cc1...0caf001f` (`git diff 0caf001f`), product files only. Lens: forgotten corner
cases. Skill: `bmad-code-review`, `review-prompts/edge-case-hunter.md`.

Read at `0caf001f` in an exported copy at `$TMPDIR/celestia-review-edge-9-27/`. No VM, no UAT, no
planning artifact touched, nothing left running. The module, app and settings tests of the Story run
green in the copy: `269 passed in 1.21s`.

Context read: `epics.md:2833-2849`, `spec-9-27-…md`, `plan-9-27.md` (top block), `report-9-27.md`,
`probe-report-2026-12-08-epic-9-followup.md` §Probe 1, `designs/05-claude-code-integration/hooks.md:34`,
`hook-io.schema.json`, `hook-io.examples.json`, AD-23, AD-26.

Verdict: **FAIL**. Two medium findings. One is a design-contract break in the branch that AC1
governs. Both need a leader decision or a code change before merge.

| Severity | Count |
| --- | --- |
| high | 0 |
| medium | 2 |
| low | 6 |

## Findings

### E1 (medium) — non-write deny breaks the design's deny pattern

`runtime/celestia/modules/guarding/usecases/answer_permission_request_usecase.py:13-15`, used at
`:26-29`:

```python
NOT_ALLOWED_MESSAGE = (
    "{tool} is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"
)
```

Input: `{"tool_name": "WebFetch", "tool_input": {"url": "https://example.com"}}` (any non-write
tool). Answer:

```
{"hookSpecificOutput": {"hookEventName": "PermissionRequest",
 "decision": {"behavior": "deny",
  "message": "WebFetch is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"}}}
```

`hook-io.schema.json:469-472` requires `"pattern": "^CF2[0-9]{2} "` on a deny `message`, and
`hooks.md:34` says the answer is `{"behavior":"deny","message":"CF2NN …"}`. A `jsonschema` check of
the emitted answer against `#/$defs/permissionDecision` fails with `'allow' was expected` (both
`oneOf` branches reject it). This is the one branch of the Story that emits an answer outside the
contract. `report-9-27.md:119-123` records it as a deviation for the leader, but no code or schema
change closes it.

Fix: lead the message with a `CF2NN` code. Either name an existing code the leader accepts
(`CF209` is the only message-only code in range), or run `bmad-correct-course` to relax the pattern
in `hook-io.schema.json` and `hooks.md:34`. Do not ship a deny that the design's own schema rejects.

### E2 (medium) — the non-write reason is false for the tools the Role may use

`answer_permission_request_usecase.py:26-29` denies every non-write prompt with "`<tool>` is not in
this Role's allowed tools". But `runtime/settings/dev.json:14-20` (and the other six files) holds
`Bash`, `Read`, `Grep` and `Glob` in `permissions.allow`:

```json
"allow": [ "Bash", "Edit", "Write", "Read", "Grep", "Glob" ]
```

Input: `{"tool_name": "Read", "tool_input": {"file_path": "/etc/hosts"}}`. Answer: `deny`, message
`"Read is not in this Role's allowed tools; use a celestia command or ask the owning Agent"`.
Verified for `Read`, `Glob`, `Grep`, `Bash`, `AskUserQuestion`.

Consequence: a `Read` or `Bash` prompt (Claude Code prompts for a read outside the project, or a
`Bash` command outside the allow patterns) tells the Agent to use a `celestia` command for a read
and tells it a tool it may run is forbidden. The Agent cannot recover from the reason, and the deny
ledger has no entry (the accepted Q1 choice) to show what happened. AC1 says "deny with a reason";
this reason is wrong.

Fix: choose the message by tool class. Keep the current sentence for a tool outside `allow`
(`WebFetch`, an MCP tool). For `Read`/`Grep`/`Glob`/`Bash` say the truth, for example
"`<tool>` needs a permission the Factory does not answer in the pane; run it inside the worktree or
through a `celestia` command". Merge with E1's code prefix when you do it.

### E3 (low) — a blank `file_path` answers `allow`, not the documented refusal

`runtime/celestia/modules/guarding/models/requests/check_tool_use_request.py:68-75`:

```python
found = [self.tool_input[name] for name in PATH_FIELDS if isinstance(self.tool_input.get(name), str)]
```

The docstring at `:69` promises "a write tool that names none is a refusal, not a pass". Input
`{"tool_name": "Write", "tool_input": {"file_path": ""}}` (also `"   "`) answers
`{"behavior": "allow"}`. An empty string is a `str`, `Path("")` is `.`, and `.` matches no glob, so
`may_write` passes. Verified.

Consequence: a malformed write is answered `allow` instead of `deny`. The tool then fails in Claude
Code, so no guard file is written; the fail-closed promise of the guard is still broken and the
answer hides the malformed input.

Fix: treat a blank path as absent in `paths()` (`isinstance(v, str) and v.strip()`), so the raise
reaches the `CF209` branch.

### E4 (low) — a `~` path is judged as a literal segment below the worktree

`runtime/celestia/modules/guarding/write_guard.py:62-68` calls `inside_worktree(request.worktree,
Path(path))`, and `protected_path.py:281-290` joins the text as given. Input
`{"tool_name": "Write", "tool_input": {"file_path": "~/.claude/settings.json"}}` answers `allow` for
every Role, including a Dev (relative path `~/.claude/settings.json` matches neither `GUARD_FILES`
nor `.claude/**`). Verified.

Consequence: if Claude Code expands `~` before the write (unverified on 2.1.308; Node's
`path.resolve` does not), the call writes the user's own `.claude/settings.json` and the guard
allowed it. If it does not expand, the write lands at `<worktree>/~/…` and is harmless.

Fix: refuse a path whose first segment is `~` in `_below` or in `paths()`. A cheap refusal beats a
guess about the tool's path handling.

### E5 (low) — the hook uses `cwd` as the worktree root, not the worktree

`write_guard.py:61-66` and `guarding_module.py:52-58` use `request.worktree`, which
`check_tool_use_request.py:55` sets to `Path(cwd)`. `worktree_branch.read` walks up to the nearest
`.git` ("the hook is given the session's cwd, which may be a subdirectory"), and
`CheckToolUseRequest._worktree_root` exists for the same reason, but the write guard does not.

Input: `cwd = <od-worktree>/docs`, `{"tool_name": "Edit", "tool_input": {"file_path":
"<od-worktree>/.claude/skills/factory-dev/SKILL.md"}}`, role Operations Director. Answer:
`deny`, `CF210 … is outside your worktree`. Verified.

Consequence: an Operations Director whose session cwd is a subdirectory is denied the exact AC2
write. Reachability caveat: `PreToolUse` shares this rule, so it denies the call before a prompt
exists, and the Story's new hook does not make that worse. It does mean the AC2 proof depends on
`cwd == worktree root`, and a fix belongs in the shared guard, which now has two callers.

Fix: pass `request._worktree_root()` (or a shared helper) as the worktree to `inside_worktree` and
`may_write`, so both hook events use the layout the branch reader already uses.

### E6 (low) — the settings pin accepts a second `PermissionRequest` hook

`runtime/celestia/shared/domain/rules/render_settings.py:104-109` and `:131-140`:

```python
if any(isinstance(hook, dict) and command in str(hook.get("command", "")) for hook in entry["hooks"]):
    return True
```

Input: a rendered settings file whose `hooks.PermissionRequest` holds the pinned Factory entry plus
a second entry (`/tmp/probe-perm.sh`, the allow-all script of the spec's own pre-build probe). A
`broken_pins` run returns `[]`. Verified.

Consequence: a duplicate or leftover hook passes launch validation. Claude Code runs every matching
hook; the decision on a conflict (one `allow`, one `deny`) is not defined by the design, and the
stale hook can answer `allow` for a path the guard denies — the J6 failure returns silently.

Fix: require exactly one entry for `PermissionRequest` and no other command in it (`len(entries) == 1`
and one hook whose command names the pin), or name the count in the pin message.

### E7 (low) — the 5 s hook budget and the deny path's runner call

`runtime/settings/dev.json:76-87` (all seven files) sets `"timeout": 5`. The deny path calls the
runner before it answers: `write_guard.py:82-84` → `RunnerRpcApi.call`, built at
`runtime/celestia/apps/hook_app.py:122` as `answer_timeout=HOOK_ANSWER_TIMEOUT` (2 s,
`timings.py:76`), with `RUNNER_CONNECT_TIMEOUT` 1 s (`timings.py:73`).

Input: any allowed write that the matrix refuses (AC3's `.claude/settings.json`) while the runner is
up but busy. Worst case 3 s in the RPC, plus Python 3.14 start and the settings read, against a 5 s
hook budget.

Consequence: on an overloaded host the hook passes 5 s, Claude Code gets no answer and falls back to
the pane prompt — the failure the Story removes, now only on the deny path.

Fix: give the permission hook a shorter `answer_timeout` (1 s) or spool the alert without calling the
runner on this event, then let the runner replay it.

### E8 (low) — a detached `setup/` worktree loses the Setup row

`runtime/celestia/shared/domain/rules/protected_path.py:254-259` keeps the Role's own row when the
branch is unknown, and `SETUP_WRITABLE` is added only when `branch.startswith("setup/")`
(`:257-258`). Input: a Dev Agent in a `setup/…` worktree on a detached HEAD (`branch == ""`), a
`Write` of `.github/workflows/ci.yml`. Answer: `deny`, `CF202`. Verified.

Consequence: a legitimate Setup write is refused. The plan's `plan-9-27.md:102-107` relies on the
same detached-HEAD path for the OD (where the Role row is the right one); for a Dev setup worktree
the Setup row is the one lost. This is pre-existing and fail-closed, and `PreToolUse` refuses first,
so no prompt is involved; it is listed because the Story's AC2 proof now depends on detached-HEAD
behavior.

Fix: none required here. Record it for the Story that needs the Setup row, or read the setup marker
from the worktree folder name instead of the branch.

## Checked, no finding

| Corner case | Result |
| --- | --- |
| `Write` `file_path`, `Edit` `file_path`, `MultiEdit` `file_path` + `edits[]`, `NotebookEdit` `notebook_path` | correct tool input path is judged; `allow`/`CF202` as the matrix says |
| `MultiEdit` with `edits[]` and no path; `NotebookEdit` with no path; `Write` with `tool_input {}` | `CF209` deny, exit 0 |
| A `Bash` command | denied with the tool named (the plan's decision, `plan-9-27.md:14-17`); E2 covers the wording |
| Path outside the worktree; path in another Role's worktree; `..` escape | `CF210` with the path |
| Symlink out of the worktree | `CF210` (`_relative` resolves, `protected_path.py:262-270`) |
| Symlink to `.claude/settings.json` under an innocent name | `CF202` |
| Relative path; absolute path; scratchpad write | judged as `protected_path` judges them today |
| `.CLAUDE/SETTINGS.JSON` (case) | `CF202` (case-folded) |
| Empty stdin, `not json`, `[1,2]` | `CF209` deny, exit 0 |
| `hook_event_name: "PreToolUse"` on the `permission-request` route | route wins; `PermissionRequest` answer |
| Missing `FACTORY_HOME`, bad `FACTORY_ROLE` | `CF209` deny, exit 0; no record read, so a missing registry changes no answer |
| Two hooks for the same event | E6 |
| `Read`/`Glob`/`Grep`/`AskUserQuestion` prompt | denied, never left to the pane; E1/E2 on the answer text |
| A deny for a path another Role may write | `CF202`/`CF210` names the path and the code |
| Deletion check | `_check_write`, `_report`, `_spool_alert`, `ALERT_METHOD`, `logger` moved whole to `write_guard.py`; no orphan import or dead symbol; the `PreToolUse` answers are unchanged (269 tests green) |

## AC trace (edge lens)

| AC | Trace | Result |
| --- | --- | --- |
| 1 | every branch returns `hookSpecificOutput.decision`; no empty answer on empty stdin, a raise, a missing home or a bad Role | behaviour PASS; E1 breaks the design schema on one branch, E2 gives a false reason |
| 2 | OD edit of `.claude/skills/factory-dev/SKILL.md` allowed from the worktree root (verified); detached HEAD keeps the Role row | PASS from the documented cwd; E5 is the subdirectory caveat |
| 3 | Dev edit of `.claude/settings.json` denied `CF202` with the path and one alert | PASS; E7 is the timeout caveat |
