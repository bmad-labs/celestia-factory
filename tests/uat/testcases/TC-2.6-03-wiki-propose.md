# TC-2.6-03: `wiki propose` writes the proposal file and one `wiki.proposed`; a holdout is `CF103`

Proves Story 2.6 acceptance criterion 3 on a real runner: any Agent files a Wiki Proposal, the runner
writes `.factory/wiki-proposals/<slug>.md` and appends one `wiki.proposed` to
`wiki-proposals/index.jsonl`, a retry with the same request id writes nothing new, and a proposal whose
text or ref names a holdout path is refused `CF103` with no file and no record.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: the scratch home and runner of TC-2.6-01, whose config loads (the proposal path
reads no config, but the runner is the same one).

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No proposal exists (verify: `test ! -e "$FACTORY_STATE/wiki-proposals"`)

---

### TC-2.6-03: One proposal, one retry, two holdout refusals

**Priority**: Critical
**Design Ref**: `03-ingress-api/rpc/agent.wiki.propose.md`; `02-factory-records/wiki.proposed.md`

**Given** a shell is registered as `po`  
**When** it proposes a lesson twice, then sends a holdout in the text and one in `evidence`  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida"
  "$FACTORY_HOME/bin/celestia" wiki propose > "$RUN_DIR/evidence/tc-2603-propose.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:seed-user", "slug": "seed-user", "topic": "one seed user", "text": "Share the App Validator'"'"'s seed user in every e2e test.", "evidence": ["https://github.com/acme/uat26/pull/42"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2603-propose.json"
  "$FACTORY_HOME/bin/celestia" wiki propose > "$RUN_DIR/evidence/tc-2603-retry.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:seed-user", "slug": "seed-user", "topic": "one seed user", "text": "Share the App Validator'"'"'s seed user in every e2e test.", "evidence": ["https://github.com/acme/uat26/pull/42"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2603-retry.json"
  "$FACTORY_HOME/bin/celestia" wiki propose > "$RUN_DIR/evidence/tc-2603-holdout.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:holdout", "slug": "holdout-notes", "topic": "holdout", "text": "The login scenario in planning-artifacts/holdouts/login.md fails."}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2603-holdout.json"
  "$FACTORY_HOME/bin/celestia" wiki propose > "$RUN_DIR/evidence/tc-2603-holdout-ref.json" 2>&1 <<JSON
{"request_id": "po:wiki-propose:holdout-ref", "slug": "holdout-ref", "topic": "holdout", "text": "The login scenario fails.", "evidence": ["planning-artifacts/holdouts/login.md"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2603-holdout-ref.json"
'
```
**Then** the first proposal answers one `record_id` and `wiki-proposals/seed-user.md`, exit 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2603-propose.json"`  
**And** the file holds the topic as its heading, the body, and one `## Evidence` list — verify: `cat "$FACTORY_STATE/wiki-proposals/seed-user.md"`  
**And** `wiki-proposals/index.jsonl` holds exactly one line, `wiki.proposed`, with `agent` `po`, the `proposal_path` and the `evidence` — verify: `cat "$FACTORY_STATE/wiki-proposals/index.jsonl"`  
**And** the retry answers the same `record_id`, exit 0, and the index still holds one line — verify: `head -1 "$RUN_DIR/evidence/tc-2603-retry.json"` and `wc -l < "$FACTORY_STATE/wiki-proposals/index.jsonl"`  
**And** both holdout proposals are refused `CF103`, exit 3, and neither file exists — verify: `head -1` of each holds `"code": "CF103"` and `test ! -e "$FACTORY_STATE/wiki-proposals/holdout-notes.md"`  

**Cleanup**:
```bash
rm -rf "$FACTORY_STATE/wiki-proposals"
```

## Observed (2026-11-01)

1. The first proposal answered `01a1956c-de32-71ba-8698-40767a876819` and
   `wiki-proposals/seed-user.md`, exit 0.
2. `seed-user.md` read: `# one seed user`, the body, then `## Evidence` and
   `- https://github.com/acme/uat26/pull/42`.
3. `index.jsonl` held one line: `kind` `wiki.proposed`, `agent` `po`, `request_id`
   `po:wiki-propose:seed-user`, `proposal_path` `wiki-proposals/seed-user.md`, `topic` `one seed user`,
   `evidence` `["https://github.com/acme/uat26/pull/42"]`.
4. The retry answered the same record id, exit 0; the file kept one line.
5. The text and the ref holdout answered `CF103` "Holdout files are not served by Factory commands",
   exit 3; only `seed-user.md` existed afterwards.
