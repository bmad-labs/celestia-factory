# UAT run 2026-12-25-01 — the focus note is typed at once

**Case**: TC-2.5-03 PASS.
**Environment**: the test VM, booted headless; the harness scripts of `tests/uat/run/2026-11-01-18/`, the real
`runner_app.py` from a scratch copy of `runtime/`, a stand-in `claude`, and one private tmux window. No GitHub, no
keychain and no real Claude Code turn. The VM is off again and the scratch home is removed.

| Check | Observed | Evidence |
| --- | --- | --- |
| The line is typed at once | the state moved to `compact-sent` 4 s after the checkpoint; the pane received `/compact`, Tab and the focus note with record `01a2aafc-0bd3-7417-8fe3-548d2d98c781` | `evidence/tc-2503-typed.txt`, `evidence/tc-2503-console.txt`, `evidence/tc-2503-state.json` |
| Nothing goes over the socket | the listener's file is empty | `evidence/tc-2503-socket-lines.txt` |
| No early problem | the runner wrote no health file before the evidence was copied, so no `compaction:po` stood | no `evidence/tc-2503-health.json` |

Two earlier attempts had a fault in the case script (a wait that ended early and a wrong path). In both, the pane
received the line and the socket stayed empty; `evidence/tc-2503-pane.txt` shows all three lines. After the first one
the runner opened `compaction:po` 180 s after the line, because the stand-in never compacts. The evidence files of
these two attempts were replaced by the third.
