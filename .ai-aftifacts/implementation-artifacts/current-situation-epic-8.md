# Current situation — Epic 8 (build leader)

Updated: 2026-11-29, after Story 8.2's UAT run.

## State

| Item | Value |
| --- | --- |
| Branch | `main`, head `5084dac`, tree clean |
| Remote | `origin/main` is 40 commits behind; nothing pushed from the host |
| Epic | Epic 8 "The court survives a live run" — `epics.md:2034`, six stories |
| Stories done | 8.4 (merged `8d73e9f`), 8.1 (merged `5084dac`), 8.2 (verified, merging) |
| Stories remaining | 8.3, 8.5, 8.6 |
| Agent config | `.leader.json`, preset `deepseek-balanced`, harness `opencode` |
| Autonomy | **Granted 2026-11-10, extended 2026-11-29**: commit each verified Story, merge its branch, start the next without asking, and run to the end of Epic 8 without a per-Story prompt. Budget is not a constraint; the User holds the subscription. A push of the Factory repo and a scope change still need the User's word |
| Blocking | None. C1, C2 and E3=A approved and applied 2026-11-10; C3 and T1-T3 applied as details |
| Next Story | 8.3 (the plan names a spec). It edits the same PO skill 8.2 just changed, so it builds on the merged 8.2 text |
| Session | The leader session is long; resume from this note rather than the transcript |

## Decisions already settled — do not reopen

- The view is two tmux windows, `Factory` and `Labs`, one pane per Agent (D26, approved 2026-11-10).
- `celestia start` opens the view through a login shell, because iTerm2 runs an AppleScript `command` without a tty.
- The UAT run `2026-11-10-04` is the source of the seven defects; D2 (the reset recipe) is fixed in the case and needs no product work.
- A live case waits on a fact through `tests/uat/harness/wait_until.sh`; a bare `sleep` is not used.

## Environment

- Host: macOS, the repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`.
- Test VM: `factory-lab`, off right now. `~/bin/tart-box gui` boots it with the window up; `~/bin/tart-box start` boots it headless; `~/bin/tart-box stop` shuts it down. Check `tart-box status` first and last, and confirm with `tart list`.
- The VM is a test bed. Never copy the User's key, token or PEM into it, and never print one.
- Guest: product repo `/Users/admin/uat/celestia-factory-test`, Factory home `/Users/admin/.celestia/bmad-labs-celestia-factory-test`, CLI shim `~/.celestia/bmad-labs-celestia-factory-test/bin/celestia`.
- The guest needs a login shell for `tmux`, `uv` and `gh`: run commands as `zsh -lic "…"` or through a script started by `zsh -lic`. A plain `sh` has no `tmux` on its `PATH`.
- The guest `gh` login is interactive only, so a non-interactive SSH session has no `GH_TOKEN`. The Factory mints its own App token from the guest keychain.
- Runtime deploys come from `origin/main:.factory-runtime`, never the working tree and never `staging`. A Story's UAT therefore needs the Story runtime pushed to the **product** repo's `origin/main`: copy `runtime/celestia/` and `VERSION` only, never `runtime/config/` (the product's filled `factory.toml` is the User's).
- Role skills ship in the product's `.claude/skills/`, so a skill fix reaches Agents only through that repo's `origin/main` too.
- `git fetch`/`push` over SSH fails with the repo's `osxkeychain`/GCM helpers. Use `git -c credential.helper= -c credential.helper='!gh auth git-credential' …`.
- The guest's Claude credential lives in the login keychain: a GUI-session `claude auth status` says `loggedIn: true`, an SSH one says `loggedIn: false`. Trust the GUI session and the runner.
- `celestia start` reloads the launchd job only when the running runner answers another tree than `registry/runtime.json` names. Keep that record in any court reset, or the old runner is reused.
- A launchd plist pins the tree the runner booted with, so a deploy of the runner's own code takes effect at the next reload, not at the same `start`.
- `tmux send-keys` needs `-l` to send a typed line to an Agent pane.
- `tests/uat/run/` exists only in the guest. A repo sync with `--delete` destroys it: exclude it, and copy a run folder to the host before the next sync.
- Claude budget: 69 % of the day used at the last run. Each `start` spends real subscription tokens.
- Never leave the VM or a runner running when a report ends.
- `cua-vm` tools are listed while the VM is off; a call before a boot answers "guest is not reachable".

## Gates

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

## Shared resources and owners

| Resource | Owner |
| --- | --- |
| The repo working tree | the leader; one builder at a time |
| `factory-lab` VM | the leader; one UAT runner at a time |
| `tests/uat/run/<date>-<nn>/` | the run that creates it; never reused |
| `.ai-aftifacts/implementation-artifacts/` | the role that names its file in its brief |
