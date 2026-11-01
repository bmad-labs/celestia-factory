# UAT run 2026-11-03-01 — the App, the product repo and the live wake path

**Cases**: TC-1.5-01, TC-1.5-02, TC-1.5-03, TC-1.7-03, TC-2.8-04, TC-2.11-08, TC-1.12-05, TC-1.12-06,
TC-2.8-05, TC-2.9-06. All PASS. Two sub-scenarios were not run and are named below.

**Environment**: a real product repo, a real GitHub App, a real Claude Code pin and real Agent sessions.

- `$PRODUCT_ROOT` = a local clone of `bmad-labs/celestia-factory-test` at `main` (`9446dbb`), with the
  Factory runtime installed in `.factory-runtime/`.
- `$FACTORY_HOME` = `~/.celestia/bmad-labs-celestia-factory-test`, fresh at the start of the run.
- The runner was started by launchd under `dev.celestia.bmad-labs-celestia-factory-test.runner`, from the
  installed runtime, and served the socket `registry/runner.sock`.
- The App key stayed in the login keychain; the runner minted its own installation token into
  `secrets/app-token` (mode `0600`). No key and no token was printed, copied or sent anywhere. `gh` used the
  token only as `GH_TOKEN="$(cat …)"` for the reads the cases assert.
- Two `celestia start` calls, five real Claude Code sessions each: Nahida (PO), Zhongli (Architect),
  Domain Keeper (Delivery Manager), Neuvillette (Review Lead), Asmoday (Operations Director).
- The private tmux server `-L celestia` held the five Agent windows and the base `runner-log` window.

**Cost**: the product's own meter reported `budget_used: 0.1222` USD after the second stop. Ten Agent sessions
were launched; roughly twenty model turns ran (five boot prompts per start, the Answers to the wake items, the
pause notices, the final saves). No smoke test ran: the pin's smoke record was already passing, so
`control.start` did not spend on it.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.5-01 the runner mints an installation token | PASS | `evidence/tc-1501-token.txt`, `evidence/tc-1501-pem.txt`, `evidence/tc-start.out` |
| TC-1.5-02 a missing App key refuses the mint with `CF604` | PASS | `evidence/tc-1502.out`, `evidence/tc-1502.json`, `evidence/tc-1502-checks.txt` |
| TC-1.5-03 the state branch is a worktree and a pushed bot commit | PASS | `evidence/tc-1503-state.txt` |
| TC-1.7-03 a passing start builds the work clone with its worktrees | PASS | `evidence/tc-1703-work.txt`, `evidence/pre-head.txt` |
| TC-2.8-04 the first start opens `general`, the second adds no header | PASS | `evidence/tc-2804-general.txt`, `evidence/tc-start2-checks.txt` |
| TC-2.11-08 the start creates the three labels | PASS | `evidence/tc-21108-labels.txt`, `evidence/tc-21108-label-deleted.txt`, `evidence/tc-start2-checks.txt` |
| TC-1.12-05 a real idle Agent is woken and acks its item | PASS | `evidence/tc-11205-wake.txt`, `evidence/tc-11205-po-pane.txt`, `evidence/tc-11205-post.json` |
| TC-1.12-06 a paused Factory wakes only for a notice | PASS | `evidence/tc-11206-pause.json`, `evidence/tc-11206-notices.txt`, `evidence/tc-11206-paused.txt`, `evidence/tc-11206-resumed.txt` |
| TC-2.8-05 a Channel post wakes its receiver | PASS | `evidence/tc-2805-response.json`, `evidence/tc-2805-wake.txt`, `evidence/tc-2805-architect-pane.txt` |
| TC-2.9-06 a real Agent's `SendMessage` reaches the DM file | PASS | `evidence/tc-2906-dm.txt`, `evidence/tc-2906-settings.txt`, `evidence/tc-2906-review-lead-pane.txt` |

## What each case showed

- **TC-1.5-01**: `secrets/app-token` was mode `600` inside a `700` folder, its first characters `ghs_`, and
  `gh api repos/bmad-labs/celestia-factory-test` with that token answered `bmad-labs/celestia-factory-test`.
  The search for `BEGIN … PRIVATE KEY` over the whole Factory home found nothing. `registry/app-identity.json`
  holds exactly `['bot_user_id', 'slug']`.
- **TC-1.5-02**: a runner on `~/.celestia/bmad-labs-celestia-factory-test-nokey` answered the start with
  `keychain item celestia.bmad-labs-celestia-factory-test-nokey.app-key is missing`, `exit=3`, `CF604`. No
  `secrets/app-token`, no `gate/.git`, no `work/`.
- **TC-1.5-03**: `gate/state` is a worktree on `factory/state`; the clone lists that branch once; local `HEAD`
  and `origin/factory/state` and GitHub's `refs/heads/factory/state` all name `2b42a4c`. The author is
  `celestia-factory[bot] <350774560+celestia-factory[bot]@users.noreply.github.com>`, with no `Co-authored-by`.
  The commit carries 13 `.factory/` records and no `.tmp` file.
- **TC-1.7-03**: `work/` holds the six worktrees (`staging` plus five Roles) and git lists seven; `staging` and
  every Role sit at `origin/staging`; `staging` has no owner-writable file and `po` does; GitHub's
  `compare/main...staging` answered `identical`; the User's checkout kept `9446dbb` and a clean status.
- **TC-2.8-04**: the first start wrote one `channel.created` line — agent `runner`, owner `delivery-manager`,
  visibility `public`, members `po, architect, delivery-manager, review-lead, operations-director`. After
  `celestia stop` and a second `celestia start`, the file still held exactly one `channel.created` line.
- **TC-2.11-08**: `factory:release` was deleted with the App token (two labels left), then the second start ran
  and `gh label list` showed all three again. `--force` reassigns the colours, so they differ between runs.
- **TC-1.12-05**: the Delivery Manager's `celestia channel post` wrote one item to `po` and rang it. The PO's
  tab shows exactly one `[factory-wake id=w-1] …` line and then `Bash(celestia inbox)`; the inbox gained
  `inbox.acked` 5 s after the item; `registry/sessions.json` read `('po', 'busy')` while it worked; no
  `registry/doorbell/po.bell` was written because the socket rung landed first.
- **TC-1.12-06**: `celestia pause` wrote `paused: true` and one `notice` per Agent, and every tab gained exactly
  one wake line — a notice wakes a paused Agent. A `message` posted to `operations-director` while paused stayed
  unacked for four ticks, its tab stayed at one wake line and no bell file appeared. `celestia resume` sent the
  resume notice and the Agent acked both waiting items in one `celestia inbox` call.
- **TC-2.8-05**: the post answered `delivered_to: ["architect"]`; the architect's inbox gained one item whose
  `ref` is the message id and whose summary is not the message text; one `inbox.acked` followed; the tab gained
  one wake line and the registry read `('architect', 'busy')`.
- **TC-2.9-06**: the Review Lead's tab showed `› Message from @Domain-Keeper: …`; the DM file held one
  `channel.message`, agent `runner`, from `delivery-manager` to `["review-lead"]`, `via: send-message`, request
  id `runner:dm:2ad3d509-8397-4be1-bf7b-a8ef1562bd44:…`; no `alerts.jsonl` exists, so no `guard.alert`.

## Not run

- **TC-1.5-01b** (the 55-minute token renewal): it needs a 55-minute wait. Unit tests cover it.
- **TC-1.5-03** root-commit path: `factory/state` already existed on `origin` from an earlier campaign, so the
  run proved the update path. The root commit stays with the unit tests.
- **TC-1.12-05b** (a draft in the tab is never overwritten): it needs a second unacked item and would type into
  a live Agent's prompt.
- **TC-2.11-08 second part** (a refused label never refuses the start): it needs the App's `issues: write`
  permission removed for the run.
- **TC-1.8-01, TC-1.8-02, TC-1.9-01..03, TC-1.11-01/02**: still BLOCKED; they need the User's iTerm2 or a
  session in a specific recovery state.

## Findings

1. A reply `SendMessage` addressed to the peer's socket path is not mapped to a display name. The Review Lead
   answered the Delivery Manager, and `celestia status` then reported `review-lead messaged
   "uds:/tmp/cc-socks/59140.sock", but no Agent has that display name; the message is not recorded` — one
   health problem that the next start and stop both carried. The DM's own send to `Neuvillette` mapped
   correctly, so the gap is the reply address shape, not the hook. Worth a Story.
2. `celestia stop` boots the launchd job out and ends the five Agent windows, but leaves the private tmux server
   `celestia` running with its base `runner-log` window. The next start reuses it, so it is not a leak of a
   session; it is a server that stays. The run ended with `tmux -L celestia kill-server` to leave the Mac as it
   was found.
3. `claude agents --json` on this machine lists only the User's own Claude Code session (cwd
   `~/Work/GIT/client/Sources/labs`), not the Factory's five. The product's tick still wrote their statuses, so the
   mapping the tick uses works; the `agents` listing itself is worth a look.

## Case files corrected

- `TC-1.5-01`: the case now runs on the real repo and home, names the real App service item, and drops the
  "blocked" status.
- `TC-1.5-02`: a scratch home whose `--repo` slug has no keychain item replaces "the keychain holds no item";
  the "nothing cloned" check names `gate/.git` and `work/`, because a tick creates `gate/state/.factory/`.
- `TC-1.5-03`: the author is `celestia-factory[bot]`; the journal-empty assertion is replaced by the checks that
  the commit holds the records, ships no `.tmp` file, and leaves the state worktree clean.
- `TC-1.7-03`: the User's checkout is `$PRODUCT_ROOT` itself; `staging` may already exist; the GitHub compare
  uses the App token.
- `TC-2.8-04`: the count is of `channel.created` lines, not of all lines, because Agent messages share the file.
- `TC-2.11-08`: the real repo and the App token replace `<owner>/<name>`; the delete-then-start proof is written
  down; the second part is marked NOT RUN.
- `TC-1.12-05`: the item comes from `celestia channel post` (kind `message`, not `help`); the pane checks read
  the scrollback; the `busy` proof is the registry, not `claude agents`.
- `TC-1.12-06`: the pause notice is the `notice` half; a `message` post is the work half; `resume` is the
  cleanup.
- `TC-2.8-05`: placeholders replaced by the real Agents; the post runs in the Delivery Manager's pane.
- `TC-2.9-06`: the settings file is per Role (`settings/delivery-manager.json`); the trigger and the wait are
  written down; the socket-address finding is recorded.

## Teardown

- `celestia stop` ran twice; the last one answered `Stopped. No Agent runs.` and `launchctl print` then reported
  `Could not find service "dev.celestia.bmad-labs-celestia-factory-test.runner"`.
- `registry/sessions.json` holds `{"sessions": []}`; no `runner_app`, `factory-exec` or Agent process is left.
- `tmux -L celestia kill-server` ended the private server; `tmux -L celestia ls` says `no server running`.
- The product repo is at `9446dbb`, `git status` clean, and the `__pycache__` folders the in-place `uv run` wrote
  were removed.
- The old home `~/.celestia/bmad-labs-celestia-factory-test.2026-11-03-before-batch-b` was never opened.
