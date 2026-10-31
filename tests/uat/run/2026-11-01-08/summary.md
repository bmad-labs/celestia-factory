# UAT run 2026-11-01-08 — Story 2.1

**Cases**: TC-2.1-01 .. TC-2.1-04
**Environment**: scratch home `/tmp/cfuat-21/home` served by the real `runner_app.py` (`--repo
cfuat/uat21`), the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`, and a shell registered as
`lab-1-dev` (Role `dev`) or `po` (Role `po`) through `registry/sessions.json`, so the CLI's process tree
binds to that session. The config is deliberately missing, so the runner serves the socket with health
problem `config` and publishes nothing. TC-2.1-01 ran from an empty folder with no runner at all.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd
job of the User's repo.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.1-01 the help is the API's description, schema and errors | PASS | `evidence/tc-2101-help.txt`, `evidence/tc-2101-help-session-log.txt` |
| TC-2.1-02 a Role is refused another Role's command with `CF201` | PASS | `evidence/tc-2102-cf201.json`, `evidence/tc-2102-inbox.json`, `evidence/tc-2102-agent-pid.txt` |
| TC-2.1-03 input is refused with `CF101`, a holdout ref with `CF103` | PASS | `evidence/tc-2103-*.json` |
| TC-2.1-04 the seven Role skills list only their Role's commands | PASS | `evidence/tc-2104-skills.txt` |

## TC-2.1-01 — steps observed

1. `celestia records tail --help` from an empty, non-git folder exited 0 and printed 69 lines starting
   `celestia records tail — agent.records.tail`.
2. The description, the `record` enum (all 21 names, `holdouts` and `staging-holdouts` included), the
   `n` bounds, every field as a `--flag`, and the four errors `CF207`, `CF101`, `CF102`, `CF103` matched
   `_api.json` `agent.records.tail` exactly.
3. `celestia session-log --help` printed the same kind of contract and exited 0: the help of a command
   the caller's Role may not call is still served, and it needs no session.

## TC-2.1-02 — steps observed

1. The shell registered itself as `lab-1-dev` / `dev` at its own pid, then ran the CLI as its child.
2. `celestia contacts set --request-id lab-1-dev:contacts:0001 --contacts '{}'` answered
   `{"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}` with exit 3.
3. The same shell's `celestia inbox` answered `{"status": "ok", "code": "CF000", "message": "Nothing
   waiting", "data": {"items": []}}` with exit 0, so the caller was bound and only the Role rule refused
   the first call.

## TC-2.1-03 — steps observed

| Command | Answer | Exit |
| --- | --- | --- |
| `records tail --record nope` | `CF101`, `record: 'nope' is not one of [...]` | 2 |
| `records tail --record diary` with `{"record": "nope"}` on stdin | `CF101`, `record: 'nope' is not one of [...]` | 2 |
| `records tail --n five` | `CF101`, `--n must be a whole number, not 'five'` | 2 |
| `channel post` with `.ai-aftifacts/planning-artifacts/holdouts/HS-07.md` in `--text` | `CF103`, `Holdout files are not served by Factory commands` | 3 |

No `gate/state/.factory/channels/general.jsonl` exists after the refused post.

## TC-2.1-04 — steps observed

All seven skills matched `_api.json` in order and count: `po` 22, `architect` 22, `delivery-manager` 28,
`review-lead` 25, `operations-director` 25, `dev` 23, `validator` 24. Every boot section named Handover
Note, Agent Memory, User Priorities and the Blueprint's terms in that order, named `user_priorities_path`,
and carried FR-28. Each skill holds one command block.

## Findings

1. **Only `agent.inbox` and `agent.final-save` are registered** until Stories 2.2 and 2.3 add their
   controllers, so the Role and input refusals of this Story are observed ahead of the handler lookup.
   The cases stay valid when those commands are registered: the same checks run first either way.
2. **The CLI refuses a bad flag before it looks for a repo.** The first build resolved the Factory home
   before it parsed the flags, so `celestia records tail --record-name diary` outside a repo answered
   `CF101` about the missing origin instead of the unknown flag. The input is now read first.
