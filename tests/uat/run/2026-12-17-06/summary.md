# UAT run 2026-12-17-06 — Story 1.21 `celestia login --clipboard` (post-fix)

Runner: `uat-r3-1-21` (fresh session). Date: 2026-12-17. VM: `factory-lab` (macOS 15), headless (`tart-box start`).
Source tree: host worktree `verify-1-21` at commit `a304de72b034605c055188bf5677237ddd3d7c58` (product `e27a3b87`), synced to guest `/Users/admin/celestia-factory/` (excluding `tests/uat/run/`).
Scratch root: run-owned `$RUN_DIR/cfuat-21` per case, removed by each case's Cleanup. Guest `~/.celestia`, `~/.claude` and demo home untouched.

## Verdicts

| Case | Verdict | Notes |
| --- | --- | --- |
| TC-1.21-01 — One click on Copy code logs in | PASS | exit 0; exact two-sentence stdout; stderr empty; open once (redacted); pbpaste reads 2; baseline ignored, trimmed `example-code-21` sent once; `auth status` logged out→logged in; login.json cleared; no child; secret absent; zero `client_id=`/`code_challenge=` in evidence. |
| TC-1.21-02 — Non-code value waits and login ending stops helper | PASS | Part A: 3 waiting lines incl. redacted `Sign in at <url>`, non-code line printed once over >=4 polls, no code sent, cancel gives exit 3 and 4-line stdout `The login ended.`, no open, no child, secret absent. Part B: `login_timeout_min = 1` ended login after 62 s, `login.json` state=pending with authorize URL while waiting, exit 3, 3-line stdout, stderr empty, login file and child gone, no code sent, no NOT_A_CODE line, secret absent, zero unredacted query in evidence. |
| TC-1.21-03 — Rejected code, Agent refusal, `--code` path | PASS | Part A: exit 3, exact rejected-sentence stdout with redacted `Sign in at <url>` (no runner message), stderr empty, wrong code sent once, still logged out, 2 reads, no child, login cleared, secret absent. Part B: registered `lab-1-dev`/`dev` shell got `Your Role cannot use this command`, exit 3, stderr empty, zero clipboard reads, no open, no login file, secret absent. Part C: plain login pending with redacted URL exit 0; `--code paste-code-21 --json` with empty-bin `PATH` exit 0 `CF000` `Claude Code is logged in.` `{"state":"verified"}`, stderr empty, no clipboard read, code sent once, logged in, login gone, no child, secret absent, zero unredacted query in evidence. |
| TC-1.21-04 — Live copy code | BLOCKED for User | Not run per brief. |

## Observed lines (from `evidence/tc-1.21-0*-checks.txt`)

- TC-1.21-01: `exit-ok`, `stdout-ok`, `stderr-empty-ok`, `open-once-ok`, `reads-two-ok`, `code-once-ok`, `calls-redacted-ok`, `login-cleared-ok`, `no-child-ok`, `secret-absent-ok`; `client_id=` count `0`, `code_challenge=` count `0`.
- TC-1.21-02: Part A `waiting-once-ok`, `repeated-poll-ok`, `waiting-lines-ok`, `no-code-sent-ok`, `exit-three-ok`, `ended-stdout-ok`, `stderr-empty-ok`, `login-gone-ok`, `no-child-ok`, `no-code-ever-sent-ok`, `no-open-ok`, `non-code-secret-absent-ok`; Part B `login-pending-ok`, `ended-exit-three-ok`, `timeout-ended-ok`, `ended-stderr-empty-ok`, `login-gone-ok`, `no-child-ok`, `no-code-sent-ok`, `no-not-a-code-line-ok`, `ended-secret-absent-ok`, `met after 62s`; query counts `0`/`0`.
- TC-1.21-03: Part A `exit-three-ok`, `rejected-stdout-ok`, `stderr-empty-ok`, `sent-once-ok`, `calls-redacted-ok`, `reads-two-ok`, `no-child-ok`, `login-gone-ok`, `still-logged-out-ok`, `secret-absent-ok`; Part B `agent-exit-three-ok`, `agent-refusal-ok`, `agent-stderr-empty-ok`, `no-clipboard-read-ok`, `no-open-ok`, `no-login-file-ok`, `agent-secret-absent-ok`; Part C `pending-url-ok`, `code-verified-ok`, `code-stderr-empty-ok`, `empty-bin-ok`, `no-clipboard-ok`, `calls-redacted-ok`, `code-path-ok`, `login-gone-ok`, `no-child-ok`, `code-path-secret-absent-ok`; query counts `0`/`0`.

## Evidence

`evidence/` holds all saved outputs listed by each case (redacted `*.out/.err`, exit codes, sanitized `-calls.log` with `code=<redacted>`, `open.log`, `pbpaste-calls.txt`, `login-file-state.txt`, runner logs, and the full `*-checks.txt` transcripts). No real authorize query string or clipboard code was saved. Scripts `tc-1.21-01.sh`, `tc-1.21-02.sh`, `tc-1.21-03.sh` are the executed case blocks.

## Cleanup

Each case cleanup ran after its PASS: cancel no-op, runner/claude stand-ins killed, private tmux server stopped, `$RUN_DIR/cfuat-21` removed. No runner, tmux or stand-in child left. VM stopped with `tart-box stop` after copying run folder to host.
