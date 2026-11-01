# TC-2.6-05: The other two evidence kinds need GitHub: an issue the User filed, a merged PR that passed

Proves Story 2.6 acceptance criterion 4 for the two kinds that need GitHub: a lesson that names an issue
the User filed is written, an issue the Factory bot filed is refused `CF101`, an open PR is refused, a
merged PR with a failing check is refused, and a merged PR with every check passing is written. The
runner's three reads are proven by the stand-in `gh` log.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-19`).

**Host / environment**: the scratch home and runner of TC-2.6-01, with a stand-in `gh` first on `PATH`
that answers `gh pr view`, `gh issue view --json author` and the check-runs call from
`/tmp/cfuat-26/gh-state.json`, and logs every call to `$RUN_DIR/evidence/gh-calls.jsonl`. The config's
`user_github_login` is `octocat`.

## Preconditions

- [ ] The runner answers on `$FACTORY_HOME/registry/runner.sock` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] The stand-in GitHub holds the three PRs and the two authors (verify: `grep -c '"42"' /tmp/cfuat-26/gh-state.json` is at least `1`)

---

### TC-2.6-05: Two issue authors and three PR states

**Priority**: Critical
**Design Ref**: PRD FR-22 "an issue the User filed, or a merged PR that passed all checks"; `04-egress-api/github.md` "Read PR", "CI results by SHA"

**Given** a shell is registered as `lab-1-dev`  
**When** it writes five lessons, one link each  
```bash
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  C="$FACTORY_HOME/bin/celestia"; E="$RUN_DIR/evidence"
  "$C" wiki write > "$E/tc-2605-user-issue.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-issue", "wiki": "lab-1", "page": "testing/issue.md", "text": "## Lesson\n\nShare one seed user (https://github.com/acme/uat26/issues/57).\n", "log_line": "testing/issue: the User'"'"'s issue"}
JSON
  echo "exit=$?" >> "$E/tc-2605-user-issue.json"
  "$C" wiki write > "$E/tc-2605-bot-issue.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-bot-issue", "wiki": "lab-1", "page": "testing/bot.md", "text": "## Lesson\n\nShare one seed user (https://github.com/acme/uat26/issues/58).\n", "log_line": "testing/bot: the bot issue"}
JSON
  echo "exit=$?" >> "$E/tc-2605-bot-issue.json"
  "$C" wiki write > "$E/tc-2605-open-pr.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-open-pr", "wiki": "lab-1", "page": "testing/open-pr.md", "text": "## Lesson\n\nShare one seed user (https://github.com/acme/uat26/pull/43).\n", "log_line": "testing/open-pr: open"}
JSON
  echo "exit=$?" >> "$E/tc-2605-open-pr.json"
  "$C" wiki write > "$E/tc-2605-merged-pr.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-merged-pr", "wiki": "lab-1", "page": "testing/merged-pr.md", "text": "## Lesson\n\nShare one seed user (https://github.com/acme/uat26/pull/42).\n", "log_line": "testing/merged-pr: merged and green"}
JSON
  echo "exit=$?" >> "$E/tc-2605-merged-pr.json"
  "$C" wiki write > "$E/tc-2605-failed-checks.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:lesson-failed", "wiki": "lab-1", "page": "testing/failed.md", "text": "## Lesson\n\nShare one seed user (https://github.com/acme/uat26/pull/44).\n", "log_line": "testing/failed: red"}
JSON
  echo "exit=$?" >> "$E/tc-2605-failed-checks.json"
'
```
**Then** the issue `octocat` filed is accepted, exit 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2605-user-issue.json"`  
**And** the issue the bot filed is refused `CF101` naming the URL and "not an issue the User filed", exit 2, and `testing/bot.md` does not exist — verify: `head -1 "$RUN_DIR/evidence/tc-2605-bot-issue.json"`  
**And** the open PR is refused `CF101` "not a merged PR that passed all checks", exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2605-open-pr.json"`  
**And** the merged PR with a failing check is refused the same way, exit 2 — verify: `head -1 "$RUN_DIR/evidence/tc-2605-failed-checks.json"`  
**And** the merged PR with every check passing is accepted, exit 0 — verify: `head -1 "$RUN_DIR/evidence/tc-2605-merged-pr.json"`  
**And** the runner read each PR and its checks once and never another repo — verify: `cat "$RUN_DIR/evidence/gh-calls.jsonl"`  

**Cleanup**:
```bash
rm -f "$FACTORY_STATE/labs/lab-1/wiki/testing/issue.md" "$FACTORY_STATE/labs/lab-1/wiki/testing/merged-pr.md"
```

## Observed (2026-11-01)

1. Issue 57 (`octocat`) was accepted: `labs/lab-1/wiki/testing/issue.md`, exit 0.
2. Issue 58 (`celestia-factory[bot]`) answered `CF101` "text: the lesson "Lesson" names
   https://github.com/acme/uat26/issues/58, which is not an issue the User filed", exit 2.
3. PR 43 (`OPEN`) answered `CF101` "… is not a merged PR that passed all checks", exit 2.
4. PR 44 (merged, one failing check) answered the same refusal, exit 2.
5. PR 42 (merged, one successful check) was accepted: `labs/lab-1/wiki/testing/merged-pr.md`, exit 0.
6. The `gh` log held, in order: `issue view 57 --json author`, `issue view 58 --json author`,
   `pr view 43 --json number,url,headRefOid,state,mergedAt`, `pr view 42 …`, `api
   repos/acme/uat26/commits/abc123/check-runs --paginate`, `pr view 44 …`, `api
   repos/acme/uat26/commits/012abc/check-runs --paginate` — each with `--repo acme/uat26` where `gh`
   takes one, no other repo, no write.
