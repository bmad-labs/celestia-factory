# UAT run 2026-11-01-02 — Story 1.14

**Cases**: TC-1.14-01 .. TC-1.14-04
**Environment**: scratch home `/tmp/cfuat-14/home` (symlinked from `home/`), the real `runner_app.py`
under the scratch launchd label `dev.celestia.cfuat-uat14.runner`, the real `celestia` CLI, a scratch
checkout whose origin is `https://github.com/cfuat/uat14.git`, two `sleep 900` processes and one tmux
pane shell registered as Agent sessions, a real `caffeinate`, and a deliberately missing config (only
the `control` and `sessions` entries run; no wake reaches a pane).
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd
job of the User's repo.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.14-01 pause and resume reach every Agent and the Mac | PASS | `evidence/tc-1401-*.txt`, `tc-1401-control-*.json`, `tc-1401-inboxes.txt` |
| TC-1.14-02 hold one Agent by id or display name | PASS | `evidence/tc-1402-*.txt`, `tc-1402-*.json` |
| TC-1.14-03 stop saves, signals, records the end and boots the job out | PASS | `evidence/tc-1403-*.txt`, `tc-1403-*.json` |
| TC-1.14-04 the `factory` skill maps the User's words to the CLI | PASS | `evidence/tc-1404-*.txt` |

## TC-1.14-01 — steps observed

1. Runner pid 35397 (`MacOS/Python … runner_app.py --home /tmp/cfuat-14/home`), a launchd child.
2. `celestia pause`: exit 0, summary `Paused. Every Agent finishes its current step, then waits.`
   `control.json` held `paused: true`, `paused_at`, `pause_reason: "User asked"`.
3. Three `notice` items, one per Agent, `ref: control.json`, request id
   `runner:notice:pause:2026-10-31T19:04`.
4. No `caffeinate` child of the runner after the pause.
5. `celestia resume`: exit 0, `paused: false` with no `paused_at`, a second notice per Agent, and the
   child `caffeinate -i -m -s -w 35397`.
6. A second pause ended the holder and a second resume brought it back with a new pid.

## TC-1.14-02 — steps observed

`hold Neuvillette` → `Neuvillette is on hold.` and `holds: ["review-lead"]`; `hold po --json` →
`Nahida is on hold.` and `["po", "review-lead"]`; `hold Neuvillette --off` → `Neuvillette is released.`
and `["po"]`; `hold po --off` → `[]`; `hold nobody --json` → `CF102`, exit 2.

## TC-1.14-03 — steps observed

1. Stop at 19:04:56: three notices with the shutdown line, three `notice` steps in
   `registry/stop.json`.
2. The `architect` pane ran `celestia final-save` at 19:05:02; the next tick SIGTERMed it at 19:05:03
   and recorded its end at 19:05:13 with `final_save: true`.
3. `po` and `review-lead` never saved: SIGTERM at 19:07:59 (180 s after the notice), SIGKILL and
   `session.ended` at 19:08:09 with `final_save: false`; one `no final save within 180 s` warning each.
4. The registry holds no session; `celestia stop` printed `Stopped. No Agent runs.` with exit 0; the
   launchd job is unloaded (`Could not find service`).

## TC-1.14-04 — steps observed

`skills/factory/SKILL.md` carries the eight mapping rows (`start`, `open`, `status`, `pause`, `resume`,
`stop`, `hold`, `release`), names the CLI and forbids the socket, and says to show the summary in its own
words.

## Findings

1. **A registered session id must be a UUID.** The first stop attempt used `s-architect` as a session id;
   `session.ended` refused it with `CF101` and the step ended with no record. The test data was wrong,
   and the defect it exposed is fixed: `advance_stop_usecase` appends `session.ended` before it removes
   the registry entry, so a refused append retries on the next tick instead of losing the record. The
   case was rerun from a clean home with UUID session ids.
2. **`celestia stop` waits the real 180 s** when a session does not save. The CLI's `STOP_WAIT` covers
   180 s + 10 s + three ticks (205 s); the case finishes inside it.
3. **`celestia status` still says `Running.` while paused.** Story 1.16 owns the status wording; the
   state machine and the pause itself are right.
4. **The wake path needs a config.** With no `factory.toml` the wake handler stops before its first rung
   (`no wake without the Claude Code pin`), so the case observes the notices, not a typed line. That
   gate is Story 1.12's contract, unchanged here.
