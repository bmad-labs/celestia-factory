# Celestia Factory — live demo runbook

A script for a live demo you run yourself. Each act gives the exact command, the exact output to expect,
what to say, and what to do when it fails.

| Profile | Length | Acts |
| --- | --- | --- |
| Short | 8 min | 1, 4, 5, 7 |
| **Core** | **18 min** | **1 to 8** |
| Deep | 35 min | 1 to 9 |

Read [What the demo claims](#what-the-demo-claims) before you book the room. It keeps the demo honest and
it is the strongest version of the pitch.

---

## What the demo claims

The Factory is built and every organ is tested. One thing is not yet proven: a complete Story built by the
court, from Story file to merged PR, with real Agents on a real repository.

| Claim | Evidence | Say it as |
| --- | --- | --- |
| Install, tool gate, login, start, five Agents, iTerm2 view | UAT on `factory-lab`, 2026-11-03 and 2026-11-10 | "This runs." |
| Records, wake, hooks, pause, resume, hold, stop, health | UAT 2026-11-01 and 2026-11-10, real processes and real sockets | "This runs and it leaves a trail." |
| One real Agent takes a real turn, answers in a Channel, saves | `TC-7.5-01`, 27 of 27 checks PASS, run `2026-11-09-05`, live turns | "The Agents are real, not a simulation." |
| PR grade, merge to staging, holdouts, GitHub writes | Tests against a local bare repo and a stand-in GitHub | "Every organ is tested. The first full shift is the next milestone." |
| Full Story, end to end, real Agents, real repo | Not yet run | Do not demo it. Say it is the next milestone. |

Say the limit out loud, once, early. It buys more credibility than any slide.

---

## Kit

| Item | Why |
| --- | --- |
| Mac with iTerm2, tmux, `uv`, Node 26, `gh` | the Factory's host |
| Claude Code subscription, signed in to the Factory's pinned 2.1.308 install | the Agents' model |
| A product repo on `github.com` you own | the Factory works on a real repo |
| GitHub App installed on that repo, private key in the keychain | every Factory write to GitHub |
| `docs/demo/blueprint/` from this repo | the Blueprint you hand over |
| This runbook, on a second screen or printed | you |
| iTerm2: **open tmux windows as tabs** | otherwise each tmux window opens as its own window |

Two iTerm2 settings decide what the audience sees. Set them once:

1. **Turn off the Claude Code integration** if the Chat / Diff / Code Review bar is in the way:
   **iTerm2 > Uninstall Claude Code Integration**. It removes the workgroup, its toolbar and the triggers
   that enter it when `claude` starts. Re-install from the same menu when you want it back.
2. **Open tmux windows as tabs**, so `Factory` and `Labs` share one window:
   **Settings > General > tmux**. If iTerm2 still opens two windows, that setting is the one to check.

Set these once per session:

```sh
export DEMO_REPO="$HOME/Projects/linklet-demo"          # the product repo
export DEMO_SLUG="<owner>-linklet-demo"                  # owner-name of the GitHub remote
export CELESTIA="$HOME/.celestia/$DEMO_SLUG/bin/celestia"
export BLUEPRINT="$DEMO_REPO/.ai-aftifacts/planning-artifacts"
export FACTORY_REPO="/path/to/celestia-factory"          # this repo, for Act 9
```

Check both before you start. Each prints its word only when the path is right:

```sh
test -x "$CELESTIA" && echo "cli ok"
test -d "$BLUEPRINT" && echo "blueprint ok"
```

---

## The night before

Do this once. It is not part of the demo.

### 1. Create the product repo and add the Blueprint

```sh
mkdir -p "$DEMO_REPO" && cd "$DEMO_REPO" && git init -b main
mkdir -p .ai-aftifacts
cp -R "/path/to/celestia-factory/docs/demo/blueprint" .ai-aftifacts/planning-artifacts
git add -A && git commit -m "docs: add the Linklet Blueprint"
gh repo create linklet-demo --private --source=. --push
```

`gh repo create` prints the remote. Confirm it is `<owner>/linklet-demo`, then set `DEMO_SLUG` to
`<owner>-linklet-demo`.

### 2. Install the Factory in that repo

```sh
cd "$DEMO_REPO"
npx celestia-factory install --stack python
```

The output names the version, the path of the `celestia` command and the preset it wrote. Put the command's
folder on `PATH`, or call the file by its full path as `$CELESTIA` does.

The runner deploys `.factory-runtime/` **from `origin/main`**, never from your working tree. A runtime change
that is only committed locally, or only on `staging`, does not reach the agents.

### 3. Create the GitHub App and put its key in the keychain

Follow `docs/setup-github-app.md` in the Factory repo, sections 1 to 4. The service name must be
`celestia.<owner>-<name>.app-key`, with `<owner>-<name>` from the remote, not from the folder name.

Verify without printing the key:

```sh
security find-generic-password -s "celestia.$DEMO_SLUG.app-key" >/dev/null && echo "key present"
```

### 4. Sign in Claude Code

```sh
"$CELESTIA" auth
```

Expected: `Claude Code is logged in (claude.ai).` If it says a login waits, run `"$CELESTIA" login`, sign
in at the printed URL, then `"$CELESTIA" login --code <code>` with the code the page shows.

### 5. Dry run

Run the whole of Acts 4 to 8 once, alone. Then clean up:

```sh
"$CELESTIA" stop
rm -rf "$HOME/.celestia/$DEMO_SLUG/registry" "$HOME/.celestia/$DEMO_SLUG/work"
git -C "$HOME/.celestia/$DEMO_SLUG/gate" worktree remove --force "$HOME/.celestia/$DEMO_SLUG/gate/state"
git -C "$HOME/.celestia/$DEMO_SLUG/gate" branch -D factory/state
git -C "$HOME/.celestia/$DEMO_SLUG/gate" fetch origin --prune
git -C "$HOME/.celestia/$DEMO_SLUG/gate" push origin --delete factory/state
```

The last three lines matter. `factory/state` keeps every record, including last week's open Escalation. A demo
that starts with `1 question for you` about a fault you fixed is worse than no demo. A fresh `start` builds
the branch again.

A dry run costs a few cents of subscription use and removes every surprise.

---

## Ten minutes before

```sh
cd "$DEMO_REPO" && "$CELESTIA" install-check --tools-only && "$CELESTIA" auth && "$CELESTIA" status
```

The tool gate checks the tools only. Install BMAD-METHOD 6.12.4 in the product, commit and push
`.claude/skills`, then run the full `celestia install-check` before `start`. The full check reads the
checkout; `start` reads `origin/staging`, so an unpushed skill still refuses the start.

| Check | Expected | If not |
| --- | --- | --- |
| `install-check --tools-only` | five `ok` lines, then `All 5 tools pass.` | fix the named tool; the install line is printed |
| `auth` | `Claude Code is logged in (claude.ai).` | Act 3 covers the login |
| `status` | `Stopped. No Agent runs.` | `"$CELESTIA" stop`, then check again |

Open a second terminal in `$DEMO_REPO` for the record walk. Put the iTerm2 window on the projector, full
screen, and zoom the font up one step. The Agents' panes are the show.

---

## Act 1 — The problem (1 min)

Say this, in your own words:

> Coding agents made me faster at writing code and slower at everything else. Five sessions at once is
> five things to watch. Celestia Factory takes the other road: one planning document in, reviewed and
> merged code out, and I am asked only when a decision is mine to make.
>
> Everything you will see runs on this Mac. Five Claude Code sessions, a real git repo, real records on
> disk.

Point at the terminal. Do not explain the architecture yet.

---

## Act 2 — Install and the tool gate (3 min)

```sh
cd "$DEMO_REPO"
"$CELESTIA" install-check --tools-only
```

Expected, five lines then a summary, in this shape:

```
uv: found 0.11.21, minimum 0.11, ok
tmux: found 3.6b, minimum 3.6b, ok
git: found 2.54.0, minimum any, ok
gh: found 2.103.0, minimum 2.103, ok
claude (/Users/you/.celestia/tools/claude/2.1.308/claude): found 2.1.308, minimum any, ok
All 5 tools pass.
```

Say this:

> The Factory pins its own Claude Code, separate from mine, so an upgrade cannot break a run in the middle
> of a Story. The gate runs before anything is copied, and it refuses on a missing tool. It never half
> installs.

If a line is red, say so and stop. The gate is the point.

---

## Act 3 — Sign in (1 min, skip if prep step 4 is green)

```sh
"$CELESTIA" auth
```

If it says logged in, skip to Act 4 and say: "already signed in, so the demo does not spend your time on a
browser."

If not:

```sh
"$CELESTIA" login
```

Say: "This prints the sign-in URL and holds it. There is no port to forward and no file to edit, because the
redirect is on platform.claude.com, not on this laptop." Sign in, then:

```sh
"$CELESTIA" login --code <code>
"$CELESTIA" auth
```

Do not read the code out loud. Do not put it in a file.

---

## Act 4 — Start the court (3 min)

```sh
"$CELESTIA" start "$BLUEPRINT"
```

Expected, one paragraph:

```
Started on /Users/you/Projects/linklet-demo/.ai-aftifacts/planning-artifacts. Agents running: Nahida,
Zhongli, Domain Keeper, Neuvillette, Asmoday. Warning: the Blueprint has no spec; the Factory goes on
without them. No health problem. Opened the Factory view in iTerm2 (Factory and Labs tabs).
```

The warning is real and it is good demo material: a missing intent, PRD, architecture or technical design
refuses the start; a missing spec is one warning and the work goes on. Plan first, refuse only on what makes
the work impossible.

iTerm2 opens. Two tabs:

- **Factory**: the five shared Agents, as five split panes, each a live Claude Code session.
- **Labs**: empty until the first Story, with one pane that says so. The first Lab Agent replaces that pane.

Say this:

> Two tabs, one per group. The court on the left; the Labs open on the right when a Story starts. Each Agent
> is a pane, so I see all five at once, and I still have their output in front of me.

```sh
"$CELESTIA" status
```

Expected, three lines:

```
Running. 5 working.
Budget used today: 0 %. No health problem.
No question for you.
```

Say: "Three lines at most. What runs, what it costs, what needs me. That is the whole user interface."

---

## Act 5 — The PO takes the Blueprint (6 min)

Stay in the iTerm2 window. Open Nahida's tab.

What happens, in this order:

1. Nahida reads her Handover Note, then her Memory, then the User Priorities, then the Blueprint glossary.
2. She reads `intent/`, `prds/`, `architecture/` and `design/` in the Blueprint.
3. She posts her understanding and the gaps she found, then splits the work into Epics and Stories in BMAD
   format.

Point at the tab as each line appears. Say this:

> She is reading the same four documents a human team would read. She will write back what she understood
> and what she thinks is missing, before she plans anything. That is the check that catches a Blueprint
> nobody could build.

Wait for the plan. It is the slowest part of the demo and it is the part worth watching. If the room goes
quiet, use the time:

> Two Agents never see each other's work. The Dev Agent writes code; a second Agent uses the app like a
> customer and runs the holdout scenarios, checks I wrote and the Dev Agent never sees.

### If it takes longer than four minutes

Do not apologise and do not restart. Move to Act 6 and come back. The work continues behind you; that is
the product.

---

## Act 6 — The approval gate (3 min)

Nahida stops and asks you to approve the split. The question arrives in her pane and in `status`:

```sh
"$CELESTIA" status
```

Expected, third line changed to `1 question for you.` or to name the blocked Agent.

Say this:

> This is the only interruption in the whole planning phase. It comes with the split, the assumptions, and
> what she could not decide. I answer in the pane, in one line, and the Factory moves.

Answer it in the pane. If the question is a real one, answer it as you would in a real project — the demo is
more convincing when you do not perform.

Then:

```sh
"$CELESTIA" status
```

Expected: the question line is gone.

### If no question comes

Say: "She had no open question, so she goes on without me. That is the normal case." Move to Act 7.

---

## Act 7 — The audit trail (3 min)

This is the part that lands with engineers. Use the second terminal.

```sh
STATE="$HOME/.celestia/$DEMO_SLUG/gate/state"
cd "$STATE" && git log --oneline -5
```

Expected: one commit a minute while the Factory works, on branch `factory/state`.

```sh
ls "$STATE/.factory" && ls "$STATE/.factory/channels"
```

Expected: `channels/`, `agent/`, `runs/`, `reviews/`, `health.jsonl`, `escalations.jsonl`, and
`channels/general.jsonl`.

```sh
tail -3 "$STATE/.factory/channels/general.jsonl" | python3 -m json.tool --json-lines
```

Say this:

> Every action is one JSON line: who, when, what kind, which request. Not a log we wrote for the demo — the
> state the Agents read and write. The dev agent's code, the validator's verdict, the reviewer's grade, the
> merge: all of it is here, and `git log` on this branch shows when.

```sh
"$CELESTIA" status --json | python3 -m json.tool | head -30
```

Say: "Same facts, machine-readable. The status line, the CLI and the records never disagree, because they
read one source."

---

## Act 8 — Stop cleanly (2 min)

```sh
"$CELESTIA" stop
```

Expected: `Stopping. Each Agent saves its work first.` with its health clause after it, then a progress
line every 5 s that names how many Agents are still saving and how long the wait has run, then
`Stopped. No Agent runs.` This can take up to three minutes. Say that before you run it:

> Stop is not a kill. Each Agent writes a diary entry, saves its memory and reports. Then the session ends.

While it runs, take questions.

---

## Act 9 — Optional, deep profile (17 min)

Each item is a recording or a live read. Do not run the Story pipeline.

Run this act from a terminal in the Factory repo:

```sh
cd "$FACTORY_REPO"
```

### 9a. The review grade (4 min)

Three real graded PRs, one line each. Read them in this order.

```sh
python3 - <<'PY'
import json, pathlib
for path in (
    "tests/uat/run/2026-11-07-10/evidence/7102-after-3/runs/grades.jsonl",
    "tests/uat/run/2026-11-05-15/evidence/tc-5801-grades.json",
    "tests/uat/run/2026-11-05-09/evidence/tc-5601-grades.json",
):
    text = pathlib.Path(path).read_text()
    rows = [json.loads(line) for line in text.splitlines()] if path.endswith(".jsonl") else json.loads(text)["data"]["records"]
    for row in rows:
        print(row["story_id"], row["grade"], row["failed_checks"], row["risk_flags"])
PY
```

Expected:

```
7-1 gold [] []
5-8 silver [] [{'flag': 'always-review', 'path': 'src/auth/login.py'}]
5-6 bronze ['factory-quality'] []
```

Say this:

> Gold merges alone. Silver waits for me, because a risk flag fired: this one touched a login path the team
> marked always-review. Bronze goes back to the lab, because a check failed. The grade is a record, not an
> opinion in a chat, and the reason is in the record beside it.

### 9b. The help ladder (3 min)

```sh
python3 - <<'PY'
import json, pathlib
path = pathlib.Path("tests/uat/run/2026-11-04-06/evidence/diag/tc-4706-help-records.jsonl")
for line in path.read_text().splitlines():
    record = json.loads(line)
    print(record["kind"], "| step:", record.get("step"), "| helper:", record.get("helpers"))
    print("  blocked:", (record.get("blocked") or "")[:90])
    print("  already tried:", (record.get("tried") or "")[:90])
PY
```

Expected:

```
help.opened | step: lab | helper: ['lab-1-dev']
  blocked: The app did not start twice; see /tmp/cfuat-37/home/work/lab-1/validator/app-start-c1d70f3
  already tried: Started the app from a clean checkout of c1d70f39567630dc0324443dd16a1f6f8a02c2d1, then re
```

Say this:

> An Agent that is stuck does not sit silent. It opens a help request that names what it tried, who it asked
> and the file to look at. Lab, then delivery manager, then me. Five minutes a rung. Every step is a record,
> so I can see whether it was the Agent or the product that was slow.

### 9c. The daily review (4 min)

Show the operations director's report and its improvement PR list from
`.ai-aftifacts/implementation-artifacts/epic-7-retro-2026-11-08.md`. Say: "Every day Asmoday reads the
factory's own history and proposes small changes. I approve them like any other PR."

### 9d. The numbers (2 min)

| Fact | Number |
| --- | --- |
| Build plan | 7 epics, 76 stories |
| Tests | 5,828 unit and integration, plus UAT on a real VM |
| Agents | 5 shared seats, plus one dev and one validator per lab |
| Runner tick / loop | 5 s / 60 s |
| Record kinds | 45 |

Read them from `tests/uat/test-plan.md` and the last full-suite run before you quote them.

---

## Failure playbook

| Symptom | Cause | Do this |
| --- | --- | --- |
| `CF612` and a URL on `start` | Claude Code is signed out | Act 3, then `start` again |
| `CF607` on `install` | a tool is missing or too old | read the install line it prints, fix, rerun |
| `uv is missing; run brew install uv` | shell PATH has no `uv` | start from a login shell, or `export PATH="/opt/homebrew/bin:$PATH"` |
| `the Factory runner is not running` | no runner for this repo | `"$CELESTIA" start "$BLUEPRINT"` |
| `Open the Factory view with: … (the tmux session factory is not running)` | the shell had no `tmux` on its PATH | run the command from a login shell |
| `Open the Factory view with: … (-2740)` | iTerm2 was closed, so AppleScript had no dictionary | open iTerm2 once, then run `celestia open` |
| Two iTerm windows instead of two tabs | iTerm2 opens each tmux window in its own window | turn on **Settings > General > tmux → open tmux windows as tabs** |
| A Chat / Diff / Code Review bar in every pane | iTerm2's Claude Code integration workgroup | **iTerm2 > Uninstall Claude Code Integration** |
| An Agent pane sits empty | its session is still starting | wait 30 s; `status` names it as starting |
| `status` names a health problem | a real, current fault | read the line; it says what is wrong and who owns it |
| Stop takes minutes | each Agent is saving | say so; it is working |
| Nothing happens after `start` | iTerm2 did not open the view | `"$CELESTIA" open` |

**Never** restart the Factory mid-story to "fix" a slow Agent. Pause, show `status`, and explain. A demo
that shows the real state is better than one that shows a fresh start.

---

## After the demo

```sh
"$CELESTIA" stop
```

Then, if you want the next demo to be a clean court:

```sh
rm -rf "$HOME/.celestia/$DEMO_SLUG/registry" "$HOME/.celestia/$DEMO_SLUG/work"
git -C "$HOME/.celestia/$DEMO_SLUG/gate/state" fetch origin
git -C "$HOME/.celestia/$DEMO_SLUG/gate/state" reset --hard origin/factory/state
```

Keep `secrets/` and the keychain item. They are the GitHub App.

---

## Q&A ammunition

| Question | Answer |
| --- | --- |
| "Does it merge to main?" | No. Gold merges to `staging`. You move a tested release to `main`, or turn that on. |
| "What if an Agent goes wrong?" | Every run is a record. The readiness grade drops after a merge, and a fix story opens. |
| "What stops it editing my planning docs?" | Protected paths, enforced by a permission rule and a hook. Changes arrive as PRs you merge. |
| "How do I trust the tests?" | The dev agent never sees the holdout scenarios. A permission rule and a hook keep them out. |
| "What does it cost?" | It runs on your subscription. The status line shows today's share, and the budget guard stops new claims at the limit. |
| "Can two stories run at once?" | Yes, one per lab, up to the lab limit. Domains never share a worktree. |
| "Is it macOS only?" | The first version, yes. launchd and iTerm2 are in the control path. |

---

## Demo assets in this repo

| Path | What it is |
| --- | --- |
| `docs/demo/blueprint/` | the Linklet Blueprint you hand to the PO |
| `docs/demo/setup.sh` | local prep: copy the Blueprint, install, run the checks |
| `tests/uat/test-plan.md` | every case and verdict, the source of the numbers |
| `tests/uat/run/2026-11-09-05/` | the live Agent run: the interview case, 27 of 27 |
| `tests/uat/run/2026-11-10-03/` | the health-aging run on the VM |
