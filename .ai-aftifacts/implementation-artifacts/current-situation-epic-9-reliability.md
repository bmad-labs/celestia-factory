# Epic 9 follow-up (Stories 9.21–9.28) status

Goal: fix the 2026-12-08 journey findings (Stories 9.21–9.28, proposal
`sprint-change-proposal-2026-12-08-journey-findings.md`, approved D1–D9 and `session_restart_cap`), then pass
RETRO-9-05 with a journey re-run from the same reset.
Done: 9.15–9.20 (D9).
In progress: pre-build probes on `factory-lab`; plan for 9.26.
Remaining: 9.26, 9.27, 9.21, 9.23, 9.28, 9.22, 9.24, 9.25 (in this order), then the journey gate.
Branch / head: `feat/epic-9-reliability` @ `c3955cc1`. Each Story builds on `story/<id>` cut from it and
merges back into it. `main` is not touched; nothing is pushed to `origin`.
Blockers: none.
Open decisions: none.
Open for the user to confirm: none.
User answers recorded 2026-12-08 (this leader session): autonomy — commit each verified Story, merge its
branch into `feat/epic-9-reliability`, start the next Story without asking (no push to `origin`, no `main`);
the scratch-repo reset for the journey run still needs the User's OK each time.
Earlier recorded answers (2026-12-08, previous leader session): all four pyramid levels RUN; UAT may
reset/push/close/merge in the scratch repo `bmad-labs/celestia-factory-test` only.
Agents alive: none between rounds; see the leader's report.
Next: approve the 9.26 plan, then build 9.26.
Updated: 2026-12-08 at `c3955cc1`.

## Environment

Skill version: `bmad-leader` local copy under `.agents/skills/bmad-leader`. Agent config: `.leader.json` preset
`deepseek-balanced`, harness `opencode` (Phase split).
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
The host must stay awake for the whole run, and online for the VM runs.
Shell and tools: zsh; BSD userland on the host. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key (see below).
In use: `factory-lab` at `192.168.64.50`; host relay `127.0.0.1:8011` (`cua-vm`); tmux server `celestia`
inside the guest. No other agent holds these.
Missing tools: none known on the host; CI check-run reads on the guest answer 403 (read CI from Factory
records).
Shared resources: the repo working tree — the leader, one builder at a time; `factory-lab` — one VM user at a
time (probe agent, then one UAT runner); `tests/uat/run/<date>-<nn>/` — the run that creates it only.
VM: `tart-box status` said `factory-lab` is running when this session started (left over from the previous
run); the leader uses it for probes, then stops it. Guest `~/celestia-factory` is a rsync copy with no `.git`.
Guest Claude Code 2.1.308 answers `loggedIn: true` in the GUI session (`launchctl asuser 501`).
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
Zsh: never put `==` at the start of a word in an `echo`; pass ssh options through a helper script.
