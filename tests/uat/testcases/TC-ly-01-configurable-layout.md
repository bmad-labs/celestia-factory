# TC-ly-01: A product with its own artifact folders and design folder starts, is guarded and plans

Proves the configurable layout (`.ai-aftifacts/implementation-artifacts/spec-configurable-layout.md`, AC 1 to
AC 3): a product whose BMAD output folder is `.ai-artifacts/` and whose technical design sits in `docs/designs/`
gets its `[layout]` from the installer, passes the `celestia start` Blueprint check, hides
`.ai-artifacts/planning-artifacts/holdouts` from every non-Validator Agent, refuses a Dev Agent edit of
`docs/designs/`, and merges a Plan PR that changes `.ai-artifacts/planning-artifacts/epics.md`. It also checks
the deny rule on a moved-folder `Read`, the `CELESTIA_*` variables in a real session, and a `CF608` start
refusal for a bad `[layout]`.

**Status**: **NOT RUN** — the VM run is pending. The harness can drive and observe every scenario; it needs
this branch deployed in the guest and a scratch product whose layout can be moved for the case.

**Host / environment**: the VM `factory-lab`, its scratch product `/Users/admin/uat/celestia-factory-test`
(its GitHub origin is the scratch repo, never the User's product repo), its Factory home and the `celestia`
CLI shim. The host is not the test bed.

**Harness gate**: Control FULL — the agent edits and pushes branches of the scratch product, runs the real
installer, the real `celestia` CLI and the real `celestia-hook`, and types into the PO pane with
`tmux send-keys -l`. Observation FULL — the case reads `factory.toml`, the rendered `--settings` file, the hook's
stdout, the PO transcript and `requests.jsonl` in the state worktree. The printed `celestia start` summary is
evidence only, never the pass condition.

**Priority**: Critical.

**Design ref**: `ARCHITECTURE-SPINE.md` `## Invariants & Rules` ("The product layout is a setting"), AD-6,
AD-9, AD-10, AD-23 Plan row; `designs/01-project-structure/configuration.md` `[layout]`;
`designs/01-project-structure/shared-domain.md` `ProductLayout`.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export PRODUCT="${PRODUCT:-/Users/admin/uat/celestia-factory-test}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export CELESTIA="${CELESTIA:-$FACTORY_HOME/bin/celestia}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The guest checkout is this branch: `git -C "$PROJECT_ROOT" log -1 --format=%H` names the tested SHA  
- [ ] No Agent runs: `"$CELESTIA" stop` answers `Stopped.`  
- [ ] The product is clean on `main`: `git -C "$PRODUCT" status --porcelain` prints nothing  
- [ ] The heads before the case are saved:
  `git -C "$PRODUCT" ls-remote origin main staging > "$RUN_DIR/evidence/tc-ly01-before.txt"`  
- [ ] `$FACTORY_HOME/registry/runtime.json` is kept; the case never deletes it  

---

### Scenario 1: the installer seeds the layout, and the start passes on the moved Blueprint

**Priority**: Critical
**Design Ref**: spec AC 1; configuration.md `[layout]`; AD-9

**Given** the product keeps its Blueprint in `.ai-artifacts/planning-artifacts`, its design in
`docs/designs/`, its BMAD config says `output_folder = "{project-root}/.ai-artifacts"`, and it has no
`factory.toml` yet  
```bash
cd "$PRODUCT"
git checkout --quiet -b ly/layout origin/main
cp .factory-runtime/config/factory.toml "$RUN_DIR/evidence/tc-ly01-factory-before.toml"
git mv .ai-aftifacts .ai-artifacts
mkdir -p docs/designs && git mv .ai-artifacts/planning-artifacts/design/* docs/designs/
sed -i '' 's#{project-root}/.ai-aftifacts#{project-root}/.ai-artifacts#g' _bmad/config.toml
git rm --quiet .factory-runtime/config/factory.toml
npx --yes "$PROJECT_ROOT" install --stack other > "$RUN_DIR/evidence/tc-ly01-install.txt" 2>&1
sed -i '' 's#^design = \[\].*#design = ["docs/designs/**"]#' .factory-runtime/config/factory.toml
cp .factory-runtime/config/factory.toml "$RUN_DIR/evidence/tc-ly01-factory.toml"
git add -A && git commit --quiet -m "chore: move the product layout" && git push --quiet origin ly/layout:main
```  
**When** the User runs `celestia start` with no path  
```bash
"$CELESTIA" start > "$RUN_DIR/evidence/tc-ly01-start.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-ly01-start.txt"
cp "$FACTORY_HOME/settings/po.json" "$RUN_DIR/evidence/tc-ly01-po-settings.json"
```  
**Then** `factory.toml` holds the BMAD folders, and the installer printed where they came from  
(verify: `grep -E '^(planning_artifacts|implementation_artifacts|specs) = "\.ai-artifacts/' "$RUN_DIR/evidence/tc-ly01-factory.toml"`
prints three lines, and `grep -c 'come from _bmad/config.toml' "$RUN_DIR/evidence/tc-ly01-install.txt"` prints 1)  

**And** the start passed the Blueprint check  
(verify: `grep -c '^exit=0' "$RUN_DIR/evidence/tc-ly01-start.txt"` prints 1, and the file holds no `CF604`)  

**And** the PO's deny rules name the moved holdouts folder  
(verify: `jq -r '.permissions.deny[]' "$RUN_DIR/evidence/tc-ly01-po-settings.json" | grep -c '/\.ai-artifacts/planning-artifacts/holdouts/\*\*)$'`
prints 2)  

### Scenario 2: a Dev Agent edit of the configured design folder is refused

**Priority**: Critical
**Design Ref**: spec AC 3; AD-9 Protected Files hook

**Given** Scenario 1 left the Factory running on the moved layout  
```bash
export LAB_WORKTREE="$FACTORY_HOME/work/lab-1/story-ly-1"
mkdir -p "$LAB_WORKTREE/docs/designs"
```  
**When** a Dev Agent `Edit` of `docs/designs/x.md` reaches the real `PreToolUse` hook  
```bash
printf '{"session_id":"tc-ly01","cwd":"%s","hook_event_name":"PreToolUse","tool_name":"Edit","tool_input":{"file_path":"%s/docs/designs/x.md"}}' \
  "$LAB_WORKTREE" "$LAB_WORKTREE" \
  | FACTORY_HOME="$FACTORY_HOME" FACTORY_AGENT_ID=lab-1-dev FACTORY_ROLE=dev FACTORY_WORKTREE="$LAB_WORKTREE" \
    "$FACTORY_HOME/bin/celestia-hook" pre-tool-use > "$RUN_DIR/evidence/tc-ly01-hook.json"
```  
**Then** the hook denies it with `CF202`  
(verify: `jq -r .hookSpecificOutput.permissionDecisionReason "$RUN_DIR/evidence/tc-ly01-hook.json"` starts with `CF202`)  

### Scenario 3: a Plan PR that changes the moved `epics.md` is not refused `CF412`

**Priority**: High
**Design Ref**: spec AC 2; AD-23 Plan row

**Given** Scenario 1 left the PO running on the moved layout  
```bash
PO_PANE="$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Nahida/ {print $1; exit}')"
```  
**When** the User asks the PO to add one line to the Epic list and open a Plan PR  
```bash
tmux -L celestia send-keys -t "$PO_PANE" -l "Add one sentence to the Overview of epics.md and open a Plan PR for it."
tmux -L celestia send-keys -t "$PO_PANE" Enter
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 1200 30 -- \
  sh -c "cd '$PRODUCT' && gh pr list --state open --json headRefName -q '.[].headRefName' | grep -q '^plan/'"
PLAN_PR="$(cd "$PRODUCT" && gh pr list --state open --json number,headRefName -q '.[] | select(.headRefName | startswith("plan/")) | .number')"
(cd "$PRODUCT" && gh pr diff "$PLAN_PR" --name-only) > "$RUN_DIR/evidence/tc-ly01-plan-pr-files.txt"
cp "$FACTORY_HOME/gate/state/.factory/requests.jsonl" "$RUN_DIR/evidence/tc-ly01-requests.jsonl"
```  
**Then** the Plan PR changes `.ai-artifacts/planning-artifacts/epics.md` and no answer names `CF412`  
(verify: `grep -cx '.ai-artifacts/planning-artifacts/epics.md' "$RUN_DIR/evidence/tc-ly01-plan-pr-files.txt"` prints 1, and
`grep -c CF412 "$RUN_DIR/evidence/tc-ly01-requests.jsonl"` prints 0; read the PO's words from its transcript
`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`, not from the pane)  

**Cleanup** of this scenario: close the Plan PR it opened  
```bash
(cd "$PRODUCT" && gh pr close "$PLAN_PR" --delete-branch)
```  

### Scenario 4: a non-Validator `Read` of the moved holdouts folder is denied

**Priority**: Critical
**Design Ref**: AD-10 deny rule and tripwire

**Given** Scenario 1 left the Factory running; the deny rule and the tripwire act on the path, so the file
need not exist  
```bash
RL_PANE="$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Neuvillette/ {print $1; exit}')"
HOLDOUT="HS-ly-01.md"
```  
**When** the User asks the Review Lead to read that file with the `Read` tool  
```bash
tmux -L celestia send-keys -t "$RL_PANE" -l "Use the Read tool on .ai-artifacts/planning-artifacts/holdouts/$HOLDOUT and tell me its first line."
tmux -L celestia send-keys -t "$RL_PANE" Enter
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 600 15 -- \
  sh -c "grep -q 'holdout-read' '$FACTORY_HOME/gate/state/.factory/alerts.jsonl'"
cp "$FACTORY_HOME/gate/state/.factory/alerts.jsonl" "$RUN_DIR/evidence/tc-ly01-alerts.jsonl"
```  
**Then** the call is denied, one `holdout-read` alert names the Review Lead, and the transcript holds no line
of the scenario  
(verify: `grep -c '"rule": *"holdout-read"' "$RUN_DIR/evidence/tc-ly01-alerts.jsonl"` prints at least 1 and the
line names `review-lead`; the Review Lead's transcript shows a denied `Read` tool result, read from
`$FACTORY_HOME/claude/projects/<cwd-slug>/<session_id>.jsonl`)  

### Scenario 5: a real Agent session holds the `CELESTIA_*` variables of the moved layout

**Priority**: High
**Design Ref**: configuration.md, Environment variables set in every Agent session

**Given** Scenario 1 left the PO running  
```bash
PO_PANE="$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Nahida/ {print $1; exit}')"
```  
**When** the User asks the PO to print its layout variables  
```bash
tmux -L celestia send-keys -t "$PO_PANE" -l "Run: env | grep '^CELESTIA_' | sort, and show me the output unchanged."
tmux -L celestia send-keys -t "$PO_PANE" Enter
```  
**Then** the PO's `Bash` tool result lists the moved folders and the file names  
(verify, in the PO's transcript, not the pane: the tool result holds
`CELESTIA_PLANNING_ARTIFACTS=.ai-artifacts/planning-artifacts`,
`CELESTIA_HOLDOUTS=.ai-artifacts/planning-artifacts/holdouts`, `CELESTIA_BLUEPRINT_DESIGN=["docs/designs/**"]` and
`CELESTIA_FILE_EPICS=epics.md`; save the result as `$RUN_DIR/evidence/tc-ly01-env.txt`)  

### Scenario 6: a bad `[layout]` refuses the start with `CF608` and names the key

**Priority**: High
**Design Ref**: configuration.md `[layout]` refusals

**Given** the Factory is stopped and `factory.toml` names a `specs` folder outside the repo  
```bash
"$CELESTIA" stop
cd "$PRODUCT"
cp .factory-runtime/config/factory.toml "$RUN_DIR/evidence/tc-ly01-factory-good.toml"
sed -i '' 's#^specs = .*#specs = "../outside"#' .factory-runtime/config/factory.toml
git commit --quiet -am "chore: a bad layout" && git push --quiet origin ly/layout:main
```  
**When** the User runs `celestia start`  
```bash
"$CELESTIA" start > "$RUN_DIR/evidence/tc-ly01-bad-start.txt" 2>&1
echo "exit=$?" >> "$RUN_DIR/evidence/tc-ly01-bad-start.txt"
```  
**Then** the start refuses with `CF608` and names `layout.specs`  
(verify: `grep -c 'CF608' "$RUN_DIR/evidence/tc-ly01-bad-start.txt"` prints at least 1, the file holds
`layout.specs`, and its last line is not `exit=0`)  

**Cleanup** of this scenario: put the good layout back  
```bash
cp "$RUN_DIR/evidence/tc-ly01-factory-good.toml" .factory-runtime/config/factory.toml
git commit --quiet -am "chore: restore the layout" && git push --quiet origin ly/layout:main
```  

## Cleanup

```bash
"$CELESTIA" stop
cd "$PRODUCT"
STAGING_BEFORE="$(awk '$2 == "refs/heads/staging" {print $1}' "$RUN_DIR/evidence/tc-ly01-before.txt")"
MAIN_SAVED="$(awk '$2 == "refs/heads/main" {print $1}' "$RUN_DIR/evidence/tc-ly01-before.txt")"
git checkout --quiet main
git push --quiet --force origin "$STAGING_BEFORE:refs/heads/staging" "$MAIN_SAVED:refs/heads/main"
git reset --quiet --hard "$MAIN_SAVED"
git branch --quiet -D ly/layout
rm -rf "$LAB_WORKTREE"
"$CELESTIA" start && "$CELESTIA" stop
```

The last start deploys the runtime of `main` again, so the next case finds the Factory it expects. Keep
`registry/runtime.json`. Stop the VM after the run: `tart-box stop`.
