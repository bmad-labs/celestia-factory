# Build progress

Latest state of the BMAD build. `sprint-status.yaml` holds the authoritative per-Story status; this
file says where a new session picks up and how the work is run.

## Where the build is

- Epic 1, 2 and 3: done before this build run.
- Epic 4: all eleven Stories done and merged on `main`; retrospective at
  `epic-4-retro-2026-11-04.md`, actions `RETRO-4-01`, `-02` applied, `-03`, `-04`, `-05` open.
- Epic 5: all ten Stories done and merged, and the approved 42-clause design batch landed at
  `d4bdd32`. Retrospective at `epic-5-retro-2026-11-06.md`.
- Epic 6: 6.1, 6.2, 6.3, 6.5 and 6.6 done and merged. 6.4 (Delivery Manager and Review Lead restart
  at an Epic edge) is built and in review, then the Epic retrospective.

## How a Story is built here

One branch per Story, `<type>/<story-slug>`. Planner, builder, verifier and three reviewers run in
separate subagent sessions; the leader approves the plan, triages findings, runs the UAT on the Tart
VM, commits and merges. Each Story's spec is `spec-<n>-<slug>.md` in this folder, with `## Verification`
holding the gate counts, the UAT table and the `## Review Triage Log`.

## Next Story

Epic 6's retrospective, once Story 6.4 is merged. Story 6.4 is built and awaits review.

Facts that save a planning pass for 6.4:

- The restart hangs off the Retro PR merge: `ExecuteRequestUseCase._merge_retro` sends
  `EpicRestartCommand` after `_merge_pr` and on the merged short-circuit, so a replayed merge restarts.
- Both Roles end through the one shutdown order: one `restart` record with two `NOTICE` steps,
  `end_reason: epic-restart`, and `Relaunch.fresh` so the new session keeps no transcript.
- The guard reads the plan and every run state from one call; a Story of the unit that still runs holds
  the restart back, and the next merged replay asks again.
- The notice is keyed `runner:notice:epic-restart:<unit>:<role>`, so a repeated ask writes no second item.

## Gates

`uv run --no-project --with ruff==0.17.3 ruff format --check`, the same with `ruff check`,
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`,
`source ~/.nvm/nvm.sh && nvm use 26 && node --test "installer/**/test_*.mjs"`. Current baseline after
Story 6.6: 5109 passed, 36 installer tests.

## UAT

Runs happen on `factory-lab`. Start with `tart-box start` (headless) or `tart-box gui` when a case
observes a rendered screen; stop with `tart-box stop` when the run ends. `cua-vm` is used only where
a pane capture, a record or a file cannot show the fact (`AGENTS.md` §15).
