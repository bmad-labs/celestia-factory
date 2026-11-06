# TC-6.3-04: The retrospective override ships, and a moved staging sends the retro back to a re-run

Proves Story 6.3 acceptance criterion 2's conflict half and criterion 1's override half (`epics.md` Story
6.3, AD-23): a product install lands `_bmad/custom/bmad-retrospective.toml`, the retrospective's resolved
`workflow` block carries the Story-id fact, and a Retro PR whose branch point is behind a moved `staging`
answers `CF402` naming the re-run of `bmad-retrospective` on the new `staging`.

**Status**: NOT RUN — runnable on the VM; the leader dispatches the run

**Host / environment**: the VM `factory-lab`. The install leg runs the real `installer/cli.mjs` into an
empty folder under `/tmp/cfuat-37/`, then resolves the copied override with the real
`_bmad/scripts/resolve_customization.py`. The conflict leg reuses the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/`. No keychain, real GitHub or User tmux server is touched.

**Harness gate**: Control YES — the case runs the real `installer/cli.mjs`, the real
`_bmad/scripts/resolve_customization.py`, the real runner and the real `celestia request` CLI on the VM; no
desktop click is needed. Observation YES — it reads the installed file, the renderer's `workflow` JSON,
`requests.jsonl`, the stand-in `gh` state and `origin`'s refs, never the product's own report. Verdict:
runnable on `factory-lab`.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-6.3-04: the override lands, and a conflict names the re-run

**Priority**: Critical
**Design Ref**: `bmad-custom/bmad-retrospective.toml`; `installer/install.mjs` `TREES`;
`_bmad/scripts/resolve_customization.py`; `modules/delivery/usecases/execute_request_usecase.py`
`RETRO_REMEDY`; AD-23; FR-31

**Given** an empty product folder on the VM  
```bash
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
```  
**Then** the install finished (verify: `grep -c '^install_exit=0$' "$RUN_DIR/evidence/tc-6304-install.txt"` prints `1`)  
**And** the product holds the copied override (verify: `test -f "$TARGET_PHYSICAL/_bmad/custom/bmad-retrospective.toml"; echo $?` prints `0`)  

**When** the product's retrospective skill resolves its customization  
```bash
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
```  
**Then** the installed override is byte-identical to the shipped one (verify: `grep -c '^diff_exit=0$' "$RUN_DIR/evidence/tc-6304-diff.txt"` prints `1`)  
**And** the resolved `workflow` block holds the one Story-id fact (verify: `grep -c '^facts 1$' "$RUN_DIR/evidence/tc-6304-facts.txt"` prints `1`)  
**And** the fact tells the retrospective to match commits by Story id (verify: `grep -c '^story-id True$' "$RUN_DIR/evidence/tc-6304-facts.txt"` prints `1`)  
**And** the fact shows the squash subject shape (verify: `grep -c '^subject True$' "$RUN_DIR/evidence/tc-6304-facts.txt"` prints `1`)  

**When** a Plan PR merges after the Retro PR's branch point, and the DM asks for the Retro merge  
```bash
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
```  
**Then** the runner restarted over the seeded home (verify: `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-6304-restart.txt"` prints `1`)  
**And** the request answers `CF402` (verify: `grep -c '"code": "CF402"' "$RUN_DIR/evidence/tc-6304-merge.json"` prints `1`)  
**And** the refusal names the re-run on the new `staging` (verify: `grep -c '^rerun True$' "$RUN_DIR/evidence/tc-6304-conflict.txt"` prints `1`)  
**And** nothing merged (verify: `grep -c '^merges 0$' "$RUN_DIR/evidence/tc-6304-conflict.txt"` prints `1`)  
**And** the DM skill tells the DM to re-run rather than rebase (verify: `grep -c 'Do not rebase the document and do not edit it by hand' "$PROJECT_ROOT/skills/factory-delivery-manager/SKILL.md"` prints `1`)  

**Cleanup**:
```bash
rm -rf /tmp/cfuat-37/scratch-6304 /tmp/cfuat-37/product-6304
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
