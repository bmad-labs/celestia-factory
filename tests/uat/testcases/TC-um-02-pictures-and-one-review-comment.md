# TC-um-02: A PR shows its change as a picture, and one comment holds the last Blueprint review

Proves `.ai-aftifacts/implementation-artifacts/spec-clear-github-messages.md` on one live court: a Story and a Setup
PR open with the "Your turn" line, the picture and the table above the Agent's text, a call with a missing or a
wrong `explanation` opens no PR, three reviewed heads of one Blueprint PR leave one comment, and GitHub draws
each picture with its title and its description.

**Status**: PASS 2026-12-31 for the body of the Story PR and for scenario 2, on the `gh` stand-in (VM, run `tests/uat/run/2026-12-31-03/`). **NOT RUN**: the Setup PR, the third head, and the pages on GitHub, because the browser of the guest has no GitHub sign-in.

**Host / environment**: the VM `factory-lab`, its scratch product `/Users/admin/uat/celestia-factory-test`
(its GitHub origin is the scratch repo, never the User's product repo), its Factory home and the `celestia`
CLI shim. The host is not the test bed.

**Harness gate**: Control FULL — the agent starts the court, types into a pane with `tmux send-keys -l`, and
merges on the scratch repo with `gh`. Observation FULL — the case reads each body from GitHub, and the rendered
page in the guest browser through `cua-vm`. The printed CLI answer is evidence only. The page needs
`tart-box gui`; a headless boot shows no window.

**Priority**: Critical.

**Design ref**: `04-egress-api/github.md` "Text the User reads", "The Blueprint review comment (D34)" and "The issue
Blueprint Changed"; `03-ingress-api/rpc/agent.pr.open.md`; FR-20; AD-16, AD-23.

## Environment

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the guest Factory checkout}"
export PRODUCT_REPO="${PRODUCT_REPO:?export PRODUCT_REPO to the scratch repo, owner/name}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the scratch Factory home}"
export FACTORY="$FACTORY_HOME/gate/state/.factory"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to the folder of this run}"
mkdir -p "$RUN_DIR/evidence"
# order <file> <part>...: prints `in order` when the file holds every part, each one after the part before it
order() { python3 - "$@" <<'PY'
import sys
body = open(sys.argv[1], encoding="utf-8").read()
places = [body.find(part) for part in sys.argv[2:]]
print("in order" if -1 not in places and places == sorted(places) else f"wrong: {places}")
PY
}
```

## Preconditions

- [ ] The VM is up with its window: `tart-box gui`, then `tart-box status` reports `factory-lab is on`  
- [ ] The guest checkout, the deployed runtime and the installed skills hold this change  
- [ ] The court runs, and the plan on `staging` holds one ready feature Story and one ready setup Story  
- [ ] `$FACTORY_HOME/registry/runtime.json` is kept; the case never deletes it  

---

### Scenario 1: a Story PR and a Setup PR show the change before the Agent's text

**Priority**: Critical

**Given** a Lab whose Dev Agent has built the feature Story, and one that has built the setup Story  
**When** each Dev Agent opens its PR as its skill says  
**Then** each body has these parts in this order: the summary, the "Your turn" line, the picture, the change table, `## Built`  
**And** the Story PR says that the Factory asks in a comment when it needs the User, and the Setup PR says that the User answers and then presses **Merge**  
**And** the page of each PR on GitHub draws the picture, with no error text in its place  

Set `STORY_PR` and `SETUP_PR` to the numbers of the two PRs.

```bash
for PR in "$STORY_PR" "$SETUP_PR"; do
  gh pr view "$PR" -R "$PRODUCT_REPO" --json body --jq .body > "$RUN_DIR/evidence/um02-s1-$PR.md"
done
order "$RUN_DIR/evidence/um02-s1-$STORY_PR.md" "**Your turn:** only when the Factory asks you in a comment here." \
  '```mermaid' "accTitle:" "accDescr:" "| What changes | Why |" "## Built" | tee "$RUN_DIR/evidence/um02-s1-story.txt"
order "$RUN_DIR/evidence/um02-s1-$SETUP_PR.md" "**Your turn:** when the Factory asks you here, answer it, and then press **Merge**." \
  '```mermaid' "accTitle:" "accDescr:" "| What changes | Why |" "## Built" | tee "$RUN_DIR/evidence/um02-s1-setup.txt"
```

**Pass when**: both files read `in order`, and the first text under the Agent's name in each body is the summary.
Save the `cua-vm` screenshot of each page as `evidence/um02-s1-<pr>.png`, and write one line that says what it shows.

---

### Scenario 2: a missing or a wrong explanation opens no PR

**Priority**: Critical

**Given** the number of open PRs of the scratch repo  
**When** a Dev Agent runs `celestia pr open` for a pushed Story branch with no PR, without `explanation`  
**And** the PO runs `celestia pr open` with `kind: plan` and an `explanation`  
**Then** both answers are `CF101` and name `explanation`  
**And** the number of open PRs is the same  

Read both answers from the transcripts under `$FACTORY_HOME/claude/projects/`, and copy those lines to
`evidence/um02-s2-answers.jsonl`.

---

### Scenario 3: three reviewed heads leave one review comment

**Priority**: Critical

**Given** one open Blueprint Change PR of the Architect that the Operations Director has reviewed  
**When** the Architect pushes a second and a third commit, and the Operations Director reviews each new head  
**Then** the PR has one comment with a Blueprint review, its id is the id of the first review, and its marker names the third head  
**And** `.factory/blueprint-reviews/<pr>/` holds three records  

Set `BLUEPRINT_PR` to the number of the PR. Run the first command after the first review, and the rest after the third.

```bash
reviews() { gh api "repos/$PRODUCT_REPO/issues/$BLUEPRINT_PR/comments" --paginate \
  --jq '.[] | select(.body | contains("key=blueprint-review:")) | "\(.id) \(.body | capture("key=blueprint-review:[0-9]+:(?<sha>[0-9a-f]{12})").sha)"'; }
reviews | tee "$RUN_DIR/evidence/um02-s3-first.txt"
reviews | tee "$RUN_DIR/evidence/um02-s3-last.txt"
gh pr view "$BLUEPRINT_PR" -R "$PRODUCT_REPO" --json headRefOid --jq '.headRefOid[0:12]' | tee "$RUN_DIR/evidence/um02-s3-head.txt"
ls "$FACTORY/blueprint-reviews/$BLUEPRINT_PR" | wc -l | tee "$RUN_DIR/evidence/um02-s3-records.txt"
```

**Pass when**: `um02-s3-last.txt` holds one line, its id is the id in `um02-s3-first.txt`, its SHA is the one in
`um02-s3-head.txt`, and `um02-s3-records.txt` reads `3`.

---

### Scenario 4: GitHub draws the pictures of the review and of the issue of the day

**Priority**: High

**Given** the PR of scenario 3  
**When** the PR merges, and the runner writes the issue `Blueprint Changed — <date>`  
**Then** the block of that PR is open when the page loads, and GitHub draws its picture there  
**And** the accessibility tree of the browser shows the `accTitle` and the `accDescr` of one drawn picture  

Read the accessibility tree with `get_window_state` of `cua-vm`. GitHub draws a picture in a frame of its own. When the
tree does not reach into that frame, write the last line as NOT PROVEN.
Save the screenshot of the issue page as `evidence/um02-s4-issue.png`, and write one line that says what it shows.

## Cleanup

- [ ] Close the scratch PRs and issues of this case  
- [ ] Copy `$RUN_DIR` to the host before any host-to-guest sync  
- [ ] Stop the VM with `tart-box stop`; write the result only after `tart-box status` says `factory-lab is off`  
