# UAT run 2026-11-30-06 — Story 8.6, third run (TC-8.6-04 only)

Host: VM `factory-lab`, booted with a visible screen and left running by the leader.
Guest Terminal ran `/tmp/case-8-6-04.sh` through `open -a Terminal`, started 06:52 UTC.
Case run: `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md`, sha256 `cb51eb15…97720b`,
identical to the guest checkout copy (md5 `25c72d05bf84a12d425b3d8671557e80` on both).
The six bash blocks were extracted verbatim from that file; the script adds only the exports, a console
tee and a post-run state check. Product tree: `/Users/admin/uat/celestia-factory-test`, `origin/main` = `3d30dbd`.

## Verdict

| Case | Verdict |
| --- | --- |
| TC-8.6-04 | PASS |

## Evidence, one line per assertion

- Shim answered `3.5.10` (`tc-8604-shim-version.txt`); installed bundle read `3.7.3` before
  (`tc-8604-version-before.txt`); hit log cleared to `0` (`tc-8604-shim-log-reset.txt`).
- `OpenTmuxWindowsIn` = `1` after the quit-and-reopen (`tc-8604-pref-open-tmux-windows-in.txt`).
- `tc-8604-clients-before.txt` is empty, so `wc -l` = `0`: no client attached before the run.
- `tc-8604.exit` = `exit=0`, stderr empty (`tc-8604.err`).
- **Shim count = `1`** (`tc-8604-shim-count.txt`), one line in `tc-8604-shim-hits.txt`. The reset makes the
  count measure the CLI's own read; this closes the `2` seen in run `2026-11-30-05`.
- The sentence holds each phrase once: `grep -c` = `1` for `This iTerm2 is 3.5.10, older than 3.6`,
  `Update iTerm2 to 3.6 or later`, and `move the Factory and Labs windows into one window by hand`.
- `head -c 39` = `Opened the Factory view in iTerm2. This`; `tail -c 80` ends
  `Quit iTerm2 and open it again, then run: celestia open.`
- No `-d` attach line: `grep -c 'tmux -L celestia -CC attach -d -t factory'` = `0`, grep exits `1`.
- The view opened anyway: `tc-8604-clients.txt` = one `1`; `tc-8604-windows.txt` = `3`
  (one plain window from `open -a iTerm`, plus one window per tmux window under `OpenTmuxWindowsIn` `1`).

## The shim was the `plutil` the CLI used

- `shared/api/impl/macos_iterm_api.py:99` invokes the bare name:
  `["plutil", "-extract", SHORT_VERSION_KEY, "raw", "-o", "-", str(bundle_plist)]`, so the call resolves on
  `PATH`, which the When block set to `$SHIM_DIR:$PATH`.
- `tc-8604-shim-resolution.txt` records the same resolution on a throwaway shim: `command -v plutil`
  printed `/tmp/probe-shim901/plutil`, and `/usr/bin/plutil` once the probe directory was removed.
- The run's own shim answered the CLI after the reset (`tc-8604-shim-hits.txt`, one `3.5.10`), while the
  bundle still read `3.7.3`: the `3.5.10` in the sentence can come only from the shim.

## Restored state

- Shim directory gone: `tc-8604-shim-after.txt` = `shim dir gone`; `command -v plutil` prints
  `/usr/bin/plutil` (`tc-8604-plutil-after.txt`).
- Bundle untouched: `tc-8604-version-after.txt` = `3.7.3`; `codesign --verify /Applications/iTerm.app`
  exits `0` (`tc-8604-codesign.txt`).
- Prefs back at the guest's measured state: `OpenTmuxWindowsIn` = `1`; `AutoHideTmuxClientSession` absent
  (`tc-8604-pref-after-autohide.txt`).
- tmux server `-L celestia` is stopped (`no server running`), so `set-titles` and `set-titles-string`
  are back at the stock defaults; the `factory` session is gone.
- iTerm2 has quit.

## Harness note

As in run 05, `osascript … quit` in the Cleanup block opened iTerm2's alert
`Quit iTerm2? All sessions will be closed.` and blocked the last two cleanup lines. The alert was
window `358` of pid `13076`, not listed as a top-level window; `cua-vm` pressed its `OK` button. The
block then finished, and `DONE` was written at 06:53:46 UTC. A case whose script relies on that quit
line blocks until the alert is answered.
