# Sprint Change Proposal — Story 1.21 host login helper

Date: 2026-12-17. Tree: `9e8f2e7b` on `chore/close-epic-1`. Author: correct-course-epic-1 (Sonnet 5.5, medium). Status: **approved and applied, 2026-12-17** (not committed).
Review pack for the User: `sprint-change-proposal-2026-12-17-epic-1-login-helper.html` (same folder; it shows the draft before approval).

## 0. Approval record (2026-12-17)

**Approved option: Option 2** (`celestia login --clipboard`). Options 1 and 3 are not taken; their clauses (A1-A4, H1-H10) are not applied.

User decisions (approval tier):

1. Option 2 approved. The User's words: "The Agent using script to observe for the code. As soon as user copy the code into clipboard. Then it send the code to the factory. Agent never read and know the code." The script is started by the User or the User's own assistant session, not by the runner and not by a Factory Agent. AD-2 (`ARCH/ARCHITECTURE-SPINE.md:146`) already treats a caller with no registered `claude` ancestor as the User.
2. On a rejected code (`CF612`) the helper stops and says to run `celestia login --clipboard` again (the AC added in E2).

Added to the batch before applying — **E10, no code in any output the starter can read.** The helper's stdout, stderr, exit message, logs and records never hold the clipboard value or the code. A session that starts the helper in the background learns only the outcome: `logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`. The only allowed starter is a caller with no registered `claude` ancestor; a Factory Agent stays refused (`CF201`). E10 is written into:

| Where | Form |
| --- | --- |
| `ARCH/ARCHITECTURE-SPINE.md:610` (E1) | rule in the AD-25 bullet (tier `architecture`) |
| `EPICS` Story 1.21 | AC "any run of the helper, by the User or by the User's assistant session in the background" (E2, tier `design-contract`) |
| `DES/04-egress-api/macos-host.md` `## Clipboard` (E7) | rows `Output` and `Starter` |
| `DES/01-project-structure/modules.md` `WaitForLoginCodeUseCase` (E8) | printed lines are the five outcome sentences only |

Leader decisions (detail tier): D1-D4 and E9 approved as drafted. D1 is worded so it stays true after the Story 1.20 fix that counts a squash-merged Agent commit as held by `origin/staging` (decision 6).

Applied to 10 files: `ARCHITECTURE-SPINE.md`, `epics.md`, `designs/README.md`, `designs/01-project-structure/{README,modules,shared-domain,configuration}.md`, `designs/04-egress-api/{macos-host,git,claude-cli}.md`. Not touched: code, `sprint-status.yaml`, `tests/`, the PRD, the config schemas.
Sweep: `grep -rn login_host_command` over the planning artifacts (this proposal excluded): 0 hits. `grep tart-box` over `architecture/` and `epics.md`: 0 hits. Checks run from `designs/`: `check_states.py` — no difference reported (last two lines: Help Request table 4 edges, diagram 4; Escalation 5, 5); `check_api.py` — methods 49, negative cases 291, problems 0. No renderer ran: no touched file is generated.

Path shorthand used below:

- `ARCH/` = `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/`
- `DES/` = `ARCH/designs/`
- `PRD` = `.ai-aftifacts/planning-artifacts/prds/prd-celestia-factory-2026-10-29/prd.md`
- `EPICS` = `.ai-aftifacts/planning-artifacts/epics.md`

## 1. Issue summary

Story 1.21 (`EPICS:858-877`) cannot be built. Its one config name, `login_host_command`, has no contract. The design leaves 12 gaps, G1-G12 (`plan-epic-1-close.md:114-129`). A builder would guess each one. AGENTS.md section 6 says: stop, cite evidence, propose a correction, get the User's approval.

Stories 1.19 and 1.20 are not blocked. Four detail-tier document fixes (section 6) come from their verification and ride in this proposal.

### Intent check

`intent/ai-software-factory/` has no text on login, clipboard or host helper (`grep -i -E "login|clipboard"` on `intent.md`, `fr.md`, `nfr.md`, `memlog.md`: no hit). It says the Factory runs while the computer is on and starts from Claude Code (`intent.md:153`, `fr.md:16-37`). No option below contradicts it. The helper promise is in the PRD, `PRD:179` (FR-39).

### Gap verification (each re-read at `9e8f2e7b`)

| Id | Verdict | Evidence I re-read |
| --- | --- | --- |
| G1 | Confirmed | `grep -rn login_host_command` finds `ARCH/ARCHITECTURE-SPINE.md:610` and `EPICS:866` only. Not in `DES/01-project-structure/configuration.md:27-28`, `runtime/celestia/shared/config/schemas/factory-config.schema.json:76-80`, `shared/domain/entities/config.py:76-77`, `runtime/config/factory.toml:16-17`, `DES/06-data-modeling/factory-config.schema.json`. |
| G2 | Confirmed, and stronger | `~/bin/tart-box` (read only) has the commands `start gui vnc stop status ip ssh logs start-mcp stop-mcp delete` (header `:3-13`, `case` at `:246-312`). It has no login command. Its `ssh)` branch is `exec ssh -i "$SSH_KEY" … "$GUEST_USER@$VM_IP"` (`:305-308`): it forwards no command argument. `TC-1.19-03` writes `tart-box ssh '<cmd>'` (`tests/uat/testcases/TC-1.19-03-url-out-code-back.md:38`); by this reading the quoted command is dropped and an interactive shell opens. I did not run it. `AGENTS.md` section 15 itself calls `tart-box` "the User's" wrapper at `~/bin`; the installer ships to the product repo only. A product default cannot name a script outside the repo: on any other machine it is absent. |
| G3 | Confirmed | `DES/README.md:155` lists `celestia login [--code <code>] [--cancel]` only. `DES/01-project-structure/README.md:145` registers `auth` for `auth.status` only. `DES/01-project-structure/modules.md:70-71` has two use cases, neither a helper. |
| G4 | Confirmed | `DES/03-ingress-api/rpc/control.login.md:3-12` is the runner's Unix socket in the guest. The caller binding walks `ps` ancestors to the nearest registered `claude` pid (`DES/04-egress-api/macos-host.md`, "Ancestors" row). A process that `sshd` starts has no such ancestor, so it binds as `user`. True, but written nowhere for the helper. |
| G5 | Confirmed | `DES/01-project-structure/README.md:113-137` is the Mac layout. A VM host has no `~/.celestia/<repo>/` and no `factory.toml`. |
| G6 | Confirmed; cannot measure | `control.login.schema.json:43-47` has `minLength: 1` only. The Claude Code 2.1.308 code format is in no repo document (`grep -i -E "copy code\|paste.?code\|pbpaste"` over `ARCH/research`, `DES`, spine: no hit). Reading it needs a real login; the brief forbids that. Left as an `[ASSUMPTION]` with an owner (DQ below). |
| G7 | Confirmed | `DES/01-project-structure/shared-domain.md:133-149` and `DES/04-egress-api/macos-host.md` have no clipboard row. AC 2 "reads the clipboard once" and AC 3 "keeps waiting" need a read rule (`EPICS:869-873`). |
| G8 | Confirmed | `EPICS:862-864` names no wait bound. `control.login status` returns `state`, `url` only, no `deadline` (`control.login.md:28-32`). |
| G9 | Confirmed; the Claude Code half is unverifiable here | `login_coordinator.py:122-139`: after `CF612` for a refused code, `login.json` stays pending (`_clear` runs only on `OSError` or `verified`). `_code` first waits for the child to end (`:133`). Whether Claude Code 2.1.308 ends the child on a wrong code needs a real login. |
| G10 | Confirmed | `apps/cli_app.py:462-467`: `celestia login start` already calls `open_url(url)` when `open_browser` is true. A helper that also opens the URL opens it twice. |
| G11 | Confirmed | `EPICS:870-873` says "reports" and "says so in plain words"; no channel is named. |
| G12 | Confirmed | `EPICS:866` says "Given a pending login". `LoginCoordinator._start` (`login_coordinator.py:110-120`) is idempotent: a second `start` returns the same URL, or `verified` when logged in. Nothing says the helper may call `start`. |

No gap dropped. G6 and the Claude Code half of G9 stay open by design: they need the User's real Mac.

### Measured facts (no real login, no clipboard read, no browser)

- `tart-box` has 11 commands and none is a login command. Only `ssh` reaches the guest, and it forwards no command (above).
- A product default must not depend on `tart-box`: it sits in `~/bin`, outside the repo and outside the installer's copy list.
- Code shape: no document and no Claude Code help text in the repo states it. I did not run `claude auth login`. The shape stays unmeasured.
- Code-side facts the options use: `open_url` at `runtime/celestia/shared/transports/cli/login_command.py:34` and `open_browser` at `:21`; `ClaudeAuthApi` at `runtime/celestia/shared/domain/apis/claude_auth_api.py:36`; `LOGIN_CODE_TIMEOUT` at `shared/domain/constants/timings.py:120`.

## 2. Impact analysis

| Area | Effect |
| --- | --- |
| Epic 1 | Epic 1 closes only after 1.21 is built or deferred. Option 1 closes it with 1.19 and 1.20. |
| PRD | `PRD:179` (FR-39) promises "the Factory's host helper reads the code from the clipboard". Options 2 and 3 keep it true. Option 1 changes it (tier `prd`). |
| Architecture | AD-25 last bullet (`ARCH/ARCHITECTURE-SPINE.md:610`) changes in every option. |
| Design package | Options 2 and 3 add rows to six files. Option 3 adds config schema, installer and process rows. |
| Code | None now. Nothing is built. |
| User's Mac | Options 2 and 3 read the clipboard and open a browser at run time. Per AGENTS.md section 9 the live run is the User's job. |

## 3. Options

All three include the four detail fixes (section 6). Clause ids: `E` = option 2, `A` = option 1, `H` = option 3.

### Option 1 — Defer Story 1.21 to post-MVP

Tag the Story and its spine bullet `[POST-MVP]`. The MVP stand-in is `celestia login --code <code>`, which already works with no helper and no file (`EPICS:875-877`; `login_coordinator.py:122`).

| Id | File:line | OLD → NEW | Tier | Blocks |
| --- | --- | --- | --- | --- |
| A1 | `EPICS:858` | OLD `### Story 1.21: The host helper completes the login without a file` → NEW `### Story 1.21: The host helper completes the login without a file [POST-MVP]` ; add under the story text: `Not built in the MVP. The MVP stand-in is \`celestia login --code <code>\` (Story 1.19).` | `design-contract` (build plan; BMAD may update `epics.md`) | Epic 1 close |
| A2 | `ARCH/ARCHITECTURE-SPINE.md:610` | OLD `  - A host helper (\`login_host_command\`, default \`tart-box\` on this machine) gets the URL from …` → NEW `  - [POST-MVP] A host helper gets the URL from \`control.login\`, opens it on the host, waits for the code the page offers to copy, and sends it through \`control.login code\`. The clipboard is read only while a login is pending and only for a code-shaped value; it is never logged or stored. MVP stand-in: \`celestia login --code\`, which needs no helper.` (the key name `login_host_command` is dropped) | `architecture` | Epic 1 close |
| A3 | `PRD:179` | OLD `The Factory's host helper reads the code from the clipboard once the User clicks Copy code on the page, and sends it through \`control.login code\`; \`celestia login --code\` stays as the fallback.` → NEW `[POST-MVP] The Factory's host helper reads the code from the clipboard once the User clicks Copy code on the page, and sends it through \`control.login code\`. In the MVP the User pastes the code with \`celestia login --code <code>\`.` | `prd` | Epic 1 close |
| A4 | `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` (1.21 key) | mark 1.21 deferred; leader action, outside this proposal's files | `detail` — tracker, no promise | no |

Cost: three one-line document edits. No code, no UAT.
User loses: **the click-once login.** The User copies the code from the page and runs `celestia login --code <code>`. On a VM the User runs it through the wrapper.
Leaves open: G1-G12 all stay open for the later Story. They are not closed, only parked.

### Option 2 — Local flag: `celestia login --clipboard` (recommended)

The helper is a flag of the existing `celestia login` command. It runs where `celestia` runs, so it sees the runner socket and the clipboard on the same machine. No new config key. No outside script. The VM clipboard relay goes to post-MVP.

Closes: G1 (no key), G2 (no wrapper), G3 (named entry and use case), G4 and G5 (not applicable: the helper never crosses a host boundary), G6 (loose shape, see E5), G7, G8, G9, G10, G11, G12.

| Id | File:line | OLD → NEW | Tier | Blocks |
| --- | --- | --- | --- | --- |
| E1 | `ARCH/ARCHITECTURE-SPINE.md:610` | OLD `  - A host helper (\`login_host_command\`, default \`tart-box\` on this machine) gets the URL from \`control.login\`, opens it on the host, waits for the code the page offers to copy, and sends it through \`control.login code\`. The clipboard is read only while a login is pending and only for a code-shaped value; it is never logged or stored. \`celestia login --code\` is the fallback and needs no helper.` → NEW `  - \`celestia login --clipboard\` is the host helper. It runs where \`celestia\` runs: it starts or reads the login through \`control.login\`, waits for the clipboard to change to a code-shaped value, sends it once through \`control.login code\`, and stops. The clipboard is read only while a login is pending; the value is never logged or stored. On a VM or container the clipboard is not reachable: \`celestia login --code\` is the path, and a clipboard relay across the boundary is [POST-MVP].` | `architecture` | 1.21 |
| E2 | `EPICS:858-877` | OLD title `The host helper completes the login without a file`; AC 1 `Given a pending login and a configured \`login_host_command\``; AC 3 `Given a clipboard value that is not code-shaped, or a rejected code / Then the helper sends nothing, keeps waiting, and says so in plain words`; AC 4 `Given no helper is configured, or \`celestia login --code <code>\` is used` → NEW AC 1 `Given \`celestia login --clipboard\` and Claude Code is not logged in / Then it starts or reads the login, opens the URL once (as \`celestia login\` does, \`open_browser\` applies), and waits`; AC 2 unchanged except `reads the clipboard once` → `reads a new clipboard value once`; AC 3 `Given a clipboard value that is not code-shaped / Then it sends nothing, keeps waiting, and says so in plain words` + new AC `Given Claude Code rejects the code (\`CF612\`) / Then it stops and says: run \`celestia login --clipboard\` again`; new AC `Given the login ends (state \`none\` or \`verified\`) / Then it stops`; AC 4 `Given \`--clipboard\` is not used, or the Factory runs in a VM / Then \`celestia login --code <code>\` works with no clipboard and no file` | `design-contract` | 1.21 |
| E3 | `DES/README.md:155` | OLD `celestia login [--code <code>] [--cancel]` → NEW `celestia login [--code <code> \| --clipboard] [--cancel]` | `design-contract` | 1.21 |
| E4 | `DES/01-project-structure/README.md:145` | OLD `\`auth\` (\`auth.status\` only, when no runner answers); a thin client of the runner socket for every other command` → NEW `\`auth\` (\`auth.status\` when no runner answers; \`WaitForLoginCodeUseCase\` for \`login --clipboard\`, which calls the runner socket and the clipboard port); a thin client of the runner socket for every other command` | `design-contract` | 1.21 |
| E5 | `DES/01-project-structure/shared-domain.md:69` (after `login_state`, new row in Pure rules) | NEW `\| \`login_code_shape\` \| clipboard text → \`true\` when, after trimming, it is one token of 1 to 512 characters with no whitespace and no control character \| FR-39, AD-25 \|` — deliberately loose: `claude auth status` is the real check, and a rejected code ends the helper (E2). `[ASSUMPTION]` the real code format is measured by the User's live run (DQ-L1); the rule is tightened then. | `design-contract` | 1.21 |
| E6 | `DES/01-project-structure/shared-domain.md:149` (after `LoginEnvApi`, new row in the outside-call table) | NEW `\| \`ClipboardApi\` \| \`MacosClipboardApi\` \| \`read() -> str \| None\` (None: empty or unreadable) — \`celestia login --clipboard\` only \|` | `design-contract` | 1.21 |
| E7 | `DES/04-egress-api/macos-host.md:53` (new section before `## Power and processes`) | NEW `## Clipboard` with rows: command `pbpaste`, 2 s timeout `[ASSUMPTION]`; polled every 1 s only while the helper runs; the value present when the helper starts is the baseline and is ignored; the first code-shaped value that differs from the baseline is sent once; the same value is never sent twice; caller: the `celestia` CLI only; the value is never printed, logged or stored. Also in the header line of the file: add `ClipboardApi` to the Ports list. | `design-contract` | 1.21 |
| E8 | `DES/01-project-structure/modules.md:63` and after `:71` | OLD `CLI entry \`auth.status\`` → NEW `CLI entries \`auth.status\`, \`login.clipboard\``; new use case row `\| \`WaitForLoginCodeUseCase\` \| \`login.clipboard\` (CLI) \| Calls \`control.login start\` through \`RunnerApi\` (idempotent: a second start returns the same URL, or \`verified\`); polls \`ClipboardApi.read\` every 1 s and \`control.login status\` every 5 s; sends a new code-shaped value once with \`control.login code\`; stops on \`verified\`, on state \`none\` (expired or cancelled: the runner's \`login_timeout_min\` is the only bound), or on \`CF612\` for the code \| \`LoginPresenter\` \|` | `design-contract` | 1.21 |
| E9 | `DES/01-project-structure/configuration.md:28` | OLD `\`celestia login\` opens the printed authorize URL in the User's browser; \`false\` leaves it for the User, as on a VM or container host (FR-39)` → NEW same, plus `; \`login --clipboard\` opens the URL once through the same \`start\` call and never opens it again` | `detail` — boundary: `configuration.md:28` already says `celestia login` opens the URL; E9 only states that the flag adds no second open (`login_command.py:34`) | no |

Output channel (G11), recorded in E2 and E8: the helper prints through the existing `login_summary` path on stdout: `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `Claude Code is logged in.`. Exit status follows `celestia login` (0 on verified, nonzero on refused or ended).

No change needed (checked): PRD `PRD:179-180` (reads true: "host helper" = this flag, the VM line keeps the `--code` path); `DES/03-ingress-api/` (`control.login` is unchanged: same actions, same errors); `DES/04-egress-api/macos-host.md` ports beyond E7; config schema `runtime/celestia/shared/config/schemas/factory-config.schema.json` and `DES/06-data-modeling/factory-config.schema.json` (no new key); `configuration.md` key table.

Cost: nine document clauses; code is one rule, one port plus one `pbpaste` implementation, one use case, one CLI flag, tests beside each. Live "Copy code" UAT is the User's.
User loses: **the VM or container clipboard automation.** On a VM the User still runs `celestia login --code <code>`. Today the Factory runs on the User's Mac in the MVP, so this loss is for later.
Leaves open: DQ-L1 real code format; G9 Claude Code half; the VM clipboard relay `[POST-MVP]`.

### Option 3 — Host script and wrapper (full VM support)

Keep `login_host_command` as the argv prefix that reaches a remote `celestia`. A host script, shipped by the installer, does the clipboard work.

Closes G1-G12 as written, with these extra clauses:

| Id | File:line | OLD → NEW | Tier | Blocks |
| --- | --- | --- | --- | --- |
| H1 | `runtime/celestia/shared/config/schemas/factory-config.schema.json:76-80` and `DES/06-data-modeling/factory-config.schema.json` | NEW key `login_host_command`: `{"type":"array","items":{"type":"string","minLength":1},"minItems":1}` (argv, not a shell string: no shell parsing) | `design-contract` | 1.21 |
| H2 | `DES/01-project-structure/configuration.md:27-28` and `runtime/config/factory.toml:16-17` | NEW row `login_host_command`, list of strings, default **absent = no helper** (never `tart-box`), Protected like every `factory.toml` key (AD-22) | `design-contract` | 1.21 |
| H3 | `ARCH/ARCHITECTURE-SPINE.md:610` | OLD default `tart-box` → NEW `login_host_command` is the argv that runs \`celestia\` on the Factory's machine from the host; unset = no helper; the host script is installed by the installer to \`~/.celestia/bin/celestia-login-host\` | `architecture` | 1.21 |
| H4 | `DES/01-project-structure/README.md:113-137` and `:140-145` | NEW "Layout on the host" block and a Processes row `Host helper \| apps/login_host_app.py \| the User, on the host \| auth` | `design-contract` | 1.21 |
| H5 | `DES/README.md:155` | NEW canon row for the host script | `design-contract` | 1.21 |
| H6 | `DES/03-ingress-api/rpc/control.login.md:3-12` | NEW line: a caller reached through `sshd` has no `claude` ancestor and binds as `user` (AD-2) | `design-contract` | 1.21 |
| H7 | `DES/04-egress-api/macos-host.md` | NEW `## Clipboard` (as E7) plus `## Host to guest` (the argv, a 5 s connect timeout `[ASSUMPTION]`) | `design-contract` | 1.21 |
| H8 | `DES/01-project-structure/modules.md`, `shared-domain.md` | rows as E5, E6, E8 | `design-contract` | 1.21 |
| H9 | `installer/` (new copy step), `EPICS:858-877` | the installer copies the host script; ACs as E2 plus an AC for the argv path | `design-contract` | 1.21 |
| H10 | outside the repo: `~/bin/tart-box` `ssh)` branch must pass `"$@"` | not a repo change; the User owns it | outside scope | 1.21 live run |

Cost: three new code areas (host app, installer step, config key in five files) plus all of option 2. A VM live test needs the User's Mac clipboard and a guest; an agent cannot run it.
User loses: nothing in the PRD promise; pays the most.
Leaves open: DQ-L1; G9 Claude Code half; a Linux or container host (no `pbpaste`); the `tart-box` edit (H10); the host-side config location when the Mac has no Factory install.

## 4. Recommendation

**Option 2.** It keeps the PRD promise on the machine where the MVP runs, adds no config key and no dependency outside the repo, and leaves PRD and intent untouched. Option 1 is the cheaper close and is sound if the User wants Epic 1 closed now: the click-once step is convenience, not safety, and `--code` already meets FR-39's "the User never edits a file". Option 3 spends on a VM path that the MVP does not need (project memory: MVP Agents use the User's Mac; the whole Factory in a VM is post-MVP) and depends on a script the repo does not own.

## 5. Open items

| Id | Item | Owner |
| --- | --- | --- |
| DQ-L1 | Real Claude Code 2.1.308 code format and length class; confirms or tightens `login_code_shape` (E5) | User, in the live "Copy code" run |
| DQ-L2 | Does Claude Code 2.1.308 end its login child on a wrong code? (G9) | User, same run; the helper stops on `CF612` either way |

## 6. Detail-tier fixes (all options)

The leader decides these; no User answer is needed. Each stays inside a boundary already approved.

| Id | File:line | OLD → NEW | Boundary line that makes it detail | Owner Story | Blocks |
| --- | --- | --- | --- | --- | --- |
| D1 (F-1.20-a) | `DES/04-egress-api/git.md:26` | OLD `\| Role worktree \| \`git worktree add --detach <work>/<role> origin/staging\`, only when absent; the Agent makes its own \`plan/\`, \`blueprint/\`, \`proposal/\` or \`retro/\` branch there \| work clone \| \`StartFactoryUseCase\` \| exit code \| AD-8 \|` → NEW `\| Role worktree \| \`git worktree add --detach <work>/<role> origin/staging\` when absent; when present and \`git -C <path> status --porcelain\` is empty and its \`HEAD\` is held by \`origin/staging\`, \`git -C <path> reset --hard origin/staging\`; otherwise left alone and the health problem \`worktree-stale:<role>\` opens; the Agent makes its own \`plan/\`, \`blueprint/\`, \`proposal/\` or \`retro/\` branch there \| work clone \| \`StartFactoryUseCase\` \| exit code \| AD-8 \|` — "held by `origin/staging`" is true for an ancestor commit and for a squash-merged one, so the row stays true after fix round 1 of Story 1.20 | The behaviour is approved text: `EPICS:844-856` (Story 1.20 ACs 1-4). The row only catches up with it. | 1.20 | no |
| D2 (worktree-stale key) | `DES/01-project-structure/modules.md:41` (`StartFactoryUseCase` row) | OLD `…prepares the work clone, its \`staging/\` and Role worktrees; sends \`LaunchSessionCommand\`…` → NEW `…prepares the work clone, its \`staging/\` and Role worktrees (a clean Role worktree resets to \`origin/staging\`; a dirty one, or one holding a commit \`origin/staging\` lacks, stays and opens the health problem \`worktree-stale:<role>\`, removed by the start that resets it); sends \`LaunchSessionCommand\`…` | `EPICS:849-856` already names the key `worktree-stale:<role>`; code `start_factory_usecase.py:73` (`STALE_WORKTREE_PROBLEM`). `grep -rn worktree-stale DES/` finds nothing today. | 1.20 | no |
| D3 (F-1.19-a) | `DES/01-project-structure/shared-domain.md:149` (new row after `LoginEnvApi`, inside `:133-149`) | NEW `\| \`ClaudeAuthApi\` \| \`ClaudeAuthProcessApi\` \| \`status(pin) -> AuthStatus\` (\`CF999\` when it does not answer in 10 s), \`start_login(pin, timeout) -> LoginAttempt\` (PTY child; the first authorize URL within 20 s), \`submit_code(attempt, code)\`, \`stop(attempt)\` — \`LoginCoordinator\`, \`ReadAuthStatusUseCase\`, \`SumMetersUseCase\` \|` | The interface exists at `runtime/celestia/shared/domain/apis/claude_auth_api.py:36`; `DES/01-project-structure/modules.md:70-71` already names `ClaudeAuthApi.status`. The table lists every outside-call interface (`shared-domain.md:127-131`). | 1.19 | no |
| D4 (F-1.19-b) | `DES/04-egress-api/claude-cli.md:68-74` (`## Other calls` table, two new rows) | NEW `\| Auth status \| \`<claude> auth status --json\`, 10 s timeout, \`CLAUDE_CONFIG_DIR\` = the Factory config folder \| \`LoginCoordinator\`, \`ReadAuthStatusUseCase\`, before every launch \| \`loggedIn\` (bool, required), \`authMethod\` (string) \|` and `\| Auth login \| \`<claude> auth login\` on a PTY, same config folder; one child at a time; the first \`https://claude.com/cai/oauth/authorize\` line is the URL; the code goes to its stdin \| \`LoginCoordinator\` (\`control.login start\`, \`code\`) \| URL line; exit when the credential is saved or refused \|` | AD-25 (`ARCH/ARCHITECTURE-SPINE.md:598-607`) already decides both calls; `claude-cli.md` is the egress table of every `claude` call. | 1.19 | no |

## 7. Tier count

| Option | `intent` | `prd` | `architecture` | `design-contract` | `detail` |
| --- | --- | --- | --- | --- | --- |
| Common fixes (D1-D4) | 0 | 0 | 0 | 0 | 4 |
| Option 1 (A1-A4) | 0 | 1 | 1 | 1 | 1 |
| Option 2 (E1-E9) | 0 | 0 | 1 | 7 | 1 |
| Option 3 (H1-H10) | 0 | 0 | 1 | 8 | 0 (H10 is outside the repo) |

Recommended batch (Option 2 + D1-D4): **13 clauses** — 0 `intent`, 0 `prd`, 1 `architecture`, 7 `design-contract`, 5 `detail`.

## 8. Implementation handoff

Scope: **Moderate.** Documents change before code.

1. The User picks an option (decision 1 in the review pack).
2. After approval, the leader (or an `architecture-design` pass) applies the clauses in this order: spine, `epics.md`, canon, each design file, then re-greps the retired name `login_host_command` (expect no hit outside `EPICS` history and this proposal). No renderer runs: none of the touched design files is a generated file.
3. D1-D4 go through the leader at the Story 1.19 and 1.20 closes.
4. Story 1.21 builds from the corrected `epics.md`. Success criteria: each AC has a test; the four commands in AGENTS.md section 9 pass; the live "Copy code" case is written and marked BLOCKED for the User, because the clipboard and browser are the User's Mac.

Rollback: one commit reverts every document clause.
