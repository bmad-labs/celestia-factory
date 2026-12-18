# UAT run 2026-12-18-01 — TC-1.21-04 live Copy code login

Host: User's Mac. Date: 2026-12-18. Product tree: `chore/close-epic-1` @ `ccf4bed7` (1.21 product `309eb44a`).
VM: not used (host live case).

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.21-04 | PASS | `evidence/tc-1.21-04-clipboard.out`, `-clipboard.err`, `-exit.txt`, `-auth-status.json`, `-runner.log`, `-shape-notes.md`, `-dql2-*` |

Observed markers: exit 0; `live-stdout-ok`; `live-stderr-empty-ok`; `live-auth-ok`; `live-auth-stderr-empty-ok`; `live-login-gone-ok`; `no-child-ok`; `secret-absent-ok`; `url-query-absent-ok`.

Live observations: DQ-L1 real code shape (65–512 chars, ASCII, no whitespace, letters/digits/underscore/punctuation); DQ-L2 real Claude Code 2.1.308 stays running on wrong code (`CF612`, login remains pending). Two browser sign-in paths noted in shape notes. Cleanup removed scratch home `~/.celestia/uat-cf21`, runtime copy and runner; scratch fake-home removed. No leftover processes. `~/.claude` untouched; note live sign-in saved a Claude Code credential visible to a fresh `CLAUDE_CONFIG_DIR` under real `HOME` (macOS keychain shared), recorded in shape notes.
