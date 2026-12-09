# Epic 9 follow-up (Stories 9.21–9.28) status

**PAUSED by the User on 2026-12-09 at 03:50Z (10:50 +07).** Resume from this note.

Goal: fix the 2026-12-08 journey findings (Stories 9.21–9.28), then pass RETRO-9-05 with a journey re-run
from the same reset.
Done and merged into `feat/epic-9-reliability`: 9.26 (`02b26551`), 9.25 (`0afcdaee`), 9.27 (`13e6c270`),
9.22 (`975bd35e`), 9.24 (`94987145`), 9.28 (`baafb5dd`); the epic head is `cd6d9967`.
In progress: 9.21 — branch `story/9-21-a-claim-ends-in-a-dispatch-or-a-visible-refusal` at `16bde80f`
(round 4, 7271 tests). Its round-4 verification was cut by the pause: verifier PASS at `a98309bd` (14/14
mutants) and PASS at `16bde80f` pending; the blind r4 read found one medium — `/clear` opens no new plan
window — and one low (a stale newer dead session can take the anchor); the gap r4 run is unfinished.
Remaining: finish 9.21 (the `/clear` medium + gap r4), merge it; build 9.23 from its approved plan on the
merged 9.21 code; run the four gates on the epic branch; then the batched UAT pass and the RETRO-9-05 journey.
Branch / head: `feat/epic-9-reliability` @ `cd6d9967` in the merge worktree `$TMPDIR/celestia-merge-9-26`;
the main checkout holds the 9.27 Story branch. `main` untouched; nothing pushed to `origin`.
Blockers: the Claude seven-day plan window resets at 2026-12-09T11:00Z. The timed resume
`aut_2584ccf6e001tHAmoRx3jE0n5B` (11:05Z) is **paused**; resume it with `automation.resume` or run the batch
by hand.
Open decisions: **E9-6** (unit vs plan-wide setup dependency). The design-corrections proposal
`sprint-change-proposal-2026-12-09-epic-9-design-corrections.md` holds R1–R9 (detail, not applied) and E9-6
as R10 (approval).
User answers recorded: autonomy (commit + merge per Story, no push), C1 = B, C2/C3 approved, budget block lifted,
batched UAT after the reset (2026-12-09), pause (2026-12-09 03:50Z).
Agents alive: none; every agent got the pause directive. Worktrees: `9-21` clean at `16bde80f`; `9-22` holds
one untracked verifier report; `9-24`, `9-25`, `9-28` clean. VM `factory-lab` is off.
Next: read this note, then the 9.21 triage files, finish and merge 9.21, build 9.23, then the batch.
Updated: 2026-12-09 at `cd6d9967`.

## Environment

Skill version: `bmad-leader` local copy under `.agents/skills/bmad-leader`. Agent config: `.leader.json` preset
`deepseek-balanced`, harness `opencode` (Phase split).
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
Shell and tools: zsh; BSD userland. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key.
In use: `factory-lab` at `192.168.64.50` (off); host relay `127.0.0.1:8011`; tmux server `celestia` in the guest.
Missing tools: none known; a guest CI check-run read answers 403 (read CI from Factory records).
Shared resources: one Story builder per worktree; `factory-lab` one UAT Runner at a time; each `tests/uat/run/`
folder belongs to the run that creates it.
Factory plan window: guard `claims-stopped` at 90% on 2026-12-08; resets 2026-12-09T11:00Z; the daily budget is not
the cause. The User lifted the daily budget block and approved the batched UAT after the reset.
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
