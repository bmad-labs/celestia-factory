# TC-2.11-02: `celestia pr open` writes through `gh` with the App token and the base of its kind

Proves Story 2.11 acceptance criterion 2 for a PR: the runner runs the `gh pr create` from
`04-egress-api/github.md` with the App token and the Factory `GH_CONFIG_DIR`, sends the body on stdin, starts
it with `**[<display name> · <Role>]**`, ends it with the marker, looks the branch up first, and takes the base
from the PR kind (AD-23), never from the Agent.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-15`)

**Host / environment**: the same scratch home and stand-in GitHub as TC-2.11-01. `$RUN_DIR/bin/gh` is the
stand-in; it records every call in `evidence/gh-calls.jsonl`.

## Preconditions

- [ ] The stand-in `gh` is first on `PATH` for the runner (verify: `head -1 /tmp/cfuat-211/bin/gh` prints `#!/bin/sh`)
- [ ] `po` is on `plan/uat` and `architect` on `blueprint/uat`

---

### TC-2.11-02: a Plan PR goes to `staging`, and the body carries the header and the marker

**Priority**: Critical
**Design Ref**: `04-egress-api/github.md` "Open PR", `agent.pr.open.md`, AD-16, AD-23

**Given** the PO Agent on `plan/uat` and a shell registered as `po`  
**When** it runs `celestia pr open` with kind `plan`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-plan-pr.json"
{"request_id": "po:pr:uat:1", "kind": "plan", "branch": "plan/uat", "title": "The Epic 2 plan", "summary": "Epic 2 has four Stories.", "body": "## Decided\nFour Stories."}
JSON
cat "$RUN_DIR/evidence/tc-21102-plan-pr.json"
grep '"plan/uat"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21102-plan-calls.jsonl"
```
**Then** the answer is `ok` with `base: staging` and the PR number  
**And** the `gh` call is `pr create --head plan/uat --base staging … --body-file - --repo acme/uat211`  
**And** the token and the config folder are the Factory's — verify: the record's `token` is `uat-token-*` and its `config_dir` is `$FACTORY_HOME/gh`  
**And** the body starts with `**[Nahida · PO]**`, then the summary, then the body  
**And** the body ends with `<!-- factory-agent=po; key=pr:plan/uat:<12 hex> -->`  

### TC-2.11-02 (second part): a found PR is returned, and GitHub is asked nothing new

**Priority**: Critical

**Given** the PR the first call opened  
**When** the PO calls `pr open` again on the same branch with a new request id  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21102-creates-before.txt"
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-plan-pr-again.json"
{"request_id": "po:pr:uat:2", "kind": "plan", "branch": "plan/uat", "title": "The Epic 2 plan", "summary": "Epic 2 has four Stories.", "body": "## Decided\nFour Stories."}
JSON
cat "$RUN_DIR/evidence/tc-21102-plan-pr-again.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-21102-creates-after.txt"
```
**Then** the answer names the same PR  
**And** the `pr create` count did not change — verify: `diff "$RUN_DIR/evidence/tc-21102-creates-before.txt" "$RUN_DIR/evidence/tc-21102-creates-after.txt"` prints nothing  

### TC-2.11-02 (third part): a Blueprint PR goes to `main`

**Priority**: Critical

**Given** the Architect Agent on `blueprint/uat`  
**When** it opens a `blueprint` PR  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" architect architect Zhongli >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-blueprint-pr.json"
{"request_id": "architect:pr:uat:1", "kind": "blueprint", "branch": "blueprint/uat", "title": "The design decision", "summary": "The design splits the flow.", "body": "## Decided\nSplit."}
JSON
cat "$RUN_DIR/evidence/tc-21102-blueprint-pr.json"
```
**Then** the answer is `ok` with `base: main`  
**And** the `gh` call names `--base main`  

### TC-2.11-02 (fourth part): the two refusals come before any GitHub call

**Priority**: High

**Given** the Architect Agent, who cannot open a Plan PR  
**When** it asks for kind `plan`, and the PO asks for a branch of another Role  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" architect architect Zhongli >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-wrong-kind.json"
{"request_id": "architect:pr:uat:2", "kind": "plan", "branch": "plan/uat", "title": "A plan", "summary": "s", "body": "b"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21102-wrong-kind-exit.txt"
cat "$RUN_DIR/evidence/tc-21102-wrong-kind.json"
python3 "$RUN_DIR/write-session.py" po po Nahida >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-21102-wrong-branch.json"
{"request_id": "po:pr:uat:3", "kind": "plan", "branch": "story/1-2-login", "title": "A plan", "summary": "s", "body": "b"}
JSON
echo "exit=$?" > "$RUN_DIR/evidence/tc-21102-wrong-branch-exit.txt"
cat "$RUN_DIR/evidence/tc-21102-wrong-branch.json"
```
**Then** the Architect gets `refused` `CF201` (AD-23) and the PO gets `refused` `CF206`, because `story/1-2-login` is a Dev branch  
**And** neither wrote a `gh` record — verify: no `pr create` line holds those request ids  

**Cleanup**:
```bash
true
```

## Observed

1. The Plan PR answered `{"pr": 42, "url": "https://github.com/acme/uat211/pull/42", "base": "staging"}`;
   the `gh` call was `pr create --head plan/uat --base staging --title "The Epic 2 plan" --body-file - --repo
   acme/uat211` with `GH_TOKEN=uat-token-1` and `GH_CONFIG_DIR=/tmp/cfuat-211/home/gh`, and the stdin body
   was `**[Nahida · PO]**\n\nEpic 2 has four Stories.\n\n## Decided\nFour Stories.\n\n<!-- factory-agent=po;
   key=pr:plan/uat:45576ca0fc58 -->`.
2. The second call answered PR 42 after one `pr list --head plan/uat`, with no second `pr create`.
3. The Blueprint PR answered `base: main`.
4. The Architect's `plan` PR was `CF201`, exit `3`; the PO's `plan` PR on `story/1-2-login` was `CF206`; neither reached `gh`.
