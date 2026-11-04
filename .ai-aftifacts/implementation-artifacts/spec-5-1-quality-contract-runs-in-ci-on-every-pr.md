---
title: '5.1 Quality Contract runs in CI on every PR'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: 'b7a4b5545589ffe64e2ee4bed907750d6663e75f'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/06-data-modeling/quality.schema.json'
deferred:
  - summary: >-
      `CheckRun` carries `name`, `status` and `conclusion` only, so the PR Grade can read the
      `quality-weakened` carrier by name and conclusion but not the `weakened-test` against
      `loosened-quality` kind.
    evidence: >-
      `github_objects.py:50-55` and `04-egress-api/github.md:36` name no output field. Story 5.6 must
      reuse `quality_contract.weakenings()` on the diff or the design must widen the read. Blocker:
      Story 5.6 and the design package. Severity: medium.
  - summary: >-
      A product repo whose test entry point is not the stack default cannot name its own test command.
    evidence: >-
      `quality.toml` holds five checks (AD-18) and D28's stack settings are `app_start_command` and the
      check commands only (`configuration.md:29-32`), so `quality_app.py` sniffs `npm test`,
      `uv run pytest` or `go test ./...` by manifest. Blocker: the design package must add a
      `test_command` stack setting, or an AC that makes `tests` a check. Severity: medium.
  - summary: >-
      The check-run names (`factory-quality`, `factory-quality/<check>`, `factory-quality/contract`,
      `quality-weakened`) are this Story's interface with Story 5.6, and no design row names them.
    evidence: >-
      The sequence diagram shows `factory-quality` only (`07-sequences/02-validate-and-review.puml:68`).
      Blocker: `bmad-correct-course` on `04-egress-api/github.md` and `designs/README.md` (a D-number
      for the CI check-run contract). Severity: medium.
  - summary: >-
      `configuration.md:69-74` lists `checks.<name>.command` and `threshold` and omits `rule`, which the
      schema requires, and names no read contract for a command's output.
    evidence: >-
      `quality.schema.json` requires `rule`, and `quality_contract.py` reads the last number on a
      command's output as the measured value, from a command that must exit 0 unless its tool is
      exempt. Blocker: the design package. Severity: low.
  - summary: >-
      `01-project-structure/README.md:76-82` lists four apps; `quality_app.py` is a fifth.
    evidence: >-
      The app is the only I/O of the Quality Contract and the workflow runs it. Blocker: the design
      package. Severity: low.
  - summary: >-
      The workflow posts a check run per result, so a re-run on one SHA leaves two runs of one name;
      `CheckRun` carries no id or start time, so a reader cannot pick the newer one.
    evidence: >-
      The workflow sets a `concurrency` group per head SHA, which cancels an older run but cannot be
      proved here. Blocker: the same `CheckRun` widening as the first entry. Severity: medium.
  - summary: >-
      `npx jscpd` writes `report/` into the checkout, so the CI workspace gains an untracked folder per
      run.
    evidence: >-
      The preset appends `jq -r '.statistics.total.percentage' report/jscpd-report.json` because the
      tool prints nothing with `--reporters json`. Blocker: a `--output` path that is not a CI variable;
      no design row names one. Severity: low.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** nothing runs the Quality Contract. `load_config.py:47-62` reads `quality.toml` into `QualityCheck`
(`entities/config.py:118-125`) for the runner only; no CI exists, so `factory-quality.yml` is a name in a design
tree (`designs/01-project-structure/README.md:90`) and `workflows/` holds `.gitkeep` alone. The shipped preset
commands print nothing a reader can use, and nothing can tell a loosened threshold, a removed check or a removed
test from ordinary work. Story 5.6's PR Grade and Story 5.2's `CF304` therefore have no CI result to read
(NFR-5, AD-18).

**Approach:** ship one Protected workflow `workflows/factory-quality.yml` and two new files it drives: a pure rule
module `shared/domain/rules/quality_contract.py` and one app `apps/quality_app.py`. The app runs the tests and
every check, compares the contract and the test inventory with the merge base, and writes one GitHub check-run
POST body per result. The workflow posts them on the PR head SHA. A weakening posts `neutral`, never `failure`,
so a risky PR stays Silver and reviewable.

## Boundaries & Constraints

**Always:** the file is Protected (`.github/workflows/**`, `protected_path.py:34`) and reaches a product's `main`
only through the Setup PR the User merges (AD-23 Setup row). The workflow triggers on `pull_request` for `main`
and `staging` only. Check runs carry `github.event.pull_request.head.sha`, because a `pull_request` run's own SHA
is the merge commit. Check names are the interface: `factory-quality/tests`, `factory-quality/<check>`,
`factory-quality` (the gate), `quality-weakened` (the risk carrier). A weakening posts `conclusion: neutral` and
never fails CI (5.6 makes it Silver; 5.2's `CF304` needs green CI). The carrier is findable: it is one check
run named `quality-weakened` on the PR head SHA, so Story 5.6 reads the check-run list by name and treats
`neutral` with that name as the risk flag. This Story only posts it; the grade path that reads it is wired by
Story 5.6. Fail closed: no number, no base value, no test command, or `command = ""` fails that check with a
plain reason. `shared/domain/` stays standard library only; the app is the only I/O. Only the User loosens a
threshold (AD-18); nothing here edits the contract.

**Never:** no new `CF<NNN>`. No App token in CI: `GITHUB_TOKEN` with `checks: write` and `contents: read` only. No
change to `shared/config/` (the loader already validates `quality.toml`) and no change to `quality.schema.json`. No
`push` trigger, so a SHA with no PR runs nothing. No self-CI for this repository: `workflows/` is a shipping tree.
No dependency install in the base worktree. No check invented for `other`: its blank commands fail "not set".

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| PASS | Every check passes at head | Eight bodies; `factory-quality` success | N/A |
| NOT_SET | A check has `command = ""` | That check `failure`, "not set"; gate `failure` | N/A |
| LOOSENED | `min` threshold lower at head | `quality-weakened` neutral, line `loosened-quality: <name> <base> -> <head>`; gate unchanged | N/A |
| TIGHTENED | `min` threshold higher at head | No weakening line | N/A |
| REMOVED_CHECK | A check at base absent at head | `quality-weakened` neutral, `loosened-quality` | N/A |
| CHANGED | `command` or `rule` differs | `quality-weakened` neutral, `loosened-quality` | N/A |
| REMOVED_TEST | A test file at base absent at head | `quality-weakened` neutral, `weakened-test` | N/A |
| WEAKENED_TEST | Fewer test cases in one file | `quality-weakened` neutral, `weakened-test` | N/A |
| NO_NUMBER | A `min`/`max`/`no-new` command prints no number | That check `failure`, "no result" | N/A |
| NO_BASE | A `no-new` command prints no number at base | That check `failure`, "no base result" | N/A |
| NO_TESTS | No `package.json`, `pyproject.toml` or `go.mod` | `factory-quality/tests` `failure`, "no test command" | N/A |
| CLI_FAILS | A `zero` command exits non-zero | That check `failure`, the last output line as the reason | N/A |

</frozen-after-approval>

## Open Questions

None. Every remaining choice is recorded in Design Notes with its evidence.

## Code Map

- `workflows/.gitkeep` -- the only file today; `install.mjs:18` copies `workflows/` to `.github/workflows/` and
  `SKIPPED_NAMES` (`:28`) drops `.gitkeep`, so the new file is the first shipped one.
- `installer/presets/{node,python,go,other}/quality.toml` -- the four contracts; `test_default_config.py:68`
  (`QUALITY_CHECKS`) and `:206-228` already pin five checks, `rule` and `threshold`.
- `installer/presets/stacks.json` -- `app_start_command` per stack; the test command has no key (D28).
- `runtime/celestia/shared/domain/entities/config.py:118-125` -- `QualityCheck(name, command, rule, threshold)`,
  `command is None` = not set. Reuse; do not re-model the contract.
- `runtime/celestia/shared/domain/rules/readiness_grade.py` -- the shape to copy for a pure rule module
  (docstring naming the requirement, module constants, frozen dataclass, one function).
- `runtime/celestia/apps/cli_app.py:1-30` -- the app shape: PEP 723 block, `RUNTIME = parents[2]`,
  `sys.path.insert(0, str(RUNTIME))`, `argparse`.
- `runtime/celestia/apps/test_app_dependencies.py:74-81` -- discovers every app; a stdlib-only app declares
  `dependencies = []` and needs no edit there.
- `runtime/celestia/shared/domain/types/github_objects.py:50-55` -- `CheckRun` carries `name`, `status`,
  `conclusion` only: no `output.summary` (see Deferred).
- `runtime/celestia/modules/delivery/usecases/grade_readiness_usecase.py:26,83` -- `ci-workflow` answers yes when
  `.github/workflows/` holds one file, so this Story also turns Story 5.9's Silver check true in a product repo.
- `installer/test_install.mjs:93` -- asserts the `.github/workflows` folder; extend to the file.
- `tests/uat/harness/story-3-7/` -- the harness a local case can reuse for a scratch git tree.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/quality_contract.py` -- NEW: `CONTRACT_PATH`, the four check-run name
  constants, `CheckSpec`, `Weakening` (`kind`, `subject`, `detail`, `grade_flag`), `contract_of`, `weakenings`,
  `test_cases`, `test_weakenings`, `last_number`, `CheckVerdict`, `verdict`, `check_run_body` -- the whole contract
  in one pure place, so both the workflow and Story 5.6 read the same rules.
- [x] `runtime/celestia/shared/domain/rules/test_quality_contract.py` -- NEW: table fixtures for every I/O row,
  including a real `diff-cover` tail, a real `jscpd` report and a jscpd `jq` line -- proves the parser, not the tool.
- [x] `runtime/celestia/apps/quality_app.py` -- NEW: `--worktree`, `--base-worktree`, `--sha`, `--out`; reads both
  contracts, picks the test command by manifest, runs each command in the head worktree, writes one JSON body per
  check run, prints a summary, exits 1 when a gate failed -- the only I/O in the Story.
- [x] `runtime/celestia/apps/test_quality_app.py` -- NEW: `tmp_path` trees with `sh -c` commands (`true`, `echo 85`,
  `""`), a base worktree, and the eight bodies read back -- proves the app end to end without CI.
- [x] `workflows/factory-quality.yml` -- NEW: trigger, permissions, `fetch-depth: 0`, merge base, guarded toolchain
  steps, base worktree, run the app, post each body with `gh api`, fail the job when the app failed -- the transport.
- [x] `tests/workflows/test_factory_quality_workflow.py` -- NEW: parse the YAML and assert the trigger, the
  permissions, the merge-base step, the base worktree, the posting loop and the four check names -- static contract.
- [x] `installer/presets/{node,python,go}/quality.toml` -- EDIT: duplication reads the report file it writes; python
  and go coverage produce the report they read -- the fix AC 5 asks for.
- [x] `runtime/config/test_default_config.py` -- EDIT: assert the one-number shape for every non-`zero` command.
- [x] `installer/test_install.mjs` -- EDIT: assert `factory-quality.yml` lands in `.github/workflows/`.
- [x] `tests/uat/testcases/TC-5.1-*.md` and `tests/uat/test-plan.md` -- NEW: five cases, four runnable locally.

**Acceptance Criteria:**
- Given a contract listing five checks with `command` and `threshold`, when a PR SHA is pushed, then the workflow
  runs the tests and every check, compares them with the merge base, and posts one check run per result on the head
  SHA, with `factory-quality` as the gate.
- Given a loosened threshold, a removed check, a changed command or rule, or a weakened or removed test in the PR,
  then `quality-weakened` is posted `neutral` with one `loosened-quality` or `weakened-test` line per finding, and
  the gate is unchanged.
- Given the workflow is not yet on a product's `main`, then it reaches `main` through the Setup PR the User merges,
  because the file is Protected and the installer only writes the working tree.
- Given a check with `command = ""`, then that check run fails with "not set" and `factory-quality` fails, so no PR
  is Gold.
- Given the shipped `node`, `python` and `go` presets, then every non-`zero` command's last stdout number is the
  value the workflow compares.

## Implementation Notes

- The workflow runs the app with `uv run --no-project`, so the PEP 723 block of `quality_app.py` picks Python
  3.14; the app declares `dependencies = []`, and `test_app_dependencies.py` needs no edit.
- `_run` joins stdout and stderr, because `go vet` names its failure on stderr while every number producer
  prints its value on stdout, so the last number is still the measured value.
- `CheckSpec` is the `QualityCheck` entity itself, so the contract has one model (`config.py`), not two.

## Spec Change Log

- **Approval (2026-11-04): the carrier must be findable by the PR Grade.** Leader condition. The Boundaries line
  now names the read: Story 5.6 reads `quality-weakened` from the head SHA's check-run list by name and treats
  `neutral` with that name as the risk flag, while this Story only posts it. Design Note "Where the PR Grade
  finds the carrier" records the boundary, and the first Deferred entry now scopes what stays out of reach to
  the per-finding kind lines.

## Review Triage Log

**Round 1 (2026-11-04) — 3 blockers, 8 majors, all fixed.**

- B1 empty or malformed contract passed the gate. `contract_fault` now names the fault, and the app posts
  `factory-quality/contract` `failure` plus the failing gate.
- B2 `min`/`max`/`no-new` ignored the exit code, so `echo 95; exit 1` passed `min 80`. A measured check now fails
  on a non-zero exit; `NON_ZERO_TOOLS = ("diff-cover",)` is the stated exemption, tested both ways.
- B3 the `no-new` base run now happens in the base worktree, with a head 5 against base 3 case that fails the gate.
- M4 a missing or unreadable contract returns through the fault path, so a body lands on the SHA.
- M5 `--sha` is compared with `git rev-parse HEAD` of `--worktree`, and a mismatch is the same fault.
- M6 a deleted threshold is `loosened-quality`, and every changed kind reports its own line.
- M7 `test_signals` adds a new skip marker, a deleted `pytest.param(` case, a removed `t.Run(` and an emptied
  `parametrize` list.
- M8 `--timeout` (default 1800 s) fails a check "timed out".
- M9 the workflow keeps `id: contract` and `continue-on-error`, the posting loop starts with `set -euo pipefail`,
  the merge base reads `origin/$base`, no step hides a failure with `|| true`, and `npm ci` is guarded by a
  shipped `package.json`; each has a static test.
- M10 the installer test compares the shipped bytes and the preset test asserts each measured command's exact
  tool, flag and output file.
- M11 the comparison table gained `loosened-max` (5 → 50).

## Design Notes

**Read contract (one rule, no per-tool code).** `rule = "zero"` passes when the command exits 0. `min`, `max` and
`no-new` take the last number on stdout as the measured value, and they fail on a non-zero exit, because a command
that failed did not measure anything whatever it printed. The one exemption is `NON_ZERO_TOOLS`: `diff-cover`
exits 1 below its own `--fail-under` and still prints the true percentage, so its number is read anyway. Every
other tool must exit 0. A missing number fails "no result", or "exit N" when the command also failed. `no-new`
runs the same command in the base worktree and fails "no base result" when that prints no number. This is why the
presets must end in a number producer. A command that outlives `--timeout` (default
`DEFAULT_CHECK_TIMEOUT_SECONDS = 1800`) fails "timed out": a hung tool must not hold the job open.

**Fail closed on the contract itself.** `contract_fault` names why a parsed `quality.toml` is not a contract: no
`checks` table, a `checks` value that is not a table, or a check whose value is not a table. The app posts one
`factory-quality/contract` `failure` naming that fault plus the failing gate, and exits 1. A gate over no check
would pass, so the absence of a check is the failure. The same path covers a contract that is missing or is not
TOML, and a `--sha` that is not `git rev-parse HEAD` of `--worktree`: the bodies would land on a commit the run
never read.

**Where the PR Grade finds the carrier.** Story 5.6 reads `commits/<head>/check-runs` (`github.md:36`) and
matches on `name`: a run named `quality-weakened` with `conclusion: neutral` is the risk flag, so no new
record and no new field carries it. The boundary: this Story posts that run and nothing reads it; Story 5.6
wires `risk_flags` to that name. Only the per-finding kind lines stay out of reach, because `CheckRun` carries
no output (see `deferred:`).

**Weakening kinds.** A check removed, a `command` changed, a `rule` changed, a threshold moved the loosening
way (`min` down, `max` up), or a threshold that disappeared is `loosened-quality`, one line per changed kind, so
a check whose command and threshold both moved reports both. A test file removed, or fewer `test_*` cases in a
file, is `weakened-test`. A tightened threshold raises nothing: it has a direction, a command change does not.
Test cases are counted by text (`def test_`, `it(`/`test(` at line start, `func Test`), so a test that keeps its
name and loses its assertions is not caught; the Review Lead owns that (AD-21). The cheap signals a diff can show
are counted too: a new skip marker (`pytestmark =`, `@pytest.mark.skip`, `@unittest.skip`, `.skip(`, `t.Skip(`),
one fewer `pytest.param(` case, one fewer `t.Run(` subtest, or a `parametrize` list a PR emptied. Each regressed
signal is its own `weakened-test` line.

**Why `neutral`.** Story 5.6 grades Silver when `risk_flags` finds a `quality-weakened` result and Bronze when a
check fails; Story 5.2 refuses a review with `CF304` unless CI is green. A failing carrier would make every
weakened PR Bronze and unreviewable, so the carrier is `neutral` and only `factory-quality` gates.

**Why the app composes the bodies.** A `pull_request` run's check runs land on the merge commit, and Story 5.6 reads
`commits/<head>/check-runs` (`github.md:36`). Only a POST with `head_sha` fixes the SHA, so the app writes the
bodies and CI only transports them; the token and the repo name stay in CI configuration.

**Test command.** Sniffed by manifest: `package.json` → `npm test`, `pyproject.toml` → `uv run pytest`, `go.mod` →
`go test ./...`; none → "no test command". A copy in `quality.toml` would be a sixth check the design does not name
(AD-18 lists five), and D28 has no `test_command` key (see `deferred:`).

**Preset fixes.** `npx jscpd … --reporters json` writes `report/jscpd-report.json` and prints nothing, so all three
presets append `jq -r '.statistics.total.percentage' report/jscpd-report.json`. `diff-cover` needs `coverage.xml`,
which nothing produces in a fresh checkout: python prepends `uv run pytest --cov --cov-report=xml`, go prepends
`go test ./... -coverprofile=coverage.out` plus the `gocov`/`gocov-xml` conversion. Node's coverage command stays
`npm run coverage:changed`: it is the product's own script, and the preset comment now states the one-number rule.

## Verification

**Commands (2026-11-04, `feat/5-1-quality-contract`, build and fix round 1):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `925 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4054 passed`, 87 more than the 3967 baseline, no failure (29 more than the 4025 of the build).
- `node --test "installer/**/test_*.mjs"` -- `tests 36, pass 36, fail 0` (one assertion changed, no new test).

**What runs, and what is only static:**
- Runs: `test_quality_contract.py` (every I/O matrix row: 15 verdict rows, 11 contract-comparison rows,
  8 test-inventory rows, 5 signal rows, 4 contract-fault rows, the `diff-cover` tail, the `jscpd` report and
  its `jq` line), `test_quality_app.py` (the app against committed `tmp_path` trees with real `sh -c`
  commands, a real `npm test`, a real `git rev-parse HEAD`, a head 5 against base 3 run and a timed-out
  command), `test_default_config.py` (the preset files), `test_install.mjs` (a real install into an empty
  directory).
- Static only: `tests/workflows/test_factory_quality_workflow.py` reads the YAML and asserts the trigger,
  the permissions, the concurrency group, the merge base on `origin/$base`, the base worktree without
  `|| true`, the guarded `npm ci`, the contract step's `id` and `continue-on-error`, the posting loop's
  `set -euo pipefail`, the app call and the four check names. No runner exists here, so a green run on
  GitHub is proved by TC-5.1-05 or not at all.
- Static only: that `diff-cover`, `jscpd`, `golangci-lint` and `go-arch-lint` print what the fixtures assume.
  The fixtures are captured samples; the tools are not installed here.

### UAT

Run `tests/uat/run/2026-11-04-15/` on the VM `factory-lab`, headless: 4 PASS, 0 FAIL, 1 BLOCKED; 21 of 21
checks passed. No product defect, no case defect. Each case built its own scratch git tree and ran the real
`quality_app.py` over a base and a head worktree; no runner, Factory home, real GitHub or User keychain was
touched.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.1-01 | PASS | `tests/uat/run/2026-11-04-15/` | `exit=0`; eight bodies written, all naming one head SHA `0f72c5e8ae91d90df26a73a3301fd88780ce39f3`, gate `success` "every check passed" (6/6) |
| TC-5.1-02 | PASS | `tests/uat/run/2026-11-04-15/` | `exit=0`; `quality-weakened` is `neutral` with the single line `loosened-quality: coverage-changed-lines 80 -> 60`, and `factory-quality` stays `success` (5/5) |
| TC-5.1-03 | PASS | `tests/uat/run/2026-11-04-15/` | `exit=1`; `factory-quality/types` is `failure` "not set" and the gate is `failure` "failed: factory-quality/types" (5/5) |
| TC-5.1-04 | PASS | `tests/uat/run/2026-11-04-15/` | `exit=0`; `quality-weakened` is `neutral` with the single line `weakened-test: tests/test_b.py removed`, and the gate stays `success` (5/5) |
| TC-5.1-05 | BLOCKED | `tests/uat/run/2026-11-04-15/` | GitHub Actions cannot be enabled on the guest's scratch repo, so no real PR run exists; the workflow has static proof only (`tests/workflows/test_factory_quality_workflow.py`) |

To close TC-5.1-05 the User must enable GitHub Actions on a product repo whose `main` holds this workflow
and push one PR that touches the contract, then read the eight check runs on the PR head SHA.

**AC coverage:** AC 1 by TC-5.1-01 for the bodies and the gate, and by TC-5.1-05 (BLOCKED) for the transport;
AC 2 by TC-5.1-02 for a loosened threshold and TC-5.1-04 for a removed test; AC 3 is a Protected-path and
installer fact, proved by `protected_path.py` and by the installer test that writes only the working tree;
AC 4 by TC-5.1-03; AC 5 by `test_should_end_every_measured_command_in_its_number_producer_when_a_preset_ships`.

**Gaps that stay:** the CI transport is unproven, because TC-5.1-05 is BLOCKED and only the static YAML test
covers the trigger, the permissions, the merge base and the posting loop. The `node` preset is unexecuted:
`npm run coverage:changed` needs a Node product's own coverage script, so AC 5's one-number rule is proved for
the shipped files by `test_default_config.py` and by fixture samples, not by a run of that tool.

## Deferred

The seven items are in this spec's `deferred:` frontmatter and mirrored in
`.ai-aftifacts/implementation-artifacts/deferred-work.md`.

## UAT cases

- `tests/uat/testcases/TC-5.1-01-a-passing-contract-posts-the-gate.md` -- Given a scratch git tree with a five-check contract whose commands pass, when the app runs over a base and a head commit, then eight bodies are written, each names the head SHA, and `factory-quality` is `success`.
- `tests/uat/testcases/TC-5.1-02-a-loosened-threshold-is-a-risk-flag.md` -- Given a head contract with a `min` threshold lowered from 80 to 60, when the app runs, then `quality-weakened` is `neutral` with one `loosened-quality` line, and `factory-quality` is still `success`.
- `tests/uat/testcases/TC-5.1-03-a-not-set-check-fails-the-gate.md` -- Given `command = ""` for `types`, when the app runs, then `factory-quality/types` is `failure` with "not set" and `factory-quality` is `failure`.
- `tests/uat/testcases/TC-5.1-04-a-removed-test-is-a-risk-flag.md` -- Given a test file at base that the head commit deletes, when the app runs, then `quality-weakened` is `neutral` with one `weakened-test` line naming the path.
- `tests/uat/testcases/TC-5.1-05-the-workflow-posts-on-the-pr-head.md` -- BLOCKED: GitHub Actions cannot be enabled on the scratch repo inside the guest, so the posted check-run list on a real PR head has static proof only.
