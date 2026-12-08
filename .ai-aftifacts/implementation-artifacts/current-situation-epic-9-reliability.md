# Epic 9 follow-up (Stories 9.21–9.28) status

Goal: fix the 2026-12-08 journey findings (Stories 9.21–9.28), then pass RETRO-9-05 with a journey re-run
from the same reset.
Done: 9.15–9.20 (D9). **9.26 built and merged** into `feat/epic-9-reliability` (`02b26551`); code head
`d57c3452`, gates 7222 passed, four review rounds, UAT attempt 1 NOT RUN (plan guard at 90%), attempt 2 running
on `factory-lab`, run folder `tests/uat/run/2026-12-09-01/`.
In progress: 9.27 gates + review (`0caf001f`, branch `story/9-27-no-agent-waits-on-a-permission-prompt`).
Remaining: 9.27, 9.21, 9.23, 9.28, 9.22, 9.24, 9.25 (this order), then the batched UAT pass and the journey.
Branch / head: `feat/epic-9-reliability` @ `df05a1ca` (merge worktree
`$TMPDIR/celestia-merge-9-26` holds it; the main checkout is on the 9.27 Story branch). `main` untouched;
nothing pushed to `origin`.
Blockers: none. The User lifted the plan-budget block on 2026-12-09 and allows unlimited budget.
Open decisions: none.
Open for the user to confirm: none.
User answers recorded: autonomy — commit each verified Story and merge it into `feat/epic-9-reliability`
without asking (no push, no `main`), 2026-12-08; C1 = option B (ring the sender once), 2026-12-08; C2/C3 design
rows approved, 2026-12-08; scratch-repo reset approved per UAT run; budget block lifted, 2026-12-09.
Agents alive: see the leader's report; none carried between Stories.
Next: close 9.27 (gates, review, fix rounds), then build 9.21 from its approved plan.
Updated: 2026-12-09 at `df05a1ca`.

## Environment

Skill version: `bmad-leader` local copy under `.agents/skills/bmad-leader`. Agent config: `.leader.json` preset
`deepseek-balanced`, harness `opencode` (Phase split).
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
Shell and tools: zsh; BSD userland on the host. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key.
In use: `factory-lab` at `192.168.64.50`; host relay `127.0.0.1:8011` (`cua-vm`); tmux server `celestia`
inside the guest. One VM user at a time.
Missing tools: none known; a guest CI check-run read answers 403 (read CI from Factory records).
Shared resources: the main working tree — one Story builder at a time; a per-Story worktree where the leader
merged 9.26; `factory-lab` — one UAT Runner at a time; `tests/uat/run/<date>-<nn>/` — the run that creates it.
The Factory's Claude plan window: guard `claims-stopped` at 90% on 2026-12-08; the User lifted it 2026-12-09.
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
Zsh: never put `==` at the start of a word in an `echo`; pass ssh options through a helper script.
