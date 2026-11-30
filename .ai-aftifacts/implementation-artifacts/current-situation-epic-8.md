# Current situation — Epic 8 (build leader)

Updated: 2026-11-30, after Story 8.3 passed its UAT.

## State

| Item | Value |
| --- | --- |
| Branch | `main`; `feat/8-5-auth-before-first-start` at `282953c` (built, verifying) |
| Remote | `origin/main` is 40 commits behind; nothing pushed from the host |
| Epic | Epic 8 "The court survives a live run" — `epics.md:2034`, six stories |
| Stories done | 8.4 (merged `8d73e9f`), 8.1 (merged `5084dac`), 8.2 (merged `f7dafd3`), 8.3 (merging) |
| Stories remaining | 8.5 (built at `282953c`, verifying), 8.6 (sized, not started) |
| Agent config | `.leader.json`, preset `deepseek-balanced`, harness `opencode` |
| Autonomy | **Granted 2026-11-10, extended 2026-11-29**: commit each verified Story, merge its branch, start the next without asking, and run to the end of Epic 8 without a per-Story prompt. Budget is not a constraint; the User holds the subscription. A push of the Factory repo and a scope change still need the User's word |
| Blocking | None. C1, C2 and E3=A approved and applied 2026-11-10; C3 and T1-T3 applied as details |
| Next Story | verify and merge 8.5, then 8.6 |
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


## Paused 2026-11-29

- `feat/8-3-plan-names-spec` is at `f165d04`, verified PASS (`report-verify-8-3-r4.md`), 5,919 tests, **not merged**.
- UAT run `2026-11-29-07`: `TC-8.3-03` PASS (`CF101` naming the path, no PR created). `TC-8.3-01`/`-02` NOT RUN there, because the scratch `staging` still held an approved plan.
- UAT run `2026-11-29-08`: case `TC-8.3-01` started, and the PO answered every turn with
  `Your organization has disabled Claude subscription access for Claude Code · Use an Anthropic API key
  instead` (`evidence/tc-8301-question.txt`). No question appeared in 602 s, so the case did not run.
  `claude -p` in the guest answers `Not logged in`, and the keychain item `factory-macos-vm-litellm`
  (account `claude`) is absent. The guest's Claude login is the blocker, not the Story.
- The `staging` reset itself worked: `origin/staging` is now `11d62d9` (`1c80add` + the Story 8.3
  skill), the court had no `split` record and no Plan PR. Restoring `origin/staging` to `97d4513`
  before the next run is a force-push of a known SHA.
- Run `2026-11-29-08` has no `summary.md`, and its evidence folder exists only in the guest
  (`/Users/admin/celestia-factory/tests/uat/run/2026-11-29-08/evidence/`). The folder survives on the
  guest disk while the VM is off. Copy it to the host **before** any host→guest `rsync --delete` sync,
  or the sync deletes it.
- The `celestia stop` for that court never completed: the host stopped the VM first, and the SSH session
  died with `Operation timed out` before the command answered. Expect a possibly stale `Running.`
  status record and sessions in `still saving` on the next boot; check `celestia status` and clear them
  before starting a court.
- Deployed for that run: product `origin/main` = `af4291f` (runtime with the plan spec check).
- The VM is stopped (`tart-box status` → `factory-lab is off`, `tart list` → `stopped`).
- Nothing of 8.3 is pushed to the Factory's remote. `main` holds 8.4, 8.1 and 8.2 only.

## Resumed 2026-11-30

- The User restored the Claude subscription; run `2026-11-30-01` then gave `TC-8.3-01` and `TC-8.3-02`
  PASS, so 8.3 closed on all three cases (`TC-8.3-03` passed in `2026-11-29-07`).
- Run `2026-11-29-08` is kept as the record of the auth fault, not as a Story result. It showed the PO
  answering `Your organization has disabled Claude subscription access for Claude Code` on every turn.
- Guest facts worth keeping: an SSH `claude auth status` answers `loggedIn: false` because the SSH
  process cannot open the login keychain (`User interaction is not allowed`); the court's agents run
  under the launchd runner in the GUI session and use that keychain. The credential item
  `Claude Code-credentials` is present, and `factory-macos-vm-litellm` is absent on host and guest.
- Guest iTerm2 is 3.7.3 with `OpenTmuxWindowsIn = 1` (D26 needs `2`) and `AutoHideTmuxClientSession`
  unset, so Story 8.6's criterion 2 has a live failing state to observe without any setup.
