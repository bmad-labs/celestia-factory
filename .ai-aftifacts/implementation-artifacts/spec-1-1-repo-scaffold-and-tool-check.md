---
title: 'Story 1.1: Repo scaffold and tool check'
type: 'feature'
created: '2026-10-30'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '51bf5a6535ab6942f122fa335b244dd4ba03faf9'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/README.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The repo holds planning only. Later Stories need one agreed code tree, the response shape, the `CF<NNN>` codes, the fixed timings, and a test command. The User has no way to see if the Mac has the tools the Factory needs.

**Approach:** Create the source tree of `designs/01-project-structure/README.md` with empty packages, fill `utils/` and `shared/domain/constants/`, add a test that guards the domain import rule, and add `celestia install-check` to `apps/cli_app.py`. Set the real test and lint commands in `AGENTS.md`.

## Boundaries & Constraints

**Always:** Python 3.14, stdlib only in `shared/domain/`. Apps run as `uv run --no-project runtime/celestia/apps/<app>.py` with a PEP 723 header. Tests sit beside code as `test_<name>.py`, named `test_should_<outcome>_when_<condition>`, with `# Arrange` / `# Act` / `# Assert`, target named `target`. Response shape and codes exactly as `error-codes.md`. Stack minimums: `uv` ≥ 0.11, `tmux` ≥ 3.6b, `gh` ≥ 2.103; `git` and `claude` only need to be present (no minimum in the spine Stack; the pinned `claude` is checked by Stories 1.7 and 1.18).

**Decisions (User, 2026-10-30):** a failed tool check returns a new code `CF607 TOOL_CHECK_FAILED`, status `refused`, exit 3; it is added to `error-codes.md` only through a `bmad-correct-course` proposal the User approves. The spec stays above 1600 tokens by User choice.

**Never:** install a tool; build the installer, runner, socket, other CLI commands or any module logic (later Stories); add a DI framework; put subprocess or file I/O in `shared/domain/`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| All present | 5 tools at or above minimum | One line per tool: name, found version, minimum; exit 0 | N/A |
| Missing tool | `tmux` not on `PATH` | Names `tmux`, prints `brew install tmux`, installs nothing | `CF607`, exit 3 |
| Too old | `uv 0.10.9` | Names `uv`, found and minimum, prints `brew install uv` | `CF607`, exit 3 |
| Letter version | `tmux 3.6a` vs min `3.6b` | Fails; `3.6b`, `3.8` pass | N/A |
| `--json` | any | Prints the response object only | Same exit code |

</frozen-after-approval>

## Code Map

- `designs/01-project-structure/README.md` -- source tree to copy 1:1; Processes table lists 4 apps (its "Five apps" delta row is stale)
- `designs/01-project-structure/error-codes.md` -- every code, name, status, message; status → exit code mapping
- `designs/01-project-structure/configuration.md:71-93` -- "Fixed timings and limits" table for `constants/`
- `designs/03-ingress-api/user-control.md:15` -- `celestia install-check`: no socket call, checks the 5 tools
- `.gitignore` -- already ignores `__pycache__/`; add `.pytest_cache/`, `.ruff_cache/`
- `AGENTS.md` "Running and verifying" and §9 "Commands" -- replace the TODO lines with the real commands
- Local tools: `tmux -V` prints `tmux 3.6b` (not `--version`); `brew info --cask claude-code` exists (`brew install --cask claude-code`)

## Tasks & Acceptance

**Execution:**
- [x] `designs/01-project-structure/error-codes.md` -- add row `refused | CF607 | TOOL_CHECK_FAILED | A required tool is missing or too old; install it with the printed brew line | celestia install-check`, only through an approved `bmad-correct-course` proposal; HALT if not approved -- design wins over code
- [x] `runtime/celestia/**`, `runtime/{settings,sandbox,config}/`, `skills/`, `bmad-custom/`, `workflows/`, `tests/{e2e,smoke}/`, `installer/` -- create the tree; `__init__.py` in every Python package, `.gitkeep` in empty non-Python folders; `runtime/VERSION` = `0.1.0` -- one agreed home
- [x] `package.json` -- `name: celestia-factory`, `version: 0.1.0`, `engines.node: ">=26"`; no `bin` yet (Story 1.2) -- npm package root
- [x] `runtime/celestia/utils/error_codes.py` -- `ErrorCode` enum: code, name, status, message for every row, plus the status → exit code map -- one source of codes
- [x] `runtime/celestia/utils/response.py` -- `Response` with `ok(message, data)` and `failure(error_code, message=None)`; `to_dict()` omits `data` on failure -- the one output shape
- [x] `runtime/celestia/shared/domain/constants/timings.py` -- every row of the configuration table as `timedelta` or `int`, named in full words; `tools.py` -- Stack minimums and brew lines -- no magic numbers later
- [x] `runtime/celestia/shared/domain/rules/tool_check.py` -- pure: parse a version string, compare with letter suffix (`3.6b`), return per-tool result -- testable without subprocess
- [x] `runtime/celestia/shared/transports/cli/install_check.py` -- run each tool's version command (argv list, 10 s timeout), feed the rule, build the `Response` and plain summary
- [x] `runtime/celestia/apps/cli_app.py` -- PEP 723 header; `argparse` with `install-check` and `--json`; exit by status map
- [x] `test_*.py` beside each file above -- table-driven cases of the I/O matrix with a faked probe, codes match `error-codes.md`, response shape, constants values
- [x] `runtime/celestia/shared/domain/test_domain_imports.py` -- AST-scan every `.py` under `shared/domain/`; fail on any import not in `sys.stdlib_module_names` and not `celestia.shared.domain`
- [x] `pyproject.toml` -- pytest (`pythonpath = runtime`, `testpaths = runtime tests`) and ruff config only, no `[project]` -- one test command
- [x] `AGENTS.md`, `.gitignore` -- real commands; cache folders

**Acceptance Criteria:**
- Given the scaffold, when listed, then it matches the Story 1.1 tree in `epics.md`.
- Given a non-stdlib import added under `shared/domain/`, when the tests run, then the import test fails and names the file.
- Given the repo, when the test command runs, then every test passes with one command.

## Implementation Notes

- `.python-version` (`3.14`) added: without it `uv` picked Python 3.15 on this Mac.
- The domain import test lets `test_*.py` files import `pytest` only. Production domain code still may not. Reason: AGENTS.md §9 asks for table-driven tests beside the rule, which need `pytest.mark.parametrize`; design rule 1 is about domain code, not its tests.
- Ruff checks `runtime/` and `tests/` only; the installed skill scripts are not Factory code.
- The AC "the User runs `celestia install-check`" is verified through `uv run --no-project runtime/celestia/apps/cli_app.py install-check`; the `celestia` shim comes with the installer (Story 1.2).

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | verification-gap | `probe_tool_version` runs in no test (tmux `-V`, non-zero exit, missing tool) | medium | Every test injects a fake probe; dropping the tmux `-V` entry keeps 64 tests green while a real Mac reports tmux missing | patch |
| 2 | verification-gap | Script entry (`sys.path` insert, `sys.exit(main())`) untested | medium | Tests import `main` through pytest `pythonpath`; deleting line 11 or `sys.exit` keeps tests green | patch |
| 3 | verification-gap, edge-case, blind | Bad arguments print argparse usage, not a `CF101` response | medium | `cli_app.py install-check --bogus --json` prints usage to stderr, exit 2; `error-codes.md` says every CLI output uses one shape | patch |
| 4 | edge-case, blind | Unexpected exception gives a traceback, not `CF999` | low | No handler around `run_install_check`; design tree names "safe handlers" in `utils/` | patch (grouped with 3) |
| 5 | edge-case, blind, verification-gap | Tool on PATH whose version command fails is reported "missing"; unreadable version is reported "too old" | medium | `install_check.py:35` returns `None` on non-zero exit, so `_describe` prints "missing" and a brew line for an installed tool | patch |
| 6 | edge-case | Version regex matches digits inside a word (`aarch64` → `64`) | low | `_VERSION_PATTERN` has no look-behind; one-token fix | patch |
| 7 | edge-case | `3.6rc1` and `2.102.0.` parse wrongly | low | Real outputs of uv, tmux, git, gh, claude have neither form; fix needs a wider grammar | rejected |
| 8 | edge-case | Non-UTF-8 version output raises `UnicodeDecodeError` | low | `text=True` with locale decoding, no `errors=`; one-argument fix | patch |
| 9 | edge-case | `conftest.py` under `shared/domain` importing pytest would be flagged | low | `is_test` checks only the `test_` prefix; one-condition fix | patch |
| 10 | edge-case | Dynamic imports (`importlib.import_module`) escape the guard | low | Real, but needs call analysis in the AST walk; unlikely in pure rules | rejected |
| 11 | edge-case, blind | `Response.failure(ErrorCode.OK)` or `Response(OK)` with no data is possible | low | No caller does it; a guard adds code for a misuse nobody shows | rejected |
| 12 | edge-case, blind | `test_error_codes.py` reads a planning doc outside `runtime/`; breaks if tests ship to `.factory-runtime/` | maybe-false | Depends on whether Story 1.2 copies `test_*.py`; check the installer copy list | defer |
| 13 | edge-case | Spec says "any import not in stdlib", code exempts pytest in test files | low | Only reading consistent with AGENTS.md §9 table tests; fix would edit this spec | rejected (noted in Implementation Notes) |
| 14 | blind | Import guard allows `subprocess`, `socket`, `http`, `urllib`, `shutil` | medium | Design rule 1: "no HTTP client, no subprocess, no file I/O"; `sys.stdlib_module_names` passes them all | patch |
| 15 | blind | `VersionProbe` is a callable, not a `shared/domain/apis/` interface | low | CLI is a thin transport with no use case (01 Processes table); the injected callable is faked in tests | rejected |
| 16 | blind | `VERSION_COMMAND_TIMEOUT_SECONDS = 10` has no reason comment | low | AGENTS.md §3 wants mechanism and measurement for a tuned number; direct fix | patch |
| 17 | blind | Tests put results in `target` or call the SUT with no `target` | low | AGENTS.md §9: `target` is the system under test; direct renames | patch |
| 18 | blind | `assert len(documented) == 38` is redundant and brittle | low | The set comparison already fails on drift or an empty match | patch |
| 19 | blind | Timing constants not parsed from `configuration.md` | low | Table values mix forms ("3, then one replan"); parsing adds more than it saves | rejected |
| 20 | blind | AGENTS.md gives two lint orders | low | Line 25 vs lines 240–241; fix edits an agent-context file | defer |
| 21 | blind | AGENTS.md lines 6, 293, 317 say no code exists | low | Stale after this story; fix edits an agent-context file | defer |
| 22 | blind | `--with pytest` / `--with ruff` not pinned | low | A new ruff release can change results with no code change; fix edits AGENTS.md | defer |
| 23 | blind | `package.json` has no `bin` or `private`; version written twice | low | `bin` is Story 1.2; `private: true` would block the planned publish | rejected |
| 24 | blind | No `celestia` shim for the ACs | false | Spec Verification names `cli_app.py`; the shim is installed by Story 1.2 | rejected |
| 25 | blind | No test for AC1 tree | low | Tree checked at review; a path-list test adds little | rejected |
| 26 | blind | Node installer cannot reuse the Python tool list | low | Story 1.2 must decide how a missing `uv` is reported | defer |
| 27 | blind | Changeset leaves out spec, proposal, sprint status | false | The review diff left them out on purpose; the commit will hold them | rejected |

## Verification

**Commands:**
- `uv run --no-project --with pytest pytest` -- expected: all pass
- `uv run --no-project --with ruff ruff check` -- expected: no findings
- `uv run --no-project runtime/celestia/apps/cli_app.py install-check` -- expected: 5 tool lines, exit 0 on this Mac
- `PATH=/usr/bin:/bin "$(command -v uv)" run --no-project runtime/celestia/apps/cli_app.py install-check; echo $?` -- expected: missing tools named with brew lines, non-zero
