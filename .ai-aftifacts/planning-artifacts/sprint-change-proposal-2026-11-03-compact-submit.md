# Sprint Change Proposal — the `/compact` line that stays a draft

- Date: 2026-11-03
- Status: Proposed by the TC-2.5-10 failure on the macOS 15 VM; the User asked for the fix, so it is
  approved for direct implementation
- Trigger: `tests/uat/run/2026-11-03-02/` — TC-2.5-10 FAIL
- Mode: Batch
- Scope: Minor (one use case, one tmux call, one timing)

## 1. Issue Summary

On the VM, the checkpoint step worked: the doorbell rang at 2.63 % and the checkpoint was written.
Step 2 then typed `/compact Keep the current task …` into the pane, and the line **stayed in the prompt
as a draft**. No `PreCompact` arrived, so after 30 s the runner opened health problem
`compaction:po` and left the session uncompacted. A manual `/compact` compacted the session and the
restore message arrived, so compaction and restore are sound; only the typed submission is not.

Evidence:
- `tests/uat/run/2026-11-03-02/evidence/tc-2510-health.json` — `po started no compaction within 30 s of the typed focus note`
- `tc-2510-meter-state.json` — `phase: compact-sent`, `written_at` unchanged after the ring
- the pane capture kept `❯ /compact Keep the current task, open threads and decisions in progress. …`
- `tc-2510-runner-log.txt` — the gate refused later sends because the tmux server was gone, a different
  window of the same run

A controlled repro on the VM typed the same kind of line and submitted it with one Enter, so the line
length and the slash command are not the cause. The difference in the Factory is that the **socket rung
runs first**: the same text arrives as a user turn, and the typed copy then lands while that turn is
still settling. Whatever the exact interleaving, the runner never checks that the line left the prompt.

## 2. Impact Analysis

- **Epic 2:** Story 2.5 only. Its acceptance criteria do not change; the fix makes the existing step
  reliable.
- **Design:** `05-claude-code-integration/compaction.md` step 2 gains one sentence: after the typed line,
  if it is still in the prompt 2 s later, press Enter again, at most twice, before the 30 s health.
- **Code:** `sessions.CompactSessionUseCase` and the `TmuxApi` port gain one operation (`press_enter`).
- **PRD, spine:** no change.
- **Risk:** an extra Enter could submit twice. It is bounded (two retries) and only sent when the prompt
  still holds `/compact`, so an empty prompt never gets one.

## 3. Recommended Approach

Direct Adjustment. Effort: small. Risk: low. Rollback is unnecessary: the health-problem path stays as
the last resort.

## 4. Detailed Change Proposals

### 4.1 The typed sequence

Claude Code needs `/compact`, then **Tab** to select the command from its menu, then the note, then
Enter. Typing the whole line followed by Enter leaves it as a draft — the User confirmed this, and it is
what TC-2.5-10 saw. `TmuxApi` gains `type_text`, `press_key` and `press_enter`, and the compact step
types the four parts in order.

### 4.1b `TmuxApi.press_enter(window_id)`

`send-keys -t <window> Enter`, wrapped like `send_keys` so a failure raises `FactoryError`.

### 4.2 `CompactSessionUseCase._await_pre_compact`

After `_type_keys` succeeds, on each later tick:

- when at least 2 s of awake time passed since the typing, and the pane's prompt text still contains
  `/compact`, call `press_enter`, at most twice per session;
- the existing 30 s `COMPACT_REPORT_WAIT` health problem stays the last resort;
- a `PreCompact` report ends the step as it does today.

### 4.3 `compaction.md` step 2

Add after the `send-keys` sentence: "If the line is still in the prompt 2 s later, the runner presses
Enter again, at most twice: a typed line that never left the prompt starts no compaction."

## 5. Implementation Handoff

- **Scope:** Minor. Developer agent implements, four gates pass, then TC-2.5-10 runs again on the VM.
- **Success:** the VM run compacts and restores without a `compaction:*` problem; the unit suite covers
  the draft, the empty prompt and the retry limit.
