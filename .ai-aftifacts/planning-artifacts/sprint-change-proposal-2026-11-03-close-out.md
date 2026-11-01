# Sprint Change Proposal — close the Epic 1–2 registers

- Date: 2026-11-03
- Status: Approved by the User on 2026-11-03 (batch A and B1/B2). Batch A is executed; the review it asked
  for found one critical and three real defects, all fixed in `5452548`; batch B runs on the real test repo
- Trigger: the closing report of the Epic 1–2 run; the User asked to summarise the blocked UAT cases,
  the retrospective actions and the deferred work, then fix what can be fixed now
- Mode: Batch
- Scope: Minor (no Epic is added, removed or resequenced)

## 1. Issue Summary

Three registers are open after Epic 1 and Epic 2. Each holds work that is not a product defect the build
knows of, but each hides items that will cost more later.

| Register | Size | What it holds |
| --- | --- | --- |
| Blocked UAT | 22 cases (21 Critical/High) | Proof that needs the User's Mac, GitHub App, iTerm2, a battery, a sleep, or a live Claude Code session |
| Retrospective actions | Epic 1: 8, Epic 2: 10; 5 done, 13 open | Process holes (no independent review, no e2e), test records that went stale, cleanup |
| Deferred work | 43 cross-Epic entries plus 64 Epic 2 spec items | Small contract holes, accepted MVP risks, and senders that belong to Epic 4 or 6 |

Evidence: `tests/uat/test-plan.md` (22 `BLOCKED` rows), `epic-1-retro-2026-11-01.md`,
`epic-2-retro-2026-11-03.md`, `.ai-aftifacts/implementation-artifacts/deferred-work.md`, and each
`spec-2-*.md` frontmatter.

Four items are now **stale**: the build closed them after the register was written. They are listed in
§4.3 so they stop costing a reader's time.

## 2. Impact Analysis

- **Epic 3:** Story 3.1 needs a clean deferred register, a working `records show` page cap, and a plan that
  does not inherit a broken UAT case. Nothing in this proposal changes Epic 3 scope.
- **Epic 4:** claims read `CF410` (1.14) and `CF408`/`CF409` (1.15); both guards exist but have no caller
  until 4.2. Lab sessions and crash recovery get their folder rule fixed here, before 4.1 needs it.
- **Design:** `_api.json` (hold, status), `configuration.md` (GC caps), `modules.md` (start restart), plus
  the record docs only where a field is added.
- **PRD and spine:** no change. Every item is already implied by an AD or a Story AC.
- **User time:** batch B is the only part that needs the User; it is 6 App-backed cases and 4 live-session
  cases, about two hours and a small token spend.

## 3. Recommended Approach

Direct Adjustment, in three batches:

- **A — fix now, agent only.** Code, tests and docs that need no secret, no live session and no design
  decision. Effort: medium. Risk: low, each item has a test.
- **B — run now, needs the User's machine or spend.** The App-backed and live-session UAT cases. The
  agent can drive them on `bmad-labs/celestia-factory-test` if the User authorises the token spend; the
  iTerm2, sleep and battery cases stay the User's.
- **C — leave to the owning Story.** Claims (Epic 4), senders (Epic 4/6), post-MVP risks.

Option 2 (rollback) is not viable: every item sits on working code. Option 3 (MVP review) is not needed:
nothing here changes a requirement.

## 4. Detailed Change Proposals

### 4.1 Batch A — fix now (agent only)

| # | Item | Source | Change | Effort |
| --- | --- | --- | --- | --- |
| A1 | AGENTS.md contradicts itself and is stale | 1.1 ×2, R1-08 | One lint order; drop "no Factory code exists"; pin `pytest`, `ruff`, `jsonschema` versions in the four commands | S |
| A2 | `records show --path` is not capped | 2.3 | Apply the same 25,000-token rule the paged reads use, and name the cut | S |
| A3 | `control.hold` schema refuses a display name | 2.1 | Widen the `agent_id` field to text with the story's rule, re-render the API and the command catalog | S |
| A4 | `budget.json` cannot say which guard stopped claims | 1.15 | Add `guard_reason` (`budget` or `plan`) beside `guard`; keep `guard` values | S |
| A5 | `celestia status` hides `pause_reason` | 1.16 | Show the reason on the pause line when it is not the User's own pause | S |
| A6 | Deployed runtime trees are never removed | 1.17 | Keep the live SHA and the previous one; remove older trees after a successful deploy | M |
| A7 | Claude Code versions are never pruned | 1.18 | Keep the pin and the previous version; remove older folders after a successful smoke test | M |
| A8 | `celestia start` cannot notice an older runner | 1.6, 1.17, R1-07 | `control.status` reports the runtime SHA; `start` restarts the runner when it differs | M |
| A9 | Blueprint parts are checked in the User's folder only | 1.7 | Check them at the pushed revision the Agents read (`origin/main` / `staging`) | M |
| A10 | A launch reports a session that died at once | 1.8 | After the launch, confirm the pane lives past the 10 s crash window; retry once | M |
| A11 | A crash leaves no pane tail and tells no one | 1.11 | Capture the last lines on `crash`, write them with the alert, wake the DM | M |
| A12 | e2e: none | R1-05, R2-05 | `tests/e2e/` runs start, status and stop against a scratch home with a stand-in `claude` | M |
| A13 | Independent review never ran | R1-06, R2-05 | One review pass over the wake, stop, deploy and restart modules, findings triaged into the specs | M |
| A14 | Five stale register entries | 1.14, 1.16, 1.17, 2.3, 2.8 | Remove the entries the build closed; state the one accepted rule in `_api.json` / `modules.md` | S |

### 4.2 Batch B — run now, needs the User's machine or spend

| # | Cases | Needs | Agent can drive? |
| --- | --- | --- | --- |
| B1 | 1.5-01, 1.5-02, 1.5-03, 1.7-03, 2.8-04, 2.11-08 | The GitHub App in the keychain and `bmad-labs/celestia-factory-test` | Yes, with the User's authorisation for the start and its token spend |
| B2 | 1.12-05, 1.12-06, 2.8-05, 2.9-06 | A live Factory-launched Claude session (tokens) | Yes, same authorisation |
| B3 | 1.9-01, 1.9-02, 1.9-03 | iTerm2 GUI and a free tmux server | No; the User runs them |
| B4 | 1.13-02, 1.13-03, 1.17-06, 1.11-01, 1.11-02, 2.5-10, 2.10-09 | Battery, sleep, a free display name, a real compaction | No; the User runs them |

### 4.3 Stale register entries — close, do not fix

| Entry | Why it is stale |
| --- | --- |
| 1.16 "`control.status` answers `guard` and `health_problems` outside the schema" | Both are in `_api.json` since Story 1.16 closed |
| 1.17 "`registry/sessions.json` holds `Profile`, the schema does not" | The schema declares `profile` since the Epic 1 retrospective |
| 2.3 "writers use `agents/<id>/`" | The three session writers use `agent_dir` since `c791d45` |
| 2.8 "the inbox wrote a Lab receiver's item in the shared folder" | `inbox_log` uses `agent_dir` since Story 2.8 |
| 1.14 "`control.status` says `running` while a stop runs" | Accepted: the AC names only running or paused, and the summary says "Stopping." |

### 4.4 Batch C — leave to the owning Story

| Item | Owner |
| --- | --- |
| `CF410` pause gate has no reader; `CF408`/`CF409` have no caller | Epic 4, Story 4.2 (claims) |
| Epic restart, Story end and daily run have notice text but no sender | Epic 4 / Epic 6 |
| Seven unserved Agent commands answer `CF999` | each Story that registers its command |
| Wake step 4 (resume) | marked deferred in AD-12; post-MVP |
| `help-request move-up` at `higher` can ping-pong | post-MVP |
| `FileChanged` arrives as a task notification; `StopFailure.error` is `unknown` | post-MVP, needs more live evidence |
| No offset or cursor paging in record reads | post-MVP |
| Duplicated `bound_agent`, `record_id` presenter, worktree rule | post-MVP cleanup |

### 4.12 Two defects the macOS 15 VM found (fixed in `238f162`)

| Defect | Fix | Design text |
| --- | --- | --- |
| A User whose settings name only `apiKeyHelper` gave the Agents no key, and the smoke test failed with `authentication_failed` | `ClaudeProvider` carries the helper; the launch handler and the smoke settings write it unchanged; a key in `env` still wins | `configuration.md` now says so |
| A start that failed before the gate clone left `gate/` without `.git`, and the next start could not clone | a `gate` that is not a repository is moved to `gate.not-a-clone`, cloned, and any `state/.factory` records are copied back | the code is the record; the design names no gate recovery |

## 5. Implementation Handoff

- **Scope:** Minor. Batch A is direct implementation by the Developer agent; batch B is the User's
  authorisation plus a run; batch C stays with its owner Story.
- **Order:** A1, A14 (truth in the registers first), then A2–A5, A6–A11, then A12–A13.
- **Success:** the four gates pass after every item; each closed entry names what closed it; the blocked
  UAT count drops only where a case really ran; `deferred-work.md` holds no stale row.
- **Not in scope:** any Epic 3 Story, any push, any change to the PRD or the spine.
