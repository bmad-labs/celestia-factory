# Report — correct-course, Epic 8 contract corrections

Date: 2026-11-10
Role: correct-course subagent, spawned by the Epic 8 build leader.
Source tree: `c178d0e`, working tree clean for tracked files.
Status: **draft only. Nothing applied. Nothing committed.** The User has answered nothing.

Files written:

- `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-10-epic-8-contracts.md`
- `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-10-epic-8-contracts.html`

## Environment

| Item | Value |
| --- | --- |
| Host | macOS, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory` |
| Test VM | `factory-lab`, off. Not started: this task is a document proposal, not a UAT run. |
| Claude budget | Untouched. No `claude` session and no `start` ran. |
| Shared resources | The two proposal files and this report only. No planning document, design file, test or source file changed. |

## Skill and mode

Skill `bmad-correct-course` loaded and followed.

- Mode: **batch**. The brief asks for one draft, not an interactive edit loop. Step 3 collected all clauses and
  presented them together. Step 5 (approval) is not reachable by a subagent; the leader owns it.
- Checklist sections 1 to 4 are done. Section 5 is done as the two files. Section 6 is partly done: 6.1 and 6.2
  (review) done; 6.3 (User approval) open; 6.4 (sprint status) not applicable, because no Epic or Story is added,
  removed or renumbered.
- HALT condition at 6.3 applies: no approval exists, so nothing is applied.

## Sources read

- `epics.md`: Epic 8 (`:2034-2169`), FR-40 to FR-45 (`:100-105`), NFR-7 (`:115`).
- `tests/uat/run/2026-11-10-04/summary.md`, defects D1, D4 and D7.
- `designs/README.md` (naming canon, D26 at `:237`), `designs/01-project-structure/README.md` (module map),
  `designs/01-project-structure/modules.md`, `designs/03-ingress-api/user-control.md`,
  `designs/04-egress-api/macos-host.md`, `designs/06-data-modeling/README.md`.
- `ARCHITECTURE-SPINE.md`: AD-3 (`:152-160`), the AD-11 owner table (`:344`), AD-25 (`:594`).
- `runtime/celestia/shared/api/impl/claude_auth_api.py:62-110`.
- iTerm2 source at tag `v3.7.3` and the installed iTerm2 3.6.10 resources, for the view settings.

## The three clauses

| Clause | Conflict | Primary `file:line` | Tier | Owner Story | Blocks it | User answer |
| --- | --- | --- | --- | --- | --- | --- |
| C1 | A fresh court has no `contacts.json`, but only the DM may write it | `ARCHITECTURE-SPINE.md:158` | architecture | 8.1 | **yes** | required |
| C2 | `auth` runs only on the runner, so `celestia auth` cannot answer before the first `start` | `designs/01-project-structure/README.md:148` | technical design contract | 8.5 | **yes** | required |
| C3 | D26 promises two tabs with no condition and no named setting | `designs/README.md:237` | detail inside FR-45 (`epics.md:105`) | 8.6 | no | none |

C1 and C2 change an approval-tier line. C3 stays inside the line FR-45 already states: "The two tmux windows open
as two tabs on iTerm2 3.7.x, **or the CLI names the setting that turns it on**" (`epics.md:105`).

### C1 — the runner seeds the file, the DM keeps the decision

`epics.md:154` says "`contacts.json` set by the DM only", and AD-3 (`ARCHITECTURE-SPINE.md:158`) says only the
Delivery Manager changes it. Story 8.1 asks the runner to write the file before the first turn. Two approval-tier
documents name opposite first writers for one record, so the User must choose.

Clause: the runner writes the file at `start` when it is absent or a started Role has no list; it adds only the
missing Roles and rewrites no existing list. After that seed, only the DM changes it with `celestia contacts set`.
One primary edit plus seven mirrors keep one writer rule: spine AD-3, spine AD-11 (`:344`), `epics.md:154`,
`designs/README.md:120`, `designs/06-data-modeling/README.md:27`, `modules.md:277`, `modules.md:284` and
`modules.md:53` (the last two add the seed use case and command).

### C2 — the CLI answers when no runner exists

The module map runs `auth` on the runner only (`designs/01-project-structure/README.md:148`), so a first-time User
reads `CF601` before the first `start` (D1). FR-44 (`epics.md:104`) asks for the answer before a runner exists.

Clause: the `auth` module also runs in the CLI, with one read-only entry `auth.status` that calls
`ReadAuthStatusUseCase`, which calls `ClaudeAuthApi.status` and reads no `registry/login.json`. The CLI tries the
socket first; when no runner answers, it reads `claude auth status --json` in the Factory config folder. The runner
path `control.auth` is unchanged. No login child runs in the CLI: the authorize URL exists only while a supervised
child runs, and that child belongs to the runner (AD-25). One primary edit plus six mirrors: CLI process row,
`auth` heading, controller row, use case row, the runner-not-running rule and the User command table.

### C3 — two settings make two tabs

D26 says iTerm2 "shows as two tabs" with no condition (D7: two windows on the guest). The guest had
`OpenTmuxWindowsIn = 1`.

The iTerm2 3.7.3 source settles the values and finds a second setting that the first draft missed:

| Finding | Source |
| --- | --- |
| `0` native windows, `1` native tabs in a new window, `2` native tabs in the existing window | `sources/Settings/iTermPreferences.h:22-25` |
| Only `2` reuses the attaching window | `sources/tmux/TmuxWindowOpener.m:479` |
| Defaults: `OpenTmuxWindowsIn = 0`, `AutoHideTmuxClientSession = NO` | `sources/Settings/iTermPreferences.m:722-724` |
| With auto-hide on, the gateway session is buried after the first tmux window opens | `sources/PTYSession/PTYSession.m:9914` |
| 3.7.x labels: "Open tmux windows as tabs in the attaching window"; "Automatically bury the tmux client session after connecting" | `sources/Settings/PreferencePanel.xib` at tag `v3.7.3` |
| 3.6.10 labels: "When attaching, restore windows as:" with "Native windows", "Native tabs in a new window", "Tabs in the attaching window" | installed iTerm2 3.6.10 `PreferencePanel.nib` |

So mode `2` alone is not two tabs: the gateway session keeps its tab because auto-hide defaults to off. The clause
names both settings and the fallback: without that pair, the CLI prints both and the attach command, still opens the
view, and exits 0. One primary edit plus three mirrors: `macos-host.md:29`, `macos-host.md:30`,
`user-control.md:25`.

## Evidence conflicts

| # | Conflict | State |
| --- | --- | --- |
| E1 | The brief cites `epics.md:143` for "contacts.json set by the DM only". `:143` is the cadence bullet; the sentence is at `:154`. | **Settled.** C1 quotes `:154`. |
| E2 | The earlier proposal says the iTerm2 setting "has not been found" (`sprint-change-proposal-2026-11-10-iterm-two-tabs.md:108-111`). | **Settled in the document, not on the VM.** The key, values and the second setting come from iTerm2 source. No run has shown both settings produce two tabs on 3.7.3. Story 8.6's UAT must show it. |
| E3 | Story 8.5's second Given asks for `CF612` **with the authorize URL** and `celestia login --code <code>` when no runner runs (`epics.md:2141-2142`). `claude auth status --json` prints no URL (`claude_auth_api.py:62-87`); a URL exists only while a supervised login child runs (`:89-110`), and that child plus `registry/login.json` belong to the runner (AD-25, AD-5). `celestia login` is also a runner method, so with no runner it cannot take a code. The first Given says `exits 0`; the second says `CF612`, a refusal. | **Open. Not settled.** C2 reads `exits 0` as the signed-in case and `CF612` as the not-signed-in case; the second Given cannot pass as written. Option A (recommended): change the Given to `CF612` naming `celestia start`, which starts the runner and shows the URL; no URL and no `--code` before a runner. Option B: `celestia auth` and `celestia login` boot the runner on demand, so the runner holds the child and the URL works; a read-only check then starts a process. The `CF612` message (`error-codes.md:57`) also assumes a printed URL; Option A changes it for the no-runner path. This is a Story edit, not one of the three contract clauses. |
| E4 | `summary.md:40` calls D1 a case defect fixed in the case file; D1's own row (`:32`) states a product gap, and Epic 8 builds it as FR-44. | **Settled.** The case defect is the Act 3 order; the product gap remains. |
| E5 | D26 promises two tabs with no condition; FR-45 allows the fallback. | **Settled.** FR-45 is the requirement; D26 is the defect. |

Out of scope, recorded for the leader:

- `designs/04-egress-api/macos-host.md:25` shows the AppleScript command without `sh -lc`, while D26 and
  `user-control.md:25` require the login shell. C3 touches lines 29-30 only.
- `designs/01-project-structure/modules.md:237` says `RecordSentMessageUseCase` maps display names through
  `contacts.json`, while AD-3 says the map is derived and never stored. C1 changes the writer, not the map.

## Verification performed

| Check | Result |
| --- | --- |
| Every OLD quote in the proposal against its cited source line (script, 19 edits) | **19 of 19 match** |
| HTML well formed (`html.parser`, unclosed stack) | `unclosed: []`, no end-tag errors |
| Unreplaced template placeholders | 0 |
| Appendix clause rows | 19, equal to the header count |
| Review rows | 3 (C1, C2, C3); C3 says no decision |
| `your decision` badges | 5 real (C1, C2, 3 decisions) plus 1 in the legend |
| Sales-word scan (`smooth`, `powerful`, `simply`, `just`, `the value is`) | none |
| Diagram pairs | C1 6/6 steps, C2 6/6, C3 8/8, flow 10/10 |
| HTML opened in a browser and localStorage exercised | **not done.** Structure checked by parser only. |

What remains unverified:

- No VM run. No iTerm2 window was opened. The two-setting claim is read from source, not observed.
- E3 is open. Story 8.5 cannot pass its second Given until the User chooses.
- The design checks (`designs/tools/`) and the four gates were not run: no document was edited, so there is
  nothing to check yet.

## Handoff

The leader's next action is one message to the User: ask for C1, C2, and the E3 choice. C3 needs no answer.

After the answer: apply the 8 files in the order in the proposal, run the design checks, run the four gates, and
commit once with `docs(epic-8): record the three contract corrections the live run found`. Story 8.1 may start
after C1 is applied; Story 8.5 after C2 and the E3 choice; Story 8.6 may start without an answer, and its UAT
sets both iTerm2 settings on the guest and records the values.
