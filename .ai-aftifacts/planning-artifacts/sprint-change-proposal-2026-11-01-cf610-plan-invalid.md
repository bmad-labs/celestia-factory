# Sprint Change Proposal — `CF610 PLAN_INVALID`

- Date: 2026-11-01
- Trigger: Story 3.1 needs one code for a plan that breaks a rule
- Approved by the User in session 2026-11-01; the row is applied
- Scope: Minor (one error-catalogue row)

## 1. Issue Summary

Story 3.1 reads `.ai-aftifacts/implementation-artifacts/factory-plan.yaml` and must refuse a plan that
breaks a rule: a duplicate id, a `depends_on` naming no Story or coming after it, a cycle, an id or unit
that does not match its flow, an ambiguous spec file, or a schema violation. The error catalogue named no
code for that. `CF101 INPUT_INVALID` covers a caller's field, not a file in the repo. `CF608 CONFIG_INVALID`
covers `factory.toml` settings and Profiles, not the plan.

## 2. Impact Analysis

- **Design:** one row in `designs/01-project-structure/error-codes.md`, after `CF609`.
- **Epic 3, Story 3.1:** the unit test for each invalid plan asserts `CF610`.
- **Later consumers:** Story 3.6 `SyncBoardCommand` raises the same code when the plan it reads is invalid.
- **PRD, spine, schema:** no change. `CF<NNN>` numbering is D7; `6xx` is the runner and start group.

## 3. Recommended Approach

Add `CF610 PLAN_INVALID`, status `refused`, one sentence that names the problem. No rename, no other row
touched.

## 4. Detailed Change Proposal

`designs/01-project-structure/error-codes.md`, after `CF609`:

```
| refused | CF610 | `PLAN_INVALID` | `factory-plan.yaml` breaks a rule: a duplicate Story or work-unit id, a `depends_on` that names no Story, a dependency cycle, a Story the plan lists before its dependency, a Story whose id or unit does not match its flow, an ambiguous spec file, or a schema violation; the message names the Story id, the cycle, or the JSON path; fix the plan in a Plan PR and read it again | runner plan read, `SyncBoardCommand` |
```

## 5. Implementation Handoff

- **Scope:** Minor. The row is applied; the runner code uses `ErrorCode.PLAN_INVALID` and appends the
  member in `runtime/celestia/utils/error_codes.py`.
- **Success:** an invalid plan fails the read with `CF610` and a message naming the problem; the suite
  covers every refusal path.
