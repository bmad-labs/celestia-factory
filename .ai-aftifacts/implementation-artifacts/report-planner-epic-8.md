# Planner report — Epic 8

Date: 2026-11-10. Commit: `c178d0e`. Role: planner subagent. Effort: high.

## Outputs

| File | State |
| --- | --- |
| `.ai-aftifacts/implementation-artifacts/epic-8-context.md` | Written: goal, six Story briefs, order, blockers, gates, UAT harness, risks |
| `.ai-aftifacts/implementation-artifacts/sprint-status.yaml` | Epic 8 rows added; `validate` answers `valid: true` |
| `.ai-aftifacts/implementation-artifacts/report-planner-epic-8.md` | This report |

Not touched: `epics.md`, any design document, anything under `runtime/` or `tests/`.

## Sources read

- `epics.md:98-115` (FR-40 to FR-45, NFR-7), `:275-284` (Epic 8 coverage map), `:2034-2169` (Epic 8).
- `tests/uat/run/2026-11-10-04/summary.md` (defects D1 to D7).
- `sprint-change-proposal-2026-11-10-epic-8-contracts.md` (C1, C2, C3, E1 to E5).
- `ARCHITECTURE-SPINE.md` AD-1, AD-2, AD-3, AD-5, AD-6, AD-11, AD-14, AD-16, AD-23, AD-25, plus the
  Conventions.
- `designs/README.md` (D1 to D29), `01-project-structure/README.md`, `01-project-structure/modules.md`,
  `01-project-structure/error-codes.md`, `03-ingress-api/user-control.md`, `03-ingress-api/agent-commands.md`,
  `03-ingress-api/rpc/agent.pr.open.md`, `04-egress-api/macos-host.md`, `04-egress-api/tmux.md`,
  `06-data-modeling/contacts.schema.json`, `06-data-modeling/factory-plan.schema.json`,
  `tools/README.md`.
- Code: `start_factory_usecase.py`, `stop_factory_usecase.py`, `get_status_usecase.py`,
  `status_presenter.py`, `set_contacts_usecase.py`, `talk_module.py`, `record_decision_usecase.py`,
  `open_pr_usecase.py`, `open_pull_request_request.py`, `read_back.py`, `plan_check.py`,
  `yaml_plan_repository.py`, `runner_commands.py`, `login_command.py`, `claude_auth_api.py`,
  `iterm_view.py`, `macos_iterm_api.py`, `cli_app.py`, `timers.py`, `shutdown.py`, `role.py`,
  `escalation.py`, `display_names.py`, `skills/factory-po/SKILL.md`.
- Tests: `test_runner_commands.py`, `test_cli_app.py`, `test_iterm_view.py`, `test_macos_iterm_api.py`,
  `test_auth_socket.py`, `test_po_skill_plan_approval.py`, `test_yaml_plan_repository.py`,
  `tests/e2e/test_factory_lifecycle.py`, `tests/uat/test-plan.md`, `tests/uat/harness/wait_until.sh`.

## Story order

Recommended build order:

1. **8.4** — no contract blocker, orthogonal files. It can start now.
2. **8.1** — after C1. Every live `start` needs it before a later Story is tested on the VM.
3. **8.2** — after the question-vessel clause and the `CF412` text are settled.
4. **8.3** — after the `spec.path` clause; build after 8.2, then add the spec line to the ask.
5. **8.5** — after C2 and the E3 answer.
6. **8.6** — after the C3 text; its UAT needs the VM window.

If the leader keeps `epics.md` order strictly: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6. That order is valid. Only
8.2 and 8.3 press on the same file.

### Dependencies

- **Real:** 8.2 and 8.3 both edit `skills/factory-po/SKILL.md`, sections `### The Plan PR` and
  `### The User's approval of the plan`. They must be serial.
- **Real:** 8.5 depends on C2 (the design row). 8.1 depends on C1 (AD-3).
- **Not real:** no code dependency between 8.1, 8.4, 8.5 and 8.6. They touch different modules and
  different processes. Do not invent a chain.

## Blockers

### From the brief and the proposal

| Story | Blocker |
| --- | --- |
| 8.1 | C1 not approved. AD-3 (`ARCHITECTURE-SPINE.md:158`) gives the Delivery Manager the only write. |
| 8.5 | C2 not approved. The module map (`designs/01-project-structure/README.md:148`) runs `auth` on the runner only. |
| 8.5 | E3 open: no URL and no `celestia login --code` with no runner. The User must pick option A or B. |
| 8.6 | The brief lists it as blocked. The proposal says C3 needs no answer (`proposal:31`, `:320`), but the C3 text is still needed for the two-tab UAT. Conservative rule: no 8.6 code before the C3 edit lands. |

### Found while compiling — not covered by the proposal

These are defects in the Story text or the contract, not in the code. A builder cannot settle them alone.

1. **8.2 — no legal question vessel.** `celestia status` counts open Escalations only
   (`get_status_usecase.py:98-104`). The PO may not open an Escalation (`escalation.py:62-64`;
   `agent-commands.md:44` lists no `escalation open` for `po`). So the criterion "no Plan PR exists and
   `celestia status` reports `1 question for you.`" (`epics.md:2082`) has no writer. Needs one of: a new
   record kind for the question, an Escalation that the PO may open, or a status rule that counts a
   pending split without a PR. All three are contract changes.
2. **8.2 — wrong error code.** AC `epics.md:2085` says a moved head refuses `CF412`. `CF412` is
   `PLAN_PATH_REFUSED` (`error-codes.md:40`). AD-16 (`:460-463`) says a missing decision at that head is
   `CF401`; a moved `staging` is `CF402`. Build `CF401`, and correct the Story text.
3. **8.3 — `spec.path` exists in no contract.** `factory-plan.schema.json` sets
   `additionalProperties: false` on a Story and has no spec field; `skills/factory-po/SKILL.md:138` says a
   Story entry has no optional field; `agent.pr.open.md:17-25` has no spec field. Either the path lives in
   the Plan PR body (a `read_back` section) or the plan and the API gain a field. Needs a clause.
4. **8.1 — `contacts.schema.json:16` pins `updated_by` to `const: "delivery-manager"`.** A runner seed
   cannot name itself without contradicting the schema. C1 does not change this file. Needs one more
   clause in C1.
5. **Scope collision with `RETRO-7-05`.** `sprint-status.yaml:341-347` gives Story 8.1 the
   `ExecuteRequestUseCase` split. Epic 8.1 is the contacts seed. Do not fold that refactor into 8.1.

The leader should extend the proposal, or route a second `bmad-correct-course`, before 8.2 or 8.3 code
starts.

## Gates and UAT

Gates are the four commands in `AGENTS.md` section 9, run in order from the repo root. A design edit adds
`render_records.py`, `render_api.py` and `check_data.py` from `designs/`.

UAT runs on `factory-lab` only: cases `TC-8.<story>-<nn>-<slug>.md`, rows in `tests/uat/test-plan.md`,
one folder `tests/uat/run/<date>-<nn>/` with `evidence/`, `wait_until.sh` for every live wait. Story 8.6
needs `tart-box gui` and a screenshot; the rest can boot headless. Stop the VM before the run summary.

## `sprint-status.yaml`

The file exists. Epic 8 rows added after `epic-7-retrospective`:

```yaml
epic-8: in-progress
8-1-every-agent-has-its-contacts-from-the-first-minute: backlog
8-2-the-po-asks-before-the-plan-pr-opens: backlog
8-3-the-plan-names-a-spec-the-po-can-write: backlog
8-4-stop-says-which-agent-it-waits-for: backlog
8-5-the-sign-in-can-be-read-before-the-first-start: backlog
8-6-the-court-opens-as-one-window-with-two-tabs: backlog
epic-8-retrospective: optional
```

`last_updated` is `11-10-2026 18:58`. `sprint_plan.py validate` answers `{"valid": true, "problems": []}`.

The `generate --dry-run` report also lists three dropped keys: `1-19-claude-login-before-the-factory-starts`
(current `in-progress`), `1-20-shared-role-worktrees-follow-staging`, and `1-21-host-login-without-a-file`.
The script would rename them to the new heading slugs. I did not run `generate` and did not touch those rows:
the planning found them, the leader decides.

## Verification

- Context file written; it names one FR per Story, quotes each AC block with its `epics.md` line range, and
  gives real paths read from the tree at `c178d0e`.
- `sprint-status.yaml` parsed by the skill's validator: valid, no problems.
- Order and dependencies checked against the code and the design, not against memory.
- Nothing started: no VM, no runner, no test suite run. No commit.

## Unverified

- The two-tab claim in C3 was not tested on the VM. No run has shown `OpenTmuxWindowsIn = 2` plus
  `AutoHideTmuxClientSession` produce two tabs on iTerm2 3.7.3. Story 8.6's UAT is the first proof.
- The 5 s progress cadence was not measured against a real 205 s stop. Story 8.4's UAT measures it.
