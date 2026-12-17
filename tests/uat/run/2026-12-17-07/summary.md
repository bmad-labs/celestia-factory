# UAT run 2026-12-17-07 — Story 1.21 final post-fix

Runner: `uat-r4-1-21`. Date: 2026-12-17 (UTC times in evidence file names).
Host source worktree: `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21` at `db1d1bd5` (product `309eb44a`).
Guest: VM `factory-lab` (`192.168.64.50`), headless boot (`tart-box start`).
Guest checkout: `/Users/admin/celestia-factory/` synced from host `verify-1-21` with `rsync -a --delete` and `--exclude tests/uat/run/`.
Run root (guest and host): `tests/uat/run/2026-12-17-07/`.
Scratch root: `$RUN_DIR/cfuat-21` (removed by case cleanup).

## Verdicts

| Case | Verdict | Notes |
| --- | --- | --- |
| TC-1.21-01 | PASS | Exit 0; exact two-line stdout; stderr empty; `open` once; clipboard read twice; trimmed code sent once; login file cleared; no child; secret absent; URL redacted. |
| TC-1.21-02 | PASS | Part A: waiting line printed once over >=4 reads, no code sent; cancel exits 3 with `The login ended.`; no open. Part B: pending login expires after lowered `login_timeout_min = 1` (~62 s), exits 3, exact three-line stdout, no code sent, no `NOT_A_CODE` line, login file and child gone; secret absent; URL redacted. |
| TC-1.21-03 | PASS | Part A: rejected `wrong-code-21` sent once, exit 3, exact plain rejection sentence (no runner message), code hidden, login cleared. Part B: registered `lab-1-dev`/`dev` shell gets `Your Role cannot use this command`, exit 3, zero clipboard reads, no open, no login file. Part C: plain `login --json` pending; `--code paste-code-21` with empty `PATH` bin and no `pbpaste` exits 0 verified; second pending `--code` with trapping `pbpaste` exits 0 verified, trap marker absent; code/clipboard secret absent; URL redacted. |
| TC-1.21-04 | BLOCKED for User | Not run. Live Claude Code, real browser and clipboard. |

## Observed markers

- `TC-1.21-01`: `exit-ok`, `stdout-ok`, `stderr-empty-ok`, `open-once-ok`, `reads-two-ok`, `code-once-ok`, `calls-redacted-ok`, `login-cleared-ok`, `no-child-ok`, `secret-absent-ok`, `url-query-absent-ok`; script rc 0.
- `TC-1.21-02`: `waiting-once-ok`, `repeated-poll-ok`, `waiting-lines-ok`, `no-code-sent-ok`, `exit-three-ok`, `ended-stdout-ok`, `stderr-empty-ok`, `login-gone-ok`, `no-child-ok`, `no-code-ever-sent-ok`, `no-open-ok`, `non-code-secret-absent-ok`, `login-pending-ok`, `ended-exit-three-ok`, `timeout-ended-ok`, `ended-stderr-empty-ok`, `no-not-a-code-line-ok`, `ended-secret-absent-ok`, `url-query-absent-ok`; wait for exit met after 62 s; script rc 0.
- `TC-1.21-03`: `exit-three-ok`, `rejected-stdout-ok`, `stderr-empty-ok`, `sent-once-ok`, `calls-redacted-ok`, `reads-two-ok`, `no-child-ok`, `login-gone-ok`, `still-logged-out-ok`, `secret-absent-ok`, `agent-exit-three-ok`, `agent-refusal-ok`, `agent-stderr-empty-ok`, `no-clipboard-read-ok`, `no-open-ok`, `no-login-file-ok`, `agent-secret-absent-ok`, `pending-url-ok`, `code-verified-ok`, `code-stderr-empty-ok`, `empty-bin-ok`, `no-clipboard-ok`, `code-path-ok`, `login-gone-ok`, `no-child-ok`, `code-path-secret-absent-ok`, `trap-pbpaste-absent-ok`, `trap-pending-ok`, `trap-code-verified-ok`, `trap-code-stderr-empty-ok`, `trap-login-gone-ok`, `trap-secret-absent-ok`, `url-query-absent-ok`; script rc 0.

## Evidence and redaction

- All evidence under `evidence/tc-1.21-0*`.
- `grep -rlE 'client_id=|code_challenge=' evidence/` (all evidence files and runner logs): no hits.
- Authorize query redacted to `https://claude.com/cai/oauth/authorize?<redacted>` before saving; `calls.log` redacted to `auth login code=<redacted>`; `registry/login.json` never copied raw.
- Cleanup ran after each case: scratch root removed, no leftover runner/stand-in child, private tmux `-L celestia` server removed. Guest demo runner for `bmad-labs/celestia-factory-test` was not touched.
- Prior run folders `-04`, `-05`, `-06` were not changed.

## VM state

VM `factory-lab` stopped after the run with `tart-box stop`; `tart-box status` reported `factory-lab is off`, relay on, guest bridge off.
