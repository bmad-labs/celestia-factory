---
title: 'Design correction: the Librarian closes, declines and lints a Wiki after Story 7.2'
status: approved
created: '2026-11-07'
tier: 'technical design contract'
owner_story: '7.2'
---

# Design correction — five clauses Story 7.2 needs

**Why a proposal.** `AGENTS.md` forbids a design edit during build. Story 7.2 gives the Factory Wiki one
writer, the Operations Director, and that writer needs three things the design package does not name: a
command to decline a Wiki Proposal, a use case for it, a lint pass over the two kinds of Wiki, and two
repository reads the lint needs. This proposal records the exact change. The User approved it on
2026-11-07, with these detail choices: lint notices are capped at 10 per wiki per day; duplicates are the
same first H1, case-folded; the writer gate is the Role, not the agent id; and `shared-domain.md` gains the
`WikiRepository` row it was missing.

**Tier: technical design contract.** No boundary moves: `epics.md:1820-1834` already asks for the Librarian's
write path, `CF201` for every other Role, the decline of a lesson without evidence, and the daily lint of the
Factory Wiki and every Lab Wiki; AD-11 already says the runner owns the deterministic reads. Story 7.2 makes
the code match those sentences. No new record kind and no new `CF` code: every field below already exists in
`P_WIKI_CLOSED`, and every code is already shipped. Clause 5 changes one catalog sentence, not a schema.

## Clause 1 — `agent.wiki.decline` is a new Agent command

`designs/03-ingress-api/_api.json`, after the `agent.wiki.write` item. The role gate is the catalog's:
`"callers": ["operations-director"]`, so the runner refuses every other Role with `CF201` before the handler
lookup (D19).

```json
{
  "name": "agent.wiki.decline",
  "transport": "rpc",
  "group": "wiki",
  "module": "knowledge",
  "controller": "KnowledgeController",
  "useCase": "DeclineWikiProposalUseCase",
  "callers": [
    "operations-director"
  ],
  "requirements": "FR-22",
  "description": "Decline one open Wiki Proposal with a reason, so the proposer learns why the lesson does not enter the Factory Wiki. The Librarian only.",
  "input": {
    "type": "object",
    "properties": {
      "request_id": { "$ref": "common:requestId", "description": "Idempotency key you choose, unique per call. Retry with the same key after a cut call" },
      "proposal_id": { "$ref": "common:uuid7", "description": "The `wiki.proposed` record id of the proposal" },
      "reason": {
        "type": "string",
        "minLength": 1,
        "maxLength": 200,
        "description": "Why the lesson does not enter the Factory Wiki, in plain words"
      }
    },
    "required": ["request_id", "proposal_id", "reason"],
    "additionalProperties": false
  },
  "output": {
    "type": "object",
    "properties": { "record_id": { "$ref": "common:uuid7" } },
    "required": ["record_id"],
    "additionalProperties": false
  },
  "errors": [
    ["CF207", "The caller is not inside a session the runner started"],
    ["CF101", "Input does not match the schema, or the proposal is unknown or already closed"],
    ["CF104", "Request id reused with other input"],
    ["CF201", "Your Role cannot use this command"]
  ],
  "examples": [
    {
      "title": "Decline a lesson without evidence",
      "request": {
        "request_id": "operations-director:wiki-decline:test-users",
        "proposal_id": "0199a6f0-0600-7000-8000-000000000600",
        "reason": "The lesson links no Decision Record, issue or merged PR, so it stands on nothing"
      },
      "response": {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": { "record_id": "0199a6f0-002e-7000-8000-00000000002e" }
      }
    }
  ],
  "command": "celestia wiki decline"
}
```

The one record it writes is a `wiki.proposal-closed` with `result: declined` and `reason`, keyed
`<agent>:wiki-close:<proposal id>` — the key `02-factory-records/_catalog.json:1982` already shows, and the
key a merged close takes, so one proposal closes once whatever its answer. Two keys are in play and the
split is plain: the record keeps the derived key, and the call's `request_id` is the caller's own retry
token, which no close record stores. A second decline therefore finds the record under the derived key: the
same reason answers its id, another reason is refused `CF104`, and a merged close is refused `CF101`. The
record kind, its schema and its example do not change.

## Clause 2 — `modules.md` gains the decline use case and the lint entry

`designs/01-project-structure/modules.md`, the `knowledge` block at `modules.md:236-242`.

OLD

> | Controller | `KnowledgeController`: JSON-RPC `agent.wiki.propose`, `agent.wiki.write` |
> | Writes | `wiki.proposed`, `wiki.proposal-closed`; Wiki pages and `log.md` (Curator, Librarian) |

NEW

> | Controller | `KnowledgeController`: JSON-RPC `agent.wiki.propose`, `agent.wiki.write`, `agent.wiki.decline`; timer `loop` |
> | Writes | `wiki.proposed`, `wiki.proposal-closed`; `inbox.item` (lint notices); Wiki pages and `log.md` (Curator, Librarian); `registry/wiki-lint.json` (the lint day) |

And the use-case table gains one row and one row changes:

OLD

> | `WriteWikiPageUseCase` | `agent.wiki.write` | Factory Wiki: Librarian only; a Lab Wiki: that Lab's Agents and the DM (`CF201` otherwise): replaces a page, keeps the old one in `archive/`, appends to `log.md`, closes the linked proposals | `RecordWrittenResponse` |

NEW

> | `WriteWikiPageUseCase` | `agent.wiki.write` | Factory Wiki: Librarian only; a Lab Wiki: that Lab's Agents and the DM (`CF201` otherwise): replaces a page, keeps the old one in `archive/`, appends to `log.md`, closes each named proposal as `merged` with its page (`CF101` when it is unknown or closed already) | `RecordWrittenResponse` |
> | `DeclineWikiProposalUseCase` | `agent.wiki.decline` | Librarian only: writes one `wiki.proposal-closed` with `result: declined` and the reason, keyed `<agent>:wiki-close:<proposal id>`; the same reason again answers the first record, another reason answers `CF104`, and `CF101` when the proposal is unknown or closed under another key | `RecordWrittenResponse` |
> | `LintWikisUseCase` | timer `loop` | Once a local day: lints the Factory Wiki and every Lab Wiki — `index.md` missing, extra or duplicate entries, a relative `.md` link with no page, two pages with the same first H1 case-folded; one `notice` per finding to the Operations Director for the Factory Wiki and to the Delivery Manager for a Lab Wiki, at most 10 per wiki per run; then records the day | `WikiLintPresenter` |

## Clause 3 — `designs/README.md` names the command and the count

`designs/README.md`, "API list": the wiki row, and the socket row under the table.

OLD

> | wiki | `celestia wiki propose`, `celestia wiki write` (Factory Wiki: Librarian; Lab Wiki: that Lab's Agents and the DM) |

NEW

> | wiki | `celestia wiki propose`, `celestia wiki write`, `celestia wiki decline` (Factory Wiki: the Librarian writes and declines; Lab Wiki: that Lab's Agents and the DM) |

OLD

> | Runner socket — Agent commands | `agent.*`, one per command above (31) |

NEW

> | Runner socket — Agent commands | `agent.*`, one per command above (33) |

The old count was already one short of `_api.json`'s 32; the new count is the real one after this command.

## Clause 4 — `shared-domain.md` names the two repository reads

`designs/01-project-structure/shared-domain.md`, "Repository interfaces", after the `ConfigRepository` row.

**ADD** the missing `WikiRepository` row:

> | `WikiRepository` | `WikiFileRepository` | `page_names(folder) -> tuple[str, ...]`, `page_text(folder, name) -> str \| None` (None when the page is not there), `folders() -> tuple[str, ...]` (`wiki`, then every `labs/<lab-id>/wiki`, sorted), `replace_page(folder, page, text) -> str`, `append_line(folder, name, line)`, `write_file(path, text)`. A page is a name inside the folder; a refusal raises `CF101` |

**ADD** one row for the lint day, which is runner-only and never committed:

> | `WikiLintDayRepository` | `JsonWikiLintDayRepository` (`registry/wiki-lint.json`) | `day() -> str \| None` (the local day the Wikis were last linted), `save(day)`. A file that does not parse answers None, so the next `loop` lints again |

## Clause 5 — the record catalog names the second command as a writer

`designs/02-factory-records/_catalog.json`, the `wiki.proposal-closed` entry, `"writer"` field. `06`'s
schema, its example and its errors are unchanged: only the sentence that names the commands changes.

OLD

```json
    "writer": "Librarian (`celestia wiki write`)",
```

NEW

```json
    "writer": "Librarian (`celestia wiki write`, `celestia wiki decline`)",
```

`designs/02-factory-records/` is rendered from this catalog: `python3 tools/render_records.py` (40 records)
writes two lines from it, in `02-factory-records/README.md` and `wiki.proposal-closed.md`.

## Evidence

- `runtime/celestia/shared/domain/rules/wiki.py` — `write_refusal` allows the Operations Director on the
  Factory Wiki, `open_proposals`, `close_request_id`, `close_problem`.
- `runtime/celestia/modules/knowledge/usecases/write_wiki_page_usecase.py` — the Factory path and one
  `wiki.proposal-closed {result: merged, page}` per `closes` entry, before the index is listed.
- `runtime/celestia/modules/knowledge/usecases/decline_wiki_proposal_usecase.py` — the one declined record.
- `runtime/celestia/shared/domain/rules/wiki_lint.py` — the three pure checks.
- `runtime/celestia/modules/knowledge/usecases/lint_wikis_usecase.py` — the notices, the cap and the day.
- `runtime/celestia/shared/files/repositories/wiki_file_repository.py` — `page_text` and `folders`.
- `runtime/celestia/shared/files/repositories/json_wiki_lint_day_repository.py` — `registry/wiki-lint.json`.
- `skills/factory-operations-director/SKILL.md` — the Librarian's `## Wiki` and `## Holdout Scenarios`.

## Not in this proposal

- No new record kind, no schema change, no new `CF` code.
- `P_WIKI_CLOSED`, `P_WIKI_PROPOSED` and the `wiki-proposals/index.jsonl` examples are unchanged: every
  field this Story writes is already there.
- No change to the `AD-11` or D24 text: both already say the runner writes the deterministic reads and the
  Factory Wiki is `.factory/wiki/`.
- Publishing the Factory Wiki to `staging` stays Story 7.7's (D17).
