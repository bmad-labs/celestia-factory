---
title: 'Story 3.8: Clear the deferred items Epic 3 can prove'
type: 'feature'
created: '2026-11-02'
status: 'in-review'
baseline_commit: 'c516f8a'
route: 'dispatch'
review_loop_iteration: 0
context:
  - '.ai-aftifacts/planning-artifacts/epics.md'
  - '.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-02.md'
  - 'designs/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** Six small gaps that Epic 3 can prove sit in the deferred register. Each has a measured
cause and a contracted fix: the Protected Files hook ignores the worktree's branch, a socket-addressed
`SendMessage` records nothing, a corrupt shipped plan schema answers `CF999`, seven unserved `agent.*`
methods answer `CF999`, and the pause reason and records bound need their code proven.

**Approach:** Fix each at its own layer, smallest change: a branch-keyed pure rule for AD-9/AD-23, a
pid lookup for a socket address, `CF610` around the shipped schema, one new `CF611` for an unserved
command, and tests that prove the pause reason and the records bound already work at `c516f8a`.

## Boundaries & Constraints

**Always:** `shared/domain/rules/` imports the standard library only; the pure rule takes the branch
as an argument. An unknown or missing branch keeps today's answer (fail closed). Recording rules for
`channel.message` stay as they are. `designs/README.md` wins over any design subfolder; AD-9/AD-23 win
over the hook's old Role-only reading.

**Never:** No VM run (C7, C8 are the verifier's live checks). No edit of `_bmad/`, `.claude/skills/`,
`.agents/skills/`, `skills-lock.json`, `_input/`, `holdouts/`. No commit, no push. No weakening of the
`dm-recipient` health problem for a name or pid that maps to no Agent.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Setup worktree writes config | role `dev`, branch `setup/x`, path `.factory-runtime/config/factory.toml` | allowed | N/A |
| Story worktree writes config | role `dev`, branch `story/1-1`, same path | refused | `CF202` |
| No branch | role `dev`, branch `""` | today's answer (refused for Protected) | `CF202` |
| Socket-addressed message | `to` = `uds:/tmp/cc-socks/48211.sock`, pid 48211 in registry | `channel.message` in `dm-<a>-<b>` | N/A |
| Unknown pid | pid 999 absent from registry | no record, one `dm-recipient` problem | N/A |
| Corrupt shipped schema | `factory-plan.schema.json` missing or not JSON | names the file | `CF610` |
| Unserved command | `agent.request` with valid params | names the command | `CF611` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/shared/domain/rules/protected_path.py` -- `WRITABLE` is keyed by `Role`; `may_write` reads the Role alone (`:79`).
- `runtime/celestia/modules/guarding/usecases/check_tool_use_usecase.py` -- calls `may_write` (`:55`); the branch must reach it.
- `runtime/celestia/shared/transports/hooks/` -- where a local `.git` read belongs; `hook_app.py` is the composition root.
- `runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py` -- `names.get(request.to)`; the sole DM recorder.
- `runtime/celestia/shared/domain/rules/display_names.py` -- display name to fixed id; add the socket address rule beside it.
- `runtime/celestia/shared/domain/repositories/registry_repository.py` -- `sessions()` gives `agent_id` and `pid`.
- `runtime/celestia/shared/files/repositories/yaml_plan_repository.py` -- `_plan_schema` (`:81`) calls `bundled_schema` uncaught.
- `runtime/celestia/shared/transports/rpc/rpc_server.py` -- `_dispatch` returns None for no handler; `_answer` turns that into `-32601` (`:147`).
- `runtime/celestia/utils/error_codes.py` -- add `CF611`; `PLAN_INVALID` is `CF610` (`:195`).
- `designs/01-project-structure/error-codes.md` -- the code table; `designs/03-ingress-api/_api.json` `errors` lists feed `render_api.py`.
- `runtime/celestia/shared/domain/rules/status_summary.py` -- `_reason_is_new` already shows a non-default pause reason.
- `runtime/celestia/shared/domain/rules/record_read.py` -- `fit_text` already cuts at `OUTPUT_TOKEN_CAP`; `ShowRecordUseCase._message` names the cut.

## Tasks & Acceptance

**Execution:**
- [x] `protected_path.py` -- select the AD-23 row by branch for `Role.DEV` -- closes C1 at the rule.
- [x] `shared/transports/hooks/worktree_branch.py` + `hook_app.py` -- read the worktree branch and inject it -- keeps domain pure, fails closed.
- [x] `display_names.py` -- add `pid_of_socket` and cover it with fixtures -- C2's one pure step.
- [x] `record_sent_message_usecase.py` + `runner_app.py` -- map the pid to its registry session -- C2's record.
- [x] `yaml_plan_repository.py` -- wrap the bundled schema build in `CF610` naming the file -- C4.
- [x] `error_codes.py`, `error-codes.md`, `_api.json` (7 unserved methods), re-render -- C5.
- [x] `deferred-work.md`, `sprint-status.yaml` -- remove the six closed rows; `RETRO-2-07` `done` -- register truth.
- [x] `tests/uat/testcases/TC-3.8-*.md` + `test-plan.md` rows -- UAT cases; the VM run is the verifier's.

**Acceptance Criteria:**
- Given a `setup/<slug>` worktree, when the hook checks a write to `.factory-runtime/config/**` or
  `.github/workflows/**`, then it allows it; the same write from `story/*` is refused with `CF202`.
- Given `SendMessage` to `uds:…/<pid>.sock`, then the runner maps the pid to its session and records
  the message in that Agent's channel; an unknown pid opens one `dm-recipient` problem.
- Given `control.json` holds a `pause_reason`, then `celestia status` shows it.
- Given a missing or corrupt shipped `factory-plan.schema.json`, then the answer is `CF610` and names
  the file.
- Given an unserved `agent.*` method, then the answer is `CF611` naming the command, never `CF999`.
- Given a Wiki page or snapshot over the records bound, then `records show --path` cuts at the bound
  and names the cut in `message`.

## Implementation Notes

- C1: `may_write` takes `branch` as its last optional argument, so every old call keeps the Role row.
  `_row` adds `SETUP_WRITABLE` only for `Role.DEV`; the guard files and the two config paths are refused
  before the row is read, so `setup/*` cannot reach `.claude/settings*.json`. The branch is read from
  `.git/HEAD`, following a linked worktree's `gitdir:` pointer; a detached HEAD, a missing `.git` or a
  broken pointer answers `""`, which is the old answer.
- C2: `pid_of_socket` accepts `uds:<path>/<pid>.sock` and `uds:<pid>.sock`; the use case asks the
  registry only after the display-name map misses. A pid that matches no session opens the same
  `dm-recipient` problem, with the address in its message.
- C5: `CF611` is `failed` because the gap is the runner's, not the caller's; `-32601` stays for a
  method the contract does not name, so the design's "JSON-RPC `error` only for protocol faults" holds.
  `CF611` was added to the seven unserved methods in `_api.json`, and `render_api.py` plus
  `render_agent_commands.py` regenerated their docs, schemas and the runner catalog.
- C4: the message names the bundled path and tells the operator to reinstall; the status stays
  `refused` through `CF610`.

## Design Notes

C3 and C6 are already implemented at `c516f8a`: `f7f39ca` added `_reason_is_new` and `fit_text`, and
their tests exist (`test_get_status_usecase.py:118`, `test_show_record_usecase.py:81`). This Story
removes their stale register rows and proves them; writing the code again would duplicate it. The
Story 3.8 AC says `records show --path` "refuses" over the bound; `agent.records.show.md` says it
answers the start of the file, cut at the cap, with the cut named in `message`. The design wins, so
`refuses` is read as "does not return more than the bound".

C1 keeps the row table small: only the Dev Agent has a Setup row, so only `Role.DEV` gains the two
extra globs. `story/*` and any other branch read the old table, which is the fail-closed default.

## AC mapping

| AC | Test |
| --- | --- |
| C1 setup row, story row, no branch | `shared/domain/rules/test_protected_path.py::test_should_select_the_ad23_row_by_branch_when_the_hook_checks_a_write`; `guarding/usecases/test_check_tool_use_usecase.py::test_should_read_the_ad23_row_of_the_branch_when_a_setup_path_is_written`; `shared/transports/hooks/test_worktree_branch.py` |
| C2 socket address, unknown pid | `observing/usecases/test_record_sent_message_usecase.py::test_should_record_the_message_in_the_session_channel_when_the_address_names_its_pid`, `::test_should_open_the_problem_and_record_nothing_when_the_socket_pid_is_unknown`, and its `pid_of_socket` table |
| C3 pause reason shown | `control/usecases/test_get_status_usecase.py::test_should_name_the_reason_when_the_pause_came_from_a_rate_limit` (existing) |
| C4 `CF610` names the file | `shared/files/repositories/test_yaml_plan_repository.py::test_should_name_the_shipped_schema_and_answer_cf610_when_the_schema_is_missing`, `::..._when_the_schema_is_not_json` |
| C5 `CF611` names the command | `shared/transports/rpc/test_rpc_server.py::test_should_answer_cf611_and_name_the_command_when_no_handler_serves_a_contract_command` |
| C6 bound named in `message` | `reading/usecases/test_show_record_usecase.py::test_should_cut_the_snapshot_at_the_token_cap_when_the_file_is_large` (existing) |

## Verification

**Commands:**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- expected: all files formatted
- `uv run --no-project --with ruff==0.17.3 ruff check` -- expected: all checks passed
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest -q` -- expected: all pass (baseline 2570)
- `node --test "installer/**/test_*.mjs"` -- expected: 36 pass
- `uv run --no-project runtime/celestia/apps/cli_app.py install-check` -- expected: ok
- `python3 tools/render_agent_commands.py --check` -- expected: no diff

**Manual checks:**
- UAT cases `TC-3.8-01` to `TC-3.8-05` on `factory-lab`; the VM run and its result belong to the
  verifier. This build starts no VM. C4 has no user-visible surface: the plan reader is not wired to a
  command yet, so `test_yaml_plan_repository.py` proves it.

**Build gate results (2026-11-02, branch `feat/3-8-clear-deferred-items`, baseline `c516f8a`):**
- `ruff format --check`: 862 files already formatted
- `ruff check`: All checks passed
- `pytest -q`: 2604 passed (baseline 2570; +34 tests)
- `node --test "installer/**/test_*.mjs"`: 36 pass
- `cli_app.py install-check`: All 5 tools pass
- `render_agent_commands.py --check`: exit 0
- `designs/tools/check_api.py`: 44 methods, 268 negative cases, 0 problems

**Results (2026-11-02):**
- TC-3.8-01 to TC-3.8-05: PASS on `factory-lab`, `tests/uat/run/2026-11-02-08/`. All five ran as
  written, with no correction. Observed: setup write allowed and story write `CF202`; socket-addressed
  message recorded and an unknown pid keeps one `dm-recipient` problem; `status` names the plan-rate-limit
  reason; an unserved command answers `CF611` with `agent.request` named, never `CF999`; `records show`
  cuts at 25,000 tokens and names the cut.
- The first VM pass `tests/uat/run/2026-11-02-07/` found six case-text defects and one message wording
  defect; all were fixed before the second pass.
- Independent review (`bmad-code-review`) returned one major (these records) and seven minors; all
  closed. Two mutation passes proved the branch-keyed hook fails closed for `story/*` and grants the
  Setup row only for `setup/*`.
- `tart-box status` after the run: `tart-box: factory-lab is off`; the guest deploy was restored.
- C7 and C8 closed with evidence: `claude agents --json` is scoped to one `CLAUDE_CONFIG_DIR`; the 192 s
  `celestia stop` is `FINAL_SAVE_TIMEOUT` 180 + `SHUTDOWN_GRACE` 10 + a tick, recorded as accepted with
  its silent-wait residual risk.
