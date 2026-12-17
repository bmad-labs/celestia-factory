# Epic 1 status — close-out of Stories 1.19, 1.20, 1.21

Goal: close Epic 1 (Stories 1.19, 1.20, 1.21).
State: IN PROGRESS — Story 1.19 merged; building Story 1.21. VM off. No agent alive.
Done: 1.20 — round 2 fixes `51aba0f6`, verified PASS (`report-verify-1-20.md`: pytest 7603, 10/10 mutants, UAT `TC-1.20-01` PASS in run `2026-12-17-02`), merged into `chore/close-epic-1` by `846f695a`; tracker `done`; `deferred-work.md` item from spec 9.6 F5 closed.
Done: 1.19 — round 2 fixes `919a64d1`, docs `fcb88d43`; verifier commits `eca64d05`/`12a441ad`, UAT record `61fc07f7`; gates 7620 pytest, 37 node, 15+8 mutants caught; UAT `TC-1.19-01`/`02`/`04` PASS in run `2026-12-17-03`, `TC-1.19-03` BLOCKED for the User; merged into `chore/close-epic-1` by `7ff5ceab`; detail rows X2–X6 applied by `5c6442bb`; tracker `done`.
In progress: none.
Remaining, in order:
1. 1.21: full build of `celestia login --clipboard` from the approved design (`fad8d4d3`; decisions 10–11), on top of merged 1.19.
2. Live UAT with the User: `TC-1.19-03` and the 1.21 "Copy code" case (decision 3); measures the real code shape (DQ-L1) and the CR Enter key (B8).
3. Epic 1 retrospective for 1.19–1.21; add the two harness facts from run `2026-12-17-02` (the VM checkout lags GitHub, so fetch first; `celestia stop` boots the launchd runner job out) to `AGENTS.md` section 9 through the retro's correct-course; tracker: 1.21 to `done`, `epic-1` to `done`.
4. Ask the User before anything goes to `main` or `origin`.
Branch / head: `chore/close-epic-1` @ see `git log -1` (from `main` `a9e38d40`). Worktrees: `../celestia-factory-wt/1-19`, `verify-1-19` (merged; may be removed), `1-20`, `verify-1-20` (merged; may be removed).
Open decisions: none.
Open for the user to confirm: none.
Agents alive: none.
Next: plan and build Story 1.21.
Updated: 2026-12-17, after the 1.19 merge `7ff5ceab`.

## Environment

Skill version: `bmad-leader` at `72f89ae7`, SKILL.md sha1 prefix `345a98ff5251`. Agent config: `.leader.json` preset `deepseek-balanced`, vendor `deepseek`, harness `opencode`.
Host: macOS (Darwin 25.6), the User's Mac. User timezone UTC+7. Times in records are UTC.
Shell and tools: zsh, BSD tools (`sed -i ''`, `stat -f`). zsh does not word-split an unquoted variable: `SSH="ssh -i …"; $SSH host` fails. Write the full `ssh` command, or a `function name { … }` (the short name `g` is an alias on this host). `gh pr view --jq` takes one expression only.
VM: `factory-lab`, guest `192.168.64.50`. `tart-box start` (headless) or `tart-box gui` (window), `tart-box stop`, `tart-box status`. SSH: `ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts admin@192.168.64.50`. A command that needs the guest GUI session or keychain runs as `sudo launchctl asuser 501 sudo -u admin zsh -ilc "<cmd>"`. Sync and run rules: `AGENTS.md` section 15 and the UAT harness facts table in section 9.
Credentials: the guest `gh` login exists only in an interactive login shell (`zsh -ilc`). The GitHub App key is in the guest keychain. Never print, copy or store a token, key or code. Claude in the guest logs in with `apiKeyHelper` in its own `~/.claude`; a Factory home with a fresh `CLAUDE_CONFIG_DIR` is logged out, which is what `TC-1.19-01` needs.
In use: host relay `127.0.0.1:8011` (`tart-box` MCP relay). Guest scratch repo `/Users/admin/uat/celestia-factory-test` and Factory home `~/.celestia/bmad-labs-celestia-factory-test` hold the 2026-12-17 demo state; a UAT uses its own home (for example `~/.celestia/uat-cf19`).
Missing tools: none known.
Shared resources:
- VM `factory-lab` — one agent at a time; the leader names the owner in each brief. The owner starts and stops it.
- Working tree `chore/close-epic-1` — leader only. Builders and verifiers use their own git worktree under `../celestia-factory-wt/<name>`.
- UAT evidence — one folder per run, `tests/uat/run/2026-12-17-<nn>/`; `-01` is taken by the demo.
