# Correct Course — Epic 3 close-out

- Date: 2026-11-03
- Trigger: Epic 3 retrospective (`epic-3-retro-2026-11-03.md`). Confirmed design-vs-code divergences.
- Mode: Batch
- Status: **Applied 2026-11-03** with the User's approval. `AGENTS.md` §6 keeps planning-document edits with the User.
- Scope: design package and `epics.md` text only. No new AD. No code change. No schema field added or
  removed; only constraints and wording the code already enforces differently.

- User review pack: `sprint-change-proposal-2026-11-03-epic-3-close.html` (same clauses, readable in minutes)

## 1. Issue Summary

Epic 3's retro checked all 16 boxes of `epic-3-context.md:469-486` against the code. Five
design-versus-code items came out of it. Two of them make a reader expect behaviour the runner does not
have. Three are wording or constraint gaps that a Story already noticed and recorded, and that were
still open when the epic closed.

## 2. Decisions and Answers

### D1 — The `main` → `staging` sync writes two things the design claims and it does not

`modules.md:165` gives `SyncStagingCommand` two jobs with no implementation:

- "for a merged Setup PR, writes that Story's status-only `done` commit (`done_diff_only`, AD-6)";
- "lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19)".

Evidence: `done_diff_only` has one caller in the runtime, the Plan merge
(`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:160`). The handler merges and
pushes only (`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:113-133`).
`skills/factory-po/SKILL.md:302-303` already tells the PO that the setup `done` commit does not land.

Proposed replacement for that row's tail:

> OLD: "… for a merged Setup PR, writes that Story's status-only `done` commit (`done_diff_only`,
> AD-6); lists Stories hit by Blueprint drift (`blueprint_drift`, AD-19); after a clean merge sends …
> OLD continues: the `notice` … on `CF609` opens the health problem `sync:main-staging` …"

> NEW: "… merges `main` into `staging`; after a clean merge sends `WakeAgentCommand` with a `notice`
> item to `po`, whose `summary` names the old and the new `main` SHA; on `CF609` opens the health problem
> `sync:main-staging` with the conflicting paths, and the next clean sync removes it. It writes no
> `done` commit and builds no drift list: the setup Story's `done` commit is the Story merge path's
> (Epic 5), and the Blueprint drift list is Story 6.6's (`epics.md:1779`)."

`SyncStagingHandler`'s docstring is already correct
(`runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py:38-45`).

**Checked: blocks the Epic 3 close.** Registered at `deferred-work.md:110-112` and `:125-127`.

### D2 — `CF402`'s catalogue message names a grade a Plan PR does not have

`error-codes.md:30` reads "`staging` moved since the grade; rebase, then validate, review and grade
again". A Plan PR has no grade (AD-16 Plan branch). Story 3.5 registered the wording gap and left it
(`spec-3-5:286-290,306-309`). The code already says the right thing
(`execute_request_usecase.py:218-223`).

> OLD: "`staging` moved since the grade; rebase, then validate, review and grade again"
> NEW: "`staging` moved since the grade, or since a Plan PR's branch point; rebase, then validate,
> review and grade again, or record the User's answer again at the new head"

**Checked: does not block the close** (the refusal is clear; the catalogue sentence lags).

### D3 — A Plan merge should require `work_unit` in the ingress schema

`agent.request.md:36` reads "When `action` is `merge`: `pr`, `sha` required", and `_api.json:3090-3130`
encodes only that. AD-16 step 2 needs the unit to find the Decision Record, so the runner refuses a
Plan merge without it (`execute_request_usecase.py:149-150`). The command description already names the
rule (`_api.json` `agent.request.description`: "a `merge` of a Plan PR names `work_unit`"), so the
schema is the part that lies.

> OLD conditional: `{"if": {"properties": {"action": {"const": "merge"}}}, "then": {"required": ["pr", "sha"]}}`
> NEW: keep that, and add `{"if": {"properties": {"action": {"const": "merge"}}, "not": {"required":
> ["story_id"]}}, "then": {"required": ["work_unit"]}}`

Story 3.5 filed this as L13 (`spec-3-5:281-285`), still open. **Checked: does not block the close**;
the runner refuses correctly with `CF101`.

### D4 — `epics.md:1127` says the Plan PR body "starts with" the read-back

Every Agent body opens with `**[<display name> · <Role>]**`
(`designs/04-egress-api/github.md:21`), and the runner follows that rule
(`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:77-79`). The read-back starts on
the second block. Story 3.5 recorded the wording and followed the header rule
(`spec-3-5:291-293`).

> OLD: "its body starts with the read-back, one gap list, and the always-review areas"
> NEW: "after the Agent header, its body opens with the read-back: what the PO understood, one gap
> list, and the always-review areas"

**Checked: does not block the close.**

### D5 — `touches` has no `minItems`, so overlap ordering passes trivially

Gap G15 (`epic-3-context.md:435`). `factory-plan.schema.json:85-91` gives `touches` no `minItems`, so a
Story with `touches: []` satisfies AD-20's overlap rule. Epic 3 context asks for `"minItems": 1` and a
sentence on what a docs-only Story declares.

> OLD: `"touches": {"type": "array", "items": {"type": "string", "minLength": 1}}`
> NEW: `"touches": {"type": "array", "minItems": 1, "items": {"type": "string", "minLength": 1}}`, plus
> one line in `shared-domain.md` or `06-data-modeling/README.md`: a docs-only Story declares the file it
> writes, never an empty list.

**Checked: does not block the close**, but Story 4.2's claim ordering reads this rule.

## 3. Files to Change

Hand-authored sources:

- `designs/01-project-structure/modules.md` — the `SyncStagingCommand` row (D1).
- `designs/01-project-structure/error-codes.md` — the `CF402` message (D2).
- `designs/03-ingress-api/_api.json` — the `agent.request` conditional (D3).
- `designs/06-data-modeling/factory-plan.schema.json` — `touches.minItems` (D5).
- `designs/01-project-structure/shared-domain.md` or `designs/06-data-modeling/README.md` — one line on
  an empty `touches` (D5).
- `epics.md` — the Story 3.5 body wording (D4).

Generated, to re-run after the sources: `designs/03-ingress-api/rpc/agent.request.md`,
`agent.request.schema.json`, `openrpc.json` (`tools/render_api.py`); the record docs
(`tools/render_records.py`); `runtime/celestia/shared/domain/rules/agent_command_catalog.py`
(`tools/render_agent_commands.py`); the shipped schema copy
`runtime/celestia/shared/files/repositories/schemas/06-data-modeling/factory-plan.schema.json`.

## 4. Not a Design Change

`epic-3-context.md:483` — the DoD box requiring the `holdouts/` read deny `CF203` — is wrong, not the
code. Story 3.7's own testable statement gives that rule to Epic 4 Story 4.6
(`epic-3-context.md:165`), and `epics.md:1183` agrees. The box can be corrected in the implementation
artifact without a planning change; the retro action item RETRO-3-02 owns it.

Also corrected in an implementation artifact, not here: `epic-3-context.md:358` says a Plan PR whose
head SHA is not the request's answers `CF402` and is checked last. AD-16 step 1 says `CF101` and checks
it first (`ARCHITECTURE-SPINE.md:457-459`); the code follows the spine. RETRO-3-06 owns it.

## 5. Check Results at Proposal Time

- `tools/render_api.py` and `tools/render_records.py` in a copy: no diff against the committed tree.
- `tools/check_api.py`: `methods 44, negative cases 269, problems 0`.
- `tools/render_agent_commands.py --check`, `tools/render_record_catalog.py --check`: exit `0`.
- `ruff format --check` 825 files, `ruff check` clean, `pytest` 2840 passed, installer 36 pass.

## 6. Not Applied

Nothing in this file has been written to `designs/`, `epics.md` or the spine. The User approves the
list; the leader routes it.
