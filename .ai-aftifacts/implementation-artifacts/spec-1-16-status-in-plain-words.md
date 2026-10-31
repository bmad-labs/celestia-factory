---
title: 'Story 1.16: Status in plain words'
type: 'feature'
created: '2026-11-01'
status: 'in-review'
review_loop_iteration: 0
followup_review_recommended: false
baseline_commit: '5b329536c823e50bdb5f3e6f63b8be757634a1dc'
deferred:
  - summary: >-
      `control.status` needs `guard` and `health_problems` in its data, and the design output schema has neither.
    evidence: |-
      `03-ingress-api/_api.json` `control.status.output` lists `state`, `summary`, `agents`, `budget_used`,
      `open_escalations` with `additionalProperties: false`, but the Story's AC needs the budget guard and the
      open health problems as data for `--json`. The summary carries both in words. A `bmad-correct-course` pass
      should add the two properties (and `held` / `working` to `agents[].status`) or state that plain words are
      the only surface.
    location: >-
      runtime/celestia/modules/control/models/presenters/status_presenter.py
    severity: medium
  - summary: >-
      The summary groups working and idle Agents as counts; only a blocked Agent is named.
    evidence: |-
      "Each Agent's state" reads per Agent, but five shared Agents with the `enterprise` Term Set need 127
      characters for one per-Agent line, and Lab members add two more. Three short lines hold every fact only
      when working and idle are counts; `--json` carries one `agents` entry per Agent with its own status.
    location: >-
      runtime/celestia/shared/domain/rules/status_summary.py
    severity: low
  - summary: >-
      `control.json` `pause_reason` is not in the summary, although `06-data-modeling/control.jsonc` calls it
      "plain words for status".
    evidence: |-
      The two reasons that exist today are the default "User asked" (no information for the User) and the
      rate-limit reason, whose fact the budget guard already states as "Guard on: rate limited.". Showing a
      full sentence would grow line one past the short-line reading.
    location: >-
      runtime/celestia/modules/control/usecases/get_status_usecase.py
    severity: low
  - summary: >-
      `open_escalations` is always 0 and the summary always says "No question for you."
    evidence: |-
      No module writes `escalation.opened` yet; Story 2.12 owns the `help` module and the count. The record kind
      exists, but reading it now would be a reader for a feature with no writer. Story 2.12 replaces the zero
      with the open Escalation count.
    location: >-
      runtime/celestia/modules/control/usecases/get_status_usecase.py
    severity: low
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/user-control.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/budget.jsonc'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/registry-sessions.jsonc'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `celestia status` answers `Running. No Agent runs yet. No health problem.` whatever the Factory
does: it never says paused, never names an Agent, never shows the budget or the guard, and a blocked Agent
waits unseen.

**Approach:** `GetStatusUseCase` reads the registry, `control.json`, `budget.json` and the health file, and a
pure rule turns those facts into three plain lines: the Factory state and its Agents, today's budget with the
guard and the open health problems, and what needs the User — a named blocked Agent and the question count.
The same facts travel as fields in the answer, so `--json` needs no second read.

## Boundaries & Constraints

**Always:** D18 layers; `shared/domain/` standard library only; every file read behind its repository. The
summary is at most three lines and every line stays short by construction: working and idle Agents are counts,
a blocked Agent is named, more than two blocked Agents are named two and counted. Reading the status stays
fast: four small file reads, nothing that can block. The `factory` skill shows the summary unchanged.
`control.status` keeps `state` (`running` while a stop runs) and the five answer fields the design names.

**Never:** a second `control.status` RPC or a timer that writes a cached status; a wake, a session read or a
`claude agents --json` call; reading `escalation.*` records (Story 2.12); a hand-edited `_bmad/`, `epics.md`,
`sprint-status.yaml` or design file; the wording of the other `control.*` answers.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Running, five Agents | registry 3 `busy`, 2 `idle` | line 1 `Running. 3 working, 2 idle.` | — |
| Paused | `control.json` `paused: true` | `state: paused`, line 1 starts `Paused.` | — |
| Held Agent, idle | `holds: [review-lead]`, its session `idle` | the counts show `1 held` and not `idle` for it | — |
| Held Agent, no session | `holds: [po]`, empty registry | `1 held.`; `agents` holds one entry with `status: down`, `hold: true` | — |
| Blocked on a prompt | session `status: blocked`, display name `Neuvillette` | line 3 `Neuvillette is blocked. Look in its tab.` | — |
| Three blocked | three sessions `blocked` | line 3 names two and says `and 1 more` | — |
| Budget at 92 % | `budget.json` `spent_usd` 92 of 100, `guard: claims-stopped` | line 2 `Budget used today: 92 %. Guard on: claims stopped.` | — |
| No `budget.json` | file absent | `0 %`, guard `normal`, no guard words | — |
| Health problems | two open problems | line 2 ends `2 health problems.`; `health_problems` holds both messages | — |
| No Agent yet | empty registry, no holds | line 1 `Running. No Agent runs yet.` | — |
| Stopping | stop record `stopping` | `state: running`, line 1 `Stopping. Each Agent saves its work first.` | — |
| Stopped | stop record finished | `state: stopped`, line 1 `Stopped. No Agent runs.` | — |
| Broken `control.json` | not an object | counts as running with no hold | one warning in the runner log |

</frozen-after-approval>

## Code Map

- `shared/domain/enums/agent_state.py` — new: `AgentState` (`working`, `idle`, `blocked`, `held`, `down`), the plain words of one Agent.
- `shared/domain/rules/status_summary.py` — new: `agent_state(SessionStatus, held)`, `summarize(state, agents, blocked_names, budget_share, guard, health_problems)`; the three lines.
- `modules/control/models/presenters/status_presenter.py` — new: `AgentStatusView` (`agent_id`, `display_name`, `status`, `hold`, `state`) and `StatusPresenter` (the design's five fields plus `guard` and `health_problems`).
- `modules/control/usecases/get_status_usecase.py` — reads `registry.sessions()`, `read_control(snapshots)`, `Budget.from_document(snapshots.read("budget.json"))`, `health.problems()` and `stop.read()`; answers `StatusPresenter`. Drops the "Agents, budget and Escalations come with later Stories" docstring.
- `modules/control/control_module.py` — the `READ_ONLY_METHODS` comment now names the four reads.
- `apps/runner_app.py` — `GetStatusUseCase(health, stop, sessions.registry, snapshots)`.
- `shared/transports/cli/runner_commands.py` — no change: `plain_summary` already prints `data.summary`, newlines included.
- Reuse: `FactoryStatusPresenter` for the five command answers (unchanged shape), `read_control`, `Budget.spend_share()`, `BudgetGuard`, `SessionStatus`, `HealthProblem`.
- Read-only: `03-ingress-api/_api.json`, `06-data-modeling/*`, `epics.md`.

## Tasks & Acceptance

**Execution:**
- `shared/domain/enums/agent_state.py`, `shared/domain/rules/status_summary.py` + `test_status_summary.py` — the five plain words, the three lines, the blocked callout, the line limit
- `modules/control/models/presenters/status_presenter.py` — the answer fields and the per-Agent entry, covered by the status use-case and controller tests
- `modules/control/usecases/get_status_usecase.py` + `test_get_status_usecase.py` — the four reads, the held-without-session case, the missing budget, stopping and stopped
- `modules/control/control_module.py`, `apps/runner_app.py` + `test_control_controller.py`, `test_runner_app.py` — the wiring and the answer shape
- `tests/uat/testcases/TC-1.16-*.md`, `tests/uat/test-plan.md` — the cases, the run folder

**Acceptance Criteria:**
- Given a running Factory, when the User runs `celestia status`, then the answer is at most three lines that give running or paused, each Agent's state as working, idle, blocked or held, today's budget in % with any guard that is on, the open health problem count and whether a question waits for the User.
- Given `celestia status --json`, then `data` holds `state`, `summary`, one `agents` entry per Agent, `budget_used`, `open_escalations`, `guard` and `health_problems`.
- Given an Agent blocked on a permission prompt, then the summary names it and says to look in its tab.
- Given an Agent the User holds, then the summary shows `held` for it even when it is idle.

## Design Notes

**Line layout.** One fact per line, always three lines at most:

```text
Running. 2 working, 3 idle, 1 held.
Budget used today: 92 %. Guard on: claims stopped. No health problem.
Neuvillette is blocked. Look in its tab. No question for you.
```

Working and idle are counts because five Agents with the `enterprise` Term Set need 127 characters for one
per-Agent line; the `agents` array keeps every Agent and its own status for a reader that wants them. A blocked
Agent is named because the User must act; more than two are named two and counted, so line three never grows
past the reading. Health problems are a count in the summary and full messages in `health_problems`: the
runner's messages run past 100 characters each, and the User asks `--json` for them when the count is not 0.

**Precedence of states.** Blocked outranks held, and held outranks working: a blocked Agent needs the User
whatever the hold says, and a held Agent is shown as held even while it works, because the hold is the User's
own switch. `waiting` reads as blocked, as the tick marks it (`session_health`). A hold whose Agent has no
session still counts, so a stopped Factory does not hide a hold.

**Why a new presenter.** `FactoryStatusPresenter` answers all six `control.*` calls. Adding `guard` and
`health_problems` there would put a `guard: normal` on a `pause` answer that never read `budget.json` — a
fact-shaped lie. `StatusPresenter` is the read answer with the facts it read; the five command answers keep
exactly the design's shape.

## Verification

**Commands:**
- `uv run --no-project --with ruff ruff format --check` — expected: all formatted
- `uv run --no-project --with ruff ruff check` — expected: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q` — expected: all pass
- `node --test "installer/**/test_*.mjs"` — expected: all pass

**UAT:** `tests/uat/testcases/TC-1.16-*.md`, run folder `tests/uat/run/2026-11-01-05`.

**Results (2026-11-01):**
- `uv run --no-project --with ruff ruff format --check`: 468 files already formatted
- `uv run --no-project --with ruff ruff check`: all checks passed
- `uv run --no-project --with pytest --with jsonschema pytest -q`: 1487 passed
- `node --test "installer/**/test_*.mjs"`: 36 passed

**UAT (2026-11-01, `tests/uat/run/2026-11-01-05`):**
- TC-1.16-01 PASS: the real CLI printed `Running. 3 working, 1 idle, 1 blocked.` /
  `Budget used today: 92 %. Guard on: claims stopped. No health problem.` /
  `Neuvillette is blocked. Look in its tab. No question for you.` — three lines of 38, 69 and 61
  characters, from a real 92 % budget the meter pass wrote.
- TC-1.16-02 PASS: `celestia hold Zhongli` made the first line `Running. 3 working, 1 blocked, 1 held.`,
  the third line still named the blocked Agent for its tab, and `--json` kept `('Zhongli', 'idle', True)`.
- TC-1.16-03 PASS: after `celestia pause` the summary read `Paused. …` with `2 health problems.` and the
  data read `paused 0.92 claims-stopped 0` with both health problem messages.

## Spec Change Log

## Review Triage Log

### 2026-11-01 — self-review pass (no review subagent available in this harness)

- verdicts: 6 findings — high 0, medium 1, low 4, false 1, maybe-false 0
- findings:
  - `[medium]` `[defer]` `control.status` answers `guard` and `health_problems`, which `03-ingress-api/_api.json` does not list in its closed output schema — the AC's `--json` parity needs both, and the summary carries them in words too. Recorded in `deferred-work.md` for a `bmad-correct-course` pass.
  - `[low]` `[defer]` The summary groups working and idle Agents as counts and names only blocked Agents; the AC's "each Agent's state" can be read per Agent, and the `enterprise` Term Set makes a per-Agent line 127 characters for five Agents. `--json` carries every Agent. Recorded in `deferred-work.md`.
  - `[low]` `[patch]` `_agent_views` looked up `session.agent_id in holds` twice per Agent, once for `hold` and once for `state` — one `held` local now feeds both, so the two can never disagree.
  - `[low]` `[reject]` `summarize` takes six parameters — a value object for one pure function and one caller is more surface than the list it removes; the function is table-tested per parameter.
  - `[low]` `[reject]` The rule takes the state as a `str` and the presenter keeps `state: str` — the design's `state` is a string field in every answer and the repo has no enum for it; adding one changes the answer shape for one reading.
  - `[false]` `[reject]` A corrupt `registry/sessions.json` makes `control.status` fail with `CF999` — the store already skips bad entries and the runner writes the file whole under `fsync` and rename, so the state needs external damage; every `control.*` answer has the same contract, and a silent "no Agent" would be worse than the failure.

## Auto Run Result

Status: in-review. The change is uncommitted: `AGENTS.md` and this run's instructions forbid the agent to
commit, so the leader reviews the diff and commits.

Summary: `control.status` now reads the registry, `control.json`, `budget.json` and the health file and
answers three plain lines — the Factory state with Agent counts, today's budget with the guard and the
health count, then a named blocked Agent and the question line — with the same facts as `state`,
`agents`, `budget_used`, `open_escalations`, `guard` and `health_problems`.

Files changed:
- `shared/domain/enums/agent_state.py` — new: the five plain words of one Agent.
- `shared/domain/rules/status_summary.py` — new: `agent_state`, `summarize` and the three lines.
- `modules/control/models/presenters/status_presenter.py` — new: the read answer and one entry per Agent.
- `modules/control/usecases/get_status_usecase.py` — the four reads, the stop/pause order, the held Agent with no session.
- `modules/control/control_module.py` — the `READ_ONLY_METHODS` comment names the four reads.
- `apps/runner_app.py` — `GetStatusUseCase` gets the registry and the snapshots.
- Tests: `test_status_summary.py` (22 cases), `test_get_status_usecase.py` (8 cases), plus the updated `test_control_controller.py` and `test_runner_app.py`.
- `.ai-aftifacts/implementation-artifacts/deferred-work.md` — the four design gaps of this Story.
- `tests/uat/` — three cases, the test-plan rows, the run in `2026-11-01-05`.

Review findings: no review subagent was available in this harness, so the pass is a self-review over the
diff. Patches applied: one (low). Deferred: two (the schema gap, the counts reading). Rejected: three
(two low, one false). Follow-up review recommended: false.

Residual risks: `open_escalations` is always 0 and the "No question for you." line is fixed until Story
2.12; `guard` and `health_problems` are outside the design's closed `control.status` output; the summary
counts working and idle Agents rather than naming them, so `--json` is needed for per-Agent detail.
