# Sprint change proposal — Epic 9 contract corrections

Date: 2026-12-04
Source tree: `003bdec`
Status: **C1–C26 approved by the User on 2026-12-04** ("Approve all five"; clause 6 by "Correct the line"; clause 7 by
"Micro-fix, verifier only"; clause 8 on its own answer; clauses 9 and 10 together; clauses 11–15 by autonomous-mode
instruction, since CAP-11, RD-6 and AC 9.11 already decide them). C27 was settled by the leader in autonomous
mode on 2026-12-05 and is not one of those answers; C28 and C29 were settled the same day and land with Story
9.8. Applied to the design package, one `epics.md` line, and the shipped config schema copy.
Edits: `designs/01-project-structure/error-codes.md`, `designs/01-project-structure/modules.md`,
`designs/02-factory-records/` (`P_INBOX_ITEM.schema.json`, `_catalog.json`, `P_HOLD_DRAFT_CLEARED.schema.json`),
`designs/03-ingress-api/` (`_api.json`, `user-control.md`, `agent-commands.md`),
`designs/05-claude-code-integration/hooks.md`, `designs/06-data-modeling/factory-config.schema.json`,
`designs/07-sequences/01-claim-and-build.puml` (SVG regenerated), `designs/01-project-structure/shared-domain.md`,
`designs/04-egress-api/github.md`, `designs/README.md`, Story 2.1 of `epics.md`, and the shipped
`runtime/celestia/shared/config/schemas/factory-config.schema.json`. Generated files rebuilt by
`tools/render_records.py`, `tools/render_api.py` and PlantUML.
Owner: the build leader. Writer: correct-course subagent.
Contract: `.ai-aftifacts/specs/spec-factory-reliability/` — `reliability-decisions.md` (RD-2), ACs in `epics.md`.
Review pack: `sprint-change-proposal-2026-12-04-epic-9-contracts.html`.

## 1. Issue summary

Epic 9 builds fourteen reliability behaviours. Four acceptance criteria name a surface the design package does not
carry, one build-plan line states a rule the design reverses, several design sentences contradict the documents above
them or omit a fact the code holds, and one config schema refuses a table its own design names. Each clause closes
one gap.

| # | Gap | Evidence | Contradiction or silence |
| --- | --- | --- | --- |
| C1 | No code for a command the `gh` tripwire cannot parse | AC 9.14-2 (`epics.md:2534-2535`) | `error-codes.md` sends every `gh` write deny to `CF204` (`:21`), so an unparseable command would borrow a code that means "use `celestia`" |
| C2 | No code for a view that cannot open | AC 9.8-4 (`epics.md:2421-2422`) | The 600 block ends at `CF612` (`error-codes.md:59`); no code names a failed iTerm2 view |
| C3 | The red-check inbox item has no field for the check's output | AC 9.12-5 (`epics.md:2509-2511`) | `P_INBOX_ITEM` carries `summary` (200 chars) and `text`, and neither holds a check's output (`:34-46`) |
| C4 | `celestia hold <agent> --clear-draft` has no request field and no record | AC 9.9-4 (`epics.md:2448-2449`); RD-2 (`reliability-decisions.md:21-31`) | `control.hold` takes `agent_id` and `hold` only (`_api.json:5091-5107`); the catalog has no `hold.draft-cleared` |
| C5 | Three design sentences disagree with the sequence diagram, AD-6/AD-7 and AC 9.1-5 | AC 9.1-5 (`epics.md:2245-2246`); `07-sequences/01-claim-and-build.puml:108` | See §4.5 |
| C6 | Story 2.1 says stdin wins over flags | AC 9.2-1…9.2-4 (`epics.md:2253-2262`) | `designs/03-ingress-api/agent-commands.md:12` and CAP-2 decide the opposite: with any flag, stdin is not read |
| C7 | The Input row says "ready at once" and names no bound | AC 9.2-1…9.2-4 (`epics.md:2253-2262`) | The implementation waits 0.2 s for the first byte, drains to EOF or a 0.5 s quiet window, and bounds the whole read at 5 s; the row gave none of it |
| C8 | `factory.toml` cannot set RD-1's three waits | RD-1 (`reliability-decisions.md:9-19`); `configuration.md:96-100` | `factory-config.schema.json` closes the object (`additionalProperties: false`) and has no `timeouts` key, so a config that sets them is refused |
| C9 | The final-save row names no end reason | AC 9.3-6 (`epics.md:2291-2292`) | `modules.md:93` says the save marks the step done and never names `session.ended` or `story-end` |
| C10 | The sequence draws the Stop hook writing the result | AC 9.3-2 (`epics.md:2277-2279`); `hooks.md:14` | `01-claim-and-build.puml:92-112` gives the write to the hook, which has a 2 s budget and cannot prove a remote PR |
| C11 | The inbox answer drops the words the record holds | AC 9.11-1 (`epics.md:2469-2470`); CAP-11 | `agent.inbox` closes its item (`additionalProperties: false`) and names neither `text` nor `detail` |
| C12 | `celestia pr open` cannot open a draft assigned to the User | AC 9.11-3 (`epics.md:2475-2476`); RD-6 (`reliability-decisions.md:68-72`) | The request has no `draft` or `assignee`, and `gh pr create` names neither flag |
| C13 | The PR watch reads no comment or review body | AC 9.11-1; CAP-11; D21 | `github.md:47` names the author, state and time of a review but not its `body` |
| C14 | A draft Plan PR cannot be merged | RD-6 (`reliability-decisions.md:68-72`); AD-16 | `gh pr merge` refuses a draft, `read_pr` reads no `isDraft`, and no egress row marks a PR ready |
| C15 | `CF208` sends every Role to `escalation.open` | AC 9.11-2 (`epics.md:2472-2473`); AD-23 | The PO cannot open an Escalation, so its own split question has no route in the message |
| C16 | `CF208` still names a route four Roles lack | AC 9.11-2; `agent-commands.md:46-50` | Only the DM, Review Lead and Operations Director hold `escalation open`, so "an Escalation your Role may open" names nothing for the other four |
| C17 | The inline-comment watch read is not named | AC 9.11-1; the code's `pull_inline_comments(pr)` | `shared-domain.md:132` omits the method and `github.md` has no row for `gh api …/pulls/<n>/comments` |
| C18 | `risk_flags` flags every added dependency | AC 9.12-3 (`epics.md:2496-2497`); RD-8 | `shared-domain.md:49` says "always raises `unplanned-dependency`", so a planned package is a flag |
| C19 | `worktrees.json` cannot record a setup worktree | AC 9.4-1 (`epics.md:2307-2308`); AD-23 | The `kind` enum holds four values and no `setup` |
| C20 | A setup Story's claim records the `staging` SHA | AC 9.4-1; AD-23 | Both `sha` descriptions say `origin/staging` for every `claimed` move |
| C21 | The layout names no `gate/wiki/` | D17; AD-1 | `README.md:129` names `state/` and `merge/`; a publish that resets `merge/` breaks the plan read |
| C22 | `CF610` omits the duplicate setup slug | AC 9.4-1 | The plan read refuses it, and the message lists seven plan rules without it |
| C23 | `LaunchdApi` has no reload that outlives the runner | AC 9.13-2 (`epics.md:2540-2542`); AD-1 | `restart` boots the job out inside the call, so the calling runner dies before the call returns |
| C24 | The inbox row omits the old-notice rule | AC 9.1-2 (`epics.md:2227-2229`); RD-4 | `modules.md:285` says "returns the unacked items and acks them", with no session rule |
| C25 | No code names a write outside the worktree | AC 9.14-4 (`epics.md:2543-2544`); AD-9 | The 200 block ends at `CF209`, so the hook has no code for that refusal |
| C26 | No code names a missing skill | CAP-6; AC 9.6 | The 600 block ends at `CF613`; `CF607` covers a missing tool only |
| C27 | No pane option names an Agent's session | AC 9.7-1…9.7-3; RD-5 | `tmux.md:8` sets no session option, so a relaunch cannot find the kept pane |
| C28 | The view rows launch iTerm2 with `-e` and name no status probe | AC 9.8-3, 9.8-4; D26; D11 | `shared-domain.md:141` has `open_window` only; `macos-host.md:25` and `user-control.md:26` build the script with `-e` |
| C29 | The rows state the view's exits and probe after a direct build edit | AC 9.8-4; D26; D11 | Round 1 H5 edited four rows; the proposal did not carry them |
| C30 | `control.status` has no field for the stop's ended Agents | AC 9.9-3 (`epics.md:2438-2439`) | G2 requires them in the answer; the schema names no `ended` |
| C31 | `lab-create` carries names only | AC 9.10-2 (`epics.md:2455-2456`); FR-37 | `_api.json` `names` is three strings; the record needs pronouns the request cannot carry |
| C32 | `request.submitted` held no pronouns for a replayed `lab-create` | AC 9.10-2; FR-37 | A replay would format a display name twice instead of rebuilding `{name, pronouns}` |
| C33 | AD-23 names no status source for a setup Story | FR-1; AD-6/AD-7; AD-23 | The committed spec cannot carry `in-review`, so the status must come from the worktree |

## 2. Impact analysis

### Epic and stories

Epic 9 is not re-sliced. The fourteen Stories stay, and the build order is unchanged
(`current-situation-epic-9.md` §Build order).

| Story | Clauses | Effect |
| --- | --- | --- |
| 9.1 | C5.3, C24 | The holdout note states the exclude-pathspec rule its fifth AC tests, and the inbox row states the old-notice rule its second AC tests |
| 9.3 | C5.1, C9, C10 | The build-result row names the Validator wake, the final-save row names the end reason, and the sequence splits the hook read from the loop write |
| 9.4 | C5.2, C19, C20, C21, C22, C33 | The sync sentence is removed; a setup Story's worktree, baseline and slug are recordable, named and refused when taken; AD-23 says where its status lives |
| 9.8 | C2, C28, C29 | `celestia open` and `start` get the code its fourth AC needs, the view judges the window without launching it, and the exits, probe and script rules are recorded |
| 9.9 | C4, C30 | The flag and the record its fourth AC needs; the status answer names the Agents a stop ended |
| 9.12 | C3, C18 | The field the red-check item carries, and the planned-package rule for `risk_flags` |
| 9.14 | C1, C25 | The code its second AC names as "its own code, not `CF204`", and the outside-worktree refusal its fourth AC asks for |
| 9.2 | C6, C7 | Story 2.1's stdin rule matches the rule Story 9.2 implements, with the bounded wait it uses |
| 9.5 | C8 | The three liveness waits become settings the schema accepts |
| 9.11 | C11, C12, C13, C14, C15, C16, C17 | The Agent reads the words, the PO can open a draft Plan PR and the merge can mark it ready, the watch reads every body including an inline comment, and the deny names a route every Role has |
| 9.13 | C23 | The runner can hand its restart to a process that outlives it |
| 9.6 | C26 | The start refusal names the missing skill, the product path and the install command |
| 9.7 | C27 | The pane option lets a relaunch replace the kept pane and a destroyed Lab close its panes |
| 9.10 | C31, C32 | The Lab request carries each member's name and pronouns, `lab.created` records them, and a replayed `lab-create` rebuilds the exact request |

### Artifacts

| Artifact | Clauses | Effect |
| --- | --- | --- |
| `designs/01-project-structure/error-codes.md` | C1, C2, C15, C16, C22, C25, C26 | Two codes (`CF209`, `CF613`), the two `CF208` routes, `CF610`'s duplicate slug, `CF210`'s outside-worktree refusal, and `CF614`'s missing skill |
| `designs/02-factory-records/P_INBOX_ITEM.schema.json` | C3 | One optional field, `detail` |
| `designs/02-factory-records/P_HOLD_DRAFT_CLEARED.schema.json` | C4 | New file |
| `designs/02-factory-records/_catalog.json` | C4 | One kind, `hold.draft-cleared` |
| `designs/03-ingress-api/_api.json` | C4 | `control.hold` gains `clear_draft` and `CF302` |
| `designs/03-ingress-api/user-control.md` | C4, C28, C29 | The CLI row names `--clear-draft`; `celestia open` names `CF613`; the view row uses a script file; the exits and `launchctl print` 113 |
| `designs/01-project-structure/modules.md` | C4, C5, C9, C24, C30, C33 | `control` writes the new kind; the build-result row wakes the Validator and names the setup status source; the sync sentence is removed; the final-save row names the end reason; the inbox row names the session rule; `control.status` reads the stop record |
| `ARCHITECTURE-SPINE.md` | C33 | AD-23 gains the setup status bullet |
| `designs/05-claude-code-integration/hooks.md` | C5, C25 | One sentence on exclude pathspecs; the `PreToolUse` row names every deny code |
| `designs/README.md` | C4 | One catalog row for the new kind |
| `designs/03-ingress-api/agent-commands.md` | C7 | One Input row |
| `designs/03-ingress-api/_api.json` | C4, C11, C12, C30, C31 | `control.hold` fields; `agent.inbox` `text` and `detail`; `agent.pr.open` `draft` and `assignee`; `control.status` `ended`; `lab-create` names with pronouns |
| `designs/04-egress-api/github.md` | C12, C13, C14, C17 | `gh pr create` flags; the watch reads `body`; `gh pr ready` and `isDraft`; the inline-comment read |
| `designs/04-egress-api/tmux.md` | C27 | `@celestia-session`, the find row, the destroy close |
| `designs/01-project-structure/configuration.md` | C29 | The probe's first 60 s and later 2 s |
| `designs/04-egress-api/macos-host.md` | C28, C29 | `osascript <file>`; the refused view answers `CF613`; the script's path, mode and cleanup |
| `designs/01-project-structure/shared-domain.md` | C13, C14, C17, C18, C21, C23, C28, C29 | The read calls return the `body`; `ready_pr(n)`; `pull_inline_comments(pr)`; the planned-package rule; `wiki_worktree`; `reload_after_exit`; `window_open` and its `None` |
| `designs/01-project-structure/README.md` | C21 | `gate/wiki/` and the one-owner sentence |
| `designs/06-data-modeling/factory-config.schema.json` | C8 | One optional `timeouts` object |
| `designs/06-data-modeling/worktrees.schema.json` | C19 | `setup` in the `kind` enum |
| `designs/06-data-modeling/worktrees.jsonc` | C19 | The `kind` comment lists five values |
| `designs/02-factory-records/P_RUN_STATE.schema.json` | C20 | The claim's baseline SHA, by kind |
| `designs/02-factory-records/P_REQUEST_SUBMITTED.schema.json` | C32 | Two optional pronoun fields, beside the bare `names` |
| `designs/07-sequences/01-claim-and-build.puml` | C10 | The Stop hook read and the loop proof, split |
| `designs/07-sequences/01-claim-and-build.svg` | C10 | Regenerated by PlantUML |
| `runtime/celestia/shared/config/schemas/factory-config.schema.json` | C8 | Verbatim copy of the design schema (the parity test compares them) |
| `epics.md` | C6 | One sentence of Story 2.1's acceptance criteria |

No PRD change. `epics.md` changes on one line, in Story 2.1, because that line states the rule the design reversed. The spine
changes on one line too: AD-23's setup status bullet (C33, the User's choice on 2026-12-06).

### Technical

- C1 adds one refused code. `gh_write_command` answers `CF209` when it cannot parse the command; a parseable
  `gh` write still answers `CF204`. The message names both routes.
- C2 adds one failed code. `MacosItermApi.open` returns it with a one-sentence message and the manual attach
  command; no AppleScript text reaches the answer.
- C3 adds one optional property to an existing payload. `inbox.item` records stay backward compatible: a reader
  ignores a field it does not know (`_envelope.schema.json:4`).
- C4 adds one boolean to `control.hold` (optional, default `false`), one refused code for a non-`idle` Agent
  (`CF302`), and one record kind on the existing `<agent-dir>/inbox.jsonl` path. The runner stays the only writer.
- C5 is text only. No command, record or code changes.

## 3. Recommended approach

**Direct adjustment.** Thirty-three clauses: twenty-six approved by the User on 2026-12-04, C33 decided by the User
on 2026-12-06, and C27–C32 settled by the leader from 2026-12-05; C29 was amended on 2026-12-07 after round 3. One
clause per gap, no rollback. Each clause changed a document before any code depended on the old wording; where code
exists (9.1, 9.2, 9.3, 9.4, 9.8, 9.11, 9.12), the clause makes the document match it.

Scope class: **minor**. The leader applies the edits after the User's answer; no backlog reorganization follows.

## 4. Detailed change proposals

### C1 — `CF209 GUARD_UNPARSEABLE`

- Tier: **technical-design contract**. The error catalogue is part of the design package.
- Boundary: AD-9 and AD-10 (`ARCHITECTURE-SPINE.md`, guard rules) and D12 (`designs/README.md:223`). The clause
  adds no rule; it gives a name to a deny the hook already makes.
- Owner Story: **9.14**. Blocks it: **yes**. Its second AC asks for "its own code and message, not `CF204`"
  (`epics.md:2534-2535`), and no code exists for that case.
- Evidence: AC 9.14-2; AD-9; AD-10; `error-codes.md:21` (the `CF204` row that would otherwise absorb it).
- Why no new decision: the behaviour is decided. The clause names it.

File: `designs/01-project-structure/error-codes.md:26` (new row, after `CF208` at `:25`).

OLD (no row; `CF208` is followed by `CF301`):

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: `celestia escalation open`, or the Plan PR for the split; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
| failed | CF301 | `LOCK_TIMEOUT` | The record file is busy; call again with the same request id | `JsonlRecordRepository` (every write) |
```

NEW:

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: `celestia escalation open`, or the Plan PR for the split; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
| refused | CF209 | `GUARD_UNPARSEABLE` | This command cannot be read by the guard; rewrite it in a form the guard can parse, or run the write through `celestia` | `PreToolUse` hook (AD-10) |
| failed | CF301 | `LOCK_TIMEOUT` | The record file is busy; call again with the same request id | `JsonlRecordRepository` (every write) |
```

The message keeps the clause's two routes: rewrite the command, or write through `celestia`. One sentence, and the
raised-by cell is the `PreToolUse` hook, as AD-10 places it.

### C2 — `CF613 VIEW_FAILED`

- Tier: **technical-design contract**. The error catalogue is part of the design package.
- Boundary: FR-43 (`epics.md:298` — "every command ends with a sentence") and AD-9's rule that a failure carries a
  code and a sentence. The clause adds no behaviour; it names a failure `celestia open` already produces.
- Owner Story: **9.8**. Blocks it: **yes**. Its fourth AC asks for "a `CF` code, one sentence, and no raw
  AppleScript error" (`epics.md:2421-2422`), and the block ends at `CF612`.
- Evidence: AC 9.8-4; FR-43; `error-codes.md:59` (the last 600 code).
- Why no new decision: the answer shape is decided; the code is missing.

File: `designs/01-project-structure/error-codes.md:60` (new row, after `CF612` at `:59`).

OLD (no row; `CF612` is followed by `CF999`):

```
| refused | CF612 | `LOGIN_REQUIRED` | ... |
| failed | CF999 | `UNKNOWN` | Unexpected error; the runner log has the detail | any unhandled error |
```

NEW:

```
| refused | CF612 | `LOGIN_REQUIRED` | ... |
| failed | CF613 | `VIEW_FAILED` | The iTerm2 view could not open; the message names the reason and the manual command, and shows no AppleScript text | `celestia open`, `celestia start` |
| failed | CF999 | `UNKNOWN` | Unexpected error; the runner log has the detail | any unhandled error |
```

Status is `failed`, not `refused`: no rule says no; the outside program did not answer. The raised-by cell names both
callers, because D26 opens the view on `start` as well as on `open`.

### C3 — `inbox.item.detail`

- Tier: **technical-design contract**. A record payload schema is part of the design package.
- Boundary: FR-33 (`epics.md:293`) and AD-5 (`_envelope.schema.json:4` — a reader ignores a field it does not know).
  The field is optional, so no existing writer or reader changes.
- Owner Story: **9.12**. Blocks it: **yes**. Its fifth AC asks that the Delivery Manager's item "carry the check's
  summary and the last lines of its output" (`epics.md:2509-2511`); `summary` is capped at 200 characters and `text`
  belongs to the User's words.
- Evidence: AC 9.12-5; `P_INBOX_ITEM.schema.json:34-46`.
- Why no new decision: the AC names the carrier and the content; the schema omits the field.

File: `designs/02-factory-records/P_INBOX_ITEM.schema.json:60` (new property, after `text`).

OLD:

```
    "text": {
      "type": "string",
      "minLength": 1,
      "maxLength": 4000,
      "description": "The User's own words for a `user-reply`, `user-review` or `user-issue` item, as written on GitHub, cut at 4000 characters; `ref` keeps the link (CAP-11)"
    }
  }
}
```

NEW:

```
    "text": {
      "type": "string",
      "minLength": 1,
      "maxLength": 4000,
      "description": "The User's own words for a `user-reply`, `user-review` or `user-issue` item, as written on GitHub, cut at 4000 characters; `ref` keeps the link (CAP-11)"
    },
    "detail": {
      "type": "string",
      "minLength": 1,
      "maxLength": 4000,
      "description": "The failing check's summary and the last lines of its output, on the Delivery Manager's item about a red check, cut at 4000 characters; `ref` keeps the check link (Story 9.12)"
    }
  }
}
```

`ref` keeps the check link; `detail` carries the words. Two fields, two jobs. The 4000 cap matches `text`.

Rebuilt by `tools/render_records.py`: `inbox.item.md`, `inbox.item.schema.json`, `inbox.item.examples.json`,
`02-factory-records/README.md`.

### C4 — `celestia hold <agent> --clear-draft`

- Tier: **technical-design contract**. A request schema, a CLI row and a record kind are design package items.
- Boundary: RD-2 (`reliability-decisions.md:21-31`) decides the behaviour in full, and AC 9.9-4 asks that the
  cleared text be in a record (`epics.md:2448-2449`). The clause writes that decision into the package; it decides
  nothing new.
- Owner Story: **9.9**. Blocks it: **yes**. A builder cannot add a flag no schema declares, or write a kind no
  schema or catalog holds.
- Evidence: RD-2; AC 9.9-4; AD-12 (the hold gate); `_api.json:5091-5107` (the request without the field);
  `_catalog.json` (no `hold.draft-cleared`).
- Why no new decision: RD-2 is accepted by the User and no document contradicts it.

**C4.1 — `designs/03-ingress-api/_api.json:5090`** (the `control.hold` description).

OLD:

```
    "description": "Set or clear one Agent's hold flag: no send-keys wake while the User types in its window.",
```

NEW:

```
    "description": "Set or clear one Agent's hold flag: no send-keys wake while the User types in its window. With `clear_draft`, clear the Agent's stuck prompt line and record the cleared text; the Agent must be `idle`. Give `hold`, `clear_draft`, or both; with `clear_draft` alone the hold flag does not change.",
```

**C4.2 — `designs/03-ingress-api/_api.json:5099`** (the request schema; `hold` becomes optional and `clear_draft` is added after it).

OLD:

```
        "hold": {
          "type": "boolean"
        }
      },
      "required": [
        "agent_id",
        "hold"
      ],
```

NEW:

```
        "hold": {
          "type": "boolean",
          "description": "Set or clear the flag. Omit it, with `clear_draft`, to leave the flag as it is"
        },
        "clear_draft": {
          "type": "boolean",
          "default": false,
          "description": "Clear the Agent's prompt line with an interrupt and a line kill, and write one `hold.draft-cleared` record (RD-2). Refused when the Agent is not `idle`"
        }
      },
      "required": [
        "agent_id"
      ],
```

`hold` is optional, so `celestia hold <agent> --clear-draft` can clear a draft without setting the flag; with
`clear_draft` alone the flag keeps its value. A call gives `hold`, `clear_draft`, or both; with neither the use case
refuses `CF302` (C4.3). The `default: false` states the absent case.

**C4.3 — `designs/03-ingress-api/_api.json:5193`** (the error list; two rows after `CF102`).

OLD:

```
      [
        "CF102",
        "No such Agent"
      ]
    ],
```

NEW:

```
      [
        "CF102",
        "No such Agent"
      ],
      [
        "CF302",
        "`clear_draft` was asked for, and the Agent is not idle"
      ],
      [
        "CF302",
        "Neither `hold` nor `clear_draft` is given"
      ]
    ],
```

`CF302` (`STATE_MOVE_INVALID`, `error-codes.md`) is the existing code for a state change from the wrong state. RD-2
asks for a refusal, not a new code. Both cases use it: a non-`idle` Agent, and a call that names neither action. The
second case is a use-case refusal, not a schema `anyOf`, because an `anyOf` would answer `CF101` (input does not
match the schema) and the clause names `CF302`.

**C4.4 — `designs/03-ingress-api/user-control.md:14`** (the User command row).

OLD:

```
| "hold `<agent>`" / "release `<agent>`" | `celestia hold <agent id or display name> [--off]` | `control.hold` | AD-12 |
```

NEW:

```
| "hold `<agent>`" / "release `<agent>`" / "clear the draft on `<agent>`" | `celestia hold <agent id or display name> [--off] [--clear-draft]` | `control.hold` | AD-12, RD-2 |
```

`_api.json` gives a socket method no `command` field (compare `control.start`), so the CLI form lives in this row.
This file is written by hand; the renderer does not produce it.

**C4.5 — `designs/02-factory-records/P_HOLD_DRAFT_CLEARED.schema.json`** (new file).

```
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "P_HOLD_DRAFT_CLEARED.schema.json",
  "title": "P_HOLD_DRAFT_CLEARED",
  "description": "The User cleared a stuck draft from an Agent's prompt line (RD-2)",
  "type": "object",
  "required": ["agent_id", "session_id", "text"],
  "properties": {
    "agent_id": { "$ref": "../06-data-modeling/_common.schema.json#/$defs/agentId" },
    "session_id": { "$ref": "../06-data-modeling/_common.schema.json#/$defs/sessionId" },
    "text": { "type": "string", "minLength": 1, "maxLength": 4000,
              "description": "The cleared prompt line, as the User sees it in the record, cut at 4000 characters" }
  }
}
```

The clear moment is the record's envelope `time` (`_envelope.schema.json:9`); the payload carries no second
timestamp.

**C4.6 — `designs/02-factory-records/_catalog.json:497`** (new entry, after `inbox.acked`, before `channel.created`).

```
  {
    "kind": "hold.draft-cleared",
    "name": "Hold Draft Cleared",
    "path": "<agent-dir>/inbox.jsonl",
    "class": "log",
    "schema": "P_HOLD_DRAFT_CLEARED",
    "writer": "runner (`celestia hold <agent> --clear-draft`)",
    "module": "control",
    "when": "The User cleared a stuck draft from an Agent's prompt line (RD-2).",
    "readers": "The User, so a destructive line cannot be lost; the Agent, whose prompt line is now empty.",
    "requirements": "RD-2",
    "examples": [
      {
        "title": "User clears a stuck draft",
        "message": {
          "id": "0199a6f0-000d-7000-8000-00000000000d",
          "time": "2026-12-04T09:00:00Z",
          "agent": "runner",
          "kind": "hold.draft-cleared",
          "request_id": "runner:hold:draft-cleared:lab-1-dev:2026-12-04T09:00",
          "agent_id": "lab-1-dev",
          "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
          "text": "delete the old plan branches and push --force"
        }
      }
    ],
    "errors": [
      ["Reader gets an unknown `kind` or field", "Ignore it", "—"],
      ["Writer repeats a `request_id` with the same fields", "Return the first record; write nothing", "—"],
      ["Writer repeats a `request_id` with different fields", "Refuse", "`CF104`"]
    ]
  },
```

The kind follows `inbox.acked` in shape: one line on the inbox file, one example, the three standard reader and
writer errors. It sits next to the other `inbox.jsonl` kinds.

**C4.7 — `designs/README.md:102`** (record catalog, one row after the inbox row).

```
| `hold.draft-cleared` | `<agent-dir>/inbox.jsonl` | log | runner, for the User's `celestia hold <agent> --clear-draft` | The User cleared a stuck draft; the cleared line is kept (RD-2) |
```

**C4.8 — `designs/01-project-structure/modules.md:35`** (`control` writes cell).

OLD:

```
| Writes | `control.json` |
```

NEW:

```
| Writes | `control.json`, `hold.draft-cleared` |
```

**C4.9 — `designs/01-project-structure/modules.md:45`** (`SetHoldUseCase` row).

OLD:

```
| `SetHoldUseCase` | `control.hold` | Sets or clears one Agent's `hold` flag (AD-12) | `FactoryStatusResponse` |
```

NEW:

```
| `SetHoldUseCase` | `control.hold` | Sets or clears one Agent's `hold` flag (AD-12); with `--clear-draft` it clears the prompt line of an `idle` Agent and writes one `hold.draft-cleared` (RD-2) | `FactoryStatusResponse` |
```

Rebuilt by `tools/render_api.py`: `rpc/control.hold.md`, `rpc/control.hold.schema.json`, `rpc/openrpc.json`,
`03-ingress-api/README.md`. Rebuilt by `tools/render_records.py`: `hold.draft-cleared.md`,
`hold.draft-cleared.schema.json`, `hold.draft-cleared.examples.json`, `02-factory-records/README.md`.

**Amendment — review round 1 (T10), 2026-12-04.** The first shape kept `hold` required, so
`celestia hold <agent> --clear-draft` could not run without also setting the flag, and RD-2's command was not
executable. C4.2 now makes `hold` optional and C4.3 adds the `CF302` refusal for a call that names neither action.
With `clear_draft` alone the flag keeps its value. One example, "Clear a draft without changing the hold flag", shows
the shape.

### C5 — Three design sentences

- Tier: **detail**. No decision. Each edit stays inside a line that already states the rule, or removes a line that
  contradicts an adopted AD.
- Owner Stories: **9.3** (C5.1), **9.4** (C5.2), **9.1** (C5.3).
- Evidence: `07-sequences/01-claim-and-build.puml:108`; AD-6 (`ARCHITECTURE-SPINE.md:239`); AD-7 (`:244`); AC 9.1-5
  (`epics.md:2245-2246`).

**C5.1 — `designs/01-project-structure/modules.md:178`** (`ReadBuildResultUseCase` row; the wake list gains the
Validator).

OLD:

```
... moves evidence to `runs/<story-id>/`; `WakeAgentCommand` to the DM. If lost: the next loop reads it again ...
```

NEW:

```
... moves evidence to `runs/<story-id>/`; `WakeAgentCommand` to the DM, and one to the Lab's App Validator with a `build-result` item naming the SHA to validate. If lost: the next loop reads it again ...
```

Evidence: `07-sequences/01-claim-and-build.puml:108` — `RBR -> DM : WakeAgentCommand to the App Validator
(validate this SHA) and the DM (inbox item build-result)`. The row named one of the two receivers. Owner Story:
**9.3**, whose second AC names both wakes and cites that line.

**C5.2 — `designs/01-project-structure/modules.md:190`** (`SyncStagingCommand` row; one clause removed).

OLD:

```
... the next clean sync removes it. It writes no `done` commit: a merged Setup Story's status-only `done` commit belongs to the Story merge path (Epic 5). After a clean merge it also reads the plan ...
```

NEW:

```
... the next clean sync removes it. After a clean merge it also reads the plan ...
```

Evidence: AD-6 (`ARCHITECTURE-SPINE.md:239`) — "`done` is written by the merge action (AD-16), **or by the runner
during the `main` → `staging` sync** for a Setup Story merged to `main` (AD-7)". AD-7 (`:244`) fixes the branch
topology that makes that commit land on `staging`. The removed clause gave the write to Epic 5's merge path instead,
so a builder would omit it. Owner Story: **9.4**, whose third AC ends "the runner writes the Story's `done` on
`staging`".

**C5.3 — `designs/05-claude-code-integration/hooks.md:48-51`** (the holdout note under the Events table; one sentence
added).

OLD:

```
`MultiEdit` and `NotebookEdit` are covered because they write files. Holdout reads through `Bash` are matched on the
`command` text, never the `description` (AD-10); `git show` and `git log -p` of holdout history stay an accepted MVP
risk.
```

NEW:

```
`MultiEdit` and `NotebookEdit` are covered because they write files. Holdout reads through `Bash` are matched on the
`command` text, never the `description` (AD-10); `git show` and `git log -p` of holdout history stay an accepted MVP
risk. A `Bash` exclude pathspec (`:!`, `:(exclude)`) is not a holdout read: it denies nothing, writes no
`guard.alert` and sets no `holdout_read` (AD-10, Story 9.1).
```

Evidence: AC 9.1-5 (`epics.md:2245-2246`) — "the tripwire does not deny it, writes no `guard.alert` and sets no
`holdout_read` mark". AD-10 places holdout matching on the command text; an exclude pathspec names a path the
command refuses to read, so it is not a read. Owner Story: **9.1**.

### C6 — Story 2.1's stale stdin rule

- Tier: **build plan** (`epics.md`). The build plan is an approval-tier document; the User approved this line on
  2026-12-04 ("Correct the line").
- Boundary: CAP-2 and the Input row of `designs/03-ingress-api/agent-commands.md:12`, which now read: with any flag,
  stdin is not read; with no flag, stdin is read only when input is ready at once; an open stdin with no data is
  `{}`. Story 9.2 implements and tests that rule. The clause makes the two documents agree; it decides nothing new.
- Owner Story: **9.2**. Blocks it: **no**. Story 9.2 builds from its own acceptance criteria; the stale line would
  contradict the Story and the design, and the UAT could fail either document for the other's reason.
- Evidence: AC 9.2-1…9.2-4 (`epics.md:2253-2262`); `agent-commands.md:12` (the Input row); CAP-2.
- Why no new decision: CAP-2 is accepted, and Story 9.2's AC states the same rule in four scenarios.

File: `.ai-aftifacts/planning-artifacts/epics.md:883` (Story 2.1, the third `Given`/`Then` pair).

OLD:

```
**Then** it is one JSON object on stdin or flags (`--<field>`, `_` as `-`), stdin wins when both are given, and a schema mismatch is refused with `CF101` naming the field
```

NEW:

```
**Then** it is one JSON object on stdin or flags (`--<field>`, `_` as `-`); with any flag, stdin is not read; with no flag, stdin is read only when input is ready at once, and an open stdin with no data is `{}`; a schema mismatch is refused with `CF101` naming the field
```

The `**Then**` line keeps its shape and its `CF101` clause; only the rule between them changes. The `**And**` line
that follows is untouched. AC 9.2-2 says a heredoc with no flags is the input, which the new rule keeps: a heredoc
supplies data at once. AC 9.2-3 says an open stdin with no data is `{}`, which the new rule states.

### C7 — The bounded stdin wait

- Tier: **technical-design contract**. The row states an executable timing, so it is not a wording fix.
- Boundary: CAP-2 (the stdin rule) and Story 9.2's first AC, which asks the call to answer within the runner
  answer timeout and never read stdin when a flag is given (`epics.md:2253-2254`). The clause states the bound the
  implementation already uses; it decides no new behaviour.
- Owner Story: **9.2**. Blocks it: **no**. Its fourth AC checks that the Input row states the rule; the row stated
  the rule without the bound the caller relies on.
- Evidence: the implementation waits at most 0.2 s for the first byte, drains chunks until EOF or a 0.5 s quiet
  window, and bounds the whole read at 5 s; `agent-commands.md:12` gave "ready at once" and no number.
- Why no new decision: the User approved the row on 2026-12-04 ("Micro-fix, verifier only"), and the values are the
  measured constants of the code the Story ships.

File: `designs/03-ingress-api/agent-commands.md:12` (the Input row; one sentence inside it).

OLD:

```
With no flag, stdin is read only when input is ready at once; an open stdin with no data is `{}`
```

NEW:

```
With no flag, stdin is read only when it is ready at once — the CLI waits at most 0.2 s for the first byte and at most 5 s for the whole object; an open stdin with no data is `{}`
```

The rest of the row is unchanged, including the reason that follows: Claude Code gives a command that holds a `<`
character an open stdin that never closes. The 0.5 s quiet window ends the drain; the row states the two bounds a
caller can rely on.

### C8 — The `[timeouts]` table

- Tier: **technical-design contract**. A config schema is part of the design package.
- Boundary: RD-1 (`reliability-decisions.md:9-19`) — "All three live in `factory.toml` under a `[timeouts]` table and
  in `configuration.md`"; AD-13 for `metric_reading_stale_min`. The clause makes the schema accept what that
  decision names.
- Owner Story: **9.5**. Blocks it: **yes**. The Story implements RD-1's liveness keys; a `factory.toml` that sets
  them is refused by the shipped schema, so the settings cannot ship.
- Evidence: RD-1; `configuration.md:96-100` (the three values); `factory-config.schema.json:104` (`additionalProperties: false`).
- Why no new decision: the values and their table are already decided. The schema omits the key.

File: `designs/06-data-modeling/factory-config.schema.json:107` (new optional property, after `open_iterm_on_start`).

OLD:

```
    "open_iterm_on_start": {
      "type": "boolean",
      "description": "D26: celestia start opens the iTerm2 view (default true)"
    }
  },
  "additionalProperties": false
}
```

NEW:

```
    "open_iterm_on_start": {
      "type": "boolean",
      "description": "D26: celestia start opens the iTerm2 view (default true)"
    },
    "timeouts": {
      "type": "object",
      "description": "RD-1: the three waits the runner reports, in minutes; absent means the defaults",
      "properties": {
        "busy_no_progress_min": {
          "type": "integer",
          "minimum": 1,
          "description": "A busy Agent with unacked inbox items whose transcript has not grown for this many minutes is one health problem naming the Agent, the oldest item and its oldest child command (default 5)"
        },
        "build_pr_wait_min": {
          "type": "integer",
          "minimum": 1,
          "description": "After a Dev spec reaches `in-review`, how long the runner waits for the remote branch to hold `HEAD` and an open Story PR to have it before it writes `blocked` with the reason `no PR at <head>` (default 15)"
        },
        "metric_reading_stale_min": {
          "type": "integer",
          "minimum": 1,
          "description": "A meter reading older than this many minutes is ignored for the plan windows only (default 5)"
        }
      },
      "additionalProperties": false
    }
  },
  "additionalProperties": false
}
```

The table is optional, so a config that omits it keeps RD-1's defaults. Each value is an integer of at least 1, and
an unknown key inside the table is refused. The design schema is copied verbatim to
`runtime/celestia/shared/config/schemas/factory-config.schema.json`, which the parity test compares.

### C9 — The final-save end reason

- Tier: **detail inside AC 9.3**. The boundary is AC 9.3-6 (`epics.md:2291-2292`): "it ends `story-end`, its record
  keeps that reason, and the reconcile pass may re-dispatch the Story".
- Boundary: AC 9.3-6; the module row states the same rule the Story tests.
- Owner Story: **9.3**. Blocks it: **no**. The Story implements the behaviour; the row omitted it.
- Evidence: AC 9.3-6; the row's silence on the end reason.
- Why no new decision: the Story and its UAT already decide the rule; the row is the last place that does not say it.

File: `designs/01-project-structure/modules.md:93` (the `ConfirmFinalSaveUseCase` row).

OLD:

```
| `ConfirmFinalSaveUseCase` | `agent.final-save` (`celestia final-save`) | Marks the shutdown step done, so the stop goes on before its timeout; on an `epic-restart` step with no `handover.written` of scope `epic` since its notice (`epic_handover_written`), logs the missed Epic Handover Note and never refuses the save | `NotifyResponse` |
```

NEW:

```
| `ConfirmFinalSaveUseCase` | `agent.final-save` (`celestia final-save`) | Marks the shutdown step done, so the stop goes on before its timeout; a Dev session's final save with no stop in progress writes `session.ended` with `story-end`, so the reconcile pass may re-dispatch that Story, and with a stop in progress the stop's reason is kept; on an `epic-restart` step with no `handover.written` of scope `epic` since its notice (`epic_handover_written`), logs the missed Epic Handover Note and never refuses the save | `NotifyResponse` |
```

Two cases, one sentence: no stop, the reason is `story-end`; a stop in progress, the stop's reason wins.

### C10 — Who writes the in-review build result

- Tier: **detail inside AC 9.3**. The boundary is AC 9.3-2 (`epics.md:2277-2279`): the result is written only when
  the remote branch holds `HEAD` and an open Story PR has that head, and then both Agents are woken.
- Boundary: AC 9.3-1…9.3-5 (`epics.md:2274-2288`); `hooks.md:14` (the `PreToolUse` and hook budget: 5 s, and a runner
  call inside a hook has a 1 s connect / 2 s answer limit).
- Owner Story: **9.3**. Blocks it: **no**. The Story implements the split; the diagram drew the old shape.
- Evidence: AC 9.3-1 ("no `run.build-result` is written" without an open PR at `HEAD`); `hooks.md:14`; the row at
  `modules.md:178`, which already names both triggers.
- Why no new decision: the Story decides the split, and the module row already states both triggers.

File: `designs/07-sequences/01-claim-and-build.puml:92-122` (the Stop-hook block and the steps after it).

OLD:

```
DEV -> T : Stop hook → hook.stop
activate T $CTL
T -> RBR : execute(session)
activate RBR $UC
RBR -> GIT : status, HEAD vs baseline_revision; spec frontmatter
activate GIT $EXT
GIT --> RBR : in-review, head 3f9a1c2, clean
deactivate GIT
RBR -> REPO : append run.build-result {status in-review, head}
activate REPO $DB
REPO --> RBR : ok
deactivate REPO
RBR -> DM : WakeAgentCommand to the App Validator (validate this SHA) and the DM (inbox item build-result)
note right of RBR : If lost: the loop reads the build result again (ReadBuildResultUseCase, timer loop)
deactivate RBR
deactivate T
DEV -> T : celestia handover write --scope story; celestia final-save
activate T $CTL
T --> DEV : ok; session ends (story-end)
deactivate T
deactivate DEV
```

NEW:

```
DEV -> T : Stop hook → hook.stop
activate T $CTL
T -> RBR : execute(session)
activate RBR $UC
RBR -> GIT : local facts only, within the hook's 2 s budget: status, HEAD vs baseline_revision; spec frontmatter
activate GIT $EXT
GIT --> RBR : in-review, head 3f9a1c2, clean
deactivate GIT
RBR --> T : no result yet: the remote side is not proven in 2 s
deactivate RBR
deactivate T
DEV -> T : celestia handover write --scope story; celestia final-save
activate T $CTL
T --> DEV : ok
deactivate T
== Loop proof ==
activate RBR $UC
RBR -> GIT : fetch; the remote branch holds HEAD and an open Story PR has that head
activate GIT $EXT
GIT --> RBR : proven at 3f9a1c2
deactivate GIT
RBR -> REPO : append run.build-result {status in-review, head}
activate REPO $DB
REPO --> RBR : ok
deactivate REPO
RBR -> DM : WakeAgentCommand to the App Validator (validate this SHA) and the DM (inbox item build-result)
note right of RBR : If lost: the loop reads the build result again (ReadBuildResultUseCase, timer loop)
RBR -> DEV : session ends (story-end)
deactivate RBR
deactivate DEV
```

The actors are the same and the lost-result note stays. The hook path now ends at local facts and writes nothing; the
`loop` path fetches, proves the branch and the open PR at `HEAD`, writes `run.build-result`, wakes both Agents, and
ends the session. The SVG was regenerated with `plantuml -tsvg -failfast2 01-claim-and-build.puml` from
`07-sequences/`, per that folder's `README.md`.

### C11 — The inbox answer carries the words

- Tier: **detail inside AC 9.11**. The boundary is AC 9.11-1 (`epics.md:2469-2470`): "the inbox item carries the
  User's words in `text` and the link in `ref`", and CAP-11 (`SPEC.md:147-151`).
- Boundary: AC 9.11-1; CAP-11; the record already holds both fields (`P_INBOX_ITEM.schema.json`).
- Owner Story: **9.11**. Blocks it: **yes**. The Agent reads the answer, not the record: a field the answer omits
  never reaches the Agent, so the AC cannot pass.
- Evidence: AC 9.11-1; `_api.json:1386` (the `agent.inbox` item closes with `additionalProperties: false` and
  names no `text` or `detail`).
- Why no new decision: CAP-11 and the record decide the content; the answer mirrors it.

File: `designs/03-ingress-api/_api.json:1401` (the `agent.inbox` answer item, after `summary`).

OLD:

```
              "summary": {
                "type": "string"
              }
            },
            "required": [
              "id",
              "time",
              "item",
              "ref",
              "summary"
            ],
```

NEW:

```
              "summary": {
                "type": "string"
              },
              "text": {
                "type": "string",
                "minLength": 1,
                "maxLength": 4000,
                "description": "The User's own words for a `user-reply`, `user-review` or `user-issue` item, as written on GitHub, cut at 4000 characters; `ref` keeps the link (CAP-11)"
              },
              "detail": {
                "type": "string",
                "minLength": 1,
                "maxLength": 4000,
                "description": "The failing check's summary and the last lines of its output, on the Delivery Manager's item about a red check, cut at 4000 characters; `ref` keeps the check link (Story 9.12)"
              }
            },
            "required": [
              "id",
              "time",
              "item",
              "ref",
              "summary"
            ],
```

Both fields are optional, so an item with neither keeps its old shape, and `required` is unchanged. The
descriptions are word for word the record's, so a reader compares one sentence, not two.

**Note — a denied `AskUserQuestion` writes no `guard.alert`.** `P_ALERT.rule` has five values and none names a pane
question (`protected-path`, `holdout-read`, `gh-write`, `not-factory-session`, `runtime-mismatch`); the hook's answer
already carries `CF208` and its message, so a second record would duplicate the fact and need a sixth rule value.
AC 9.11-2 asks only for the `CF208` deny (`epics.md:2472-2473`), and AD-9 keeps the alert for a deny that would
otherwise be silent. No schema change follows.

### C12 — A Plan PR can be a draft assigned to the User

- Tier: **detail inside AC 9.11**. The boundary is AC 9.11-3 (`epics.md:2475-2476`): "it opens the Plan PR as a
  draft with the read-back and the question at the top, assigned to the User", and RD-6
  (`reliability-decisions.md:68-72`).
- Boundary: AC 9.11-3; RD-6.
- Owner Story: **9.11**. Blocks it: **yes**. `celestia pr open` refuses an unknown field
  (`additionalProperties: false`), so the PO cannot ask for a draft or an assignee.
- Evidence: AC 9.11-3; RD-6; `_api.json:3600-3631` (the request without either field).
- Why no new decision: RD-6 decides both; the request and the egress row omit them.

**C12.1 — `designs/03-ingress-api/_api.json:3631`** (the `agent.pr.open` request; two optional properties, after
`story_id`).

OLD:

```
        "story_id": {
          "$ref": "common:storyId",
          "description": "Factory Story id. Required for `story` and `setup`; the runner writes a Setup Story's `done` on the `main` → `staging` sync"
        }
      },
```

NEW:

```
        "story_id": {
          "$ref": "common:storyId",
          "description": "Factory Story id. Required for `story` and `setup`; the runner writes a Setup Story's `done` on the `main` → `staging` sync"
        },
        "draft": {
          "type": "boolean",
          "description": "Open the PR as a draft (RD-6): the PO's Plan PR with the split question, assigned to the User"
        },
        "assignee": {
          "type": "string",
          "minLength": 1,
          "description": "GitHub login to assign the PR to (RD-6): the User's `user_github_login` for a Plan PR's split question; absent means no assignee"
        }
      },
```

Both are optional, so every existing call keeps its meaning.

**C12.2 — `designs/04-egress-api/github.md:30`** (the Open PR command row).

OLD:

```
| Open PR | `gh pr create --repo <r> --head <branch> --base <base> --title <title> --body-file -` | ... |
```

NEW:

```
| Open PR | `gh pr create --repo <r> --head <branch> --base <base> --title <title> --body-file - --draft --assignee <login>` | ... |
```

**C12.3 — `designs/04-egress-api/github.md:61`** (the Field sources table; two rows after the Open PR body row).

```
| Open PR | `--draft` | `celestia pr open` `draft` (RD-6) | present only when the request sets `draft: true` |
| Open PR | `--assignee` | `celestia pr open` `assignee` (RD-6) | present only when the request names a login; a Plan PR's split question goes to the User |
```

The command row shows both flags; the Field sources rows say when each one is present, so a Story PR keeps a normal,
unassigned, non-draft PR.

### C13 — The GitHub reads carry the words

- Tier: **detail inside AC 9.11**. The boundary is AC 9.11-1 (`epics.md:2469-2470`) and CAP-11: a body that is not
  read cannot become `inbox.item.text`.
- Boundary: AC 9.11-1; CAP-11; D21 (the watch).
- Owner Story: **9.11**. Blocks it: **yes**. The watch cannot fill `text` from a field the read does not name.
- Evidence: `github.md:47` named `comments[]` and `reviews[]` fields but no `body`; the escalation and issue reads
  already name it (`:46`, `:48`).
- Why no new decision: CAP-11 decides the content; the field list omits it.

**C13.1 — `designs/04-egress-api/github.md:47`** (the Watch PRs row, Read field list).

OLD:

```
`comments[]` by the User; `reviews[].id`, `author.login`, `state`, `submittedAt`
```

NEW:

```
`comments[]` by the User with `body`; `reviews[].id`, `author.login`, `state`, `submittedAt`, `body`
```

**C13.2 — `designs/01-project-structure/shared-domain.md:132`** (the `GitHubApi` interface row).

OLD:

```
`issue_comments(n)`, `pull_comments(n)`, `pull_reviews(n)`, `pull_comment_bodies(n)`
```

NEW:

```
`issue_comments(n)`, `pull_comments(n)`, `pull_reviews(n)` (each returns the comment or review `body`), `pull_comment_bodies(n)`
```

The other two watch reads already carry the field: `gh issue view --json comments` with `comments[].body`
(`github.md:46`) and `gh issue list … --json …,body` (`:48`). `gh pr view --json comments` returns each comment
with `body`; the row now names it, so the read cannot drop it.

### C14 — A draft Plan PR can be made ready before the merge

- Tier: **detail inside AC 9.11-3**. The boundary is RD-6 (`reliability-decisions.md:68-72`), which opens the Plan
  PR as a draft, and AD-16, which merges a Plan PR on the Decision Record.
- Boundary: AC 9.11-3; RD-6; AD-16 (the merge path).
- Owner Story: **9.11**. Blocks it: **yes**. `gh pr merge` refuses a draft PR, and the egress table has no row that
  marks one ready, so the split flow dead-ends after the User's answer.
- Evidence: RD-6; `github.md:40` (the merge row, no ready row).
- Why no new decision: RD-6 decides the draft; a ready step is the only way that PR can reach the merge.

**C14.1 — `designs/04-egress-api/github.md:31`** (the Read PR row).

OLD:

```
| Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title` | gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `headRefName`, `baseRefName`, `state`, `mergedAt`, `title` | — |
```

NEW:

```
| Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title,isDraft` | gate | `ExecuteRequestUseCase` (`grade`, `merge`) | `headRefOid`, `headRefName`, `baseRefName`, `state`, `mergedAt`, `title`, `isDraft` | — |
```

**C14.2 — `designs/04-egress-api/github.md:40`** (a new write row before Merge).

OLD:

```
| Merge | `gh pr merge <n> --repo <r> --squash --match-head-commit <sha> --subject <title>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | exit code | `gh pr view` shows `mergedAt` set → done |
```

NEW:

```
| Ready a draft PR | `gh pr ready <n> --repo <r>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler, when `read_pr` answers `isDraft` | exit code | — (readying twice is harmless) |
| Merge | `gh pr merge <n> --repo <r> --squash --match-head-commit <sha> --subject <title>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | exit code; a draft PR is marked ready first with `gh pr ready` | `gh pr view` shows `mergedAt` set → done |
```

**C14.3 — `designs/01-project-structure/shared-domain.md:132`** (the `GitHubApi` interface row).

OLD:

```
`merge_pr(pr, sha, subject)`, `find_comment(n, key, review_thread)`
```

NEW:

```
`merge_pr(pr, sha, subject)`, `ready_pr(n)`, `find_comment(n, key, review_thread)`
```

The design package has no `06-data-modeling/github-objects` file and describes no `PullRequestState` value object,
so no field lives there to extend; the two egress rows and the interface method carry the fact.

### C15 — The `CF208` sentence names the Role's own path

- Tier: **detail inside AC 9.11-2**. The boundary is AC 9.11-2 (`epics.md:2472-2473`): the hook denies an
  `AskUserQuestion` call with `CF208`.
- Boundary: AC 9.11-2; AD-23 (which Role may open an Escalation).
- Owner Story: **9.11**. Blocks it: **no**. The code, name and status stay; only the route in the message changes.
- Evidence: `error-codes.md:25`; AD-23's Role rows. The PO may not call `escalation.open`, so the old message sent
  the one Role with a split question to a command it cannot use.
- Why no new decision: the deny is decided; the message must name a route its reader can take.

File: `designs/01-project-structure/error-codes.md:25` (the `CF208` row).

OLD:

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: `celestia escalation open`, or the Plan PR for the split; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
```

NEW:

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: the Plan PR for a split, or an Escalation your Role may open; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
```

One sentence, two routes, neither promised to a Role that cannot use it. The status `refused`, the code and the
name are unchanged.

### C16 — The `CF208` sentence names a route every Role has

- Tier: **detail inside AC 9.11-2**. The boundary is AC 9.11-2 (`epics.md:2472-2473`).
- Boundary: AC 9.11-2; AD-23 (which Role may open an Escalation).
- Owner Story: **9.11**. Blocks it: **no**. Code, name and status stay.
- Evidence: `03-ingress-api/agent-commands.md:46-50` — only `delivery-manager`, `review-lead` and
  `operations-director` hold `escalation open`; `po`, `architect`, `dev` and `validator` do not. C15's route "an
  Escalation your Role may open" named a command four Roles cannot run.
- Why no new decision: the deny is decided; the message names the one Role that raises every Escalation the others
  need, so every reader has a route.

File: `designs/01-project-structure/error-codes.md:25` (the `CF208` row).

OLD:

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: `celestia escalation open`, or the Plan PR for the split; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
```

NEW:

```
| refused | CF208 | `PANE_QUESTION_DENIED` | Ask the User on GitHub: the Plan PR for a split, or an Escalation the Delivery Manager raises; a question in your pane reaches nobody | `PreToolUse` hook (CAP-11, J6) |
```

The tree held the pre-C15 wording when C16 was applied (see E15), so this OLD is the row as it stood, and C16
supersedes C15's sentence.

### C17 — The inline-comment read is named

- Tier: **detail inside AC 9.11-1**. The boundary is AC 9.11-1 (`epics.md:2469-2470`): a comment on a waiting PR
  becomes a `user-reply` item that carries the words and the link.
- Boundary: AC 9.11-1; CAP-11; D21 (the watch).
- Owner Story: **9.11**. No behaviour change: `watch_github_usecase` already calls `pull_inline_comments(pr)`, and
  the verifier passed it. The two documents do not name the call or its endpoint.
- Evidence: `shared-domain.md:132` lists `pull_comments`, `pull_reviews` and `pull_comment_bodies` but no
  `pull_inline_comments`; `github.md:47` watches PR comments and reviews but not inline review comments.
- Why no new decision: the code and the AC decide the item; the interface row and the egress row lag behind.

**C17.1 — `designs/04-egress-api/github.md:48`** (a new Watch row, after the Watch PRs row).

```
| Watch PR inline review comments | `gh api repos/<r>/pulls/<n>/comments --paginate` | gate | `WatchGitHubUseCase` | `id`, `body`, `path`, `line`, `user.login`, `created_at` | one inline comment becomes a `user-reply` item keyed `review-comment:<id>`; its `ref` is the `#discussion_r<id>` permalink |
```

**C17.2 — `designs/01-project-structure/shared-domain.md:132`** (the `GitHubApi` interface row).

OLD:

```
`pull_comments(n)`, `pull_reviews(n)` (each returns the comment or review `body`), `pull_comment_bodies(n)`
```

NEW:

```
`pull_comments(n)`, `pull_reviews(n)` (each returns the comment or review `body`), `pull_inline_comments(pr)`, `pull_comment_bodies(n)`
```

The endpoint is the same one `find_comment` already reads for a thread reply, so the egress row adds no new command
shape. The item key and the permalink are in the row's last cell, which is where a reader looks for how the watch
turns a GitHub object into an inbox item.

### C18 — A planned dependency is not a risk flag

- Tier: **detail inside AC 9.12-3**. The boundary is AC 9.12-3 (`epics.md:2496-2497`): "adding that package raises
  no risk flag, and a package outside the list does", and RD-8 (`reliability-decisions.md:79-81`).
- Boundary: AC 9.12-3; RD-8; `factory-plan.schema.json` `stories[].dependencies`.
- Owner Story: **9.12**. Blocks it: **no**. The code follows RD-8; the rule table states the opposite, so a reader
  would "fix" the rule to match the sentence.
- Evidence: `shared-domain.md:49`; RD-8; the plan schema's `dependencies`.
- Why no new decision: RD-8 is accepted and the AC tests it; the row is the last place that disagrees.

File: `designs/01-project-structure/shared-domain.md:49` (the `risk_flags` row; the only `risk_flags` wording in the
file).

OLD:

```
| `risk_flags` | diff, `always_review` globs, Quality Contract diff → list of flags; an added dependency always raises `unplanned-dependency`, and the Delivery Manager states in the PR thread why a planned one is planned | FR-33, AD-18 |
```

NEW:

```
| `risk_flags` | diff, `always_review` globs, Quality Contract diff, and the Story's planned packages (`factory-plan.yaml` `stories[].dependencies`) → list of flags; an added package inside that list raises nothing, and one outside it raises `unplanned-dependency` (RD-8) | FR-33, AD-18, RD-8 |
```

The input list gains the planned packages, because the rule cannot answer "planned or not" without them. The
requirements cell gains RD-8, which is where the rule comes from.

### C19 — A worktree record can say `setup`

- Tier: **detail inside AC 9.4-1**. The boundary is AC 9.4-1 (`epics.md:2307-2308`): "dispatch creates
  `work/lab-<n>/story-<id>/` on `setup/<slug>` from `main` and records `kind: setup` in `worktrees.json`".
- Boundary: AC 9.4-1; AD-23's Setup row.
- Owner Story: **9.4**. Blocks it: **yes**. The schema closes `kind` to four values, so the record the AC asks for
  is invalid.
- Evidence: `worktrees.schema.json:31-38`; AC 9.4-1; `worktrees.jsonc:9` (the comment repeats the four values).
- Why no new decision: AD-23 and the AC name the value; the schema omits it.

File: `designs/06-data-modeling/worktrees.schema.json:31` (the `kind` enum).

OLD:

```
          "kind": {
            "enum": [
              "staging",
              "story",
              "validator",
              "role"
            ]
          },
```

NEW:

```
          "kind": {
            "enum": [
              "staging",
              "story",
              "setup",
              "validator",
              "role"
            ]
          },
```

Same change in the source comment at `worktrees.jsonc:9`: `// staging | story | setup | validator | role`. The
example needs no edit: `setup` is a fourth Story worktree kind, and one example already shows a Story worktree.

### C20 — A setup Story's claim records the `main` SHA

- Tier: **detail inside AC 9.4-1**. The boundary is AC 9.4-1: a setup Story starts "on `setup/<slug>` from `main`".
- Boundary: AC 9.4-1; AD-23's Setup row (`setup/<slug>` from `main`); AD-6/AD-7 (the Story merge and sync land on
  `staging`, so a setup Story's baseline is `main`).
- Owner Story: **9.4**. Blocks it: **yes**. A `kind: setup` claim would record the `origin/staging` commit, so its
  `baseline_revision` and the `done` diff would compare against the wrong tree.
- Evidence: `P_RUN_STATE.schema.json:38`; `_api.json:2423` (the `agent.run.set` `sha`, no description); AC 9.4-1.
- Why no new decision: AD-23 decides the base; the `sha` descriptions name `origin/staging` for every Story.

**C20.1 — `designs/02-factory-records/P_RUN_STATE.schema.json:38`** (the `sha` description).

OLD:

```
      "description": "The SHA the state is about: the `origin/staging` commit the Story worktree starts from on `claimed`; the validated, reviewed or graded SHA from `validating` on"
```

NEW:

```
      "description": "The SHA the state is about: on `claimed`, the `origin/staging` commit a `feature` or `fix` Story worktree starts from, or the `origin/main` commit a `kind: setup` Story worktree starts from (AD-23); the validated, reviewed or graded SHA from `validating` on"
```

**C20.2 — `designs/03-ingress-api/_api.json:2423`** (the `agent.run.set` `sha`; the field gains a description).

OLD:

```
        "sha": {
          "$ref": "common:sha"
        },
```

NEW:

```
        "sha": {
          "$ref": "common:sha",
          "description": "The SHA the new state is about: on `claimed`, the `origin/staging` commit a `feature` or `fix` Story starts from, or the `origin/main` commit a `kind: setup` Story starts from (AD-23); from `validating` on, the validated, reviewed or graded SHA"
        },
```

Field names are unchanged: `sha`, `baseline_revision` and `kind` keep their names; only the value rule for
`kind: setup` changes. `tools/render_records.py` rebuilds `run.state-changed.md` and
`tools/render_api.py` rebuilds `rpc/agent.run.set.md`.

### C21 — Publish owns `gate/wiki/`

- Tier: **detail inside D17 and the layout**. The boundary is D17 (`designs/README.md`, the Wiki publish root) and
  AD-5/AD-1 (the runner owns its worktrees).
- Boundary: D17; AD-1; the layout section of `01-project-structure/README.md`.
- Owner Story: **9.4** (the observed defect: a refused publish left the plan read on a wiki branch and stalled every
  re-dispatch; the fix is in the publish path).
- Blocks it: **no**. The code now uses `gate/wiki/`; the layout names `state/` and `merge/` only.
- Evidence: `PublishWikiHandler` reset `gate/merge` to `origin/wiki/<date>` on a refused publish, so the plan read
  read the wiki branch; the code now resets `gate/wiki/` and keeps `merge/` on `origin/staging`.
- Why no new decision: the defect is fixed and verified; the layout must name the path the code uses.

File: `designs/01-project-structure/README.md:129` (the `gate/` line of "Layout on the User's Mac").

OLD:

```
├── gate/                           # runner clone: state/ (factory/state, holds .factory/) + merge/
```

NEW:

```
├── gate/                           # runner clone: state/ (factory/state, holds .factory/), merge/ (plan and board read), wiki/ (Wiki publish)
```

Same clause, one sentence after the code block:

```
Each shared gate worktree has one owner: `gate/merge/` stays on `origin/staging` for the plan and board read, and
`gate/wiki/` holds the Wiki publish at `origin/wiki/<date>`; a refused publish resets `gate/wiki/`, never
`gate/merge/` (D17).
```

**C21.2 — `designs/01-project-structure/shared-domain.md:38`** (the `FactoryHome` path list).

OLD:

```
..., `gate`, `state_worktree`, `factory_root` (= `gate/state/.factory`); ...
```

NEW:

```
..., `gate`, `state_worktree`, `wiki_worktree`, `factory_root` (= `gate/state/.factory`); ...
```

One `gate/` folder, three worktrees, one owner each, so a refused publish cannot disturb the plan read.

### C22 — `CF610` names the duplicate setup slug

- Tier: **detail inside AC 9.4-1**. The boundary is AC 9.4-1 (`epics.md:2307-2308`), which fixes a setup Story's
  branch to `setup/<slug>`; two Stories cannot hold one branch.
- Boundary: AC 9.4-1; AD-23's Setup row; `CF610` (`error-codes.md:57`).
- Owner Story: **9.4**. Blocks it: **no**. The plan read refuses a duplicate setup slug with `CF610`; the message
  lists the other plan rules but not this one.
- Evidence: the plan read refuses a `setup/<slug>` another Story holds with `CF610`; `error-codes.md:57` lists seven
  rules and omits it.
- Why no new decision: the refusal and its code are decided; the message names one rule fewer than the rule set.

File: `designs/01-project-structure/error-codes.md:57` (the `CF610` row).

OLD:

```
... a Story whose id or unit does not match its flow, an ambiguous spec file, or a schema violation; the message names the Story id, the cycle, or the JSON path; ...
```

NEW:

```
... a Story whose id or unit does not match its flow, a setup slug another Story holds, an ambiguous spec file, or a schema violation; the message names the Story id, the slug, the cycle, or the JSON path; ...
```

Code, name and status stay. The message names the slug, so the reader learns which value collided.

### C23 — A launchd reload that survives its caller

- Tier: **detail inside AC 9.13-2**. The boundary is AC 9.13-2 (`epics.md:2540-2542`): after a runner change merges,
  the runner "restarts from the new runtime, adopts the live sessions, and the next request runs the new code", and
  AD-1 requires that restart.
- Boundary: AC 9.13-2; AD-1; the deployed-runtime rule (`runtime/<sha>/`).
- Owner Story: **9.13**. Blocks it: **yes**. `restart` boots the job out mid-call, so the calling runner dies before
  it returns; no interface method gives the restart to a process that outlives it.
- Evidence: `shared-domain.md:145` names `restart` only; the loop must reload after its state commit.
- Why no new decision: AD-1 requires the restart; the interface lacks the call that can perform it.

File: `designs/01-project-structure/shared-domain.md:145` (the `LaunchdApi` row).

OLD:

```
| `LaunchdApi` | `MacosLaunchdApi` | `write_plist(job) -> path`, `restart(label, plist)` (...) — `celestia start` only |
```

NEW:

```
| `LaunchdApi` | `MacosLaunchdApi` | `write_plist(job) -> path`, `restart(label, plist)` (...) — `celestia start` only; `reload_after_exit(label, plist)` — one detached child waits for the runner process to exit, then boots the job out and back in with the plist that names the deployed runtime, so a restart survives its caller (AD-1); the runner writes nothing after the call, and the `loop` performs it at its end, after the state commit |
```

One child, one job: the child outlives the runner, so the bootout and bootstrap complete after the runner's last
write, and the new job starts on `runtime/<sha>/`. The runner does not write after the call, and the `loop` issues it
at its end, after the state commit.

### C24 — The inbox hides an old notice; the tripwire ignores an exclude pathspec

- Tier: **detail inside AC 9.1-2 and 9.1-5**. The boundaries are AC 9.1-2 (`epics.md:2227-2229`) and AC 9.1-5
  (`epics.md:2245-2246`); RD-4 (`reliability-decisions.md:35-45`) and AD-10 decide both behaviours.
- Boundary: AC 9.1-2, AC 9.1-5; RD-4; AD-10.
- Owner Story: **9.1**. Blocks it: **no**. The code implements both rules; the two rows state them incompletely.
- Evidence: `modules.md:285` says only "returns the unacked items and acks them"; `hooks.md:50` already carries the
  exclude-pathspec sentence from C5.3.
- Why no new decision: RD-4 and AD-10 decide both; the rows lag behind.

**C24.1 — `designs/01-project-structure/modules.md:285`** (the `ReadInboxUseCase` row).

OLD:

```
| `ReadInboxUseCase` | `agent.inbox` | Returns the caller's unacked items and acks them | `InboxPresenter` |
```

NEW:

```
| `ReadInboxUseCase` | `agent.inbox` | Returns the caller's unacked items and acks them; a shutdown `notice` carries the `session_id` it was written for, and one written before the caller's latest `session.started` is hidden and acked in the same call, whose answer then holds the next item (RD-4) | `InboxPresenter` |
```

**C24.2 — `designs/05-claude-code-integration/hooks.md:50`** (the holdout note).

The sentence the clause asks for is already there, added by C5.3: "A `Bash` exclude pathspec (`:!`, `:(exclude)`) is
not a holdout read: it denies nothing, writes no `guard.alert` and sets no `holdout_read` (AD-10, Story 9.1)." No
line changes; C24 records that the two clauses ask for the same sentence.

### C25 — `CF210 OUTSIDE_WORKTREE`

- Tier: **technical-design contract**. The error catalogue is part of the design package.
- Boundary: AC 9.14-4 (`epics.md:2543-2544`): "the refusal says the path is outside the worktree", and AD-9's deny
  rule for a `PreToolUse` hook.
- Owner Story: **9.14**. Blocks it: **yes**. The hook carries an `ErrorCode` and a message; no code names an
  outside-worktree write, so the refusal cannot say the reason the AC asks for.
- Evidence: AC 9.14-4; `error-codes.md` ends the 200 block at `CF209`; `hooks.md:33` lists three deny codes and no
  outside-worktree answer.
- Why no new decision: the AC names the refusal and its sentence; the catalogue omits the code.

File: `designs/01-project-structure/error-codes.md:27` (new row, after `CF209` at `:26`).

OLD:

```
| refused | CF209 | `GUARD_UNPARSEABLE` | This command cannot be read by the guard; rewrite it in a form the guard can parse, or run the write through `celestia` | `PreToolUse` hook (AD-10) |
```

NEW:

```
| refused | CF209 | `GUARD_UNPARSEABLE` | This command cannot be read by the guard; rewrite it in a form the guard can parse, or run the write through `celestia` | `PreToolUse` hook (AD-10) |
| refused | CF210 | `OUTSIDE_WORKTREE` | This path is outside your worktree; write only inside the worktree the runner gave you | `PreToolUse` hook (AD-9) |
```

**C25.2 — `designs/05-claude-code-integration/hooks.md:33`** (the `PreToolUse` row's Does cell).

OLD:

```
Denies a Protected write (`protected_path`, `CF202`), a holdout read (`holdout_path`, `CF203`) a `gh` write (`gh_write_command`, `CF204`) or any `AskUserQuestion` call (`CF208`): no User watches a pane; reports each deny
```

NEW:

```
Denies a Protected write (`protected_path`, `CF202`), a holdout read (`holdout_path`, `CF203`), a `gh` write (`gh_write_command`, `CF204`), a command the guard cannot parse (`CF209`), a write outside the session's worktree (`CF210`), or any `AskUserQuestion` call (`CF208`): no User watches a pane; reports each deny
```

The row names every answer the tripwire gives, so a reader can find each code's cause in one place. The missing
comma after `CF203` is added with the list.

### C26 — `CF614 SKILL_MISSING`

- Tier: **technical-design contract**. The error catalogue is part of the design package.
- Boundary: CAP-6 (`SPEC.md`, a capability with a `CF` code and one sentence) and AC 9.6's start refusal, which
  asks for a named missing skill.
- Owner Story: **9.6**. Blocks it: **yes**. The check refuses a missing skill; no 600 code names it, so the answer
  cannot name the skill, the path and the command.
- Evidence: `error-codes.md` ends the 600 block at `CF613`; `CF607` covers a missing tool only.
- Why no new decision: CAP-6 asks for the code and the sentence; the catalogue omits the code.

File: `designs/01-project-structure/error-codes.md:62` (new row, after `CF613` at `:61`).

OLD:

```
| failed | CF613 | `VIEW_FAILED` | The iTerm2 view could not open; the message names the reason and the manual command, and shows no AppleScript text | `celestia open`, `celestia start` |
```

NEW:

```
| failed | CF613 | `VIEW_FAILED` | The iTerm2 view could not open; the message names the reason and the manual command, and shows no AppleScript text | `celestia open`, `celestia start` |
| refused | CF614 | `SKILL_MISSING` | A skill this Role needs is not installed in the product; install BMAD-METHOD 6.12.4 in `<path>` with `npx bmad-method@6.12.4 install`, then run the check again | `celestia install-check`, `celestia start` |
```

**C26.2 — `designs/01-project-structure/error-codes.md:65`** (one sentence before `## Status mapping`).

```
A missing Skill is `CF614`; a missing tool stays `CF607`. The message names the skill, the product path and the command.
```

Two refusals, two causes: a tool on the machine is `CF607`; a skill in the product is `CF614`. A reader who meets
one code learns where the other one applies.

### C27 — One pane option per Agent

- Tier: **detail inside AC 9.7-1…9.7-3 and RD-5**. The boundaries are AC 9.7-1 (`epics.md:2382-2386`, one pane per
  Agent), AC 9.7-2 (`:2388-2389`, the kept pane) and AC 9.7-3 (`:2391-2392`, a destroyed Lab closes its panes);
  RD-5 (`reliability-decisions.md:55-65`).
- Boundary: AC 9.7-1…9.7-3; RD-5.
- Owner Story: **9.7**. Blocks it: **no**. The code writes and reads the option; the egress doc names only the
  placeholder option, so no row says how the runner finds an Agent's kept pane.
- Evidence: `tmux.md:8` opens a pane and sets no session option; `:9` names `@celestia-placeholder` only; `:18`
  closes "a pane" without saying which.
- Why no new decision: RD-5 keeps a pane and closes it on destroy; the option is the only way to find it after a
  relaunch, crash or runtime restart.
- Decision date: C27 was settled by the leader in autonomous mode on 2026-12-05. It is not part of the User's
  2026-12-04 answers, which covered C1–C26.

**C27.1 — `designs/04-egress-api/tmux.md:8`** (the Open an Agent pane row; the option is set after the layout).

OLD:

```
... Then `set-option -w -t factory:<tab> automatic-rename off` and `select-layout -t factory:<tab> tiled` | `LaunchSessionCommand` | ...
```

NEW:

```
... Then `set-option -p -t <pane> @celestia-session <session_id>` (a refusal kills the new pane and answers `CF999`), `set-option -w -t factory:<tab> automatic-rename off`, `set-option -w -t factory:<tab> remain-on-exit on`, `select-layout -t factory:<tab> tiled`, and only then the placeholder drop: the runner finds the pane again by that option, so a relaunch, a crash resume or a runtime restart replaces the kept pane instead of splitting beside it (RD-5). The runner is the only writer of the option; the CLI reads it | `LaunchSessionCommand` | ...
```

**C27.2 — `designs/04-egress-api/tmux.md:10`** (new read row, after List panes).

```
| Find a session's pane | `tmux -L celestia list-panes -s -t factory -F '#{pane_id} #{?@celestia-session,#{@celestia-session},-} #{pane_pid}'` | `LaunchSessionCommand`, `RefreshSessionStatusUseCase`, `StopSessionCommand` | the pane whose option equals the session id; an untagged pane is accepted only when its `#{pane_pid}` equals the session's recorded pid, and it takes the option on the next write; a `-` keeps one field for the empty option; no line means the pane is gone |
```

**C27.3 — `designs/04-egress-api/tmux.md:18`** (the Close a pane row).

OLD:

```
| Close a pane | `tmux -L celestia kill-pane -t <pane>` when the Lab is destroyed (`lab-destroyed`), or after a launch that failed once its pane opened | `DestroyLabCommand`, `LaunchSessionCommand` | exit code |
```

NEW:

```
| Close a pane | `tmux -L celestia kill-pane -t <pane>` when the Lab is destroyed (`lab-destroyed`): every pane whose `@celestia-session` names a Lab Agent, plus an untagged pane whose `#{pane_pid}` is a registered Lab Agent's; a recorded pane id alone is never killed; or after a launch that failed once its pane opened | `DestroyLabCommand`, `LaunchSessionCommand` | exit code |
```

**C27 amendment — fix round 3.** The implemented write order is the option, then `automatic-rename off`,
`remain-on-exit on`, the layout, and the placeholder drop; the option write is checked and a refusal kills the
pane. The find row reads three fields with a `-` sentinel and accepts an untagged pane by `#{pane_pid}`; the close
row uses the same option-or-pid rule and never a bare pane id. This is C27's detail, settled with it on
2026-12-05.

The option is pane-scoped (`-p`), so a tab's other panes keep their own values, and the placeholder's
`@celestia-placeholder` stays a separate key. One writer (the runner) and one reader (the CLI for the placeholder)
per option.

### C28 — The view judges the iTerm2 window

- Tier: **detail inside AC 9.8-3 and 9.8-4**. The boundaries are AC 9.8-3 (`epics.md:2418-2419`, an open works with
  a stale client) and AC 9.8-4 (`:2421-2422`, a refused view answers a `CF` code, one sentence, no raw AppleScript),
  plus D26 and D11.
- Boundary: AC 9.8-3, AC 9.8-4; D26; D11.
- Owner Story: **9.8**. Blocks it: **no**. The code probes the window and answers `CF613`; the rows name neither, and
  three rows still show `osascript -e`.
- Evidence: `shared-domain.md:141` has `open_window` only; `user-control.md:9` says the open happens; `macos-host.md:25`
  and `user-control.md:26` show `-e`.
- Why no new decision: D26 and FR-43 decide both; the interface and the view rows lag behind.

**C28.1 — `designs/01-project-structure/shared-domain.md:141`** (the `ItermApi` row).

OLD:

```
... `open_window(command) -> str | None` (None: the window opened; else the reason in plain words) — `celestia start` and `celestia open` only (D26) |
```

NEW:

```
... `open_window(command) -> str | None` (None: the window opened; else the reason in plain words) — `celestia start` and `celestia open` only (D26); `window_open() -> bool` — true when an iTerm2 window exists, probed through `System Events` on the running process, so a status check never launches iTerm2 as a side effect |
```

**C28.2 — `designs/03-ingress-api/user-control.md:9`** (the `celestia open` row).

OLD:

```
| "open the factory" | `celestia open` | none: opens the iTerm2 view (D26) | FR-2 |
```

NEW:

```
| "open the factory" | `celestia open` | none: opens the iTerm2 view (D26); a refused or failed open answers `CF613` with one sentence and no AppleScript text, while a missing app or the settings pair keeps the printed attach command and exit 0 | FR-2 |
```

**C28.3 — `designs/03-ingress-api/user-control.md:26`** and **`designs/04-egress-api/macos-host.md:25`** (the view
command). Both name `osascript -e`; D11 requires a file.

OLD (each):

```
osascript -e 'tell application "iTerm2" to create window with default profile command "sh -lc '<attach>'"'
```

NEW:

```
osascript <file> — the CLI writes the tell block to a file and runs it, never -e (D11)
```

**C28.4 — `designs/04-egress-api/macos-host.md:31`** (the Failure row).

OLD:

```
iTerm2 missing, automation refused (...), osascript timeout, or no factory session after the wait: the summary ends with "Open the Factory view with: ..."; exit 0; ...
```

NEW:

```
automation refused or osascript timeout: the answer is CF613 with one sentence and the manual command, and no raw AppleScript text; iTerm2 missing or no factory session after the wait: the summary ends with "Open the Factory view with: ..."; exit 0
```

A refused view is a failure with a code; a missing app or an absent tmux session is the documented fallback, which
still exits 0 with the attach line.

### C29 — The view's exits and probe (leader decision, 2026-12-05, amended 2026-12-07)

- Tier: **detail inside AC 9.8-4**. The boundary is AC 9.8-4 (`epics.md:2421-2422`), plus D26 and D11.
- Decision: the leader settled it under autonomous mode on 2026-12-05, after round 1's H5, and amended it on
  2026-12-07 to match the code as `review-blind-hunter-r3-s9-8.md` reports it.
- Owner Story: **9.8**. No behaviour change: the rows record what the code does.
- Evidence: `user-control.md:9`, `:23`, `:26`; `macos-host.md:25`, `:32`; `shared-domain.md:141`;
  `configuration.md:114`.

The four rules, as the rows now state them:

1. **Exits.** `celestia open` alone answers `CF613` and exits 1. `celestia start` answers `CF000` (it started), keeps
   its `Started.` result, and its sentence names `CF613`; it exits 0.
2. **Probe.** `window_open()` asks `System Events`. The bound is per process: the first probe in each `celestia`
   process waits up to 60 s for the macOS Automation grant, and later calls in that process end at 2 s. The grant is a
   one-time setup step for each calling app; a dismissed prompt is a 60 s wait followed by the manual grant. A failed
   probe answers unknown (`None`), never "no window", so an unanswered probe opens the view.
3. **Script file.** The tell block is written under `~/.celestia`, the parent of every Factory home, mode `0600`,
   removed in `finally`, and run with `osascript <file>` only.
4. **launchd.** A job counts as loaded unless `launchctl print` answers exit 113; any other launchctl failure keeps
   `CF601`.

**C29.1 — `designs/01-project-structure/configuration.md:114`** (the probe timeout row).

OLD:

```
| iTerm2 window probe timeout | 2 s (`ITERM_PROBE_TIMEOUT`) | ... |
```

NEW:

```
| iTerm2 window probe timeout | per process: the first probe up to 60 s, later calls 2 s (`ITERM_PROBE_TIMEOUT`) | `[ASSUMPTION]`: `System Events` answers in milliseconds once the macOS Automation grant exists; the grant is a one-time setup step for each calling app, so the first probe in each `celestia` process may wait up to 60 s for the prompt, later calls in that process end at 2 s, a dismissed prompt is a 60 s wait followed by the manual grant, and an unanswered probe opens the view |
```

**C29.2 — `designs/04-egress-api/macos-host.md:25`** (the Command row; the file's path, mode and cleanup).

```
... the file is written under `~/.celestia`, the parent of every Factory home, mode `0600`, and removed in `finally`, so a failed run leaves no script behind; ...
```

The other three rules already sit in the rows the build edited: exits in `user-control.md:9` and `:26` and
`macos-host.md:32`; the `None` probe in `shared-domain.md:141`; `launchctl print` 113 in `user-control.md:23`. C29
records them and adds the two missing facts.

**Amendment — review round 3, 2026-12-07.** `review-blind-hunter-r3-s9-8.md` found three mismatches, and the code was
right in each case: the 60 s bound applies to the first probe in each `celestia` process, not to the first probe ever;
the script's parent is `~/.celestia`, not `~/.celestia/<repo>/`; and `start` answers `CF000`, with the sentence naming
`CF613`. C29.1, C29.2 and `user-control.md:26`, `macos-host.md:32` now say exactly that. The Automation grant is a
one-time setup step, and a dismissed prompt costs one 60 s wait followed by the manual grant.

### C30 — `control.status` carries the ended Agents

- Decision: the leader settled this clause in autonomous mode on 2026-12-05.
- Tier: **detail inside AC 9.9-3**. The boundary is AC 9.9-3 (`epics.md:2438-2439`): "the summary names every Agent it
  terminated and why".
- Boundary: AC 9.9-3; AD-1 (the stop path).
- Owner Story: **9.9**. Blocks it: **yes**. G2 requires the stop's ended Agents in the answer, and the answer has no
  field for them, so the CLI cannot print a line per Agent.
- Evidence: `_api.json` `control.status` output has `agents`, `budget_used`, `open_escalations`, `guard`,
  `health_problems` and `runtime_sha`, and no `ended`; `modules.md:42` names no stop record.
- Why no new decision: AC 9.9-3 asks for the names and reasons; the answer schema omits the carrier.

File: `designs/03-ingress-api/_api.json:4520` (the `control.status` answer, after `open_escalations`).

OLD:

```
        "open_escalations": {
          "type": "integer",
          "minimum": 0
        },
        "guard": {
```

NEW:

```
        "open_escalations": {
          "type": "integer",
          "minimum": 0
        },
        "ended": {
          "type": "array",
          "description": "The Agents the current or last stop terminated, read from the stop record; the runner prints one line per entry before the summary's terminal sentence",
          "items": {
            "type": "object",
            "properties": {
              "agent_id": { "$ref": "common:agentId" },
              "reason": { "type": "string", "minLength": 1 },
              "at": { "$ref": "common:date" }
            },
            "required": ["agent_id", "reason", "at"],
            "additionalProperties": false
          }
        },
        "guard": {
```

`ended` is optional, so a status before any stop keeps the old shape. Each entry names one Agent, the reason it ended
and the time, and the runner prints its lines before the terminal sentence. `modules.md:42` now says it reads the stop
record and prints them.

Rebuilt by `tools/render_api.py`: `rpc/control.status.md`, `rpc/control.status.schema.json`, `rpc/openrpc.json`.

### C31 — `lab-create` carries each member's pronouns

- Tier: **detail inside AC 9.10-2**. The boundary is AC 9.10-2 (`epics.md:2455-2456`): "the naming prompt returns
  pronouns for both members, and `lab.created` records them", and FR-37.
- Boundary: AC 9.10-2; FR-37; `P_LAB_CREATED` (which already holds `dev_pronouns` and `validator_pronouns`).
- Owner Story: **9.10**. Blocks it: **yes**. The DM's `lab-create` request carries names only, so the prompt's
  pronouns have no field to travel in and `lab.created` cannot record them.
- Evidence: `_api.json:3249` (`names` is three strings); `P_LAB_CREATED.schema.json:43-56` (the two pronoun fields).
- Why no new decision: FR-37 and the record require the pronouns; the request omits the carrier.

File: `designs/03-ingress-api/_api.json:3249` (the `agent.request` `names` property, `dev` and `validator`).

OLD:

```
            "dev": {
              "type": "string",
              "minLength": 1
            },
            "validator": {
              "type": "string",
              "minLength": 1
            }
```

NEW:

```
            "dev": {
              "description": "The Dev Agent's display name, or `{name, pronouns}` from the Lab naming prompt; a bare name reads `they/them` (FR-37)",
              "oneOf": [
                { "type": "string", "minLength": 1 },
                {
                  "type": "object",
                  "properties": {
                    "name": { "type": "string", "minLength": 1 },
                    "pronouns": { "type": "string", "minLength": 1, "maxLength": 40 }
                  },
                  "required": ["name", "pronouns"],
                  "additionalProperties": false
                }
              ]
            },
            "validator": {
              "description": "The App Validator's display name, or `{name, pronouns}` from the Lab naming prompt; a bare name reads `they/them` (FR-37)",
              "oneOf": [
                { "type": "string", "minLength": 1 },
                {
                  "type": "object",
                  "properties": {
                    "name": { "type": "string", "minLength": 1 },
                    "pronouns": { "type": "string", "minLength": 1, "maxLength": 40 }
                  },
                  "required": ["name", "pronouns"],
                  "additionalProperties": false
                }
              ]
            }
```

A string stays valid and reads `they/them`, so an existing caller keeps its meaning. The naming prompt returns both
values (name and pronouns), and `lab.created` records them in `dev_pronouns` and `validator_pronouns`. `lab` stays a
string: the tab name has no pronouns.

Rebuilt by `tools/render_api.py`: `rpc/agent.request.md`, `rpc/agent.request.schema.json`, `rpc/openrpc.json`.

### C32 — `request.submitted` carries the Lab pronouns

- Tier: **detail inside AC 9.10-2**. The boundary is AC 9.10-2 (`epics.md:2455-2456`) and FR-37; the build made the
  edit directly, and the proposal must carry it.
- Boundary: AC 9.10-2; FR-37; `P_LAB_CREATED` (the same two pronoun fields).
- Owner Story: **9.10**. No behaviour change: the record now holds the pronouns the request carries.
- Evidence: `P_REQUEST_SUBMITTED.schema.json:50-62` (the two optional fields); the runtime copies are byte-equal.
- Why no new decision: a crash replay of an interrupted `lab-create` must rebuild the exact `{name, pronouns}`
  request; with a bare `names` and no pronouns, the replay would format a display name twice.

**C32.1 — `designs/02-factory-records/P_REQUEST_SUBMITTED.schema.json:50`** (two optional properties, after `names`).

```
"dev_pronouns": { "type": "string", "minLength": 1, "maxLength": 40,
                  "description": "lab-create: the Dev Agent's pronouns, beside the bare name in `names` (FR-37)" },
"validator_pronouns": { "type": "string", "minLength": 1, "maxLength": 40,
                        "description": "lab-create: the App Validator's pronouns, beside the bare name in `names` (FR-37)" }
```

`names` stays bare: the display name and its pronouns sit side by side, so a replay rebuilds `{name, pronouns}` from
one record without re-parsing a formatted string. Both fields are optional, so every other request keeps its shape.

The runtime copies are equal: `cmp` reports no difference for
`runtime/celestia/shared/files/repositories/schemas/02-factory-records/P_REQUEST_SUBMITTED.schema.json` and
`request.submitted.schema.json`.

### C33 — A setup Story's status lives in its worktree

- Tier: **architecture**. AD-23 is an adopted AD; the User decided this on 2026-12-06 (option "worktree status,
  product-only PR").
- Boundary: FR-1; AD-6 and AD-7 (the `done` on the sync); AD-23's Setup row.
- Owner Story: **9.4**. Blocks it: **yes**. A setup Story's `in-review` lives only in its worktree; a reader of the
  committed spec would see `ready-for-dev` forever, and a PR that carried the spec would put a Ticket Tree file in a
  `main` PR.
- Evidence: AD-23's Setup row names the sync's `done` and no status source; `modules.md:178` read "spec status"
  without saying where.
- Why the User decided: two readings were possible (worktree status with a product-only PR, or a committed status
  change in the PR); AD-6/AD-7 only fit the first, and the User chose it.

**C33.1 — `ARCHITECTURE-SPINE.md:566`** (AD-23, one bullet after the write matrix).

```
- **Setup status lives in the worktree.** A `kind: setup` Story's spec status is read from its worktree, where the `in-review` flip stays uncommitted. The setup PR carries product files only, never a Ticket Tree file, and the committed spec on `main` stays `ready-for-dev` until the `main` → `staging` sync writes the status-only `done` (AD-6, AD-7).
```

**C33.2 — `designs/01-project-structure/modules.md:178`** (the `ReadBuildResultUseCase` row).

```
... for a `kind: setup` Story it reads the spec status from the **worktree**, where the `in-review` flip stays uncommitted, and the committed spec on `main` stays `ready-for-dev` until the sync's `done` (AD-23); writes `run.build-result` (`head` and the spec path stay recorded); ...
```

The result still records `head` and the spec path. The `in-review` flip never reaches `main` inside the setup PR, and
the sync's `done` commit is the only status write that does.

## 5. Implementation handoff

Scope: **minor** and already applied by this proposal's writer for C1–C26 under the User's recorded answer of
2026-12-04, and for C27 under the leader's autonomous decision of 2026-12-05.

Order:

1. Edit the source files: `error-codes.md`, `P_INBOX_ITEM.schema.json`, `P_HOLD_DRAFT_CLEARED.schema.json`,
   `_catalog.json`, `_api.json`, `user-control.md`, `agent-commands.md`, `modules.md`, `hooks.md`, `github.md`,
   `shared-domain.md`, `README.md`, `factory-config.schema.json`, `worktrees.schema.json`, `P_RUN_STATE.schema.json`,
   `01-claim-and-build.puml`, Story 2.1 of `epics.md`, and the shipped schema copy.
2. Run `python3 tools/render_records.py` and `python3 tools/render_api.py` from `designs/`, and `plantuml -tsvg
   -failfast2` on the changed sequence.
3. Run the design package checks from `designs/tools/README.md`. All pass; results in §7.
4. One commit when the leader decides. Suggested message:
   `docs(epic-9): add the thirty-three contract surfaces the Epic 9 stories name`.

Success criteria:

- C1: `error-codes.md` holds `CF209` after `CF208`, and the message names both routes.
- C2: `error-codes.md` holds `CF613` after `CF612`, and the message promises no AppleScript text.
- C3: `P_INBOX_ITEM` holds optional `detail`, max 4000, and the generated `inbox.item.md` lists it.
- C4: `control.hold` accepts `clear_draft`, refuses with `CF302` on a non-`idle` Agent, and `hold.draft-cleared`
  exists in the catalog with a schema, a doc and one example.
- C5: the three sentences match the diagram, AD-6/AD-7 and AC 9.1-5.
- C6: Story 2.1's stdin sentence states the CAP-2 rule, and no other `epics.md` line changes.
- C7: the Input row states the 0.2 s first-byte and 5 s whole-object bounds, and the rest of the row is unchanged.
- C8: the design schema and the shipped copy are byte-equal, a config with `[timeouts]` validates, and a value of 0
  or an unknown key inside the table is refused.
- C9: the final-save row names `story-end` with no stop, and the stop's reason with one.
- C10: the sequence shows the hook read and the loop proof, with the same actors and the lost-result note; the SVG
  matches the `.puml`.
- C11: `agent.inbox` items carry optional `text` and `detail`, max 4000, with the record's descriptions.
- C12: `agent.pr.open` accepts `draft` and `assignee`, and the egress row names both `gh pr create` flags.
- C13: every watch read names `body`; the `GitHubApi` row states the read calls return it.
- C14: `read_pr` names `isDraft`, `gh pr ready` has a write row, the merge row states the ready step, and
  `GitHubApi` names `ready_pr`.
- C15: the `CF208` message names the Plan PR and a Role-legal Escalation, with the same code, name and status.
- C16: the `CF208` message names the Plan PR and an Escalation the Delivery Manager raises, with the same code,
  name and status.
- C17: the `GitHubApi` row names `pull_inline_comments(pr)`, and the Watch read names the endpoint, its fields, the
  item key and the permalink.
- C18: `risk_flags` takes the Story's planned packages and flags only one outside that list, citing RD-8.
- C19: `worktrees.json` accepts `kind: setup`, and the jsonc comment lists it.
- C20: both `sha` descriptions record `origin/main` for a `kind: setup` claim and `origin/staging` otherwise.
- C21: the layout names `gate/wiki/` and states one owner per shared gate worktree.
- C22: `CF610` names the duplicate setup slug and the message names the slug.
- C23: `LaunchdApi` names `reload_after_exit(label, plist)`, and the row states the no-write rule and the loop's
  place after the state commit.
- C24: the inbox row states the session rule for a shutdown notice; the holdout note already states the
  exclude-pathspec rule (C5.3), and no line changes there.
- C25: `error-codes.md` holds `CF210` after `CF209`, and the `PreToolUse` row names `CF202`, `CF203`, `CF204`,
  `CF208`, `CF209` and `CF210`.
- C26: `error-codes.md` holds `CF614` after `CF613`, the message names skill, path and command, and one sentence
  separates `CF614` from `CF607`.
- C27: the Open row sets `@celestia-session` with `set-option -p`, the find row reads it, and the destroy close
  names the Lab Agent panes.
- C28: `ItermApi` names `window_open()`, `celestia open` names `CF613`, and both view rows run a script file.
- C29: the four view rules are in the rows it names, with the first-probe 60 s and the script's path, mode and
  cleanup added.
- C30: `control.status` carries optional `ended`, one entry per terminated Agent, and the runner prints its lines
  before the terminal sentence.
- C31: `lab-create` accepts `{name, pronouns}` per member, a bare string still reads `they/them`, and the prompt and
  `lab.created` carry both values.
- C32: `request.submitted` holds both pronouns beside the bare `names`, and the runtime copies are byte-equal.
- C33: AD-23 and the build-result row state the worktree as the setup Story's status source, the PR stays product-only,
  and `main` keeps `ready-for-dev` until the sync's `done`.
- No other line changes.

## 6. Evidence conflicts

| # | Conflict | State |
| --- | --- | --- |
| E1 | Clause 4 says the "`control.hold` command row" is in `_api.json`. That file gives a socket method no `command` field (`control.start`, `control.hold`), and the User CLI row is `user-control.md:14`, written by hand. | Settled: C4.1–C4.3 edit `_api.json`; C4.4 edits `user-control.md:14`. The renderer does not produce that file. |
| E2 | Clause 4 names an `at` field, and the record envelope already carries `time` (`_envelope.schema.json:9`, "when the writer appended it"). | Settled by the leader on 2026-12-04: `at` is dropped. The envelope `time` is the clear moment, so the record holds one timestamp. Schema, catalog example, C4.5 and C4.6 above show the corrected shape. |
| E3 | Clause 5 cites `modules.md:189` for the removed `done` sentence. In tree `003bdec` the sentence is on `modules.md:190`. | Settled: C5.2 quotes line 190. |
| E4 | Clause 5 calls the third edit a "holdout row". `hooks.md` has no holdout table row; the sentence that matches holdout reads through `Bash` is the note under the Events table at `:48-51`. | Settled: C5.3 edits that note, which is where the PreToolUse row's holdout rule is explained. |
| E5 | Clause 5 says `01-claim-and-build.puml:108` shows the Validator wake. | Confirmed at that line. |
| E6 | Review round 1 (T10): clause 4's first shape kept `hold` required, so `celestia hold <agent> --clear-draft` could not clear a draft without also setting the flag, which RD-2 does not ask for (`reliability-decisions.md:27-29`). | Settled by the leader on 2026-12-04: `hold` is optional, a call names `hold`, `clear_draft`, or both, and a call with neither refuses `CF302`. With `clear_draft` alone the flag keeps its value. See C4.2, C4.3 and the amendment note in §4. |
| E7 | Clause 6 says `epics.md:883` states "stdin wins when both are given". | Confirmed at that line in tree `003bdec`; C6 quotes it. Story 2.1 has one such sentence, and the `**And**` line below it stays. |
| E8 | Clause 7 says the Input row is in `_api.json`. `_api.json` holds methods and their input schemas; the Input row is hand-written prose in `agent-commands.md:12`, and `tools/render_api.py:244` replaces only the Role table between the index markers. | Settled: C7 edits `agent-commands.md:12` directly. No `_api.json` field feeds that row, and a re-run of `render_api.py` leaves it in place. |
| E9 | Clause 8 says `configuration.md:96-100` names the three values "in a `[timeouts]` table". The file has the three values as rows of the timings table (`:98-100`); it has no `[timeouts]` heading. | Settled: the rows carry the values and their keys, which is what the schema needs. C8 adds no `configuration.md` heading; the `[timeouts]` name comes from RD-1. |
| E10 | Clause 10 cites `01-claim-and-build.puml:92-112`; after C10 the block runs to `:122`, because the loop steps and the note were added. | Settled: C10 quotes the block at `:92-122`. The actors, the boxes and the note are unchanged, so nothing else in the diagram moves. |
| E11 | Clause 12 writes both `gh pr create` flags into the command row, and they are conditional. | Settled: the Field sources rows (`github.md:61-62`) say each flag is present only when the request sets it. The row shows the flags so `check_gh.py` verifies both against `gh`'s help. |
| E12 | A denied `AskUserQuestion` could look like a missing alert: `P_ALERT.rule` has no pane-question value. | Settled: no schema change. The hook answer carries `CF208`, AC 9.11-2 asks only for that deny, and a sixth rule value would record a fact the answer already gives. See the note under C11. |
| E13 | Clause 14 says to add `isDraft` to `06-data-modeling/github-objects` "if the `PullRequestState` value object is described there". No such file exists, and no value object in `06-data-modeling` describes a PR. | Settled as not applicable: the field lives in the Read PR row and its `--json` list, and `ready_pr(n)` in `GitHubApi`. |
| E14 | `check_gh.py` never ran against `gh pr ready` before C14. | Confirmed: it now counts 33 commands and 17 subcommands, 0 problems, so the installed `gh` knows `pr ready` and `--repo`. |
| E15 | The design edits for clauses 11–14 and C15 were made in a working tree that was not committed, and were absent when C16 was applied. | **Settled by later commits**: `8683f34` (draft PR, `isDraft`, ready row, `ready_pr`, the `body` fields) and `f787e78` (`CF208`); the tree now carries clauses 11–16. C17 is applied on that state. |
| E16 | Clause 24 repeats C5.3's holdout sentence. | Settled: `hooks.md:50` already carries it; C24.2 changes no line and the clause records the overlap. |

Out of scope, recorded for the leader:

- `P_INBOX_ITEM` also carries `session_id` (RD-4) and no `detail` example. C3 adds no example, so the rendered
  `inbox.item.examples.json` shows no red-check item. Story 9.12's UAT may add one.
- `designs/03-ingress-api/README.md` lists methods; `tools/render_api.py` rebuilt it and it now shows `control.hold`
  unchanged apart from the description.

## 7. Design package checks

Run from `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`, per
`tools/README.md`.

| Check | Result |
| --- | --- |
| `python3 tools/render_c4.py` | wrote `context.svg`, `container.svg`, 0 problems |
| `python3 tools/render_records.py` | rendered 41 |
| `python3 tools/render_api.py` | rendered 47 methods (33 agent commands) |
| `validate_json.py 02-factory-records .` | ok, BAD 0 |
| `validate_json.py 03-ingress-api .` | ok, BAD 0 |
| `validate_json.py 05-claude-code-integration .` | ok, BAD 0 |
| `validate_json.py 06-data-modeling .` | ok, BAD 0 |
| `check_records_negative.py` | negative cases 459, wrongly accepted 0 |
| `check_api.py` | methods 47, negative cases 280, problems 0 |
| `python3 tools/check_gh.py` | commands 33, subcommands 17, problems 0 (both `gh pr create` flags, `gh pr ready`, and the inline-comment read) |
| `check_settings.py` | files 2, problems 0 |
| `check_hooks_negative.py` | negative cases 11, wrongly accepted 0 |
| `check_data.py` | examples 12, negative cases 67, problems 0 |
| `validate_json.py 06-data-modeling .` | ok, BAD 0 (after C19) |
| Design schema vs shipped copy (`cmp`) | byte-equal |
| `[timeouts]` config with the three values | accepted by the shipped schema |
| `[timeouts]` with a value of 0; with an unknown key | refused / refused |
| `pytest runtime/celestia/shared/config` | 46 passed |
| `python3 tools/check_states.py` | every table matches its diagram, exit 0 |
| `plantuml -tsvg -failfast2 *.puml` | every `06-data-modeling` diagram renders |
| `plantuml -tsvg -failfast2 01-claim-and-build.puml` | exit 0; `01-claim-and-build.svg` rewritten; `xmllint --noout` clean |
| `xmllint --noout 00-c4/*.svg 09-story-pipeline/*.svg` | every SVG is well formed |
