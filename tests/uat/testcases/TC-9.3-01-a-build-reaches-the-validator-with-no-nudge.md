# TC-9.3-01: A build reaches the App Validator with no manual nudge

Proves Story 9.3 (`epics.md:2266-2296`, FR-8, FR-30; CAP-3 `SPEC.md:53-68`): a Dev turn that ends with
the spec at `in-review` writes its `run.build-result` only after the remote Story branch and an open Story
PR both name `HEAD`, ends the Dev session `story-end`, and rings the Delivery Manager and the Lab's App
Validator.

**Status**: NOT RUN — the case runs only in a live court on `factory-lab`, and that run is not scheduled
for this Story. See **Why this case is not run** below.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court and a live Claude Code
session, because the behaviour is a real Dev turn ending. The host is not the test bed. The guest Factory
checkout runs Story 9.3's runtime, and the product repo's `origin/main` carries it, because a court's
Product worktrees start from `main`.

**Harness gate**: Control PARTIAL — the agent can start the VM, build the scratch product repo and read
every record and transcript. Observation PARTIAL — the records, the inbox logs and the Agent transcript are
readable; what no harness runs is the court turn itself at this Story. The product's own report is never
the observation.

## Why this case is not run

- A court run costs 2+ hours and real subscription tokens. The leader schedules court runs; this build
  does not start one.
- The runtime under test must first reach the product repo's `origin/main`: Story 9.3's `celestia/` tree
  and `VERSION` are deployed to the product, and a court's worktrees start from `main`.
- A clean journey also needs Story 9.6 (every named skill installed, so no Agent stalls on a missing
  skill), Story 9.4 (a setup Story reaches `main`) and Story 9.1 (the restart that re-launches an App
  Validator). Those are later in Epic 9, so the first court run that can pass 9.3 cleanly comes after
  them.
- The guest's Claude auth is unverified this session. An auth fault is `NOT RUN`, never a Story result.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory checkout}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
mkdir -p "$RUN_DIR/evidence"
```

## Preconditions

- [ ] `PROJECT_ROOT` names the guest Factory checkout of this branch (verify: `grep -c "no PR at" "$PROJECT_ROOT/runtime/celestia/shared/domain/rules/build_result.py"` prints a number above `0`)  
- [ ] `RUN_DIR` names this run's folder and `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] The guest runs the court's Claude Code at the pinned `claude_code_version` (verify: `grep "claude_code_version" "$FACTORY_HOME/config/factory.toml"` prints the pin the guest's `~/.celestia/tools/claude/` holds)  
- [ ] The product's `origin/main` holds the 9.3 runtime (verify: `git -C "$PRODUCT_ROOT" show origin/main:runtime/VERSION` prints the version this checkout holds)  
- [ ] The Factory starts with a valid config (verify: `celestia status` answers, no `config` health problem)  

---

### TC-9.3-01: The Dev turn's result waits for the PR and wakes the Validator

**Priority**: Critical
**Design Ref**: `epics.md:2266-2296` (Story 9.3); `designs/07-sequences/01-claim-and-build.puml:88-112`; `designs/01-project-structure/modules.md:178`; `ARCHITECTURE-SPINE.md` AD-1, AD-6, AD-12; `runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py`

**Given** a Lab builds one Story and the Dev Agent's turn ends with its spec at `in-review` while the remote Story branch does not yet hold `HEAD`  
```bash
export RUN_DIR FACTORY_HOME PROJECT_ROOT
STORY="${STORY:?export STORY to the Story the court builds}"
LAB="${LAB:?export LAB to the Lab id, such as lab-1}"
ls "$FACTORY_HOME/factory/runs/$STORY/state.jsonl" 2>/dev/null || true
grep -c "run.build-result" "$FACTORY_HOME/factory/runs/$STORY/state.jsonl" > "$RUN_DIR/evidence/tc-9301-results-before.txt" 2>/dev/null || true
git -C "$FACTORY_HOME/work/$LAB/story-$STORY" log -1 --format=%H > "$RUN_DIR/evidence/tc-9301-head.txt"
git ls-remote --heads origin "story/$STORY-*" > "$RUN_DIR/evidence/tc-9301-remote-before.txt"
```  
**Then** no `run.build-result` names that head yet and the Dev session still runs  
(verify: the run-state log holds no result for `cat "$RUN_DIR/evidence/tc-9301-head.txt"`, and `celestia status` still lists `$LAB-dev` as a live session)  

**When** the Dev Agent pushes the branch and opens the Story PR, and its Stop hook runs  
```bash
export RUN_DIR FACTORY_HOME
HEAD=$(cat "$RUN_DIR/evidence/tc-9301-head.txt")
git -C "$FACTORY_HOME/work/$LAB/story-$STORY" ls-remote origin "story/$STORY-*" | tee "$RUN_DIR/evidence/tc-9301-remote-after.txt"
grep "$HEAD" "$RUN_DIR/evidence/tc-9301-remote-after.txt"
gh pr list --head "$(git -C "$FACTORY_HOME/work/$LAB/story-$STORY" branch --show-current)" --state open --json number,headRefOid | tee "$RUN_DIR/evidence/tc-9301-pr.json"
```  
**Then** the remote branch and the open PR both name `HEAD` (verify: `grep -c "$HEAD" "$RUN_DIR/evidence/tc-9301-remote-after.txt"` prints `1` and the JSON names the same head)  

**Then** the runner writes the `in-review` result with that head, ends the Dev session `story-end`, and rings the Delivery Manager and the App Validator once each  
(verify: the run-state log holds one `run.build-result` with `status: in-review` and `head: $HEAD`; the session log holds one `session.ended` with `end_reason: story-end`; `$FACTORY_HOME/factory/agents/delivery-manager/inbox.jsonl` and `$FACTORY_HOME/factory/labs/$LAB/agents/$LAB-validator/inbox.jsonl` each hold one `build-result` item whose `ref` is that result and whose summary names the head; each Agent's transcript shows the wake at that turn)  

**And** the App Validator's move takes the run to `validating` at the same SHA  
```bash
export RUN_DIR FACTORY_HOME
tail -3 "$FACTORY_HOME/factory/registry/sessions.jsonl" > "$RUN_DIR/evidence/tc-9301-sessions-tail.txt" 2>/dev/null || true
grep '"to": *"validating"' "$FACTORY_HOME/factory/runs/$STORY/state.jsonl" | tail -1 | tee "$RUN_DIR/evidence/tc-9301-validating.txt"
```  
**Then** the Validator's own record carries the PR's head SHA, and a `reviewing` move at that SHA is refused `CF304` until CI and validation pass  
(verify: `grep -c "$HEAD" "$RUN_DIR/evidence/tc-9301-validating.txt"` prints `1`; no `run.state-changed` with `to: reviewing` exists before the check runs and the validation result)  

## Cleanup

- [ ] Keep the run's evidence folder.  
- [ ] Stop the court with `celestia stop`; stop the VM with `tart-box stop`.  
- [ ] Remove the scratch product repo's Story worktree and branch, and leave the Factory home's records in place for the run summary.  
- [ ] Restore any config value lowered for the run, and say so in the summary.  
