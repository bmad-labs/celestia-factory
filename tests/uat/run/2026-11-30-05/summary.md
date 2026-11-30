# UAT run 2026-11-30-05 — Story 8.6, second run

Host: VM `factory-lab`, booted with `tart-box gui` (a visible screen was needed).
Guest Terminal ran the case blocks from `/tmp/case-8-6-01.sh` and `/tmp/case-8-6-04.sh`.
Product tree: `/Users/admin/uat/celestia-factory-test`, `origin/main` = `3d30dbd`.

## Verdicts

| Case | Verdict |
| --- | --- |
| TC-8.6-01 | PASS |
| TC-8.6-04 | PASS, with one counting note (below) |

## TC-8.6-01 — two tabs in one window

- `tc-8601.exit` = `exit=0`; `tc-8601.out` = `Opened the Factory view in iTerm2 (Factory and Labs tabs).`
- `tc-8601-windows.txt` = `1`; `tc-8601-tabs.txt` = `2`.
- `tc-8601-names.txt` = `Factory`, `Labs`; `tc-8601-set-titles.txt` = `set-titles on`; `tc-8601-set-titles-string.txt` = `set-titles-string "#{window_name}"`.
- Tab titles read from iTerm2: tab 1 = `↣ Factory`, tab 2 = `↣ Labs`. The `↣ ` glyph is tmux's own prefix in the label; the window name follows it.
- Control client: `tc-8601-clients.txt` = `1`.
- Screenshot `evidence/tc-8601-window.png` shows one iTerm2 window, one tab bar, two tabs labelled `↣ Factory` (front) and `↣ Labs`. This matches `tc-8601-windows.txt` `1`, `tc-8601-tabs.txt` `2`, and `set-titles-string "#{window_name}"`.

## TC-8.6-04 — iTerm2 without the tab rows

- `tc-8604.exit` = `exit=0`.
- Shim answered `3.5.10` (`tc-8604-shim-version.txt`); the bundle read `3.7.3` before (`tc-8604-version-before.txt`) and `3.7.3` after (`tc-8604-version-after.txt`); `codesign --verify /Applications/iTerm.app` exits `0`.
- `tc-8604.out` holds all three sentences once (`grep -c` = 1 each): `This iTerm2 is 3.5.10, older than 3.6`, `Update iTerm2 to 3.6 or later`, `move the Factory and Labs windows into one window by hand`.
- `head -c 39` = `Opened the Factory view in iTerm2. This`; `tail -c 80` ends `Quit iTerm2 and open it again, then run: celestia open.`
- No `-d` attach line: `grep -c 'tmux -L celestia -CC attach -d -t factory'` = `0`, grep exits `1`.
- View opened: `tc-8604-clients.txt` = `1`; `tc-8604-windows.txt` = `3` (one plain window from `open -a iTerm`, plus one window per tmux window, because `OpenTmuxWindowsIn` was `1`).
- **Counting note.** `tc-8604-shim-count.txt` reads `2`, and the case's verify line says `1`. The case's own Given block makes the first hit: it truncates `$SHIM_LOG`, then runs `PATH="$SHIM_DIR:$PATH" plutil …` for `tc-8604-shim-version.txt`, which appends one line. The CLI adds the second line. `tc-8604-shim-hits.txt` holds two `3.5.10` lines. The CLI read through the shim is proven outside the count: the sentence names `3.5.10` while the bundle reads `3.7.3`. This is a case-file counting defect, not a product defect.

## Harness note

`osascript -e 'tell application "iTerm2" to quit'` blocks on iTerm2's own prompt `Quit iTerm2? All sessions will be closed.` while sessions are open, and answers `-128 User canceled` when the prompt is left alone. Both cases' cleanup was therefore run by hand after the case block, and the prompt was answered `OK` through `cua-vm` on the dialog. A case that relies on the quit line inside its own script will hang for as long as the prompt waits.

## Restored state

- Shim directory removed: `tests/uat/run/2026-11-30-05/shim` is gone.
- iTerm2 preference pair back at the measured state: `OpenTmuxWindowsIn` = `1`, `AutoHideTmuxClientSession` absent.
- tmux server `-L celestia` stopped, so `set-titles` and `set-titles-string` are back at their stock defaults.
- Bundle untouched: `3.7.3`, signature valid.
- Run folder `2026-11-30-04` not touched.
