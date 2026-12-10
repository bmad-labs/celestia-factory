# Epic 9 follow-up (Stories 9.21–9.28) status

Goal: fix the 2026-12-08 journey findings (Stories 9.21–9.28), then pass RETRO-9-05 with a journey re-run
from the same reset.

**All eight Stories are built, verified and merged** into `feat/epic-9-reliability`; plus the #191 fix the UAT
found. Epic head `bad82450`. The four gates pass at that head: `ruff format --check` 1186 files, `ruff check`
clean, `pytest` **7573 passed**, `node --test` **37 pass, 0 fail**.

Done: 9.15–9.20 (earlier), 9.26 (`02b26551`, UAT S1+S3 PASS, S2 FAIL → #191), 9.27 (`13e6c270`), 9.25
(`0afcdaee`), 9.22 (`975bd35e`), 9.24 (`94987145`), 9.28 (`baafb5dd`), 9.21 (`9fd9b8e7`), 9.23 (`ca8a0a08`),
and `fix(9-26): prove a setup merge into main (#191)` (`eefc290e`) plus the merge-tail test fix (`bad82450`).
In progress: the **RETRO-9-05 journey**, run folder `tests/uat/run/2026-12-10-01/` on the guest.
Remaining: the journey verdict; then the retrospective and the epic-close correct-course batch.
Branch / head: `feat/epic-9-reliability` @ `bad82450` in the merge worktree `$TMPDIR/celestia-merge-9-26`.
`main` untouched; nothing pushed to `origin`.
Blockers: none. The plan window is clear (the court ran the 9.26 UAT successfully).
Open decisions: **E9-6** (unit vs plan-wide setup dependency). The design-corrections proposal
`sprint-change-proposal-2026-12-09-epic-9-design-corrections.md` holds R1–R9 (detail, not applied) and E9-6
as R10 (approval). The #191 finding is fixed; its design row may join the proposal.
User answers recorded: autonomy, C1 = B, C2/C3 approved, budget block lifted, batched UAT after the reset,
full autonomous mode (2026-12-09).
Agents alive: the journey runner only. VM `factory-lab` is up; the runner stops the court, the leader stops the VM.
Next: read the journey result, run the retrospective, write the epic report, and put the design proposal to the
User.
Updated: 2026-12-09 at `bad82450`.

## Environment

Skill version: `bmad-leader` local copy under `.agents/skills/bmad-leader`. Agent config: `.leader.json` preset
`deepseek-balanced`, harness `opencode` (Phase split).
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
Shell and tools: zsh; BSD userland. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key.
In use: `factory-lab` at `192.168.64.50` (up for the journey); host relay `127.0.0.1:8011`; tmux `celestia` in the guest.
Missing tools: none known; a guest CI check-run read answers 403 (read CI from Factory records).
Shared resources: one UAT/journey runner on `factory-lab`; each `tests/uat/run/` folder belongs to its run.
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
