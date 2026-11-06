#!/bin/bash
# TC-6.3-04-the-override-ships-and-a-conflict-asks-for-a-rerun.md: its fenced bash blocks and every verify command, in file order, verbatim.
# The only shell lines that are not the case's are the top PATH (the guest's non-interactive PATH has no Homebrew)
# and the RUN_DIR/PROJECT_ROOT prefix the case assumes the test plan exports.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-04/tc-6304
mkdir -p "$RUN_DIR/evidence"

# --- line 36: case bash block
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-6304-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-6304-harness.txt"
TARGET=/tmp/cfuat-37/product-6304
mkdir -p "$TARGET"
(cd "$TARGET" && node "$PROJECT_ROOT/installer/cli.mjs" install --stack other) \
  > "$RUN_DIR/evidence/tc-6304-install.txt" 2>&1
echo "install_exit=$?" >> "$RUN_DIR/evidence/tc-6304-install.txt"
cat "$RUN_DIR/evidence/tc-6304-install.txt"
TARGET_PHYSICAL=$(cd "$TARGET" && pwd -P)
printf '%s' "$TARGET_PHYSICAL" > "$RUN_DIR/evidence/tc-6304-target.txt"
echo "block_exit=$?"

# --- line 51: verify 1
echo "--- verify 1, case line 51"
set -x
grep -c '^install_exit=0$' "$RUN_DIR/evidence/tc-6304-install.txt"
echo "verify_exit=$?"
set +x

# --- line 52: verify 2
echo "--- verify 2, case line 52"
set -x
test -f "$TARGET_PHYSICAL/_bmad/custom/bmad-retrospective.toml"; echo $?
echo "verify_exit=$?"
set +x

# --- line 55: case bash block
export RUN_DIR
TARGET=$(cat "$RUN_DIR/evidence/tc-6304-target.txt")
diff -q "$PROJECT_ROOT/bmad-custom/bmad-retrospective.toml" \
  "$TARGET/_bmad/custom/bmad-retrospective.toml" > "$RUN_DIR/evidence/tc-6304-diff.txt" 2>&1
echo "diff_exit=$?" >> "$RUN_DIR/evidence/tc-6304-diff.txt"
# A product's `_bmad/` comes from the BMAD installer; the resolved leg needs BMAD's own scripts and config.
mkdir -p "$TARGET/_bmad" "$TARGET/.claude/skills"
cp -R "$PROJECT_ROOT/_bmad/scripts" "$TARGET/_bmad/scripts"
cp "$PROJECT_ROOT/_bmad/config.toml" "$TARGET/_bmad/config.toml"
cp -R "$PROJECT_ROOT/.claude/skills/bmad-retrospective" "$TARGET/.claude/skills/"
uv run --no-project "$TARGET/_bmad/scripts/resolve_customization.py" \
  --project-root "$TARGET" --skill "$TARGET/.claude/skills/bmad-retrospective" --key workflow \
  > "$RUN_DIR/evidence/tc-6304-workflow.json" 2>&1
python3 - "$RUN_DIR/evidence/tc-6304-workflow.json" > "$RUN_DIR/evidence/tc-6304-facts.txt" <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
facts = document["workflow"]["persistent_facts"]
print("facts", len(facts))
print("story-id", any("by the Factory Story id" in fact for fact in facts))
print("subject", any("`6-3: retrospectives run at the end of each work unit (#412)`" in fact for fact in facts))
PY
cat "$RUN_DIR/evidence/tc-6304-diff.txt" "$RUN_DIR/evidence/tc-6304-facts.txt"
echo "block_exit=$?"

# --- line 79: verify 3
echo "--- verify 3, case line 79"
set -x
grep -c '^diff_exit=0$' "$RUN_DIR/evidence/tc-6304-diff.txt"
echo "verify_exit=$?"
set +x

# --- line 80: verify 4
echo "--- verify 4, case line 80"
set -x
grep -c '^facts 1$' "$RUN_DIR/evidence/tc-6304-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 81: verify 5
echo "--- verify 5, case line 81"
set -x
grep -c '^story-id True$' "$RUN_DIR/evidence/tc-6304-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 82: verify 6
echo "--- verify 6, case line 82"
set -x
grep -c '^subject True$' "$RUN_DIR/evidence/tc-6304-facts.txt"
echo "verify_exit=$?"
set +x

# --- line 85: case bash block
export RUN_DIR
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
SCRATCH=/tmp/cfuat-37/scratch-6304
git clone -q "$UAT_ORIGIN" "$SCRATCH"
git -C "$SCRATCH" config user.name UAT
git -C "$SCRATCH" config user.email uat@example.com
git -C "$SCRATCH" checkout -q -b retro/epic-6 origin/staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
printf '# Epic 6 retrospective\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
printf 'last_updated: 11-07-2026 10:00\ndevelopment_status:\n  epic-6-retrospective: done\n' \
  > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
git -C "$SCRATCH" push -q origin retro/epic-6
PR_SHA=$(git -C "$SCRATCH" rev-parse HEAD)
git -C "$SCRATCH" checkout -q staging
mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
cat > "$SCRATCH/.ai-aftifacts/implementation-artifacts/factory-plan.yaml" <<'YAML'
version: 1
work_units:
  - id: epic-6
    flow: project
    path: .ai-aftifacts/planning-artifacts/epics.md
    reason: The unit whose retrospective this PR carries.
    approved_by: 0199a6f0-0634-7000-8000-000000000002
stories:
  - id: 6-1
    unit: epic-6
    title: The unit's only Story
    kind: feature
    depends_on: []
    touches: ["src/**"]
    blueprint_refs:
      - doc: .ai-aftifacts/planning-artifacts/prds/prd-shop/prd.md
        anchor: story-6-1
        sha256: 9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e
YAML
git -C "$SCRATCH" add --all
git -C "$SCRATCH" commit -q -m "plan: a Plan PR lands after the retro branch point"
git -C "$SCRATCH" push -q origin staging
python3 - "$FACTORY" "$UAT_GH_STATE" "$PR_SHA" <<'PY'
import json, pathlib, sys
factory, gh_state, sha = (pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3])
verdict = factory / "reviews/51" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": "0199a6f0-0634-7000-8000-000000000001", "time": "2026-11-07T10:00:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": "review-lead:verdict:51:6304",
    "pr": 51, "sha": sha, "verdict": "approve",
    "review_url": "https://github.com/acme/uat37/pull/51#pullrequestreview-6304",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": 51, "url": "https://github.com/acme/uat37/pull/51", "headRefOid": sha,
               "headRefName": "retro/epic-6", "baseRefName": "staging", "state": "OPEN",
               "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
PY
for path in "reviews/51/$PR_SHA.json"; do
  grep -qx "$path" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "$path" >> "$FACTORY_HOME/registry/write-journal.txt"
done
"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/tc-6304-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/tc-6304-dm-session.txt" 2>&1
celestia request <<JSON > "$RUN_DIR/evidence/tc-6304-merge.json" 2>&1
{"request_id": "delivery-manager:request:merge:51:${PR_SHA:0:12}:retro", "action": "merge", "pr": 51, "sha": "$PR_SHA", "work_unit": "epic-6"}
JSON
sleep 5
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/tc-6304-conflict.txt" <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
refused = [row for row in rows if row.get("kind") == "request.refused"][-1]
print("code", refused["code"])
print("rerun", "re-run `bmad-retrospective` on the new `staging`" in refused["message"])
print("merges", len(json.loads(gh_state.read_text(encoding="utf-8"))["merges"]))
PY
cat "$RUN_DIR/evidence/tc-6304-restart.txt" "$RUN_DIR/evidence/tc-6304-merge.json" \
  "$RUN_DIR/evidence/tc-6304-conflict.txt"
echo "block_exit=$?"

# --- observation only: the raw files behind the conflict answer
cp "$UAT_GH_STATE" "$RUN_DIR/evidence/tc-6304-gh-state.json"
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/tc-6304-requests.jsonl" 2>/dev/null || true
cp "$FACTORY/reviews/51/$PR_SHA.json" "$RUN_DIR/evidence/tc-6304-verdict-51.json" 2>/dev/null || true
cp "$TARGET/_bmad/custom/bmad-retrospective.toml" "$RUN_DIR/evidence/tc-6304-installed-override.toml"
( cd "$PROJECT_ROOT" && shasum -a 256 bmad-custom/bmad-retrospective.toml ) \
  > "$RUN_DIR/evidence/tc-6304-sha256.txt"
( cd "$TARGET" && shasum -a 256 _bmad/custom/bmad-retrospective.toml ) \
  >> "$RUN_DIR/evidence/tc-6304-sha256.txt"

# --- line 170: verify 7
echo "--- verify 7, case line 170"
set -x
grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6304-restart.txt"
echo "verify_exit=$?"
set +x

# --- line 171: verify 8
echo "--- verify 8, case line 171"
set -x
grep -c '"code": "CF402"' "$RUN_DIR/evidence/tc-6304-merge.json"
echo "verify_exit=$?"
set +x

# --- line 172: verify 9echo "--- verify 9, case line 172"
set -x
grep -c '^rerun True$' "$RUN_DIR/evidence/tc-6304-conflict.txt"
echo "verify_exit=$?"
set +x

# --- line 173: verify 10
echo "--- verify 10, case line 173"
set -x
grep -c '^merges 0$' "$RUN_DIR/evidence/tc-6304-conflict.txt"
echo "verify_exit=$?"
set +x

# --- line 174: verify 11
echo "--- verify 11, case line 174"
set -x
grep -c 'Do not rebase the document and do not edit it by hand' "$PROJECT_ROOT/skills/factory-delivery-manager/SKILL.md"
echo "verify_exit=$?"
set +x

# --- line 177: case bash block
rm -rf /tmp/cfuat-37/scratch-6304 /tmp/cfuat-37/product-6304
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
echo "block_exit=$?"
