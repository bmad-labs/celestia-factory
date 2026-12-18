# UAT report: Story 1.21 — `celestia login --clipboard`

Runner: `uat-r1-1-21`. Date: 2026-12-17.
Verified build: host worktree `verify-1-21`, commit `79f9d1b7` (product `fa2473fb`, spec `b1c1d820`).
VM: `factory-lab` (headless). Run folder: `tests/uat/run/2026-12-17-04/`.
Guest gate path: `/Users/admin/celestia-factory`.

## Verdicts

| Case | Verdict | Reason |
| --- | --- | --- |
| TC-1.21-01 | PASS | Every assertion printed its expected marker. |
| TC-1.21-02 | FAIL (case defect, not product) | Part A assertion reads `$CFUAT19_STATE/pbpaste/calls`; the case's own stand-in writes `$CFUAT19_STATE/pbpaste.calls`. |
| TC-1.21-03 | NOT RUN | Stopped after the TC-1.21-02 case defect, per run rule; cases were not edited. |
| TC-1.21-04 | BLOCKED for the User | Not run; needs real browser, account and clipboard. |

## Setup and sync

- `tart-box start` → `tart-box: factory-lab is up at 192.168.64.50`; `tart-box status` showed VM running and guest bridge ready.
- Host `verify-1-21` tree synced to guest `/Users/admin/celestia-factory/` with the AGENTS section 15 rsync plus `--exclude tests/uat/run/`.
- Guest run folder `2026-12-17-04` was free before the run. Case scratch root `$RUN_DIR/cfuat-21` used a fresh run-owned home; demo home and scratch product untouched.
- SSH: explicit `ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts admin@192.168.64.50`; each case ran in `/bin/bash -s` with PATH including `/opt/homebrew/bin`.

## TC-1.21-01 — PASS

Executed case Setup, Preconditions, Given/When/Then and Cleanup exactly from `TC-1.21-01-click-once-login.md`.

Observed output lines:

- Setup runner wait: `met after 2s (attempt 2)`; `setup-wait-exit=0`; `celestia status` exit 0 (`Running. No Agent runs yet.`).
- Preconditions: `pre-no-login-ok`, `2.1.308 (Claude Code)`, `pre-open-browser-true-ok`, `standins-ok`, `scripted-ok`.
- Then: `exit: 0`; `exit-ok`; `stdout-ok`; `stderr-empty-ok`; `open-once-ok`; `reads-two-ok`; `code-once-ok`; `login-cleared-ok`; `pgrep-none`; `secret-absent-ok`; `client_id-grep-count: 0`.
- Evidence contents: `tc-1.21-01-clipboard.out` is exactly `Waiting for you to click Copy code…` / `Claude Code is logged in.`; `tc-1.21-01-open.log` is `https://claude.com/cai/oauth/authorize?<redacted>`; `tc-1.21-01-calls.log` records `auth status loggedIn=false`, `auth login start`, `auth login code=example-code-21`, `auth status loggedIn=true`; `pbpaste` read twice (baseline ignored).
- Cleanup: cancel reported `No login waits; there is nothing to cancel.`; runner, stand-in child, tmux server and scratch root removed.

Evidence: `tests/uat/run/2026-12-17-04/evidence/tc-1.21-01-clipboard.out`, `-clipboard.err`, `-exit.txt`, `-calls.log`, `-open.log`, `-pbpaste-calls.txt`, `-runner.log`.

## TC-1.21-02 — FAIL (case defect)

Executed case Setup, Preconditions, Part A, Part B and Cleanup from `TC-1.21-02-non-code-and-login-ended.md`.

Part A and Part B product observations:

- Preconditions: `pre-no-login-ok`, `2.1.308 (Claude Code)`, `config-ok`, `standins-ok`, `no-read-yet`.
- Part A waiting: `waiting-once-ok`; `waiting-out-lines: 2`; `no-code-sent-ok`; the wait on `test "$(cat "$CFUAT19_STATE/pbpaste/count")" -ge 4` met after 2s (attempt 3).
- Part A cancel: `exit-three-ok`; `ended-stdout-ok`; `stderr-empty-ok`; `login-gone-ok`; `pgrep-none`; `no-code-ever-ok`; `no-open-ok`; stdout exact three lines (`Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `The login ended.`), exit 3.
- Part B timeout: `pending-state-ok` (`state=pending`, `keys=['deadline', 'started_at', 'state', 'url']`, `has_authorize_url=True`); `ended-exit-three-ok`; `timeout-ended-ok`; `stderr-empty-ok`; `login-gone-ok`; `pgrep-none`; `no-code-sent-ok`; `no-not-a-code-line-ok`; `client_id-grep-count: 0`; helper ended after 63s (attempt 32), exit 3, stdout exact two lines (`Waiting for you to click Copy code…`, `The login ended.`).

Failing assertion (line 76 of case):

```
test "$(cat "$CFUAT19_STATE/pbpaste/calls" | wc -l | tr -d ' ')" -ge 4 && echo repeated-poll-ok
```

Observed:

```
cat: /Users/admin/celestia-factory/tests/uat/run/2026-12-17-04/cfuat-21/state/pbpaste/calls: No such file or directory
```

`repeated-poll-ok` did not print. The case stand-in at line 181 writes `$STATE/pbpaste.calls` (not `pbpaste/calls`); lines 45, 59, 110 also use `pbpaste.calls`. Product checks passed: the earlier wait confirmed `pbpaste/count >= 4`, and the waiting output has 2 lines. Case not edited. Cleanup ran in the case script; scratch root removed; evidence retained.

Evidence: `tests/uat/run/2026-12-17-04/evidence/tc-1.21-02-waiting.out`, `-waiting-calls.log`, `-non-code.out`, `-non-code.err`, `-exit.txt`, `-calls.log`, `-login-file-state.txt`, `-ended.out`, `-ended.err`, `-ended-exit.txt`, `-ended-calls.log`, `-runner.log`.

## TC-1.21-03 — NOT RUN

Stopped after TC-1.21-02 case defect. No product or case edits made.

## Redaction, cleanup and VM stop

- Evidence copies passed through the case `sed`; host grep for real authorize query strings (`client_id=` / `code_challenge=`) across `tests/uat/run/2026-12-17-04/` found none in evidence or logs. Copied evidence and `summary.md` present on host.
- Guest check after cases: no `cfuat-21` runner/scratch left, no tmux server, no `claude auth login` child. Pre-existing demo runner under `~/.celestia/bmad-labs-celestia-factory-test` (pids 511, 643) was not touched.
- Full run folder copied guest→host before stop: `tests/uat/run/2026-12-17-04/` (evidence 20 files + `summary.md`).
- `tart-box stop` → `tart-box status`: `tart-box: factory-lab is off`, `tart-box: relay on http://127.0.0.1:8011/mcp`, `tart-box: guest bridge off`; Tart list state `stopped`.

## Commits

- Verified build tree: `79f9d1b78724368048d6125be6b180f8d21f525d` (product `fa2473fb`, spec `b1c1d820`).
- No commits, pushes or product/case edits made by this run.
