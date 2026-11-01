# TC-2.6-04: A lesson needs evidence, and a Decision Record is the one that works offline

Proves Story 2.6 acceptance criterion 4 for the first evidence kind: a lesson section with no link is
refused `CF101` naming the missing evidence, a link to a Decision Record nobody wrote is refused `CF101`
naming the link, and a lesson that names a real `decision.recorded` id is written.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: the scratch home and runner of TC-2.6-01. `seed.py` writes one
`decision.recorded` with id `01a19000-0000-7000-8000-000000000042` into the state worktree's
`.factory/decisions.jsonl`, before the runner starts; no GitHub call is needed for this kind.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The Decision Record exists (verify: `grep -c 01a19000-0000-7000-8000-000000000042 "$FACTORY_STATE/decisions.jsonl"` prints `1`)

---

### TC-2.6-04: No link, a dead id, then the real id

**Priority**: Critical
**Design Ref**: PRD FR-22 "A lesson is promoted only with evidence"; `03-ingress-api/rpc/agent.wiki.write.md` `CF101`

**Given** a shell is registered as `lab-1-dev`  
**When** it writes one lesson with no link, one that names a dead decision id, and one that names the seeded Decision Record  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  C="$FACTORY_HOME/bin/celestia"; E="$RUN_DIR/evidence"
  "$C" wiki write > "$E/tc-2604-no-evidence.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-none", "wiki": "lab-1", "page": "testing/lessons.md", "text": "## Lesson\n\nShare one seed user.\n", "log_line": "testing/lessons: no evidence"}
JSON
  echo "exit=$?" >> "$E/tc-2604-no-evidence.json"
  "$C" wiki write > "$E/tc-2604-dead-decision.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-dead", "wiki": "lab-1", "page": "testing/dead.md", "text": "## Lesson\n\nShare one seed user (decision 01a19000-0000-7000-8000-00000000dead).\n", "log_line": "testing/dead: a dead id"}
JSON
  echo "exit=$?" >> "$E/tc-2604-dead-decision.json"
  "$C" wiki write > "$E/tc-2604-decision.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-decision", "wiki": "lab-1", "page": "testing/lessons.md", "text": "## Lesson\n\nShare one seed user (decision 01a19000-0000-7000-8000-000000000042).\n", "log_line": "testing/lessons: the Decision Record"}
JSON
  echo "exit=$?" >> "$E/tc-2604-decision.json"
'
```
**Then** the lesson with no link is refused `CF101` naming `Lesson` and the three evidence kinds, exit 2, and `testing/lessons.md` does not exist — verify: `head -1 "$RUN_DIR/evidence/tc-2604-no-evidence.json"` and `test ! -e "$FACTORY_STATE/labs/lab-1/wiki/testing/lessons.md"`  
**And** the dead id is refused `CF101` naming the id and "not a Decision Record", exit 2, and `testing/dead.md` does not exist — verify: `head -1 "$RUN_DIR/evidence/tc-2604-dead-decision.json"`  
**And** the seeded id is accepted, exit 0, and the page holds the lesson and its link — verify: `head -1 "$RUN_DIR/evidence/tc-2604-decision.json"` and `cat "$FACTORY_STATE/labs/lab-1/wiki/testing/lessons.md"`  

**Cleanup**:
```bash
rm -f "$FACTORY_STATE/labs/lab-1/wiki/testing/lessons.md" "$FACTORY_STATE/labs/lab-1/wiki/testing/dead.md"
```

## Observed (2026-11-01)

1. No link: `CF101` "text: the lesson "Lesson" has no evidence; link a Decision Record id, an issue the
   User filed, or a merged PR that passed all checks", exit 2; no page was written.
2. Dead id: `CF101` "text: the lesson "Lesson" names 01a19000-0000-7000-8000-00000000dead, which is not a
   Decision Record", exit 2; no page was written.
3. The seeded id: `ok`, `labs/lab-1/wiki/testing/lessons.md`, exit 0; the page held the section with
   `(decision 01a19000-0000-7000-8000-000000000042)`.
