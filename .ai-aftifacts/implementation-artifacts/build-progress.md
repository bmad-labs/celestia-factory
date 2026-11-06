# Build progress

Latest state of the BMAD build. `sprint-status.yaml` holds the authoritative per-Story status; this
file says where a new session picks up and how the work is run.

## Where the build is

- Epic 1, 2 and 3: done before this build run.
- Epic 4: all eleven Stories done and merged on `main`; retrospective at
  `epic-4-retro-2026-11-04.md`, actions `RETRO-4-01`, `-02` applied, `-03`, `-04`, `-05` open.
- Epic 5: all ten Stories done and merged, and the approved 42-clause design batch landed at
  `d4bdd32`. Retrospective at `epic-5-retro-2026-11-06.md`.
- Epic 6: 6.1, 6.2, 6.5 and 6.6 done and merged. 6.3 (retrospective at each unit's end) and 6.4
  (Delivery Manager and Review Lead restart at an Epic edge) remain, then the Epic retrospective.

## How a Story is built here

One branch per Story, `<type>/<story-slug>`. Planner, builder, verifier and three reviewers run in
separate subagent sessions; the leader approves the plan, triages findings, runs the UAT on the Tart
VM, commits and merges. Each Story's spec is `spec-<n>-<slug>.md` in this folder, with `## Verification`
holding the gate counts, the UAT table and the `## Review Triage Log`.

## Next Story

Epic 6 Story 6.3, "Retrospective at the end of each Epic". Then 6.4.

Facts that save a planning pass for 6.3:

- BMAD's retro is `bmad-retrospective`, run headless with an explicit target: `-H <N>` for a
  project-flow Epic, `-H <spec folder path>` for a quick unit (AD-6). The previous unit's retro
  document, from `factory-plan.yaml` order, is extra context.
- `_bmad/custom/bmad-retrospective.toml` carries the persistent fact that the retro matches commits by
  Factory Story id; the gate's squash-merge subject starts with that id, so the match is exact.
- The trigger is the unit's end: the last Story of the unit merged or parked. The existing claim path
  already rings the PO for the next unit's plan (Story 6.5,
  `modules/delivery/usecases/execute_request_usecase.py`); the retro trigger belongs on the same edge.
- The Retro PR holds only `epic-<N>-retro-*.md`, `specs/*/RETROSPECTIVE.md` and the retro keys in
  `sprint-status.yaml` (AD-23 Retro row, AD-11). It merges on the Review Lead's verdict, one at a time
  with Plan PRs.
- Story 6.4 consumes this: the restart happens after the last Story of the unit is merged or parked and
  before the DM claims the first Story of the next unit.

## Gates

`uv run --no-project --with ruff==0.17.3 ruff format --check`, the same with `ruff check`,
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`,
`source ~/.nvm/nvm.sh && nvm use 26 && node --test "installer/**/test_*.mjs"`. Current baseline after
Story 6.6: 5109 passed, 36 installer tests.

## UAT

Runs happen on `factory-lab`. Start with `tart-box start` (headless) or `tart-box gui` when a case
observes a rendered screen; stop with `tart-box stop` when the run ends. `cua-vm` is used only where
a pane capture, a record or a file cannot show the fact (`AGENTS.md` §15).
