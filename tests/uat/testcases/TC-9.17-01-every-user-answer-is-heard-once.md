# TC-9.17-01: Every User answer is heard, and each question is asked once

Proves CAP-17 on one live court: a second User comment on an answered Escalation reaches an Agent, a
Silver PR graded at a new SHA keeps one Escalation that closes when the PR merges, the Silver Escalation
names each new package, a planned package raises no flag, no Escalation asks about a merged PR,
`board_project_number = 0` stops the board sync, and `board_owner` points the sync at an org board.

**Status**: NOT RUN — the case needs a court on `factory-lab`, real Agent turns, and User comments on
GitHub. No block below has been executed.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`
synced into the guest, the scratch product repo at `$PRODUCT_ROOT`, and the Factory home at
`$FACTORY_HOME`. Every command runs in the guest login shell (`zsh -lic`), where `gh` is logged in as the
User's admin account of the scratch repo; the court itself uses the Factory App token. The court spends
real Claude Code tokens.

**Harness gate**: Control YES — the agent types User words into an Agent pane (`tmux -L celestia
send-keys -l`, then a separate `Enter`) and writes User comments, reviews and merges with the guest `gh`.
Observation YES — inbox items, `escalations.jsonl`, `github-watch.json`, `health.jsonl`, the runner log,
the issue states and comments on GitHub, and the grade records are read back; no assertion rests on what
an Agent says about itself.

**Priority**: Critical.

**Design ref**: `epics.md:2597-2622`; CAP-17 (`SPEC.md:204-211`); RD-7, RD-8, RD-13
(`reliability-decisions.md:74`, `:79`, `:107`); AD-14 (`ARCHITECTURE-SPINE.md:408`); D21
(`designs/README.md:233`); `designs/04-egress-api/github.md:42-44`; `designs/01-project-structure/configuration.md:22-23`.

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is on` (trust `tart list` if they differ)  
- [ ] The guest holds the Story 9.17 build: `grep -c board_owner "$PROJECT_ROOT/runtime/celestia/shared/domain/entities/config.py"` prints at least `1`  
- [ ] The run folder exists in the guest, outside the synced tree: `ls "$RUN_DIR/evidence"`  
- [ ] The court runs on the deployed tree: `"$CELESTIA" status` names the running Agents, and `$FACTORY_HOME/registry/runtime.json` names the SHA of the product's `.factory-runtime`  
- [ ] The guest `gh` is the User: `gh api user -q .login` prints `$USER_LOGIN`  
- [ ] The plan holds one feature Story, `$SILVER_STORY`, that adds a package and has no `dependencies`, and one feature Story, `$PLANNED_STORY`, that adds a package its `dependencies` list names  

Set the variables once:

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source in the guest}"
export PRODUCT_ROOT="${PRODUCT_ROOT:?export PRODUCT_ROOT to the scratch product repo}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run's folder}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo owner/name}"
export USER_LOGIN="${USER_LOGIN:?export USER_LOGIN to the User's GitHub login}"
export SILVER_STORY="${SILVER_STORY:?export SILVER_STORY to the Story id with an unplanned package}"
export PLANNED_STORY="${PLANNED_STORY:?export PLANNED_STORY to the Story id whose package is planned}"
export ORG_BOARD="${ORG_BOARD:-}"   # the org's Projects v2 number for scenario 6; empty = BLOCKED
export CELESTIA="$FACTORY_HOME/bin/celestia"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export OD_PANE="$(tmux -L celestia list-panes -a -F '#{pane_id} #{pane_title}' | awk '/Asmoday/{print $1; exit}')"
```

`OD_PANE` assumes the `teyvat` Term Set, where the Operations Director is Asmoday. Use the name the start
answer printed for any other Term Set.

## Scenario 1: a second User comment on an answered Escalation reaches an Agent

**Given** the Operations Director opened one `decision` Escalation, the User answered it, and the Operations Director recorded the answer, so `escalations.jsonl` holds `escalation.answered` and no `escalation.closed` for it  
**When** the User comments a second time on the same issue  
**Then** within two runner loops one `user-reply` inbox item for the Operations Director names that issue and that comment, and `github-watch.json` still lists the issue  
**And** a third runner loop writes no second item for the same comment  

Ask for the Escalation in the Operations Director's pane, as the User would:

```bash
tmux -L celestia send-keys -t "$OD_PANE" -l "UAT 9.17: open one decision Escalation asking me to pick A or B for a test, options A and B, default A, safe. Record my answer when it comes and do not close it."
tmux -L celestia send-keys -t "$OD_PANE" Enter
tests/uat/harness/wait_until.sh 600 20 -- sh -c \
  "grep -q 'UAT 9.17' '$FACTORY/escalations.jsonl'"
ISSUE=$(python3 -I -c 'import json,sys
for l in open(sys.argv[1]):
    d=json.loads(l)
    if d.get("kind")=="escalation.opened" and "UAT 9.17" in d.get("question",""): print(d["issue"])' \
  "$FACTORY/escalations.jsonl" | tail -1)
echo "$ISSUE" > "$RUN_DIR/evidence/s1-issue.txt"
gh issue comment "$ISSUE" --repo "$PRODUCT_REPO" --body "A"
tests/uat/harness/wait_until.sh 600 20 -- sh -c \
  "grep -q 'escalation.answered' '$FACTORY/escalations.jsonl' && grep -c 'escalation.answered' '$FACTORY/escalations.jsonl' | grep -qv '^0$'"
SECOND=$(gh issue comment "$ISSUE" --repo "$PRODUCT_REPO" --body "Change: B, please." | sed 's/.*issuecomment-//')
echo "$SECOND" > "$RUN_DIR/evidence/s1-second-comment.txt"
tests/uat/harness/wait_until.sh 180 15 -- sh -c \
  "grep -q 'user-reply:$SECOND' '$FACTORY/agents/operations-director/inbox.jsonl'"
grep "user-reply:$SECOND" "$FACTORY/agents/operations-director/inbox.jsonl" \
  > "$RUN_DIR/evidence/s1-second-reply-item.jsonl"
cp "$FACTORY/github-watch.json" "$RUN_DIR/evidence/s1-github-watch.json"
cp "$FACTORY/escalations.jsonl" "$RUN_DIR/evidence/s1-escalations.jsonl"
```

Wait until the watch has polled twice more (its `updated_at` moves on each loop), then count again:

```bash
for loop in 1 2; do
  BEFORE=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["updated_at"])' "$FACTORY/github-watch.json")
  tests/uat/harness/wait_until.sh 180 15 -- sh -c \
    "python3 -I -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))[\"updated_at\"]!=sys.argv[2] else 1)' '$FACTORY/github-watch.json' '$BEFORE'"
done
grep -c "user-reply:$SECOND" "$FACTORY/agents/operations-director/inbox.jsonl" \
  > "$RUN_DIR/evidence/s1-item-count.txt"
```

**Pass when**: `s1-second-reply-item.jsonl` holds one line with `"item":"user-reply"` whose `ref` names
`$ISSUE` and comment `$SECOND`; `s1-github-watch.json` `escalations` lists `$ISSUE`; and
`s1-item-count.txt` reads `1`.

## Scenario 2: a Silver PR keeps one Escalation, which closes on merge

**Given** `$SILVER_STORY`'s PR was graded Silver, so one `silver-review` Escalation issue is open for it  
**When** the User comments "Send it back to the Lab" with one small change, the Lab pushes a new head, and the PR is graded Silver again  
**Then** no new `factory:escalation` issue is opened for that PR; the first issue gets one new comment that names the new SHA; and `escalations.jsonl` holds `escalation.closed` with outcome `superseded by <sha12>` for the first record  
**And** after the User approves on that issue and the runner merges the PR, the issue is closed on GitHub and every `silver-review` record of that PR has `escalation.closed`  

```bash
PR=$(gh pr list --repo "$PRODUCT_REPO" --state open --json number,headRefName \
  -q ".[] | select(.headRefName | startswith(\"story/$SILVER_STORY-\")) | .number")
echo "$PR" > "$RUN_DIR/evidence/s2-pr.txt"
tests/uat/harness/wait_until.sh 1800 30 -- sh -c \
  "gh issue list --repo '$PRODUCT_REPO' --label factory:escalation --state open --json title -q '.[].title' | grep -q 'merging PR $PR'"
gh issue list --repo "$PRODUCT_REPO" --label factory:escalation --state all --json number,title,state \
  -q ".[] | select(.title | contains(\"PR $PR\"))" > "$RUN_DIR/evidence/s2-issues-before.json"
SILVER_ISSUE=$(python3 -I -c 'import json,sys; print(json.loads(open(sys.argv[1]).readline())["number"])' \
  "$RUN_DIR/evidence/s2-issues-before.json")
gh issue comment "$SILVER_ISSUE" --repo "$PRODUCT_REPO" \
  --body "Send it back to the Lab: add one docstring line to the new module."
```

Wait for the new head's grade, then read both sides:

```bash
tests/uat/harness/wait_until.sh 3600 30 -- sh -c \
  "grep -c '\"pr\": *$PR' '$FACTORY/grades/'*.jsonl 2>/dev/null | awk -F: '{s+=\$2} END{exit !(s>=2)}'"
gh issue list --repo "$PRODUCT_REPO" --label factory:escalation --state all --json number,title,state \
  -q ".[] | select(.title | contains(\"PR $PR\"))" > "$RUN_DIR/evidence/s2-issues-after-regrade.json"
gh issue view "$SILVER_ISSUE" --repo "$PRODUCT_REPO" --json comments \
  -q '.comments[] | .body[0:400]' > "$RUN_DIR/evidence/s2-issue-comments.txt"
grep '"escalation.closed"' "$FACTORY/escalations.jsonl" > "$RUN_DIR/evidence/s2-closed.jsonl"
gh issue comment "$SILVER_ISSUE" --repo "$PRODUCT_REPO" --body "Approve the merge."
tests/uat/harness/wait_until.sh 900 30 -- sh -c \
  "gh pr view $PR --repo '$PRODUCT_REPO' --json state -q .state | grep -q MERGED"
tests/uat/harness/wait_until.sh 180 20 -- sh -c \
  "gh issue view $SILVER_ISSUE --repo '$PRODUCT_REPO' --json state -q .state | grep -q CLOSED"
gh issue view "$SILVER_ISSUE" --repo "$PRODUCT_REPO" --json state,closedAt \
  > "$RUN_DIR/evidence/s2-issue-final.json"
cp "$FACTORY/escalations.jsonl" "$RUN_DIR/evidence/s2-escalations-final.jsonl"
```

**Pass when**: `s2-issues-after-regrade.json` holds exactly one issue (the same number as before);
`s2-issue-comments.txt` has a runner comment naming the new head's first 12 characters;
`s2-closed.jsonl` has one `superseded by` outcome; and `s2-issue-final.json` reads `"state":"CLOSED"`.

## Scenario 3: the Silver Escalation names each package, and a planned package raises no flag

**Given** scenario 2's Silver Escalation for `$SILVER_STORY`, and `$PLANNED_STORY`, whose `dependencies` in `factory-plan.yaml` list the package it adds  
**When** both PRs are graded  
**Then** the Silver Escalation's flag line reads `unplanned-dependency at <manifest>: <package> <version>` for each new package, its licence line reads a licence or `licence: not in the lock file`, and its recommendation names the packages  
**And** `$PLANNED_STORY`'s grade record holds no `unplanned-dependency` flag  

```bash
gh issue view "$SILVER_ISSUE" --repo "$PRODUCT_REPO" --json body -q .body \
  > "$RUN_DIR/evidence/s3-silver-body.md"
git -C "$PRODUCT_ROOT" fetch --quiet origin
git -C "$PRODUCT_ROOT" show origin/staging:.ai-aftifacts/implementation-artifacts/factory-plan.yaml \
  > "$RUN_DIR/evidence/s3-plan.yaml"
grep -h "\"story_id\": *\"$PLANNED_STORY\"" "$FACTORY/grades/"*.jsonl \
  > "$RUN_DIR/evidence/s3-planned-grade.jsonl"
```

**Pass when**: `s3-silver-body.md` matches `grep -E 'unplanned-dependency at [^:]+: [A-Za-z0-9_.-]+ '`
once per new package and holds `licence`; `s3-plan.yaml` shows `dependencies` under `$PLANNED_STORY`; and
`s3-planned-grade.jsonl` holds no `unplanned-dependency`.

## Scenario 4: no Escalation asks the User to act on a merged PR

**Given** the court ran scenarios 1-3, and the User merged at least one Setup PR to `main` during the run  
**When** every `factory:escalation` issue opened in this run is read  
**Then** none asks the User to merge, review or approve a PR that was already merged or closed when the issue was opened  

```bash
gh issue list --repo "$PRODUCT_REPO" --label factory:escalation --state all --limit 50 \
  --json number,title,createdAt,body > "$RUN_DIR/evidence/s4-escalations.json"
gh pr list --repo "$PRODUCT_REPO" --state all --limit 50 \
  --json number,state,mergedAt,closedAt > "$RUN_DIR/evidence/s4-prs.json"
python3 -I - "$RUN_DIR/evidence/s4-escalations.json" "$RUN_DIR/evidence/s4-prs.json" \
  > "$RUN_DIR/evidence/s4-stale.txt" <<'PY'
import json, re, sys
issues = json.load(open(sys.argv[1]))
prs = {p["number"]: p for p in json.load(open(sys.argv[2]))}
for issue in issues:
    for number in map(int, re.findall(r"#(\d+)", issue["title"] + " " + issue["body"][:600])):
        pr = prs.get(number)
        ended = pr and (pr["mergedAt"] or pr["closedAt"])
        if ended and ended < issue["createdAt"] and re.search(r"merge|approve|review", issue["title"], re.I):
            print(issue["number"], "asks about", number, "ended", ended)
PY
```

**Pass when**: `s4-stale.txt` is empty.

## Scenario 5: `board_project_number = 0` stops the board sync

**Given** the User committed `board_project_number = 0` to `.factory-runtime/config/factory.toml` on `main`, and the runner reloaded the config at its deploy  
**When** three runner loops pass and the Delivery Manager runs `celestia board status`  
**Then** the runner log holds no `the board sync failed` line after the reload, `health.jsonl`'s newest digest has no `board:sync` problem, and the board status request answers done with "no board is set" and no `gh project` call  

```bash
date -u +%FT%TZ > "$RUN_DIR/evidence/s5-reload-time.txt"
OLD_SHA=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["sha"])' "$FACTORY_HOME/registry/runtime.json")
git -C "$PRODUCT_ROOT" checkout -q main
git -C "$PRODUCT_ROOT" pull -q
sed -i '' 's/^board_project_number = .*/board_project_number = 0/' "$PRODUCT_ROOT/.factory-runtime/config/factory.toml"
git -C "$PRODUCT_ROOT" commit -q -am "chore: run without a Progress Board (UAT 9.17)"
git -C "$PRODUCT_ROOT" push -q origin main
tests/uat/harness/wait_until.sh 900 30 -- sh -c \
  "python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d[\"sha\"]!=sys.argv[2] else 1)' '$FACTORY_HOME/registry/runtime.json' '$OLD_SHA'"
for loop in 1 2 3; do
  BEFORE=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1]))["updated_at"])' "$FACTORY/github-watch.json")
  tests/uat/harness/wait_until.sh 180 15 -- sh -c \
    "python3 -I -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1]))[\"updated_at\"]!=sys.argv[2] else 1)' '$FACTORY/github-watch.json' '$BEFORE'"
done
awk -v t="$(cat "$RUN_DIR/evidence/s5-reload-time.txt" | tr 'T' ' ' | cut -c1-19)" '$0 >= t' \
  "$FACTORY_HOME/logs/runner.err.log" | grep -c "the board sync failed" \
  > "$RUN_DIR/evidence/s5-board-failures.txt"
tail -1 "$FACTORY/health.jsonl" > "$RUN_DIR/evidence/s5-health-last.jsonl"
grep '"board-status"' "$FACTORY/requests.jsonl" | tail -2 > "$RUN_DIR/evidence/s5-board-status.jsonl"
```

If no Agent ran `celestia board status` in the window, type in the Delivery Manager's pane: "UAT 9.17:
run `celestia board status` for the next Story you move, and tell me its answer."

**Pass when**: `s5-board-failures.txt` reads `0`; `s5-health-last.jsonl` holds no `board:sync`; and
`s5-board-status.jsonl` ends with a `request.done` whose outcome says no board is set.

## Scenario 6: `board_owner` points the sync at the org's board

**Given** the org that owns `$PRODUCT_REPO` has a Projects v2 board `$ORG_BOARD` the Factory App can write, and the User committed `board_owner = "<org>"` and `board_project_number = $ORG_BOARD`  
**When** the next Plan PR merges and the board sync runs  
**Then** `board.json` names the org as `owner` and `$ORG_BOARD` as `project_number`, the runner log has no `user.projectV2` line after the reload, and the board holds one item per Story  

**BLOCKED** when `$ORG_BOARD` is empty: on 2026-12-06 the org `bmad-labs` had no Projects v2 board, and a
board created with the Factory App token was refused by the agent's permission classifier on 2026-12-03.
The User creates the board first; then the case runs.

```bash
[ -n "$ORG_BOARD" ] || { echo "BLOCKED: no org board" > "$RUN_DIR/evidence/s6-result.txt"; exit 0; }
ORG="${PRODUCT_REPO%%/*}"
gh project view "$ORG_BOARD" --owner "$ORG" --format json > "$RUN_DIR/evidence/s6-board-before.json"
git -C "$PRODUCT_ROOT" pull -q
python3 -I - "$PRODUCT_ROOT/.factory-runtime/config/factory.toml" "$ORG" "$ORG_BOARD" <<'PY'
import re, sys
path, org, number = sys.argv[1:]
text = open(path).read()
text = re.sub(r"(?m)^board_project_number = .*$", f"board_project_number = {number}", text)
text = re.sub(r"(?m)^board_owner = .*$", f'board_owner = "{org}"', text) if "board_owner" in text else text + f'board_owner = "{org}"\n'
open(path, "w").write(text)
PY
git -C "$PRODUCT_ROOT" commit -q -am "chore: use the org Progress Board (UAT 9.17)"
git -C "$PRODUCT_ROOT" push -q origin main
tests/uat/harness/wait_until.sh 1800 30 -- sh -c \
  "python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); sys.exit(0 if d.get(\"owner\")==sys.argv[2] else 1)' '$FACTORY/board.json' '$ORG'"
cp "$FACTORY/board.json" "$RUN_DIR/evidence/s6-board-json.json"
gh project item-list "$ORG_BOARD" --owner "$ORG" --format json > "$RUN_DIR/evidence/s6-board-items.json"
grep -c "user.projectV2" "$FACTORY_HOME/logs/runner.err.log" > "$RUN_DIR/evidence/s6-user-lookups.txt"
```

**Pass when**: `s6-board-json.json` has `"owner"` equal to the org and `"project_number"` equal to
`$ORG_BOARD`; `s6-board-items.json` holds one item per plan Story; and `s6-user-lookups.txt` does not grow
after the config change. A `BLOCKED` line in `s6-result.txt` records the case as BLOCKED, not FAIL.

## Cleanup

- [ ] Restore `board_project_number` and `board_owner` in `factory.toml` on `main` to the values the case started from, with one User commit  
- [ ] Close the scenario 1 issue as the User if it is still open: `gh issue close "$ISSUE" --repo "$PRODUCT_REPO"`  
- [ ] Reset the scratch product's `staging` and `main` to the commits the case started from, only with the User's approval for that force-push  
- [ ] Stop the court with `"$CELESTIA" stop`; copy the run folder to the host; stop the VM with `tart-box stop` and check `tart-box status` says `factory-lab is off`  
- [ ] Record each scenario's result in the Story spec's `## Verification`: PASS, FAIL or BLOCKED, with the run folder  
