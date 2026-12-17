# Epic 1 status — close-out of Stories 1.19, 1.20, 1.21

Goal: close Epic 1. Stories 1.19 and 1.20 have code on `main` but no full verification; 1.21 is not built.
Done: none in this close-out yet. Code already on `main`: 1.19 (`961b4477`, `07c2b3c5`), 1.20 (`18ad4d9d`, merged by `803baa19`).
In progress: 1.20 — independent review, gates, UAT `TC-1.20-01`.
Remaining, in order: 1.20 verify and UAT; 1.19 gates and UAT (`TC-1.19-01`, `-02`, `-04`); tracker fix for 1.19 and 1.20; 1.21 full build; Epic 1 retrospective for 1.19–1.21; live UAT with the User (`TC-1.19-03`, the 1.21 "Copy code" case).
Branch / head: `chore/close-epic-1` @ `a9e38d40` (from `main`). Story branches fork from it; the leader merges them back. Nothing goes to `main` or `origin` without the User's word.
Open decisions: none.
Open for the user to confirm: none.
Blockers: Story 1.21 waits for (a) the approved design edits to land (decisions 10–12) and (b) the 1.19 fix round, because it builds on the 1.19 login code.
Agents alive: `correct-course-epic-1` — applying the approved 1.21 proposal in the main tree (uncommitted until it reports); `builder-1-19` — builder (Sonnet high), fix round for `triage-1-19-r1.md`, worktree `../celestia-factory-wt/1-19`, branch `fix/1-19-login-protocol` from `824dfe66`. 1.19 r1 = 2 high (URL leak, timeout), 6 medium; reviewers shut down; `builder-1-20` — builder (Sonnet high), fix round for `triage-1-20-r1.md`, worktree `../celestia-factory-wt/1-20`, branch `fix/1-20-worktree-refresh` from `9e8f2e7b`. Round 1 reviewers are shut down: 1.20 r1 = 1 high (BH1 = EC1, squash merge), 5 medium, rest low.
Next: planner refreshes `epic-1-context.md`; three reviewers review Story 1.20 at the same time.
Updated: 2026-12-17 at `a9e38d40`.

## Environment

Skill version: `bmad-leader` at `72f89ae7`, SKILL.md sha1 prefix `345a98ff5251`. Agent config: `.leader.json` preset `anthropic-balanced`, harness `claude-code`.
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
