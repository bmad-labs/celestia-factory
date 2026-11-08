#!/bin/bash
# DIAGNOSTIC, not a case. It observes the two facts the two blocked Thens could not read: the empty
# digest a fresh home records on its first tick, and the published tree on staging after the real publish.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-03
cd "$PROJECT_ROOT" || exit 1
set -u
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"

echo "===== fresh harness ====="
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/diag-harness.txt" 2>&1
cat "$RUN_DIR/evidence/diag-harness.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"

echo "===== state as the harness leaves it, before any write ====="
cat "$FACTORY_HOME/registry/wiki-publish.json" > "$RUN_DIR/evidence/diag-state-before-write.json" 2>&1
cat "$RUN_DIR/evidence/diag-state-before-write.json"
python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("digest", d.get("digest")); print("empty_digest", d.get("digest")=="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")' \
  "$RUN_DIR/evidence/diag-state-before-write.json" > "$RUN_DIR/evidence/diag-empty-digest.txt" 2>&1
cat "$RUN_DIR/evidence/diag-empty-digest.txt"

echo "===== one Factory Wiki page ====="
cat > "$RUN_DIR/evidence/diag-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:diag-page", "wiki": "factory",
 "page": "testing/publish.md", "text": "# Publish runbook\n\nThe runner publishes this page to docs/wiki.",
 "log_line": "testing/publish: the diagnostic page"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/diag-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/diag-write-request.json" > "$RUN_DIR/evidence/diag-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/diag-od-session.txt" 2>&1
printf '%s\n' "$STANDIN_OD" > "$RUN_DIR/evidence/diag-standin.txt"
: > "$RUN_DIR/evidence/diag-go"
for _ in $(seq 1 60); do test -s "$RUN_DIR/evidence/diag-write.json" && break; sleep 1; done
cat "$RUN_DIR/evidence/diag-write.json"

echo "===== wait for the publish PR, not for any digest ====="
for _ in $(seq 1 200); do
  grep -q '"pr", "create"' "$UAT_GH_LOG" 2>/dev/null && break
  sleep 1
done
sleep 5
grep 'wiki/testing/publish.md' "$FACTORY_HOME/gate/state/.factory/wiki/index.md" \
  > "$RUN_DIR/evidence/diag-wiki-index.txt" 2>&1 || true
cat "$RUN_DIR/evidence/diag-wiki-index.txt"

echo "===== the publish state, PR, check, merge ====="
python3 - "$FACTORY_HOME/registry/wiki-publish.json" "$UAT_GH_STATE" "$UAT_GH_LOG" \
  > "$RUN_DIR/evidence/diag-publish.txt" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
gh = json.load(open(sys.argv[2]))
calls = [json.loads(line) for line in open(sys.argv[3])]
creates = [call for call in calls if call["argv"][:2] == ["pr", "create"]]
checks = [json.loads(call["stdin"]) for call in calls
          if call["argv"][:2] == ["api", "repos/acme/uat37/check-runs"] and "--method" in call["argv"]]
merges = [call["argv"] for call in calls if call["argv"][:2] == ["pr", "merge"]]
print("digest", state.get("digest"))
print("digest_len", len(state.get("digest") or ""))
print("pending", "pending" in state)
print("creates", len(creates))
if creates:
    argv = creates[-1]["argv"]
    print("head", argv[argv.index("--head") + 1])
    print("base", argv[argv.index("--base") + 1])
    print("title", argv[argv.index("--title") + 1])
    print("body", creates[-1]["stdin"].replace("\n", "\\n"))
print("checks", len(checks))
if checks:
    print("check_name", checks[-1]["name"])
    print("check_conclusion", checks[-1]["conclusion"])
    print("check_external_id", checks[-1]["external_id"])
    print("check_head_len", len(checks[-1]["head_sha"]))
    print("key_sha_matches_head", (checks[-1]["external_id"] or "").rsplit(":", 1)[-1] == checks[-1]["head_sha"])
print("merges", len(merges))
if merges:
    print("squash", "--squash" in merges[-1])
    print("match_head", "--match-head-commit" in merges[-1])
    print("subject", merges[-1][merges[-1].index("--subject") + 1])
print("merged_state", (gh.get("pr") or {}).get("state", "none"))
PY
cat "$RUN_DIR/evidence/diag-publish.txt"

echo "===== staging after the merge ====="
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging > "$RUN_DIR/evidence/diag-staging-tree.txt"
grep -c '^docs/wiki/testing/publish.md$' "$RUN_DIR/evidence/diag-staging-tree.txt" || true
grep -c '^labs/' "$RUN_DIR/evidence/diag-staging-tree.txt" || true
git --git-dir "$UAT_ORIGIN" show staging:docs/wiki/testing/publish.md > "$RUN_DIR/evidence/diag-staging-page.md" 2>&1
cat "$RUN_DIR/evidence/diag-staging-page.md"

echo "===== cleanup ====="
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/diag-cleanup.txt" 2>&1 || true
kill "$(cat "$RUN_DIR/evidence/diag-standin.txt")" 2>/dev/null || true
echo cleanup_done
