# Correct Course — Story 5.7 the PR `title` in `read_pr`

- Date: 2026-11-05
- Trigger: Story 5.7 design. The merge's squash subject is `<Factory Story id>: <PR title> (#<n>)`
  (`epics.md:1606`), and `read_pr` asks GitHub for no title, so the subject cannot be built.
- Mode: Detail change (one field added to an existing row and its type). Approved by the Leader on
  2026-11-05 under the User's delegation for an additive field of an existing row; no User approval is needed.
- Status: Approved and applied 2026-11-05
- Scope: One row of `designs/04-egress-api/github.md` and one type. No new code, no new error code, no
  schema, no `epics.md` change, no field removed or renamed.

## 1. Issue Summary

`04-egress-api/github.md:30` reads:

> | Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName` |
> gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `headRefName`, `baseRefName`, `state`,
> `mergedAt` | — |

The boundary is fixed by `epics.md:1606`: "squash-merges with `--match-head-commit` and the subject
`<Factory Story id>: <PR title> (#<n>)`". The subject is the only place the PR's own title reaches a commit,
and the retrospective matches commits by the Story id in that subject (`ARCHITECTURE-SPINE.md:240`). A read
that cannot answer `title` leaves the AC unbuildable, and `shared/domain/types/github_objects.py:26-38`
(`PullRequestState`) has no field for it.

## 2. Decision

Add `title` to the one read and to the one type. Additive only: no field is removed or renamed, and every
existing caller keeps its arguments and its answer.

Change the row to:

> | Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title` |
> gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `headRefName`, `baseRefName`, `state`,
> `mergedAt`, `title` | — |

Change the Field sources row (`github.md:68`) to:

> | Merge | `--subject` | `<Factory Story id>: <PR title> (#<n>)`, built from `read_pr`'s `title` | the
> retrospective matches commits by Story id; a Setup PR is merged by the User, so its title starts with that id
> and becomes the squash subject |

## 3. Files Changed

Hand-authored:

- `designs/04-egress-api/github.md:30` — the `--json` list and the Reads column gain `title`.
- `designs/04-egress-api/github.md:68` — the `--subject` row names where the title comes from.

With the design, in the same change, not here:

- `runtime/celestia/shared/domain/types/github_objects.py:26-38` — `PullRequestState.title: str`.
- `runtime/celestia/shared/api/impl/github_gh_api.py:186-205` — the read passes `title` through.

## 4. Not Applied

- No other row of the commands table changes, and no other caller of `read_pr` asks for the field.
- `03-ingress-api` and every record schema are untouched: the title lives only in the merge's argv, never in a
  record.
