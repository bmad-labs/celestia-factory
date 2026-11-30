# Case fix — TC-8.5-02 runs against a scratch Factory home

**Verdict: fixed, not blocked.** The case now gives the CLI a scratch `FACTORY_HOME` with an empty
`claude/` config and the real pinned binary, so it reads `"loggedIn": false` without signing the
guest out. `CF612` is reachable without `CF607`: the binary exists at the path the pin names, which
was proved mechanically. `TC-8.5-03`'s premise holds as written and was not changed.

| Item | Value |
| --- | --- |
| Runtime | `37f0447` (guest product `origin/main` = `26ab0dd`) |
| Changed this round | `tests/uat/testcases/TC-8.5-02-cf612-names-the-start.md` only |
| Unchanged | `TC-8.5-01`, `TC-8.5-03` (they still carry the uncommitted round-3 edits) |
| Scratch | `/tmp/verify-8-5-cases/` (no keychain, no VM, nothing left running) |

## 1. The defect

The old Given required the guest's Factory binary to report `"loggedIn": false`. The guest's GUI
session is signed in with the credential the court uses, so the Given stopped the case before the
When; signing out would break the other cases.

## 2. What the code needs

| Fact | Source |
| --- | --- |
| `FACTORY_HOME` is used as given; a socket path over 103 bytes is `CF101` | `shared/transports/cli/runner_commands.py:47-59` |
| `claude_tools` is the home's **parent** plus `tools/claude` | `shared/domain/types/factory_home.py:184-196` |
| `claude_config` is `<home>/claude` | `shared/domain/types/factory_home.py:156-160` |
| The pin is the product's `factory.toml`, else the runtime default `2.1.308` | `shared/transports/cli/claude_pin.py:38-45` |
| A missing `<claude_tools>/<pin>/claude` is `CF607` before the read | `apps/cli_app.py:340-346` |

So the scratch layout is `$RUN_DIR/scratch-home` (the home) and `$RUN_DIR/tools/claude/<pin>/claude`
(the binary, symlinked to the real install). Both live under the run folder; the real home is only
read.

## 3. Changes to `TC-8.5-02-cf612-names-the-start.md`, with line numbers

| Lines | Change |
| --- | --- |
| 7-16 | Status header now names a GUI Terminal and says why: the case runs in the signed-in session, and the scratch home keeps that login true and untouched. Harness gate cites the scratch binary and the guest's own status |
| 20-36 | `## Environment` derives `SCRATCH_PIN` from `$PRODUCT_ROOT/.factory-runtime/config/factory.toml` with a `2.1.308` fallback (30-32) and exports `HOME_SCRATCH="$RUN_DIR/scratch-home"`, `SCRATCH_TOOLS="$RUN_DIR/tools/claude/$SCRATCH_PIN"` (33-34) |
| 44 | New precondition: `$HOME_SCRATCH/registry/runner.sock` is at most 103 bytes (`factory_home.py:8`); the guest run folder gives 91 |
| 55 | The Given now says "a scratch Factory home with an empty Claude config, the real pinned binary, and a stale login file" |
| 66-68 | Rebuild the scratch home, its empty `claude/`, its `registry/`, and `SCRATCH_TOOLS`; `ln -sfn` the real binary into it |
| 70 | `pgrep` for a runner serving the **scratch** home |
| 71-74 | Seed the stale `registry/login.json` inside the scratch home and copy it to evidence |
| 75-76 | `claude auth status` in the scratch config, as the Factory reads it |
| 77-78 | `claude auth status` in the guest's real Factory config, to show the real login is still true |
| 82-89 | Thens: no runner on the scratch home; scratch reads `"loggedIn": false`; the real config still reads `"loggedIn": true`; the stale URL is present |
| 91-113 | The When runs `FACTORY_HOME="$HOME_SCRATCH" "$CELESTIA" auth --json` from the product repo (102), with stderr kept apart (103) and the exit code recorded (104) |
| 115-120 | Cleanup removes `$HOME_SCRATCH` and `$RUN_DIR/tools`; it no longer stops the court, because the case is now isolated from it |

Every assertion from the old case is kept: `CF612`, the `celestia start` sentence, exit 3, no URL,
no `--code`, no `data`, and the login file byte-equal after the call.

## 4. Mechanical proof on the host (no keychain)

A stand-in binary took the real binary's place, so no credential was read. The stand-in answered
`{"loggedIn": false}` for the scratch config and `{"loggedIn": true}` for the real one, and recorded
the `CLAUDE_CONFIG_DIR` it received.

| Step | Command | Result |
| --- | --- | --- |
| The case's Environment, Given and When blocks, run verbatim | `bash -c <block>` with `PRODUCT_ROOT`, `RUN_DIR`, `FACTORY_HOME` exported | Given exit 0; When exit 0 |
| The reader's config folder | stand-in `claude` wrote `$CLAUDE_CONFIG_DIR` | `/tmp/verify-8-5-cases/scratch-home/claude` |
| The binary is found | `is_file()` on `$RUN_DIR/tools/claude/2.1.308/claude` | true, so `CF607` is not reachable here |
| The answer | `celestia auth --json` with `FACTORY_HOME` = scratch | `{"status": "refused", "code": "CF612", "message": "… Run `celestia start` …"}`, `3` |
| No URL, no `--code`, no `data` | the case's `python3` one-liner | `False`, `False`, `False` |
| The stale login file | `cmp -s` | exit 0 |
| The two status files | `grep -c '"loggedIn": false'` / `'"loggedIn": true'` | `1` and `1` |
| Cleanup | the case's block | both folders gone; the stand-in "real" binary untouched |

**Residual assumption.** The stand-in proves the plumbing, not the real binary. On the guest the
Factory's login is carried by the config folder (the `apiKeyHelper` setup), so an empty `claude/`
config should answer `"loggedIn": false` in any session. The case asserts that reading at line 85, so
a `true` fails the Given with evidence instead of passing quietly. No VM run happened in this phase.

## 5. `TC-8.5-03`: premise confirmed, no change

The Given starts a runner with an empty Blueprint and expects `CF604` while the socket stays up.

| Fact | Source |
| --- | --- |
| `celestia start` writes the plist, restarts the job, waits for the socket, then calls `control.start` | `shared/transports/cli/runner_commands.py:124-136` |
| The refusal is raised inside the runner, after it serves, so the socket exists when `control.start` answers | `modules/control/usecases/start_factory_usecase.py:173-183` |
| A `control.start` refusal is returned as-is; `start` boots the job out nowhere | `runner_commands.py:136` |
| A runner that fails to start at all is `CF601` from `_wait_until_running`, and then no socket exists | `runner_commands.py:339-354` |

So the case's `wait_until.sh … test -S` and its `CF604` read hold. If the runner does not come up,
the wait fails, which is a real failure, not a premise defect.

## 6. Case checks after the edits

| File | Scenarios | GWT two-space grep | `/Users/` `/home/` grep | `bash -n` | Cleanup |
| --- | --- | --- | --- | --- | --- |
| `TC-8.5-01-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-02-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |
| `TC-8.5-03-…` | 1 | empty, exit 1 | empty, exit 1 | 4/4 OK | yes |

```sh
grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.5-*.md | grep -v '  $'   # empty
grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.5-*.md                                          # empty
grep -n 'kill-server\|send-keys' tests/uat/testcases/TC-8.5-*.md                                  # empty
```

## 7. Not run

- `TC-8.5-01`, `TC-8.5-02`, `TC-8.5-03`: NOT RUN. They need the `factory-lab` VM and a GUI Terminal.
- The real binary's `auth status` under the empty scratch config on the guest (section 4's residual).
- The guest's own `"loggedIn": true` reading at line 87.
- `celestia start` against the empty Blueprint with a live launchd job (section 5 is code evidence).

The three case files are modified in the working tree, uncommitted. Nothing is left running.
