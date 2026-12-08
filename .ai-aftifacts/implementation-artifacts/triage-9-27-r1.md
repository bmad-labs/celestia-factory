# Story 9.27 round 1: leader triage

Base: `0caf001f`. Reports: `report-9-27-verify.md`, `review-9-27-blind-r1.md`, `review-9-27-edge-r1.md`,
`review-9-27-gap-r1.md`.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| T1 | blind H BH-1 | `guarding/write_guard.py:66` judges the path against the session `cwd`; when `cwd` is not the worktree root (a subdirectory, a `cd` in a Bash-free session, the OD's detached worktree) an AD-23-allowed write is denied `CF210`. | Judge against the **worktree root** the runner gave the session, whatever `cwd` says: resolve a relative path from `cwd`, an absolute path as itself, then test containment in the worktree root. Tests: cwd = worktree root; cwd = a subdirectory of the worktree with a relative `../` path back inside; cwd outside the worktree; an absolute path inside; an absolute path outside. |
| T2 | blind M BH-2 | `check_tool_use_request.py:70` an empty or whitespace `file_path` fails open (no path to judge → allowed). | Fail closed: a write tool with no usable path is denied `CF209` (`GUARD_UNPARSEABLE`), with a test. |
| T3 | blind M BH-3, edge M1, gap M1, verifier | The non-write deny has no `CF2NN ` prefix; `hook-io.schema.json:471` forbids it. | Prefix `CF201` and use truthful generic wording that names the tool and does not claim the tool is outside `allow` (edge M2): "CF201 `<tool>` needs a permission this Role does not grant; use a `celestia` command or ask the owning Agent". |
| T4 | blind M BH-4, gap M1 | A test pins the invalid string and no test loads the schema. | Add one test that loads `designs/05-claude-code-integration/hook-io.schema.json` and validates each of the four answers (`allow`, protected deny, non-write deny, fail-closed deny) against `permissionDecision`; keep the exact-text assertions. |
| T5 | gap M2 | The deny reason text is unpinned (mutant drops `refused.code.message`, 304 pass). | Assert the full `CF202 <path>: <message>` and the `CF201 … <tool>` text. |
| T6 | blind M BH-5 | `render_settings.py:104` `HOOK_PINS` checks the command, not the timeout. | Pin the `PermissionRequest` timeout (5 s) in `HOOK_PINS` and its test. |
| T7 | blind M BH-6 | No fail-closed test through `apps/hook_app.py` `main` for `permission-request`. | Add one: an unparsable stdin for that event prints a legal deny (CF209) and exits with the hook's normal code, not `{"continue": false}`. |
| T8 | blind M BH-7 | `modules/…/claude_smoke_probes.py:145` omits `PermissionRequest`; a Claude Code upgrade that stops firing it is invisible. | Add the `PermissionRequest` probe in the smoke set, in the shape the file already uses. |
| T9 | blind M BH-8 | A `Task`/`Agent` prompt is unprobed. | One test: a non-write `Task` is denied `CF201` naming `Task`. |

## Not fixed, with the reason

- **verifier:** `hooks.md:34` still carries `[ASSUMPTION]` on this branch — the C3 correction is already merged on
  `feat/epic-9-reliability` (commit `df27b3a7`); the branch predates it and the merge brings it.
- **edge lows:** `~` judged literal, duplicate `PermissionRequest` hook in one settings file, 5 s hook budget vs a
  3 s deny-path RPC, detached `setup/` worktree Setup row: each is either a settings fact the Factory controls or a
  design-time ceiling; recorded, not changed here. The duplicate-hook case is closed by T6's pin.
- **gap low:** no import test that the hook reads no record; the runner-call half is covered, and the guarding
  module's dependency test already restricts imports.

## After the fixes

Four gates with counts, then the same verifier re-runs the gates and the mutants, and three fresh reviewers read
`0caf001f...<new head>`.
