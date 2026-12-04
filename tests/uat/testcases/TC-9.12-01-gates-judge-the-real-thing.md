# TC-9.12-01: Gates judge the real thing

Proves the five decisions Story 9.12 changes, on one live court: a Story no Holdout Scenario covers reviews on
its criterion records, a measured check reads stdout only, a planned package raises no risk flag, a quick
unit's Retro PR merges without a `sprint-status.yaml`, and a red check's `CF304` refusal and Delivery Manager
item carry the check's summary and the last lines of its output.

**Status**: NOT RUN — the case needs a court on `factory-lab` with a real subscription turn; no court was
started, and no block below has been executed against one.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, and the Factory home at `$FACTORY_HOME`. The court spends real Claude
Code tokens.

**Harness gate**: Control YES — the agent runs the real `celestia` CLI and the runner socket on the guest.
Observation YES — the run records `runs/<id>/holdouts.jsonl`, `runs/<id>/state.jsonl`, the PR check runs and
`agents/delivery-manager/inbox.jsonl` are read back; no assertion rests on what a CLI prints about itself.

**Limits**: every command below uses a flag the shipped catalog declares
(`shared/domain/rules/agent_command_catalog.py`) and carries a `--request-id` on a write; an agent command
prints its response object, so no call adds an output switch. No command has run yet, so the case is NOT RUN.

**Priority**: Critical.

**Design ref**: `epics.md:2481-2504`; CAP-12 (`SPEC.md:157-166`); `designs/README.md:108`;
`shared/domain/rules/review_packet.py`; `modules/story/usecases/set_run_state_usecase.py`;
`shared/domain/rules/quality_contract.py`.

## Preconditions

- [ ] The VM is up and the court answers: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The scratch product is clean and on its `staging`: `git -C "$PRODUCT_ROOT" status --short` prints nothing
  and `git -C "$PRODUCT_ROOT" rev-parse --abbrev-ref HEAD` prints `staging`  
- [ ] One Story has no Holdout Scenario in its plan entry, and its `factory-plan.yaml` entry names one package
  the Story adds under `dependencies`  
- [ ] The CLI answers: `"$FACTORY_HOME/bin/celestia" status` prints a running summary, never `command not
  found`  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export HEAD="${HEAD:?export HEAD to the Story PR head SHA}"
export PR="${PR:?export PR to the Story PR number}"
export RETRO_PR="${RETRO_PR:?export RETRO_PR to the Retro PR number}"
export RETRO_HEAD="${RETRO_HEAD:?export RETRO_HEAD to the Retro PR head SHA}"
export SLUG="${SLUG:?export SLUG to the quick spec slug}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
```

## Scenario 1: an uncovered Story reviews on its criterion records

**Given** a Story no Holdout Scenario covers is `validating` at the PR head, and the App Validator records each proven criterion with `"$CELESTIA" holdout result --target story --story-id 9-12 --criterion 1-2-3 --sha "$HEAD" --result pass --request-id uat-9-12-s1-holdout`  
**When** the Review Lead moves the Story to `reviewing` at that SHA  
**Then** `runs/9-12/holdouts.jsonl` holds one `holdout.result` whose fields carry `criterion: "1-2-3"` and no `scenario_id`, the move is written, and the packet names `criterion 1-2-3: pass`  

```bash
"$CELESTIA" holdout result --request-id "uat-9-12-s1-holdout" \
  --target story --story-id 9-12 --criterion 1-2-3 --sha "$HEAD" --result pass
"$CELESTIA" run set --request-id "uat-9-12-s1-reviewing" \
  --story-id 9-12 --to reviewing --sha "$HEAD" \
  > "$RUN_DIR/evidence/reviewing.json"
jq -c 'select(.kind == "holdout.result")' "$FACTORY/runs/9-12/holdouts.jsonl" \
  > "$RUN_DIR/evidence/criterion-record.jsonl"
grep -c 'criterion 1-2-3: pass' "$RUN_DIR/evidence/reviewing.json" \
  > "$RUN_DIR/evidence/packet-criterion-line.txt"
```

## Scenario 2: the measured value is the last number on stdout

**Given** a Quality Contract command prints `85` on stderr and `40` on stdout, with rule `min` and threshold `30`  
**When** `factory-quality` runs in the PR head worktree  
**Then** the `factory-quality/coverage-changed-lines` check run is `success` with title `40 >= 30`  

```bash
gh api "repos/<owner>/<repo>/commits/$HEAD/check-runs" \
  > "$RUN_DIR/evidence/check-runs.json"
```

## Scenario 3: only a package outside the plan's `dependencies` flags

**Given** the Story's plan entry lists `httpx` under `dependencies`, and the PR adds `httpx`  
**When** the PR is graded  
**Then** the Grade holds no `unplanned-dependency` flag for that manifest, and a second PR that adds a package the entry does not list holds one  

```bash
"$CELESTIA" request --request-id "uat-9-12-s3-grade" \
  --action grade --story-id 9-12 --pr "$PR" --sha "$HEAD" \
  > "$RUN_DIR/evidence/grade.json"
"$CELESTIA" request --request-id "uat-9-12-s3-grade-unlisted" \
  --action grade --story-id 9-12 --pr "${OTHER_PR:?export OTHER_PR to the second PR number}" \
  --sha "${OTHER_HEAD:?export OTHER_HEAD to the second PR head SHA}" \
  > "$RUN_DIR/evidence/grade-unlisted.json"
```

## Scenario 4: a quick unit's Retro PR merges without a sprint-status line

**Given** a quick unit whose head adds only `.ai-aftifacts/specs/<slug>/RETROSPECTIVE.md`, and the Review Lead approved the head  
**When** the Delivery Manager asks to merge the Retro PR  
**Then** the merge runs, the answer names the `spec-<slug>` retrospective, and no `CF412` names a path the PR did not change  

```bash
"$CELESTIA" request --request-id "uat-9-12-s4-merge" \
  --action merge --pr "$RETRO_PR" --sha "$RETRO_HEAD" --work-unit "spec-$SLUG" \
  > "$RUN_DIR/evidence/retro-merge.json"
```

## Scenario 5: a red check names its summary and tail

**Given** a CI check is `failure` with `output.summary` holding `3 tests failed` then `E   assert 1 == 2`, and the App Validator took the same SHA  
**When** the Review Lead moves the Story to `reviewing`  
**Then** the answer is `CF304`, its message names `factory-quality/tests: failure — 3 tests failed` and the assert line, and `agents/delivery-manager/inbox.jsonl` holds one `health` item keyed `runner:review-blocked:<story>:<sha>` whose `detail` holds the same text, the SHA and the PR number  

```bash
"$CELESTIA" run set --request-id "uat-9-12-s5-reviewing" \
  --story-id 9-12 --to reviewing --sha "$HEAD" --pr "$PR" \
  > "$RUN_DIR/evidence/cf304.json" 2>&1 || true
cp "$FACTORY/agents/delivery-manager/inbox.jsonl" \
  "$RUN_DIR/evidence/dm-inbox.jsonl"
```

## Cleanup

- [ ] Stop the court: `"$CELESTIA" stop`  
- [ ] Leave the scratch product as found: `git -C "$PRODUCT_ROOT" checkout -- .` and delete the run's branches  
- [ ] Copy every evidence file under `$RUN_DIR/evidence/` before any host-to-guest sync  
- [ ] Stop the VM: `tart-box stop`, then `tart-box status` reports `factory-lab is off`  
