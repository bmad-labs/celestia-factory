# TC-2.7-01: Every end reason has one notice that names the reason and the three writes

Proves Story 2.7 acceptance criterion 1: every cause in `shutdown_notice.py` has its own line, the line
names the cause and the three writes, and a real stop sends exactly one notice per session carrying the
stop line.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-20`).

**Host / environment**: a scratch Factory home `/tmp/cfuat-27/home`, served by the real `runner_app.py`
(`--repo acme/uat27`) from a scratch copy of `runtime/` whose `config/` loads and whose
`AppTokenOnFirstUse` answers a stand-in token. The rule test runs from the checkout. The case shell
registers itself as `po` with `write-session.py`; `call.py` sends `control.stop`, and it is sent by the run
shell, because `control.stop` is a User command and a registered shell is refused `CF201`. The runner runs
with no `tmux` and no `claude` on its PATH, so the tick keeps the stand-in session. No GitHub, no keychain,
no product repo, no launchd job.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The CLI shim exists (verify: `test -x "$FACTORY_HOME/bin/celestia"`)
- [ ] No stop is in progress (verify: the record's `stopping` is `false`, or `stop.json` is absent)

---

### TC-2.7-01: Six causes, one line each, one live stop

**Priority**: Critical
**Design Ref**: `epics.md` Story 2.7; `03-ingress-api/rpc/agent.final-save.md` "Description"; `02-factory-records/inbox.item.md` "Runner notice"; `01-project-structure/configuration.md` "Final save timeout"

**Given** the rule table and one registered `po` session  
**When** `shutdown_notice` runs for every cause, and a stop is sent  
```bash
sh -c '
  cd "$PROJECT_ROOT"
  uv run --no-project --with pytest --with jsonschema pytest -q \
    runtime/celestia/shared/domain/rules/test_shutdown_notice.py \
    > "$RUN_DIR/evidence/tc-2701-rule.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2701-rule.txt"
'
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida" > /dev/null
  sleep 10
  E="$RUN_DIR/evidence"; C="$FACTORY_HOME/bin/celestia"
  cp "$FACTORY_STATE/agents/po/inbox.jsonl" "$E/tc-2701-inbox.jsonl"
  python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2701-notice.txt" 2>&1
  "$C" diary add > "$E/tc-2701-diary.json" 2>&1 <<JSON
{"request_id": "po:diary:tc2701", "entry": "journal", "text": "Final save before the stop: the Lab Wikis carry the seed-user lesson."}
JSON
  "$C" memory add > "$E/tc-2701-memory.json" 2>&1 <<JSON
{"request_id": "po:memory:tc2701", "topic": "seed user", "text": "One seed user serves every test, so the Lab Wikis agree."}
JSON
  "$C" wiki propose > "$E/tc-2701-propose.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:tc2701", "slug": "final-save", "topic": "save before the stop", "text": "A shutdown notice is the last chance to write the Diary, the Agent Memory and a Wiki Proposal."}
JSON
  "$C" final-save > "$E/tc-2701-final-save.json" 2>&1 <<JSON
{"request_id": "po:final-save:tc2701"}
JSON
' &
CASE_PID=$!
sleep 2
python3 "$RUN_DIR/call.py" control.stop > "$E/tc-2701-stop.json" 2>&1
wait "$CASE_PID"
python3 "$RUN_DIR/wait-phase.py" done po
python3 "$RUN_DIR/stop-times.py" "$FACTORY_HOME/registry/stop.json" > "$E/tc-2701-after.txt" 2>&1
```
**Then** the rule test passes for every cause — verify: `tail -1 "$RUN_DIR/evidence/tc-2701-rule.txt"` prints `exit=0` with ten passes  
**And** the live stop wrote exactly one notice for `po` — verify: `grep -c '"request_id":"runner:notice:stop:' "$RUN_DIR/evidence/tc-2701-inbox.jsonl"` prints `1`  
**And** that summary names the reason and the three writes — verify: the same file holds `The Factory is stopping. Write your Diary, Agent Memory and a Wiki Proposal, then run \`celestia final-save\`.`  
**And** the three writes and the call all answered `ok` — verify: every `tc-2701-*.json` holds `"code": "CF000"` and `exit=0`  
**And** the step waited for the save and then went on — verify: `"$RUN_DIR/evidence/tc-2701-notice.txt"` holds `phase=notice`, and `"$RUN_DIR/evidence/tc-2701-after.txt"` holds `phase=done` with a `final_save_at` and `stopping False`  

**Cleanup**: none; the case ends its own session.

## Observed (2026-11-01)

1. The rule test printed `10 passed` and `exit=0`.
2. `control.stop` answered `ok` and wrote one notice at `05:16:57`, with the summary `The Factory is
   stopping. Write your Diary, Agent Memory and a Wiki Proposal, then run \`celestia final-save\`.`; a
   `grep` for `runner:notice:stop:` found exactly one line.
3. The Diary, the Memory, the Wiki Proposal and the final save answered `CF000` with exit 0; the final
   save was written at `05:17:06`.
4. The step was `notice` before the writes (10 s between the notice and the signal), `term` one second
   after the save, at `05:17:07`, and `done` at `05:17:17`, when the stop finished.
