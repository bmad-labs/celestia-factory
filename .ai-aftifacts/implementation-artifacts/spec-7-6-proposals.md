---
title: '7.6 Proposals the User approves'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '78f7955'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** FR-25 says the Operations Director proposes a Factory change as one small PR the User merges,
with its evidence and the metric it should move. The runtime already routes a `proposal` PR to `main` from
a `proposal/` branch and allows the Protected paths, but nothing checks that the body is good enough to
judge, and the Operations Director skill has no Proposal rule.

**Approach:** A pure rule checks the body: a plain summary first, then `## Evidence`, `## Metric` and
`## Past cases`, each with content; evidence must carry a link or a path, the metric must name `SM-<n>` and
a direction. A change that moves what a Story costs also needs `## Cost`, which states the expected cost
per finished Story and keeps SM-2, SM-3, SM-5 and SM-8. `celestia pr open` runs that check on a
`proposal/*` head before its first GitHub call and refuses with `CF101`, naming the part. The Operations
Director skill gains `## Proposals`.

## Boundaries & Constraints

**Always:** one small change per Proposal; branch `proposal/<slug>`, base `main`; the check runs before
`find_pr` and before `gh`; only the User merges; a Blueprint finding goes to the PO or the Architect as a
Blueprint Change PR; a cost Proposal never expects a drop in SM-2, SM-3, SM-5 or SM-8; a dropped metric
after a merge opens a rollback Proposal.

**Never:** no new command, record kind, error code, schema, config key or snapshot; no `designs/` edit; no
change to the PR base table, the Protected rows or the Role table; no change to any other PR kind; no
commit or push; `shared/domain/` stays standard library only.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
| --- | --- | --- | --- |
| Thin body | `proposal/*` head, no `## Evidence` | refuse before the PR lookup | `CF101`, the message names `## Evidence` |
| No summary | body starts with a heading | refuse | `CF101` names the plain summary |
| Evidence with no link | `## Evidence` holds prose only | refuse | `CF101` names the link or path |
| Metric, no direction | `## Metric` holds `SM-6` only | refuse | `CF101` names the direction |
| Cost change, no `## Cost` | diff touches `profiles/` or `factory.toml` | refuse | `CF101` names `## Cost` |
| Cost change that drops a metric | `## Cost` omits SM-8 | refuse | `CF101` names SM-8 |
| Complete Proposal | all sections present | open the PR on `main` | none |
| Any other PR kind | `plan`, `story`, `setup`, `blueprint`, `retro` | unchanged | unchanged |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/proposal.py` — new pure rule: `proposal_problem(body, cost)`,
  `cost_proposal(files, body)`, `PROPOSAL_SECTIONS`, `COST_METRICS`
- `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:59-94` — `execute` keeps the
  `own_worktree_for_branch` result and calls `_refuse_thin_proposal` on `kind == proposal`, after the Role
  and branch checks and before `find_pr`; `_text` stays the one body builder
- `runtime/celestia/shared/domain/rules/github_writes.py:30-51` — already maps `proposal` → `main`,
  Operations Director only, `proposal/`; do not touch
- `runtime/celestia/shared/domain/rules/protected_path.py:83-90` — already gives the Operations Director
  `.factory-runtime/**`, `.claude/**`, `_bmad/custom/**`, `.github/workflows/**`; do not touch
- `runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py` — required
  `request_id`, `kind`, `branch`, `title`, `summary`, `body`; no change
- `runtime/celestia/shared/domain/rules/agent_command_catalog.py:1140-1190` — `agent.pr.open` schema;
  no change
- `skills/factory-operations-director/SKILL.md` — new `## Proposals` between `## Interviews` and
  `## Final save`; the `## Daily review` text already points a finding at a Proposal PR
- `runtime/celestia/shared/files/repositories/po_skill_section.py` — `section(heading, skill)` reads a
  skill's text; the test reuses it
- `runtime/celestia/shared/files/repositories/test_operations_director_skill_wiki.py` — the
  prose-normalised parametrised shape to copy
- `runtime/celestia/modules/publishing/usecases/fakes.py` — `FakeGit(changed=...)` is what
  `changed_paths` answers; the use case test seeds the diff there

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/proposal.py` — the body rule and the cost detection
- [x] `runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` — the pre-GitHub check
- [x] `runtime/celestia/shared/domain/rules/test_proposal.py` — the rule cases
- [x] `runtime/celestia/modules/github_writes/usecases/test_open_pr_usecase.py` — the three Proposal cases
- [x] `skills/factory-operations-director/SKILL.md` — `## Proposals`
- [x] `runtime/celestia/shared/files/repositories/test_operations_director_skill_proposals.py` — the text
- [x] `tests/uat/testcases/TC-7.6-01-a-proposal-is-checked-then-lands-on-main.md` — the refusal and the open
- [x] `tests/uat/testcases/TC-7.6-02-the-proposal-rule-and-a-live-proposal.md` — the skill and the live legs
- [x] `tests/uat/test-plan.md` — both cases in the index and the harness gate

**Acceptance Criteria:**
- Given a finding that needs a Factory change, when the Operations Director opens a Proposal, then it is
  one small change on `proposal/<slug>` to `main`, with a plain summary, the evidence, the metric and its
  movement, and the past cases
- Given a Blueprint finding, then the PO or the Architect opens a Blueprint Change PR instead
- Given a cost Proposal, then `## Cost` states the expected cost per finished Story with past evidence,
  its quality effect, and keeps SM-2, SM-3, SM-5 and SM-8
- Given a Proposal before it is opened, then it was run over past finished Stories and the result is in
  `## Past cases`
- Given the User merged a Proposal, then the locked deploy applies it and the next daily reports say
  whether the metric moved; a drop in SM-2, SM-3, SM-5 or SM-8 opens a rollback Proposal

## Implementation Notes

- **The check lives in the use case, not the request model.** `from_params` cannot see the worktree, and
  the cost detection needs the branch's diff. The use case already receives `GitApi` and the worktree
  path, and it runs the check after the AD-23 Role and branch refusals, so a wrong Role still learns
  nothing about the body.
- **The check runs before `find_pr`.** A retried open carries the same valid body, so the idempotent
  lookup keeps working; a thin body is refused before any GitHub call, which the use case test asserts by
  the empty `lookups` and `pulled` lists.
- **The diff is read with `origin/main` to `HEAD`.** AD-23 fixes the base at `main`, so the branch point
  and the PR base are the same ref; `origin/main` exists in every Factory work clone (Story 1.5 fetches
  it). A branch with no commit of its own answers no path, which keeps the cost check off a rules-only
  change.
- **`cost_proposal` reads the paths, and the body only for the skill or script case.** A `profiles/` file
  sets a model, effort or window; `factory.toml` sets the window and the limits. A skill or script is a
  cost change only when the body says it removes an LLM turn, because the same edit that keeps every turn
  is a quality change. This keeps a `.py` rule fix out of the cost rule, where only the Profile and config
  paths matter.
- **A `## Cost` message names every missing metric.** The message lists the four that are absent, so one
  retry fixes the body instead of one retry per metric.
- **A plain repository path is evidence, with or without backticks.** The message says "link or path", so
  `reports/2026-11-07.md` must pass. The rule asks for a folder and one of `.md`, `.py`, `.toml` or `.sh`;
  a bare `README.md` stays refused because the User cannot tell where it is, and prose stays refused.
- **The metric must say how much.** "SM-6: lower" has a direction and no amount, so it is refused. The
  metric id itself carries a digit and is cut before the digits are counted; a percentage, any other
  number, or `keep` satisfies the amount.
- **A stated drop is refused line by line.** A `## Cost` line that names a protected metric and says
  drop, lower or fall is refused, naming the metric. A line that also says `keep` states the quality
  effect, so "keeps SM-3 from falling" is accepted rather than read as a drop; without that guard the
  most natural way to promise the metric holds would be refused.
- **An empty section is refused by the same lookup as a missing one.** `sections.get` answers `""` for a
  heading with only blank lines, which is falsy, so both cases take the same message; the new case pins
  it so a later refactor to a membership test cannot reopen it.
- **The rule parser is line based and ends a section at any heading.** It counts a heading inside a
  fenced block as a heading too. The skill asks for one line per item under each section, so a Subsection
  is not the shape it teaches; a quoted document in a fence could be misread. Story 7.2 accepted the same
  risk in `wiki.lesson_sections`, and a stricter parser buys nothing the skill text does not already fix.
- **No shared section parser was extracted.** `wiki.lesson_sections` collects lesson sections and this
  collects headings into a map; a shared helper would touch Story 7.2 code for no behaviour change
  (Duplicated Code, accepted).

## Verification

**Gates**, run on `feat/7-6-proposals` over the working tree, 2026-11-08:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1070 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5692 passed, 0 failed (5 m 30 s). 46 of them are new in this Story |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

The 46 new cases: `test_proposal.py` 25 (`## Evidence` absent, prose evidence, six evidence shapes, empty
section, no plain summary, `## Past cases` absent, no metric id, no direction, no amount, three cost cases,
the complete body, five cost-detection cases), `test_open_pr_usecase.py` 3 (thin body refused, cost Proposal
refused, complete Proposal opens), `test_operations_director_skill_proposals.py` 18. The baseline `78f7955`
is 5646, so the suite grows by 46.

**Falsification.** Each mutation was applied to the working tree, the named test file run, then the file
restored from its own saved text. `git status` after the round names the same 11 paths as before it.

| Mutation | Result |
| --- | --- |
| The summary check is cut from `proposal_problem` | 1 fails: `test_should_refuse_a_proposal_with_no_plain_summary_when_the_body_is_checked` |
| The direction check is cut | 1 fails: `test_should_refuse_a_proposal_with_no_metric_direction_when_the_body_is_checked` |
| `## Past cases` is cut from `PROPOSAL_SECTIONS` | 1 fails: `test_should_require_a_past_cases_line_when_the_body_is_checked` |
| The evidence link check is cut | 1 fails: `test_should_refuse_a_proposal_whose_evidence_is_no_link_or_path_when_the_body_is_checked` |
| The plain-path alternative is cut from `LINK_OR_PATH` | 11 fail: every case whose evidence is the plain path, the five-shape test included |
| The metric id check is cut | 1 fails: `test_should_refuse_a_proposal_with_no_metric_id_when_the_body_is_checked` |
| The amount check is cut | 1 fails: `test_should_refuse_a_proposal_with_no_metric_amount_when_the_body_is_checked` |
| The cost rule is cut from `proposal_problem` | 2 fail: `test_should_require_cost_and_the_four_metrics_when_a_cost_proposal_is_checked` and `test_should_refuse_a_cost_proposal_that_expects_a_drop_when_the_body_is_checked` |
| The drop check is cut | 1 fails: `test_should_refuse_a_cost_proposal_that_expects_a_drop_when_the_body_is_checked` |
| The `keep`-line skip is cut from `_expects_drop` | 1 fails: `test_should_accept_a_cost_line_that_keeps_a_metric_from_falling_when_the_body_is_checked` |
| `sections.get(heading)` becomes `heading not in sections` | 1 fails: `test_should_refuse_a_proposal_with_an_empty_section_when_the_body_is_checked` |
| `_refuse_thin_proposal` is cut from `execute` | 2 fail: `test_should_refuse_the_open_when_a_proposal_body_lacks_evidence` and `test_should_refuse_the_open_when_a_cost_proposal_names_no_cost` |
| The diff is replaced by `()` in `_refuse_thin_proposal` | 1 fails: `test_should_refuse_the_open_when_a_cost_proposal_names_no_cost` |
| The rollback line is cut from the skill | 1 fails: `test_should_name_the_one_change_and_the_rollback_when_the_od_reads_the_proposals_section` |

**AC to test.**

| AC | Seam | Named tests | Gap |
| --- | --- | --- | --- |
| 1 | `open_pr_usecase.py:87-94` `_refuse_thin_proposal`; `proposal.py` `proposal_problem` | the 25 rule cases, the 3 use-case cases | the live OD authoring: `TC-7.6-02` Part B is BLOCKED |
| 2 | `skills/factory-operations-director/SKILL.md` `## Proposals` | the 18 skill cases | the routing to the PO or the Architect: `TC-3.7-01`/`-02` cover the Blueprint PR; no new test |
| 3 | `proposal.py` `_cost_problem`, `_expects_drop` and `cost_proposal` | the cost and drop cases, the five detection cases, the use-case cost case | a real profile change is not exercised end to end; `TC-7.6-01` states why |
| 4 | the skill text | `## Past cases` and "past finished Stories" cases | a real replay over past Stories: `TC-7.6-02` Part B is BLOCKED |
| 5 | the skill text | the locked deploy, the next report and the rollback cases | the real merge, deploy and follow-up report: `TC-7.6-02` Part B is BLOCKED |

**UAT**, cases `TC-7.6-01` and `TC-7.6-02`, indexed in `tests/uat/test-plan.md`. Neither has run: no VM
run was made for this Story.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.6-01` | AC 1 through the real `celestia pr open`: a thin body refused `CF101` before any `gh` call, a complete Proposal opened on `main` from `proposal/<slug>`, with the answer read inside `data` and the create count read from a log the case proves exists | NOT RUN, runnable |
| `TC-7.6-02` | AC 1 to 5 through the installed skill, read only from the `## Proposals` section, then a live Proposal authored, merged, deployed and watched, with a rollback on a drop | Part A NOT RUN, runnable; Part B BLOCKED on a live OD turn, a User merge and the next daily report |

**Not verified.** No VM run; no live Proposal, merge, deploy or follow-up report. `sprint-status.yaml`
now reads `7-6-proposals-the-user-approves: in-progress`; the review pass and the leader own `done`.

**Manual checks:**
- `.factory/` after the open: no record, because `pr open` writes none; the `gh` call log is the evidence

### Fix round 1, 2026-11-08

The verifier's findings 1 to 5 are fixed. Findings 6 to 8 (the `TC-7.6-02` Part A grep counts and scope,
and the `TC-7.6-01` absent-log check) are closed by fix round 2 below.

| # | Change | Where |
| --- | --- | --- |
| 1 | The evidence check accepts a path with a folder and a `.md`, `.py`, `.toml` or `.sh` suffix, with or without backticks; prose and a bare file name stay refused | `proposal.py:28-31`; six-case test |
| 2 | The empty-section branch is pinned by a case; the lookup already required non-blank text | `test_proposal.py` |
| 3 | `## Metric` must state an amount: a percentage, a number after the id is cut, or `keep` | `proposal.py:109-115` |
| 4 | A `## Cost` line that names SM-2, SM-3, SM-5 or SM-8 with drop, lower or fall is refused; a line that also says `keep` passes | `proposal.py:118-152`; three cases |
| 5 | The falsification row for the refuse-call cut now reads 2, which is what both refusal cases do | the table above |

The skill's `## Metric` bullet names the amount too, so the rule and the text an Agent reads agree.

Gates, this round: `ruff format --check` 1070 files, `ruff check` clean, `pytest` 5692 passed (5 m 30 s),
`node --test` 36 pass. 46 new cases over the 5646 baseline: rule 25, use case 3, skill 18. The rule file
gains 11 cases over the first round.

Falsification, this round: the plain-path alternative cut fails 11, the amount check cut fails 1, the
drop check cut fails 1, the `keep`-line skip cut fails 1, and an empty section accepted fails 1.

**Not verified.** No VM run. `TC-7.6-01` and `TC-7.6-02` Part A stay NOT RUN; Part B stays BLOCKED.

### Fix round 2, 2026-11-08 — the two UAT cases repaired

The verifier's findings 6 to 8 are fixed. This round changes the two cases and this spec; no product code
changes.

| Case | Change |
| --- | --- |
| `TC-7.6-02` | Part A extracts `## Proposals` to `evidence/tc-7602-proposals.md` with `awk` and counts every wording inside that file, so a copy elsewhere cannot satisfy the check: `Blueprint Change PR` at `SKILL.md:56` no longer counts |
| `TC-7.6-02` | The wrong "16 lines" Then is gone. The Thens read `section 1`, a non-empty section (`section-lines` over 30), and the closing `missing 0` |
| `TC-7.6-02` | The wording list gains `and the amount`, the sentence fix round 1 added to the skill |
| `TC-7.6-01` | A precondition and an inline `log-present` line make the create count read a real log; a missing `$UAT_GH_LOG` writes `log-present 0` and fails the new Then |
| `TC-7.6-01` | The Thens read the answer's own fields: `status`, `code` and `message` for the refusal, `data.base` and `data.pr` for the open |

Each case's `Then` that claimed an answer now has a command. A failure response carries no `data`, so the
refusal reads the top-level fields; the open reads inside `data`, where `PullRequestPresenter.to_data()`
puts `pr`, `url` and `base`.

**RETRO-5-04 by hand, four classes.**

| Class | Check | Result |
| --- | --- | --- |
| A seeded id no schema accepts | neither case seeds a `.factory/records` line: `TC-7.6-01` makes a worktree, a branch and a registry session through `write-session.py`; `TC-7.6-02` reads only | no seed to validate; pass |
| A `grep` that cannot match the writer's separator | the 8 `verify:` commands replayed: the create count on a log in the stand-in's `json.dumps` shape (`{"argv": ["pr", "create", ...`), `^exit=2$`, `^log-present [1-9]`, `section 1`, the section-line count, `missing 0`, and the two answer-field reads; plus the two prose checks, the `--head`/`--base` line and the body marker | 8 of 8 hit their value; the create `diff` prints nothing with no create and differs when one is added; the `--head`/`--base` line and the marker match |
| An answer field read outside `data` | the refusal reads `status`, `code`, `message`, which `to_dict` puts at the top and keeps `data` out of; the open reads `["data"]["base"]` and `["data"]["pr"]` | pass |
| A seed written after the runner loaded its journal | no case writes a record, and `write-session.py` writes the registry before the call | pass |

Every new check also ran on the state that must fail it: `log-present 0` with the log removed, `missing 1`
with a wording kept only at `SKILL.md:56`, `section 0` with the section deleted, `invalid CF101 False` for a
message that names no part, and `staging False` for an open answer with the wrong base. A check that cannot
fail is what findings 6 to 8 were.

Gates, this round: `ruff format --check` 1070 files, `ruff check` clean, `pytest` 5692 passed (4 m 45 s),
`node --test "installer/**/test_*.mjs"` 36 pass. No product code changed, so the count stays at fix round 1.

Falsification over the current code, 14 mutations, 13 caught. One survives:

| Mutation | Result |
| --- | --- |
| `"keep" not in folded` cut from `_cost_problem` | 25 passed; no case covers the plain quality-effect clause |

Probes of the current rule:

| Probe | Observed |
| --- | --- |
| `## Metric` holds `SM-6: raise.`, no amount | refused, and the message names the amount |
| Evidence holds `reports/x.md` without backticks | accepted; a bare `notes.md` is refused |
| `## Cost` holds a line `SM-5 will drop.` | refused |
| `## Cost` holds `SM-5 does not keep its target.` with all four ids present | accepted; the `keep` exemption is a substring, so a contradiction on a line that says `keep` passes |
| Changed path `docs/profiles/notes.md` | `cost_proposal` True |

Triage after three rounds:

| # | Finding | State |
| --- | --- | --- |
| 1 | The evidence check refused a plain path | closed in fix round 1: a path with a folder and a `.md`, `.py`, `.toml` or `.sh` suffix passes |
| 2 | AC 1 "by how much" was not enforced | closed in fix round 1: `_states_amount` requires a percentage, a number or `keep` |
| 3 | AC 3 "must not expect a drop" was not enforced | closed in fix round 1: `_expects_drop` refuses a protected metric with drop, lower or fall |
| 4 | Empty-section and `## Cost` branches had no case | half closed: the empty section has a case; the plain quality-effect clause still has none |
| 5 | The refuse-call cut fails 2, not 1 | closed: the record reads 2 |
| 6 | `TC-7.6-02` Part A expected 16 lines and gave 12 | closed: the count is gone, `missing 0` carries the check |
| 7 | `Blueprint Change PR` at `SKILL.md:56` satisfied the check | closed: every grep reads the extracted section |
| 8 | `TC-7.6-01`'s create count passed with no log | closed: `log-present` guards it |
| 9 | `cost_proposal` counts any `profiles/` path part, and any nested `factory.toml` | accepted: a false positive costs one extra section |
| 10 | Deploy and rollback are prose; no code reacts to a metric drop | accepted: out of this Story's scope, AC 5 stays text |
| 11 | `_cost_problem`'s `keep` clause has no case | open, low: the branch works, no test pins it |
| 12 | A `keep` substring exempts a `## Cost` line from the drop check | open, low: "does not keep" and a drop on a `keep` line pass |
| 13 | The skill test does not assert the amount sentence | open, low: the rule and the skill agree, the test lags |

No AC is marked done. Neither case has run; `TC-7.6-02` Part B stays BLOCKED on a live Operations Director
turn, the User's merge and the next daily report.
