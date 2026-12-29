# Calls — macOS host

Ports: `KeychainApi`, `PowerApi`, `ProcessTreeApi`, `ItermApi`, `ClipboardApi`, and the launchd and login-env helpers, all in
`shared/api/impl/macos_*`. Only the runner app and the `celestia` CLI call them.

## launchd (runner under `KeepAlive`, AD-1)

`celestia start` writes `~/Library/LaunchAgents/dev.celestia.<repo>.runner.plist` and runs
`launchctl bootstrap gui/<uid> <plist>` when the runner socket does not answer (first `launchctl bootout gui/<uid>/<label>`, whose failure is ignored, so a changed plist takes effect, then up to 5 s until `launchctl print gui/<uid>/<label>` fails, because a bootstrap right after a bootout fails with "Bootstrap failed: 5"). The launchd job is built only on this path, so a running runner needs neither `uv` nor the `origin` remote, and the CLI sends `product_path`, the checkout root, and an optional `blueprint_path`, both as absolute paths; it creates `logs/` first, because launchd does not create the folder of its log files. `celestia stop` sends `control.stop`, then `launchctl bootout`.

| Key | Value |
| --- | --- |
| `Label` | `dev.celestia.<repo>.runner` |
| `ProgramArguments` | `/bin/sh -c <launcher> celestia-runner`, then the program: `<absolute uv> run --no-project <runtime>/celestia/apps/runner_app.py --home ~/.celestia/<repo> --repo <owner>/<name>` (`<owner>/<name>` from the checkout's `origin` remote) |
| `KeepAlive` | `true` |
| `RunAtLoad` | `true` |
| `StandardOutPath`, `StandardErrorPath` | `~/.celestia/<repo>/logs/runner.{out,err}.log` |
| `EnvironmentVariables` | `PATH` = the `uv` folder + `/usr/bin:/bin:/usr/sbin:/sbin`; the full login env is captured at start (below) |

### The launcher and the last good runtime (AD-1, D32)

The launcher is a constant shell script inside the job, so no file of a broken runtime can break it. It counts the starts of
the tree its program names. After `RUNTIME_START_LIMIT` starts of one tree with no complete loop, it runs the program of the
last good tree instead. It does nothing when no other good tree is on disk. It does not count the starts of a tree from
before this launcher (its program has no `--check`), because that tree never clears the count.

A tree that completes its loops but does not read `main` in `RUNTIME_PROOF_LOOPS` loops could not receive its repair. Its
runner then writes the same marks as the launcher, and the reload starts the last good tree.

| File in `registry/` | Holds | Writer |
| --- | --- | --- |
| `runner-starts` | `<sha> <count>` of the tree that has not completed a loop | launcher; the runner removes it after its first complete loop and at a clean stop |
| `runtime-good` | the SHA of the last tree that completed one loop and read `main` | runner |
| `runtime-returned` | the SHA of the bad tree | launcher, or the runner that does not read `main`; the runner removes it when a newer tree deploys |

The returned runner writes the good SHA back into `runtime.json` before it calls GitHub, so the sessions move back at their next safe point, and it
deploys that bad tree no more.

## iTerm2 view (D26)

| Item | Value |
| --- | --- |
| Caller | the `celestia` CLI (`start`, `open`), in the User's own session; never the runner (a launchd agent should not drive the GUI) |
| Command | `osascript <file>` — the CLI writes the tell block to a file and runs it, never `osascript -e` (D11), so a quotation mark in the attach line cannot change the script; the file is written under `~/.celestia`, the parent of every Factory home, mode 0600, and removed in `finally`, so a failed run leaves no script behind; the block is `tell application "iTerm2" to create window with default profile command "sh -lc '<attach>'"`, and the login shell is required, because iTerm2 runs a bare `command` without a tty and the control client would exit at once |
| Before | `tmux -L celestia has-session -t factory` must succeed (the runner made it); else the CLI checks again every 0.25 s for up to 10 s, then prints the attach command. The CLI never starts tmux. No `/Applications/iTerm.app`: no `osascript` call (an unknown app can show a macOS "Where is" dialog) |
| Attached | "Already open" needs both an iTerm2 window and a tmux control client: an unrelated window or a client left after the app quit opens the view. The window probe is `System Events`' `exists process "iTerm2"` plus `count of windows`, never `tell application "iTerm2"`, so it does not launch the app; an unanswered probe is `None`, and the view opens. After an open the CLI waits up to the session wait for the client to attach, so a second open in that gap adds no window |
| Switch | `celestia start` reads `open_iterm_on_start` from `<runtime>/config/factory.toml` itself, after `control.start` answered `ok`; a missing key or an unreadable file means `true` |
| Timeout | `osascript` 60 s `[ASSUMPTION]`; the first call waits for the User's answer to the automation prompt. The first `System Events` probe also waits 60 s, because a person cannot answer that dialog in 2 s; later probes use 2 s, and an unanswered probe cannot stall `open` twice |
| iTerm2 setting | `OpenTmuxWindowsIn = 2` — "Open tmux windows as tabs in the attaching window" (3.7.x), or "When attaching, restore windows as: Tabs in the attaching window" (3.6.10); plus `AutoHideTmuxClientSession` on — "Automatically bury the tmux client session after connecting". Both under Settings > General > tmux. Values `0` and `1` do not reuse the attaching window; the installer prints this advice once |
| Result | one iTerm2 window with two tabs, `Factory` and `Labs`, one pane per Agent named by display name; with that pair not set, the view may show more than one window or an extra tab, and the CLI prints both settings and the attach command |
| Failure | automation refused (`osascript` exit ≠ 0, timeout, or no `osascript`) or a script folder that cannot be written gives one fixed short cause — `iTerm2 refused the command`, `osascript did not answer within 60 s`, `osascript did not run`, or `the view script could not be written in <folder>` — never stderr or AppleScript text: `celestia open` answers `CF613` with one sentence and the manual command and exits 1; `celestia start` answers `CF000`, keeps its `Started.` result and data, adds `CF613: ` and the same sentence, and exits 0. iTerm2 missing (no `osascript` call) or no `factory` session after the wait: the summary ends with "Open the Factory view with: tmux -L celestia -CC attach -d -t factory (<reason>)."; exit 0; the Factory keeps running |
| Close | closing the iTerm2 window detaches the view (Esc or Shell → tmux → Detach); Agents keep running. Closing a single tab closes that tmux window: the runner resumes it (`window-closed`, AD-1) |

## Login environment (AD-15, R81)

At start the runner runs `$SHELL -lic env` once (10 s timeout), keeps `PATH` and the tool variables, drops anything
that looks like a secret name, and passes the result to every Agent window. A missing tool then shows as
`command not found` in the Agent's own `Bash`, not as a runner error.

Command: $SHELL -lic "printf '\0celestia-env\0'; env -0" ($SHELL unset: /bin/zsh); the env is read after the mark, so text from profile scripts is skipped. Dropped names: any matching TOKEN|SECRET|PASSW|PASSPHRASE|CREDENTIAL|PRIVATE|API_?KEY|ACCESS_?KEY|AUTH (any case), and PWD, OLDPWD, SHLVL, _, TMUX, TMUX_PANE, TERM, TERM_PROGRAM, TERM_PROGRAM_VERSION, COLORTERM (the Agent window sets its own). A failure or timeout gives the runner's own env, with a warning, kept for the runner's life.

## Keychain

| Item | Command | Called by | Rule |
| --- | --- | --- | --- |
| App private key | `security find-generic-password -s celestia.<repo>.app-key -a <app id> -w` | `RenewAppTokenUseCase` at start | kept in runner memory only, never written to disk (AD-22) |
| Board PAT | `security find-generic-password -s celestia.<repo>.board-pat -a <login> -w` | board writes, only if R68 needs it | runner only |
| App env values | `security find-generic-password -s celestia.<repo>.app-env -a <key> -w` | `DispatchStoryUseCase` (app start) | written to `secrets/` for the app under test only |

A missing item refuses the start with `CF604` naming it; so does an item that cannot be read (locked keychain, no user to answer its prompt), with the reason. A `-w` answer in hex is decoded only when it holds `-----BEGIN`.

## Clipboard

| Item | Value |
| --- | --- |
| Command | `pbpaste`, 2 s timeout `[ASSUMPTION]` |
| Caller | the `celestia` CLI only (`login --clipboard`, `WaitForLoginCodeUseCase`); never the runner, never an Agent |
| Poll | every 1 s, only while the helper runs and a login is pending |
| Read rule | `ClipboardApi.read` decodes strict UTF-8: `""` is an empty clipboard and `None` is unreadable (`pbpaste` missing, timeout, non-zero exit, or invalid UTF-8 bytes). The value present when the helper starts is the baseline and is ignored; when the first read is `None`, the helper retries it every 1 s (checking `control.login status` every 5th retry) until a readable value sets the baseline, and only then opens the URL; the first code-shaped value (`login_code_shape`) that differs from the baseline is sent once through `control.login code`; the same value is never sent twice |
| Output | the clipboard value and the code never reach the helper's stdout, stderr, exit message, logs or any record; when `open_browser` is false or opening the URL fails, it prints `Sign in at <url>` before waiting (the authorize URL is not the clipboard value or the code, and it never reaches a log or a record); apart from that URL, the starter learns only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`) |
| Starter | a caller with no registered `claude` ancestor: the User, or the User's own assistant session (AD-2, spine "Binding by process tree"); a Factory Agent gets `CF201` from `control.login` |

## Power and processes

| Operation | Command or call | Called by | Reads |
| --- | --- | --- | --- |
| Stay awake | `caffeinate -i -m -s -w <runner pid>` while running and not paused | `StartFactoryUseCase`, `ResumeFactoryUseCase` | — |
| Battery | `pmset -g batt` | each loop | `AC Power` or `Battery Power`; on battery, warn the User once (R17); with `warn_on_battery = false`, not read and no warning |
| Caller pid | `getsockopt(SOL_LOCAL, LOCAL_PEERPID)` on the accepted socket | JSON-RPC transport | peer pid (AD-2) |
| Ancestors | `sysctl kern.proc.pid.<pid>` (`kp_eproc.e_ppid`) up to pid 1, or `ps -o ppid= -p <pid>` as fallback | JSON-RPC transport | the nearest registered `claude` pid |
| RSS | `ps -o rss= -p <claude pid>` | `RestartOnSignalUseCase` | kB, compared with `max_rss_mb` |
