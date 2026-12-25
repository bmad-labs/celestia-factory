# Sprint change proposal: refuse a stop by name, and see every `gh api` write

Date: 2026-12-25. Status: approved by the User on 2026-12-25. The document edits are applied. Scope: minor.

## 1. Issue

An Agent wanted to stop one old search and ran `pkill -f "<pattern>" -u "$USER"`. macOS reads `-u` and the user name after the pattern as two more patterns. The user name is in the path of every Factory process, so the command stopped the runner, six sessions and programs of the User.

`gh api` sends a `POST` when it gets a field or a body and no method. The guard took such a call for a read.

## 2. Evidence

A replay of 8,521 different `Bash` commands of one product: the new rule refuses 16 of them. Each one runs `pkill` or `killall`. The `gh` answer changed for none.

## 3. Impact

PRD and epics: none.

| Artifact | Change |
| --- | --- |
| Spine AD-9 | two more User-only files: `kill_by_name.py`, `whole_disk_search.py` |
| `01-project-structure/error-codes.md` | one new row, `CF212` |
| `05-claude-code-integration/hooks.md` | the `PreToolUse` row names the new refusal |
| `01-project-structure/modules.md` | the `CheckToolUseUseCase` row names the new rule |
| `01-project-structure/shared-domain.md` | one new row, `kill_by_name`; the `gh_write_command` row names the default method |

## 4. Limits

The rule is a tripwire. It does not see a stop by name behind `xargs`, in a script file or in a variable, and not `kill $(pgrep …)`. The refusal text tells the Agent not to do that. The post-MVP sandbox is the full cover.

An Agent that stops its own test program by name must now use `TaskStop`, or `pgrep` and then `kill <pid>`.

## 5. Handoff

Developer. Done when all tests pass and the design checks report no new problem.
