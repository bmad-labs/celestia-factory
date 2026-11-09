---
title: 'Design correction: the Epic restart after Story 6.4'
status: superseded
superseded_by: sprint-change-proposal-2026-11-09-epics-6-7-design-batch.md
created: '2026-11-07'
tier: detail
owner_story: '6.4'
---

# Design correction — the Epic restart

**Why a proposal.** `AGENTS.md` forbids a design edit during build. Story 6.4 built the Epic restart.
The design rows describe an earlier shape (a handler that stops and launches) and omit the new pieces.
Each clause states what the code does inside the boundary AD-1, AD-11 and AD-20 already set.

**Tier: detail.** Boundaries: AD-1 (the one shutdown order, `end_reason`, relaunch), AD-11 (the runner
writes the registry), AD-20 (park and pull, order). No contract is removed or renamed.

## Clauses

**1. `designs/01-project-structure/modules.md`, the `EpicRestartCommand` row (`:81`).**
OLD: handler sends `StopSessionCommand` then `LaunchSessionCommand`.
NEW: the handler writes one `restart`-mode record with a `NOTICE` step per Role (`delivery-manager`, `review-lead`), `end_reason: epic-restart` and `relaunch.fresh: true`; `AdvanceStopUseCase` sends the notice, waits, signals and ends; `RestartOnSignalUseCase` relaunches without `--resume`.

**2. Same table, `:79`.** Remove `EpicRestartHandler` from the `StopSessionCommand` senders; it sends `EpicRestartCommand` only.

**3. Same file, `:150`.** The clause that hangs the Epic restart off a Story merge.
OLD: "Epic restart to Story 6.3".
NEW: "the Epic restart is sent from the merged Retro PR (`_merge_retro`) and replays there; the DM's next claim is refused `CF413` while an ask is pending".

**4. Same file, the sessions use-case table and the delivery `loop` entries.**
NEW rows: `EpicRestartUseCase` (`{work_unit, last_story}` → the restart record, the notices, the pending ask) and a `sessions.epic-restart` loop entry that retries a pending ask.

**5. `designs/01-project-structure/shared-domain.md`, the rules table and the repository table.**
NEW rows: `epic_restart` (Roles, `unit_still_running`, `review_in_flight`, `epic_restart_key`, `epic_session_ended`); `EpicRestartRepository` over `registry/epic-restart.json`.

**6. `designs/01-project-structure/README.md:124`, the registry file list.**
NEW: `epic-restart.json` (pending Epic restart asks; runner only).

**7. `designs/01-project-structure/modules.md`, the `can_claim` row.**
NEW reason: `epic-restart`, when the DM still holds a pending Epic restart ask.

## Evidence

- `runtime/celestia/modules/sessions/usecases/epic_restart_usecase.py`, `restart_on_signal_usecase.py`, `notices.py`
- `runtime/celestia/shared/domain/rules/epic_restart.py`, `can_claim.py`
- `runtime/celestia/shared/files/repositories/json_epic_restart_repository.py`
- Story 6.4 spec `## Verification`; UAT `TC-6.4-01…04` PASS on `tests/uat/run/2026-11-07-05/`, `-06/`, `-07/`.
