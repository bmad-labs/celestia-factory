# TC-9.3-01: A build reaches the App Validator with no manual nudge

Proves Story 9.3 (`epics.md:2266-2296`, FR-8, FR-30; CAP-3 `SPEC.md:53-68`): a build writes its
`run.build-result` only after the remote Story branch and an open Story PR both name `HEAD`, ends the Dev
session `story-end`, and rings the Delivery Manager and the Lab's App Validator.

**Status**: **FAIL** at run `2026-12-04-01` — the live court ran on `factory-lab`, and the VM is off. Two
findings: one product defect — the Dev session ended `window-closed`, not `story-end`
(`tc-9301-dev-sessions.jsonl` 16:09:10.402Z, `final_save: false`); one case defect, in two clauses — the
case asked the Delivery Manager's summary to name the head, which no acceptance criterion or design row
requires, and its Given named a turn end between the `in-review` flip and the push that `bmad-build-auto`
never produces. The case text is corrected for both; the product defect stays with the product.

**Host / environment**: the VM `factory-lab`, with the real runner, the real court and a live Claude Code
session, because the behaviour is a real Dev build. The host is not the test bed. The guest Factory
checkout runs Story 9.3's runtime, and the product repo's `origin/main` carries it, because a court's
Product worktrees start from `main`.

**Harness gate**: Control PASS — the agent starts the VM, runs the court and reads every record and
transcript. Observation PASS — the records, the inbox logs and the Agent transcripts are readable, and the
court turn ran in run `2026-12-04-01`. The product's own report is never the observation.

## Run history

Run `2026-12-04-01` (live court; product `main` at `37d4320`, runtime deployed from `0666338`):

- **Product defect, open.** The Dev session record says `end_reason: window-closed`, `final_save: false`
  (16:09:10.402Z), not `story-end`. This is the clause `epics.md:2291-2292` and AD-6 name. Copy the run's
  `tc-9301-dev-sessions.jsonl` and the Story's logs to the defect report; do not lower this case.
- **Case defect, clause 1 of 2, fixed here.** The old verify text asked the Delivery Manager's
  `build-result` summary to name the head. The AC and `modules.md:178` put the SHA in the App Validator's
  item only; the DM's item is the result item. The case now requires the DM item to carry the result `ref`
  and the status.
- **Case defect, clause 2 of 2, fixed here.** The old Given — "a turn ends at `in-review` while the remote
  branch lacks `HEAD`" — cannot be produced: `bmad-build-auto` pushes and opens the PR inside the same turn,
  so no turn ends between the flip and the push. The Given now states the observable the evidence proves:
  while the PR is absent the run holds no result (16:07:14: `0` results, the committed spec
  `in-progress`), and the first result appears only after the PR opens (PR 16:08:29, result 16:08:52).

The rest of the run passed: the remote branch and the PR named `HEAD`, one `in-review` result named it, the
Validator's item named the SHA, the Validator's `validating` move carried it, and no `reviewing` move
existed at that SHA.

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

**Given** a Lab builds one Story and the Dev Agent has not yet committed the `in-review` flip, pushed its branch or opened the Story PR  
```bash
export RUN_DIR FACTORY_HOME PROJECT_ROOT
STORY="${STORY:?export STORY to the Story the court builds}"
LAB="${LAB:?export LAB to the Lab id, such as lab-1}"
ls "$FACTORY_HOME/factory/runs/$STORY/state.jsonl" 2>/dev/null || true
grep -c "run.build-result" "$FACTORY_HOME/factory/runs/$STORY/state.jsonl" > "$RUN_DIR/evidence/tc-9301-results-before.txt" 2>/dev/null || true
git -C "$FACTORY_HOME/work/$LAB/story-$STORY" log -1 --format=%H > "$RUN_DIR/evidence/tc-9301-head.txt"
SPEC=$(git -C "$FACTORY_HOME/work/$LAB/story-$STORY" ls-tree -r --name-only HEAD | grep '^\.ai-aftifacts/specs/' | head -1)
git -C "$FACTORY_HOME/work/$LAB/story-$STORY" show "HEAD:$SPEC" | grep -m1 '^status:' > "$RUN_DIR/evidence/tc-9301-spec-before.txt"
git ls-remote --heads origin "story/$STORY-*" > "$RUN_DIR/evidence/tc-9301-remote-before.txt"
```  
**Then** the run holds no `run.build-result` and the spec at the committed `HEAD` still reads `in-progress`, so no verdict exists yet; the Dev session still runs  
(verify: `tc-9301-results-before.txt` prints `0`; `tc-9301-spec-before.txt` names `in-progress`; `tc-9301-remote-before.txt` holds no head for `story/$STORY-*`; `celestia status` still lists `$LAB-dev` as a live session)  

**When** the Dev Agent commits the `in-review` flip, pushes the branch and opens the Story PR, and its turn ends  
```bash
export RUN_DIR FACTORY_HOME
HEAD=$(cat "$RUN_DIR/evidence/tc-9301-head.txt")
git -C "$FACTORY_HOME/work/$LAB/story-$STORY" ls-remote origin "story/$STORY-*" | tee "$RUN_DIR/evidence/tc-9301-remote-after.txt"
grep "$HEAD" "$RUN_DIR/evidence/tc-9301-remote-after.txt"
gh pr list --head "$(git -C "$FACTORY_HOME/work/$LAB/story-$STORY" branch --show-current)" --state open --json number,headRefOid,createdAt | tee "$RUN_DIR/evidence/tc-9301-pr.json"
```  
**Then** the remote branch and the open PR both name `HEAD` (verify: `grep -c "$HEAD" "$RUN_DIR/evidence/tc-9301-remote-after.txt"` prints `1`, and the JSON names the same head and holds its `createdAt`)  

**Then** the runner writes the `in-review` result only after the PR exists, ends the Dev session `story-end`, and rings the Delivery Manager and the App Validator once each  
(verify: the run-state log holds one `run.build-result` with `status: in-review` and `head: $HEAD`, and its `time` is later than the PR's `createdAt`; the session log holds one `session.ended` with `end_reason: story-end` and `final_save: true`; `$FACTORY_HOME/factory/agents/delivery-manager/inbox.jsonl` holds one `build-result` item whose `ref` is that result id and whose summary names the status `in-review` (the DM's item is the result item, and the SHA belongs to the Validator's item); `$FACTORY_HOME/factory/labs/$LAB/agents/$LAB-validator/inbox.jsonl` holds one `build-result` item with the same `ref` whose summary names the head `$HEAD`; each Agent's transcript shows the wake at that turn)  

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
