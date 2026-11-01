# UAT run 2026-11-03-02 — the live Agent cases on the macOS 15 VM

**Cases**: TC-1.8-01, TC-1.8-02, TC-1.9-02, TC-1.9-03, TC-1.11-01, TC-1.11-02, TC-1.12-05,
TC-1.17-06, TC-2.10-09, TC-2.5-10, TC-1.13-03, TC-1.13-02. Ten ran, one failed, two are BLOCKED.

**Where**: the Tart VM `factory-lab`, macOS 15.7.7, host `admin@192.168.64.50`. The Mac under test is the
guest, not the host. The host Mac only carried this folder and the SSH connection.

**Product**: `bmad-labs/celestia-factory-test` at `/Users/admin/uat/celestia-factory-test`, Factory home
`~/.celestia/bmad-labs-celestia-factory-test`, private tmux server `-L celestia`, Claude Code 2.1.308
through the LiteLLM proxy on the host.

## Results

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-1.8-01 one window per Agent, Role argv and env | PASS | `evidence/tc-0801-argv.txt`, `tc-0801-env.txt`, `tc-0801-windows.txt`, `tc-0801-mcp.txt`, `tc-0801-start.exit`, `tc-start.out` |
| TC-1.8-02 registry, settings pins and `session.started` agree | PASS | `evidence/tc-0802-mode.txt`, `tc-0802-settings.txt`, `tc-0802-marker.txt`, `tc-0802-started.txt`, `tc-0802-skills-link.txt`, `tc-0802-sessions.json` |
| TC-1.9-02 `open` attaches one window, one tab per Agent, never twice | PASS | `evidence/tc-0902.out`, `tc-0902.exit`, `tc-0902-tabs.txt`, `tc-0902-clients.txt`, `tc-0902b-clients.txt`, `tc-0902b-tmux-windows.txt` |
| TC-1.9-03 `start` opens the view by itself | PASS | `evidence/tc-0903.out`, `tc-0903.exit`, `tc-0903-clients.txt`, `tc-0903-tabs.txt`, `tc-0903-runner-osascript.txt`, `tc-0903-switch.txt` |
| TC-1.11-01 a `waiting` Agent is marked `blocked` and not woken | PASS | `evidence/tc-1101-agents-before.txt`, `tc-1101-agents.txt`, `tc-1101-registry.txt`, `tc-1101-wake-before.txt`, `tc-1101-wake-after.txt`, `tc-1101-sendkeys-log.txt`, `tc-1101-status.txt`, `tc-1101-pane.txt` |
| TC-1.11-02 a closed tab is recorded and resumed at once | PASS | `evidence/tc-1102-records.jsonl` |
| TC-1.12-05 a real idle Agent wakes and acks one item | PASS | `evidence/tc-11205-po-pane.txt`, `tc-11205-wake-before.txt`, `tc-11205-wake-after.txt`, `tc-11205-inbox-tail.txt`, `tc-11205-registry.txt`, `tc-11205-bell-before.txt`, `tc-11205-bell-after.txt` |
| TC-1.17-06 a due session ends through the shutdown order and returns | PASS | `evidence/tc-1706-update-ended.txt`, `tc-1706-update-started.txt`, `tc-1706-update-count.txt`, `tc-1706-stopjson.txt`, `tc-1706-po-sessions.jsonl` |
| TC-2.10-09 a live DM routes a `higher` request to the Architect | PASS | `evidence/tc-21009-request-lines.txt`, `tc-21009-dm-inbox.txt`, `tc-21009-rl-inbox.txt`, `tc-21009-help-requests.jsonl` |
| TC-2.5-10 a real session compacts and restores | FAIL | `evidence/tc-2510-health.json`, `tc-2510-meter-state.json`, `tc-2510-runner-log.txt`, `tc-2510-po-registry.json` |
| TC-1.13-03 a sleep gap is recorded and a dead session resumes | BLOCKED | `evidence/tc-1303-pmset.txt`, `tc-1303-sleep-start.txt`, `tc-1303-sleep-end.txt`, `tc-1303-architect-history-before.jsonl` |
| TC-1.13-02 one battery warning per battery period | BLOCKED | `evidence/tc-1302-battery.txt`, `tc-1302-power.txt`, `tc-1302-model.txt` |

## What each case showed

- **TC-1.8-01**: the five windows are `Nahida` (PO), `Zhongli`, `Domain Keeper`, `Neuvillette`, `Asmoday`
  beside `runner-log`. The PO pane pid 7548 ran the Factory-owned `claude` with `--session-id`,
  `--name Nahida`, `--settings <home>/settings/po.json`, `--setting-sources project`,
  `--strict-mcp-config`, `--permission-mode acceptEdits`, `--model copilot-opus-5.5`, `--effort high`,
  `--autocompact 1000000` and the first prompt. The env held `CLAUDE_CONFIG_DIR`, `DISABLE_UPDATES=1`,
  `FACTORY_AGENT_ID=po`, `FACTORY_ROLE=po`, `FACTORY_HOME`, `GH_CONFIG_DIR` and the home `bin/` first on
  `PATH`. No `--mcp-config` (count 0).
  - Deviation: the Profile on this VM says `copilot-opus-5.5` (the LiteLLM model name), not
    `claude-opus-5-5`. The argv carries the Profile value, so the check must read the Profile.
- **TC-1.8-02**: `settings/po.json` is mode `600`; its pins read
  `False accept 30 acceptEdits True True 10 18`; its `FACTORY_SETTINGS_MARKER` equals the registry
  entry's `marker`; the Agent history holds one `session.started` with
  `resumed=False, model=copilot-opus-5.5, effort=high, autocompact_window=1000000, runtime_sha` 40 chars,
  transcript ending in the session id; `claude/skills` is a symlink to `/Users/admin/.claude/skills`.
- **TC-1.9-02**: `celestia open` exited 0 and printed
  `Opened the Factory view in iTerm2 (one tab per Agent).` One iTerm2 window held 6 tabs against the
  6 tmux windows, and `tmux list-clients` showed exactly one control-mode client. A second `open` left
  one client and the six Agent windows.
- **TC-1.9-03**: with `open_iterm_on_start = true` in the deployed runtime, `start` exited 0, its one
  summary line named the five Agents and ended with the view sentence, one control-mode client was
  attached, and `logs/runner.*.log` held no `osascript` call (count 0 for both files).
- **TC-1.11-01**: the PO was `idle` before and `waiting` in `claude agents --json` after it called
  `AskUserQuestion`. One tick wrote `blocked` into `registry/sessions.json`; no `factory-wake` line was
  added (`1` before, `1` after) and the runner log held no `send-keys`. `celestia status` printed
  `Nahida is blocked. Look in its tab.`
- **TC-1.11-02**: killing the `Nahida` window wrote one `session.ended` with
  `end_reason: window-closed, final_save: false` for session `c4a2adc1…`, then one `session.started`
  with `resumed: true`, the same session id and the same Profile values. The new window `@6` ran
  `claude --resume c4a2adc1… --name Nahida …` and the registry kept the session id with the new pid.
- **TC-1.12-05**: `celestia channel post` from the Delivery Manager's own pane wrote one `inbox.item` to
  `po`; the PO's pane gained exactly one `factory-wake` line (`1` → `2`), ran `Bash(celestia inbox)`
  twice, and acked the item (`inbox.acked`). The registry read `('po', 'busy')` while it worked. No
  `po.bell` line was added (`2` before, `2` after): the socket rung first.
- **TC-1.17-06**: a pushed runtime commit (`05706d2`) made the deployed SHA differ from the five
  sessions' SHA. The tick ended each session through the shutdown order and wrote
  `session.ended` with `end_reason: runtime-update`. The PO's record reads `final_save: true`, because
  the real Agent saved inside the 180 s window. Each session came back on the new SHA with
  `resumed: true`, the same session id and a new window (`@7` … `@11`); `registry/stop.json` stayed
  absent and `celestia status` never read `stopped`. Ten `runtime-update` ends were recorded over the
  two deploys of the run.
  - Deviation: the cause was `runtime-update`, not `signal-restart`. A real Agent saves, so `final_save`
    is `true`, not `false`.
- **TC-2.10-09**: the Review Lead opened a request that starts at `higher`. The DM's inbox held one
  `help` item for it. The DM first routed to Asmoday with a `wait` reply; on instruction it messaged
  Zhongli with `SendMessage`, and the Architect answered with
  `celestia help-request reply` — record `01a196fb-af0b…`, `reply: answer`, same `help_id`. The
  requester's inbox gained a `help-reply` item for each reply (`wait` then `answer`) and acked both,
  which proves the wake.
  - Deviation: the DM may route to any routing Agent, and every reply rings the requester, so a
    `wait` plus an `answer` gives two items.
- **TC-2.5-10** (re-run after the submit fixes: PASS, see `../2026-11-03-03/`): the context trigger worked: the doorbell rang with
  `Your context is near its compaction point…` and the Agent saved checkpoint `01a1970f-4502-…`.
  Step 2 did not: the socket line did not start a compaction, the 30 s fallback typed the focus note
  and the text stayed an unsubmitted draft in the prompt, and the runner opened
  `compaction:po — po started no compaction within 30 s of the typed focus note` (12:26:58).
  A manual `/compact` typed into the tab did compact (`compactions: 1`), and the restore message then
  arrived: `[factory-wake id=w-2] This session was just compacted. Restore your state: read checkpoint
  01a1970f…`, and the Agent read it back. The runner's typed line was still not submitted, so the
  same stall repeated on the next round (12:54:49) after the run lowered `active_compact_at`.
  - This is a product finding: the typed fallback of step 2 does not submit the focus note, so a live
    session never compacts without the User pressing Return.
- **TC-1.13-03**: BLOCKED. The VM refuses sleep: `sudo pmset sleepnow` answers
  `Unable to sleep system: error 0xe00002e2` from both an SSH shell and the guest's console shell, with
  the runner's `caffeinate` stopped first. `tart suspend factory-lab` and `tart run` did not restore
  memory — the guest came back after a cold boot (`uptime` 13 s), so the runner process did not
  survive and wrote no `runner.sleep` record. The sleep gap needs a Mac that can suspend with the
  runner alive.
- **TC-1.13-02**: BLOCKED. The VM has no battery: `pmset -g batt` reads
  `Now drawing from 'AC Power'` and `hw.model` is `VirtualMac2,1`. Nothing in the Factory fakes a power
  source, so the battery period cannot be entered.

## Environment work this run needed

1. **iTerm2 automation consent.** The first `osascript` call from the SSH session put a TCC dialog on the
   guest: `"sshd-keygen-wrapper" wants access to control "iTerm"`. Until it was answered, every
   AppleEvent to iTerm2 hung, including `tell application "iTerm2" to count windows`, so `celestia open`
   and the tab count could not run. The dialog was answered `Allow` on this disposable lab VM. The
   console shell path (iTerm2 scripting itself) was tried first and does not need the grant.
2. **The view switch lives in the CLI's own tree.** `bin/celestia` runs the installer's runtime copy,
   whose `factory.toml` still says `open_iterm_on_start = false`. The switch was set in the product
   config (a commit to `main`), and TC-1.9-03 ran the CLI from the deployed tree
   `runtime/<sha>/celestia/apps/cli_app.py`, which reads that config.
3. **The runner keeps its config in memory.** A deploy changes the tree and the sessions' launch
   Profile, but a running runner keeps the Profile it loaded. TC-2.5-10 needed one stop/start after the
   Profile change for the new `active_compact_at` to reach the launch.
4. **`/tmp` is cleared by a reboot.** A guest reboot during the TC-1.13-03 attempt dropped the first
   evidence folder under `/tmp`. Later evidence went to `~/uat-evidence` and was copied to this folder
   after each step. TC-1.9-02, TC-1.9-03, TC-1.11-01 and TC-1.12-05 were re-run to produce the files
   above; TC-1.11-02, TC-1.17-06, TC-2.10-09 and TC-2.5-10 cite the records the run left on the guest.

## Product config changes, and what was restored

| Commit | Change | Kept |
| --- | --- | --- |
| `769f951` | `open_iterm_on_start = true` | kept: it is the design default and the view switch under test |
| `749fd5a` | `budget_usd_per_day = 100.0` | kept: the User raised it for this run |
| `a7634be` | a comment line, to force a runtime update for TC-1.17-06 | reverted with `6b73872` |
| `7c456eb` | `profiles/po.toml active_compact_at = 0.02` | reverted with `6b73872` |
| `6b73872` | restores the PO Profile and drops the probe comment | final state on `main` |

No product code, `designs/`, `epics.md`, `sprint-status.yaml`, `_bmad/` or skill file was changed. No
commit was made in the Factory repo. The host keychain was not read, copied or sent. The App token
stayed inside the guest.

## Spend

The Factory's own meter summed `$12.92` of list-price cost over every session of the run (all
`meter/*.json`), and `celestia status` read `Budget used today: 52 %` at the stop. The guest's LiteLLM
key is capped at `$20`.

## Final state

`celestia stop` answered `Stopped. No Agent runs.`; `celestia status` answers
`The Factory runner is not running`; `launchctl list` has no
`dev.celestia.bmad-labs-celestia-factory-test.runner`; `tmux -L celestia` has no server. The VM is left
running.
