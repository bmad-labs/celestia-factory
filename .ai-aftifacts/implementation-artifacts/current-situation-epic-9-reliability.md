# Epic 9 follow-up (Stories 9.15–9.20) status

Goal: close the six blockers of the 2026-12-06 journey re-run under AD-26, then prove a full journey with no
operator workaround (RETRO-9-05).

Done: all six Stories built and verified PASS on `feat/epic-9-reliability` — `9.20`, `9.19`, `9.16`,
`9.15`, `9.17`, `9.18`. `9.19` and `9.20` ran their live UATs; the other four are journey-covered. The
9.20 UAT `2026-12-07-02` proved the full ring/health/Escalation on a seeded row; 9.19's live run proved
the question block and the 8-block unsettled. The 9.19 G1/G2 registry-schema/sequence design edits still
await the User (code does not depend on them).
Journey: **PASS** — RETRO-9-05 run `2026-12-08-01` (UJ-1, UJ-2 with defects, UJ-3; no operator
workaround; max inter-record gap 9.7 min; 0 `turn.ended unsettled` in 235; `factory:release` #153).
Findings J1–J7 are quality follow-ups; a `bmad-correct-course` proposal is being drafted.
In progress: the findings proposal.
Remaining: the deferred sweep and the branch report. The branch is local (`feat/epic-9-reliability`),
not pushed or merged to `main`.
Open for the User: approve the 9.19 design edits in
`sprint-change-proposal-2026-12-07-9-19-registry-turn-fields.md` (G1 registry schema, G2 sequence diagram).
The code does not depend on them; the build proceeds and the design drift is recorded. Also confirm the
scratch-repo daily budget raise 100 → 250 USD (leader decision, needed for the UAT and journey in one day).
Branch / head: `main` at `42232b30` (clean except two pre-existing submodule pointers under
`tests/uat/run/2026-11-10-01/`). Story branch `feat/epic-9-reliability` is created after the User confirms.
Blockers: none.
Open decisions: none. The three 9.19 probes PASS and are recorded in `spec-9-19`.
Open for the user to confirm: none.
Autonomy: **granted 2026-12-06 by the User**: full autonomous commit and merge of a verified Story
branch, and Story-level push decisions. The User's decision ladder: 1. find it in the docs, 2. research a
best practice, 3. ask the User only when neither settles it. Pyramid confirmed by the User: UAT, E2E,
Integration and Unit all RUN.
**User decision 2026-12-06:** the building row opens on a new `branch.pushed` record (Option A of
`sprint-change-proposal-2026-12-06-building-row-trigger.md`). The proposal is approved at the
technical-design tier; Story 9.20 applies its 17 clauses.
**Leader decision while the User is away (open for the User to confirm):** the UAT cases and the final
journey need commits and pushes in the disposable scratch repo `bmad-labs/celestia-factory-test`
(`main` reset, `staging` = `main`). Those are test-bed actions and are performed as written. The Factory
repo `origin` is never pushed. Every other decision follows the ladder: records and design first, then
research, and only then a question; the User has left, so a question is queued, not blocking, unless the
action is irreversible outside the test bed.
Agents alive: none.
Next: run the three 9.19 probes on `factory-lab`, record the results in `spec-9-19`; plan Story 9.20.
Updated: 2026-12-06.

## Environment

Skill version: `bmad-leader` at `274ea932`.
Host: macOS on AC power, repo at `/Users/tannt/Work/GIT/Personal/Sources/celestia-factory`. Timezone `+07`.
The host must stay awake for the whole run, and online for the VM runs.
Shell and tools: zsh; BSD userland on the host. Python 3.14 through `uv`, Node 26 for the installer gate.
Credentials: never printed or copied. The guest holds its own Claude key and GitHub App key (see below).
In use: `factory-lab` at `192.168.64.50`; host relay `127.0.0.1:8011` (`cua-vm`); tmux server `celestia`
inside the guest. No other agent holds these.
Missing tools: none known on the host; CI check-run reads on the guest answer 403 (read CI from Factory
records).
Shared resources: the repo working tree — the leader, one builder at a time; `factory-lab` — the leader, one
UAT runner at a time; `tests/uat/run/<date>-<nn>/` — the run that creates it only.
VM: `tart-box status` says `factory-lab` is off; relay on; guest bridge off. Tools `cua-vm` are listed.
Guest tree sync, VM commands and UAT harness facts: AGENTS.md section 15.
