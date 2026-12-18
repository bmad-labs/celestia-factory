# Sprint Change Proposal — `main_branch` setting

Status: approved by the User in the frozen intent of `.ai-aftifacts/implementation-artifacts/spec-main-branch-setting.md` ("Decision (design docs)"). Applied with the code change.

**Issue.** The Factory hardcodes `main`. A product whose release line is another branch, with `main` owned by other people, cannot run the Factory without moving `main`.

**Change.** A `factory.toml` key `main_branch` (default `"main"`) names the branch that plays the role of `main`. `staging`, `factory/state` and every Factory branch prefix keep their names. The User still merges releases into that branch by hand (NFR-4.1). `allow_main_merge` [POST-MVP] does not change.

| Id | File | OLD → NEW | Tier |
| --- | --- | --- | --- |
| M1 | `architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md`, `## Invariants & Rules` | NEW first line: `main` in every AD is the branch that `main_branch` names | architecture (User-approved in the spec) |
| M2 | `designs/01-project-structure/configuration.md`, `factory.toml` table | NEW row `main_branch`: type, default, users, `CF608` refusals | design-contract |
| M3 | `designs/06-data-modeling/factory-config.schema.json` and `factory-config.example.toml` | NEW property `main_branch` (string); the shipped schema copy must equal it | design-contract |

Not changed: the PRD, `epics.md`, error codes (a bad name is `CF608`; a branch absent on origin keeps the existing `CF604` text with the configured name).
