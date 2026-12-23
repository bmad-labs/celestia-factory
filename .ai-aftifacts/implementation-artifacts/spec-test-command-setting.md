---
title: 'Read the test_command setting in the Quality Contract'
type: 'bugfix'
created: '2026-12-23'
status: 'done'
route: 'oneshot'
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `configuration.md` (D28) says `test_command` is a stack setting in `factory.toml`, the command the `factory-quality/tests` check runs. No code reads it. `quality_app.py` finds the test command only from `package.json`, `pyproject.toml` or `go.mod` at the repo root. A repo with none of these, for example a PlatformIO firmware repo, fails `factory-quality/tests` with "no test command" on every PR, so no Story can merge.

**Approach:** Add `test_command` to the `factory.toml` template, schema, `FactorySettings` and loader, as a stack setting (`""` = not set). `quality_app.py` runs it when it is set, and falls back to the manifest sniff when it is blank or the file has no key, so existing products keep today's behaviour. The installer writes it from `installer/presets/stacks.json` on a new install, as it does `app_start_command`. `configuration.md` gets a key row.

</frozen-after-approval>

## Implementation Notes

- `test_command` is a stack setting in the template, schema, `FactorySettings` and loader; the presets in `installer/presets/stacks.json` give `npm test`, `uv run pytest`, `go test ./...` and `""`.
- `quality_app.py` runs `test_command` when it is set, and sniffs the root manifest when it is blank or absent. A present but unreadable `factory.toml`, or a non-string value, fails `factory-quality/tests` with a reason instead of falling back.
- The PO skill's `app-start` setup Story now sets `test_command`, and says that CI sets up only `uv` and the manifest toolchains.
- Design edits (`configuration.md` row, `designs/README.md` D28, schema copy, example) bring the docs in line with the code. The User approved this fix in session on 2026-12-23 (option 1, "the Factory reads `test_command` as the design says").
- The open deferred item "a product repo ... cannot name its own test command" is removed from `deferred-work.md` and from `spec-5-1`.
- UAT: none. The behaviour is a CI check result; `test_quality_app.py` drives the real `quality_app` on scratch git trees. The first real observation is the first Story PR on a product that sets `test_command`.

## Review Triage Log

| # | Finding | Verdict | Evidence | Route |
|---|---|---|---|---|
| 1 | Setup path never sets `test_command` | medium | `skills/factory-po/SKILL.md:311,319` named only `app_start_command` | patch: skill text; readiness check deferred |
| 2 | CI installs no toolchain for a configured command | medium | `workflows/factory-quality.yml` gates toolchains on manifests; `uv` is always set up | patch: docs and skill say to install it, e.g. `uvx` |
| 3 | A PR can weaken `test_command` unflagged | medium | head-only read in `quality_app.py` | defer (`deferred-work.md`) |
| 4 | Invalid UTF-8 crashes `quality_app.py` | medium | `UnicodeDecodeError` is not an `OSError` | patch |
| 5 | Unreadable or mistyped setting silently runs the sniffed command | medium | fallback returned `None` | patch: fail the check with a reason |
| 6 | No precedence or unreadable-file test | medium | all new tests had no manifest | patch |
| 7 | `FactorySettings.test_command` unused | false | the loader validates it at start (schema type check, `CF608`); CI reads the file raw because it runs without the runner | reject |
| 8 | `designs/README.md` D28 not updated | low | row named `app_start_command` only | patch |
| 9 | Design docs edited without correct-course | false | the User approved the fix in session; the docs already named `test_command` as a setting | reject |
| 10 | Deferred entry still open | low | `deferred-work.md:300`, `spec-5-1:23-29` | patch |
| 11 | Spec incomplete | false | step 5 records it; the fix edits this spec | reject |

## Verification

- `ruff format --check`, `ruff check`: clean.
- `pytest`: 7995 passed.
- `node --test "installer/**/test_*.mjs"`: 105 passed.
- `tools/check_data.py`: 12 examples, 67 negative cases, 0 problems.
