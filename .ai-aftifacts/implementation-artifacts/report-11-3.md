# Story 11.3 report

## Result

Built, reviewed and patched. Commit `70b7495516bdde94838bb576697f54c5b55a42b1` on `feat/11-3-factory-prs-merge`. Not merged, not pushed.

Spec: `spec-11-3-the-operations-director-merges-prs-that-improve-the-factory.md`.

## Criteria and tests

Paths without a folder are under `runtime/celestia/`.

| # | Criterion | Tests | VM case (`NOT RUN`) |
| --- | --- | --- | --- |
| 1 | Factory code, a skill, a Profile or `_bmad/custom/` merges after approve and start check | `shared/domain/rules/test_protected_path.py:1047`; `modules/delivery/usecases/test_merge_proposal_usecase.py:198`; `modules/observing/usecases/test_watch_github_usecase.py:2435` | `TC-11.3-01` |
| 2 | A User-only path gets `Manual` and `CF202` | `test_protected_path.py:1047`, `:1058`; `test_merge_proposal_usecase.py:381`; `test_watch_github_usecase.py:2435` | `TC-11.3-01`, `TC-9.30-01` |
| 3 | The Review Lead sends back a weaker rule | `shared/files/repositories/test_review_lead_skill_verdict.py:111` (text only) | `TC-11.3-02` |
| 4 | New install `true`; an installed product keeps its value | `shared/config/test_load_config.py:353`; `runtime/config/test_default_config.py`; `installer/test_install.mjs:573`, `:584` | `TC-11.3-01` |
| — | A `blueprint/` PR with Factory code: grade decides; a listed path waits | `test_protected_path.py:1047`; `test_merge_proposal_usecase.py:276`, `:381` | `TC-11.1-01` |

## Added to the plan

- `merge-proposal` refuses a `proposal/` PR that the Factory did not open (`CF101`). Before, only `blueprint/` had this check. AD-16 step 2 does not name it.
- The upgrade guide says that an upgrade stops (`CF615`) on changes that the Operations Director merged, and that `--force` removes them.
- `CF401` comes while the label `Manual` is on; `CF202` comes after the label is off. AD-16 order, no code change.

## Sessions

| Session | Model, effort | Result |
| --- | --- | --- |
| Implementation subagent (build, then patch) | session model | 13 tasks; 15 fixes |
| `review-blind-hunter-r1-s11-3` | opus, high | findings BH1–BH16 |
| `review-edge-cases-hunter-r1-s11-3` | opus, high | findings EC1–EC8 |
| `review-verification-gap-finder-r1-s11-3` | sonnet, medium | no gap |

## Review findings

No high finding. One row for each finding is in the spec, `## Review Triage Log`.

- Patched: BH2, BH3, BH4, BH5, BH7, BH8, BH9, BH10, BH12, BH15, EC1, EC3, EC4, EC5, EC7, EC8.
- Rejected: BH6a, BH11, BH13, BH14, BH16, EC2.
- Deferred (`deferred-work.md`): BH1, BH6b, EC6.

## Checks

| Check | Result |
| --- | --- |
| `ruff format --check` | 1245 files formatted |
| `ruff check` | passed |
| Python tests | 9287 passed, 0 failed |
| Installer tests | 124 passed, 0 failed |
| `check_api.py` | 52 methods, 0 problems |
| `check_records_negative.py` | 496 cases, 0 wrongly accepted |
| `check_data.py` | 13 examples, 0 problems |
| `check_gh.py` | 0 problems |

## Smells

No new smell in the diff.

## Not verified

- No VM case ran: `TC-11.3-01`, `TC-11.3-02`, `TC-9.30-01`, `TC-pq-03`, `TC-11.1-01`, `TC-7.6-02`. `TC-9.30-01`, `TC-pq-03` and `TC-11.1-01` had a PASS before this change; their status is `NOT RUN` now. The live part of `TC-7.6-02` stays `BLOCKED`.
- Criterion 3 has only a text test until `TC-11.3-02` runs with a real Review Lead.

## Open for the leader

- AD-16 keeps all of `.factory-runtime/config/` as not harmless on `staging`. A merged Profile or term set now makes open Story PRs `stale-base` with no action of the User. A fix needs `bmad-correct-course`.
- `README.md:91` says that Blueprint changes arrive as PRs that the User merges. Story 11.1 made this false. This Story did not change it.
- A User Priorities or Factory Wiki path that is set inside `.factory-runtime/` or `.claude/` is not on the User-only list. AD-9 gives an exact list. The default paths are outside these folders.
