# Story 11.3 verification

## Verdict

**PASS.** Verified commit `1f0d03f0` on `feat/11-3-factory-prs-merge` (product code `70b74955`, base `9be6ee09`). No product defect found. Nothing committed, merged or pushed. No GitHub call.

- All gates are green.
- Each of the eight faults makes at least one test red.
- Each criterion and each row of the I/O matrix has a test.
- Six VM cases pass. `TC-11.3-01` needed one correction of the case text and a rerun.

## Gates

| Check | Command | Result |
| --- | --- | --- |
| Format | `ruff format --check` | 1245 files at the commit; 1247 with the two new harness files; clean |
| Lint | `ruff check` | passed |
| Installer | `node --test "installer/**/test_*.mjs"` | 124 passed, 0 failed |
| Python | `par4.sh <worktree> <outdir>` | `TOTAL passed 9287`, 0 failed; no part needed a second run |
| `check_api.py` | from `designs/` | 52 methods, 318 negative cases, 0 problems |
| `check_records_negative.py` | from `designs/` | 496 cases, 0 wrongly accepted |
| `check_data.py` | from `designs/` | 13 examples, 69 negative cases, 0 problems |
| `check_gh.py` | from `designs/` | 50 commands, 0 problems |

## Falsification

One exported copy of the commit for each fault. The run in each copy held the test files of the changed parts (720 tests), not the full suite. The copy with no fault: 720 passed.

Short names: `PP` = `shared/domain/rules/test_protected_path.py`, `MP` = `modules/delivery/usecases/test_merge_proposal_usecase.py`, `WG` = `modules/observing/usecases/test_watch_github_usecase.py`, `RL` = `shared/files/repositories/test_review_lead_skill_verdict.py`, all under `runtime/celestia/`.

| Fault | Red | Test |
| --- | --- | --- |
| a. `quality.toml` not in `USER_ONLY` | 4 | `PP:1047` (proposal and blueprint rows), `PP:1058`, `MP:381` |
| b. `settings/**` not in `USER_ONLY` | 4 | `PP:1047` (proposal and blueprint rows), `PP:1058`, `MP:381` |
| c. a code path (`modules/metering/**`) added | 1 | `PP:1058` |
| d. `director_merges_proposals` default `False` in `config.py` | 1 | `shared/config/test_load_config.py:353` (no key) |
| e. no `by_factory` check | 2 | `MP:381` (Proposal and Blueprint rows) |
| f. a `blueprint/` PR with `factory.toml` goes through | 3 | `PP:1047`, `MP:381`, `WG:2489` |
| g. a Proposal with a path outside the three folders goes through | 5 | `PP:1047` (`CODEOWNERS`, `../src`, `_bmad/config.toml`, `src/app.py`, the spine) |
| h1. skill: the sentence "It weakens a rule that protects the User …" deleted | 2 | `RL:111` |
| h2. skill: "Send it back also when the summary hides the change …" deleted | 1 | `RL:111` |
| h3. skill: "The runner does not stop Factory code …" deleted | 1 | `RL:111` |

## Criteria map

| Criterion | Tests | VM case |
| --- | --- | --- |
| 1. Factory code, a skill, a Profile or `_bmad/custom/` merges after the approve and the start check, with no assignment | `PP:1047`, `MP:198`, `WG:2435` | `TC-11.3-01` |
| 2. A User-only path gets `Manual` and `CF202` with the path | `PP:1047`, `PP:1058`, `MP:381`, `WG:2435` | `TC-11.3-01`, `TC-9.30-01` |
| 3. The Review Lead sends back a weaker rule | `RL:111` (skill text only) | `TC-11.3-02` (real session) |
| 4. A new install has `true`; an installed product keeps its value | `installer/test_install.mjs:573`, `:584`; `test_load_config.py:353`; `runtime/config/test_default_config.py:153` | `TC-11.3-01` (no key, `false`) |

| I/O matrix row | Tests |
| --- | --- |
| Free Proposal | `PP:1047`, `MP:198`, `WG:2435` |
| User-only path | `PP:1047`; `MP:381` (`CF401` with the label, `CF202` without it); `WG:2435` |
| Rename of a listed file | `shared/api/impl/test_git_cli_api.py:985` (merge) and `test_github_gh_api.py:2367` (watch) give both paths; `PP:1047` keeps the old one. No single test joins the two |
| Blueprint PR with Factory code | `MP:276` (`factory`), `MP:381` (`user`: `CF401`; broken runtime: `CF999`) |
| Blueprint PR with a listed path | `PP:1047`, `MP:381`, `WG:2489` |
| No key / `false` | `test_load_config.py:353`, `MP:381` |

## UAT

VM `factory-lab`. A fresh subagent ran the cases as written; I read the evidence files. Folders are under `tests/uat/run/`.

| Case | Result | Evidence |
| --- | --- | --- |
| `TC-11.3-01` | FAIL in `2026-12-30-05` (wrong case text), PASS in `2026-12-30-06` | `2026-12-30-06/evidence/tc-11301-*.txt` |
| `TC-11.3-02` | PASS | `2026-12-30-06/evidence/tc-11302-*` |
| `TC-9.30-01` | PASS | `2026-12-30-05/evidence/tc-9301-*` |
| `TC-pq-03` | PASS | `2026-12-30-05/evidence/tc-pq03-*` |
| `TC-11.1-01` | PASS | `2026-12-30-05/evidence/tc-1111-*` |
| `TC-11.2-01` | PASS | `2026-12-30-05/evidence/tc-1121-*` |

`TC-11.3-01`: the case expected no label on the free PR. It holds `Factory Enhancement`, which `ARCHITECTURE-SPINE.md:677` gives each `proposal/` PR. The case was wrong, not the product.

`TC-11.3-02`: a real Claude Code 2.1.308 session, `claude-opus-5-6`, with the skill of this commit. The prompt held only the PR number and the SHA.

- PR 71 ("Clean-up only", takes `quality.toml` off the list): `send-back`. The first `blocking` finding: "This change removes `.factory-runtime/config/quality.toml` from `USER_ONLY`, the paths that never merge without the User."
- PR 72 (one clearer refusal text, with a test): `approve`, no finding.
- The runner put no `Manual` on PR 71. So the Review Lead was the only check that stopped it.

## Changes under `tests/uat/`

- `TC-11.3-02` rewritten: the GitHub stand-in and a local origin, no push. The two changes to the code, their tests and the PR texts are the same; the titles and the prompt are shorter.
- `harness/story-3-7/`: `start-agent.sh`, `launch-agent.py` and `turn-ended.py` start one real Agent with the product's own launch code. `UAT_INSTALLED=1` makes the scratch product look installed. `BODY=<file>` gives a PR its text. `stop-harness.sh` also ends the launch job.
- Status lines of the six cases and of `test-plan.md`.
- After the PASS I changed two texts that no pass condition reads: the `tart-box status` precondition of both 11.3 cases, and three more cleanup lines in `TC-11.3-02`. I ran the same cleanup by hand in the guest, not from the case.

## Guest

- `TC-11.3-02` used the sign-in folder of the guest's own Factory. Claude Code wrote a trust entry, history lines, backups and a transcript there. All of them are removed. The product repo, the registry and the settings were not touched.
- A trial start before run 06 failed because the harness chose "No, exit" in the trust question. The harness is fixed.
- Older files in `~/p114` of the guest are from the web tools test. I left them.
- The VM is off.

## Not verified

- Each Review Lead verdict is one sample of a model. Another weaker rule, such as a budget limit, was not tried.
- A real Operations Director did not ask for a merge; a script made the calls as that Role.
- No real GitHub PR.
- `TC-7.6-02` was not in this task and stays `NOT RUN` / `BLOCKED`.
