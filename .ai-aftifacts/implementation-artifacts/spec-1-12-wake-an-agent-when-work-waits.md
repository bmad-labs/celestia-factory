---
title: 'Story 1.12: Wake an Agent when work waits'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: '7f8e7e065f9234ca49d8529a98a7c9e1b9064043'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/wake.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/05-claude-code-integration/hooks.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/tmux.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.inbox.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Nothing can hand work to an Agent. There is no inbox writer or reader, no `celestia inbox`, and no wake: an Agent that finishes its turn sits `idle` while its work waits unseen, so the User must nudge it by hand.

**Approach:** A `talk` module owns the inbox: `inbox.item` records in `<agent-dir>/inbox.jsonl`, and `celestia inbox` returns the caller's unacked items and acks them. A `sessions` wake handler sends the exact doorbell line through the session's messaging socket, then the file doorbell, then a gated `send-keys`, stopping at the first proof that the Agent went `busy` or acked. Hooks register the socket, answer the bell `watchPaths`, and ring; the `clocks` tick re-rings a wake that got lost.

## Boundaries & Constraints

**Always:** D18 layers. `shared/domain/rules/` decides from plain inputs (`inbox.py`, `wake_policy.py`, `prompt_draft.py`); use cases read the stores and send commands. Every hook answer follows `hook-io.schema.json`. A failing hook never blocks a tool call; a failing wake never stops the tick. The bell and the socket carry the doorbell line only — never the work.

**Decisions (2026-10-31):**
- **Step 4 (resume) is out of this story.** A live `idle` session cannot be resumed: `LaunchSessionHandler._check_free` refuses a session lock the running `claude` still holds, and stopping it needs `StopSessionCommand` (Story 1.14). The ladder ends after step 3; when the quiet guard blocks `send-keys`, nothing is typed and nothing is resumed, and the tick rings again. Recorded in the proposal and `deferred-work.md`.
- A wake never waits: one call sends at most one rung and returns, and the `tick` drives the ladder. A rung that could not be sent at all (the socket refuses, the bell is not writable) falls through to the next rung in the same call. A rung that landed is proven by the Agent going `busy` or by the item acked; the handler keeps per-Agent state (wake id, rung, the item ids it rang for, and when) and the next call escalates only after `WAKE_PROOF_WINDOW` 10 s without proof. This keeps the runner's one worker thread free, so `celestia inbox` runs between ticks and its ack is a real proof.
- The wake id is `w-<n>`, counted per Agent in runner memory (MVP has no ledger), and stays the same across the rungs of one wake.
- Paused (`control.json`) wakes an Agent only when one of its unacked items is a `notice`. A missing `control.json` means not paused and no holds.
- `inbox.acked` request id is `<agent>:inbox-ack:<first acked item id>:<count>`, so a retried read of the same set is idempotent while a set that grew gets its own ack.
- `PostInboxItemUseCase` ships now although its first production sender is Story 1.14's pause notice: without it AC1's write clause has no implementation. It takes the sender's `request_id` and is not exposed over RPC (Epic 2 adds `celestia channel post`).
- `SessionStart` reports `session_id`, `messaging_socket` and the marker to `hook.session-start`, and answers `watchPaths: [<bell>]`. A runner that is down keeps the report unspooled (a stale socket path is worthless) and the hook still answers locally.
- `FileChanged` answers exit 2 with the bell's last line; an unreadable, empty or non-Factory line answers exit 0 with no output.
- The prompt draft rule reads dim (grey) SGR spans as the hint, so an empty prompt that shows a hint is not a draft (R27).
- `RecordRepository` gains a read-all so unacked items survive rollover.
- Lost wake lives in `clocks.RewakeInboxesUseCase` on `tick`, registered after the sessions refresh entry.

**Never:** resume or stop a session, send-keys while the guard blocks, wake a `busy`, `waiting` or `blocked` session, write `.factory/` from a hook, spool a session-start report, a new `CF` code, channel/DM/help commands (Epic 2), pause or hold commands (Story 1.14).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Item written | sender posts an inbox item | one `inbox.item` at `agents/<to>/inbox.jsonl` | schema refusal `CF101` |
| Read with items | 2 unacked items | both returned, one `inbox.acked` with both ids | N/A |
| Read with nothing | every item acked | `items: []`, message `Nothing waiting`, no ack record | N/A |
| Repeated read | same items still unacked, ack lost | second ack reuses the request id, one ack record | N/A |
| Caller not in a session | User runs `celestia inbox` | refused | `CF207` |
| Locked inbox | another writer holds the file | refused, retryable | `CF301` |
| Session start | marker matches, socket set | socket saved in registry, `watchPaths: [bell]` | runner down: local answer |
| Marker mismatch | no or wrong `FACTORY_SETTINGS_MARKER` | session ends | `CF207` |
| Cwd change | any `cwd` | `watchPaths: [bell]` | missing env: no output |
| Bell rung | last line is a doorbell | exit 2, stderr = that line | unreadable/empty: exit 0 |
| Wake, socket works | idle, unacked item | one line to the socket; no bell, no keys | socket raises: next step |
| Wake, bell works | socket missing or silent | one bell line appended | N/A |
| Wake, keys | quiet pane, no draft, hold off | bell line typed, then Enter | not quiet: nothing typed |
| Wake, busy | Agent `busy` | nothing sent | N/A |
| Wake, waiting/blocked | `waiting` or `blocked` | nothing sent | N/A |
| Wake, paused | paused, unacked item is `work` | nothing sent | N/A |
| Wake, paused notice | paused, one unacked `notice` | doorbell sent | N/A |
| Wake, no session | no registry entry | nothing sent | N/A |
| Wake, ack during a tick | the Agent acks after its rung landed | the next call sees the ack and sends nothing | N/A |
| Wake, landed but unproven | no `busy` and no ack inside `WAKE_PROOF_WINDOW` | a later call rings the next rung with the same wake id; the landed rung is not re-sent | N/A |
| Lost wake | idle, unacked item older than 5 s | `WakeAgentCommand` sent again | N/A |

</frozen-after-approval>

## Code Map

- `shared/domain/repositories/record_repository.py`, `shared/files/repositories/jsonl_record_repository.py` -- add `records(path) -> list[Record]` across archives; keep `tail`
- `shared/domain/rules/inbox.py` -- `unacked(records) -> list[Record]`: `inbox.item` minus acked ids
- `shared/domain/rules/wake_policy.py` -- `may_wake(paused, item_kinds)`; `shared/domain/rules/doorbell.py` -- `line(wake_id)` with the exact text, shared by the runner and the hook test
- `shared/domain/rules/prompt_draft.py` -- `prompt_has_draft(captured: str) -> bool`: last `❯` line, non-dim text
- `shared/domain/entities/control.py` -- `ControlState.from_document(optional dict)`: `paused`, `holds`, `is_held`
- `shared/domain/entities/session.py`, `shared/files/repositories/json_registry_repository.py` -- `messaging_socket: str | None`
- `shared/domain/apis/tmux_api.py`, `shared/api/impl/tmux_cli_api.py` -- `last_client_activity()`, `pane_in_mode(window_id)`, `prompt_text(window_id)`, `send_keys(window_id, text)`
- `shared/domain/apis/messaging_api.py`, `shared/api/impl/unix_socket_messaging_api.py` -- write one line to a Unix socket
- `shared/files/repositories/file_doorbell.py` -- `ring(agent_id, line)`, `last_line(agent_id) -> str | None`
- `shared/domain/types/factory_home.py` -- `doorbells`, `doorbell(agent_id)`
- `modules/talk/` -- `TalkController` (`agent.inbox`), `ReadInboxUseCase`, `PostInboxItemUseCase`, `talk_module`, presenter with `items`
- `modules/sessions/` -- `SessionsController` (`hook.session-start`), `RegisterSessionStartUseCase`, `WakeAgentCommand` + `WakeAgentHandler`, `sessions_module.rpc_methods` and `command_handlers`
- `modules/clocks/` -- `RewakeInboxesUseCase`, `clocks_module.timer_entries(tick)`
- `modules/guarding/` -- `WatchDoorbellUseCase`, `RingDoorbellUseCase`, controller methods `cwd_changed`/`file_changed`, `HookDecisionResponse.watching(event, path)` and `.bell(line)`; `CheckSessionStartUseCase` reports the socket and answers `watchPaths`
- `apps/hook_app.py` -- events `cwd-changed`, `file-changed`; report-only refusal answers nothing
- `apps/cli_app.py` -- `celestia inbox`: stdin JSON, `agent.inbox`, prints the response object
- `runtime/settings/*.json`, `shared/domain/rules/render_settings.py` -- `CwdChanged` and `FileChanged` (`asyncRewake`, 30 s) hooks in every Role template, and pins for both
- `apps/runner_app.py` -- build one `JsonSnapshotRepository`, the talk and wake parts, register `talk_module.rpc_methods` and the clocks tick entry
- Reuse: `JsonlRecordRepository`, `JsonRegistryRepository`, `JsonHealthProblemRepository`, `CommandBus`, `RunnerApi.call`, `SpoolFileApi`, `LaunchSessionCommand` (untouched)

## Tasks & Acceptance

**Execution:**
- [x] `record_repository.py`, `jsonl_record_repository.py` + test -- read-all across archives
- [x] `shared/domain/rules/{inbox,wake_policy,prompt_draft}.py`, `shared/domain/entities/control.py` + tests -- table fixtures per matrix row, dim-hint capture, pause rules
- [x] `tmux_api.py`, `tmux_cli_api.py`, `messaging_api.py`, `unix_socket_messaging_api.py`, `file_doorbell.py`, `factory_home.py` + tests -- argv per design, socket and bell failures
- [x] `modules/talk/` + tests -- item write, unacked read, ack idempotency, `CF207`, empty inbox
- [x] `modules/sessions/` + tests -- `hook.session-start` saves the socket and answers `watchPaths`, marker mismatch `CF207`; wake gates, one rung per call, quiet guard, proof at the next call, pause notice
- [x] `modules/guarding/`, `apps/hook_app.py`, `runtime/settings/*.json`, `render_settings.py` + tests -- three hook answers, bell ring, watch paths, pins
- [x] `modules/clocks/` + test -- stale unacked item on an idle session sends one wake
- [x] `apps/cli_app.py`, `apps/runner_app.py` + tests -- `celestia inbox` end to end, RPC and timer registration
- [x] `.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-10-31-wake-contract.md`, `deferred-work.md`

**Acceptance Criteria:**
- Given an agent with two unacked items, when it runs `celestia inbox`, then the response object lists both and `inbox.jsonl` gains one `inbox.acked` naming both ids.
- Given an idle session with an unacked item whose socket accepts, when the wake runs, then exactly one line with the exact doorbell text reaches the socket, no bell line and no key is sent, and the next call sends nothing.
- Given the socket refuses and the bell file is writable, when the wake runs, then the bell gains one doorbell line and no key is sent.
- Given the last human key was 30 s ago, when the wake reaches step 3, then no `send-keys` runs and no resume is sent.
- Given a paused Factory and one unacked `notice`, when the tick rewakes, then the Agent is woken; given only a `work` item, it is not.
- Given the bell rung for an unacked item and the Agent still `idle`, when a call runs inside the 10 s window, then no rung is sent; when a call runs after it, then `send-keys` runs (if the quiet guard allows) with the same wake id.

## Implementation Notes

- The wake ladder lives in `WakeAgentHandler` with the `WakeAgentCommand`; its rungs are `socket`,
  `bell`, `keys` (`WakePresenter.step`). One call sends at most one landed rung; a rung that could not
  be sent at all falls through in the same call. The handler keeps `agent_id -> (wake id, rung, item
  ids, sent at)` in runner memory and escalates from the `clocks.rewake-inboxes` tick once
  `WAKE_PROOF_WINDOW` passed without proof. Nothing sleeps, so `celestia inbox` runs between ticks.
- `inbox_log(agent_id)` sits in `shared/domain/rules/inbox.py` so `talk`, `sessions` and `clocks` name
  the file without one module importing another's code.
- `RegisterSessionStartUseCase` returns `SessionStartPresenter`; the request carries `caller_session_id`
  from the socket binding, which is the pid check the design asks for (see the proposal §1.3).
- `CheckSessionStartUseCase` reports to the runner with `hook.session-start`; a `FactoryError` keeps the
  answer local and spools nothing. Only a `CF207` answer ends the session; any other non-`ok` answer
  (a lock timeout, `CF999`) logs and keeps the local answer, because the session is healthy.
- A `clear` report names a new session id from the same `claude` process, so
  `RegisterSessionStartUseCase` rebinds the entry the socket bound instead of refusing it; every other
  mismatch stays `CF207`.
- `inbox.acked` request id ends with the count (`<agent>:inbox-ack:<first item id>:<count>`), so a set
  that grew between a lost ack and the retry gets its own ack instead of `CF104`.
- `FileChanged` reads the session's own bell (from the registry), not the input's `file_path`, which the
  design marks `[ASSUMPTION]`; `shared/domain/rules/doorbell.is_line` keeps a non-Factory line silent.
- `ControlState.from_document` is a running Factory with no hold for a missing, unreadable or non-object
  document, so a bad `control.json` never fails the `clocks.rewake-inboxes` entry.
- `prompt_has_draft` answers "draft" when the capture holds no prompt line, so the keys rung stays shut on
  a pane the rule could not read. `tmux.send_keys` types the line and presses Enter in one tmux
  invocation, so a failure cannot leave the line typed but unsent.
- `tmux.last_client_activity` takes the latest `#{client_activity}` of every client; the control mode in
  the format is not a gate input (the iTerm2 view is a control client).

## Spec Change Log

- Round 1 (2026-10-31), triggered by BH-1: the frozen decision "each step waits for proof … holds the
  runner's one worker thread" made the ack half of the proof unreachable — `agent.inbox` is a write
  method, so it runs on the same one-worker executor the poll was holding, and a rung that landed but
  proved late also stalled the Agent's own CLI call. Amended: one rung per call, nothing sleeps, and
  the `tick` checks proof and escalates after `WAKE_PROOF_WINDOW`; the handler keeps per-Agent state
  (wake id, rung, item ids, sent at). Avoids a proof branch that can never be true and a 30 s worker
  hold. KEEP: the exact doorbell line and `w-<n>` ids; the three rungs and their order; the quiet
  guard; the pause gate; the `WakeAgentCommand` shape; the tick-driven re-wake.
- Round 1, triggered by BH-7: the frozen ack id `<agent>:inbox-ack:<first item id>` raised `CF104`
  when the item set grew between a failed ack and the retry. Amended to
  `<agent>:inbox-ack:<first item id>:<count>`. KEEP: the request id is derived from the items, with no
  stored counter, and a repeated read of the same set stays idempotent.

## Review Triage Log

| Id | Layer | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- | --- |
| BH-1 | blind, edge, verification-gap | A wake's ack proof cannot fire: `agent.inbox` runs on the same one-worker executor the ladder holds, so the poll never sees a new ack; a slow step also stalls that Agent's own `celestia inbox` call and the next `sessions.refresh-status` entry | high | intent_gap | Verified: `rpc_server.py:_answer` sends every method not in `read_only_methods` to `self._executor`; `runner_app.py` builds `ThreadPoolExecutor(max_workers=1)` and passes only `control_module.READ_ONLY_METHODS`; `Timer.run_forever` uses the same executor. The frozen decision "each step waits for proof … holds the runner's one worker thread" makes the "or the item acked" half unreachable |
| BH-2 | blind, edge | One wake can deliver the same line up to three times when a step lands but its proof does not arrive | low | reject | `wake.md` "falls to the next step" is the ladder's intent; deliveries are bounded by the three steps, and only `clocks.rewake-inboxes` calls it |
| BH-3 | blind, verification-gap | `timings.py` comments say "five polls inside the proof window" (10 s / 0.5 s is twenty) and that 10 s stays "well inside a tick" (the tick is 5 s) | low | patch | `timings.py` new comment block; both numbers are wrong as written |
| BH-5 | blind | Docs say a lost wake costs "about a minute", but `INBOX_REWAKE_AGE` is 5 s, and the re-wake has no backoff | low | reject | The design (D16, `wake.md` Recovery) says every tick, so 5 s is the built rule; the "minute" figure lives in `epic-1-context.md`, an agent-context file |
| BH-6 | blind, edge | The bell file grows without bound and is read whole on every `FileChanged`; nothing truncates it at `SessionStart` | medium | defer | `file_doorbell.ring` appends and `last_line` reads the file; `tmux.md`/`wake.md` pin append semantics, so a rollover is a design change |
| BH-7 | blind | `inbox.acked` request id collides when the item set grows between a failed ack and the retry: same id, different `items` → `CF104`, and the Agent can never ack | medium | intent_gap | Verified by `jsonl_record_repository.append`: same request id with different fields raises `CF104`. The frozen decision pins the id to `<agent>:inbox-ack:<first acked item id>` |
| BH-8 | blind | A malformed `SessionStart` input (unknown `source`, empty `cwd`) raises `CF101`, which the hook turns into `continue: false` and ends a healthy session | low | defer | The field names and enums are `[ASSUMPTION]` (DQ-3) proven by Story 1.18; Story 1.16 blocks a start on an unproven Claude Code version, so a new `source` value cannot arrive unnoticed |
| BH-9 | blind, edge | The draft rule knows only SGR `2` and `90`; a 256-colour or truecolour grey hint reads as a draft (fail-safe: no keys typed) | low | defer | Which SGR Claude Code uses for the hint is unverified; Story 1.18's smoke test proves the pane capture on the pinned version |
| BH-10 | blind | The wake gate re-implements the status vocabulary and compares a raw string with `SessionStatus` | low | reject | `SessionStatus` is a `StrEnum`, so the comparison is exact (probe: `SessionStatus.IDLE == "idle"` is True); the wake needs the raw `claude agents` value, not the mapping |
| BH-11 | blind | `celestia inbox` prints the response object on success but bare message text on an input error | low | patch | `cli_app.main` sets `summary = response.message` on the error paths; an Agent parses JSON and fails on the text |
| BH-12 | blind, edge | `_params` reads stdin unconditionally, so a hand-run `celestia inbox` hangs on a TTY; unknown fields are forwarded to a method that takes none | low | patch | `cli_app._params` calls `source.read()`; `agent.inbox.md` says "No fields" |
| BH-13 | blind | A wake that reaches no step leaves no record and no health entry, so the User never sees it | low | reject | The frozen decision accepts it (no `wake.*` kind, no ledger); `deferred-work.md` records the hole and the next tick re-rings |
| BH-14 | blind | The proposal leaves `hook.session-start.md` out of its design-impact list, keeps the 10-minute `[ASSUMPTION]` unowned, and sends a `pid` the runner never compares | low | patch | Proposal §1.3 and §2; the pid is validation-only by decision |
| BH-20 | blind | The `runner_app.py` comment says a wake reads "the `control.json` the `control.*` commands write", but no `control.*` writes it until Story 1.14 | low | patch | `runner_app.py` new comment; `ControlState` has no writer in this Story |
| EH-1 | edge | `/clear` reports a new session id from the same `claude` pid; the bound session id no longer matches, so the report is refused `CF207` and the session ends | medium | patch | `register_session_start_usecase.py:26-29` compares `caller_session_id` with `request.session_id`; a `clear` report is a new id in the same process |
| EH-2 | edge | Any non-`ok` runner answer (a lock timeout, `CF999`) ends a healthy session | medium | patch | `check_session_start_usecase._report` returns False for every non-`ok` answer; only a `CF207` refusal is a real refusal |
| EH-5 | edge | A `control.json` that holds a non-object (list, string, number) raises `AttributeError`, which escapes the wake and fails the whole `clocks.rewake-inboxes` entry | medium | patch | Probe: `ControlState.from_document([])`, `("paused")`, `(5)` all raise `AttributeError`; `JsonSnapshotRepository.read` returns whatever JSON parsed to |
| EH-6 | edge | A record whose `time` is not a string raises `TypeError` in `_moment` and fails the whole rewake entry | low | patch | `datetime.fromisoformat` raises `TypeError` for a non-string; `Record.from_dict` does not validate the envelope |
| EH-9 | edge | `socket.socket()` runs outside the `try`, so its `OSError` escapes the ladder's `except FactoryError` | low | patch | `unix_socket_messaging_api.send_line` opens the socket before the guarded block |
| EH-10 | edge | `watchPaths` may name a bell file that does not exist yet | low | defer | Whether Claude Code needs the watched path to exist is unverified; Story 1.18's smoke test answers it |
| EH-11 | edge | When the capture holds no `❯` line the draft rule answers "no draft", so keys may be typed into an unknown pane | medium | patch | `prompt_draft.prompt_has_draft` returns False when `_prompt_line` is None; the story's promise is that a draft is never overwritten |
| EH-13 | edge | If the literal `send-keys` succeeds and the following `Enter` fails, the doorbell stays as a draft that blocks later keys | low | patch | `tmux_cli_api.send_keys` runs two separate calls |
| EH-8 | edge, blind | A report hook that cannot decide answers nothing, which the hook-io schema does not describe | low | reject | `hooks.md` "Report-only hooks never block on a failure"; the schema describes the answered exchange, and the design owns that text |
| EH-4, EH-15, EH-16, EH-17 | edge, claims | Repeated delivery, unproven fall-through, and the ack claim | — | reject | Same as BH-2 and BH-1; the ladder's fall-through is the designed behaviour |
| VG-1 | verification-gap | No test proves that a sent-but-unproven step falls through, or that a late ack stops the poll | — | patch | `test_wake_agent_handler.py` always uses `window=timedelta(0)` or an ack during `send_line`; deleting the `and self._proven(...)` guards leaves the suite green |
| VG-2 | verification-gap | The pid match is only exercised at the entry's own pid | — | patch | Removing `and agent.pid == entry.pid` leaves the runtime suite green |
| VG-3 | verification-gap | The `hook.session-start` payload is pinned twice by hand-written literals; nothing runs the producer's dict through the consumer | — | patch | `check_session_start_usecase` and `register_session_start_request` each pin the keys; no test binds them |
| VG-4 | verification-gap | Same as BH-3 (the `timings.py` comment) | — | patch | — |
| VG-5 | verification-gap | Same as EH-5 (`control.json` non-object) | — | patch | — |
| BH-15 | blind | `sprint-status.yaml` says `in-progress` while the spec says `in-review`; the change is uncommitted on `main` | — | reject | Step 5 sets the status after this review; the commit needs the User's approval by policy |
| BH-16 | blind | No test validates hook answers against `hook-io.schema.json` | low | defer | The schema is exercised by Story 1.18's smoke test; a schema test of every answer is a separate check |
| BH-17 | blind | `epic-1-context.md` does not list `celestia inbox` among the commands and still says a lost wake costs a minute | low | defer | The fix edits an agent-context file |
| BH-18 | blind | `deferred-work.md` entries carry no date or owner, and one points at a proposal still marked Proposed | low | reject | The format is the one `deferred-work.md` already uses for every Story |
| BH-19 | blind | No test covers a missing config pin or an unreadable `control.json` in the wake | low | patch | Follows from the EH-5 patch and the uncovered `_pin` branch |
| R2-1 | blind | `inbox_log` always uses `agents/<id>/inbox.jsonl`, but D25 puts a Lab Agent under `labs/<lab-id>/agents/<id>/` | medium | defer | Lab Agents arrive in Epic 4 and `WakeAgentHandler` already skips Lab Roles; the path helper needs the lab id, which no caller has yet |
| R2-2 | blind, edge | `CwdChanged` answers nothing for a session the registry does not hold, so that session keeps no bell watch | low | reject | Such a session has no Agent to wake; the socket and keys rungs still reach one, and the next `SessionStart` registers the watch again |
| R2-3 | blind | `epics.md` Story 1.12 AC2 still lists four wake steps, and the proposal claims no AC text changes | medium | patch | The proposal must carry the AC2 amendment (three rungs; resume with Story 1.14); the `epics.md` edit waits for the User's approval under the Policy |
| R2-4 | blind | `CwdChanged`/`FileChanged` never compare `FACTORY_SETTINGS_MARKER` | low | reject | Both hooks exist only in the Role `--settings` file that carries the marker, and each reads the bell of the session id Claude Code sends; a foreign session is not registered and gets no answer |
| R2-5 | blind, edge | `SessionStart` takes the Agent id from `FACTORY_AGENT_ID` before the registry entry | medium | patch | `check_session_start_usecase.py:39`; an env that names another Agent makes the session watch the wrong bell |
| R2-6 | blind | A `source: compact` report is accepted and ignored | low | defer | The restore message and the compaction step are D23/Epic 2; `deferred-work.md` records it |
| R2-7 | blind | `PostInboxItemUseCase` has no production caller | low | reject | The approved decision ships it now so AC1's write clause exists; its first caller is Story 1.14's pause notice |
| R2-8 | blind | `clocks` has no `ClocksController` while `modules.md` names one | low | defer | No clocks RPC method is due before Epic 2; the module registers its one tick entry the way the design's timer table reads |
| R2-9 | blind | The `messaging_socket` comment claims the field is None after a resume until the new report | — | false | `LaunchSessionHandler._session` builds a fresh entry without the socket, so after a resume it is None until the report; `_save` keeps an old path only for a report that carries none |
| R2-10 | blind | The new registry field has no round-trip test | low | patch | `json_registry_repository` writes the key only when set and must still load an older file without it |
| R2-11 | blind | `MESSAGING_SOCKET_TIMEOUT` is missing from the timing list in `epic-1-context.md` | low | defer | The fix edits an agent-context file |
| R2-12 | blind | `RewakeInboxesUseCase`'s docstring says a lost doorbell costs about a minute, but `INBOX_REWAKE_AGE` is one tick | low | patch | `rewake_inboxes_usecase.py:23` repeats the wrong figure |
| R2-13 | blind | The proposal's impact list omits `hooks.md` and `_catalog.json` | low | patch | Both files' text is contradicted by this build (hook event table, `inbox.acked` example) |
| R2-14 | blind | The spec's Verification, Spec Change Log and triage rows look empty or skipped | — | false | The reviewer read the diff taken before those sections were filled; the results, counts and change-log entries are in the spec now |
| R2-15 | blind, edge | `celestia inbox` acks before the answer leaves the runner, so a dropped response loses the items | medium | defer | D10 acks on read; a two-phase ack is a design change for Epic 2's inbox work |
| R2-16 | blind | The re-wake re-reads every inbox archive per Agent per tick | low | defer | Needs a read cursor; the MVP inbox is small and no AC sets a bound |
| R2-17 | blind | `FileDoorbell.last_line` catches only `FileNotFoundError`, so a permission or decoding error escapes the hook | low | patch | `file_doorbell.py:31`; the hook promises "no line" for an unreadable bell |
| R2-18 | blind | `celestia inbox --help` prints one sentence, not the contract | low | defer | The one-line contract lives in `agent.inbox.md`; printing it is a CLI polish for a later Story |
| R2-19 | blind | `cli_app` repeats the repo/home resolution in two places | low | reject | Three lines, no named harm; a helper for two callers is not clearly better |
| R2E-1 | edge | A record whose `time` parses without a timezone raises `TypeError` when compared with the aware cutoff | low | patch | `_moment` must assume UTC for a naive value |
| R2E-2 | edge | One JSON object in the inbox log that is not a record raises out of `records()` | low | defer | The line answers `CF999` until it is fixed; the store already skips a torn line, and guessing at a repair is worse |
| R2V-1 | verification-gap | No test pins "an idle Agent with an empty inbox sends nothing" | — | patch | Deleting the guard leaves the suite green; the ladder would then ring for nothing |
| R2V-2 | verification-gap | A `control.json` read that raises aborts the whole rewake tick, and no test pins it | — | patch | `rewake_inboxes_usecase` catches `FactoryError` only; the handler's `except` covers `OSError`/`ValueError`, the tick does not |
| R2V-3 | verification-gap | No test pins the keys gate failing closed when tmux cannot report client activity | — | patch | Replacing the `CF999` raise with `return None` leaves the suite green and can type into the User's prompt |

## Verification

**Commands:**
- the 4 commands of `AGENTS.md` §9 -- expected: all pass

**Results (2026-10-31, after review rounds 1 and 2):**
- `uv run --no-project --with ruff ruff format --check`: 363 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest`: 1177 passed
- `node --test "installer/**/test_*.mjs"`: 25 passed

**UAT (2026-10-31, `tests/uat/run/2026-10-31-01`):**
- TC-1.12-01 PASS: two items returned, one `inbox.acked` naming both, real CLI process and socket.
- TC-1.12-02 PASS (both scenarios): the socket is saved in the registry, `watchPaths` is answered, a wrong marker ends the session with `CF207`.
- TC-1.12-03 PASS (both scenarios): exit 2 with the line on stderr; a non-doorbell line prints nothing.
- TC-1.12-04 PASS (both scenarios): `CwdChanged` answers the Agent's bell; an unknown session gets no watch.
- TC-1.12-05 and TC-1.12-06 BLOCKED: a live wake needs the User's App/board/blueprint and an inbox writer (Story 1.14).
- Suite defects found and fixed: the pane lacked the run environment; TC-1.12-02 wrote its input outside `evidence/`.
