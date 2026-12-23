# Sprint Change Proposal — configurable product layout

Status: approved by the User in the frozen intent of `.ai-aftifacts/implementation-artifacts/spec-configurable-layout.md` ("Approach", "Decisions (User, 2026-12-23)"). Applied with the code change.

**Issue.** The Factory hard-codes the product layout: the three BMAD artifact folders, the holdouts folder and the Blueprint part folders. A product whose BMAD config writes to `.ai-artifacts/`, or whose technical design sits in `docs/designs/`, cannot start; past the start, its holdouts are not guarded and its Plan PRs are refused `CF412`.

**Change.** A `factory.toml` `[layout]` table holds the three artifact folders, the holdouts folder, one repo-relative glob list per Blueprint part, and the BMAD and Factory file names (`[layout.files]`). The defaults are today's layout. One domain value, `ProductLayout`, owns it; the Protected Blueprint globs, the holdout guards, the Plan and Retro rows, the plan read, the settings templates (`{{holdouts}}`) and the Role skills (`CELESTIA_*` session variables) read from it. `celestia start [blueprint path]`: the path is optional and, when given, replaces the planning folder as the base of the default part globs for that start's check only. The installer seeds the three folders from `_bmad/config.toml` on a new install.

| Id | File | OLD → NEW | Tier |
| --- | --- | --- | --- |
| L1 | `architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md`, `## Invariants & Rules`, AD-6, AD-9, AD-10, AD-23 | NEW invariant: the product layout is a setting. AD-6 table paths are the `[layout]` defaults. AD-9 Blueprint globs = the `[layout]` part globs plus `<holdouts>/**`. AD-10 holdouts folder, deny rule and tripwire read `[layout]`. AD-23 Plan, Retro and Blueprint Change paths are the `[layout]` defaults | architecture (User-approved in the spec) |
| L2 | `designs/01-project-structure/configuration.md` | NEW `[layout]` table and its `CF608` refusals; NEW `CELESTIA_*` session variables; the hook reads `[layout]`; the deny rule names `<holdouts>` | design-contract |
| L3 | `designs/01-project-structure/shared-domain.md` | NEW `ProductLayout`; `protected_path`, `holdout_path`, `blueprint_parts`, `BlueprintRepository` take the layout | design-contract |
| L4 | `designs/06-data-modeling/factory-config.schema.json`, `factory-config.example.toml` | NEW `layout` object; the shipped schema copy equals it | design-contract |
| L5 | `designs/06-data-modeling/factory-plan.schema.json` | `blueprint_refs[].doc` drops the literal `pattern`; the plan read checks the ref against the Protected Blueprint globs (`CF610`) | design-contract |
| L6 | `designs/03-ingress-api/_api.json` `control.start`, re-rendered | NEW optional `product_path`; `blueprint_path` optional; one of the two is required | design-contract |
| L7 | `designs/01-project-structure/error-codes.md` `CF610`; `03-ingress-api/user-control.md`; `04-egress-api/macos-host.md`; `05-claude-code-integration/README.md` | `CF610` names a Blueprint ref outside the layout; `celestia start [blueprint path]`; the CLI sends `product_path`; the `{{holdouts}}` placeholder | design-contract |

A changed folder moves no file: the PR that changes `[layout]` moves the files too, or the old folder loses its guards.

Not changed: the PRD, `epics.md`, Factory branch names, record stream names, timings and `.factory-runtime/` paths.
