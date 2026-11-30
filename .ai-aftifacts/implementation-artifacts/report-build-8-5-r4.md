# Build report — Story 8.5, fix round 3

**Branch**: `feat/8-5-auth-before-first-start`
**Base commit**: `e950830`
**Fix commit**: `37f0447` — `test(auth): pin the version the CLI reads the sign-in with`
**Triage**: `triage-8-5-r3.md`, P1 only.

## What changed

`runtime/celestia/apps/test_cli_app.py:1239-1242` — the local signed-in test
(`test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner`) now writes a
product config at `tmp_path/config/factory.toml` holding `claude_code_version = "2.1.307"`, and asserts
`auth.pins == ["2.1.307"]`. That ties the pin `pin_of` reads to the pin `ReadAuthStatusUseCase` receives,
and the chosen value differs from `DEFAULT_PIN` (`2.1.308`), so a fallback would also show.

P2–P4 were not touched: the verifier owns the case edits and runs after this commit.

## Mutation

| Pin | Mutation | Result |
| --- | --- | --- |
| P1 | `ReadAuthStatusUseCase(reader, pin)` → `ReadAuthStatusUseCase(reader, "9.9.9")` | FAILED: `At index 0 diff: '9.9.9' != '2.1.307'` |

The mutation was reverted; the test then passed.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1134 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `5909 passed in 361.84s` (same count: one test changed, none added) |
| `node --test "installer/**/test_*.mjs"` | `tests 36`, `pass 36`, `fail 0` |

`AGENTS.md` was not staged; the commit holds `test_cli_app.py` only. No error code, design file or UAT
case changed. The UAT cases remain `NOT RUN`; the VM run is the leader's phase.
