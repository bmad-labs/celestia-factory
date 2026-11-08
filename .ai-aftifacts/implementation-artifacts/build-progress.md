# Build progress

Latest state of the BMAD build. `sprint-status.yaml` holds the authoritative per-Story status; this
file says where a new session picks up and how the work is run.

## Where the build is

- Epic 1, 2 and 3: done before this build run.
- Epic 4: all eleven Stories done and merged on `main`; retrospective at
  `epic-4-retro-2026-11-04.md`, actions `RETRO-4-01`, `-02` applied, `-03`, `-04`, `-05` open.
- Epic 5: all ten Stories done and merged, and the approved 42-clause design batch landed at
  `d4bdd32`. Retrospective at `epic-5-retro-2026-11-06.md`.
- Epic 7: Epic 7: 7.1–7.7 all done. Epic 7 retrospective is the next step. TC-7.5-01 live leg BLOCKED: guest LiteLLM key over budget.
- Epic 6: all six Stories done and merged at `931d1a8`. Retrospective at
  `epic-6-retro-2026-11-07.md`, verdict `accepted-with-open-items`, actions `RETRO-6-01` … `-08`
  open. `RETRO-6-01` (record reconciliation) is applied on `main`; the plan and the specs read
  their real runs.

## How a Story is built here

One branch per Story, `<type>/<story-slug>`. Planner, builder, verifier and three reviewers run in
separate subagent sessions; the leader approves the plan, triages findings, runs the UAT on the Tart
VM, commits and merges. Each Story's spec is `spec-<n>-<slug>.md` in this folder, with `## Verification`
holding the gate counts, the UAT table and the `## Review Triage Log`.

## Next Story

Epic 7, "The Factory gets better every day", in order `7.1` … `7.7`:

| Story | Title |
| --- | --- |
| 7.1 | Cost of every finished Story |
| 7.2 | The Librarian keeps the Factory Wiki |
| 7.3 | Daily review report |
| 7.4 | Agent work review from session logs |
| 7.5 | Interview Agents |
| 7.6 | Proposals the User approves |
| 7.7 | Publish the Factory Wiki to `staging` |

Start with 7.1. `RETRO-6-06` (split `ExecuteRequestUseCase`) may go first if the leader takes it as a
refactor Story; `RETRO-6-08` (reply intake) belongs to a Story before the first real review loop.

## Gates

`uv run --no-project --with ruff==0.17.3 ruff format --check`, the same with `ruff check`,
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`,
`source ~/.nvm/nvm.sh && nvm use 26 && node --test "installer/**/test_*.mjs"`. Current baseline after
Story 6.4: 5310 passed, 36 installer tests.

## UAT

Runs happen on `factory-lab`. Start with `tart-box start` (headless) or `tart-box gui` when a case
observes a rendered screen; stop with `tart-box stop` when the run ends. `cua-vm` is used only where
a pane capture, a record or a file cannot show the fact (`AGENTS.md` §15).
