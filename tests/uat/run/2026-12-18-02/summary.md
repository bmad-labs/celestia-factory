# UAT run 2026-12-18-02 — TC-1.19-03 live URL out, code back across VM boundary

Host: User's Mac + Tart VM `factory-lab` (headless). Date: 2026-12-18. Product tree: `chore/close-epic-1` @ `ccf4bed7` (1.19 product in merged tree).

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.19-03 | PASS | `evidence/tc-1.19-03-guest-login.txt`, `-code-back.txt`, `-listen-before.txt`, `-listen-after.txt`, `runner.log` |

Observed markers: `url-out-ok`; `open-browser-false-ok`; `code-back-ok`; `login-gone-ok`; `listen-diff-clean`; `no-factory-listener`; `no-token-strings`.

Method: guest `celestia login --json` printed the redacted authorize URL into evidence; host opened the real URL in the User's browser; host clipboard watcher observed the copied code and sent it to guest via `celestia login --code` automatically (code never printed or saved). User ran the sign-in; no port forwarded; no token in evidence. Guest scratch home `uat-cf19`, runtime copy and runner cleaned; VM stopped (`tart-box status`: factory-lab is off).
