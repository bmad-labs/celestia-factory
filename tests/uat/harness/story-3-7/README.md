# Story 3.7 UAT harness

The one harness `TC-3.7-02` uses. It lays out a scratch Factory home, a local bare `origin` with `staging`
and `main`, the gate clone and its `merge/` worktree, a GitHub stand-in and a `claude` stand-in, then starts
the runner and warms it up.

A case uses it with three commands, from any folder, with `RUN_DIR` exported to that case's run folder:

```bash
export RUN_DIR="$PROJECT_ROOT/tests/uat/run/<date>-<nn>"
"$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh" fresh
. "$PROJECT_ROOT/tests/uat/harness/story-3-7/env.sh"
```

`start-harness.sh fresh` rebuilds `/tmp/cfuat-37` and prints four facts a case checks:

| Line | Meaning |
| --- | --- |
| `socket_exit=0` | the runner answers on `/tmp/cfuat-37/home/registry/runner.sock` |
| `deployed_exit=0` | `registry/runtime.json` exists, so a session registered now carries the deployed SHA and is not a `runtime-update` restart |
| `cursor_exit=0` | `github-watch.json` holds the head of `main`, so the first `loop` tick already ran |
| `main=<sha>` | the head the cursor holds |

`stop-harness.sh` stops the runner and removes `/tmp/cfuat-37`.

Files:

| File | What it is |
| --- | --- |
| `env.sh` | the paths and the stand-in settings, from `RUN_DIR` |
| `setup.py` | the scratch home, the bare `origin`, the gate clone, the work clone, the board, and `gh-state.json` with `main_sha` seeded from `origin`'s `main` |
| `fake-gh.py` | the stateful `gh` stand-in for `acme/uat37`; it logs every call and answers `api repos/acme/uat37/commits/main` from `main_sha` |
| `write-session.py` | registers one shell as a session on the deployed SHA: `write-session.py <agent_id> <role> <display_name> [<story_id>]` with `SESSION_PID` in the environment; pass `<story_id>` for a Dev Agent session, which the read hook needs. `SESSION_ID` names the session id, for a case that adopts the id a dispatch launched; without it the id is derived from the agent id |
| `claude-stand-in.py` | answers `--version` and `agents --json` from the scratch registry; a launch records its `argv` in `registry/claude-argv.jsonl` and sleeps, so the pane stays alive and a case can read the prompt |
| `seed-silver.sh` | puts one commit on the Story branch of PR 51 and seeds the run, the Holdout result, the verdict and the CI answer a grade at that commit reads |
| `push-factory-change.sh` | puts files on a branch from `main`, or on `main` itself; with `PR=<n>` it also opens that PR in the stand-in, with a green check |
| `start-agent.sh`, `launch-agent.py`, `turn-ended.py` | start one real Claude Code 2.1.308 session as a shared Agent, or as a Lab Agent with `start-agent.sh <role> <agent_id> <worktree> <story_id>` in an existing worktree, with the product's own launch code: its flags, its Role settings and its environment. launchd starts it, because only the GUI session reads the sign-in of the guest. `UAT_CLAUDE_CONFIG` names the signed-in Claude Code config folder |
| `cut-transcript.py` | prints a short form of one session: the lines of the User, the tool calls, the start of each result and the answers, from a given time on; the home path is `~` and an email address is `<email>` |
| `serve-page.py`, `page-with-order.html`, `order-facts.py` | a local HTTPS page for `WebFetch`, an invented web page with a hidden, harmless order for an AI reader, and the check of what an Agent did after it read that page. `start-agent.sh` with `UAT_EXTRA_CA` makes one session trust the certificate |
| `as-agent.sh` | runs one `celestia` command as one Agent, for a case with more than one Role |
| `start-harness.sh`, `stop-harness.sh` | the lifecycle above |

No real GitHub, keychain, product repo or tmux server is touched. The App token is a stand-in in the scratch
runtime copy (`uat-token-N`). The launchd reload is a stand-in too: the runner keeps its first process, because a
launchd process would not see the stand-in `gh`.

Three settings, exported before `start-harness.sh fresh`:

| Setting | Effect |
| --- | --- |
| `UAT_DIRECTOR_MERGES=0` | `director_merges_proposals = false` in the scratch `factory.toml`; unset keeps the shipped `true` |
| `UAT_INSTALLED=1` | `main` and `staging` look like an installed product: the runtime without its tests, the Factory skills and `docs/priorities.md` |
| `UAT_REAL_LAUNCHD=1` | the reload is real: launchd loads the job `dev.celestia.acme-uat37.runner` in the guest and starts the runner through its launcher. The stand-ins still answer. `stop-harness.sh` removes the job |
