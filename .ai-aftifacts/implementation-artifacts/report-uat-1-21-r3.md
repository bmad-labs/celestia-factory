# UAT report — Story 1.21 post-fix run `2026-12-17-06`

Runner: `uat-r3-1-21`. Date: 2026-12-17.
Source: host worktree `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory-wt/verify-1-21` at commit `a304de72b034605c055188bf5677237ddd3d7c58` (product `e27a3b87`).
VM: `factory-lab` (macOS 15), headless. Guest source synced to `/Users/admin/celestia-factory/` with AGENTS section 15 rsync plus `--exclude tests/uat/run/`.
Run folder: `tests/uat/run/2026-12-17-06/` (guest and host copy). Earlier folders `2026-12-17-04/` and `-05/` untouched.

## Verdicts

| Case | Verdict | Run folder evidence |
| --- | --- | --- |
| TC-1.21-01 — one click on Copy code logs in | PASS | `evidence/tc-1.21-01-*` |
| TC-1.21-02 — non-code wait and login timeout ending | PASS | `evidence/tc-1.21-02-*` |
| TC-1.21-03 — rejected code, Agent `CF201` refusal, `--code` path | PASS | `evidence/tc-1.21-03-*` |
| TC-1.21-04 — live Copy code | BLOCKED for User, not run | — |

## Commands and observed lines

Each case ran in the guest over explicit SSH as the case blocks, with Setup then Given/When/Then and all verify commands. Full transcripts: `evidence/tc-1.21-01-checks.txt`, `-02-checks.txt`, `-03-checks.txt`.

- **TC-1.21-01**: exit 0 (`exit-ok`); stdout exact 2 sentences (`stdout-ok`); stderr empty (`stderr-empty-ok`); one redacted open (`open-once-ok`); 2 clipboard reads (`reads-two-ok`); baseline ignored and trimmed `example-code-21` sent once (`code-once-ok`), sanitized calls evidence (`calls-redacted-ok`); login.json cleared (`login-cleared-ok`); no child (`no-child-ok`); secret absent (`secret-absent-ok`); `grep -l 'client_id='` count `0`; `code_challenge=` count `0`.
- **TC-1.21-02 Part A**: exact waiting stdout 3 lines (`waiting-once-ok`); repeated polls >=4 (`repeated-poll-ok`, `waiting-lines-ok`); no code sent (`no-code-sent-ok`); cancel: exit 3 (`exit-three-ok`), exact 4-line stdout (`ended-stdout-ok`), stderr empty (`stderr-empty-ok`), login gone (`login-gone-ok`), no child (`no-child-ok`), no code ever sent (`no-code-ever-sent-ok`), no open (`no-open-ok`), secret absent (`non-code-secret-absent-ok`). **Part B**: login file state `pending`, `has_authorize_url=True` (`login-pending-ok`); timeout ended after 62 s (`met after 62s`), exit 3 (`ended-exit-three-ok`), exact 3-line stdout (`timeout-ended-ok`), stderr empty (`ended-stderr-empty-ok`), login gone (`login-gone-ok`), no child (`no-child-ok`), no code sent (`no-code-sent-ok`), no NOT_A_CODE line (`no-not-a-code-line-ok`), secret absent (`ended-secret-absent-ok`); query counts `0`/`0`.
- **TC-1.21-03 Part A**: exit 3 (`exit-three-ok`), exact rejected stdout with redacted `Sign in at <url>` and no runner message (`rejected-stdout-ok`), stderr empty (`stderr-empty-ok`), wrong code sent once (`sent-once-ok`), calls redacted (`calls-redacted-ok`), 2 reads (`reads-two-ok`), no child (`no-child-ok`), login gone (`login-gone-ok`), still logged out (`still-logged-out-ok`), secret absent (`secret-absent-ok`). **Part B**: exit 3 (`agent-exit-three-ok`), exact `Your Role cannot use this command` (`agent-refusal-ok`), stderr empty (`agent-stderr-empty-ok`), zero clipboard reads (`no-clipboard-read-ok`), no open (`no-open-ok`), no login file (`no-login-file-ok`), secret absent (`agent-secret-absent-ok`). **Part C**: plain login pending (`pending-url-ok`); `--code` with empty-bin PATH exit 0, `CF000`, `Claude Code is logged in.`, `{"state":"verified"}` (`code-verified-ok`), stderr empty (`code-stderr-empty-ok`), empty bin (`empty-bin-ok`), no clipboard (`no-clipboard-ok`), calls redacted (`calls-redacted-ok`), code path sent once and logged in (`code-path-ok`), login gone (`login-gone-ok`), no child (`no-child-ok`), secret absent (`code-path-secret-absent-ok`); query counts `0`/`0`.

## Evidence paths

Host copy root `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory/tests/uat/run/2026-12-17-06/`: `summary.md`, `tc-1.21-01.sh`, `tc-1.21-02.sh`, `tc-1.21-03.sh`, and `evidence/` (37 files: redacted outputs, exit codes, sanitized calls logs, open log, pbpaste counters, login-file state, runner logs, checks transcripts). No real authorize query string in evidence: `grep -rlE "client_id=|code_challenge="` on `evidence/` printed nothing in guest and host. No real clipboard code or authorize query was printed, copied or stored in evidence. No case or product edit made.

## Cleanup and VM

Case cleanup ran after each PASS; run-owned `$RUN_DIR/cfuat-21` removed each time. No runner, tmux `celestia` server, stand-in `claude` or child from this run remains (guest demo home runner untouched). Host copy taken before VM stop. `tart-box stop` followed by `tart-box status`: `factory-lab is off`, relay on, guest bridge off, Tart state `stopped`.

## Commit

`a304de72b034605c055188bf5677237ddd3d7c58` (`verify-1-21`, product `e27a3b87`).
