# Sprint Change Proposal — wake contract

- Date: 2026-10-31
- Status: Proposed by the Story 1.12 build, 2026-10-31; accepted 2026-11-01 (batch, autonomous run)
- Trigger: Story 1.12 build (`.ai-aftifacts/implementation-artifacts/spec-1-12-wake-an-agent-when-work-waits.md`)
- Mode: Batch
- Scope: Minor

## 1. Issue Summary

Story 1.12 needs contract detail that the design package does not hold, or holds in a form that cannot
work as written:

1. **Step 4 (resume) cannot run from this Story.** `wake.md` lists a fourth step: stop the session and
   resume it with the doorbell as its first prompt. A live `idle` session cannot be stopped here:
   `LaunchSessionHandler._check_free` refuses a session lock the running `claude` still holds, and
   stopping it needs `StopSessionCommand`, which Story 1.14 owns. The ladder therefore ends after
   step 3. The `[ASSUMPTION]` that a wake reaches step 4 only after a session stays idle with waiting
   work for 10 minutes also belongs to Story 1.14, which owns both the stop and the resume.
2. **The wake waits nowhere.** `wake.md` reads as if one call walks the ladder and waits for each step's
   proof. Waiting blocks the runner's one worker thread, and the ack that proves a step is written by
   `agent.inbox`, which runs on that same thread. So one call sends at most one rung and returns; the
   `tick` proves it or escalates after `WAKE_PROOF_WINDOW`. A rung that could not be sent at all still
   falls through in the same call.
3. **`RegisterSessionStartUseCase` has no return type of its own.** `modules.md` names guarding's
   `HookDecisionResponse`, but D18 lets a use case depend on domain entities, repositories and API
   interfaces only, not on another module's model. The use case returns `SessionStartPresenter`
   (`{decision: "allow"}`); `hook.session-start` carries that as its `data`.
4. **The marker check and the pid check are one check at the runner.** `hooks.md` says the hook sends
   its own pid and the runner finds the registered `claude` ancestor. So the socket already binds the
   caller from the process tree; the report's `session_id` must equal the bound session id. The `pid`
   field stays in the schema and is validated as a process id, but it is never compared with the
   registry entry, because the hook's pid is a child of that entry's pid. One consequence: a session id
   the registry does not hold can no longer be reported, so such a session ends with `CF207` once a
   runner answers. Story 1.10 allowed it for the launch race; that race is closed because the launch
   handler and the report run on the runner's one worker thread, which saves the registry entry before
   the report is dispatched. A `/clear` report is the one exception: it names a new session id from the
   same `claude` process, so it rebinds the entry the socket bound.
5. **The `FileChanged` input field is an assumption, so the hook ignores it.** `hooks.md` marks
   `file_path` `[ASSUMPTION]` (DQ-3). The hook reads the last line of the bell of the session the
   `common` `session_id` names, which needs no assumption.
6. **One fixed number is not in the timings table.** 1 s for the messaging socket connect. The proof
   window already has its 10 s row; no poll interval is needed, because nothing polls.
7. **The client mode of `list-clients` is read but is not a gate input.** `tmux.md` names the format
   `'#{client_activity} #{client_control_mode}'`. The User's iTerm2 view attaches with `-CC`, so its
   client is in control mode; filtering by mode would ignore the very typing the gate protects. The
   latest activity of every client is the User's.
8. **No record marks a wake.** The canon record catalog has no `wake.*` kind, and the MVP has no wake
   ledger (AD-12). A wake that reaches no proven rung is a warning in the runner log only.

## 2. Impact Analysis

- **Epic 1:** Story 1.12 AC2 changes (see §6); Story 1.14 gains the resume step, the pause notices and
  the 10-minute `[ASSUMPTION]`.
- **Design:** `05-claude-code-integration/wake.md` (the ladder ends after step 3, one rung per call),
  `05-claude-code-integration/hooks.md` (the event table: `FileChanged` reads the session's bell, not
  the input's `file_path`, and a `SessionStart` report now carries its own pid for validation),
  `01-project-structure/modules.md` (the presenter of `RegisterSessionStartUseCase`),
  `01-project-structure/configuration.md` (the messaging socket row; the proof window's meaning),
  `04-egress-api/tmux.md` (the `list-clients` row's gate meaning),
  `03-ingress-api/rpc/hook.session-start.md` (its summary says "checks the marker and pid"; the pid is
  validated, not compared, and a `clear` report rebinds the session id),
  `02-factory-records/_catalog.json` (the `inbox.acked` example request id lacks the `<count>` the
  record now needs).
- **PRD and spine:** no change. AD-12 is built as written, minus the step that needs Story 1.14.
- **Intent:** no change. Every item adds detail the design leaves open, or defers one step to the
  Story that owns the command it needs.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low.

## 4. Detailed Change Proposals

### 4.1 `designs/05-claude-code-integration/wake.md` — the ladder of this Story

Add below the steps table:

```
Story 1.12 builds steps 1 to 3. Step 4 (resume) arrives with Story 1.14, because a live `idle` session
holds its own lock: `LaunchSessionHandler._check_free` refuses the session id and stopping it needs
`StopSessionCommand`. The 10-minute `[ASSUMPTION]` above also belongs to Story 1.14, which owns the stop
and the resume.

A wake never waits. One `WakeAgentCommand` sends at most one rung and returns: the runner's one worker
thread must stay free so `celestia inbox` can run and its ack can prove the rung. The `tick` proves the
landed rung (`busy`, or one of the items it rang for acked) and escalates to the next rung only after
`WAKE_PROOF_WINDOW` 10 s. A rung that could not be sent at all (`socket raises`, bell not writable)
falls through to the next rung in the same call. The wake id stays the same across the rungs of one
wake; after the last rung stays unproven the runner forgets the wake and the next tick starts again.
```

### 4.2 `designs/01-project-structure/modules.md` — the register use case's answer

OLD:

```
| `RegisterSessionStartUseCase` | `hook.session-start` | ... | `HookDecisionResponse` (allow, or `CF207`) |
```

NEW: the same row with `SessionStartPresenter` (`{decision: "allow"}`, or `CF207`), because a use case
depends on domain entities, repositories and API interfaces only (D18), not on guarding's model.

### 4.3 `designs/01-project-structure/configuration.md` — the messaging socket row

Add after the wake proof window row:

```
| Messaging socket connect | 1 s (`MESSAGING_SOCKET_TIMEOUT`) | AD-12: the inbox socket is local; a slower connect means the session is gone |
```

The wake proof window row reads as the time after which the next `tick` escalates the ladder; nothing
polls inside it.

### 4.4 `designs/04-egress-api/tmux.md` — what the client mode means

Add below the table:

```
`client_control_mode` is read but is not a gate input: the User's iTerm2 view attaches with `-CC` and so
is a control client. The gate uses the latest `client_activity` across every client.
```

### 4.5 `designs/03-ingress-api/rpc/hook.session-start.md` — the pid and the clear report

OLD (summary row):

```
| Description | A session started, resumed or compacted. The runner checks the marker and pid, and saves the messaging socket. |
```

NEW:

```
| Description | A session started, resumed, cleared or compacted. The runner binds the `claude` pid from the socket's process tree and checks the marker; the `pid` field is validated, not compared with the registry entry. It saves the messaging socket, and a `clear` report rebinds its Agent's session id. |
```

## 5. Implementation Handoff

- **Scope:** Minor. The User accepts or rejects each section; the lead applies the accepted edits.
- **Success:** the design checks run clean; the Story 1.12 tests stay green.

## 6. `epics.md` Story 1.12 AC2 — waiting for the User's approval

`epics.md` is a planning artifact, so this Story does not edit it. The built ladder differs from AC2 as
written:

OLD:

```
**Given** an `idle` session has an unacked item
**When** `WakeAgentCommand` runs
**Then** it sends the exact doorbell line `[factory-wake id=<id>] New work is waiting. Run `celestia inbox`. Do not reply to this message.` by: (1) the session's messaging socket saved by the `SessionStart` report, (2) the file doorbell `registry/doorbell/<fixed-id>.bell` with the `FileChanged` `asyncRewake` hook (watch path set by `SessionStart` and `CwdChanged`), (3) `send-keys`, (4) resume with the doorbell as first prompt; it stops at the first step that shows `busy` or an ack within 10 s
```

NEW:

```
**Given** an `idle` session has an unacked item
**When** `WakeAgentCommand` runs
**Then** it sends the exact doorbell line `[factory-wake id=<id>] New work is waiting. Run `celestia inbox`. Do not reply to this message.` by at most one rung per call, in order: (1) the session's messaging socket saved by the `SessionStart` report, (2) the file doorbell `registry/doorbell/<fixed-id>.bell` with the `FileChanged` `asyncRewake` hook (watch path set by `SessionStart` and `CwdChanged`), (3) `send-keys`; a rung that cannot be sent at all falls through in the same call, and the tick sends the next rung only after `WAKE_PROOF_WINDOW` 10 s without `busy` or an ack (resume moves to Story 1.14)
```

Why: a call that waits for its own proof blocks the runner's one worker thread, so the ack that proves
a rung could never be written. Four steps become three rungs, and step 4 needs `StopSessionCommand`,
which Story 1.14 owns.

Status: **awaiting the User's approval**. Until the User accepts it, `epics.md` keeps the old text and
this Story's ACs follow the spec file, which carries the same decision.

