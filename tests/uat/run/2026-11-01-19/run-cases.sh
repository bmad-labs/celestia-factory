#!/bin/sh
# Run every Story 2.6 UAT case against the scratch runner, one case after another.
# Each case writes its own evidence file; a case that fails keeps the state for the report.
set -u
. "$(dirname "$0")/env.sh"
C="$FACTORY_HOME/bin/celestia"
E="$RUN_DIR/evidence"

# TC-2.6-01: a Lab write creates, replaces, archives, logs and lists.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  C="$FACTORY_HOME/bin/celestia"; E="$RUN_DIR/evidence"
  "$C" wiki write > "$E/tc-2601-first.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:seed-user", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nOne seed user serves every test.\n", "log_line": "testing/seed-user: why tests share one seed user"}
JSON
  echo "exit=$?" >> "$E/tc-2601-first.json"
  "$C" wiki write > "$E/tc-2601-second.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:notes", "wiki": "lab-1", "page": "notes.md", "text": "# Notes\n\nSecond page.\n", "log_line": "notes: a second page"}
JSON
  echo "exit=$?" >> "$E/tc-2601-second.json"
  "$C" wiki write > "$E/tc-2601-replace.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:seed-user-2", "wiki": "lab-1", "page": "testing/seed-user.md", "text": "# Seed user\n\nOne seed user serves every test and every e2e run.\n", "log_line": "testing/seed-user: the e2e run shares it too"}
JSON
  echo "exit=$?" >> "$E/tc-2601-replace.json"
'
cp "$FACTORY_STATE/labs/lab-1/wiki/index.md" "$E/tc-2601-index.md"
cp "$FACTORY_STATE/labs/lab-1/wiki/log.md" "$E/tc-2601-log.md"
cp "$FACTORY_STATE/labs/lab-1/wiki/testing/seed-user.md" "$E/tc-2601-page.md"
find "$FACTORY_STATE/labs/lab-1/wiki/archive" -name "seed-user.*.md" -exec cp {} "$E/tc-2601-archive.md" \;

# TC-2.6-02: the Role and the page refusals, and the Factory Wiki.
sh -c '
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-1-dev dev "Lab One Dev"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-own.json" 2>&1 <<JSON
{"request_id": "lab-1-dev:wiki:refusal-baseline", "wiki": "lab-1", "page": "testing/baseline.md", "text": "# Baseline\n\nA page the refused writes leave alone.\n", "log_line": "testing/baseline: the baseline page"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-own.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" lab-2-dev dev "Lab Two Dev"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-other-lab.json" 2>&1 <<JSON
{"request_id": "lab-2-dev:wiki:baseline", "wiki": "lab-1", "page": "testing/baseline.md", "text": "# Baseline\n", "log_line": "testing/baseline: other lab"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-other-lab.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" po po "Nahida"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-po.json" 2>&1 <<JSON
{"request_id": "po:wiki:lab-1", "wiki": "lab-1", "page": "x.md", "text": "# X\n", "log_line": "x"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-po.json"
  SESSION_PID=$$ python3 "$RUN_DIR/write-session.py" delivery-manager delivery-manager "Domain Keeper"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-factory.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:factory-x", "wiki": "factory", "page": "testing/x.md", "text": "# X\n", "log_line": "testing/x: new"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-factory.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-absolute.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:absolute", "wiki": "lab-1", "page": "/etc/hosts.md", "text": "# X\n", "log_line": "absolute"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-absolute.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-dotted.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:dotted", "wiki": "lab-1", "page": "../outside.md", "text": "# X\n", "log_line": "dotted"}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-dotted.json"
  "$FACTORY_HOME/bin/celestia" wiki write > "$RUN_DIR/evidence/tc-2602-closes.json" 2>&1 <<JSON
{"request_id": "delivery-manager:wiki:closes", "wiki": "lab-1", "page": "closed.md", "text": "# X\n", "log_line": "closes", "closes": ["01a19000-0000-7000-8000-000000000042"]}
JSON
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2602-closes.json"
'

# TC-2.6-03: the proposal file, its record, the retry and the holdout refusal.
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
cp "$FACTORY_STATE/wiki-proposals/seed-user.md" "$E/tc-2603-proposal.md"
cp "$FACTORY_STATE/wiki-proposals/index.jsonl" "$E/tc-2603-index.jsonl"

# TC-2.6-04: a lesson needs evidence, and the Decision Record is the one that works offline.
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
cp "$FACTORY_STATE/labs/lab-1/wiki/testing/lessons.md" "$E/tc-2604-lessons.md"

# TC-2.6-05: the issue and the merged PR, with the checks the stand-in GitHub answers.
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

# TC-2.6-06: the Role skills and the renderer.
sh -c '
  cd "$PROJECT_ROOT"
  for skill in factory-po factory-architect factory-review-lead factory-operations-director factory-dev factory-validator factory-delivery-manager; do
    echo "== $skill"
    sed -n "/^## Wiki$/,/^## Commit trailers$/p" "skills/$skill/SKILL.md"
  done > "$RUN_DIR/evidence/tc-2606-skills.txt" 2>&1
  uv run --no-project tools/render_agent_commands.py --check > "$RUN_DIR/evidence/tc-2606-render.txt" 2>&1
  echo "exit=$?" >> "$RUN_DIR/evidence/tc-2606-render.txt"
'
echo "cases done"
