# Correct Course — Story 5.6 `grade` row in `error-codes.md`

- Date: 2026-11-05
- Trigger: Story 5.6 design. `CF304`'s `grade` entry names CI, but FR-33 makes a failing check a Bronze grade, so reading CI as a refusal would make Bronze unreachable.
- Mode: Detail change (one clause of an existing row). Approved by the Leader on 2026-11-05 under the User's delegation for wording of an existing row; no User approval is needed.
- Status: Approved; not yet applied
- Scope: One row of `designs/01-project-structure/error-codes.md`. No new code, no new error code, no schema, no `epics.md` change.

## 1. Issue Summary

`01-project-structure/error-codes.md:28` reads:

> `CF304` | `REVIEW_NOT_READY` | CI and the App Validator have not passed at this SHA | `celestia run set reviewing`, `celestia review verdict`, `grade`

The boundary is fixed by `prd.md:281` ("**Bronze — not mergeable.** Any check fails") and `epics.md:1591-1592` ("**Given** any check fails … **Then** the grade is Bronze"). Story 5.6 therefore grades Bronze on a failing check, and `grade` cannot also refuse it with `CF304`. The two clauses contradict each other: the row's message describes a refusal the grade must not make.

## 2. Decision

`grade` raises `CF304` when the SHA has no verdict or its verdict is not `approve`, and answers Bronze when a check fails.

Change the row to:

> | refused | CF304 | `REVIEW_NOT_READY` | The Review Lead has not approved at this SHA; CI and the App Validator must also have passed | `celestia run set reviewing`, `celestia review verdict`, `grade` |

The message keeps the name `REVIEW_NOT_READY` and the row's group. `run set reviewing` and `review verdict` keep their CI meaning unchanged; only the `grade` clause moves from CI to the verdict.

## 3. Files Changed

Hand-authored:

- `designs/01-project-structure/error-codes.md:28` — the message clause above.

## 4. Not Applied

- No other row of the table changes.
- `runtime/celestia/utils/error_codes.py:82-86` already holds the message this row renders; it is edited with the design, in the same change, not here.
