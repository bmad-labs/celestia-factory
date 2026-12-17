# Epic 1 status — close-out of Stories 1.19, 1.20, 1.21

Goal: close Epic 1 (Stories 1.19, 1.20, 1.21).
State: PAUSED on the User's instruction "stop after finished 1-20" (2026-12-17). No agent is alive. The VM is off.
Done: 1.20 — round 2 fixes `51aba0f6`, verified PASS (`report-verify-1-20.md`: pytest 7603, 10/10 mutants, UAT `TC-1.20-01` PASS in run `2026-12-17-02`), merged into `chore/close-epic-1` by `846f695a`; tracker `done`; `deferred-work.md` item from spec 9.6 F5 closed.
In progress: 1.19 — round 2 fixes built at `919a64d1` on `fix/1-19-login-protocol` (worktree `../celestia-factory-wt/1-19`; pytest 7620, node 37; report `report-build-1-19-r2.md` in that branch). Not verified, not merged.
Remaining, in order:
1. 1.19: (a) leader adds the CF211 design rows the build report lists (`hooks.md:33`, `modules.md:70`/`:78`, `shared-domain.md:151`) and the X2 timer row (`auth.expire-login`) as detail rows in `sprint-change-proposal-2026-12-17-epic-1-detail.md`; (b) leader adds a superseding note under the frozen Story-record row "refused code: state stays pending" (B3 made it true only while the child runs), frozen block untouched; (c) fresh `verifier-1-19`: gates, mutants, redact the committed URLs in `tests/uat/run/2026-11-10-01/evidence/` (decision 14), fix `TC-1.19-*` (VG2, VG3), UAT on the VM; (d) merge `fix/1-19-login-protocol` (the `CF211` code line in `error_codes.py` is already on `chore/close-epic-1`, identical to the 1.19 branch).
2. 1.21: full build of `celestia login --clipboard` from the approved design (`fad8d4d3`; decisions 10–11), on top of merged 1.19.
3. Live UAT with the User: `TC-1.19-03` and the 1.21 "Copy code" case (decision 3); measures the real code shape (DQ-L1) and the CR Enter key (B8).
4. Epic 1 retrospective for 1.19–1.21; add the two harness facts from run `2026-12-17-02` (the VM checkout lags GitHub, so fetch first; `celestia stop` boots the launchd runner job out) to `AGENTS.md` section 9 through the retro's correct-course; tracker: 1.19 and 1.21 to `done`, `epic-1` to `done`.
5. Ask the User before anything goes to `main` or `origin`.
Branch / head: `chore/close-epic-1` @ see `git log -1` (from `main` `a9e38d40`). Worktrees: `../celestia-factory-wt/1-19` (1.19, keep), `1-20` and `verify-1-20` (merged; may be removed).
Open decisions: none.
Open for the user to confirm: none.
Agents alive: none.
Next: resume at Remaining 1.
Updated: 2026-12-17, after the 1.20 merge `846f695a`.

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
