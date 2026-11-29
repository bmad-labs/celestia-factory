# TC-3.5-01: `celestia pr open` writes the read-back into a Plan PR

Proves Story 3.5 acceptance criterion 1: a `plan/<slug>` PR targets `staging`, carries only Ticket Tree
files, and its body opens with the read-back — what the PO understood, one gap list, and the
always-review areas from `factory.toml` (or the note that none are named).

**Status**: PASS (run `2026-11-02-09`)

**Host / environment**: the Story 2.13 harness — a scratch home `$FACTORY_HOME` served by the real
`runner_app.py`, whose App token is a stand-in (`uat-token-N`), whose `factory.toml` holds
`user_github_login = "octocat"` and `always_review = ["src/auth/**"]`, and whose `work/po` worktree is on
`plan/epic-3` from a local bare `origin.git`. `$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py`:
GitHub, the keychain and the product repo are never touched.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"` exits 0)  
- [ ] The stand-in `gh` is first on `PATH` (verify: `command -v gh` prints `$RUN_DIR/bin/gh`)  
- [ ] The stand-in answers `pr list --head <branch> --state open --json number,url` and `pr create`; it logs every call to `$UAT_GH_LOG`  
- [ ] The PO worktree holds `plan/epic-3` with `factory-plan.yaml` and `epics.md` committed and pushed (verify: `git -C "$FACTORY_HOME/work/po" diff --name-only origin/staging...HEAD` prints those two paths)  

---

### TC-3.5-01: the body is the read-back, and the diff is Ticket Tree files only

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-23 Plan row; `designs/01-project-structure/shared-domain.md`
`plan_pr_only`; `03-ingress-api/rpc/agent.pr.open.md`; FR-5; `epics.md` Story 3.5

**Given** the PO Agent on `plan/epic-3`, a shell registered as `po`, and `always_review = ["src/auth/**"]`  
**When** it runs `celestia pr open` with `kind: plan`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3501-plan-pr.json"
{"request_id": "po:pr:epic-3:1", "kind": "plan", "branch": "plan/epic-3", "title": "The Epic 3 plan", "summary": "Epic 3 hands the plan to the User in plain words and merges it only after a yes.", "body": "- The Blueprint names no currency for the budget.\n- No CI workflow is named."}
JSON
cat "$RUN_DIR/evidence/tc-3501-plan-pr.json"
grep '"pr", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-3501-create-call.jsonl"
git -C "$FACTORY_HOME/work/po" diff --name-only origin/staging...HEAD \
  > "$RUN_DIR/evidence/tc-3501-paths.txt"
cat "$RUN_DIR/evidence/tc-3501-paths.txt"
```  
**Then** the answer is `ok` with `base: staging` and a PR number  
**And** the `gh` call is `pr create --head plan/epic-3 --base staging --title "The Epic 3 plan" --body-file - --repo <repo>`  
**And** the body starts with `**[Nahida · PO]**`, then `**What I understood**` and the summary  
**And** the next section is `**Gaps**` and both gap lines  
**And** the last section is `**Always review**` and the line ``- `src/auth/**` ``  
**And** the branch changes only `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` and `.ai-aftifacts/planning-artifacts/epics.md`  
**And** the body ends with the marker `<!-- factory-agent=po; key=pr:plan/epic-3:<12 hex> -->`  

### TC-3.5-01 (second part): an empty `always_review` writes the none-note

**Priority**: High

**Given** a config whose `always_review` is `[]`  
**When** the PO opens a Plan PR on a second branch `plan/epic-4`  
```bash
. "$RUN_DIR/env.sh"
sed -i '' 's/^always_review = .*/always_review = []/' "$FACTORY_HOME/config/factory.toml"
git -C "$FACTORY_HOME/work/po" checkout -q -b plan/epic-4
# `celestia pr open` reads the pushed head, so the second branch has to reach the origin before the call.
git -C "$FACTORY_HOME/work/po" push -q origin plan/epic-4
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-3501-plan-pr-empty.json"
{"request_id": "po:pr:epic-4:1", "kind": "plan", "branch": "plan/epic-4", "title": "The Epic 4 plan", "summary": "Epic 4 has two Stories.", "body": "- None."}
JSON
cat "$RUN_DIR/evidence/tc-3501-plan-pr-empty.json"
grep '"pr", "create"' "$UAT_GH_LOG" | tail -1 > "$RUN_DIR/evidence/tc-3501-create-empty.jsonl"
```  
**Then** the body's `**Always review**` section is the sentence "The Blueprint names no always-review areas. You can add some in `factory.toml` (`always_review`)."  

**Cleanup**:
```bash
sed -i '' 's/^always_review = .*/always_review = ["src\/auth\/**"]/' "$FACTORY_HOME/config/factory.toml"
git -C "$FACTORY_HOME/work/po" checkout -q plan/epic-3
```

## Observed

Run `2026-11-02-09`, `factory-lab`, VM stopped after the run. `pr 42` opened with `base: staging`; the
`gh` argv matched; the body ran header → understood → gaps → always-review → marker
`pr:plan/epic-3:843879bc869a`; the branch diff held the two Ticket Tree paths only; an empty
`always_review` gave the none-note. Evidence in `tests/uat/run/2026-11-02-09/evidence/tc-3501-*`.
