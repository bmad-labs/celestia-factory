# Plan: Epic 1 close-out (Stories 1.19, 1.20, 1.21)

Planner report. Read at `705544b1` on `chore/close-epic-1`, 2026-12-17. No code changed. Context file:
`epic-1-context.md` (refreshed in the same pass).

## Story order

| # | Story | Reason |
| --- | --- | --- |
| 1 | 1.20 | Smallest. Code on `main` and unchanged since `18ad4d9d`. Review round 1 already runs. It unblocks deferred item `deferred-work.md:539-541`. |
| 2 | 1.19 | Code on `main`. Needs gates and UAT only. Story 1.21 is a client of its `control.login`, so 1.19 must be proved first. |
| 3 | 1.21 | Not built. Builds on 1.19. Needs a design correction before the build (see Blocker). |

## Blocker

**Story 1.21 cannot be built without a design correction.** `login_host_command` has no contract in the
design package, the config schema or the shipped config. Gaps G1-G12 below would each make the builder
guess. AGENTS.md section 6: stop, cite evidence, propose `bmad-correct-course`, get the User's approval.
1.20 and 1.19 are not blocked.

## Story 1.20 — verifier entry points

Code: `runtime/celestia/modules/control/usecases/start_factory_usecase.py`.

| Entry | `file:line` | What to exercise |
| --- | --- | --- |
| Role loop | `start_factory_usecase.py:354-359` | absent → `worktree_add_detached`; present → `_refresh_role_worktree` |
| Refresh | `start_factory_usecase.py:361` | dirty (`:370-374`), unreadable SHA (`:377-379`), own commit via `merge_base` (`:380-384`), reset (`:385`), `self._health.remove(problem)` (`:386`) |
| Stale problem | `start_factory_usecase.py:388` | message `"<path> was not reset to origin/staging. It holds <blocker>. …"`, `logger.warning`, `health.add` |
| Key | `start_factory_usecase.py:73` | `STALE_WORKTREE_PROBLEM = "worktree-stale:{role}"` |
| Roles | `shared/domain/enums/role.py:15` | `SHARED_ROLES` = PO, Architect, DM, Review Lead, Operations Director (matches AC "each shared Agent") |
| Summary | `models/presenters/factory_status_presenter.py:17-23` | start summary ends with `Health problems: <message>` |
| Tests | `modules/control/usecases/test_start_factory_usecase.py` | the five named cases from the spec |

Later commits on the file: `git log --oneline 18ad4d9d..HEAD -- start_factory_usecase.py` lists 11
commits (`6efd8112` … `69a49623`: Stories 9.1, 9.6, 9.18, talk). `git diff 18ad4d9d..HEAD` on that file
shows **no change** to `_prepare_work_clone`, `_refresh_role_worktree`, `_stale_worktree` or
`STALE_WORKTREE_PROBLEM`. Other parts of `execute` changed (9.6 skill check, 9.1 stop notice). The
verifier must re-run the whole start path, not only the five unit cases.

Design state for 1.20 (findings, not resolved):

- **F-1.20-a.** `designs/04-egress-api/git.md:26` Role worktree row still says "only when absent". The
  spec's "Design gap, for `bmad-correct-course`" (`spec-1-20-worktree-refresh.md`, Design Notes) was never
  applied.
- **F-1.20-b.** The health key `worktree-stale:<role>` appears in no design file
  (`grep -rn worktree-stale designs/` finds nothing).
- **F-1.20-c.** Tracker: `sprint-status.yaml:58` says `backlog`; the spec frontmatter says `in-review`.

## Story 1.19 — verifier entry points

| Entry | `file:line` | What to exercise |
| --- | --- | --- |
| RPC map | `modules/auth/auth_module.py:11-12` | `control.auth`, `control.login`; an Agent caller gets `CF201` |
| Controller | `modules/auth/auth_controller.py:15`, `:19` | `auth`, `login` |
| Coordinator | `modules/auth/usecases/login_coordinator.py:65` | `execute`: `start` (`:110`), `code` (`:122`), `cancel`, `status` |
| Gate (shared) | `login_coordinator.py:79` | `require_login`: `CF612` with pending or new URL |
| Start gate | `modules/control/usecases/start_factory_usecase.py:157` | `RequireLoginCommand` before `SyncStagingCommand` |
| Start handler | `modules/auth/commands/handlers/require_login_handler.py:15` | delegates to `require_login` |
| Launch gate | `modules/sessions/commands/handlers/launch_session_handler.py:110` | `self._login.require_login()` before any window |
| Deny rule | `launch_session_handler.py:337`, `shared/domain/rules/render_settings.py:73` | every template must carry the `login.json` deny, else `CF608` |
| PTY child | `shared/api/impl/claude_auth_api.py:62`, `:89`, `:121`, `:124`, `:131` | `status`, `start_login` (URL regex `:30`), `submit_code`, `stop`, `PtyLoginChild` |
| CLI | `apps/cli_app.py:144-153`, `:429`; `shared/transports/cli/login_command.py:21`, `:34` | `celestia auth`, `celestia login [--code] [--cancel]`, `open_browser`, `open_url` |
| Wiring | `apps/runner_app.py:460`, `:862`, `:1047` | one coordinator, controller, handler |

Later commits on `main` since the Story commits (`git log --oneline 07c2b3c5..HEAD` on the auth files):

| Commit | Change | Effect on verification |
| --- | --- | --- |
| `81167617` | `_code` waits for the child to end (`login_coordinator.py:133`, `LOGIN_CODE_TIMEOUT`) before it reads `auth status` | Likely fix for the `TC-1.19-02` FAIL (`CF999`) in run `2026-11-10-01`. Unverified: re-run `TC-1.19-02`. |
| `282953c4`, `2a1eac75`, `4b81f626` | Story 8.5: `ReadAuthStatusUseCase`, `celestia auth` with no runner, install-check text | New CLI path; not in 1.19's ACs, but in the same CLI command. |

`apps/runner_app.py`, `apps/cli_app.py` and `launch_session_handler.py` changed in many Epic 9 commits
(9.13, 9.21, 9.23, 9.28, …); the login wiring lines above are at HEAD. Story 9.28 (`e8f9d909`,
`b8bc03b9`, `baafb5dd`) does not change 1.19 code; it reads `ClaudeAuthApi.status` from
`sum_meters_usecase.py:391`, `:446`.

Design state for 1.19 (findings, not resolved):

- **F-1.19-a.** `ClaudeAuthApi` is not in the outside-call table of
  `designs/01-project-structure/shared-domain.md` (`grep ClaudeAuthApi` finds nothing; rows `:133-149`).
- **F-1.19-b.** `claude auth status --json` and `claude auth login` have no row in
  `designs/04-egress-api/claude-cli.md` (`grep -i auth` finds nothing).
- **F-1.19-c.** Tracker: `sprint-status.yaml:57` says `in-progress`; the spec frontmatter says `done`.
  `epic-1: done` (`:38`) and `epic-1-retrospective: done` (`:60`) while 1.19-1.21 are open.
- **F-1.19-d.** `tests/uat/test-plan.md:657-660` says `TC-1.19-01`, `-02`, `-04` NOT RUN, but run
  `tests/uat/run/2026-11-10-01/summary.md` holds `-01` PASS (defect D1 raised), `-02` FAIL (`CF999`),
  `-04` PASS, on a pre-`81167617` tree. The index is stale.

## Story 1.21 — where it goes, and the design gaps

### Placement per D18 (`designs/01-project-structure/README.md:15-22`, `:138-145`)

Reading of the layers, for the builder. The final rows come from the correct-course.

| Part | Layer and folder |
| --- | --- |
| Code-shape check | pure rule, `shared/domain/rules/` (stdlib only) |
| Clipboard read | interface in `shared/domain/apis/`, implementation in `shared/api/impl/` (`pbpaste` subprocess) |
| Open the URL | existing `open_url` at `shared/transports/cli/login_command.py:34` |
| Wait and send loop | a use case in `modules/auth/usecases/` that depends on the clipboard API and a runner-call port |
| Entry | a CLI command in `apps/cli_app.py` + `shared/transports/cli/`; the CLI process row (`README.md:145`) registers `auth` today for `auth.status` only |
| Config | `login_host_command` in `shared/config/schemas/factory-config.schema.json`, `designs/06-data-modeling/factory-config.schema.json`, `shared/domain/entities/config.py`, `runtime/config/factory.toml`, `configuration.md` |

### Facts

- `login_host_command` is **not** in the config schema: `factory-config.schema.json:76-80` holds
  `login_timeout_min` and `open_browser` only. Not in `config.py:76-77`, not in `factory.toml:16-17`, not
  in `configuration.md:27-28`. `grep -rln login_host_command` finds only `epics.md` and the spine.
- `control.login` actions the helper calls (`designs/03-ingress-api/rpc/control.login.md:18-19`):
  `status` (or `start`) to read `url`, then `code` with `code`. Result `state`: `verified`, `pending`,
  `none`. Errors: `CF201`, `CF101`, `CF612`, `CF999` (`:34-39`).

### Design gaps (12). Each is a finding; none is resolved here.

| Id | Gap | Evidence |
| --- | --- | --- |
| G1 | No config contract: type, default, validation and Protected status of `login_host_command`. | `configuration.md:27-28`; `factory-config.schema.json:76-80`; spine `ARCHITECTURE-SPINE.md:610` only |
| G2 | Meaning is ambiguous: the helper program itself, or the host-to-guest wrapper (`tart-box …`) the helper runs `celestia` through. The default `tart-box` is the User's own script `~/bin/tart-box`, outside the repo, with no login command; a product default cannot depend on it. | `ARCHITECTURE-SPINE.md:610`; `~/bin/tart-box` (`grep -i login` finds only a comment) |
| G3 | No process, command or module entry for the helper: canon User CLI row lists `celestia login [--code <code>] [--cancel]` only; Processes table has no host helper; `auth` module rows have no helper use case. | `designs/README.md:155`; `01-project-structure/README.md:138-145`; `modules.md:56-77` |
| G4 | Transport host → guest is undefined. `control.login` is the runner's Unix socket inside the guest. How the host reaches it (SSH through the wrapper?) and how AD-2 binds that caller (an `sshd` chain) is not written. | `control.login.md:3-12`; AD-2; AD-25 "no port is forwarded" |
| G5 | On a VM the host has no Factory install and no `factory.toml`; where the host reads `login_host_command`, and how the helper reaches the host (installer), is not written. | `01-project-structure/README.md:113-137` (Mac layout); installer ships to the product repo only |
| G6 | "Code-shaped" has no definition. The schema has `minLength: 1` only. The real Claude Code 2.1.308 code format must be measured, not guessed. | `rpc/control.login.schema.json:43-47`; `epics.md:870-874` |
| G7 | Clipboard read has no outside-call row: command, poll interval, and how "the User clicks Copy code" is detected (a change from the first value?). "Reads the clipboard once" (AC 2) and "keeps waiting" after a bad value (AC 3) conflict without a read rule. | `shared-domain.md:133-149`; `04-egress-api/macos-host.md`; `epics.md:866-871` |
| G8 | No wait bound: how long the helper waits, and what it does when the login expires (`login_timeout_min`) or is cancelled. | `epics.md:862-864`; AD-25 timeout bullet |
| G9 | Rejected code vs. "keeps waiting": `_code` waits for the child to end (`login_coordinator.py:133`) and then answers `CF612` but keeps `login.json` pending. A next code goes to an ended child: `CHILD_GONE` if the write fails (`:128-130`), or the same refusal until the deadline if it does not. Whether Claude Code 2.1.308 ends its login child on a wrong code is unverified. The helper may "keep waiting" on a dead login. | `login_coordinator.py:122-139`; `claude_auth_api.py:138-141` |
| G10 | `open_browser` vs. the helper: on one machine `celestia login` already opens the URL; a helper that also opens it opens it twice. No rule says which wins. | `cli_app.py:467`; `login_command.py:21-39`; `configuration.md:28` |
| G11 | "Says so in plain words" and "reports logged in": no output channel is named (host terminal, notification, exit code). | `epics.md:870-874` |
| G12 | Trigger: who starts the helper, and when. AC 1 says "Given a pending login"; nothing says whether the helper calls `start` when none waits (for example after the 9.28 Escalation "run `celestia login`"). | `epics.md:862-864`; spine `:395` |

## Deferred items the three Stories unlock

The register has no ids; items are named by line and `source_spec`.

| Line | `source_spec` | Unlocked by | Note |
| --- | --- | --- | --- |
| `deferred-work.md:539-541` | `spec-9-6-start-refuses-a-missing-named-skill.md` | 1.20 | "Blocker: Story 1.20's shared-Role worktrees follow `staging`. Unblock: the check pairs each Role with its own worktree." 1.20 removes the blocker; the pairing is new work, out of this close-out's scope (decision 4). |

No other item names 1.19, 1.20, 1.21, `login_host_command` or the clipboard. `deferred-work.md:491-493`
(`install-check` judges Claude Code by `--version` only, source `spec-8-5-auth-before-first-start.md`) is
near 1.19 but is not unlocked by it: its unblock is "one Story that adds the auth read to `install-check`".

## Existing UAT cases against the current code

| Case | Matches code? | Notes |
| --- | --- | --- |
| `TC-1.19-01` | Yes | `CF612`, URL `https://claude.com/cai/oauth/authorize`, `login.json` mode `600` with `url`/`started_at`/`deadline`/`state` match `login_coordinator.py:34`, `:146`. Gate order unchanged (`start_factory_usecase.py:157`). |
| `TC-1.19-02` | Yes for names and codes | Last step "the start … launches the shared Agents" (`:48`) now also passes the 9.6 skill check, the 9.13 deployed runtime and the contacts seed; a stand-in `claude` may fail there for reasons outside 1.19. |
| `TC-1.19-03` | Yes for commands | Uses the demo Factory home `~/.celestia/bmad-labs-celestia-factory-test` (`:32`, `:38`, `:41`). The current-situation note says that home holds the 2026-12-17 demo state and a UAT uses its own home. Live with the User (decision 3). |
| `TC-1.19-04` | Yes | Asserts the message holds `No login waits`; code `login_coordinator.py:29`. |
| `TC-1.20-01` | Yes for names | `was not reset to origin/staging` (`start_factory_usecase.py:391`), `Agents running:` (`:189`), `health.json` `problems[].key` (`json_health_problem_repository.py:52`), `logs/runner.err.log` (`runner_commands.py:79`) all match. Design ref `git.md:26` names the old row (F-1.20-a). It uses the demo home (`:36`), and it pushes two commits to `main` of the scratch repo `bmad-labs/celestia-factory-test` (`:48-52`, `:85-89`). |

No UAT case exists for 1.21 yet.

## Risks

1. **1.21 intent gaps.** G1-G12. Building now means guessing the contract. Needs `bmad-correct-course`
   and the User's approval first.
2. **The User's real Mac.** The 1.21 helper reads the host clipboard and opens the host browser. On this
   machine the host is the User's Mac and the sign-in is the User's own Claude account. AGENTS.md
   section 9: that run is the User's job. `TC-1.19-03` and the 1.21 "Copy code" case stay live with the
   User (decision 3). An agent must not read the host clipboard or open a host browser.
3. **Secrets in evidence.** The URL and the code are secrets (NFR-2). UAT evidence for `TC-1.19-01`,
   `-02`, `-03` captures CLI answers that hold the URL. Redact before the run folder is kept.
4. **Outward writes.** `TC-1.20-01` pushes to `main` of the scratch GitHub repo. It is the scratch repo,
   not the User's product repo, but it is a remote write; the guest `gh` login exists only in
   `zsh -ilc`, so a non-interactive push may fail on credentials.
5. **Shared demo home.** `TC-1.19-03` and `TC-1.20-01` use `~/.celestia/bmad-labs-celestia-factory-test`,
   which holds the 2026-12-17 demo state. A run there changes that state. Point the cases at a run-owned
   home, or accept the change.
6. **Stale verification.** 1.19's last UAT ran before `81167617` and before Epic 9. The `TC-1.19-02`
   FAIL may be fixed; only a re-run says so.
7. **Tracker drift.** `epic-1: done` and `epic-1-retrospective: done` while three Stories are open
   (`sprint-status.yaml:38`, `:57-60`).
