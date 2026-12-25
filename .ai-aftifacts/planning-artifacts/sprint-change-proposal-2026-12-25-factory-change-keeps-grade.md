# Sprint change proposal: a change of the Factory keeps a graded Story valid

Date: 2026-12-25. Status: waits for the approval of the User for the document edits. The document edits are not applied. Scope: minor.

## 1. Issue

`staging` holds the Factory's own files beside the product. An update of the Factory moves `staging`, and AD-16 then answers `stale-base` for each graded Story PR. The Story is tested, reviewed, graded and approved again, but no product file changed.

## 2. Change

A move of `staging` that changed only `.factory-runtime/`, `.claude/` or `_bmad/custom/` is not `stale-base`. `.factory-runtime/config/` still is: it holds the commands of the Quality Contract. The rule reads a moved file as one deleted and one added file, so a product file that moved into a Factory folder still counts.

## 3. Impact

PRD: none.

| Artifact | Change |
| --- | --- |
| Spine AD-16 | one new sentence |
| `01-project-structure/shared-domain.md` | the `staging_move_offender` row gets the same sentence |
| `04-egress-api/git.md` | the `Diff checks` row: `git diff -U0 --no-renames <graded> <head>` |
| `epics.md`, the `staging` moved criterion of the merge Story | names a Factory change as harmless |

New sentence in AD-16, before "A move that brings a product file":

> A move that changed only the Factory's own folders (`.factory-runtime/`, `.claude/`, `_bmad/custom/`) is not `stale-base` for any PR; `.factory-runtime/config/` is the exception, because it holds the commands of the Quality Contract.

`epics.md`, new text of the criterion:

> **When** the move changed more than other Stories' `done` lines, `factory_wiki_path` or the Factory's own folders without `.factory-runtime/config/` (`staging_move_harmless`)

## 4. Limits

`factory-quality` runs its program from `.factory-runtime/celestia/`. A Story that passed with the old program stays valid after an update of that program.

A moved file now counts as deleted and added lines in the size of a Story in its cost record.

## 5. Handoff

Developer. Done when all tests pass and the design checks report no new problem.
