# Sprint change proposal — Epic 8 contract corrections

Date: 2026-11-10
Source tree: `c178d0e`
Status: **approved and applied 2026-11-10**. C1 and C2 were approved in the session, E3 was answered **A**, and
C3 with the T items was applied as a detail change. Edits are in the spine, `epics.md`, `error-codes.md`, and
the design package: `README.md`, `06-data-modeling/README.md`, `contacts.schema.json`,
`01-project-structure/README.md`, `modules.md`, `03-ingress-api/user-control.md`, `04-egress-api/macos-host.md`.
Owner: the build leader. Writer: correct-course subagent.
Source of the defects: `tests/uat/run/2026-11-10-04/summary.md`.
Review pack: `sprint-change-proposal-2026-11-10-epic-8-contracts.html`.

## 1. Issue summary

Epic 8 builds three behaviours that a live run showed the court lacks. Each one contradicts a document that an
approval tier covers, so the code cannot follow the Story until the document changes.

| Conflict | Defect | Evidence | Contradiction |
| --- | --- | --- | --- |
| Contacts seed | D4: no `.factory/contacts.json` on a fresh court; four of five Agents reported it | `tests/uat/run/2026-11-10-04/summary.md:35`, a repeat of run `2026-11-10-01` | AD-3 says only the Delivery Manager changes the file (`ARCHITECTURE-SPINE.md:158`); Story 8.1 makes the runner seed it |
| Sign-in before the first start | D1: `celestia auth` answers `CF601` with no runner | `tests/uat/run/2026-11-10-04/summary.md:32` | The module map runs `auth` on the runner only (`designs/01-project-structure/README.md:148`); FR-44 asks for an answer before a runner exists (`epics.md:104`) |
| Two tabs | D7: iTerm2 showed two windows, not two tabs | `tests/uat/run/2026-11-10-04/summary.md:38` | D26 promises two tabs without a condition (`designs/README.md:237`); FR-45 allows "or the CLI names the setting that turns it on" (`epics.md:105`) |

The three conflicts are independent. Each clause below closes one conflict.

## 2. Impact analysis

### Epic and stories

- Epic 8 is not re-sliced. The six Stories stay.
- Story 8.1 (FR-41) waits on C1. Its acceptance criteria already match the new AD-3 wording, so no Story edit follows.
- Story 8.5 (FR-44) waits on C2. Clause C2 is the design change that Story 8.5's last acceptance criterion
  requires: "the design change is approved by `bmad-correct-course`" (`epics.md:2147`).
- Story 8.6 (FR-45) does not wait on C3. C3 corrects one promise in D26 and three rows that repeat it.

### Artifacts

| Artifact | Clauses | Effect |
| --- | --- | --- |
| `ARCHITECTURE-SPINE.md` | C1 | AD-3 and the AD-11 single-owner table gain the start seed |
| `epics.md` | C1 | One broker sentence states the seed |
| `designs/README.md` | C1, C3 | The record catalog owner cell and D26 |
| `designs/06-data-modeling/README.md` | C1 | The snapshot owner cell |
| `designs/01-project-structure/README.md` | C2 | The CLI process row and the `auth` module row |
| `designs/01-project-structure/modules.md` | C1, C2 | The `control` command row, the `talk` seed use case, the `auth` heading and controller row |
| `designs/03-ingress-api/user-control.md` | C2, C3 | The User command table, the runner-not-running rule, the D26 row |
| `designs/04-egress-api/macos-host.md` | C3 | The iTerm2 setting row and the Result row |

No record schema changes. No error code changes. No CLI command is added or renamed.

### Technical

- C1 adds one command and one use case: `SeedContactsCommand` from `control.start` to `talk`, and
  `SeedContactsUseCase`. The runner stays the only writer of `.factory/` (AD-5). The DM keeps
  `celestia contacts set`.
- C2 adds a read-only controller entry `auth.status` to the `auth` module and registers that module in the CLI
  composition root. The entry calls `ReadAuthStatusUseCase`, which calls `ClaudeAuthApi.status` and reads no
  `registry/login.json`. The runner path `control.auth` is unchanged.
- C3 changes text only. `MacosItermApi` gains no defaults write. Both settings belong to the User's iTerm2, so the
  CLI prints them and does not change them.

## 3. Recommended approach

**Direct adjustment.** Change the eight files and no Story. Do not roll back work: no Epic 8 code exists yet
(`current-situation-epic-8.md:12`). Do not reduce scope. Each conflict is one clause.

Scope class: **minor**. The leader applies the edits after the User answers; no backlog reorganization follows.

## 4. Detailed change proposals

### C1 — The runner seeds `contacts.json` once at start

- Tier: **architecture**. The clause changes AD-3 and the AD-11 owner table.
- Boundary: none above it. AD-3 is the boundary that conflicts, and FR-41 (`epics.md:101`) asks for the seed.
- Owner Story: **8.1**. Blocks it: **yes**. A builder cannot write a seed that AD-3 forbids.
- Evidence: `tests/uat/run/2026-11-10-04/summary.md:35`; repeat of run `2026-11-10-01`.
- Why the User must answer: two approval-tier lines name opposite first writers for one record: AD-3 and the broker
  bullet in `epics.md`. Only the User can change the spine.

Primary edit — `ARCHITECTURE-SPINE.md:158` (AD-3, the contacts bullet).

OLD (`ARCHITECTURE-SPINE.md:158`, one line):

```
  - `.factory/contacts.json` lists whom each Agent may message. Display names map to fixed ids through the active Term Set and `labs.jsonl` (derived, never stored). Only the Delivery Manager changes it, with `celestia contacts set`.
```

NEW (same line):

```
  - `.factory/contacts.json` lists whom each Agent may message. Display names map to fixed ids through the active Term Set and `labs.jsonl` (derived, never stored). The runner writes it at `start`, before the first Agent's first turn, when the file is absent or a started Role has no list: one `may_message` list per started Role from the Term Set and the Role map. It adds only the Roles that are missing and rewrites no list that exists. After that seed, only the Delivery Manager changes it, with `celestia contacts set`.
```

The seed writes a Role's list only when that Role has none. An existing DM list is never replaced. This is the
Story 8.1 third criterion (`epics.md:2058-2060`) expressed as an AD.

Same sentence elsewhere — all inside C1, no second decision.

**C1.2 — `ARCHITECTURE-SPINE.md:344`** (AD-11 single-owner table).

OLD:

```
| `contacts.json`, Lab names | Delivery Manager |
```

NEW:

```
| `contacts.json` (the runner seeds it at `start`), Lab names | Delivery Manager |
```

**C1.3 — `epics.md:154`** (broker bullet).

OLD:

```
`contacts.json` set by the DM only.
```

NEW:

```
`contacts.json` seeded by the runner at `start`, then set by the DM only.
```

**C1.4 — `designs/README.md:120`** (record catalog row).

OLD:

```
| — | `contacts.json` | snap | DM, `celestia contacts set` | Contacts change (AD-3) |
```

NEW:

```
| — | `contacts.json` | snap | runner (seed at `start`); DM, `celestia contacts set` | A court starts with contacts; contacts change (AD-3) |
```

**C1.5 — `designs/06-data-modeling/README.md:27`** (snapshot table row; the third cell changes, the links stay).

OLD:

```
| `.factory/contacts.json` | Factory | DM (`celestia contacts set`) | [jsonc](contacts.jsonc) · [schema](contacts.schema.json) · [example](contacts.example.json) |
```

NEW:

```
| `.factory/contacts.json` | Factory | runner (seed at `start`); DM (`celestia contacts set`) | [jsonc](contacts.jsonc) · [schema](contacts.schema.json) · [example](contacts.example.json) |
```

**C1.6 — `designs/01-project-structure/modules.md:277`** (`talk` writes cell).

OLD:

```
| Writes | `channel.*`, `inbox.item`, `inbox.acked`, `contacts.json` (DM) |
```

NEW:

```
| Writes | `channel.*`, `inbox.item`, `inbox.acked`, `contacts.json` (seed at `start`; DM) |
```

**C1.7 — `designs/01-project-structure/modules.md:284`** (`talk` use-case row; add one row after `SetContactsUseCase`).

OLD:

```
| `SetContactsUseCase` | `agent.contacts.set` | DM only; replaces `contacts.json` | `RecordWrittenResponse` |
```

NEW:

```
| `SetContactsUseCase` | `agent.contacts.set` | DM only; replaces `contacts.json` | `RecordWrittenResponse` |
| `SeedContactsUseCase` | `SeedContactsCommand` | Writes one `may_message` list per started Role from the Term Set and the Role map; adds only the Roles that are missing and writes nothing when none is missing | `RecordWrittenResponse` |
```

**C1.8 — `designs/01-project-structure/modules.md:53`** (`control` commands-sent row; add one row after `SyncStagingCommand`).

OLD:

```
| `SyncStagingCommand` | `delivery` | start |
```

NEW:

```
| `SyncStagingCommand` | `delivery` | start |
| `SeedContactsCommand` | `talk` | start, before `LaunchSessionCommand` |
```

### C2 — `celestia auth` answers from the CLI when no runner runs

- Tier: **technical design contract**. The clause changes a module's app column and adds one controller entry.
- Boundary: FR-44 (`epics.md:104`): "`celestia auth` answers before a runner exists". The clause stays inside it:
  one read-only answer, no new command, no new record. Story 8.5 also gates it: `epics.md:2147-2148`.
- Owner Story: **8.5**. Blocks it: **yes**. The Story's last criterion cannot pass until this row changes.
- Evidence: `tests/uat/run/2026-11-10-04/summary.md:32`.
- Why the User must answer: the module map is a technical design contract. The Story names this proposal as its
  gate.

Primary edit — `designs/01-project-structure/README.md:148` (module map, `auth` row).

OLD (`designs/01-project-structure/README.md:148`, one line):

```
| `auth` | business | runner | JSON-RPC `control.auth`, `control.login`; command `RequireLoginCommand` | API `ClaudeAuthApi`; writes `registry/login.json` |
```

NEW (same line):

```
| `auth` | business | runner, CLI | JSON-RPC `control.auth`, `control.login`; CLI entry `auth.status`, which reads `ClaudeAuthApi.status` and no `registry/login.json`; command `RequireLoginCommand` | API `ClaudeAuthApi`; writes `registry/login.json` |
```

The runner path stays for a running Factory. The CLI path answers only when the socket does not answer. Both paths
read the same `ClaudeAuthApi.status`, so they agree on the same machine. No login child runs in the CLI: the
authorize URL exists only while a supervised child runs, and that child belongs to the runner (AD-25).

Same sentence elsewhere — all inside C2, no second decision.

**C2.2 — `designs/01-project-structure/README.md:141`** (CLI process row).

OLD:

```
| CLI | `apps/cli_app.py` (`celestia`) | the User's `factory` skill; Agents in `Bash` (D20) | none: a thin client of the runner socket, one call per command; for the User it also opens the iTerm2 view (`start`, `open`, D26) |
```

NEW:

```
| CLI | `apps/cli_app.py` (`celestia`) | the User's `factory` skill; Agents in `Bash` (D20) | `auth` (`auth.status` only, when no runner answers); a thin client of the runner socket for every other command, one call per command; for the User it also opens the iTerm2 view (`start`, `open`, D26) |
```

**C2.3 — `designs/01-project-structure/modules.md:55`** (section heading).

OLD:

```
## `auth` — runner app
```

NEW:

```
## `auth` — runner app, CLI
```

**C2.4 — `designs/01-project-structure/modules.md:62`** (controller row).

OLD:

```
| Controller | `AuthController`: JSON-RPC `control.auth`, `control.login` |
```

NEW:

```
| Controller | `AuthController`: JSON-RPC `control.auth`, `control.login`; CLI entry `auth.status` |
```

**C2.5 — `designs/01-project-structure/modules.md:69`** (`auth` use-case table; add one row after `LoginCoordinator`).

OLD:

```
| `LoginCoordinator` | `control.auth`, `control.login`, `RequireLoginHandler`, every launch | Reads `claude auth status --json`; keeps at most one supervised `claude auth login` child with a PTY and the Factory config folder; parses the first `https://claude.com/cai/oauth/authorize` line; writes `registry/login.json`; feeds the pasted code to the child; verifies with `auth status` and clears the state on success; stops the child and clears the state at `login_timeout_min` or on `cancel`. No URL, code or token reaches a log or a record | `LoginPresenter` (`state`, `url?`) |
```

NEW:

```
| `LoginCoordinator` | `control.auth`, `control.login`, `RequireLoginHandler`, every launch | Reads `claude auth status --json`; keeps at most one supervised `claude auth login` child with a PTY and the Factory config folder; parses the first `https://claude.com/cai/oauth/authorize` line; writes `registry/login.json`; feeds the pasted code to the child; verifies with `auth status` and clears the state on success; stops the child and clears the state at `login_timeout_min` or on `cancel`. No URL, code or token reaches a log or a record | `LoginPresenter` (`state`, `url?`) |
| `ReadAuthStatusUseCase` | `auth.status` (CLI, no runner) | Reads `claude auth status --json` through `ClaudeAuthApi.status`; reads no `registry/login.json`; starts no child; returns no `url` | `LoginPresenter` (`state`, `url?`) |
```

**C2.6 — `designs/03-ingress-api/user-control.md:22`** (runner-not-running rule).

OLD:

```
| Runner not running | `celestia start` writes the launchd plist, bootstraps the runner, waits up to 10 s for the socket, then sends `control.start`. Every other command prints "the Factory runner is not running" and exits 1 |
```

NEW:

```
| Runner not running | `celestia start` writes the launchd plist, bootstraps the runner, waits up to 10 s for the socket, then sends `control.start`. `celestia auth` answers from `claude auth status --json` in the Factory config folder: exit 0 when signed in, `CF612` when not. Every other command prints "the Factory runner is not running" and exits 1 |
```

**C2.7 — `designs/03-ingress-api/user-control.md:16`** (User command table; add one row after `smoke-test`).

OLD:

```
| — (upgrades) | `celestia smoke-test` | none: runs the wake, guard and upgrade smoke tests (R18, R61) | AD-22 |
```

NEW:

```
| — (upgrades) | `celestia smoke-test` | none: runs the wake, guard and upgrade smoke tests (R18, R61) | AD-22 |
| — (before the first start) | `celestia auth` | none: reads `claude auth status --json` in the Factory config folder, and no `registry/login.json` (FR-44) | FR-44 |
```

`designs/README.md:148` (the runner socket control list) stays as it is: `control.auth` remains a runner socket
method for a running Factory.

### C3 — D26 names the iTerm2 settings that make two tabs

- Tier: **detail inside FR-45**. Boundary line: `epics.md:105` — "The two tmux windows open as two tabs on
  iTerm2 3.7.x, or the CLI names the setting that turns it on". C3 restores that second half. It adds no command
  and changes no output shape that FR-45 does not already ask for.
- Owner Story: **8.6**. Blocks it: **no**. The Story builds either way. Its first scenario needs both settings on;
  its second scenario already covers the fallback (`epics.md:2162-2163`).
- Evidence: `tests/uat/run/2026-11-10-04/summary.md:38`. The guest had `OpenTmuxWindowsIn = 1`. In the iTerm2
  source at tag `v3.7.3`, `0`, `1` and `2` mean native windows, native tabs in a new window, and native tabs in
  the existing window (`sources/Settings/iTermPreferences.h:22-25`); only `2` reuses the attaching window
  (`sources/tmux/TmuxWindowOpener.m:479`), so `1` opens the tabs in a new window; with the default auto-hide
  off, the gateway window stays beside it, so the screen shows more than one window, as D7 reported. `2` alone is
  still not two tabs: the gateway session keeps its tab unless
  `AutoHideTmuxClientSession` is on (`sources/PTYSession/PTYSession.m:9914`), and that default is off
  (`sources/Settings/iTermPreferences.m:722-724`). **The pair `2` plus auto-hide on gives exactly two tabs; either
  alone does not.**
- Why no decision: the requirement already carries the fallback, and the correction keeps the existing promise
  under the condition FR-45 states.

Primary edit — `designs/README.md:237` (D26, the view sentence).

OLD (sentence inside the D26 cell; the rest of the cell is unchanged):

```
The session holds two windows, which iTerm2 shows as two tabs: `Factory`, one pane per shared Agent, and `Labs`, one pane per Lab Agent.
```

NEW:

```
The session holds two windows, which iTerm2 shows as two tabs when `OpenTmuxWindowsIn` is `2` ("Open tmux windows as tabs in the attaching window"; on 3.6.10, "When attaching, restore windows as: Tabs in the attaching window") and `AutoHideTmuxClientSession` is on ("Automatically bury the tmux client session after connecting"): `Factory`, one pane per shared Agent, and `Labs`, one pane per Lab Agent. With that pair not set, the view may show more than one window or an extra tab; the CLI then prints both settings and the attach command, still opens the view, and exits 0.
```

Same sentence elsewhere — all inside C3, no second decision.

**C3.2 — `designs/04-egress-api/macos-host.md:29`** (iTerm2 setting row).

OLD:

```
| iTerm2 setting | "When attaching, restore windows as: Tabs in the attaching window" (iTerm2 → Settings → General → tmux; name to confirm on 3.6.10, R24); the installer prints this advice once |
```

NEW:

```
| iTerm2 setting | `OpenTmuxWindowsIn = 2` — "Open tmux windows as tabs in the attaching window" (3.7.x), or "When attaching, restore windows as: Tabs in the attaching window" (3.6.10); plus `AutoHideTmuxClientSession` on — "Automatically bury the tmux client session after connecting". Both under Settings > General > tmux. Values `0` and `1` do not reuse the attaching window; the installer prints this advice once |
```

**C3.3 — `designs/04-egress-api/macos-host.md:30`** (Result row).

OLD:

```
| Result | one iTerm2 window, one tab per tmux window (one per Agent, named by display name) |
```

NEW:

```
| Result | one iTerm2 window with two tabs, `Factory` and `Labs`, one pane per Agent named by display name; with that pair not set, the view may show more than one window or an extra tab, and the CLI prints both settings and the attach command |
```

**C3.4 — `designs/03-ingress-api/user-control.md:25`** (the shape sentence inside the Watching row; the rest of the row is unchanged).

OLD:

```
The session holds two windows, shown as two tabs — `Factory` with one pane per shared Agent, `Labs` with one pane per Lab Agent and a placeholder pane while no Lab runs.
```

NEW:

```
The session holds two windows, shown as two tabs when `OpenTmuxWindowsIn` is `2` and `AutoHideTmuxClientSession` is on — `Factory` with one pane per shared Agent, `Labs` with one pane per Lab Agent and a placeholder pane while no Lab runs. With that pair not set, the view may show more than one window or an extra tab, and the CLI prints both settings and the attach command and still exits 0.
```

Story 8.6's first Given (`epics.md:2158`) says "with the tmux integration", not "with the settings on". The UAT
sets both on the guest and records it; C3 does not edit `epics.md`.

## 5. Implementation handoff

Scope: **minor**. The leader applies the edits after the User answers. No builder starts before that.

Order:

1. User answers C1 and C2. C3 needs no answer.
2. Edit the eight files, in this order: spine, `epics.md`, `designs/README.md`, `06-data-modeling`, `01-project-structure/README.md`, `modules.md`, `user-control.md`, `macos-host.md`.
3. Run the design checks from the `designs/` folder, per `designs/tools/README.md`.
4. Run the four gates from `AGENTS.md` section 9.
5. One commit. Message: `docs(epic-8): record the three contract corrections the live run found`.
6. Start Story 8.1.

Success criteria:

- C1: AD-3, the AD-11 table, `epics.md:154` and the four design rows name the same writer rule.
- C2: the module map, the `auth` module page and the User command table name the same two paths.
- C3: D26, `macos-host.md` and `user-control.md` name the same two settings and values, and the same fallback.
- No other line changes.

## 6. Evidence conflicts

| # | Conflict | State |
| --- | --- | --- |
| E1 | The brief cites `epics.md:143` for "contacts.json set by the DM only". Line 143 is the cadence bullet; the sentence is at `epics.md:154`. | Settled: C1 quotes line 154. |
| E2 | The earlier proposal says the iTerm2 setting "has not been found" (`sprint-change-proposal-2026-11-10-iterm-two-tabs.md:108-111`). `designs/04-egress-api/macos-host.md:29` already named it, and iTerm2 3.7.3 source gives the three mode values. **Two settings are needed**: mode `2` moves the tabs into the attaching window, and `AutoHideTmuxClientSession` (default off) buries the gateway tab; mode `1` (what the guest had) opens the tabs in a new window, and with the default auto-hide off the gateway stays beside it, so the screen shows more than one window, as D7 reported. | Settled in the document. **Not settled on the VM**: no run has shown both settings produce two tabs on iTerm2 3.7.3. Story 8.6's UAT must show it. |
| E3 | Story 8.5's second Given asks `CF612` **with the authorize URL** and `celestia login --code <code>` when no runner runs (`epics.md:2141-2142`). `claude auth status --json` prints no URL (`claude_auth_api.py:62-87`); a URL exists only while a supervised `claude auth login` child runs (`:89-110`), and that child plus `registry/login.json` belong to the runner (AD-25, AD-5). `celestia login` is also a runner method, so with no runner it cannot take a code. | **Settled 2026-11-10: option A** — Story 8.5's second Given now returns `CF612` naming `celestia start`, and the `CF612` row in `error-codes.md` carries the no-runner message. C2 satisfies the third Given and the first except for one word: the first says `exits 0`, the second says `CF612` (a refusal); C2 reads `exits 0` as the signed-in case and `CF612` as the not-signed-in case. The second Given cannot pass as written. Option A (recommended): change the second Given to `CF612` naming `celestia start`, which starts the runner and shows the URL; no URL and no `--code` before a runner. Option B: `celestia auth` and `celestia login` boot the runner on demand, so the runner holds the child and the URL works; a read-only check then starts a process. The `CF612` message (`error-codes.md:57`) also says "open the printed sign-in URL", which assumes the URL; Option A changes that message for the no-runner path. The User must choose before 8.5 code. This is a Story edit, not one of the three contract clauses. |
| E4 | `summary.md:40` calls D1 a case defect fixed in the case file, while D1's own row (`:32`) states a product gap and Epic 8 builds it as FR-44. | Settled by reading both: the case defect is the Act 3 order; the product gap remains. No document change. |
| E5 | D26 promises two tabs without a condition; FR-45 allows the fallback. | Settled: FR-45 is the requirement, D26 is the defect. C3 corrects D26's promise and names both settings. |

Out of scope, recorded for the leader:

- `designs/04-egress-api/macos-host.md:25` still shows the AppleScript command without `sh -lc`, while D26 and
  `user-control.md:25` require the login shell. C3 touches lines 29-30 of that file and leaves line 25 alone.
- `designs/01-project-structure/modules.md:237` says `RecordSentMessageUseCase` maps display names through
  `contacts.json`, while AD-3 (`ARCHITECTURE-SPINE.md:158`) says the map is derived and never stored. C1 changes
  the writer, not the map. The sentence is a pre-existing conflict; the leader may route it as its own clause.
