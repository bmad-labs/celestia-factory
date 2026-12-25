---
title: 'Refuse a search of the whole Mac or the whole home folder'
type: 'feature'
created: '2026-12-25'
status: 'done'
route: 'oneshot'
review_loop_iteration: 0
context: []
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** An Agent ran `find / -type d …`. The search opened the folders of other apps and the photo library, so macOS asked the User for access in the name of `uv`, the program that starts the runner. Nothing in the Factory refuses such a search.

**Approach:** The `PreToolUse` hook refuses a recursive search that starts at the whole Mac, the whole home folder or the library folder that holds the data of other apps. The answer has its own code and tells the Agent to name a smaller folder. A search of a named folder stays free.

</frozen-after-approval>

## Implementation Notes

- Code `CF213`. `CF212` stays free: an open Proposal of a product uses it for `pkill`.
- No alert: `P_ALERT.rule` has no value for it, as for `CF208` and `CF209`.
- Evidence for the size of the rule: the transcripts of one product hold 11,896 `Bash` commands. Two of them search the whole Mac, with three `find /` in total. The rule refuses these two and no other.
- A scan with `Grep` or `Glob` that reaches the holdouts answers `CF203` first and alerts (AD-10). So `CF213` answers such a scan only for the Validator.
- `SEPARATORS` of `gh_write_command` missed `if`, `while` and glued operators such as `);`. The new rule needs them, and `CF204` gets the same repair.
- The wider split alone hides a method flag behind `$((n))`, so `gh_command` reads both splits and a write that either finds is a write.

## Review Triage Log

| Finding | Verdict | Evidence and result |
| --- | --- | --- |
| `CF213` has no design row, one test fails | medium | Fixed: the User approved the proposal |
| A redirect hides the current folder | high | `cd ~ && rg x 2>/dev/null` passed. Fixed |
| A search below `~/Library/Containers` passes | medium | Fixed: any search in the private folders |
| Photos are not covered | medium | macOS asked for Photos too. Fixed with `~/Pictures` |
| A `Glob` pattern or a missing `path` passes | medium | Fixed |
| Values of flags are read as folders | medium | `rg -e / src` was refused. Fixed |
| A `cd` in a subshell moves the start folder | low | Only refuses too much; no real command of 11,896 meets it. `cd -` and `pushd` fixed, the rest rejected |
| `-L1` and `-d1` are not read as one level | low | Fixed |
| `if`, `while`, `);` hide a command | high | Also in the `gh` guard. Fixed |
| `xargs`, `sudo -u`, `timeout -s KILL` pass | low | Rejected: the docstring and the proposal name the limit |
| A missing `HOME` weakens the rule | low | Fixed: the Factory home gives the User's home |
| `Grep` and `Glob` answer `CF203` for other Roles | false | Correct on purpose: AD-10 wants the alert |
| The numbers disagree | low | Fixed |
| `program_calls` has no test and repeats a step | low | Tests added. The repeated step stays: `_command_verdict` must also report an unreadable nested line |
| No word about a UAT | low | See Verification |

## Verification

- Four commands of `AGENTS.md`, and the real `celestia-hook pre-tool-use` program with three inputs: `find /` is refused with `CF213`, two searches in named folders pass.
- No UAT case: the hook answers from its input only, and the call of the real program shows what an Agent sees.
