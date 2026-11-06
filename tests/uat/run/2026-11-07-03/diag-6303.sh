#!/bin/bash
# Diagnosis only, not a case: reproduces TC-6.3-03's first merge twice. Leg A is the case's own seed
# (retro document only). Leg B adds the retro PR's third output, sprint-status.yaml, to the same branch.
# Prints each refusal row from requests.jsonl and the stand-in gh state, so the CF412 cause is named.
set -u
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-07-03/tc-6303-diag
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/diag-harness.txt" 2>&1
cat "$RUN_DIR/evidence/diag-harness.txt"
. "$HARNESS/env.sh"
FACTORY="$FACTORY_HOME/gate/state/.factory"
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging | grep -c '^\.ai-aftifacts/implementation-artifacts/' \
  > "$RUN_DIR/evidence/diag-staging-records.txt" 2>&1
echo "staging_records=$(cat "$RUN_DIR/evidence/diag-staging-records.txt")"

seed() {
  local branch="$1" extra="$2" number="$3" sha
  SCRATCH="/tmp/cfuat-37/scratch-diag-$number"
  git clone -q "$UAT_ORIGIN" "$SCRATCH"
  git -C "$SCRATCH" checkout -q -b "$branch" origin/staging
  git -C "$SCRATCH" config user.name UAT
  git -C "$SCRATCH" config user.email uat@example.com
  mkdir -p "$SCRATCH/.ai-aftifacts/implementation-artifacts"
  printf '# Epic 6 retrospective\n\n## Findings\n' \
    > "$SCRATCH/.ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md"
  if [ "$extra" = sprint ]; then
    printf 'retro: {} # the retro keys\n' \
      > "$SCRATCH/.ai-aftifacts/implementation-artifacts/sprint-status.yaml"
  fi
  git -C "$SCRATCH" add --all
  git -C "$SCRATCH" commit -q -m "docs: epic 6 retrospective"
  git -C "$SCRATCH" push -q origin "$branch"
  sha=$(git -C "$SCRATCH" rev-parse HEAD)
  python3 - "$FACTORY" "$UAT_GH_STATE" "$sha" "$number" "$branch" <<'PY'
import json, pathlib, sys
factory, gh_state, sha, number, branch = (
    pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]), sys.argv[5]
)
verdict = factory / f"reviews/{number}" / f"{sha}.json"
verdict.parent.mkdir(parents=True, exist_ok=True)
verdict.write_text(json.dumps({
    "id": f"0199a6f0-0900-7000-8000-0000000000{number}", "time": "2026-11-07T09:30:00Z",
    "agent": "review-lead", "kind": "review.verdict", "request_id": f"review-lead:verdict:{number}:diag",
    "pr": number, "sha": sha, "verdict": "approve",
    "review_url": f"https://github.com/acme/uat37/pull/{number}#pullrequestreview-diag",
    "findings": [],
}, indent=2) + "\n", encoding="utf-8")
state = json.loads(gh_state.read_text(encoding="utf-8"))
state["pr"] = {"number": number, "url": f"https://github.com/acme/uat37/pull/{number}",
               "headRefOid": sha, "headRefName": branch, "baseRefName": "staging",
               "state": "OPEN", "mergedAt": None, "title": "Epic 6 retrospective"}
state["merges"] = []
state["check_runs"] = []
gh_state.write_text(json.dumps(state, indent=2), encoding="utf-8")
print(sha)
PY
  grep -qx "reviews/$number/$sha.json" "$FACTORY_HOME/registry/write-journal.txt" 2>/dev/null ||
    echo "reviews/$number/$sha.json" >> "$FACTORY_HOME/registry/write-journal.txt"
}

"$HARNESS/start-harness.sh" > "$RUN_DIR/evidence/diag-restart.txt" 2>&1
python3 "$HARNESS/write-session.py" delivery-manager delivery-manager "Domain Keeper" \
  > "$RUN_DIR/evidence/diag-dm-session.txt" 2>&1

SHA_A=$(seed retro/diag-a none 61 | tail -1)
celestia request <<JSON > "$RUN_DIR/evidence/diag-a-answer.json" 2>&1
{"request_id": "delivery-manager:request:merge:61:${SHA_A:0:12}:retro", "action": "merge", "pr": 61, "sha": "$SHA_A", "work_unit": "epic-6"}
JSON
sleep 3
python3 - "$FACTORY" > "$RUN_DIR/evidence/diag-a-refusal.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory = pathlib.Path(sys.argv[1])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
for row in rows:
    if row.get("kind") in ("request.refused", "request.failed"):
        print(row.get("kind"), row.get("code"), row.get("message"))
PY
cat "$RUN_DIR/evidence/diag-a-answer.json" "$RUN_DIR/evidence/diag-a-refusal.txt"

SHA_B=$(seed retro/diag-b sprint 62 | tail -1)
celestia request <<JSON > "$RUN_DIR/evidence/diag-b-answer.json" 2>&1
{"request_id": "delivery-manager:request:merge:62:${SHA_B:0:12}:retro", "action": "merge", "pr": 62, "sha": "$SHA_B", "work_unit": "epic-6"}
JSON
sleep 3
python3 - "$FACTORY" "$UAT_GH_STATE" > "$RUN_DIR/evidence/diag-b-facts.txt" 2>&1 <<'PY'
import json, pathlib, sys
factory, gh_state = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
rows = [json.loads(line) for line in (factory / "requests.jsonl").read_text(encoding="utf-8").splitlines()]
for row in rows:
    if row.get("kind") in ("request.refused", "request.failed"):
        print(row.get("kind"), row.get("code"), row.get("message"))
state = json.loads(gh_state.read_text(encoding="utf-8"))
print("merges", len(state["merges"]))
print("check", state["check_runs"][-1]["name"] if state["check_runs"] else "none")
PY
cat "$RUN_DIR/evidence/diag-b-answer.json" "$RUN_DIR/evidence/diag-b-facts.txt"
"$HARNESS/stop-harness.sh"
