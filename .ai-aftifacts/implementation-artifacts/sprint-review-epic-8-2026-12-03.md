# Sprint review — Epic 8, "The court survives a live run"

Date: 2026-12-03. Host: `factory-lab` (Tart VM, macOS, window up).
Presenter: build leader. Audience: the User.

## 1. Why this epic existed

A live run on 2026-11-10 found six defects that each stopped the court from finishing a real job. Epic 8
was not a feature epic: it was the repair list from that run, with one acceptance criterion per defect.

## 2. What shipped

| Story | Commit | The defect it removes |
| --- | --- | --- |
| 8.1 contacts seed | `5084dac` | A fresh court had no `.factory/contacts.json`, so every Agent began without its list |
| 8.2 ask before the Plan PR | `f7dafd3` | The PO opened the Plan PR and then asked, so no Decision Record could exist when the PR opened |
| 8.3 plan names the spec | `6b6cbd4` | The plan named no spec, so the approved head had no `SPEC.md` and a later commit broke the approved head |
| 8.4 stop names the Agent | `8d73e9f` | `celestia stop` gave no sign of which Agent it was waiting for |
| 8.5 sign-in before first start | `2a1eac7` | `celestia auth` answered `CF601` with no runner, so a new machine could not read its sign-in |
| 8.6 one window, two tabs | `808116f` | `celestia open` trusted iTerm2's prefs and told the User it had opened a view that was already there |

Two follow-up fixes landed after the epic's last Story, both found by running it:

| Fix | Commit | What it corrects |
| --- | --- | --- |
| PO step 6 | `26236a2` | The PO held a Plan PR for a merge request the User's answer had told it to hold, and could not record the release at the same head |
| split record schema | `ffe8b21` | A `split` Decision Record could name only its work unit, so it could never match the gate that needs the PR and its head |

## 3. The demo

Five beats, run live on the guest. Each one is a user-visible result, not a test.

See `## 5. Demo results` for the exact output of this run.

## 4. Numbers

| Measure | Value |
| --- | --- |
| Tests at `2b1c33a` | 5,986 pytest, 36 node, ruff clean |
| Commits in the epic range | 52 |
| Independent review reports | 45 |
| Triage files (one per fix round) | 16 |
| UAT runs | 10 folders, 2026-11-29-05 … 2026-12-03-review |
| Open deferred items (whole repo) | 165 |

## 5. Demo results

Run `tests/uat/run/2026-12-03-review/`, live on `factory-lab`, five beats.

| Beat | What was run | What it printed | Verdict |
| --- | --- | --- | --- |
| 1. Sign-in before the first start (8.5) | `celestia auth --json` with no runner, in a GUI Terminal | `CF000`, `data.state` `verified`, exit 0, `Claude Code is logged in.` | SHOWED |
| 2. Contacts before the first session (8.1) | `celestia start`, then the seed file and the first session row | `.factory/contacts.json` at `07:29:40.648`, first `session.started` at `07:29:44.460Z` (3.8 s later), five Roles × four contacts | SHOWED |
| 3. A path the plan cannot carry (8.3) | `celestia pr open` for a quick unit whose `path` is `src/demo-bad-path.md` | `CF101` naming `src/demo-bad-path.md`, exit 2, no PR created | SHOWED, from the PO's pane only |
| 4. One window, two tabs (8.6) | pair set, `celestia open`, then `osascript` on the window | one window, two tabs, `↣ Factory` and `↣ Labs`, exit 0; screenshot `evidence/beat4-iterm-window.png` | SHOWED |
| 5. Stop says what it did (8.4) | `celestia stop` with the court up | first call lost its sentence after 89 s; the second answered `Stopped. No Agent runs.`, exit 0 | SHOWED on the second call |

Three things the demo exposed that no test had:

- `start` prints a stray AppleScript error `(-2740)` in its own output while the view still opens.
- `stop` lost its final sentence at 89 s and finished at 195 s with four Agents terminated once the budget guard read 106 %.
- `celestia pr open` answered `CF207` when it ran from the SSH shell, and `CF101` from the PO's pane. The code depends on which session runs it.

## 6. What is still open, honestly

| Item | Why it is open |
| --- | --- |
| The loop publishes the Wiki before it commits the state | One unmergeable Wiki PR stops every `state:` commit. Observed live: ten loop failures, no commit for 302 s |
| `install-check` judges the pinned Claude by `--version` only | A pin that answers the version but fails `auth status` passes the check |
| A second `start` during an install | It can remove the live staging folder |
| No structural guard against `subprocess` in `shared/transports/` | The layer rule is enforced by review, not by a test |
| Three UAT gaps | `TC-8.4-02` has no harness that can hang a tick; `TC-8.2-03` was not run; no real iTerm2 older than 3.6 exists on the guest |

## 7. What the epic taught

1. **The live run found what review could not.** Tab names, the `.pyc` worktree, the merge-hold reading:
   none of them appeared in 45 review reports.
2. **Leader-authored triage rows are the top source of rework.** Five of five triage rows written by the
   leader cost a follow-up round. The pattern: a row stated the edit instead of the defect and a test.
3. **A criterion about a surface needs the surface in the case.** 8.6's case read tab names from
   `tmux list-windows`, so it passed while the screen said something else.

## 8. Next

The court can now run, plan, record, merge and open its view. The next epic should start from the deferred
sweep: the publishing order first, because it can stall a court that is otherwise healthy.
