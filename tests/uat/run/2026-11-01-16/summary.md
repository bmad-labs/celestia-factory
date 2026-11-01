# UAT run 2026-11-01-16 — Story 2.12 Escalations the User understands in 30 seconds

**Cases**: TC-2.12-01 .. TC-2.12-07, all PASS.
**Environment**: a scratch home `/tmp/cfuat-212/home` (removed at teardown), served by the real
`runner_app.py` from a scratch copy of the checkout's `runtime/` at `/tmp/cfuat-212/runtime`. The copy's
`config/` holds a filled `factory.toml` (`user_github_login = "octocat"`, `budget_usd_per_day = 10`, the App
ids) and the python preset's `quality.toml`; its `AppTokenOnFirstUse` answers a stand-in token
(`uat-token-N`) and identity, so no keychain and no network are touched. `$RUN_DIR/bin/gh` is
`fake-gh.py`, a small stateful GitHub stand-in that logs every call (argv, stdin, token, config folder,
time) and answers what the case asked, including `issue close`. Each case's shell registers itself in the
registry with `write-session.py`, so the runner binds the caller by its process tree (AD-2).
**Not used**: GitHub, the App key and keychain, the product repo, the User's tmux server and iTerm2, any
launchd job, any real Claude Code turn.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.12-01 one issue, its fields, the retry, the 120-character title, `CF104` | PASS | `evidence/tc-21201-open.json`, `evidence/tc-21201-call.jsonl`, `evidence/tc-21201-again.json`, `evidence/tc-21201-creates.diff`, `evidence/tc-21201-long.json`, `evidence/tc-21201-long-call.jsonl`, `evidence/tc-21201-reused.json`, `evidence/tc-21201-reused-exit.txt`, `evidence/gh-calls.jsonl` |
| TC-2.12-02 `CF201` for a Dev Agent, `CF207` outside a session | PASS | `evidence/tc-21202-dev.json`, `evidence/tc-21202-dev-exit.txt`, `evidence/tc-21202-creates.diff`, `evidence/tc-21202-user.json`, `evidence/tc-21202-user-exit.txt` |
| TC-2.12-03 the Role skills' writing rules, the clean generated block | PASS | `evidence/tc-21203-skills.txt`, `evidence/tc-21203-ask-skills.txt`, `evidence/tc-21203-render.txt` |
| TC-2.12-04 close after the answer, the retry, `CF303`, `CF302` | PASS | `evidence/tc-21204-open.json`, `evidence/tc-21204-id.txt`, `evidence/tc-21204-close.json`, `evidence/tc-21204-close-call.jsonl`, `evidence/tc-21204-close-again.json`, `evidence/tc-21204-closes.diff`, `evidence/tc-21204-not-owner.json`, `evidence/tc-21204-open-state.json` |
| TC-2.12-05 the safe default in awake time, the notice and the bell | PASS | `evidence/tc-21205-bell.txt`, `evidence/tc-21205-dm-pid.txt`, `evidence/runner.log` |
| TC-2.12-06 the guard day's one notice and the DM's one question | PASS | `evidence/tc-21206-dm-notices.txt`, `evidence/tc-21206-open.json`, `evidence/tc-21206-call.jsonl` |
| TC-2.12-07 the status count and the summary | PASS | `evidence/tc-21207-status.txt`, `evidence/tc-21207-status.json` |

## What each case showed

- **TC-2.12-01**: `gh issue create --title … --body-file - --label factory:escalation --assignee octocat
  --repo acme/uat212`, with `uat-token-1` and `GH_CONFIG_DIR=/tmp/cfuat-212/home/gh`. Title length 79; the
  body starts `**[Domain Keeper · Delivery Manager]**`, holds the `py` fence inline, and the five sections in
  the order that happened, needed, options, recommendation, default. The record followed with issue 60,
  `rescue`, `default_safe: false`. The retry answered the same id and issue with one `issue create` in the
  log. A 299-character question gave a 120-character title ending `…`. The same request id with another
  question was `CF104`, exit 2.
- **TC-2.12-02**: `CF201`, exit 3, no `issue create`; a shell outside every session `CF207`, exit 3.
- **TC-2.12-03**: the section in 7 skills, the three rules once each in each, the ask rules in the 3 Roles,
  `render_agent_commands.py --check` exit 0.
- **TC-2.12-04**: `gh issue close 62 --reason completed`; one `escalation.closed` with the outcome; the retry
  answered the same and closed nothing new; the Operations Director got `CF303`; an unanswered Escalation got
  `CF302`.
- **TC-2.12-05**: one `escalation.default-used` for the safe Escalation, `awake_hours 2.011`; none for the
  one whose 20 asleep hours were logged; none for the unsafe one. One `notice` in the DM inbox, and the bell
  held `[factory-wake id=w-1] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.` A
  second loop wrote nothing.
- **TC-2.12-06**: the day at the line set `steps-stopped`; the DM inbox held one guard notice; the DM's one
  Escalation offered "Raise the budget" and "Wait for tomorrow" with `default_safe: true`; another tick added
  no notice.
- **TC-2.12-07**: `open_escalations` 6 matched the log's 6 open; the summary's last line `6 questions for
  you.`; three lines.

## Notes

- The state worktree of this home ignores `.factory/` in git (`.gitignore` committed in the gate repo), so a
  seeded record survives the loop. Story 1.4 and 1.5 cover the real state commit; no 2.12 case depends on it.
- `claude agents --json` and `claude --version` answer from `claude-stand-in.py`, at the Factory tool path, so
  a wake passes its gate and rings the bell. No real Claude Code turn runs.
- The `answered` record of TC-2.12-04 and the three Escalations and the sleep record of TC-2.12-05 are
  seeded into `.factory/`, because `celestia decision record` is Story 2.13's and a real 24 h wait is not
  runnable. Every other record is written by the runner.
- `setup.py`, `claude-stand-in.py`, `fake-gh.py`, `write-session.py`, `run-case.py`, `rpc.py` and
  `start-runner.sh` stay in this folder so the run can be repeated: `python3 setup.py`, start the runner with
  `start-runner.sh` and the `env.sh` variables, then `python3 run-case.py ../../testcases/TC-2.12-0N-*.md` for
  each case in order.
- Teardown: the runner is stopped, the `.bell` and the `sleep` are gone with the home; `/tmp/cfuat-212` is
  removed by `rm -rf` after the User reads the results.
