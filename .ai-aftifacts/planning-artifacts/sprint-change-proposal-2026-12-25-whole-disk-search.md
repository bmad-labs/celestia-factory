# Sprint change proposal: refuse a search of the whole Mac

Date: 2026-12-25. Status: approved by the User on 2026-12-25. The document edits are applied. Scope: minor.

## 1. Issue

An Agent ran `find / -type d …` on 2026-12-25. The search opened the photo library and the folders of other apps, so macOS asked the User four times for access. The popup names `uv`, because `uv` starts the runner. No rule of the Factory refuses such a search.

Evidence: the macOS permission log names the `claude` process below `uv` at 11:02 and 11:03, one minute after the search started. All transcripts of that product hold 11,896 `Bash` commands. Two of them, with three `find /` in total, search the whole Mac.

## 2. Impact

| Artifact | Change |
| --- | --- |
| PRD, spine, epics | none |
| `designs/01-project-structure/error-codes.md` | one new row, `CF213` |
| `designs/05-claude-code-integration/hooks.md` | the `PreToolUse` row names the new refusal |
| `designs/01-project-structure/modules.md` | the `CheckToolUseUseCase` row names the new rule |
| `designs/01-project-structure/shared-domain.md` | one new row in the list of pure rules |

`CF212` stays free. An open Proposal of a product uses it for a stop by name (`pkill`).

## 3. Approach

Direct adjustment. The hook that already checks each tool call gets one more pure rule, `whole_disk_search`.

## 4. Edits

**`error-codes.md`**, after `CF211`:

| refused | CF213 | `WHOLE_DISK_SEARCH_DENIED` | This searches the whole Mac, the User's whole home folder, photos or other apps' data, and macOS then asks the User for access; name a smaller folder, such as your worktree | `PreToolUse` hook (AD-9) |
| --- | --- | --- | --- | --- |

**`hooks.md`**, `PreToolUse` row:

- Old: "any use of the login file `registry/login.json` (`CF211`, any Role), or any `AskUserQuestion` call (`CF208`): no User watches a pane; reports each deny"
- New: "any use of the login file `registry/login.json` (`CF211`, any Role), a recursive search of the whole Mac, the whole home folder, `~/Library`, photos or other apps' data (`whole_disk_search`, `CF213`, any Role; a scan that also reaches the holdouts answers `CF203` first), or any `AskUserQuestion` call (`CF208`): no User watches a pane; reports each deny but `CF208`, `CF209` and `CF213`"

**`modules.md`**, `CheckToolUseUseCase` row:

- Old: "and `gh` writes (`gh_write_command`); fails closed; reports each deny as an alert"
- New: "`gh` writes (`gh_write_command`) and searches of the whole Mac (`whole_disk_search`); fails closed; reports a deny as an alert, but not `CF208`, `CF209` and `CF213`"

**`shared-domain.md`**, after `gh_write_command`:

| `whole_disk_search` | `Bash` command text, the home folder and the start folder → bool (a recursive search of `/`, the home folder, `~/Library`, photos or other apps' data) | AD-9 |
| --- | --- | --- |

The shared command reader now also reads a command after `if`, `elif`, `while`, `until` and a closed group (`(…);`). So `CF204` refuses a `gh` write there too. No design text changes for this.

## 5. Limits

The rule is a tripwire. It does not see a search inside double quotes, a script file or a variable, or behind a program it does not know (`xargs`). The post-MVP sandbox is the full cover.

## 6. Handoff

Developer. Done when `test_error_codes.py` passes with the new row and the design checks report 0 problems.
