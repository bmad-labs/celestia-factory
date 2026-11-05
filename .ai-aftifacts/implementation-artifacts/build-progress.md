# Build progress

Latest state of the BMAD build. `sprint-status.yaml` holds the authoritative per-Story status; this
file says where a new session picks up and how the work is run.

## Where the build is

- Epic 1, 2 and 3: done before this build run.
- Epic 4: all eleven Stories done and merged on `main`; retrospective at
  `epic-4-retro-2026-11-04.md`, actions `RETRO-4-01`, `-02` applied, `-03`, `-04`, `-05` open.
- Epic 5: all ten Stories done and merged, and the approved 42-clause design batch landed at
  `d4bdd32`. The Epic is ready for its retrospective.

## How a Story is built here

One branch per Story, `<type>/<story-slug>`. Planner, builder, verifier and three reviewers run in
separate subagent sessions; the leader approves the plan, triages findings, runs the UAT on the Tart
VM, commits and merges. Each Story's spec is `spec-<n>-<slug>.md` in this folder, with `## Verification`
holding the gate counts and the UAT table.

## Next Story

Epic 6 Story 6.6, "Blueprint changes flag the Stories they affect". 6.1, 6.2 and 6.5 are merged;
6.3 and 6.4 (the retrospective and the Epic restart) remain after it. The Epic 5 retrospective is at
`epic-5-retro-2026-11-06.md` with six actions, three carried from Epic 4.

Facts gathered for 6.6 that save a planning pass:

- A `blueprint_refs` entry is `{doc, anchor, sha256}` and the PO's rule (`skills/factory-po/SKILL.md:147-148`)
  fixes the hash: "anchor is the heading's GitHub slug, without the `#`. `sha256` is 64 lowercase hex
  characters over that section's text." The section text runs from the heading through the line before the
  next heading of the same or higher level; that is the rule a pure `blueprint_drift` must implement.
- The sync hook is `modules/delivery/commands/handlers/sync_staging_handler.py`: after a clean merge it
  already writes one `notice` to the PO (`:132-155`). The drift list belongs on that path, against the new
  `staging` tip.
- `shared/domain/rules/health_digest.py:139` `dependency_changed()` answers `()`; the `depends_on` half of
  AC 4 needs a stored "last plan" to compare against, and no file holds one yet.
- The Bronze `stale-blueprint` grade is an override in the Story grade path, not a risk flag: AC says
  Bronze, and a flag would only reach Silver.

Remaining Epic 6 Stories, in build order: 6.6, then 6.3 (retrospective on the last Story's merge or park,
Retro PR with only the retro files, merges on the Review Lead's verdict), then 6.4 (Epic restart: the DM
and the Review Lead write `scope: epic` Handover Notes, final save, `end_reason: epic-restart`, new
sessions read their own note; the runner already sends `EpicRestartCommand`).

## Gates

`uv run --no-project --with ruff==0.17.3 ruff format --check`, the same with `ruff check`,
`uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest`,
`node --test "installer/**/test_*.mjs"`. Current baseline: 4934 passed, 36 installer tests.

## UAT

Runs happen on `factory-lab`. Start with `tart-box start` (headless) or `tart-box gui` when a case
observes a rendered screen; stop with `tart-box stop` when the run ends. `cua-vm` is used only where
a pane capture, a record or a file cannot show the fact (`AGENTS.md` §15).
