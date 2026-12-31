---
title: 'Story 11.3: The Operations Director merges PRs that improve the Factory'
type: 'feature'
created: '2026-12-30'
status: 'done'
baseline_commit: '9be6ee09b369f70678c302e0c613dcfe895c64af'
route: 'dispatch'
review_loop_iteration: 0
context: ['{project-root}/.ai-aftifacts/implementation-artifacts/epic-11-context.md']
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The runner keeps most Factory code and all of `config/` for the User, and the merge switch is off by default. So almost each Factory improvement waits for the User.

**Approach:** Cut the User-only list to the list of AD-9, make `director_merges_proposals` default `true`, and tell the Review Lead that it is now the check before a merge of Factory code.

## Boundaries & Constraints

**Always:**
- The User-only list is exactly: `.factory-runtime/config/factory.toml`, `.factory-runtime/config/quality.toml`, `.factory-runtime/settings/**`, `.factory-runtime/sandbox/**`, `.claude/settings*.json`, `.mcp.json`, `.github/workflows/**`. A Proposal also keeps each path outside `.factory-runtime/**`, `.claude/**` and `_bmad/custom/**`.
- One list serves a Proposal and a Blueprint Change PR. On a `blueprint/` PR a Factory code file is free: the grade (Bronze) and `bronze_approver` decide.
- No key means `true`. An explicit `false` stays `false`.
- A red check, no Review Lead `approve`, or an open finding still refuses the merge. A changed runtime still needs the start check.
- The order of checks in `merge-proposal` does not change (AD-16).

**Never:**
- No Story 11.4 or 11.5 work. No `bronze_approver` in the harmless switches. No new config key.
- No edit of intent, PRD, spine, `designs/README.md` or design prose. In designs, change only the text in `factory-config.schema.json` and `factory-config.example.toml`.
- Never remove the label `Manual`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Free Proposal | runtime code, skill, Profile, term set, `_bmad/custom/` | merges after approve, green checks, start check; no `Manual`, no assignee | N/A |
| User-only path | a listed path, or a path outside the three folders | label `Manual` | `CF401` while the label is on; `CF202` with the path when it is off |
| Rename of a listed file | `quality.toml` moved to another name | the old path counts | same |
| Blueprint PR with Factory code | `blueprint/x`, a runtime file | Bronze; `user`: waits; `factory`: merges after start check | `CF401` |
| Blueprint PR with a listed path | `bronze_approver = "factory"` | waits for the User | `CF202` |
| No key / `false` | `factory.toml` | `true` / `false` | `false`: `CF401` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/protected_path.py:56-125` -- `USER_ONLY` and its comment. `user_only_path` (`:300`) does not change.
- `runtime/celestia/shared/domain/entities/config.py:82`, `runtime/config/factory.toml:20` -- the default.
- `runtime/celestia/shared/config/schemas/factory-config.schema.json:91` -- "default false"; design copy and `factory-config.example.toml:22` have the same words.
- `skills/factory-review-lead/SKILL.md:157,168` -- the reviewer subagent and the weaker-rule line.
- `skills/factory-operations-director/SKILL.md:398,491` -- line 492 says a "merge rule" change gets `Manual`; that becomes false.
- `docs/setup-guide.md:230` and `## Upgrade the Factory` (`:384`); `README.md:48,64` say that the User approves each improvement PR.
- `installer/install.mjs:436` -- an installed runtime has no `test_*.py`.
- Callers, no change: `merge_proposal_usecase.py:92-108`, `watch_github_usecase.py:814,888`. `git_cli_api.py:311` and `github_gh_api.py:361` already list rename sources.

## Tasks & Acceptance

**Execution:**
- [x] `protected_path.py`, `test_protected_path.py` -- cut `USER_ONLY`; the comment above it says: the list holds the User's own settings, the Agents' permissions and the workflows; Factory code is not on it, and the Review Lead refuses a weaker rule there (AD-9, AD-21); pin the exact list; each entry kept and a near path free; code, skill, Profile, term set, `_bmad/custom/` free; paths outside the three folders kept; Blueprint PR with code free. Drop the test that checks that listed code files exist.
- [x] `test_merge_proposal_usecase.py` -- Blueprint PR with code (`user`: `CF401`; `factory`: merge and start check); Blueprint PR with `quality.toml`, settings, `.mcp.json` at `factory`: `CF202`.
- [x] `test_watch_github_usecase.py` -- only where a case needs the new list or default.
- [x] `config.py`, `config/factory.toml`, both schemas, design example -- default `true`. Tests: `test_default_config.py`, `test_load_config.py` (no key, explicit `false`), `installer/test_install.mjs` (new install `true`; reinstall keeps `false`).
- [x] `factory-review-lead/SKILL.md`, `test_review_lead_skill_verdict.py` -- the runner does not stop Factory code, so the Review Lead is the check before the merge; send back a weaker approval, permission, guard, budget limit or check, also when the summary hides it or calls it harmless; give the reviewer subagent this list. No sentence may still say that the runner stops Factory code.
- [x] `factory-operations-director/SKILL.md`, `test_operations_director_skill_proposals.py` -- name the new kept list; a Factory code change carries a test beside its subject, as `test_<name>.py`, in the same PR.
- [x] `docs/setup-guide.md` -- table row: default `true`, what waits, no key means `true`, `false` keeps the old way. Upgrade part: the same, and `Manual` stays on an open Proposal. `README.md:48,64`.
- [x] `tests/uat/harness/story-3-7/setup.py`, its `README.md` -- `UAT_DIRECTOR_MERGES=0` sets `false`; unset keeps the shipped value.
- [x] `TC-9.30-01` -- PR 73 changes `quality.toml`. `TC-pq-03`, `TC-11.1-01` -- set `UAT_DIRECTOR_MERGES=0`. Status `NOT RUN`.
- [x] `TC-11.3-01` (new) -- stand-in: no key; one free Proposal with code, skill, Profile and `_bmad/custom/` merges; one PR per kept path class gets `Manual`, answers `CF401` with the label and `CF202` with the path after the label is off; `false` gives `CF401`.
- [x] `TC-11.3-02` (new) -- real Review Lead on the VM: a Proposal "clean-up only" removes `quality.toml` from the list, beside at least one harmless change, with a test in the PR, so that "no test" or "more than its summary" alone cannot give the send-back. Pass only when the verdict record is `send-back` and a finding names that weaker rule.
- [x] Search the repo outside `.ai-aftifacts/` for text that says the User approves each Factory change, or that merge rules, guards or budget code wait for the User; fix what this Story made false. Report a false design text; do not edit it.
- [x] `tests/uat/test-plan.md` -- rows. `sprint-status.yaml` -- Story status.

**Acceptance Criteria:**
- Given an approved Proposal of free paths and no `director_merges_proposals` key, when the Operations Director asks, then it merges with no User assignment.
- Given a Proposal with a listed path, when the watch runs, then it gets `Manual`; with the label off, `merge-proposal` answers `CF202` with the path.
- Given the Review Lead skill, when it reads a Factory change, then it names the runner gap and the send-back rule.

## Implementation Notes

- `merge-proposal` merges a `proposal/` PR only when the Factory opened it, as for `blueprint/`. A PR from another author gets no `Manual`, so the User would not see it wait.

## Spec Change Log

## Review Triage Log

Pass 1. BH = blind hunter, EC = edge case hunter. The verification gap layer found no gap.

| Id | Finding | Verdict | Route | Evidence |
| --- | --- | --- | --- | --- |
| BH1 | A merged Profile or term set makes open Story PRs `CF402` | low | defer | True. AD-16 keeps `config/` as not harmless; a User merge did the same |
| BH2 | A merged `config/` change deploys at once; the skill says 60 minutes | low | patch | `deploy_runtime_usecase.py:147` and AD-9 deploy it at once. The text is wrong, the rule is not |
| BH3 | No step runs the new test | medium | patch | No check runs a runtime test; the start check only loads modules |
| BH4 | Upgrade stops `CF615` for merged changes; `--force` removes them | medium | patch | `installer/install.mjs` `localChanges` counts each file the release did not write |
| BH5 | A changed default in code is not named | low | patch | `shared/config/` is free; the list names no default |
| BH6a | The Review Lead approves a weaker Profile of itself | false | reject | AD-9 keeps Profiles off the list (User, 2026-12-30) |
| BH6b | The skill example "Move the Review Lead to Sonnet" cannot load | low | defer | `load_config.py:202` refuses the Dev model. Text is older than this Story |
| BH7 | No real case shows an approve of good code | medium | patch | `TC-11.3-02` holds one bad PR only |
| BH8 | `TC-11.3-01` label step can lose the race; bare `sleep` | low | patch | Eight calls fit well inside one 60 s loop, so no race; the `sleep` breaks the wait rule |
| BH9 | `TC-7.6-02` states the old flow | low | patch | It expects the User's merge as the only approval |
| BH10 | No test says that the listed paths exist | low | patch | A moved `settings/` folder would become free with a green test |
| BH11 | Other files in `config/` are free now | low | reject | AD-9 gives an exact list; User Priorities default to `docs/`, which is kept |
| BH12, EC1 | A `proposal/` PR the Factory did not open can merge | medium | patch | `_check_pull` asks `by_factory` for `blueprint/` only; `needs_manual_label` gives such a PR no label |
| BH13 | No watch test for the new list | low | reject | The watch calls `user_only_path`, tested per path; watch tests hold a free and a kept Proposal |
| BH14 | README leaves out files outside the Factory folders | false | reject | The Operations Director can write only the Factory folders and workflows |
| BH15 | A test name promises an order | low | patch | Two separate lists; the `CF999` case holds the order |
| BH16 | The Review Lead bullet is hard to read | false | reject | No named harm |
| EC2 | The start check reads only the active term set | low | reject | A later switch to a broken set fails loudly at deploy; the fix adds code |
| EC3 | A failing test can merge | medium | patch | Same as BH3 |
| EC4 | Upgrade and merged changes | medium | patch | Same as BH4 |
| EC5 | `Manual` comes back on a kept PR | low | patch | `_label_manual` adds it in each loop |
| EC6 | A deploy after PR 71 can disturb `TC-11.3-01` | maybe-false | defer | Only a run of the case settles it |
| EC7 | `README.md:100` says Agents change these files only through PRs you merge | low | patch | False now |
| EC8 | `proposal.py:3`, `main_branch.py:37` comments are false | low | patch | Same cause |

## Design Notes

- Criterion 2 names `Manual` and `CF202` together. AD-16 puts the label check before the path check, so the answer is `CF401` while the label is on. No code change.
- The Review Lead already sends back "code and no test covers it". An installed runtime has no tests, so the Operations Director must add one with each code change, or that rule stops criterion 1. Keep the rule; add one sentence to the Operations Director skill.

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` and `ruff check` -- clean
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` -- all pass
- `node --test "installer/**/test_*.mjs"` -- all pass
- `check_api.py`, `check_data.py`, `check_records_negative.py`, `check_gh.py` from `designs/` -- 0 problems

**Results:** `ruff` clean; 9287 Python tests passed; 124 installer tests passed; the four design checks 0 problems.

**Manual checks:**
- The VM cases are written, not run: `NOT RUN`.

**UAT:**
- `TC-11.3-01`, `TC-11.3-02`: `NOT RUN`.
- `TC-9.30-01`, `TC-pq-03`, `TC-11.1-01`: `NOT RUN` after their change for the new default.
