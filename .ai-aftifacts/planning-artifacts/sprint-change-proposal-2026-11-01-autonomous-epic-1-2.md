# Sprint Change Proposal — unattended Epic 1 close-out and Epic 2 build

- Date: 2026-11-01
- Status: Approved by TanNT's standing instruction of 2026-11-01 ("autonomous mode … correct course, then
  build with `bmad-build-auto` and commit to `main`, stop after Epic 2"). Accepted as a batch on the
  User's behalf because the User is asleep; every edit is listed below so it can be reverted.
- Trigger: the first real end-to-end run on `bmad-labs/celestia-factory-test`, plus four proposals that
  waited for the User.
- Mode: Batch
- Scope: Minor (design text and one installer step; no epic is added, removed or resequenced)

## 1. Issue Summary

The first full run started five Agents on a real repo, published records to `factory/state` and reached
LiteLLM. It also showed six open threads. Four are design proposals that waited for the User; they are
accepted here so the design package matches the code that is already merged.

| # | Issue | Evidence |
| --- | --- | --- |
| 1 | The design package lacks contract detail that Stories 1.10, 1.11, 1.12 and the Claude-provider change already build: hook answer wait, launch crash window, health key, spool interface, `windows()` shape, provider inheritance. | Four proposals in `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-*.md` and `…-2026-11-01-claude-provider.md` |
| 2 | `celestia` cannot be typed before the first start. The shim is written by `StartFactoryUseCase._launch_shared_agents`, so every documented command needs a command that does not exist yet. | `~/.celestia/<slug>/bin/celestia` appeared only after `start`; the run used `uv run …/cli_app.py start` |
| 3 | Nothing in production writes `inbox.item` until Epic 2, so a wake has no work to announce and UAT cases 1.12-05/06 stay BLOCKED. | PO pane: "still holding off … until a `[factory-wake]` signal arrives" |
| 4 | Twelve UAT cases were never run; twelve more were BLOCKED before the GitHub App and test repo existed. | `tests/uat/test-plan.md` |
| 5 | `~/.celestia/tools/claude/2.1.308/claude` is a symlink to the Homebrew binary, not the Factory-owned copy. | `ls -l` on the tools folder |
| 6 | Stories 1.9–1.12 sit in `review` with their gates green and their reviews closed. | `sprint-status.yaml` |

## 2. Impact Analysis

- **Epic 1:** no AC text changes. Story 1.12 AC2 is corrected to the built wake ladder (three rungs, one
  per call). Stories 1.9–1.12 move to `done`.
- **Epic 2:** the Story decisions below add five contract details; issue 3 closes inside Epic 2: Stories 2.8 and 2.10 write `inbox.item` and wake
  the receiver, which makes UAT 1.12-05/06 runnable at the end of Epic 2.
- **Design:** `configuration.md`, `hooks.md`, `shared-domain.md`, `modules.md`, `tmux.md`,
  `claude-cli.md`, `wake.md`, `hook.session-start.md`, `hook.alert` (source `_api.json` plus rendered
  files), `02-factory-records/_catalog.json` plus rendered files. The spine changes one AD-23 cell.
- **PRD:** no change. **Intent:** no change.
- **Installer:** one new step, `bin/celestia` for the User, with tests. This is the only code the proposal
  adds outside the stories.
- **Issue 5** stays open: the pinned, Factory-owned install is Story 1.18, which builds it. **Issue 4**
  is closed by running the cases during the Epic 2 build.

## 3. Recommended Approach

Direct Adjustment. Effort: small for the design text, small for the installer step. Risk: low, because
every design edit describes code that is already merged and tested.

Option 2 (rollback) is not viable: the code is live and proven. Option 3 (MVP review) is not needed:
nothing here removes a requirement.

## 4. Detailed Change Proposals

All four earlier proposals are accepted as written, with the corrections below. Sections apply in this
order: guard contract §4.1–§4.9, session recovery §4.1–§4.6, wake contract §4.1–§4.5 and §6, Claude
provider §4.1–§4.4.

### 4.1 One correction to session recovery §4.7

The proposal adds a timer entry on the use case "until `SessionsController` gets its first JSON-RPC
entry". Story 1.12 built that controller and its `hook.session-start` entry. The section is therefore
already satisfied and is not applied.

### 4.2 One correction to the wake proposal §4.5

The `hook.session-start` description is changed, and the doorbell `watchPaths` answer is recorded in
`hooks.md` as built.

### 4.3 `wake.md` and `epics.md` — Story 1.12 AC2

`epics.md` AC2 now reads: at most one rung per call, in order socket → bell → `send-keys`; a rung that
cannot be sent falls through in the same call; the tick sends the next rung only after
`WAKE_PROOF_WINDOW` 10 s without `busy` or an ack; resume moves to Story 1.14.

### 4.4 `hook.alert` — the request and the result

`_api.json` is the source; `rpc/hook.alert.{md,schema.json,examples.json}` and `openrpc.json` are
re-rendered. The request gains `agent_id` and `request_id` and requires both; the result `data` becomes
`{recorded, kind: "guard.alert", ids}`. Reason: the hook mints a `request_id` per deny so a spool replay
is one record (`CF104`), and `agent_id` is carried but never trusted (the runner uses the bound caller).

### 4.5 `bin/celestia` before the first start (new)

The installer writes `~/.celestia/<owner>-<name>/bin/celestia`, mode `0755`, running
`<repo>/.factory-runtime/celestia/apps/cli_app.py` with the absolute `uv`. Two cases:

- the slug comes from the `origin` remote of the repo it installs into;
- no `origin`, or a remote that is not `<owner>/<name>`: it writes nothing and prints the one line that
  runs the CLI from the repo, so the User is never blocked.

`control.start` keeps rewriting the shim, which repairs a moved repo.

### 4.6 `registry/stop.json` — where a stop in progress lives (added by Story 1.14)

`control.stop` answers at once and the `tick` advances each session through notice → SIGTERM → SIGKILL.
The progress needs a home, and no design file names one: `control.json` is a switch file with
`additionalProperties: false`, and `.factory/` is the committed record class. The runner keeps it in
`registry/stop.json`, beside `sessions.json` and `health.json`, and deletes it when a new start runs.
`control.status` reads it: `stopping` while the file holds a live stop, `stopped` once every step is done.

### 4.7 Story 1.15 AC2 — which readings the 5-minute rule covers

`epics.md` said "readings older than 5 minutes are ignored for guards". A stale *rate-limit* reading must
not stop claims, but a stale *cost* reading is money already spent: dropping it from the day's spend
makes the budget guard under-count. The AC now reads "ignored for the plan-limit guards, while the day's
spend sums every reading of the day", which is what `SumMetersUseCase` does.

### 4.8 Story 1.17 AC2 — a health problem, not a guard alert

`epics.md` said "the runner records a guard alert and redeploys from `main`". A `guard.alert` is an Agent's
tool call: `P_ALERT` requires `agent_id` and `session_id` and closes its `rule` set. A tampered or stale
runner-side deploy has no Agent, so the surface is the runner's health problem list, which
`celestia status` prints and Story 1.16 already reads. The AC now says health problem `runtime`.

### 4.9 The inbox socket needs its `auth` line (found by the Story 1.18 smoke test)

`wake.md` and `MessagingApi` said the auth line was optional (R64). On 2.1.308 it is not: a line written to
`$CLAUDE_CODE_MESSAGING_SOCKET` without it is dropped in silence, so wake rung 1 did nothing and the bell
carried every wake. The `SessionStart` report now saves `$CLAUDE_CODE_MESSAGING_TOKEN` beside the socket,
`hook.session-start` carries `messaging_token`, the registry entry stores it, and the socket rung sends the
`auth` line first. `05-claude-code-integration/wake.md`, `hooks.md`, `configuration.md`,
`01-project-structure/shared-domain.md` and `03-ingress-api/_api.json` record it.

### 4.10 Story 2.7 AC1 — a pause is not a shutdown

`epics.md` listed pause among the reasons that make an Agent run its final save. A pause ends no
process: `user-control.md` says running work finishes its current step and waits, and Story 1.14 sends a
notice that says exactly that. Asking for a full save at every pause would spend tokens on a step that
loses nothing, so the AC now reads "a pause asks only that the current step finish". FR-36 still holds:
every reason that ends a session asks for the save.

### 4.11 Epic 2 contract details added while building

Six design files changed as the Stories met their acceptance criteria, each described where it lives and
summarised here so the register is complete:

| Change | Why |
| --- | --- |
| `agent.memory.list` added to `_api.json` and `modules.md` | "the skill loads its active Memory" needs a computed active set, not a retire-reasoning read |
| The `agent.records.*` `record` field is open, not an `enum` | a closed enum answered `CF101` before the lookup and made the AC's `CF102` unreachable |
| `agent.channel.add-member` refuses with `CF201` | the AC names `CF201`; `CF205` stays the post-refusal code |
| The `channel.created` Lab example holds only that Lab's Agents | the example contradicted D24 and the AC |
| `control.status` `agents[]` carries `state` | the summary counted states the data did not answer |
| `modules.md` puts the decision copy before `decision.recorded` | the answer carries its `copy_url`, and the retry finds the copy by key |

## 5. Implementation Handoff

- **Scope:** Minor. Applied now by the Developer agent.
- **Success:** the design checks run clean, the four commands pass, and `celestia start` works in a fresh
  product repo with no `uv run` in front.
