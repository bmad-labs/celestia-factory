# Build report — Story 9.5: No work waits on an Agent that cannot take it

Branch `feat/9-5-no-work-waits`, from `main` at `c1b09141`. Plan: `plan-9-5.md`. Story record:
`spec-9-5-no-work-waits-on-an-agent-that-cannot-take-it.md`.

## Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/rules/health_digest.py` | `blocked_sessions`, `unanswered_help_requests`, `hung_sessions`, `problems_in`; G1's `stuck-lab` / `blocked-session` / `hung-session` / `health-problem` mapping; no signal |
| `runtime/celestia/modules/clocks/usecases/run_health_digest_usecase.py` | Agent rows every loop; an early `health.digest` only when a row is new; transcript mtime, oldest child and `busy_no_progress_min` read here |
| `runtime/celestia/apps/runner_app.py` | Passes `config_repository` and `ClaudeTranscriptRepository` |
| `runtime/celestia/shared/domain/rules/contacts_seed.py` | `lab_lists`: each Lab member ↔ the other and the DM |
| `runtime/celestia/modules/delivery/usecases/execute_request_usecase.py` | `lab-create` tops up `contacts.json`, adds only missing entries, keeps an existing list whole |
| `runtime/celestia/modules/sessions/commands/handlers/wake_agent_handler.py` | Comment only: a busy Agent is reported by the digest, no rung added |
| `skills/factory-po/SKILL.md`, `skills/factory-delivery-manager/SKILL.md`, `skills/factory-review-lead/SKILL.md` | Ask for an in-Epic Plan PR review, merge on the verdict, answer with one `celestia review verdict`; no timed recheck |
| `runtime/celestia/utils/error_codes.py` | CF610 message brought to the design's clause 22 text, a pre-existing `main` break |
| Tests | `test_health_digest.py`, `test_run_health_digest_usecase.py`, `test_contacts_seed.py`, `test_execute_request_usecase.py`, new `test_plan_review_request.py` |
| UAT | `TC-9.5-01` and its `test-plan.md` row, `NOT RUN` |

## Gates

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1138 files already formatted |
| 2 | `ruff check` | All checks passed |
| 3 | `pytest` | 6225 passed, 0 failed |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

## Notes

- **Red first.** The new pure tests failed at collection on the missing `BLOCKED_SESSION` import; the
  behaviour tests then failed before the rule and cadence changes.
- **G4 deferred.** The failed wake rung from `2026-12-05-01` stays a wake-ladder follow-up; the busy row
  keeps the AC's `busy` status.
- **Pre-existing break.** `c1b09141` changed the CF610 design row only. The runtime message was corrected
  in the same line set `feat/9-4` holds, so the pytest gate could pass.
- **Not run.** No guest VM and no `tests/uat/run/` folder; the UAT case is drivable but unscheduled.
