# Epic 9 follow-up (Stories 9.21–9.28) status

Goal: fix the 2026-12-08 journey findings (Stories 9.21–9.28), then pass RETRO-9-05 with a journey re-run
from the same reset.
Done and merged into `feat/epic-9-reliability`: 9.26 (`02b26551`), 9.25 (`0afcdaee`), 9.27 (`13e6c270`),
9.22 (`975bd35e`), 9.24 (`94987145`), 9.28 (`baafb5dd`). 9.15–9.20 were already done.
In progress: 9.21 round 2 (branch `story/9-21-…` at `85113efd` + a fresh builder finishing A1–A11).
Remaining: 9.21, then 9.23 (planned, build on 9.21), then the batched UAT pass and the journey gate.
Branch / head: `feat/epic-9-reliability` @ `baafb5dd` in the merge worktree `$TMPDIR/celestia-merge-9-26`;
the main checkout holds the 9.27 Story branch. `main` untouched; nothing pushed to `origin`.
Blockers: none. The Claude seven-day plan window resets at 2026-12-09T11:00Z; a timed resume is set for 11:05Z
(`aut_2584ccf6e001tHAmoRx3jE0n5B`) to run the batched UATs and the journey.
Open decisions: **E9-6** (unit vs plan-wide setup dependency) — the User's call. The design-corrections
proposal `sprint-change-proposal-2026-12-09-epic-9-design-corrections.md` holds 9 detail rows (R1–R9) and E9-6
as R10; none applied.
Open for the user to confirm: none beyond E9-6 and the proposal.
User answers recorded: autonomy (commit + merge per Story, no push), C1 = B, C2/C3 approved, budget block lifted,
batched UAT after the reset (2026-12-09).
Agents alive: the 9.21 builder (`builder-9-21-r2`); none carried between Stories.
Next: close 9.21, build 9.23, run the epic gates, then the UAT batch and the journey.
Updated: 2026-12-09 at `baafb5dd`.

## Environment

Skill version: `bmad-leader` local copy under `.agents/skills/bmad-leader`. Agent config: `.leader.json` preset
`deepseek-balanced`, harness `opencode` (Phase split).
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
Shell and tools: zsh; BSD userland. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key.
In use: `factory-lab` at `192.168.64.50` (off now); host relay `127.0.0.1:8011`; tmux server `celestia` in the guest.
Missing tools: none known; a guest CI check-run read answers 403 (read CI from Factory records).
Shared resources: one Story builder per worktree; `factory-lab` one UAT Runner at a time; each `tests/uat/run/`
folder belongs to the run that creates it.
Factory plan window: guard `claims-stopped` at 90% on 2026-12-08; resets 2026-12-09T11:00Z; the daily budget is not
the cause. The User lifted the daily budget block and approved the batched UAT after the reset.
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
