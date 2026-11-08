#!/bin/bash
# TC-7.7-01. Every bash block is copied verbatim from the case file; each prose verify command follows
# the block it checks, and its printed value stays in the run log.
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-08-04
cd "$PROJECT_ROOT" || exit 1
set -u

echo "===== PRECONDITION ====="
test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo "harness_exit=$?"
test ! -e /tmp/cfuat-37; echo "no_scratch_exit=$?"

echo "===== GIVEN (fresh harness) ====="
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7701-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7701-harness.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"

echo "===== WHEN (Operations Director writes one Factory Wiki page) ====="
cat > "$RUN_DIR/evidence/tc-7701-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:runbook-publish", "wiki": "factory",
 "page": "testing/publish.md", "text": "# Publish runbook\n\nThe runner publishes this page to docs/wiki.",
 "log_line": "testing/publish: new page the publish case writes"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/tc-7701-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7701-write-request.json" \
    > "$RUN_DIR/evidence/tc-7701-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7701-od-session.txt" 2>&1
printf '%s\n' "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7701-standin.txt"
: > "$RUN_DIR/evidence/tc-7701-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7701-write.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7701-write.json"

echo "===== THEN (digest and one PR to staging) ====="
EMPTY_DIGEST=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
for _ in $(seq 1 150); do
  PUBLISHED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("digest") or "")' \
    "$FACTORY_HOME/registry/wiki-publish.json" 2>/dev/null || true)
  test -n "$PUBLISHED" && test "$PUBLISHED" != "$EMPTY_DIGEST" && break
  sleep 1
done
python3 - "$FACTORY_HOME/registry/wiki-publish.json" "$UAT_GH_STATE" "$UAT_GH_LOG" \
  > "$RUN_DIR/evidence/tc-7701-publish.txt" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
gh = json.load(open(sys.argv[2]))
calls = [json.loads(line) for line in open(sys.argv[3])]
creates = [call for call in calls if call["argv"][:2] == ["pr", "create"]]
print("digest_len", len(state.get("digest") or ""))
print("pending", "pending" in state)
print("creates", len(creates))
if creates:
    argv = creates[-1]["argv"]
    print("head", argv[argv.index("--head") + 1])
    print("base", argv[argv.index("--base") + 1])
    print("title", argv[argv.index("--title") + 1])
    print("body", creates[-1]["stdin"].replace("\n", "\\n"))
prs = gh.get("prs") or []
print("pr_head", prs[-1]["head"] if prs else "none")
print("pr_base", prs[-1]["base"] if prs else "none")
PY
cat "$RUN_DIR/evidence/tc-7701-publish.txt"

echo "===== THEN (factory/graded at the head) ====="
python3 - "$UAT_GH_STATE" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7701-check.txt" <<'PY'
import json, sys
gh = json.load(open(sys.argv[1]))
calls = [json.loads(line) for line in open(sys.argv[2])]
checks = [json.loads(call["stdin"]) for call in calls
          if call["argv"][:2] == ["api", "repos/acme/uat37/check-runs"] and "--method" in call["argv"]]
print("checks", len(checks))
if checks:
    check = checks[-1]
    print("name", check["name"])
    print("conclusion", check["conclusion"])
    print("head_sha_len", len(check["head_sha"]))
    print("external_id", check["external_id"])
    print("key_sha_matches_head", (check["external_id"] or "").rsplit(":", 1)[-1] == check["head_sha"])
print("head", (gh.get("prs") or [{}])[-1].get("head", "none"))
PY
cat "$RUN_DIR/evidence/tc-7701-check.txt"

echo "===== THEN (squash merge and the page on staging) ====="
python3 - "$UAT_GH_STATE" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7701-merge.txt" <<'PY'
import json, sys
gh = json.load(open(sys.argv[1]))
calls = [json.loads(line) for line in open(sys.argv[2])]
merges = [call["argv"] for call in calls if call["argv"][:2] == ["pr", "merge"]]
print("merges", len(merges))
if merges:
    argv = merges[-1]
    print("squash", "--squash" in argv)
    print("match_head", "--match-head-commit" in argv)
    print("subject", argv[argv.index("--subject") + 1] if "--subject" in argv else "none")
print("merged_state", (gh.get("pr") or {}).get("state", "none"))
PY
cat "$RUN_DIR/evidence/tc-7701-merge.txt"
STAGING_TREE=$(git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging)
printf '%s\n' "$STAGING_TREE" > "$RUN_DIR/evidence/tc-7701-staging-tree.txt"
grep -c '^docs/wiki/testing/publish.md$' "$RUN_DIR/evidence/tc-7701-staging-tree.txt"
grep -c '^labs/' "$RUN_DIR/evidence/tc-7701-staging-tree.txt" || true
git --git-dir "$UAT_ORIGIN" show staging:docs/wiki/testing/publish.md \
  > "$RUN_DIR/evidence/tc-7701-staging-page.md" 2>&1 || true

echo "===== THEN (a second loop opens no second PR) ====="
BEFORE=$(grep -c '"pr", "create"' "$UAT_GH_LOG")
sleep 70
AFTER=$(grep -c '"pr", "create"' "$UAT_GH_LOG")
printf 'creates_before=%s creates_after=%s\n' "$BEFORE" "$AFTER" \
  > "$RUN_DIR/evidence/tc-7701-no-second-publish.txt"
cat "$RUN_DIR/evidence/tc-7701-no-second-publish.txt"

echo "===== CLEANUP ====="
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/tc-7701-cleanup.txt" 2>&1 || true
kill "$(cat "$RUN_DIR/evidence/tc-7701-standin.txt")" 2>/dev/null || true
echo cleanup_done
