# User journey run — 2026-12-03

A real use of the Factory by the User, on `factory-lab`, with the product `bmad-labs/celestia-factory-test`
(Todo CLI Blueprint on `main` at `e359b53`). Not a test case: each step is what the User does, and the run
records what the Factory does in answer.

## Ground rules

- The operator acts as the User: the User CLI, GitHub answers with the User's account, and typed lines in
  an Agent pane (`tmux send-keys -l`, then a separate `Enter`). Nothing else.
- A known defect (V1–V8, `sprint-change-proposal-2026-12-03-reliability-diagnosis.md`) gets the smallest
  workaround the User could do, and the workaround is logged in `log.md` with its time.
- Every observation comes from a record, a GitHub object, a transcript or a pane capture in `evidence/`.
- A new defect gets an id `J<n>` in `findings.md` with its evidence.

## Starting state

| Item | Value |
| --- | --- |
| Product `main` / `staging` | `e359b53`: BMAD 6.12.4, Celestia Factory 0.1.0 (source hash `8e5e3607d173`), python Quality Contract preset, Todo CLI Blueprint, four Holdout Scenarios |
| GitHub | 0 open PRs, 0 open issues, branches `main` and `staging` only |
| Factory home | no `factory/state`, no Lab, no Role worktree, empty session registry; `runtime.json` kept |
| Progress Board | none exists for `bmad-labs`; `board_project_number = 1` points at nothing (User setup step 6 not done) |
| Budget | 100 USD per day, 13.69 USD spent today before the run |

## Journey map

### UJ-1 — the User hands over a Blueprint

| # | User does | The Factory must (source) | Observe in |
| --- | --- | --- | --- |
| 1.1 | Installs: `npx celestia-factory install --stack python`, BMAD 6.12.4 | Tool check passes; Factory folders copied; config kept (D28) | install log |
| 1.2 | `celestia start .ai-aftifacts/planning-artifacts` | Checks the four Blueprint documents; warns once if spec or holdouts are absent; checks CI and an app start way (FR-1); launches five shared Agents; opens the view (D26) | start output, `sessions.jsonl`, tmux |
| 1.3 | Waits | PO reads the Blueprint, picks a flow, opens a Plan PR with a plain read-back and one gap list; setup Stories first when the repo is below Silver (FR-1, FR-4, FR-5, FR-32) | Plan PR, `factory-plan.yaml`, PO transcript |
| 1.4 | Reads the PR, answers `yes` | Decision Record; the runner merges the Plan PR to `staging`; board sync (FR-5, FR-6, AD-16) | `decisions.jsonl`, PR state, `requests.jsonl` |

### UJ-2 — the User answers only real decisions, while Stories run

| # | User does | The Factory must (source) | Observe in |
| --- | --- | --- | --- |
| 2.1 | Nothing | DM creates a Lab with generated names, claims the first ready Story; a new Dev session builds it with `bmad-build-auto` (FR-7, FR-30, FR-37) | `labs.jsonl`, `runs/<id>/state.jsonl`, Labs tab |
| 2.2 | Nothing | Dev pushes and opens the PR; the App Validator runs criteria and holdouts on that SHA; the Review Lead reviews; the runner grades and merges (FR-8, FR-9, FR-12, FR-33) | PR, `holdouts.jsonl`, `reviews/`, `grades.jsonl` |
| 2.3 | Answers each Escalation issue in plain words | Each Escalation is understood in 30 s: point first, code quoted, options, recommendation, default (FR-17, FR-20) | issues, `escalations.jsonl` |
| 2.4 | Merges a Setup PR to `main` when one arrives | The runner syncs `main` to `staging` and writes the Setup Story's `done` (AD-7, AD-23) | `main`, `staging`, spec status |

### UJ-3 — the User tests the finished Feature on `staging`

| # | User does | The Factory must (source) | Observe in |
| --- | --- | --- | --- |
| 3.1 | Waits for the Release report | One `factory:release` issue in plain words: what was built, how to try it (FR-13) | issue |
| 3.2 | Runs the Todo CLI from `staging` like a customer | The commands behave as the PRD says | terminal output |
| 3.3 | Files an issue for each problem | Each issue becomes a Story and runs the loop (FR-14) | `factory-plan.yaml`, new PR |

### UJ-4 — the User reviews a Proposal

| # | User does | The Factory must (source) | Observe in |
| --- | --- | --- | --- |
| 4.1 | Waits for the daily run | The Operations Director writes a daily report and may open one small Proposal PR to `main` with evidence (FR-23, FR-25) | report, Proposal PR |
| 4.2 | Reads and merges or closes it | The change applies from the next Story; it can be rolled back (FR-25) | `main`, next Story |

## Known defects and the User-level workaround

| Cause | Expected symptom | Workaround, logged each time |
| --- | --- | --- |
| V1 stdin read | A `celestia` process alive past 2 min with no runner socket open | Kill that one `celestia` process |
| V2 busy skip | An Agent `busy` with unread items and a still transcript | Follows from the V1 kill |
| V3 no App Validator after start | Only after a stop and start | Avoid a stop mid-run; if one happens, record it |
| V4 Dev stopped before push | `session.ended story-end` with no PR at `HEAD` | Let the Factory recover; record what it does |
| V5 setup branch | `celestia push` refuses `CF206` on a setup Story | Answer the Escalation as the User; record the path |
| V6 BMAD missing | Fixed by the install in 1.1 | — |
| V7 old meter files | Budget higher than the Role sum | Compare `budget.json` with the per-Role sum |
| V8 placeholder | Labs tab keeps the placeholder pane | None; cosmetic |
