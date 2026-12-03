# Sprint Change Proposal — 2026-12-03

Source: `bmad-correct-course` run for `.ai-aftifacts/specs/spec-factory-reliability/`.
Approver: TanNT. Mode: batch.

## 1. Issue Summary

The live court run of 2026-12-03 (`tests/uat/run/2026-12-03-live/`) stalled three times and finished no
Story. The findings are in `.ai-aftifacts/implementation-artifacts/demo-issues-2026-12-03.md`; the
contract that closes them is `spec-factory-reliability`.

Two kinds of gap came out of the run:

1. **Execution gaps the code owns** — a stale shutdown notice, a hung step, a build-result accepted
   without a PR, the runner not waking the App Validator, a silent wait, a stale Labs pane, a doubled
   budget sum, missing terminal sentences. These become stories.
2. **Contract gaps the design owns** — four rules the design package does not state, or states
   differently from what the run needed. These need this proposal before code.

Evidence that the contract is missing, not just the code:

- `01-claim-and-build.puml:92-104` already puts push and PR before the build-result, yet Story 4.5
  writes the result and "wakes the DM" only, so the App Validator is never woken by the runner.
- `AD-1` sends a shutdown notice, and nothing says when that notice stops being valid. After a restart
  every Agent acted on the old notice.
- `AD-13` keys readings by session id, and the day total still reached 110 % of a cap raised fivefold.
- `04-egress-api/tmux.md` kills a pane when its session ends, so the Labs tab told the User nothing.

## 2. Impact Analysis

### Epic impact

| Epic | Impact |
| --- | --- |
| Epic 1 — start, watch, control | Stories 1.9, 1.12, 1.14, 1.15 carry defects: view "already open", draft clears, stop sentence, meter sum |
| Epic 2 — team and asking | Story 2.7 (final save notice) gains a scope; Story 2.10 (help ladder) gains the silent-wait health rule |
| Epic 4 — Labs build | Story 4.1 (lab destroy panes), Story 4.5 (build-result order and the Validator wake), Story 4.7 (validator moves `validating` — already correct, no change) |
| Epic 5 — review and merge | No change: `CF304` in Story 5.2 is exactly what Neuvillette enforced |
| Epic 8 — court survives a live run | Precedent: live-run defects became an Epic. This run is the same situation, one level further |

### Artifact conflicts

| Artifact | Conflict |
| --- | --- |
| `02-factory-records/inbox.item.md` + `P_INBOX_ITEM.schema.json` | No field can tie a notice to the session that must read it |
| `01-project-structure/configuration.md` | No key bounds an Agent step; every outside call has one |
| `04-egress-api/tmux.md` | "Close a pane" and the Labs placeholder rule do not cover a kept pane or a Lab destroy |
| `epics.md` Story 4.5 | Says the runner wakes the DM only, while the sequence wakes the App Validator too |
| `epics.md` Story 1.14, 2.7 | No rule for the notice scope or the end-of-session line |
| PRD | No change. FR-1, FR-34, FR-36, NFR-4 stay as written; the design and the stories catch up to them |

### Technical impact

- One record schema change (`inbox.item`), backward compatible: the field is optional for every item
  that is not a shutdown notice.
- Three new config keys with defaults, no migration.
- Pane behaviour changes in `StopSessionCommand` and `lab-destroy`; no data migration.
- Two story texts change; no completed Story is rolled back.

## 3. Recommended Approach

**Direct Adjustment.** Add one Epic (Epic 9) over the existing plan, amend five stories, and make the
four design edits. Rationale:

- No completed work is invalidated: the defect is execution against a contract, and the contract
  already carries most of the rule.
- The MVP is unchanged; nothing here is post-MVP hardening.
- Effort: **Medium**. Risk: **Low**, because every fix has a failing test first and a VM run after.
- Timeline: Epic 9 runs before any further product Feature, since the court cannot finish a Story
  today.

Rollback is not viable: the defects sit in shipped behaviour (`stop`, `start`, `open`, `run`), and
reverting a Story would remove work the User already accepted.

## 4. Detailed Change Proposals

### A. `02-factory-records/inbox.item.md` — scope a shutdown notice

OLD, field table:

```
| `item` | string | Yes | What waits. Values: `message`, `help`, …, `notice`, … |
```

NEW, one row added:

```
| `session_id` | string | No | The session a `notice` was written for. Required when the notice text is a shutdown; a resumed session ignores a notice whose `session_id` is not its own (RD-4) |
```

Schema: `P_INBOX_ITEM.schema.json` and `inbox.item.schema.json` gain `session_id`, conditional on
`item = notice`. Justification: `AD-1` sends the notice, `NFR-4` requires a restart to continue, and
without a scope the two rules contradict each other.

### B. `01-project-structure/configuration.md` — step watchdog

OLD: the timeout table lists git, `claude --version`, `claude agents --json`, `claude auth status`,
login env, tmux, `osascript`, the start answer wait and the GitHub call. No Agent step.

NEW, three rows:

```
| `step_watchdog_min` | integer | `5` | A session that holds a live child with no output for this long is a stuck step; the runner kills the process group and records one health problem (FR-34's 5-minute ladder) |
| `step_kill_grace_s` | integer | `10` | Grace between SIGTERM and SIGKILL, as AD-1 already uses at shutdown |
| `metric_reading_stale_min` | integer | `5` | A meter reading older than this is ignored for the plan windows only (AD-13) |
```

Justification: the run's 15-minute freeze had no bound in any document.

### C. `04-egress-api/tmux.md` — keep the pane, close it with the Lab

OLD, "Close a pane" row:

```
| Close a pane | `tmux -L celestia kill-pane -t <pane>` after the session ended, or after a launch that failed once its pane opened | `StopSessionCommand`, `LaunchSessionCommand` | exit code |
```

NEW:

```
| Keep a pane | No tmux call: after `session.ended`, print `session ended <end_reason> at <time>` as the pane's last line | `StopSessionCommand` | none (the pane keeps its scrollback) |
| Close a pane | `tmux -L celestia kill-pane -t <pane>` when the Lab is destroyed (`lab-destroyed`), or after a launch that failed once its pane opened | `DestroyLabCommand`, `LaunchSessionCommand` | exit code |
```

Justification: the User read a placeholder instead of the run's outcome; `kill-pane` at session end
hides the one surface the User watches.

### D. `epics.md` — five story amendments

**Story 4.5** (build result and Story PR):

OLD: `Then it writes run.build-result (in-review or blocked) and wakes the DM`

NEW: `Then it writes run.build-result (in-review or blocked), wakes the DM, and wakes the App Validator
for that SHA when the result is in-review`

And OLD: `Given an in-review result / Then the Dev Agent pushes its branch and opens a Story PR`

NEW: `Given an in-review result / Then the branch was pushed and the Story PR was opened before the
result was written; a result whose head has no open PR is refused with CF419`

**Story 1.14** (stop): add `And each shutdown notice carries the session id it was written for`.

**Story 2.7** (final save): add `And a session started after the stop ignores a shutdown notice whose
session_id is not its own, and logs that it did`.

**Story 1.12** (wake): add `And celestia hold <agent> --clear-draft clears a stuck draft and records
hold.draft-cleared`.

**Story 1.15** (meter): add `And the same reading delivered twice leaves the day total unchanged`.

**Story 4.1** (Lab): add `And destroying a Lab ends its sessions and closes their panes`.

### E. New Epic 9

| Story | Capability | FR |
| --- | --- | --- |
| 9.1 A stop notice ends with its session | CAP-1 | FR-36, NFR-4 |
| 9.2 A hung step is killed and reported | CAP-2 | FR-34 |
| 9.3 The build-result proves a PR and wakes the Validator | CAP-3 | FR-8, FR-30 |
| 9.4 One Story state order, guarded | CAP-4 | FR-30 |
| 9.5 A wait names its request | CAP-5 | FR-34 |
| 9.6 Start refuses a missing named skill | CAP-6 | FR-1, FR-42 |
| 9.7 The Labs tab and the budget tell the truth | CAP-7 | FR-45, NFR-3 |
| 9.8 Every command ends with a sentence | CAP-8 | FR-43, NFR-7 |
| 9.9 Obvious failures speak once | CAP-9 | FR-27 |

## 5. Implementation Handoff

**Scope: Moderate.** Backlog reorganization plus design edits, then developer work.

| Order | Owner | Work |
| --- | --- | --- |
| 1 | TanNT | Approve this proposal |
| 2 | Architect pass (this session) | Apply edits A–D to the design package and `epics.md` |
| 3 | `bmad-spec` Story Breakdown | Write `stories.yaml` for the nine capabilities |
| 4 | Developer | Epic 9 Stories 9.1 and 9.2 first; each ships a failing test then the fix |
| 5 | UAT | One VM run ends to end: plan → Story PR → validation → review → merge, with a `stop`/`start` in the middle |

Success criteria: the demo in `spec-factory-reliability` "Success signal" passes on `factory-lab` with
no manual state edit, and `pytest`, `node --test` and `ruff` stay green.
