# Edge cases — Story 8.6, round 2

Lens: Edge Cases Hunter. Target: `git diff cde9232..d0b14ef` on `feat/8-6-one-window-two-tabs`
(head `d0b14ef`, "fix(view): read the tab settings before deciding the view exists"), context
`ad65b78..d0b14ef`. Inputs: `review-edge-cases-8-6-r1.md`, `triage-8-6-r1.md`,
`report-build-8-6-r2.md`. Story 8.6 criteria 1-4 (`epics.md:2158-2169`, FR-45), D26
(`designs/README.md:237`).

Method: read the diff and every file it reaches (`iterm_view.py`, `macos_iterm_api.py`,
`tmux_cli_api.py`, `tmux_tabs.py`, `cli_app.py:419-437`, the four UAT cases and the plan rows), then
probed the real code without editing it.

Evidence, host, read-only:

- `open_view` driven with fakes over the matrix {READY, NOT_SET, NO_SETTING, unknown} x
  {attached, not attached}, plus the open-failure and session-missing paths.
- `_mode` / `_flag` over 17 corner values, and a `plistlib` round trip of `-float 2`.
- tmux 3.6b on a throwaway socket: `list-clients -t factory` with no clients prints nothing, exit 0;
  with a client attached to `other` it prints nothing while `-t other` prints `0`; a missing session
  answers `can't find session: nosuch`, exit 1, empty stdout. All sockets killed.
- The three touched test modules: `81 passed`.

## Answers to the questions asked

| Question | Answer |
| --- | --- |
| Does `except Exception` on the plist parse hide a bug that leaves the User on the wrong sentence for ever? | At `macos_iterm_api.py:85` no: the guard wraps one `plistlib.loads` call, so only parse faults reach it. The narrower set is nameable: `(plistlib.InvalidFileException, xml.parsers.expat.ExpatError, ValueError, TypeError, OverflowError)`. The harmful blanket is the second one, `iterm_view.py:86` — F1. |
| Is the advice now printed twice? | No. `_after` is called once per return path and `cli_app.py:450` writes the summary once. Measured: every non-READY sentence holds `Quit iTerm2` and `celestia open` exactly once. |
| Is it printed on a path where the view was never opened? | No path prints it with no view present: session-missing (`:54-56`) and failed open (`:63-65`) return before it. The attached path has a view but this call opens nothing — and now writes the Labs window, so its own first sentence is false (F2). |
| `view_attached` with zero clients, one attaching? | `False`. Measured: `list-clients -t factory` with no client prints nothing and exits 0, so the loop finds no `1`. The gap is real: `open_window` returns when osascript returns, and the control client still has to start `sh -lc` and connect, so `celestia open` run in that gap opens a second window (F6). |
| `view_attached` with a client on another session of the same server? | `False`, correctly. Measured: `-t factory` prints nothing while `-t other` prints the client's `0`. R5's scoping holds. |
| Is R6's tail true when the CLI is `celestia start`, and does it contradict the Labs placeholder? | True. `celestia open` is its own command (`cli_app.py:115,419-420`), needs no runner, and reopens the view, so the tail holds for both entry points. It does not contradict `TABS_UNSUPPORTED` either. The false statement on that path is R3's: `ALREADY_ATTACHED` says "nothing new was opened" after the Labs window may have been created (F2). |
| The `"2"` acceptance: `"2.0"`, `" 2"`, `true`? | `"2"` → 2. `"2.0"`, `" 2"`, `"2 "`, `"02"` → `None`, and `-float 2` round-trips as float `2.0` → `None` (F4). `true` → `None`, which is right: `integerForKey:` reads a boolean as 1, not 2, so the advice is correct. |
| Do the edited cases still assert the old tail? | No. `TC-8.6-02:80-83`, `TC-8.6-04:87-90` and the two plan rows check the new tail and the absent `-d` command. `TC-8.6-03` owes a different debt: its own window count cannot pass (F3). |

## Findings

Highest: F2 and F3. F2 is a sentence that is now false on the path the round fixed. F3 is a case that
cannot pass on a correct product.

1. **F1 · medium** — `runtime/celestia/shared/transports/cli/iterm_view.py:86`:
   `except Exception` wraps the whole `iterm.tmux_settings()` call, not one library parse. Since
   `_preferences` is now total, the only raise left at that seam is a defect (a renamed attribute, a
   wrong constructor argument), and it becomes an all-`None` reading: state `NOT_SET`, so every
   `celestia open` prints "iTerm2 will not show Factory and Labs as two tabs yet" to a User whose pair
   is already right, for ever, with nothing in the log — while `cli_app.py:445` would have printed a
   traceback and `CF999`. Fix: name the faults
   `except (OSError, subprocess.SubprocessError, plistlib.InvalidFileException, xml.parsers.expat.ExpatError, ValueError)`,
   or drop this wrapper now that `_preferences` cannot raise.
2. **F2 · medium** — `runtime/celestia/shared/transports/cli/iterm_view.py:60-62`:
   `tmux.open_placeholder(LABS_TAB, …)` now runs before the attached check, and `ALREADY_ATTACHED` says
   "so nothing new was opened." When the Labs window is missing (a view attached by hand — the case R3
   exists for) the call creates it, and the attached control client shows it as a new tab, or a new
   window when the pair is off. Fix: have `open_placeholder` answer whether it created the window and
   append "The Labs tab was added." — or say "nothing new is attached".
3. **F3 · medium** — `tests/uat/testcases/TC-8.6-03-a-second-open-opens-nothing.md:47,53,60`:
   the Given adds `open -a iTerm`, which leaves one plain window before `celestia open` runs; that open
   adds the view window, so `tc-8603-windows-before.txt` prints `2` and the assertion "prints `1`" fails
   on a correct product (round 1 measured the same effect in `TC-8.6-02`/`-04`, F10). Fix: delete
   `open -a iTerm` (`osascript` launches iTerm2 with the new prefs), or write the count before the first
   open and require `before + 1`.
4. **F4 · medium** — `runtime/celestia/shared/api/impl/macos_iterm_api.py:119`:
   `if value == "2"` accepts one spelling only. `defaults write com.googlecode.iterm2
   OpenTmuxWindowsIn -float 2` stores `<real>2.0</real>` and answers `None`, and so does a string
   `"2.0"` or `" 2"`; iTerm2 reads the key through `integerForKey:`, which honours 2.0. This is R4's
   defect one spelling wider. Fix: accept a numeric string (`value.strip()` digits or a `float` that is
   `is_integer()`) and answer its `int`.
5. **F5 · low** — `runtime/celestia/shared/api/impl/macos_iterm_api.py:124-126`:
   `_flag` reads only a `bool`, so `defaults write … AutoHideTmuxClientSession -int 1` (integer 1) or a
   string `"YES"` reads as unknown and the pair advice prints for a setting iTerm2's `boolForKey:`
   honours. Fix: accept `0`/`1` and `"true"`/`"yes"`/`"1"` alongside the booleans.
6. **F6 · low** — `runtime/celestia/shared/api/impl/tmux_cli_api.py:143`:
   a live control-mode client of `factory` that is not iTerm2 is still the view, and the CLI's own
   fallback sentence (`iterm_view.py:56`, `:65`) tells the User to run `tmux -L celestia -CC attach -d -t
   factory`; a User who runs it in Terminal makes the next `celestia open` answer "already open in
   iTerm2" and open nothing. R5 covered a stale client, not this live one. Fix: also require the
   session's `Factory` and `Labs` windows (`_has_window`) before answering attached.
7. **F7 · low** — `runtime/celestia/shared/transports/cli/iterm_view.py:61` with
   `tmux_cli_api.py:143`: between `open_window` returning and the control client connecting (a login
   shell, not milliseconds — `TC-8.6-03:50-51` has to poll for it) `view_attached` answers `False`, so a
   second `celestia open` in that gap opens a second window. Fix: none cheap; record the gap beside
   `ITERM_VIEW_SESSION_WAIT` or re-check the client list once before `open_window`.
8. **F8 · low** — `runtime/celestia/shared/transports/cli/iterm_view.py:51-52`: "The iTerm2 tmux
   settings are read on every path" and "A view already attached is left alone" are both false now —
   `:54-56` returns before the read, and `:60` writes a placeholder on the attached path. Fix: say "on
   every path that opens or reports a view" and "no second window is opened".
9. **F9 · low** — `.ai-aftifacts/implementation-artifacts/spec-8-6-one-window-two-tabs.md:53-67`:
   the "Exact new sentences" block still holds the old `TABS_NOT_SET` with `f"Then run: {ATTACH_COMMAND}."`,
   `TABS_UNSUPPORTED` at "3.7", and an `ALREADY_ATTACHED` that names no action. The artifact no longer
   records the shipped contract, and P6 still says advice follows `open_window` only. Fix: paste the
   shipped constants and update P6.
10. **F10 · low** — `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md:27-33`: still no "the
    checkout carries this Story" precondition (round 1 F8), and the case was edited this round. A stale
    guest checkout fails on the `3.6` grep and names no cause. Fix: add the
    `grep -c "TABS_UNSUPPORTED" … prints 2` precondition.

## Deletion check

The diff removes the bare `ALREADY_ATTACHED` return, the two overloaded `TABS_*` sentences' opening
clause, and the inline `isinstance` pair in `tmux_settings`. Every contract those carried is
re-established elsewhere, except the truth of "nothing new was opened" (F2) and the plain reading of
the advice on an attached view (intended by R2). No orphaned reference: both `open_view` call sites
(`cli_app.py:420,437`) go through the same function, and `ItermApi` keeps one implementer plus the
fakes.

## Not verified

- F3 rests on round 1's measured claim that `open -a iTerm` leaves one window (its F10). Not re-measured:
  the VM stayed off and the host's iTerm2 is the User's own.
- F4 and F5 assume iTerm2 honours `<real>2</real>` through `integerForKey:` and `1` through
  `boolForKey:`. Inferred from the key types, not measured in the guest.
- F6's live `-CC` client in a terminal was not exercised; only `client_control_mode` on a normal client
  and the session scoping were measured.
- No UAT case ran in this round. Gates were not re-run whole; the three touched modules pass (`81`).
