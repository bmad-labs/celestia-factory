# TC-9.11-01: The User's words reach the Agent

Proves Story 9.11 (`epics.md:2461-2480`, FR-5, FR-17, FR-20, FR-33; CAP-11 `SPEC.md:147-155`): the
User's GitHub words reach the Agent in `inbox.item.text`, `AskUserQuestion` is refused `CF208`, the PO's
split question is a draft Plan PR assigned to the User, and a Silver Escalation quotes each risk flag's
code with its own next step.

**Status**: **PARTIAL** — scenarios 1–3 PASS in `tests/uat/run/2026-12-05-02/`; scenario 4 is
`BLOCKED` on Story 9.12 (the coverage check that blocks a Silver grade) until it merges. See
**Run history** below.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court, the real GitHub App
key and the guest's scratch product repo, because the behaviour is a User comment arriving on GitHub and
an Agent acting on it. The host is not the test bed.

**Harness gate**: Control PARTIAL — the agent can start the VM, start a court on the scratch repo, and
post a comment with the guest's App token. Observation PARTIAL — the inbox log, the record store, the
Agent transcript and the `gh` answer are readable. What no harness runs is a live model turn acting on
the words; the words themselves and the items are observed. The product's own report is never the
observation.

## Run history

- `tests/uat/run/2026-12-05-02/`: scenarios 1, 2 and 3 PASS; scenario 4 NOT OBSERVED (BLOCKED)
  because no Story PR reached a Silver grade — the coverage check read the wrong number, and Story 9.12
  owns that gate fix.
- The live leg needs a real GitHub App comment on a real Escalation, Plan PR or Silver PR. A stand-in
  `gh` would prove the parser, which the unit tests already prove, not the round trip.
- The Story's own unit tests prove every decision; `test_plan_approval.py` and
  `test_po_skill_plan_approval.py` pin the PO text the model follows.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest Factory checkout of this branch (verify: `grep -c "user_words" "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/github_watch.py"` prints a number above `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The product's `origin/main` holds this runtime, because a court's worktrees start from `main` (verify: `git -C "$PRODUCT_ROOT" show origin/main:runtime/VERSION` equals `cat "$PROJECT_ROOT/runtime/VERSION"`)  
- [ ] The guest's `gh` answers with the App token for the scratch repo (verify: `gh api repos/{owner}/{repo} --jq .full_name` prints that repo)  
- [ ] A court is running with a PO and a Lab (verify: `celestia status` names both, and no health problem says `config`)  
- [ ] `USER_LOGIN` names the User's GitHub login (verify: `grep user_github_login "$FACTORY_HOME/config/factory.toml"`)  

---

### Scenario 1: A User comment reaches the Agent in `text`

**Priority**: Critical
**Design Ref**: `epics.md:2469-2470`; CAP-11 `SPEC.md:147-155`; `designs/03-ingress-api/rpc/agent.inbox.md`; `designs/02-factory-records/P_INBOX_ITEM.schema.json`; `designs/04-egress-api/github.md` (Watch rows); J5

**Given** an Escalation issue is open and the Delivery Manager has no item for it  
```bash
export RUN_DIR FACTORY_HOME
ISSUE="${ISSUE:?export ISSUE to the open Escalation issue number}"
gh issue view "$ISSUE" --json comments > "$RUN_DIR/evidence/tc-91101-comments-before.json"
grep -c "user-reply" "$FACTORY_HOME/factory/agents/delivery-manager/inbox.jsonl" || true
```  
**When** the User comments on the issue with words the DM must act on  
```bash
export RUN_DIR USER_LOGIN
gh issue comment "${ISSUE:?}" --body "yes, approve the merge; keep the dependency bump" | tee "$RUN_DIR/evidence/tc-91101-comment-url.txt"
```  
**Then** the watch writes one `user-reply` item whose `text` holds those words exactly and whose `ref` is the comment link  
(verify: `grep '"request_id":"runner:user-reply:' "$FACTORY_HOME/factory/agents/delivery-manager/inbox.jsonl" | tail -1 > "$RUN_DIR/evidence/tc-91101-dm-inbox-after-comment.jsonl"` holds one item with `"text": "yes, approve the merge; keep the dependency bump"` and a `ref` ending in the comment id from the URL; the line count is unchanged ten minutes later, so a re-read writes no second item)  

**And** the Delivery Manager's transcript shows it reads the words without the operator pasting them  
(verify: the DM transcript line after the wake quotes the comment, and no operator pane paste appears in the run log)  

---

### Scenario 2: A pane question is refused `CF208`

**Priority**: Critical
**Design Ref**: `epics.md:2472-2473`; `designs/05-claude-code-integration/hooks.md:33`; `designs/01-project-structure/error-codes.md:25`; J6

**Given** a live Agent session whose `PreToolUse` hook is the deployed `celestia-hook`  
**When** the Agent calls `AskUserQuestion`  
```bash
export RUN_DIR FACTORY_HOME
SETTINGS="$FACTORY_HOME/settings/po.json"
export FACTORY_ROLE="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["env"]["FACTORY_ROLE"])' "$SETTINGS")"
export FACTORY_AGENT_ID="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["env"]["FACTORY_AGENT_ID"])' "$SETTINGS")"
SESSION="${SESSION:?export SESSION to the live Agent session id}"
WORKTREE="${WORKTREE:?export WORKTREE to that Agent's worktree}"
printf '%s' '{"session_id":"'$SESSION'","cwd":"'$WORKTREE'","hook_event_name":"PreToolUse","tool_name":"AskUserQuestion","tool_input":{"questions":[{"question":"Which unit first?","header":"Split","multiSelect":false}]}}' \
  | "$FACTORY_HOME/bin/celestia-hook" pre-tool-use > "$RUN_DIR/evidence/tc-91102-hook-answer.json" 2> "$RUN_DIR/evidence/tc-91102-hook-stderr.txt"
```  
**Then** the hook denies with `CF208` and the message that sends the Agent to GitHub  
(verify: the answer holds `"permissionDecision": "deny"` and `"permissionDecisionReason": "CF208 Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager raises; a question in your pane reaches nobody"`)  

**And** the deny writes no `guard.alert`  
(verify: `grep -c "CF208\|pane-question" "$FACTORY_HOME/spool/hooks.jsonl"` prints `0`, and the alert log gains no row for that session)  

---

### Scenario 3: The split question is a draft Plan PR assigned to the User

**Priority**: Critical
**Design Ref**: `epics.md:2475-2476`; RD-6 (`reliability-decisions.md:68-72`); `designs/03-ingress-api/rpc/agent.pr.open.md`; `designs/04-egress-api/github.md` (Open PR rows); J8, J24

**Given** the PO has a split to approve and no Plan PR exists for that unit  
```bash
export RUN_DIR PRODUCT_ROOT
gh pr list --state open --json number,title,headRefName \
  --jq '[.[] | select(.headRefName | startswith("plan/"))]' \
  > "$RUN_DIR/evidence/tc-91103-plans-before.json"
```  
**When** the PO finishes the split and opens its Plan PR  
```bash
export RUN_DIR
gh pr view "${PLAN_PR:?export PLAN_PR to the PO's Plan PR number}" --json isDraft,assignees,title,body \
  > "$RUN_DIR/evidence/tc-91103-plan-pr.json"
```  
**Then** the PR is a draft assigned to the User  
(verify: `isDraft` is `true` and `assignees` holds `$USER_LOGIN`)  

**And** its body starts with the read-back and holds `**The question**` naming every work unit, its `path`, where `bmad-spec` comes from, and every Story  
(verify: the body's first section is `**What I understood**`, then `**Gaps**` with `**The question**` and the unit/Story names; the pane transcript holds no split question)  

**And** the PO opens no second Plan PR for that unit while the question waits  
(verify: the same `gh pr list --state open --json number,title,headRefName --jq '[.[] | select(.headRefName | startswith("plan/"))]'` after the answer still names one PR for the unit)  

---

### Scenario 4: A Silver Escalation quotes each flag's code and recommends

**Priority**: Critical
**Status**: BLOCKED — no Story PR reached a Silver grade in `2026-12-05-02`; Story 9.12 fixes the coverage check that blocked it, then this scenario runs.
**Design Ref**: `epics.md:2478-2479`; FR-33; `designs/01-project-structure/modules.md` (`execute_request`); J24 (issue #44)

**Given** a Story PR grades Silver with at least one risk flag at a path the PR changed  
```bash
export RUN_DIR FACTORY_HOME
STORY_ID="${STORY_ID:?export STORY_ID to the Story id whose PR was graded}"
grep '"kind":"grade.pr"' "$FACTORY_HOME/factory/runs/$STORY_ID/grades.jsonl" | tail -3 > "$RUN_DIR/evidence/tc-91104-grade.txt"
```  
**When** the runner opens the `silver-review` Escalation  
```bash
export RUN_DIR
ISSUE="${SILVER_ISSUE:?export SILVER_ISSUE to the Silver Escalation issue number}"
gh issue view "$ISSUE" --json body > "$RUN_DIR/evidence/tc-91104-escalation.json"
```  
**Then** the Escalation quotes the changed lines at each flag's path inside a fenced `diff` block  
(verify: for each flag in the grade, the body holds its `` `path` `` and a `+`/`-` line from that path; a path with no changed line has no empty fence)  

**And** each flag carries its own next step, not the old generic sentence  
(verify: the body holds the recommendation for the flag kind — for example `Read the area's logic before you approve` for `always-review` and `Confirm the package and its licence` for `unplanned-dependency` — and does not hold `Read every flag; approve only when its risk is acceptable`)  

## Cleanup

- [ ] Keep the run's evidence folder.  
- [ ] Stop the court with `celestia stop`; stop the VM with `tart-box stop`.  
- [ ] Leave the scratch product repo's branches and issues for the run summary; the next run resets them.  
- [ ] Restore any config value lowered for the run, and say so in the summary.  
