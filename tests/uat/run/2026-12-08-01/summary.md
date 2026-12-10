# User journey run — 2026-12-08-01 (run 2) — summary

RETRO-9-05 final gate. Host `factory-lab`, product `bmad-labs/celestia-factory-test`, runtime
`45f5785873dd…` built from the 9.15–9.20 branch. Court start 19:57:41 UTC; observation ended 22:06 UTC
(2 h 08 min). Journey map: `tests/uat/run/2026-12-03-journey/journey-map.md`.

- Findings with evidence: `findings.md` (J1–J7).
- Timed steps, User actions and every observation: `log.md`.
- Records, GitHub objects, transcripts and pane captures: `evidence/run2/`.

## Start state (verified before the first step)

- 0 open PRs, 0 open issues.
- `main` = `30c6fd18` (fresh install on the `e359b53` tree); `staging` = `b3883ab` after wiki PR #135
  merged at 20:00:02.
- Readiness bronze at `30c6fd18`: failed `readme, gitignore, pr-template, ci-green, holdouts-on-staging`.
- One start warning, exactly: "the Blueprint has no spec; the Factory goes on without it" (19:57:41).
- Five Agents: PO Nahida, Architect Zhongli, DM "Domain Keeper", Review Lead Neuvillette, OD Asmoday.
- Budget cap 100 USD/day, 0 USD spent at start (per-Role sum equals the total).

## Result

| Journey | Result | Notes |
| --- | --- | --- |
| UJ-1 Hand over a Blueprint | **PASS** | Plan PR #136 opened 20:04:21, plain read-back + one gap list. User answered 20:04:36; Decision Record 20:05:01 quotes the User's words; runner merged to `staging` 20:05:22 (46 s after the answer). |
| UJ-2 Answer only real decisions | **PASS with defects** | 7 User answers (1 Plan PR, 2 Silver — the second a repeat at the rebased SHA —, 1 setup decision, 3 blocked-OD time-outs) and 3 Setup PR merges. The Review Lead reviewed every Story PR and sent 2 back with real findings. Defects J1–J7 below; none needed an operator workaround. |
| UJ-3 Test the Release on `staging` | **PASS** | `factory:release` issue #153 at 22:04:50. CLI on a scratch `staging` clone (`f8104ee`) behaves as the PRD says: add/list/done, unknown number exits 1, a corrupt file reads empty. No CLI problem found, so no issue filed. |
| UJ-4 Review a Proposal | **SKIPPED** | The daily review ran at 19:59 (report `2026-12-07.md`); UJ-4 applies only if it has not. |

### Pass criteria (RETRO-9-05)

| Criterion | Result |
| --- | --- |
| UJ-1..UJ-3 PASS | Yes (UJ-2 with defects) |
| No operator workaround | Yes — every User action is one the map assigns: answer the Plan PR, answer Escalations, merge Setup PRs. No pane typing, no kill, no hand edit, no second `start`. |
| No silent gap longer than the longest deadline (30 min) | Yes — the largest inter-record gap is 9.7 min (20:35:54 → 20:45:35); the largest Story stall is 18 min 58 s (20:27:12 → 20:46:10). |
| Every `turn.ended` `next: unsettled` followed by a ring or an Escalation | Vacuous — 0 `unsettled` in 235 `turn.ended` records. |
| A `factory:release` issue | Yes — #153. |

## Per-step table

### UJ-1 — hand over a Blueprint

| # | Time | User / Factory | Observed in |
| --- | --- | --- | --- |
| 1.2 | 19:57:41-52 | `start` warns once ("without it"); five sessions start | runner log, `sessions.json` |
| 1.2 | 19:57:46 | readiness bronze at `30c6fd18` | `grades/readiness.jsonl` |
| 1.3 | 20:04:21 | PO opens draft Plan PR #136 to `staging`, assigned to the User, one work unit `spec-todo-cli`, 3 setup + 4 feature Stories, one gap list | PR #136 |
| 1.4 | 20:04:36 | **User**: "Yes, approve the split. Dev tools in dev dependencies only is fine. Go ahead." | PR #136 comment |
| 1.4 | 20:05:01 | `decision.recorded` with `user_words` | `decisions.jsonl` |
| 1.4 | 20:05:22 | Plan PR #136 merged to `staging` (`73df020`) | PR #136 |

### UJ-2 — answer only real decisions

| # | Time | User / Factory | Observed in |
| --- | --- | --- | --- |
| 2.1 | 20:05:36 | Lab `lab-1` `Mondstadt`; Dev Albedo, Validator Jean; claims `todo-cli.1` | `labs.jsonl` |
| 2.2 | 20:10:13-20:11:10 | PR #137 `31754492`; build-result; criterion pass | PR, `holdouts.jsonl` |
| 2.2 | 20:21:59 | obligation ring on the validating row (deadline 20:21:10) | `obligations.jsonl` |
| 2.2 | 20:23:37-20:24:39 | DM spends a Lab loop to "open" the already-open PR (J1), then the Review Lead is asked and reviews | `runs/todo-cli.1/state.jsonl` |
| 2.2 | 20:26:48 | Review Lead sends PR #137 back with 3 findings (coverage scope, mypy scope) | PR review |
| 2.2 | 20:27:00-20:46:10 | re-dispatch refused by an idle Dev session (J2); DM notices 19 min later from the health digest and nudges the Dev | runner log, DM turns |
| 2.3 | 20:50:13 | Silver Escalation #138 (20 uv.lock flags, unreadable — J7) | issue #138 |
| 2.3 | 21:01:23-24 | **User** answers #141 (option 1, merge setup PRs with the red check) and #138 (approve) | issue comments |
| 2.4 | 21:01:40 | **User** merges Setup PR #140 (README) to `main`; `todo-cli.readme` `merged` 21:02:08 | PR #140, `runs/todo-cli.readme` |
| 2.2 | 21:02:31-21:15:47 | merge refused `CF402` (staging moved by README); rebase `00565bae`; re-review approve; Silver again; **User** re-approves 21:14:49; **merged 21:15:47** | `requests.jsonl`, issue #138 |
| 2.4 | 21:16:47 | **User** merges Setup PR #143 (`.gitignore`); 21:21:08 #144 (PR template) | PRs #143, #144 |
| 2.2 | 21:24:04-21:41:56 | `todo-cli.2` PR #145: one finding, fixed; `CF402` (staging moved by the PR template); rebase `f1678cb9`; **merged Gold 21:41:56** | `runs/todo-cli.2` |
| 2.2 | 21:43:06-21:54:46 | `todo-cli.3` starts with no worktree, is forced `blocked`, re-dispatched (loop 1); PR #150; **merged Gold 21:54:46** | `runs/todo-cli.3` |
| 2.2 | 21:55:33-22:02:17 | `todo-cli.4` same no-worktree block, re-dispatch (loop 1); PR #151; **merged Gold 22:02:17** | `runs/todo-cli.4` |
| 2.3 | 21:42:45-21:47:46 | issues #147, #148, #149: the OD blocked on a pane prompt 30 min (J6) | issue bodies |
| 2.3 | 22:01:0x | **User** answers all three: "Restart the Operations Director session…" | issue comments |
| 2.4 | — | 3 Setup Stories merged; the `main → staging` sync wrote `done` each time | `runs/*/state.jsonl` |

### UJ-3 — test the Release on `staging`

| # | Time | User / Factory | Observed in |
| --- | --- | --- | --- |
| 3.1 | 22:04:50 | Release issue #153 `factory:release`, assigned to the User, staging `f8104ee`, try-it commands | issue #153 |
| 3.2 | 22:04:35-22:06 | **User** runs the CLI on a scratch clone of `staging`: `Added 1. buy milk`; `1. [ ] buy milk`; `Done 1. buy milk`; `1. [x] buy milk`; `todo done 99` → one stderr line, exit 1; corrupt state → empty list, exit 0; `uv run main.py add` works | this session's terminal, recorded in `log.md` |
| 3.3 | — | No CLI problem found; no issue filed | — |

## What went well

- **UJ-1 without a User workaround.** The PO read the Blueprint, the DM diagnosed staging's red checks,
  the PO wrote a real plan with one gap list, and the runner merged it 46 s after the answer with a
  Decision Record that quotes the User verbatim.
- **The Lab pipeline produced a working product.** 4 feature Stories and 3 setup Stories merged in 1 h 56
  min of Story time; `.2`–`.4` were Gold and merged on the Review Lead's verdict with no User question.
- **The Review Lead found real defects** (coverage scope misses `main.py`; mypy exclude is a deny-list) and
  the Dev fixed them.
- **The obligation sweep rang on time** for every deadline it owned, and the health digest named the blocked
  Operations Director.
- The Release report is plain words with copy-pasteable checks.

## What went wrong (detail in `findings.md`)

1. **J1** — the DM and the OD concluded PR #137 did not exist while it was open at the validated SHA; one
   Lab loop was spent re-reporting it.
2. **J2** — after the send-back, the re-dispatch was refused by an idle Dev session and nothing noticed for
   19 min; the DM recovered only because the 15-minute digest woke it.
3. **J3** — a fresh Dev session twice started with no worktree; the DM forced a fabricated `blocked` result
   to get a new one, spending a Lab loop each time.
4. **J4** — every Setup PR merge to `main` moved `staging` and invalidated the in-flight PR grade (`CF402`);
   `.1` and `.2` each needed a rebase + re-review + re-grade, and `.1` needed a second Silver approval.
5. **J6** — the OD was blocked on an interactive permission prompt from 21:05 to the end; one blocked
   session produced three User Escalations, and the recommended "restart the owner's session" is not
   actionable by any Role.
6. **J7** — the Silver Escalation repeated the whole 662-line lock diff 20 times (and flagged the product
   package `todo 0.1.0` as an unplanned dependency).

## Not observed / open

- The readiness grade never settled after the merges: the only rows are start bronze and 20:35 bronze, and
  the last runner lines say "readiness of f8104ee waits at PR 151: no result for holdouts". The 30-minute
  settle window had not closed at the stop, so this is not called a defect.
- The OD stayed `waiting` at the stop; the DM received the User's three "restart" answers but dismissed them
  as the repeated health digest, so #147–#149 stayed open.
- Retro PR #152 was open and under Review Lead review at the stop (outside UJ-1..3).
- The Release report asks the User one open question: should the task file live in the project folder or in
  the home folder? Left unanswered.

## Final state

- `staging` = `f8104ee` (all 7 Stories merged); `main` = `60a864e` plus the setup merges.
- GitHub: no Story or Setup PR open; PR #152 (Retro) open and under review. Issues #138 and #141 closed
  after the answers; #147, #148, #149 (blocked OD, answered 22:01, still open), #153 (Release) open.
- Budget: **75.26 USD of 100** today; per-Role sum equals the total (no V7 gap); `five_hour` 24 %.
- Court: Nahida, Zhongli, Domain Keeper, Neuvillette (busy on Retro PR #152), Jean, Albedo; Asmoday
  `waiting` on the pane prompt. Lab `lab-1` still open.
- Nothing to restore: no product code, config or threshold was changed by the operator; the only local
  artifact is the scratch clone `/tmp/uat-cli-check` (outside the product repo).
