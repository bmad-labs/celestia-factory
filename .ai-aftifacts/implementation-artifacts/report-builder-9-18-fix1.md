# Builder report — Story 9.18, round-1 fix

Branch `feat/epic-9-reliability`, base `5487a776`. Triage `triage-9-18-r1.md`; sources
`review-blind-hunter-r1-s9-18.md`, `review-edge-cases-r1-s9-18.md`,
`review-verification-gap-r1-s9-18.md`, `report-verify-9-18.md`.

## Rows

| Row | Fix | Tests |
| --- | --- | --- |
| R1-18-1 | `scratchpad.root()` reads `CLAUDE_CODE_TMPDIR` or `/tmp`, never `TMPDIR`; `is_own_scratchpad` resolves the path and the root | `shared/transports/hooks/test_scratchpad.py`: the env pair, the fallback, and the TMPDIR-decoy allow |
| R1-18-2 | `_ticket_tree_file` matches exact repo-relative paths: the plan file, a project spec, the quick spec, `stories.yaml`/`SPEC.md`, `epic-*-retro-*.md`, `<unit>/RETROSPECTIVE.md`; base names at other depths are refused | `test_should_refuse_a_product_file_named_like_a_ticket_tree_file` (5 paths); the five existing Ticket Tree tests |
| R1-18-3 | python/go ignore `report/**` (root only) and add `venv`, `node_modules`, `vendor`, `__pycache__`, `dist`, `build`; the AC folders stay | the set tests; `test_should_ignore_only_the_root_report_folder_when_a_preset_ships` |
| R1-18-4 | the slug turns every `[^A-Za-z0-9]` into `-` and cuts past 200 chars with a hash suffix, matched by prefix | underscore cwd, the past-200 folder, a differing long cwd |
| R1-18-5 | the candidate is resolved before the check, so a symlink inside the scratchpad that points out is refused | `test_should_refuse_a_write_when_a_scratchpad_symlink_points_outside` |
| R1-18-6 | the start warning takes the pronoun of the missing part: `spec` → it, `Holdout Scenarios` → them | the one-part spec, the two-part, and the holdouts-only test |
| R1-18-7 | the quick unit's `stories.yaml` and `SPEC.md` are Ticket Tree files, so a quick Plan PR no longer stales a Story PR | `…_quick_units_plan_file`, `…_quick_units_spec` |
| R1-18-8 | the five missing tests: project spec, `done` + gone, wrong uid, design `attribution`, `RETROSPECTIVE.md` | the four listed plus `test_should_write_blocked_when_the_spec_reads_done_and_the_dev_is_gone` |
| R1-18-9 | the Review Lead names the no-plan-entry/empty-`touches` case; an all-ignored tree reads `0` (`… 2>/dev/null \|\| echo 0`); `shared-domain.md:58` names `staging_move_offender` and the bool face, and `staging_move_harmless` says why it stays | `an empty touches is not a finding` in the parametrize; `test_should_read_zero_when_the_report_is_missing…` |

## Gates

1. `ruff format --check`: `1182 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7158 passed in 433.75s`.
4. `node --test "installer/**/test_*.mjs"`: `tests 37`, `pass 37`, `fail 0`.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| `root()` back to `tempfile.gettempdir()` | the two root tests | red: the `TMPDIR` decoy wins |
| `_ticket_tree_file` by base name | the nested lookalike test | red: `deploy/factory-plan.yaml` and three more allowed |
| `report/**` → `**/report/**` in the python preset | python jscpd glob test | red: the nested glob |
| slug replaces only `/` and `.` | underscore cwd test | red: `acme_shop` kept the underscore |

## Deviations and limits

- **Design edit:** `shared-domain.md:58` now names `staging_move_offender` and the bool face, and says the
  Story set includes the quick unit's `stories.yaml`/`SPEC.md`. That is a detail correction to C1 for the
  code this round ships (BH F11).
- **The hook's current `cwd` still supplies the slug.** Claude Code keys the folder to `originalCwd`;
  `CheckToolUseRequest` carries no such field, so a session that changed directory keeps a recorded risk
  (BH F8). A registry read at the guard is the later fix.
- **AC 6's subagent proof stays the UAT.** No test launches a `bmad-build-auto` subagent; scenario 5 is the
  observation, and it is NOT RUN here.
- **The all-ignored tree now reads `0` via `|| echo 0`.** `MEASURED_TAILS` carries the new tail; the last
  number on stdout is still the check's answer.
- **`deferred-work.md:314-316` stays open:** `npx jscpd` still writes an untracked `report/` folder.
- **UAT `TC-9.18-01` and its fixture are untouched and NOT RUN**; the leader runs it on `factory-lab`.
