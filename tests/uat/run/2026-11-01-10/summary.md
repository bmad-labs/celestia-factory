# UAT run 2026-11-01-10 — Story 2.2

**Cases**: TC-2.2-01 .. TC-2.2-05
**Environment**: a scratch home `/tmp/cfuat-22/home` (symlinked as `home/`), served by the real
`runner_app.py` (`--repo cfuat/uat22`) and the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`. Each
case registered its own shell in `registry/sessions.json` with `write-session.py`, so the CLI's process tree
binds to that session: `po` for TC-2.2-01 .. TC-2.2-03, `lab-1-dev` (Role `dev`) for TC-2.2-04.
`seed-long-memory.py` wrote 200 Operations Director notes of about 3,000 characters into
`agents/operations-director/memory/entries.jsonl`, the way `celestia memory add` writes one, so TC-2.2-03
could prove the 25,000-token cap. The config is deliberately missing, so the runner serves the socket with
health problem `config` and publishes nothing.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job of
the User's repo.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.2-01 three Diary entries appended, one decision refused | PASS | `evidence/tc-2201-journal.json`, `evidence/tc-2201-decision.json`, `evidence/tc-2201-lesson.json`, `evidence/tc-2201-no-reason.json`, `evidence/tc-2201-po-diary.jsonl` |
| TC-2.2-02 two notes added, one retired, retirement appends | PASS | `evidence/tc-2202-add-1.json`, `evidence/tc-2202-add-2.json`, `evidence/tc-2202-retire.json`, `evidence/tc-2202-retire-unknown.json`, `evidence/tc-2202-po-memory.jsonl`, `evidence/tc-2202-note-id.txt` |
| TC-2.2-03 active Memory newest first, long Memory capped | PASS | `evidence/tc-2203-list-po.json`, `evidence/tc-2203-list-cap.json` |
| TC-2.2-04 a Lab Agent writes under its Lab folder | PASS | `evidence/tc-2204-diary.json`, `evidence/tc-2204-memory.json`, `evidence/tc-2204-list.json`, `evidence/tc-2204-lab-diary.jsonl`, `evidence/tc-2204-lab-memory.jsonl` |
| TC-2.2-05 the seven Role skills read the Memory third | PASS | `evidence/tc-2205-boot-order.txt`, `evidence/tc-2205-render-check.txt` |

## TC-2.2-01 — steps observed

1. `diary add --entry journal` answered `{"record_id": "01a1945a-b5cd-73dc-9411-345edb844de1"}`, exit 0; the
   `decision` and the `lesson` answered their own ids, exit 0.
2. `agents/po/diary/entries.jsonl` held three lines: `diary.journal`, `diary.decision` (with `reason` and
   `story_id` `2-2`) and `diary.lesson` (with `refs`); every line's `agent` is `po`, the bound fixed id.
3. `diary add --entry decision` without `--reason` answered
   `{"status": "invalid", "code": "CF101", "message": "'reason' is a required property; fix the named field and call again"}`,
   exit 2, and wrote no line: four calls, three records.

## TC-2.2-02 — steps observed

1. Two `memory add` calls answered their record ids and exit 0; the log held two `memory.added` lines.
2. `memory retire` of the first note answered exit 0; the log then held a third line, `memory.retired`, with
   `retires` equal to that note's id and the reason text. The note's own line stayed unchanged, so retiring
   appends and never deletes.
3. `memory retire` of `0199a6f0-9999-7000-8000-000000000999`, an id the log does not hold, answered exit 0 and
   wrote its `memory.retired` line; the reader ignores it.

## TC-2.2-03 — steps observed

1. `memory list` as `po` answered one entry of four keys, topic `boot order`: the second note. The retirement
   of the first note removed it from the answer and the log kept both lines.
2. `memory list` as `operations-director` over 200 notes of about 3,000 characters answered 23 entries,
   `long note 200` first and `long note 178` last, in 71,945 characters of JSON — about 23,982 tokens by the
   documented three-characters-per-token estimate — with
   `Stopped at the 25,000-token cap: returned the newest 23 of 200 notes`. Exit 0: the cut is an answer.

## TC-2.2-04 — steps observed

1. A shell registered as `lab-1-dev` with Role `dev` added one Diary entry and one Memory note, both exit 0.
2. The two files are `labs/lab-1/agents/lab-1-dev/diary/entries.jsonl` and
   `labs/lab-1/agents/lab-1-dev/memory/entries.jsonl`; `find` under `agents/` found no `lab-1-dev` file, so a
   Lab Agent never writes the shared folder D25 keeps for shared Agents.
3. `memory list` as `lab-1-dev` read the same file back: one entry, topic `test database`.

## TC-2.2-05 — steps observed

1. All seven Role skills name `celestia memory list` in step 3 of the boot section, and the four boot reads
   keep the order Handover Note, Agent Memory, User Priorities, Blueprint terms (AD-1).
2. `tools/render_agent_commands.py --check` printed nothing and exited 0: the generated command block is the
   renderer's, and each Role's list holds `memory list`.

## Teardown

The runner was stopped with `SIGTERM` and the scratch home `/tmp/cfuat-22` was removed. No tmux server, no
launchd job and no file of the User's repo was touched.
