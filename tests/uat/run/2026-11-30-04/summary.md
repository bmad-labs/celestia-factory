# UAT run 2026-11-30-04 — Story 8.6 (`celestia open`, FR-45)

Run date: 2026-11-30. VM `factory-lab` booted with `tart-box gui` (visible screen needed).
Guest Terminal runs every case; the CLI runs from `/Users/admin/celestia-factory`.
No runner and no Claude turn: each case builds the two-window `tmux -L celestia` session itself.

Environment used:

- `PROJECT_ROOT=/Users/admin/celestia-factory`
- `RUN_DIR=$PROJECT_ROOT/tests/uat/run/2026-11-30-04`
- `PRODUCT_ROOT=/Users/admin/uat/celestia-factory-test`
- `FACTORY_HOME=$HOME/.celestia/bmad-labs-celestia-factory-test`
- iTerm2 3.7.3, `/Applications/iTerm.app` owned by `admin`

## Verdicts

| Case | Verdict | Key numbers |
| --- | --- | --- |
| TC-8.6-01 two tabs in one window | **FAIL** | `count windows` = 1, `count tabs of window 1` = 2, tmux names `Factory` `Labs`, exit 0, sentence exact. Screen: two tabs, but their labels are the pane shell titles, not `Factory` and `Labs` |
| TC-8.6-02 setting path when the pair is off | **PASS** | exit 0; setting path once; both row labels once; 3.6.10 label once; tail sentence present; no `attach -d`; one control client `1`; 3 windows |
| TC-8.6-03 a second open opens nothing | **PASS** | first open `OPENED`, 1 client, 1 window; second open exit 0, sentence `The Factory view is already open…` once, no `Opened the Factory view`, 1 window, 1 client |
| TC-8.6-04 iTerm2 without the setting | **BLOCKED** | version 3.7.3 → 3.5.10 written; CLI exits 0 but prints the fallback attach sentence, reason `Not authorized to send Apple events to iTerm (-1743)` |

## TC-8.6-01 — FAIL, one Then unmet

Observed values (`evidence/tc-8601-*.txt`):

- `count windows` = `1` (`tc-8601-windows.txt`), `count tabs of window 1` = `2` (`tc-8601-tabs.txt`)
- `tmux list-windows` = `Factory`, then `Labs` (`tc-8601-names.txt`)
- `tmux list-clients -t factory -F '#{client_control_mode}'` = `1` (`tc-8601-clients.txt`); before the open, 0 clients (`tc-8601-clients-before.txt`)
- exit code `exit=0`, output `Opened the Factory view in iTerm2 (Factory and Labs tabs).` exactly once
- prefs written with iTerm2 quit: `OpenTmuxWindowsIn` = `2`, `AutoHideTmuxClientSession` = `1` (true)

Screen (`evidence/tc-8601-window.png`, captured with `cua-vm` `get_window_state`
`screenshot_out_file`): one iTerm2 window whose title bar reads `↣ Labs [bash]` and whose tab bar
holds two tabs, `⌘1` and `⌘2`. Both tab labels read `↣ admin@Manageds-Virtual-Machine:~`. The tab bar
does not show `Factory` and `Labs`. This matches `count windows` = 1 and `count tabs of window 1` = 2,
and it does not match the case's requirement that the tab bar hold `Factory` and `Labs`.

Cause observed: `tmux list-panes` reports `pane_title=[admin@Manageds-Virtual-Machine:~]` for both
windows; iTerm2 labels the tmux-integration tabs with the pane title, which the pane's shell writes.
The tmux window names stay `Factory` and `Labs`, and the iTerm2 window title carries `Labs`.
The CLI sets no tab title.

The case's own `prefs.json` capture is a second, harness-level gap: see "Harness deviations".

## TC-8.6-02 — PASS

`evidence/tc-8602.out` holds the whole sentence; assertions in `evidence/tc-8602-assertions.txt`:

- `grep -c 'iTerm2 → Settings → General → tmux'` = 1
- `grep -c "Open tmux windows as tabs in the attaching window"` = 1
- `grep -c "Automatically bury the tmux client session after connecting"` = 1
- `grep -c "When attaching, restore windows as: Tabs in the attaching window"` = 1
- `tail -c 80` ends `Quit iTerm2 and open it again, then run: celestia open.`
- `grep -c 'tmux -L celestia -CC attach -d -t factory'` = 0, grep exit 1
- `tc-8602-clients.txt` = one `1`; `tc-8602-windows.txt` = `3`
- `exit=0`

The view opened as a live control client in the same window set where iTerm2 could not be told to make
tabs; the sentence followed the same `OPENED … but` prefix, and no `-d` attach command was printed.

## TC-8.6-03 — PASS

`evidence/tc-8603-assertions.txt`:

- first open: `Opened the Factory view in iTerm2 (Factory and Labs tabs).`, 1 control client, 1 window
- second open: `exit=0`, output is exactly `The Factory view is already open in iTerm2, so nothing new was opened.` (one line)
- `grep -c 'Opened the Factory view'` = 0, grep exit 1
- windows before 1, after 1; clients after = one `1`

## TC-8.6-04 — BLOCKED, harness

The case writes `CFBundleShortVersionString` = `3.5.10` into the installed bundle. The write succeeds
(`plutil -replace` exit 0, `tc-8604-version-edited.txt` = `3.5.10`). macOS then treats the bundle as
altered:

```
/Applications/iTerm.app: invalid Info.plist (plist or signature have been modified)
```

From that moment every Apple event to iTerm2 is refused, with no permission dialog:

```
osascript -e 'tell application "iTerm2" to count windows'
execution error: Not authorized to send Apple events to iTerm. (-1743)
```

`evidence/tc-8604-terminal.log`, `tc-8604-grant.log`, `tc-8604-grant2.log` show the refusal repeating,
including after `tccutil reset AppleEvents com.apple.Terminal`. The CLI's window creation therefore
fails first, and the CLI prints its fallback sentence, not the version sentence:

```
Open the Factory view with: tmux -L celestia -CC attach -d -t factory (29:124: execution error: Not authorized to send Apple events to iTerm. (-1743)).
```

The assertion `This iTerm2 is 3.5.10, older than 3.6` is not reached: grep counts are 0 for all three
sentences. The exit code is `0`, so the "never fails" property holds, but the version branch is not
observable on this guest.

Restore of condition: version back to `3.7.3` (`tc-8604-version-after.txt`), `codesign --verify
/Applications/iTerm.app` exit 0 after the restore. The permission came back as one prompt, which was
approved; see `tc-8604-cleanup.log`.

## Harness deviations, stated for the record

1. **`prefs.json` cannot be produced on this guest.** The case's command
   `defaults export com.googlecode.iterm2 - | plutil -convert json -o - -` fails with
   `<stdin>: invalid object in plist for destination format`. The iTerm2 domain holds two `<data>`
   keys (`CodeReviewSavedPrompts`, `Workgroups`), and the JSON plist format cannot carry binary data.
   `tc-8601-prefs.json` and `tc-8602-prefs.json` therefore hold the error text, 56 bytes each.
   The two values are captured instead with `defaults read` into
   `tc-8601-pref-open-tmux-windows-in.txt` (= `2`), `tc-8601-pref-auto-hide.txt` (= `1`),
   `tc-8602-pref-open-tmux-windows-in.txt` (= `1`), `tc-8602-pref-auto-hide.txt` (= `0`).
2. **AppleScript cannot resolve iTerm2 by name while the app is not running on this guest.**
   `osascript -e 'tell application "iTerm2" to create window with default profile command "…"'` answers
   `syntax error: A class name can’t go after this identifier. (-2740)`, then
   `Can’t get application "iTerm2" (-1728)`. Evidence: `iterm-cold-test.log`, `iterm-launch-test.log`.
   `open -a iTerm` launches the app fine (`iterm-warm-test.log`). Cases 01 and 03 therefore launch
   iTerm2 with `open -a iTerm` and close the plain windows it opens (`tell application "iTerm2" to close
   every window`, count back to 0, `tc-8601-windows-before-cli.txt` = 0) before the CLI runs, so the
   CLI still makes the only window. Cases 02 and 04 already launch iTerm2 themselves.
3. **Quit confirmation.** iTerm2 asks `Quit iTerm2? All sessions will be closed.` and blocks the
   script. `PromptOnQuit = false` was written for the run and deleted at the end
   (`defaults read` says the pair does not exist). `quit-test.log` shows the key suppresses the sheet.
4. **TCC:** Terminal was granted Apple events to iTerm2 (one dialog, approved). Finder was denied, and
   no case needs it.
5. **`name of tab` is not in iTerm2 3.7 AppleScript.** `get name of every tab` answers
   `-1728`; `get variable named …` answers `-1708`. Tab labels are read from the screenshot only
   (`tc-8601-tabtitle-probe.log`).

## Restored state

`evidence/final-state.log` and `evidence/tc-8601-probe-cleanup.log`:

- `OpenTmuxWindowsIn` = 1; `AutoHideTmuxClientSession` absent; `PromptOnQuit` absent
- `/Applications/iTerm.app` `CFBundleShortVersionString` = `3.7.3`; `codesign --verify` exit 0
- no `tmux -L celestia` server left (`tmux: no server running`); no `factory` session
- iTerm2 running again, as at the start of the run

Files: `evidence/` holds the per-case outputs, counts, preference reads, logs, and
`tc-8601-window.png`. Diagnostic scripts and their logs (`warmup.txt`, `quit-test.log`,
`iterm-*.log`, `tc-8601-tabtitle-probe.*`) are kept beside the case evidence.

## Tab label diagnosis

Question settled: why does iTerm2 label the two tmux tabs `↣ admin@Manageds-Virtual-Machine:~` while
`tmux list-windows` reports `Factory` and `Labs`? All experiments ran in a GUI Terminal with
`tmux -L celestia`, iTerm2 3.7.3, and the pair `OpenTmuxWindowsIn = 2`,
`AutoHideTmuxClientSession = true`. Every change was restored; see "Restored state (diagnosis)".

### What decides the label

iTerm2 renders a tmux tab title in this order:

1. **If tmux `set-titles` is on**, iTerm2 titles the tab from tmux's `set-titles-string` format.
   The iTerm2 binary carries `show-options -v -g set-titles`, `set-titles-string` and the string
   `tmux not new enough to use set-titles`, so it reads the pair from the server it attaches to.
2. **If `set-titles` is off**, the tab keeps iTerm2's own session name for the attaching shell. That
   name is `user@host:path` of the session iTerm2 starts for the `-CC` client, here
   `admin@Manageds-Virtual-Machine:~`. The tmux window name never enters the tab in this path; it
   only enters the window title bar (`↣ Labs [bash]`).

The prefix `↣ ` is iTerm2's `tmuxTitlePrefix` (`↣ `), not tmux output.

Evidence, tab titles read with `osascript -e 'get title of tab N of window 1'`:

| State | tmux window name | tmux pane title | iTerm2 tab title |
| --- | --- | --- | --- |
| `set-titles` off (guest state) | `Factory` | `admin@Manageds-Virtual-Machine:~` | `↣ admin@Manageds-Virtual-Machine:~` (`tc-8601-exp-A1-observe.txt`, `exp-A2`) |
| `set-titles` off, panes on `sleep`, window names `Alpha`/`Beta` | `Alpha` | `Manageds-Virtual-Machine.local` | `↣ admin@Manageds-Virtual-Machine:~` (`exp-D`) |
| `set-titles` off, window `Gamma` whose pane sent `OSC 0 Zulu` before attach | `Gamma` | `Zulu` | `↣ admin@Manageds-Virtual-Machine:~` (`exp-E`) |
| `set-titles` off, pane respawned with `OSC 0 Live` while attached | `Gamma` | `Live` | `↣ admin@Manageds-Virtual-Machine:~` (`exp-F`) |
| `set-titles on`, `set-titles-string '#{window_name}'` | `Gamma` | `Outer` | `↣ Gamma` (`exp-I`) |
| `set-titles on`, `set-titles-string '#{pane_title}'` | `Gamma` | `Outer` | `↣ Outer` (`exp-J`) |

The label therefore does not come from the shell title as an OSC escape reaching iTerm2 through the
pane; that path changes the tab only when tmux is told to publish a title. The decider is the tmux
`set-titles` pair.

### Rename policy does not fix it

`tc-8601-exp-A2-observe.txt`: with `set -w -t factory automatic-rename off` (both windows) and
`set -wg allow-rename off`, detach and re-attach gave the same tabs, before and after:

```
before: tab 1 = ↣ admin@Manageds-Virtual-Machine:~   tab 2 = ↣ admin@Manageds-Virtual-Machine:~
after : tab 1 = ↣ admin@Manageds-Virtual-Machine:~   tab 2 = ↣ admin@Manageds-Virtual-Machine:~
```

`allow-rename` and `automatic-rename` govern the tmux window name. The tab never reads that name.

### iTerm2 preferences

`tc-8601-exp-A1-prefs-title-tab.txt`, `exp-G`: no preference in `com.googlecode.iterm2` changes this
path. The domain holds no tab-title key (`TabsShowTabTitleInWindowTitle` absent); the two profiles
(`Default`, `tmux`) carry only `Sync Title = False`; `Title`/`Tab` matches are the interpolated-string
catalogs (`tmuxPaneTitle`, `tab.tmuxWindowName`), not a setting. `PromptOnQuit`, `OpenTmuxWindowsIn`,
`AutoHideTmuxClientSession` are the only keys touched by this run, and all are restored.

### Can the product set it?

Yes. The Factory owns the tmux server `tmux -L celestia`, so the fix is two options on that server
before the view attaches:

```
tmux -L celestia set -g set-titles on
tmux -L celestia set -g set-titles-string '#{window_name}'
```

`runtime/celestia/shared/api/impl/tmux_cli_api.py:99` already writes a server-side window option:

```
self._tmux("set-option", "-w", "-t", target, "automatic-rename", "off")
```

so the same file already has the shape for this. Scope is safe: `set-titles` only affects terminals
attached to the private `celestia` socket, and it changes the *window* title too (observed:
`↣ Manageds-Virtual-Machine.local [bash]` in `exp-J`), so the window title must be accepted as the
same string. It is not a User preference, and no iTerm2 setting provides it.

### Recommendation

**Product fix**, in two parts:

1. Set `set-titles on` and `set-titles-string '#{window_name}'` on the `celestia` server when the
   session is created or before `open_view` attaches, so both tabs and the window are named from the
   tmux window names. `open_view` keeps its sentence unchanged.
2. Nothing in the CLI can set an iTerm2 tab title, so this is the only lever; the alternative is a
   case fix, which would drop the Story's "named `Factory` and `Labs`" clause to "two tabs of one
   window", and that contradicts the acceptance criterion.

Record as an environment fact in the case: iTerm2 tab labels for `-CC` tabs come from tmux
`set-titles-string`; with `set-titles` off they are the attaching shell's `user@host:path`.

### Restored state (diagnosis)

`tc-8601-diag-cleanup.log`: `OpenTmuxWindowsIn` = 1, `AutoHideTmuxClientSession` absent,
`PromptOnQuit` absent; `tmux -L celestia` server killed; three probe sessions (`factory`, `probe`,
`osc`) gone; `set-titles` back to `off` and `set-titles-string` back to its default
`#S:#I:#W - "#T" #{session_alerts}`; bundle `3.7.3` and `codesign --verify` exit 0; iTerm2 running
with no windows.
