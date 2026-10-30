# Sprint Change Proposal — Smarter idle compaction

Date: 2026-10-30. Author: correct-course run for TanNT. Mode: batch. Status: **approved by the User, 2026-10-30; applied**.

## 1. Issue summary

Trigger: User request, 2026-10-30, during planning review (no Story built yet). Type: new requirement / refinement of D23.

Today the runner's idle trigger compacts a session that is idle `active_compact_idle_min` (40) minutes with more than
200K tokens (spine AD-1, D23). Two problems:

1. **Repeat compaction with no new work.** A session compacts, restores (reads its checkpoint and Diary), then sits idle.
   At the next idle timeout the trigger can fire again, although nothing new happened. That spends a checkpoint, a
   `/compact` and a restore turn for nothing, and summarizes a summary.
2. **Threshold.** The User wants the idle trigger at 100K tokens or more, not above 200K.

User words: "If the agent compact and load diary complete. But during 50 minute (until next compact timeout) no
activity happen on the agent … compaction should not happen again. Only auto compact when timeout if the context
window >= 100K."

## 2. Impact analysis

- **Epics:** Epic 2 only. Story 2.5 (Active compaction with a checkpoint first): one AC changes, one AC is added. The
  Epic 2 runner summary line in `epics.md` changes. No Story is built yet, so no code changes. No other Epic is touched.
- **PRD:** no change. FR-3 says only "each Role has its own compaction threshold"; this stays true.
- **Architecture spine:** AD-1 Active compaction **Trigger** bullet; Conventions row **Agent Profiles** (new key).
- **Design package:** D23 stays; new decision **D27**. Files: `05-claude-code-integration/compaction.md`,
  `compaction-state.schema.json`, `compaction-state.example.json`, `01-project-structure/configuration.md`,
  `01-project-structure/modules.md`, `06-data-modeling/profile.schema.json`, `profile.example.toml`,
  `07-sequences/04-active-compaction.puml` (+ its `.svg`).
- **UX:** none (no UI).
- **Cost trade-off:** a quiet session between 100K and 200K tokens is no longer re-compacted, so after the one-hour
  prompt cache expires its next wake pays one cold cache write. Accepted: it is small next to a wasted
  checkpoint + compact + restore cycle.
- **Residual edge:** Claude Code's own idle compaction (backstop, about 54 minutes, 200K+ tokens) can still fire on a
  quiet session. After a compaction a session is almost always far below 200K, so this is rare. If it happens it is
  logged as unplanned, as today.

## 3. Recommended approach

**Direct adjustment.** Change the rule text in the spine and design package, and Story 2.5's ACs. Scope: **minor**.
Effort: under one hour of doc edits. Risk: low. No timeline impact.

The new idle rule. The runner's idle trigger fires only when **all** hold:

1. the session has been idle `active_compact_idle_min` minutes;
2. its context is at least `active_compact_idle_min_tokens` tokens (new Profile key, default `100000` for every Role);
3. the session had **new activity since its last compaction**: a new turn after it went idle following the restore.

How the runner sees "new activity": when a session first goes `idle` after a restore (phase back to `normal`), the
runner saves the meter's `cost.total_cost_usd` as `quiet_baseline_cost_usd` in the state file. Any new turn (a wake, a
`SendMessage`, the User typing) raises that cost. Cost above the baseline = activity. No baseline yet (no compaction
in this session) = activity counts as present. The `active_compact_at` trigger is unchanged: reaching it already means
new work.

Alternatives considered: (a) only lower the threshold to 100K — still repeats on quiet sessions; (b) watch
`claude agents --json` for `busy` — polled every few seconds, can miss a short turn. The cost baseline is exact and
already read every tick.

## 4. Detailed change proposals

### 4.1 Architecture spine — `ARCHITECTURE-SPINE.md`

**AD-1, Active compaction, Trigger bullet**

OLD:
> - **Trigger**, per Role (Profile): the session's context reaches `active_compact_at` (a share of its `autocompact_window`), or it has been idle `active_compact_idle_min` minutes with more than 200K tokens, before Claude Code's own idle compaction (about 54 minutes).

NEW:
> - **Trigger**, per Role (Profile): the session's context reaches `active_compact_at` (a share of its `autocompact_window`), or it has been idle `active_compact_idle_min` minutes with at least `active_compact_idle_min_tokens` tokens (default 100K), before Claude Code's own idle compaction (about 54 minutes). The idle trigger fires only after new activity since the session's last compaction: a session that compacted, restored and then stayed quiet is not compacted again (User, 2026-10-30, D27).

**Consistency Conventions, Agent Profiles row**

OLD: `… the active-compaction keys `active_compact_at`, `active_compact_idle_min`, `late_checkpoint_at`, `checkpoint_wait_min` (AD-1, D23) …`

NEW: `… the active-compaction keys `active_compact_at`, `active_compact_idle_min`, `active_compact_idle_min_tokens`, `late_checkpoint_at`, `checkpoint_wait_min` (AD-1, D23, D27) …`

Rationale: the spine is the rule source; the design package and epics follow it.

### 4.2 Design package — `designs/README.md`

Add to the Decision register:

| D27 | Smarter idle compaction: the runner's idle trigger needs at least `active_compact_idle_min_tokens` tokens (Profile key, default 100K, was a fixed 200K) and new activity since the session's last compaction. Activity = the meter's `cost.total_cost_usd` above `quiet_baseline_cost_usd`, saved when the session first goes idle after its restore. The `active_compact_at` trigger is unchanged | User, 2026-10-30 | spine AD-1; `05-claude-code-integration/compaction.md`; `06-data-modeling/profile.schema.json` |

Add `D27` to the P5 row of PRD corrections (new, no PRD text).

### 4.3 `05-claude-code-integration/compaction.md`

- Settings table: `active_compact_idle_min` meaning → "idle minutes before the idle trigger (D27 conditions below)";
  new row `active_compact_idle_min_tokens` | "minimum context for the idle trigger" | `100000`.
- Flow, first lines, OLD:
  ```text
  tick: context_tokens >= active_compact_at × window      (from meter/<session_id>.json)
        or idle >= active_compact_idle_min and context_tokens > 200K
  ```
  NEW:
  ```text
  tick: context_tokens >= active_compact_at × window      (from meter/<session_id>.json)
        or idle >= active_compact_idle_min
           and context_tokens >= active_compact_idle_min_tokens
           and activity since the last compaction           (D27: cost > quiet_baseline_cost_usd, or no baseline)
  ```
- Step 4, after "state.json checkpoint_due = false", add:
  `the first tick that sees the session idle with phase normal → quiet_baseline_cost_usd = meter cost.total_cost_usd`
- New section **Quiet sessions (D27)**: the rule, the baseline, why cost (exact, read every tick), the cache trade-off
  and the backstop edge from §2.

### 4.4 `compaction-state.schema.json` and example

Add optional property:
```json
"quiet_baseline_cost_usd": {
  "type": "number",
  "minimum": 0,
  "description": "D27: meter cost.total_cost_usd when the session first went idle after its last restore. The idle trigger needs cost above it. Absent = no compaction yet in this session"
}
```
Example gets `"quiet_baseline_cost_usd": 4.21`.

### 4.5 `01-project-structure/configuration.md`

- Profile paragraph, OLD: "and an idle session over 200K tokens is compacted after `active_compact_idle_min` minutes"
  NEW: "and an idle session with at least `active_compact_idle_min_tokens` tokens and new activity since its last
  compaction is compacted after `active_compact_idle_min` minutes (D27)".
- Table: new row `active_compact_idle_min_tokens` | integer | `100000` in every column.

### 4.6 `01-project-structure/modules.md` — `CompactSessionUseCase`

OLD: "when a session passes `active_compact_at` or its idle limit and is `idle`, rings …"
NEW: "when a session passes `active_compact_at`, or its idle limit with at least `active_compact_idle_min_tokens`
tokens and new activity since its last compaction (D27), and is `idle`, rings …"; and add "saves
`quiet_baseline_cost_usd` when the session first goes idle after a restore".

### 4.7 `06-data-modeling/profile.schema.json` and `profile.example.toml`

- Schema: add `active_compact_idle_min_tokens` to `required` and to `properties`
  (`"type": "integer", "minimum": 1000, "maximum": 1000000`).
- Example: `active_compact_idle_min = 40  # D23/D27: idle minutes before the idle trigger` and new line
  `active_compact_idle_min_tokens = 100000  # D27: the idle trigger needs at least this context`.

### 4.8 `07-sequences/04-active-compaction.puml`

Trigger note, OLD: `or idle ≥ active_compact_idle_min with > 200K tokens`
NEW: `or idle ≥ active_compact_idle_min with ≥ active_compact_idle_min_tokens\nand new activity since the last compaction (D27)`.
End of section 3: add `CS -> MET : quiet_baseline_cost_usd (first idle after restore)`. Re-render the `.svg`.

### 4.9 Epics — `epics.md`

**Epic 2 runner summary (Active compaction bullet)**

OLD: "runner triggers at `active_compact_at` or idle limit, at an idle safe point …"
NEW: "runner triggers at `active_compact_at`, or at the idle limit with at least `active_compact_idle_min_tokens`
(100K) and new activity since the last compaction (D27), at an idle safe point …"

**Story 2.5, first AC**

OLD:
> **Given** a session's `context_tokens` reach `active_compact_at` × `autocompact_window`, or it is idle `active_compact_idle_min` minutes with more than 200K tokens

NEW:
> **Given** a session's `context_tokens` reach `active_compact_at` × `autocompact_window`, or it is idle `active_compact_idle_min` minutes with at least `active_compact_idle_min_tokens` tokens and its meter cost is above `quiet_baseline_cost_usd` (or it has no baseline yet)

**Story 2.5, new AC (after the restore AC)**

> **Given** a session finished its restore and then stays idle with no new turn
> **Then** the runner saves `quiet_baseline_cost_usd` at its first idle tick after the restore, and the idle trigger does not fire again until the meter cost rises above that baseline, even after `active_compact_idle_min` minutes
>
> **Given** an idle session below `active_compact_idle_min_tokens` tokens
> **Then** the idle trigger does not fire

### 4.10 Architecture `.memlog.md`

Append one line: `(decision) D27 smarter idle compaction (User 2026-10-30): idle trigger ≥ active_compact_idle_min_tokens (default 100K) and only after new activity since the last compaction; baseline = meter cost at first idle after restore.`

## 5. Implementation handoff

- **Scope:** minor. Doc edits only; no code exists.
- **Who:** this session (developer role) applies §4.1–4.10 after the User approves, then runs the design checks:
  `uv run --with jsonschema --with referencing --with rfc3339-validator --with ruamel.yaml python tools/check_data.py`
  from `designs/`, and re-renders `04-active-compaction.svg`.
- **Success:** every "200K" idle rule in spine, designs and epics is replaced; `check_data.py` passes; Story 2.5 ACs
  name the 100K key and the quiet rule.
- **Commit:** only after the User approves it in this session.
