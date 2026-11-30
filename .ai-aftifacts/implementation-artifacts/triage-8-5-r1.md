# Triage — Story 8.5, round 1

Head: `282953c` on `feat/8-5-auth-before-first-start`, base `f7dafd3`.
Sources: `review-edge-cases-8-5-r1.md`, `review-blind-hunter-8-5-r1.md`,
`review-verification-gap-8-5-r1.md`. The verifier's report is pending; its rows are added before the
builder is dispatched.

The Story's own purpose is "answer the sign-in before the first start". Two findings hit exactly that:
a fresh machine answers `CF999`, and nothing tests the real reader's two arguments.

## Fix now

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| H1 | high | `apps/cli_app.py:334` | With no pinned `claude` under `$FACTORY_HOME`, the local read raises and `auth` answers `CF999` "the runner log has the detail", exit 1 — on a machine that has no runner and no log. That is the Story's own first-run case | Catch `FactoryError` from `ClaudeAuthApi.status` on this path and answer `CF607`, which `designs/01-project-structure/error-codes.md:52` defines as a missing or too-old tool whose remedy is `celestia install-check`. Name that command in the message. Test both the code and the exit status |
| H2 | high | `apps/cli_app.py:334` | The real reader is built as `ClaudeAuthProcessApi(home.claude_tools, home.claude_config)` and every test injects `FakeAuth`, so swapping the two arguments keeps all 67 tests green while the product would run `claude` out of the config folder | One `main(["auth"])` test that patches `cli_app.ClaudeAuthProcessApi` with a recorder and asserts the two `Home` paths it received |
| M1 | medium | `apps/test_cli_app.py` criterion 2 | A stale `registry/login.json` holding a URL is seeded, but nothing pins that the local path ignores it: reading it answers state `expired` with the old `url` and 67 tests stay green. `assert "url" not in printed` cannot fail, because a failure response drops `data` | Assert the answered `state` is `none` while the file holds a URL, and that the file is byte-equal after the call |
| M2 | medium | `shared/transports/cli/login_command.py` `login --code` | With no runner, `celestia login --code` still answers the `CF601` sentence ("run the command again in a minute"), so the User is never told to run `celestia start`. Criterion 2 says no `--code` exists before a runner does | Refuse with `CF612` and the same `celestia start` sentence the `auth` path uses |
| M3 | medium | `tests/uat/testcases/TC-8.5-01-*.md` | The case cannot tell the new local read from `control.auth`: with a runner up it also prints `CF000 verified`, exits 0 and carries no `CF601`, so the case passes while the changed path never ran | Assert the local shape: `"method" in data` is `False` (the CLI presenter has no `method`; the runner's does). The verifier owns this edit |
| M4 | medium | `modules/auth/usecases/fakes.py:27-64` | `FakeAuth` cannot raise and ignores its `pin`, so nothing can drive H1's `CF999`/`CF607` branch, and a wrong pin in the reader ships green | Let the fake raise a `FactoryError` it is given, and record the pins it was asked for; assert the pin in the reader's test |

## Accepted, with the reason

| Finding | Reason |
| --- | --- |
| `celestia auth` outside a product repo answers `CF101` | Every CLI command resolves the factory home from the product repo, and AC 1 is silent on `cwd`. Changing that is a CLI-wide decision, not this Story's |
| `data.method` present from the runner, absent from the local read, so the two paths are not identical | `designs/01-project-structure/modules.md:71` gives the CLI entry `LoginPresenter` (`state`, `url?`) and no `method`, so "agree" means the state on the same machine. The plan recorded this before the build |
| The fallback triggers on `RUNNER_UNAVAILABLE`, so a runner that is still booting costs one timeout before the local answer | One call covers a stopped runner, a stale socket and a dropped call; a second probe costs a round trip on every stopped machine. The answer is correct at the end of the wait |
| Criterion 2 names no exit code | `CF612` is a refusal, so exit 3 follows `Status.REFUSED` (`error_codes.py:227-230`); a script reads `--json`'s `code`, as it must for the six other refusals |

## Round rule

H1 and H2 decide the Story: without H1 a fresh machine gets a dead end, and without H2 the reader's two
paths are untested wiring. After the fix: gates, the mutants, then a second round with the Verification
Gap Finder plus one other lens (the changed files are production code, so two lenses minimum; three when
the diff grows past a small patch).
