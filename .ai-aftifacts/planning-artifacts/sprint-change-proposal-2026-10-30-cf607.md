# Sprint Change Proposal — Error code for a failed tool check

Date: 2026-10-30. Author: correct-course run for TanNT. Mode: batch. Status: **approved by the User, 2026-10-30; applied**.

## 1. Issue summary

Trigger: Story 1.1 (Repo scaffold and tool check), during planning of
`.ai-aftifacts/implementation-artifacts/spec-1-1-repo-scaffold-and-tool-check.md`. No code exists yet.
Type: gap in the design.

`celestia install-check` (`designs/03-ingress-api/user-control.md:15`) must exit non-zero when a tool is missing or too
old (Story 1.1 AC). Every CLI output must use one shape, `{status, code, message, data}`
(`designs/01-project-structure/error-codes.md`). `error-codes.md` has no code for a failed tool check.

User decision (2026-10-30): add a new code `CF607 TOOL_CHECK_FAILED`, status `refused` (exit 3).

## 2. Impact analysis

- **Epics:** Epic 1 only. Story 1.1 AC "exits non-zero" becomes "fails with `CF607` and exits 3". Story 1.2 runs the
  same tool check first, so it gets the same code with no text change. No other Epic is touched.
- **PRD:** no change. No FR names tool-check codes.
- **Architecture spine:** no change. The spine names no `CF` codes for the installer.
- **Design package:** `01-project-structure/error-codes.md` (new row); `03-ingress-api/user-control.md` (install-check
  row names the code). `_common.schema.json` `errorCode` is a pattern (`^CF[0-9]{3}$`), so it needs no change.
  `install-check` is not a runner socket method, so `_api.json` and the rendered `rpc/` files do not change.
  `tools/render_api.py` reads code names from `error-codes.md`; the new row keeps its table format.
- **UX:** none (no UI).
- **Code:** none yet. Story 1.1 builds `utils/error_codes.py` from the updated table.

## 3. Recommended approach

**Direct adjustment.** Scope: **minor**. Effort: minutes. Risk: low. No timeline impact.

## 4. Detailed change proposals

### 4.1 `designs/01-project-structure/error-codes.md`

Add after the `CF606` row:

```text
| refused | CF607 | `TOOL_CHECK_FAILED` | A required tool is missing or too old; install it with the printed `brew install` line and run the check again | `celestia install-check`, installer |
```

Rationale: one code for every tool-check failure. `refused`, because a missing tool is a precondition that says no.

### 4.2 `designs/03-ingress-api/user-control.md:15`

OLD:
> | — (install and upgrades) | `celestia install-check` | none: checks `uv`, `tmux`, `git`, `gh`, `claude` against the Stack minimums | AD-22 |

NEW:
> | — (install and upgrades) | `celestia install-check` | none: checks `uv`, `tmux`, `git`, `gh`, `claude` against the Stack minimums; a missing or too-old tool fails with `CF607` | AD-22 |

### 4.3 `epics.md` — Story 1.1, third AC

OLD:
> **Then** it names the tool, prints the `brew install` line for it, never installs anything, and exits non-zero

NEW:
> **Then** it names the tool, prints the `brew install` line for it, never installs anything, and fails with `CF607` (exit 3)

### 4.4 Architecture `.memlog.md`

Append: `(decision) CF607 TOOL_CHECK_FAILED (User 2026-10-30): refused, exit 3, for celestia install-check and the installer when a tool is missing or too old. error-codes.md, user-control.md, epics Story 1.1 updated via sprint-change-proposal-2026-10-30-cf607.md.`

## 5. Implementation handoff

- **Scope:** minor. This session (developer role) applies §4.1–4.4 after the User approves, then runs
  `python3 tools/render_api.py` and `V tools/check_api.py` from `designs/` to confirm nothing else changed.
- **Success:** `error-codes.md` lists `CF607`; the design checks pass; Story 1.1 builds against it.
- **Commit:** only after the User approves it in this session.
