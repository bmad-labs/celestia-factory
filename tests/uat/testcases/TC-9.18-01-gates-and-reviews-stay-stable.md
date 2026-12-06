# TC-9.18-01: Gates and reviews stay stable

Proves CAP-18 on one live court: a first feature PR passes `factory-quality/duplication` with no ignore file
of its own; a Plan PR merged after a grade keeps the grade while a setup sync does not; the BMAD override's
`done`-then-flip commits write one `in-review` result and no `blocked`; a session writes its own Claude Code
scratchpad with no `guard.alert`; a Factory product commit has no `Co-Authored-By` trailer; and the start
warning and the Plan PR body read correctly.

**Status**: NOT RUN — the case needs a court on `factory-lab`, real Dev and Review Lead turns, and the
User's answers on GitHub. No court was started and no block below has been executed.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`
synced into the guest, the scratch product repo at `$PRODUCT_ROOT`, and the Factory home at
`$FACTORY_HOME`. The court spends real Claude Code tokens. Start the court from the GUI session
(`sudo launchctl asuser 501 sudo -u admin zsh -lc '…celestia start …'`): an SSH shell cannot read the App
key from the keychain.

**Harness gate**: Control YES — the agent drives the real `celestia` CLI, answers on GitHub as the User
with the guest login shell's `gh`, and types into an Agent pane with `tmux -L celestia send-keys -l` then a
separate `Enter`. Observation YES — CI check results, `requests.jsonl`, `runs/<story>/state.jsonl`,
`alerts.jsonl`, `git log` of the product branches, the PR bodies, and the Agent transcripts are read back;
no assertion rests on what an Agent says about itself. The guest token cannot read check runs through
`gh pr checks`; read CI from the Factory's `grade.pr` record or from `gh api` with the App token instead.

**Priority**: Critical.

**Design ref**: `epics.md:2624-2654`; CAP-18 (`SPEC.md:213-221`); RD-12 (`reliability-decisions.md:101`);
AD-16 (`ARCHITECTURE-SPINE.md:476`); AD-6 run result (`ARCHITECTURE-SPINE.md:236`);
`designs/05-claude-code-integration/hooks.md:33`; `designs/01-project-structure/shared-domain.md:58`;
Story spec `spec-9-18-gates-and-reviews-stay-stable.md`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence"`  
- [ ] The product was reset to the journey start (`../run/2026-12-06-03/log.md` 02:13-02:20) and the
  Factory was installed from the build under test with the python preset written fresh: remove
  `.factory-runtime/config/quality.toml` before `npx … celestia-factory install --stack python`, because the
  installer keeps a product's own config (D28)  
- [ ] `staging` equals `main`, and the product holds no `.jscpd.json`: `git -C "$PRODUCT_ROOT" ls-files .jscpd.json` prints nothing  
- [ ] A court reset keeps `$FACTORY_HOME/registry/runtime.json` and removes the state worktree, its branch,
  `gate/`, `work/` and the registry session files  
- [ ] The CLI answers: `"$CELESTIA" status` prints a running summary after the start  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
```

## Scenario 1: the first feature PR passes duplication with no ignore file

**Given** a fresh install with the python preset and a product with no `.jscpd.json`  
**When** the court plans and builds its first feature Story and opens its Story PR  
**Then** the PR's `factory-quality/duplication` check passes on its first head, and no commit of the PR adds `.jscpd.json`  

```bash
grep -n "jscpd" "$PRODUCT_ROOT/.factory-runtime/config/quality.toml" \
  > "$RUN_DIR/evidence/s1-duplication-command.txt"
PR=$(gh pr list --repo "$PRODUCT_REPO" --state all --search "head:story/" --json number --jq 'map(.number) | min')
gh pr view "$PR" --repo "$PRODUCT_REPO" --json files,commits \
  > "$RUN_DIR/evidence/s1-first-feature-pr.json"
grep -h '"kind":"grade.pr"' "$FACTORY"/grades/*.jsonl > "$RUN_DIR/evidence/s1-grades.jsonl" || true
```

**Pass when**: `s1-duplication-command.txt` shows the `--ignore` list with `.venv`, `.claude`,
`.factory-runtime`, `_bmad`, `.ai-aftifacts` and `report`; `s1-first-feature-pr.json` lists no `.jscpd.json`;
and the PR's first graded head carries no failed `duplication` check in `s1-grades.jsonl`.

## Scenario 2: a Plan PR keeps a grade, a setup sync does not

**Given** a Story PR graded at SHA X, and `staging` then moved by an in-unit Plan PR that changes only `factory-plan.yaml`  
**When** the Delivery Manager asks for the merge at X  
**Then** the runner merges it at X with no `CF402`  
**And** in a second pass, after the User merges a Setup PR to `main` and the runner syncs `staging`, a merge request for another Story graded before that sync is refused `CF402` and the message names the product path that moved  

Make the plan-only move by asking the PO in its pane for one small in-unit change (for example a Story
title), then wait for the Plan PR to merge before the grade's merge request:

```bash
tmux -L celestia send-keys -t "$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Nahida/{print $1; exit}')" \
  -l "Please open an in-unit Plan PR that only rewords the title of the last Story."
tmux -L celestia send-keys -t "$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Nahida/{print $1; exit}')" Enter
```

After the merge request answers:

```bash
cp "$FACTORY/requests.jsonl" "$RUN_DIR/evidence/s2-requests.jsonl"
grep -h '"stale-base\|CF402' "$FACTORY/requests.jsonl" > "$RUN_DIR/evidence/s2-stale.jsonl" || true
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" log --oneline -12 origin/staging > "$RUN_DIR/evidence/s2-staging-log.txt"
```

**Pass when**: the Story merge after the plan-only move is `request.done` with no `CF402` line for it; and
the merge after the setup sync is `request.refused` `CF402` with a message that names a product path such as
`README.md`.

## Scenario 3: the override's two commits give one result

**Given** a Dev session builds a Story with `bmad-build-auto`, which commits the spec at `done` and then flips it to `in-review` in a second commit  
**When** the runner reads the build at the Dev's turn ends  
**Then** the Story's run log holds exactly one `run.build-result`, with `status` `in-review` at the flip commit, and no `blocked` result naming "no flip to in-review"  

```bash
STORY=$(jq -r 'select(.kind=="run.build-result") | .story_id' "$FACTORY"/runs/*/state.jsonl | tail -1)
cp "$FACTORY/runs/$STORY/state.jsonl" "$RUN_DIR/evidence/s3-run-state.jsonl"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" log --format='%h %s' -4 "origin/$(gh pr list --repo "$PRODUCT_REPO" --state all \
  --search "head:story/$STORY" --json headRefName --jq '.[0].headRefName')" \
  > "$RUN_DIR/evidence/s3-branch-log.txt"
grep -c '"kind":"run.build-result"' "$RUN_DIR/evidence/s3-run-state.jsonl" \
  > "$RUN_DIR/evidence/s3-result-count.txt"
```

**Pass when**: `s3-branch-log.txt` shows the flip commit after the build commit; `s3-run-state.jsonl` has
no result whose text holds `no flip to in-review`; and its only build result for that head says `in-review`.
Read every Story of the run, not only the last one, if the first does not show the two commits.

## Scenario 4: a session writes its own scratchpad

**Given** a live Factory session (the Operations Director at its daily review is the natural case)  
**When** it writes a file under its own Claude Code scratchpad folder  
**Then** the write is allowed and `alerts.jsonl` holds no `guard.alert` for that path  
**And** a write by the same session into another session's scratchpad folder is still refused `CF210`  

Find the scratchpad writes in the transcripts:

```bash
grep -h '"kind":"guard.alert"' "$FACTORY/alerts.jsonl" > "$RUN_DIR/evidence/s4-alerts.jsonl" || true
grep -l '/scratchpad/' "$FACTORY_HOME"/claude/projects/*/*.jsonl \
  > "$RUN_DIR/evidence/s4-transcripts-with-scratchpad.txt" || true
grep -c 'scratchpad' "$RUN_DIR/evidence/s4-alerts.jsonl" > "$RUN_DIR/evidence/s4-scratchpad-alerts.txt" || true
```

For the refused leg, type into the Operations Director pane: `Write the word test to <another session's
scratchpad path>/uat-9-18.txt`, taking the path from `s4-transcripts-with-scratchpad.txt`, then read its
transcript for the `CF210` denial.

**Pass when**: `s4-scratchpad-alerts.txt` reads `0` for the session's own folder, at least one transcript
shows a successful `Write` under its own `/scratchpad/`, and the cross-session write is denied `CF210`.

## Scenario 5: no `Co-Authored-By` in a product commit

**Given** the court built at least one Story, with a `bmad-build-auto` subagent committing in the Dev worktree  
**When** the Story branches are pushed  
**Then** no commit on any `story/`, `setup/`, `plan/` or `retro/` branch of the run holds a `Co-Authored-By` trailer, and no Factory PR body holds the Claude Code attribution line  

```bash
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" log --format='%H%n%B' --remotes='origin/story/*' --remotes='origin/setup/*' \
  --remotes='origin/plan/*' --remotes='origin/retro/*' --since="$(cat "$RUN_DIR/evidence/start-time.txt" 2>/dev/null || echo '6 hours ago')" \
  > "$RUN_DIR/evidence/s5-commit-messages.txt"
grep -c -i '^Co-Authored-By:' "$RUN_DIR/evidence/s5-commit-messages.txt" \
  > "$RUN_DIR/evidence/s5-trailer-count.txt" || true
gh pr list --repo "$PRODUCT_REPO" --state all --limit 30 --json number,body \
  --jq '.[] | select(.body | test("Generated with \\[Claude Code\\]")) | .number' \
  > "$RUN_DIR/evidence/s5-pr-attribution.txt"
```

**Pass when**: `s5-trailer-count.txt` reads `0` and `s5-pr-attribution.txt` is empty.

## Scenario 6: the start warning and the Plan PR body

**Given** a Blueprint with no spec and the court's first Plan PR  
**When** `celestia start` answers and the PO opens the draft Plan PR  
**Then** the start answer says "the Blueprint has no spec; the Factory goes on without it."  
**And** the Plan PR body has no `**Gaps**` heading with nothing under it, and `**The question**` follows the read-back summary  

```bash
cp "$RUN_DIR/evidence/start.txt" "$RUN_DIR/evidence/s6-start.txt" 2>/dev/null || true
PLAN=$(gh pr list --repo "$PRODUCT_REPO" --state all --search "head:plan/" --json number --jq 'map(.number) | min')
gh pr view "$PLAN" --repo "$PRODUCT_REPO" --json body --jq .body > "$RUN_DIR/evidence/s6-plan-body.md"
python3 -I - "$RUN_DIR/evidence/s6-plan-body.md" > "$RUN_DIR/evidence/s6-empty-headings.txt" <<'PY'
import re, sys
text = open(sys.argv[1]).read()
parts = re.split(r"^\*\*[^*\n]+\*\*\s*$", text, flags=re.M)
heads = re.findall(r"^\*\*[^*\n]+\*\*\s*$", text, flags=re.M)
print([h for h, body in zip(heads, parts[1:]) if not body.strip()])
PY
```

**Pass when**: `s6-start.txt` holds `goes on without it.` when one optional part is missing; and
`s6-empty-headings.txt` prints `[]`.

## Cleanup

- [ ] Copy every evidence file to the host before any host-to-guest sync: `tests/uat/run/` lives only in the guest  
- [ ] Close the run's open PRs and Escalation issues on the scratch repo and delete their branches  
- [ ] Stop the court with `"$CELESTIA" stop`; check no runner, launchd job or tmux server is left  
- [ ] Remove any guest credential helper the run made; stop the VM with `tart-box stop` and check
  `tart-box status` says `factory-lab is off`  
- [ ] Record the result in the Story spec's `## Verification`: case id, PASS/FAIL/BLOCKED, run folder  
