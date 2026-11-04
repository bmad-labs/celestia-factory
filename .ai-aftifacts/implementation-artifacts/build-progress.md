# Build progress

Latest state of the BMAD build. `sprint-status.yaml` holds the authoritative per-Story status; this
file says where a new session picks up and how the work is run.

## Where the build is

- Epic 1, 2 and 3: done before this build run.
- Epic 4: all eleven Stories done and merged on `main`; retrospective at
  `epic-4-retro-2026-11-04.md`, actions `RETRO-4-01`, `-02` applied, `-03`, `-04`, `-05` open.
- Epic 5: Stories 5.1 (Quality Contract in CI), 5.2 (Review Lead reviews each PR), 5.3 (one
  verdict, one inline comment per finding) and 5.4 (the DM settles review comments) done and merged.
  Stories 5.5 to 5.10 are `backlog`.

## How a Story is built here

One branch per Story, `<type>/<story-slug>`. Planner, builder, verifier and three reviewers run in
separate subagent sessions; the leader approves the plan, triages findings, runs the UAT on the Tart
VM, commits and merges. Each Story's spec is `spec-<n>-<slug>.md` in this folder, with `## Verification`
holding the gate counts and the UAT table.

## Next Story

Epic 5 Story 5.5, "Rescue after five Review Cycles"
(`.ai-aftifacts/planning-artifacts/epics.md`). The Review Cycle counter already spends on
`reviewing -> claimed` (`run.py:REVIEW_CYCLE_MOVES`); Story 5.5 decides what the fifth cycle does and who
is told. Read its AC, the Epic 5 design pages, and the `deferred-work.md` entries that name Story 5.5.

## Gates

`uv run --no-project --with ruff==0.17.3 ruff format --check`, the same with `ruff check`,
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`,
`node --test "installer/**/test_*.mjs"`. Current baseline: 4054 passed, 36 installer tests.

## UAT

Runs happen on `factory-lab`. Start with `tart-box start` (headless) or `tart-box gui` when a case
observes a rendered screen; stop with `tart-box stop` when the run ends. `cua-vm` is used only where
a pane capture, a record or a file cannot show the fact (`AGENTS.md` §15).
