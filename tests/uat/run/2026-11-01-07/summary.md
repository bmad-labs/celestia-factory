# UAT run 2026-11-01-07 — Story 1.18 (Claude Code pin and smoke test)

Host: this Mac, macOS, npm 11.13.0, the User's `claude` at `/opt/homebrew/bin/claude` (2.1.308).
The pinned Factory install is `~/.celestia/tools/claude/2.1.308/claude`, a real file of 274 MB.

## Verdicts

| Case | What it proves | Verdict |
| --- | --- | --- |
| TC-1.18-01 | The Factory's own binary is a real file, not a symlink, and a new pin installs beside the old one | PASS |
| TC-1.18-02 | `install-check` refuses a symlink to the User's `claude` at the Factory path, and passes the real file | PASS |
| TC-1.18-03 | `celestia smoke-test` proves all eight checks on 2.1.308 in a scratch home, and logs the real inputs | PASS |
| TC-1.18-04 | A failing smoke test refuses `control.start` with `CF606`, opens `claude-smoke`, launches nothing | PASS |

## What was observed

**TC-1.18-01** (`evidence/tc-1.18-01-pin.txt`). Before the Story,
`~/.celestia/tools/claude/2.1.308/claude` was a symlink to
`/opt/homebrew/Caskroom/claude-code@latest/2.1.308/claude`. The Story's install replaced it with a
regular file (mode `0755`, 274 675 680 bytes) built from
`npm install -g --prefix ~/.celestia/tools/claude/2.1.308 @anthropic-ai/claude-code@2.1.308`. A second
pin installed into a scratch tools folder left `2.1.300/claude` in place.

**TC-1.18-02** (`evidence/tc-1.18-02-install-check.txt`). With a symlink at the Factory path,
`install-check` exited 3 with `CF607` and the line
`claude (/tmp/cfuat-18/home/.celestia/tools/claude/2.1.308/claude): missing`. With the real file it
exited 0 and printed `All 5 tools pass.`

**TC-1.18-03** (`evidence/tc-1.18-03-smoke-test.json`). One run, 38 s, all eight checks passed:
`settings-hooks`, `pre-tool-use-deny`, `pre-trust`, `messaging-socket`, `status-line-cost`,
`file-changed-wake`, `stop-failure-input`, `agent-statuses`. The logged facts:

- `--settings` hooks run while the worktree sets `disableAllHooks: true`: `SessionStart` fired.
- `PreToolUse` with `permissionDecision: deny` cancelled a `Bash` call: no `denied.txt`.
- The pre-trust key is `projects["<resolved cwd>"].hasTrustDialogAccepted`; the session reached `idle`
  with no trust dialog. The folder must be the **resolved** path: `/var/...` and `/private/var/...`
  are different keys, and the first attempt hung on the trust dialog.
- A line on `$CLAUDE_CODE_MESSAGING_SOCKET` arrives as a user turn **only with the `auth` line first**:
  `{"type":"auth","token":"<CLAUDE_CODE_MESSAGING_TOKEN>"}` then the `{"type":"user",…}` line on the same
  connection. Without it the line is dropped in silence.
- `cost.total_cost_usd` grew from `0.0` to `0.0597` over the session: cumulative.
- `FileChanged` with `asyncRewake` and exit 2 woke the idle session, but the stderr line reaches it as a
  task notification, **not** as a user turn (`bell_as_user_turn: false`).
- `StopFailure` fired on an interactive turn the stub endpoint rejected with `400`, with fields `error`
  (`"unknown"`), `last_assistant_message` and `prompt_id`. A `-p` turn fires no `StopFailure`.
- `claude agents --json` reported `busy`, `idle` and `waiting`.

**TC-1.18-04** (`evidence/tc-1.18-04-cf606.txt`). `control.start` answered
`{"status":"refused","code":"CF604"}` only after the smoke gate let it through; with the failing smoke it
answered `CF606` and named `file-changed-wake`, `registry/health.json` held `claude-smoke` with the same
message, `smoke.runs` was `["2.1.308"]` and no window opened. On the second run, with a passing smoke
test, the answer moved past the gate to the next check (`CF604`: the scratch repo has no
`.factory-runtime` on `main`) and the smoke test did not run again.

## Cost

One smoke run is about $0.12 through the User's provider: two headless turns, one interactive session
with three turns, and two short sessions (one rejected before any model call, one waiting on a
permission prompt). The build ran it about ten times while the checks were being fixed and the run
lasted 30 s once they passed.

## Cleanup

`/tmp/cfuat-18` and every `celestia-smoke-*` scratch folder and tmux server of this run were removed. The
pin's evidence file `~/.celestia/tools/claude/2.1.308/smoke-test.jsonl` stays: `control.start` reads it.
