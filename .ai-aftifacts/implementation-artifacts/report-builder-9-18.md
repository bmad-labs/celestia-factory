# Builder report — Story 9.18

Branch `feat/epic-9-reliability`, base `7edbe47f`. Plan `plan-9-18.md`; spec
`spec-9-18-gates-and-reviews-stay-stable.md`; approved detail corrections
`sprint-change-proposal-2026-12-07-9-18-stable-gates-docs.md` C1–C3. Implement phase only; review phase
not run.

## Tasks

| Task | Change | Test |
| --- | --- | --- |
| T1 | Python and Go presets pass the seven ignore globs to `npx jscpd`; the `jq` tail is unchanged; Node keeps `npx jscpd src` | first red `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd`; Go and Node tests; `MEASURED_TAILS` stays green |
| T2 | `PLAN_FILE` extracted from `TICKET_TREE`; `staging_move_offender(...) -> str \| None`, `staging_move_harmless` delegates; `ticket_tree=True` accepts the plan file, either flow's Story spec and retro files, whatever their lines; only the Story path passes it; `CF402` names the first offending path there | five `test_staging_move.py` tests; merge, naming and Plan-PR refusal tests in `test_execute_request_usecase.py` |
| T3 | Review Lead reads the Story's plan entry with `git show origin/staging:…/factory-plan.yaml`; the reviewer gets the packet, Story, plan entry, `blueprint_refs` sections and diff; a path outside `touches` is a finding; a `dependencies` package is planned; R19 stays in the text | two new tests; the parametrize literal updated |
| T4 | `build_outcome(..., dev_live)` is required; `done` + live returns None; `_read` passes its `live` (hook `True`, loop `live_story_dev`) | two rule tests; the `done` → flip commit use-case test |
| T5 | `is_own_scratchpad(path, cwd, session_id, root)`; `shared/transports/hooks/scratchpad.py::root()`; the guard allows the session's own folder before the worktree refusal; module and `hook_app` pass the root | two rule tests; allowed-write and `CF210` lookalike use-case tests |
| T6 | `"attribution": {"commit": "", "pr": "", "sessionUrl": false}` in seven Role templates, `dev.settings.json` and `project.settings.json` | `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders` (7 cases); `check_settings.py` passes |
| T7 | Start warning pronoun follows the count; `read_back` drops `**Gaps**` and takes the PO body as its second part | one-part and two-part start tests, renamed; no-gaps-body test; four `test_read_back.py` assertions and `test_open_pr_usecase.py:401-403` updated |
| T8 | Gates, design corrections, report, spec Verification | this file |

## Gates

1. `ruff format --check`: `1181 files already formatted`.
2. `ruff check`: `All checks passed!`.
3. `pytest`: `7099 passed in 424.35s`.
4. `node --test "installer/**/test_*.mjs"`: `tests 37`, `pass 37`, `fail 0`.

Design, from `designs/`: C1 row, C2 line and C3 clause applied verbatim; `plantuml -tsvg -failfast2`
rendered `03-grade-and-merge.svg` with `activate 17 deactivate 17`; `check_states.py` reports the same
edge sets (`25/25`, `4/4`, `5/5`); `check_settings.py` reports `files 2, problems 0`.

## AC 1 falsifier

The plan's 6.77 % tree is the failing PR head on the 2026-12-06 journey, which is not in this repo (the
`tests/uat/run/2026-12-06-03/` folder holds evidence only). The mechanism was measured locally instead:
a tree whose only duplicate sits in `_bmad/` reads **45.83** without the flags and **0** with the preset's
seven globs. The same `--ignore` list is what the DM's `.jscpd.json` used.

## Mutants (exported copy, each red, copy removed)

| Mutant | Test | Observed |
| --- | --- | --- |
| Drop `--ignore` from the python preset | `test_should_ignore_tool_folders_when_the_python_preset_runs_jscpd` | red: no glob list |
| `_ticket_tree_file` matches only project `spec-*.md` | plan file, quick-flow spec, retro tests | red: 3 failed, 1 passed |
| Delete `done` + `dev_live` | `test_should_write_no_result_when_the_spec_reads_done_and_the_dev_is_live`, `test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit` | red: `blocked` written at the first commit |
| Scratchpad prefix accepts any session under the cwd slug | `test_should_refuse_a_write_when_the_scratchpad_belongs_to_another_session` | red: another session allowed |
| Remove `attribution` from `dev.json` | `test_should_hide_the_commit_trailer_when_any_role_settings_file_renders[dev]` | red: `KeyError` |

## Deviations and limits

- **T5's probe on `factory-lab` was not re-run.** This build ran no VM. The root and slug come from R4's
  recorded alert path, `/private/tmp/claude-501/-Users-admin--…/scratchpad/report-2026-12-06.md`, which
  matches `Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"` when `TMPDIR` is unset. On
  this host `TMPDIR` is set, so `root()` answers the per-user temporary folder there; the guest's
  launchd/tmux environment leaves it unset.
- **UAT `TC-9.18-01` is NOT RUN by this builder.** The leader owns the run on `factory-lab`; the case and
  its fixtures were not touched. Scenario 5 (a subagent commit loses the trailer) is the only proof of
  AC 6 and remains open.
- **AC 1 reaches new installs only.** `installer/install.mjs` keeps a product's own `quality.toml` (D28);
  an existing product gets the fix through a Proposal. The UAT precondition removes the file first.
- **Existing products keep their settings files.** A court that is already running keeps the
  `--settings` file it launched with until the next launch.
- **`build_outcome` now takes seven parameters** (Long Parameter List). Accepted in the plan: one
  workflow, one caller, and a required argument keeps a forgotten fact from restoring R23.
- **A later Plan PR that changes `epics.md` or `sprint-status.yaml` still stales a graded Story PR.**
  RD-12 chose three harmless kinds and no more; this is a possible RD-12 follow-up, not a defect.
- **`deferred-work.md` is not edited.** The `npx jscpd` output-path entry (`:314-316`) stays open: the
  new `**/report/**` glob stops a rerun scanning the report, but the untracked folder still appears.
  No deferred entry names R15, R17, R19, R23, R4, R9, R2 or R5.
- **The design drift the plan feared is closed by the approved proposal.** No other design file changed;
  no intent, PRD, spine, `epics.md`, record schema or error code changed.
