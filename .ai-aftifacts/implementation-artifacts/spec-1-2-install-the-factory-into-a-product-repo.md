---
title: 'Story 1.2: Install the Factory into a product repo'
type: 'feature'
created: '2026-10-31'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'fac13a947a36f410ada76c4aa6055ba68cb865a4'
context:
  - '{project-root}/.ai-aftifacts/implementation-artifacts/epic-1-context.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/configuration.md'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** The Factory code exists only in this repo. The User has no one-step way to put it into a product repo with default settings.

**Approach:** Add a Node installer, `npx celestia-factory install`. It runs the Story 1.1 tool check, copies the Factory trees into the current directory, and adds default config files without touching config the User already has.

## Boundaries & Constraints

**Always:** Run the tool check first and stop on failure. Copy `runtime/` → `.factory-runtime/` (with `VERSION`), `skills/` → `.claude/skills/`, `bmad-custom/` → `_bmad/custom/`, `workflows/` → `.github/workflows/`. A file that exists under `.factory-runtime/config/` is never overwritten. Exit codes follow the status map (0 ok, 3 refused). Code runs on Node 24 and later (this Mac has 24.16; `engines` stays `>=26`, npm only warns).

**Decisions (agent, from investigation):**
- The installer gets the tool check by running `uv run --no-project <package>/runtime/celestia/apps/cli_app.py install-check`; one tool list, in Python. If `uv` itself is not found, the installer prints `uv` missing with `brew install uv`, `CF607`, exit 3.
- Default config files live in the repo at `runtime/config/` and reach `.factory-runtime/config/` by the same copy.
- The copy skips `test_*.py`, `conftest.py`, `__pycache__/` and `.gitkeep`. Tests stay in this repo only.
- A re-install first removes everything in `.factory-runtime/` except `config/`, and each skill folder the package ships, then copies; `config/` and all other User files are never touched (D28).
- `factory.toml`: the 6 User keys and `app_start_command` as `""`; every other key at its `configuration.md` default. A first write sets `app_start_command` from the stack preset.
- Profiles: `po`, `architect`, `operations-director`, `review-lead`, `delivery-manager`, `dev`, `validator` (Role skill names); values from the `configuration.md` Profile table; model ids `claude-opus-5-5`, `claude-sonnet-5-5`.
- Term Sets: names and naming prompts copied word for word from PRD §3.1.
- The iTerm2 advice prints only on a first install (no `.factory-runtime/VERSION` before the run).

**Decisions (User, 2026-10-31):**
- Stack preset (D28, `sprint-change-proposal-2026-10-31.md`): the User picks `node`, `python`, `go` or `other`. It sets the stack settings: `quality.toml` and `app_start_command` (`node` = `npm run dev`, `python` = `uv run main.py`, `go` = `go run .`, `other` = `""`). The installer asks only when `quality.toml` or `factory.toml` is absent, and uses the preset only for the absent file. `--stack <preset>` skips the question; no TTY and no flag means `other`.
- `other` writes the 5 checks (`lint`, `types`, `coverage-changed-lines`, `duplication`, `architecture`) with `command = ""`. A setup Story sets them on the first start (Story 3.4); not part of this Story.
- The spec stays above 1600 tokens by User choice.

**Never:** install a tool; overwrite or delete a config file or a file outside the Factory-owned folders; run the AD-7 plan prerequisite check (`[POST-MVP]`); create the `~/.celestia/` shims, runner or launchd job (later Stories); validate config (Story 1.3).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| First install | empty dir, tools OK | 4 trees copied, config written, iTerm2 advice printed | exit 0 |
| Re-install | User edited `factory.toml`, Factory file changed | Factory file updated, `factory.toml` unchanged, no iTerm2 advice | exit 0 |
| Removed upstream | `.factory-runtime/celestia/old.py` and `.claude/skills/factory/old.md` not in the package | both gone; a User skill folder not in the package stays | exit 0 |
| New default added | `profiles/dev.toml` deleted by User | `profiles/dev.toml` written again | exit 0 |
| Tool check fails | `tmux` too old | Check output printed, nothing copied | `CF607`, exit 3 |
| No `uv` | `uv` not on `PATH` | `uv` missing, `brew install uv`, nothing copied | `CF607`, exit 3 |
| Preset picked | User picks `python` | `quality.toml` = Python preset, `app_start_command = "uv run main.py"` | exit 0 |
| No TTY | piped stdin, no `--stack` | `quality.toml` = `other`, `app_start_command = ""` | exit 0 |
| Bad preset | `--stack rust` | Names the valid presets, nothing copied | `CF101`, exit 2 |
| Unknown command | `npx celestia-factory foo` | Usage line | `CF101`, exit 2 |

</frozen-after-approval>

## Code Map

- `package.json` -- add `"type": "module"`, `bin: {"celestia-factory": "installer/cli.mjs"}`, `files`: the 5 trees
- `designs/06-data-modeling/{factory-config,profile,term-set,quality}.example.toml` -- key order and comment style for the default files; the Teyvat prompt there is shorter than PRD §3.1, use the PRD
- `designs/01-project-structure/configuration.md:7-60` -- defaults and Profile values
- `designs/04-egress-api/macos-host.md:27` -- iTerm2 advice text: "When attaching, restore windows as: Tabs in the attaching window" (iTerm2 → Settings → General → tmux)
- `runtime/celestia/apps/cli_app.py` -- reuse as is; its exit code and summary pass through
- `runtime/config/.gitkeep`, `installer/.gitkeep` -- remove when the folders get files
- `deferred-work.md` entries 1 and 5 -- settled by the copy filter and the `uv run` decision

## Tasks & Acceptance

**Execution:**
- [x] `runtime/config/factory.toml`, `profiles/*.toml` (7), `term-sets/{teyvat,enterprise}.toml` -- default files per Decisions; no `quality.toml` here
- [x] `installer/presets/<stack>/quality.toml` for `node`, `python`, `go`, `other` (moved from `installer/quality-presets/`), `installer/presets/stacks.json` with each `app_start_command` -- `node` = the design example; `python` = `uv run ruff check`, `uv run mypy .`, `diff-cover` on `coverage.xml` (min 80), `npx jscpd . --reporters json` (no-new), `uv run lint-imports`; `go` = `golangci-lint run`, `go vet ./...`, `diff-cover` (min 80), `jscpd` (no-new), `go-arch-lint check`; `other` = empty commands
- [x] `installer/install.mjs` -- `install({packageRoot, targetRoot, runToolCheck, askPreset, stack, print})`: tool check, preset choice, replace Factory-owned folders, filtered copy, config-preserving copy, `app_start_command` on a first `factory.toml` write, first-install advice; returns the exit code
- [x] `installer/cli.mjs` -- `#!/usr/bin/env node`; parse `install` and `--stack`; wire the real `uv run` tool check and a `node:readline` preset question on a TTY; `process.exitCode`
- [x] `installer/test_install.mjs` -- `node:test`, one case per matrix row against a temp dir, faked tool check; names `should <outcome> when <condition>`, Arrange/Act/Assert
- [x] `runtime/config/test_default_config.py` -- parse every default file with `tomllib`; required keys empty; Profile values match the table; Term Set names match PRD §3.1; each preset has the 5 checks and passes `quality.schema.json` (`command` may be `""` only in `other`); `stacks.json` has the 4 presets
- [x] `package.json` -- per Code Map
- [x] `AGENTS.md` Running and verifying, §9 Commands -- add `node --test "installer/**/test_*.mjs"`

**Acceptance Criteria:**
- Given `npm pack --dry-run`, when listed, then it holds `installer/`, `runtime/`, `skills/`, `bmad-custom/`, `workflows/` and no other source folder.
- Given a temp product dir, when `node installer/cli.mjs install` runs there on this Mac, then the tree matches the Story AC and exit is 0.

## Implementation Notes

- `package.json` `files` also excludes `**/__pycache__`, so a local test run never ships cache files.
- When `quality.toml` and `factory.toml` both exist, the installer prints that `--stack` was not used; it never overwrites a User file.
- The preset question reads lines with `for await`, so answers typed ahead are kept. End of input (Ctrl-D) picks `other`, the same as no terminal.
- AGENTS.md §12 tree lines updated: `quality.toml` comes from `installer/presets/<stack>/`, not `runtime/config/`.
- `app_start_command` is set in place on the copied `factory.toml` line, keeping the comment column; `JSON.stringify` gives a valid TOML basic string.

## Spec Change Log

## Review Triage Log

| # | Source | Finding | Verdict | Evidence | Route |
|---|--------|---------|---------|----------|-------|
| 1 | blind, edge-case | `other` preset `command = ""` fails `quality.schema.json` `minLength: 1` | medium | Real; by User decision the init Agent fills them at start, so the load order (init Agent before validation) needs a design change | defer |
| 2 | blind | `factory.toml` required keys `""` fail the `number`/`integer` schema types | low | Story 1.3 must check "empty" before the schema type check, or the User gets a type error, not `CF604` | defer |
| 3 | blind | `uv` minimum hardcoded in the `install.mjs` ENOENT line, a second copy of `tools.py` | low | Direct deletion of the minimum from the message | patch |
| 4 | blind, edge-case | Tool-check exit other than 0/3 returned raw; exit 2 collides with invalid input, no code printed | medium | `install()` returns `check.exitCode` as is | patch |
| 5 | blind, edge-case | Installer never checks it runs at the product repo root | low | Spec decides the target is the current directory; a git-root guard adds a branch for a misuse not shown | rejected |
| 6 | blind, edge-case | Re-install deletes nothing, so a removed Factory module stays; no downgrade notice | medium | Real once a later version removes a file; needs a manifest, which the "deletes nothing" decision excludes | defer |
| 7 | blind, edge-case | Same-name files in `_bmad/custom/`, `.github/workflows/`, `.claude/skills/` are overwritten | false | Those trees ship only `.gitkeep` today; the files the design puts there are Factory-owned and Protected | rejected |
| 8 | blind, edge-case, verification-gap | A copy error part way leaves a partial tree and `VERSION`; re-run skips the iTerm2 advice | low | Needs `EACCES`/`ENOSPC` mid-copy; fix reorders the copy and adds error handling | rejected |
| 9 | blind, edge-case | Invalid preset answer asks again with no reason | low | Direct one-line message | patch |
| 10 | blind, edge-case | Ctrl-D at the preset prompt gives a stack trace and `CF999`; answers are case-sensitive | low | Rare at a one-word prompt; fix adds a cancel path | rejected |
| 11 | blind, verification-gap | Tests missing: `runToolCheckWithUv` status pass-through and signal branch, CLI `--quality` wiring, TTY preset question, `npm pack` contents | medium | Pre-verified gap; deleting the `status === null` guard or the `--quality` wiring keeps all tests green | patch |
| 12 | blind | npm tarball ships `test_*` and `conftest.py` | low | Direct `files` negations | patch |
| 13 | blind | Python/Go preset commands will not run as written (`jscpd` scans `.venv`, Go has no Cobertura XML, nothing makes `coverage.xml`) | medium | Presets are a best guess; the CI workflow Story sets how checks run | defer |
| 14 | blind, edge-case | `read_text()` without `encoding` on files holding `→`, `§` | low | Direct argument | patch |
| 15 | blind | `OPTIONAL_DEFAULTS` in the config test is hardcoded, not parsed from `configuration.md` | low | Parsing the mixed-form table adds more than it saves | rejected |
| 16 | blind | `AGENTS.md` installer line drops "Node 26"; "(Story 1.2)" kept on one line only | low | Cosmetic; the header line still names Node 26 | rejected |
| 17 | edge-case | `uv run` has no timeout and can block on a slow Python download | false | `uv` stderr is inherited, so download progress shows; a timeout would kill a slow first install | rejected |
| 18 | edge-case | Destination type conflict (dir vs file) throws part way | low | Needs a User file where a Factory folder ships; fix adds a guard | rejected |
| 19 | edge-case | Node older than 20.11 has no `import.meta.dirname` | low | `engines` is `>=26`; Node 24 works | rejected |
| 20 | edge-case | Config test helpers raise `StopIteration` / `AttributeError` when a table or prompt is missing | low | Test still fails; only the message is less clear | rejected |

## Verification

**Commands:**
- `node --test "installer/**/test_*.mjs"` -- expected: all pass
- `uv run --no-project --with ruff ruff format --check` then `ruff check`, then `uv run --no-project --with pytest pytest` -- expected: clean, all pass
- `cd "$(mktemp -d)" && node <repo>/installer/cli.mjs install; echo $?` -- expected: 0, `.factory-runtime/VERSION` present, no `test_*.py` copied
