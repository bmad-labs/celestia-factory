# UAT run 2026-11-01-20 — Story 2.7 Final save before every shutdown

**Cases**: TC-2.7-01 .. TC-2.7-04 PASS.
**Environment**: a scratch home `/tmp/cfuat-27/home` served by the real `runner_app.py` from a scratch
copy of the checkout's `runtime/` at `/tmp/cfuat-27/runtime` (`--repo acme/uat27`). The copy's `config/`
holds a filled `factory.toml` (the python preset's `quality.toml`) and its `AppTokenOnFirstUse` answers a
stand-in token, so no keychain and no network are touched. The runner starts with no `tmux` and no
`claude` on its `PATH`, so its tick keeps every registered stand-in session and no real tmux server is
read. `control.stop` is a User command, so `call.py` sends it from the run shell, which is registered as
no session; a registered shell is refused `CF201`. A registered shell or a `sleep 900` pid stands in for
the session under test, and `celestia final-save`, `diary add`, `memory add` and `wiki propose` are the
real CLI calls. `write-session.py` gives every registration its own session id and marker, as a launch
does, so two ends of the same Agent write two `session.ended` records. `stop-times.py` reads the step
times from `registry/stop.json` and `wait-phase.py` waits for a step to reach a phase, because the
registered shell is killed by the stop's own SIGTERM. `run-cases.sh` ran the four cases in order;
`setup.py` laid the home out and `start-runner.sh` started the runner.
**Not used**: GitHub, the App key and keychain, the product repo, the User's tmux server and iTerm2, any
launchd job, any Claude Code turn.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.7-01 every cause has one notice naming the cause and the three writes, and the live stop sends it once | PASS | `evidence/tc-2701-rule.txt`, `tc-2701-inbox.jsonl`, `tc-2701-notice.txt`, `tc-2701-after.txt`, `tc-2701-{diary,memory,propose,final-save}.json` |
| TC-2.7-02 `celestia final-save` lets the stop go on at once | PASS | `evidence/tc-2702-{notice,term,after}.txt`, `tc-2702-final-save.json` |
| TC-2.7-03 no final save is logged with its Agent and reason, and the next session reads the last save | PASS | `evidence/tc-2703-{notice,term,after}.txt`, `tc-2703-runner.log`, `tc-2703-*-sessions.jsonl`, `tc-2703-processes.txt`, `tc-2703-next-session-{diary,memory}.txt` |
| TC-2.7-04 the seven Role skills and the renderer's `--check` | PASS | `evidence/tc-2704-skills.txt`, `tc-2704-render.txt`, `tc-2704-*-lines.txt` |

## What each case showed

- **TC-2.7-01**: the rule test printed `10 passed`; `control.stop` wrote exactly one notice for `po`
  with `The Factory is stopping. Write your Diary, Agent Memory and a Wiki Proposal, then run
  \`celestia final-save\`.`. The Diary, Memory, Wiki Proposal and final save each answered `CF000`
  (exit 0). The step was `notice` at `05:16:57`, `term` at `05:17:07` one second after the save, and
  `done` at `05:17:17`.
- **TC-2.7-02**: the final save answered `acknowledged: true`; the step went from `notice` at
  `05:17:20` to `term` at `05:17:32`, four seconds after the save and twelve after the notice, then
  `done`; the 180 s wait never ran.
- **TC-2.7-03**: both sessions were `term` 183 s after the notice and `done` ten seconds later; both
  `sleep` pids were gone. The runner logged `po: no final save within 180 s before stop; …` and the
  same line for `architect`. Each `session.ended` carried `end_reason: stop` and `final_save: false`
  beside the earlier `final_save: true` of the same Agent. A new `po` session read the Diary entry and
  the Memory note that the TC-2.7-01 save wrote.
- **TC-2.7-04**: all seven skills end their `## Final save` section with `celestia final-save`; five
  name a Wiki Proposal; the Delivery Manager names every Lab Wiki and the Dev and Validator name their
  own. The renderer's `--check` exited 0 with no drift.

## Harness gate

- **Control**: YES — the real `celestia` CLI sends each Agent call over the runner socket, a shell
  registered as the Agent is bound by its process tree, and the real `control.stop` path runs from the
  runner's own socket.
- **Observation**: YES — the notice, the step times, the runner log, `session.ended`, the Diary and
  Memory reads and the exit codes are read back from disk.
- **Not observable here**: a live Claude Code session that reads the notice and runs the three writes by
  itself. The notice, the files, the timeout, the signals and the records are the product's; the Agent's
  decision to obey the Role skill is not. That part stays the User's check on a real run.
