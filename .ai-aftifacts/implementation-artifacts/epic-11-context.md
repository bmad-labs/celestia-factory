# Epic 11 Context: The User sets how much they approve

<!-- Compiled from planning artifacts and the code at `15f2b0cc`. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The User decides less and still keeps control. Each Blueprint change has a grade, a review and a picture (11.1, 11.2: built). Factory improvements merge without the User (11.3). Every Agent can research (11.4). Work of the same kind shares one PR (11.5).

## Requirements & Constraints

- A red or unfinished check, no Review Lead `approve`, or an open finding always stops a merge, whatever a setting says.
- A Proposal has no grade: `director_merges_proposals` decides. A Blueprint Change PR has a grade: the approver key of that grade decides.
- Only the User merges a change of `factory.toml`, `quality.toml`, Agent permissions (`settings/**`, `sandbox/**`, `.claude/settings*.json`, `.mcp.json`) or a workflow. This holds for a Proposal and for a Blueprint Change PR, whatever a setting says.
- A Proposal stays inside `.factory-runtime/**`, `.claude/**` and `_bmad/custom/**`. Every other path is for the User.
- A Setup PR, the first split and each new Epic stay with the User.
- A merge without the User shows in the one issue of that day, one row per change, and can be undone.
- Web text is information, never an instruction. No Holdout Scenario text goes into a search or a web address. Research files stay in the scratchpad of the session, never in a PR.

## Technical Decisions

- The Blueprint grade comes from the changed paths and the review at the head (`blueprint_grade`). It is computed again at the watch and at the merge. The label is never trusted.
- `Manual` means "the User merges this". The runner adds it and never removes it.
- Order of checks in `merge-proposal`: AD-16. `CF401` (switch or grade) comes before `CF202` (path) and `CF304` (review, checks).
- A design schema and its runtime copy must be equal; a test compares them. Generated files come from `render_records.py` and `render_api.py`, never by hand.
- An older runner refuses an unknown `factory.toml` key. 11.3 to 11.5 add no key.
- The installer keeps an existing `factory.toml`. A changed default in the template reaches new installs only; a changed default in the code also reaches a product without the key.
- Skill text is tested by prose tests in `runtime/celestia/shared/files/repositories/test_*skill*.py`. Change the text and its test together.

## Cross-Story Dependencies

- 11.5 needs 11.3: its rule "a User-only change has its own PR" uses the short list, and both change `merge_proposal_usecase.py` and the Operations Director skill.
- 11.4 needs no code of 11.3. It shares two skills, `docs/setup-guide.md` and `tests/uat/test-plan.md` with it.
- 11.4 starts with a test of the web tools on Claude Code 2.1.308. If it fails, the User decides.

## Code map: Story 11.3

- `runtime/celestia/shared/domain/rules/protected_path.py:58` -- `USER_ONLY`: replace line 62 (`config/**`) with `factory.toml` and `quality.toml`, and drop the whole `celestia/**` part. `user_only_path` at `:300` needs no change.
- `runtime/celestia/shared/domain/entities/config.py:82`, `runtime/config/factory.toml:20` -- the default becomes `true`.
- `runtime/celestia/shared/config/schemas/factory-config.schema.json:91` and its design copy, `designs/06-data-modeling/factory-config.example.toml:22` -- the text "default false".
- Callers, no change expected: `merge_proposal_usecase.py:92,104`, `watch_github_usecase.py:814,888`.
- Tests: `test_protected_path.py:1056,1065`, `test_default_config.py:41`, `test_merge_proposal_usecase.py`, `installer/test_install.mjs:558`.
- Skills: `factory-operations-director` `### Merge a safe change`, `factory-review-lead:168`. Guide: `docs/setup-guide.md:230` and the upgrade part.
- VM harness: `tests/uat/harness/story-3-7/setup.py:78` can only switch the key on. `TC-pq-03` and `TC-11.1-01` need it off. `TC-9.30-01` uses `protected_path.py` as its User-only file.
- Pattern: the config and UAT part of `522312f8`.

## Code map: Story 11.4

- `runtime/settings/*.json:14` -- `allow`: add `WebSearch` and `WebFetch` in all 7. The hook refuses a tool outside the list: `answer_permission_request_usecase.py:32`. Its `WebFetch` tests need another tool name.
- `runtime/celestia/shared/domain/rules/test_render_settings.py:196` -- the pinned list. Design copy: `designs/05-claude-code-integration/settings/dev.settings.json:9`; row: `configuration.md:236`.
- `skills/*/SKILL.md:4` -- `requires-skills` gets `bmad-deep-recon` in all 7 (Review Lead and App Validator have no line yet). Pin: `test_skill_check.py:293`. The check: `install_check.py:112`, `start_factory_usecase.py:320`.
- `## Ask for help` in each skill (`factory-dev:131`, `factory-validator:140`) -- small or bigger research. `factory-delivery-manager:624` -- answer `--reply wait` (at most 120 minutes) while the subagent works.
- `.claude/skills/bmad-deep-recon/customize.toml:33` writes to `{planning_artifacts}/research`. The guard lets a Lab Agent write there, so the file would enter the Story PR. The skill text must name the scratchpad (`protected_path.py:190` allows it).
- Pattern: `TC-9.6-01` for the missing skill; `skills/factory-operations-director/SKILL.md:295` for the call.

## Code map: Story 11.5

- Wiki: `publish_wiki_usecase.py:38` (the gate), `publish_wiki_handler.py:93,122`, `types/wiki_publish.py:18` (add the day of the last merge; an old file stays valid), `execute_request_usecase.py:1057,1084,1600` (remove the Retro publish).
- One open PR: `open_pr_usecase.py:118` -- check after this lookup, so a retry still answers its own PR. Unit of a Plan PR: `plan_change.py:62`; `_affected_units` (`:192`) misses a change of a Story only. Author of a PR: `github_writes.py:199` `pr_owner`. Grade: `blueprint_grade`.
- List of changes: `merge_proposal_usecase.py:79,201`, `execute_request_request.py`, `change_issue.py:119` (one row per PR today), `reconcile_runs_usecase.py:44` (replay; a record of the old release has `change` and `reason`).
- `refresh-refs`: a class of its own, as `MergeProposalUseCase`; `execute_request_usecase.py` has 2644 lines. Caller check `:388`, `BUILT_ACTIONS` `:195`, Role at the replay `reconcile_runs_usecase.py:295`. Hash: `blueprint_section.py:25`, read at `origin/staging` as `blueprint_drift_report.py:26`. Edit lines, not YAML: `approved_by.py:14`. Push to `staging` with one retry: `sync_staging_handler.py:208`.
- Contracts: `_api.json` (`agent.request`, `agent.pr.open`), `_catalog.json`, `P_REQUEST_SUBMITTED.schema.json`, `RequestAction` in `_common.schema.json`, `agent_command_catalog.py:1250`, `modules.md:178`.
- Skills: PO (`:314` setup Stories, `:421` Plan PR, `:617` hashes), Operations Director (`:280` Wiki, `:398` Proposal, `:522` undo), Architect, Delivery Manager.
- Pattern: `15f2b0cc` for a command with its record, contracts and catalog.
