# Sprint Change Proposal: clear GitHub messages

Status: approved by the User on 2026-12-31.

## 1. Issue summary

The research [GitHub visual markdown formats](research/technical-github-visual-markdown-formats-2026-12-31/research.md) compared the Factory's messages with good practice. Four gaps are repaired here: the question comes late, a Story PR has no picture, each Blueprint review adds a comment, and pictures stand in closed blocks. On 2026-12-31 the User asked to improve the Factory accordingly.

## 2. Impact

| Area | Impact |
| --- | --- |
| PRD, spine, epics | None. FR-20 already asks for the point first |
| Earlier decision | Replaces the order of the Escalation body in `spec-clear-user-messages.md`, where the work came first |
| Designs | `04-egress-api/github.md`, `03-ingress-api/_api.json` and its rendered files, `01-project-structure/modules.md` |
| Contract | `agent.pr.open` gets the field `explanation` |
| Text only | The description of `work` in `P_ESCALATION_OPENED.schema.json` and `_api.json`; seven Role skills; `docs/setup-guide.md` |

Scope: minor. One build with `bmad-build`. Risk: low. No record, grade or merge rule changes.

## 3. Detailed changes

**`04-egress-api/github.md`, "Text the User reads"**

- OLD order: work, problem, picture, question, reply table, reason, default, `Technical details`.
- NEW order: question, reply table, reason, default, picture, work, problem, `Technical details`.
- NEW rule: every picture the runner draws has `accTitle` and `accDescr`.

**`04-egress-api/github.md`, "Field sources", row "Open PR, body"**

- OLD: `summary` + blank line + `body` + marker.
- NEW: the same, and for `story` and `setup` the runner puts these parts between the two: the "Your turn" line, then the before/after picture, the change table and `watch_out` from `explanation`.

**`04-egress-api/github.md`, the Blueprint review comment and the issue of the day**

- OLD: one PR comment per reviewed head. NEW: one per PR, edited for each new head.
- OLD: the picture stands in a closed block. NEW: the block is open, and the User can close it.

**`03-ingress-api/_api.json`, `agent.pr.open`**

- NEW field `explanation` (`common:changeExplanation`): required for `story` and `setup`, refused `CF101` for another kind.

**`01-project-structure/modules.md`**: the rows of `OpenPrUseCase` and `ReviewBlueprintUseCase` say the same.

## 4. Handoff

Spec: `.ai-aftifacts/implementation-artifacts/spec-clear-github-messages.md`.
