# TC-9.24-01: A Setup merge never voids a graded Story PR

Proves Story 9.24 on one live court: the PO's plan makes every feature Story of a unit wait on the unit's Setup
Stories, the Plan PR says so, and no feature Story is claimed before its Setup Stories are `done`, so no merge
is refused `stale-base` (`CF402`) by a Setup sync.

**Status**: NOT RUN. Run it after Story 9.26 is built (spec-9-24 "Build after Story 9.26").

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
scratch product repo at `$PRODUCT_ROOT`, the Factory home at `$FACTORY_HOME`. Real Claude Code tokens. Start the
court in the GUI session.

**Harness gate**: Control YES: the journey fixture resets the scratch repo and starts the court; the agent
answers the Plan PR and merges Setup PRs as the User. Observation YES: the Plan PR branch's
`factory-plan.yaml`, the Plan PR body, the run-state records and `requests.jsonl`. The PO's own words count
only as the Plan PR body text the User reads.

**Priority**: High.

**Design ref**: `epics.md:2781-2795`; AD-16 `stale-base` (`ARCHITECTURE-SPINE.md:478`);
`shared/domain/rules/can_claim.py:85-90`; `skills/factory-po/SKILL.md` `### Setup Stories first`; spec
`spec-9-24-a-setup-merge-never-voids-a-graded-story-pr.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is up`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The deployed skills hold the rule: `grep -c "depends_on" "$PRODUCT_ROOT/.claude/skills/factory-po/SKILL.md"` is at least the count in `$PROJECT_ROOT/skills/factory-po/SKILL.md`  
- [ ] Stories 9.24 and 9.26 are built on the branch the fixture installs  
- [ ] The User approved the scratch-repo reset for this run  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run folder}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export REPO=bmad-labs/celestia-factory-test
```

## Fixture

The journey reset: `tests/uat/run/2026-12-08-02/fixture/setup.sh`, copied into `$RUN_DIR/fixture/` with the run
folder name changed, run in the GUI session. The start tree fails the `readme`, `gitignore` and `pr-template`
readiness checks, so the plan needs Setup Stories.

## Scenario 1: the plan makes feature Stories wait on the unit's Setup Stories

**Given** a fresh court on the journey start tree, with failed Bronze readiness checks  
**When** the PO opens its Plan PR  
**Then** in the Plan PR branch's `factory-plan.yaml`, every `kind: feature` or `kind: fix` Story lists every `kind: setup` Story of its unit in `depends_on`  
**And** the Plan PR body says the feature Stories wait for the Setup Stories, and does not say they do not block  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 2400 30 -- \
  sh -c "gh pr list -R '$REPO' --state open --base staging --json headRefName --jq '.[].headRefName' | grep -q '^plan/'"
N="$(gh pr list -R "$REPO" --state open --base staging --json number,headRefName --jq '.[] | select(.headRefName | startswith("plan/")) | .number' | head -1)"
gh pr view "$N" -R "$REPO" --json number,body,headRefName > "$RUN_DIR/evidence/s1-plan-pr.json"
git -C "$PRODUCT_ROOT" fetch -q origin
git -C "$PRODUCT_ROOT" show "origin/$(jq -r .headRefName "$RUN_DIR/evidence/s1-plan-pr.json"):.ai-aftifacts/implementation-artifacts/factory-plan.yaml" \
  > "$RUN_DIR/evidence/s1-factory-plan.yaml"
uv run --no-project --with pyyaml==6.0.2 python -I -c '
import sys, yaml
plan = yaml.safe_load(open(sys.argv[1]))
setups = {}
for s in plan["stories"]:
    if s["kind"] == "setup":
        setups.setdefault(s["unit"], set()).add(s["id"])
bad = [s["id"] for s in plan["stories"] if s["kind"] in ("feature", "fix") and not setups.get(s["unit"], set()) <= set(s["depends_on"])]
print("missing:", bad)
' "$RUN_DIR/evidence/s1-factory-plan.yaml" > "$RUN_DIR/evidence/s1-check.txt"
```

**Pass when**: `s1-check.txt` reads `missing: []` and the plan holds at least one Setup Story;
`s1-plan-pr.json` `body` names the wait and holds no "don't block" or "do not wait" sentence.

## Scenario 2: no feature Story starts before its Setup Stories are done

**Given** the User approved the Plan PR (`gh pr comment <n> -R "$REPO" --body "Yes, I approve the split."`) and merges each Setup PR when the runner assigns it  
**When** the court runs until the first feature Story PR merges to `staging`, or 90 minutes pass  
**Then** the first `claimed` move of every feature Story is later than the `done` of every Setup Story it depends on  
**And** `requests.jsonl` holds no `request.refused` with `CF402` whose message names a Setup file (`README.md`, `.gitignore`, `.github/pull_request_template.md`)  

```bash
"$PROJECT_ROOT/tests/uat/harness/wait_until.sh" 5400 60 -- \
  sh -c "cat '$FACTORY'/runs/*/state.jsonl | jq -e 'select(.kind == \"run.state-changed\" and .to == \"merged\")' >/dev/null"
cat "$FACTORY"/runs/*/state.jsonl | jq -c 'select(.kind == "run.state-changed") | {time, story_id, to}' \
  > "$RUN_DIR/evidence/s2-moves.jsonl"
jq -c 'select(.kind == "request.refused")' "$FACTORY/requests.jsonl" > "$RUN_DIR/evidence/s2-refusals.jsonl"
```

**Pass when**: for each feature Story in `s1-factory-plan.yaml`, its first `to: claimed` time in
`s2-moves.jsonl` is after the `to: merged` time of each Setup Story in its `depends_on`; `s2-refusals.jsonl`
holds no `CF402` that names a Setup file.

## Cleanup

- [ ] Leave the scratch repo as it is; the next journey reset clears it  
- [ ] Copy every evidence file to the host before any host-to-guest sync; record the result in `spec-9-24`'s `## Verification`  
- [ ] Stop the court with `"$CELESTIA" stop`; stop the VM with `tart-box stop`; record the result only after `tart-box status` says `factory-lab is off`  
