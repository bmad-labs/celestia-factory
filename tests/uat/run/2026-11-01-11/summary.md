# UAT run 2026-11-01-11 — Story 2.4

**Cases**: TC-2.4-01 .. TC-2.4-04
**Environment**: a scratch home `/tmp/cfuat-24/home` (symlinked as `home/`), served by the real
`runner_app.py` (`--repo cfuat/uat24`) and the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`. Each
case registered its own shell in `registry/sessions.json` with `write-session.py`, so the CLI's process tree
binds to that session: `po` for TC-2.4-01 and TC-2.4-03, `lab-1-dev` (Role `dev`) for TC-2.4-02. The config is
deliberately missing, so the runner serves the socket with health problem `config` and publishes nothing.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job of
the User's repo.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.4-01 three scopes appended, one bound id, three refusals | PASS | `evidence/tc-2401-epic.json`, `evidence/tc-2401-epic-repeat.json`, `evidence/tc-2401-story.json`, `evidence/tc-2401-checkpoint.json`, `evidence/tc-2401-bad-scope.json`, `evidence/tc-2401-no-unit.json`, `evidence/tc-2401-no-story.json`, `evidence/tc-2401-po-handover.jsonl` |
| TC-2.4-02 a Lab Agent writes under its Lab folder | PASS | `evidence/tc-2402-checkpoint.json`, `evidence/tc-2402-tail.json`, `evidence/tc-2402-lab-handover.jsonl`, `evidence/tc-2402-shared-folder.txt` |
| TC-2.4-03 `records show` answers both notes in full, a miss is `CF102` | PASS | `evidence/tc-2403-po.json`, `evidence/tc-2403-lab.json`, `evidence/tc-2403-missing.json`, `evidence/tc-2403-ids.txt` |
| TC-2.4-04 the seven Role skills read the note first | PASS | `evidence/tc-2404-boot-order.txt`, `evidence/tc-2404-render-check.txt` |

## TC-2.4-01 — steps observed

1. The epic, story and checkpoint writes answered their `record_id`s and exit 0. The repeat of the epic
   request, with the same request id and fields, answered the first `record_id` `01a19465-7deb-751e-85cb-e4f6cff04a3c`
   and added no line.
2. `agents/po/handover/notes.jsonl` held three `handover.written` lines: `scope` `epic` with `work_unit`
   `epic-2`, `scope` `story` with `story_id` `2-4`, and `scope` `checkpoint` with neither. Every line's
   `agent` is `po`, the bound fixed id.
3. `--scope chapter` was refused with `CF101` and the message `scope: 'chapter' is not one of ['epic',
   'story', 'checkpoint']`, exit 2. `--scope epic` without `--work-unit` answered `'work_unit' is a required
   property`, `--scope story` without `--story-id` answered `'story_id' is a required property`, both `CF101`,
   exit 2. The file stayed at three lines: three calls, three records.

## TC-2.4-02 — steps observed

1. A shell registered as `lab-1-dev` saved one checkpoint; it answered `record_id`
   `01a19465-a5ab-7615-bb5e-998749af454b`, exit 0.
2. The line is in `labs/lab-1/agents/lab-1-dev/handover/notes.jsonl`, `agent` `lab-1-dev`, `scope`
   `checkpoint`. `find` under `agents/` found no `lab-1-dev` notes file.
3. `records tail --record handover --n 1` as `lab-1-dev` answered the same note whole, exit 0: the read a
   Role skill's boot step 1 makes.

## TC-2.4-03 — steps observed

1. `records show --record handover --id 01a19465-7deb-751e-85cb-e4f6cff04a3c` answered one `record` object
   with `agent` `po`, `kind` `handover.written`, `scope` `epic`, `work_unit` `epic-2` and the text, exit 0.
2. The same call with the Lab checkpoint id answered the whole checkpoint from its Lab folder, exit 0.
3. An id in no file answered `CF102` with `0199a6f0-0999-7000-8000-000000000999: not found in handover`,
   exit 2.

## TC-2.4-04 — steps observed

1. All seven Role skills read the Handover Note in step 1 with
   `celestia records tail --record handover --n 1`, and the four boot reads keep the order Handover Note, Agent
   Memory, User Priorities, Blueprint terms (AD-1). Step 2 is now `celestia memory list`.
2. `tools/render_agent_commands.py --check` printed nothing, exited 0, and every Role's generated list holds
   `handover write`.

## Teardown

The runner was stopped with `SIGTERM` and the scratch home `/tmp/cfuat-24` was removed. No tmux server, no
launchd job and no file of the User's repo was touched.
