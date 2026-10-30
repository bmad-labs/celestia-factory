# Calls — the product app under test

The App Validator starts the product from its Lab worktree and uses it like a user (FR-8, AD-10, AD-20). The runner
never runs product code (AD-16); everything here runs in the App Validator's own `Bash`.

| Item | Value |
| --- | --- |
| Start | `app_start_command` from `factory.toml`, run in the worktree of the SHA under test (a clean checkout of a committed SHA) |
| Lab isolation | ports `4000 + 100·n` to `4099 + 100·n`, database name `lab-<n>`, container project `lab-<n>` (AD-20), passed as `FACTORY_LAB_PORT_BASE`, `FACTORY_LAB_DB`, `FACTORY_LAB_PROJECT` |
| Secrets | the values named in `app_env_keys`, from `~/.celestia/<repo>/secrets/` (runner-written) |
| Web apps | Playwright CLI in `Bash` (MVP); post-MVP a runner-launched Playwright MCP behind an allowlist proxy (AD-15) |
| CLI apps | `pexpect` scripts in `Bash` |
| APIs | `curl` or `httpx` in `Bash` against `localhost:<port>` |
| Holdout Scenarios | read by the App Validator only; each result goes out as `celestia holdout result` (id, SHA, pass or fail) |
| Run output | traces, video and screenshots go to `work/lab-<n>/validator/.runs/<sha>/`, outside the holdout path, and are deleted when the run ends (R8) |
| Stop | the App Validator stops the app and its containers at the end of each run |

## Answer handling

| Result | The App Validator does |
| --- | --- |
| App does not start | One retry; then a Help Request at step `lab` with the start log path (the DM decides what happens to the Story) |
| A criterion or holdout fails | Records the result; tells the Dev Agent what failed in plain words, never the holdout text |
| Port in use | Kills only processes in its own Lab's port range, then retries once |
