# Sprint Change Proposal — verdict comment id

- Date: 2026-11-05
- Status: Applied, 2026-11-05
- Trigger: Story 5.4 (`.ai-aftifacts/implementation-artifacts/spec-5-4-the-delivery-manager-settles-review-comments.md`)
- Mode: Batch
- Scope: Minor
- Owning Story: 5.4 — The Delivery Manager settles review comments
- tier: technical design contract — approved by the User 2026-11-05

## 1. Issue Summary

`epics.md:1549` requires the Delivery Manager to reply in a finding's own thread
(`celestia comment` with `in_reply_to`). No document gives the DM that thread id.

- `02-factory-records/P_VERDICT.schema.json:32-72` fixes `findings[]` to `n`, `path`, `line`,
  `severity`, `cites`, `text`. `additionalProperties: false` at `:71` refuses any other field.
- `02-factory-records/review.verdict.md:31-37` holds the matching rows. Only `review_url` names a
  GitHub object, and that is the review, not one comment.
- An Agent cannot read GitHub. `runtime/celestia/shared/domain/rules/session_environment.py:36-40`
  drops every secret-looking name, and `render_settings.py:60-67` denies `secrets/` to every Role
  but the App Validator. So no Agent can list a PR's review comments.

The id exists while the Review Lead posts the review: `04-egress-api/github.md:31` posts one review
with one inline comment per finding, and the answer carries each comment `id`. Story 5.3 already
reads those comments after the post and discards the id. The record is the only carrier the DM can
read.

## 2. Impact Analysis

- **Epic 5:** Story 5.4 only. Story 5.6 reads `verdict` findings and ignores the new field.
- **Story 5.4:** AC 2 gains its carrier. No acceptance criterion changes.
- **PRD and spine:** no change. FR-10 already asks for one reply per finding.
- **Intent:** no change.
- **Records:** `P_VERDICT` gains one optional field. Every existing verdict file stays valid.
- **Ingress API:** no change. `agent.comment` already takes `in_reply_to`
  (`03-ingress-api/rpc/agent.comment.md:23`).
- **Code:** no change in this batch. Story 5.4 fills the field.

## 3. Recommended Approach

Direct Adjustment. Add one optional integer to a stored record. Effort: small. Risk: low, because
the field is optional and unknown fields stay refused.

Alternatives rejected:

- **Read the threads from GitHub in the DM.** Blocked by AD-22 and D12: no Agent session carries a
  token. That decision is not in this batch's scope.
- **Derive the id from `review_url` plus the finding number.** GitHub comment ids do not follow the
  review id or the finding order.

## 4. Detailed Change Proposals

### 4.1 `designs/02-factory-records/P_VERDICT.schema.json:67-71` — `findings` item

Source file. `required` and `additionalProperties: false` stay as they are.

OLD:

```json
          "text": {
            "$ref": "../06-data-modeling/_common.schema.json#/$defs/text"
          }
        },
        "additionalProperties": false
```

NEW:

```json
          "text": {
            "$ref": "../06-data-modeling/_common.schema.json#/$defs/text"
          },
          "comment_id": {
            "type": "integer",
            "minimum": 1,
            "description": "GitHub review-comment id of this finding's inline comment; a reply names that thread"
          }
        },
        "additionalProperties": false
```

`01-project-structure/shared-domain.md:123` is not touched: it lists `GitHubApi` methods and does
not name the comment read. Story 5.4 widens `review_comments` in code.

### 4.2 `designs/02-factory-records/review.verdict.md:38` — `findings` table row

Generated file. The row comes from the `description` in 4.1 through `tools/render_records.py`. No
hand edit.

OLD (row absent, last finding row at `:37`):

```
|  | `text` | string (text) | Yes |  |
```

NEW:

```
|  | `text` | string (text) | Yes |  |
|  | `comment_id` | integer | No | GitHub review-comment id of this finding's inline comment; a reply names that thread |
```

## 5. Implementation Handoff

- **Scope:** Minor. Applied by the lead agent on 2026-11-05.
- **Files written:** `P_VERDICT.schema.json` (source), `review.verdict.md` (rendered).
- **Rendered:** `python3 tools/render_records.py` — `rendered 39`, one file changed.
- **Checks:** `check_records_negative.py` 438 cases, 0 wrongly accepted. `validate_json.py
  02-factory-records .` 39 ok, BAD 0. `check_api.py` 44 methods, 270 negative cases, 0 problems.
  A record with `comment_id`, one without it, and one with the id on lined findings only all
  validate. An unknown finding field, `comment_id: 0` and `comment_id: "1001"` are refused.
- **Success:** Story 5.4 writes each lined finding's inline comment id into the verdict file, and
  the Delivery Manager answers that thread with `in_reply_to`.
