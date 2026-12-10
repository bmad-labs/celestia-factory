# Story 9.27 round 2: leader triage (round 3 fix — final)

Base: `eca5bebb` (branch `4bfba790` adds docs and the UAT case only). Reports: `review-9-27-blind-r2.md`,
`review-9-27-edge-r2.md`, `review-9-27-gap-r2.md`, `report-9-27-verify.md` (`## Round 2`).

Root cause of three findings: the worktree root is **guessed** from `cwd` and the agent id, and the guess fails
open at or above `work/`. Stop guessing. The launch already knows the worktree.

| # | Source | Finding | Required fix |
| --- | --- | --- | --- |
| Y1 | edge M F1, blind M BH2-1, edge F2, gap M2 | `check_tool_use_request._worktree_root` guesses: `cwd = work` makes an ancestor the root (`Write review-lead/.claude/settings.json` → allow); a symlinked Factory home falls back to `cwd` (false `CF210`); a relative path from a `cwd` outside the worktree is allowed. | Put the worktree root in the session environment at launch (`FACTORY_WORKTREE` in `session_environment.py`, threaded from the launch caller) and read it in the hook. Missing or unusable → refuse `CF210` (fail closed). Tests: every Role shape; cwd at `work/`, above it, outside; a subdirectory with `../`; a symlinked home; a cross-story write; the variable missing. |
| Y2 | edge F3 | The scratchpad check takes its slug from `cwd`, so a `cd` gives a false `CF210`. | Use the launch worktree (Y1's value) for the scratchpad compare. Test: a `cd` then a scratchpad write is allowed. |
| Y3 | blind BH2-3, edge F5 | `CF201 … does not grant` is false for `Read`/`Grep`; `AskUserQuestion` on this event answers `CF201`, not `CF208`. | Wording: "CF201 `<tool>` prompted for a permission this Role does not hold (AD-23); use a `celestia` command or ask the owning Agent". `AskUserQuestion` answers `CF208` (its documented code). Tests for both. |
| Y4 | blind BH2-4, edge F4 | `HOOK_PINS` accepts a duplicate `PermissionRequest` entry with timeout 1; the smoke settings line is untested. | Pin exactly one entry per event and its timeout; pin the smoke settings line. |
| Y5 | gap M1, blind BH2-5 | The smoke probe registration is untested, and the waiting check uses `defaultMode: default`, unprobed. | Pin the probe registration with a test; run the check under `acceptEdits` (the real settings). |
| Y6 | gap M2 | The `cwd-outside` row used an absolute path only. | Add the relative-path-from-outside case (Y1's tests). |

## After the fixes

Four gates with counts, verifier re-runs gates and mutants, then **one** final review round (Blind + Gap) on
`eca5bebb...<new head>`. A new high stops the Story and comes to the User.
