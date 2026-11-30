# Verify report — Story 8.6, tab-label fix and UAT follow-up

Branch `feat/8-6-one-window-two-tabs`, head `1da4c7c` (`fix(view): name the iTerm2 tabs after the tmux
windows`). Source: live run `tests/uat/run/2026-11-30-04/` and its `## Tab label diagnosis`.

Commands ran in `/tmp/verify-8-6-tabs` (`1da4c7c`). The shared tree was not switched and no product file
was edited.

## 1. Gates at `1da4c7c`

| Gate | Command | Result | Exit |
| --- | --- | --- | --- |
| Format | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1136 files already formatted` | 0 |
| Lint | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| Unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5982 passed in 352.68s (0:05:52)` | 0 |
| Installer | `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` | 0 |

5,982 is the brief's baseline: 5,979 plus the two `tmux_cli_api` tests and the refusal test.

## 2. Mutations

### (a) Drop the `name_tabs_after_windows` call from the open path

`iterm_view.py`: `_name_tabs(tmux)` removed.

```text
E        +  where 0 = <celestia.shared.transports.cli.test_iterm_view.FakeTmux object at 0x109fad8d0>.named

FAILED …test_iterm_view.py::test_should_open_one_window_when_the_two_tab_settings_are_set
FAILED …test_iterm_view.py::test_should_say_the_view_is_already_there_when_a_view_is_attached
FAILED …test_iterm_view.py::test_should_open_the_view_when_the_tab_title_option_is_refused
3 failed, 18 passed in 0.04s
```

RED on the open path, the attached path and the refusal path.

### (b) Drop the second `set-option`

`tmux_cli_api.py`: the `set-titles-string '#{window_name}'` call removed.

```text
E        +  where 1 = len([[... , 'set-option', '-g', 'set-titles', ...]])

FAILED …test_tmux_cli_api.py::test_should_set_both_tab_title_options_on_the_private_server
FAILED …test_tmux_cli_api.py::test_should_answer_nothing_when_tmux_refuses_a_tab_title_option
2 failed, 42 passed in 15.55s
```

RED on both the exact-argv test and the two-call count.

### (c) Let a refusal fail the view

`iterm_view.py`: the `try`/`except` in `_name_tabs` replaced by a bare call.

```text
        if self.name_error is not None:
>           raise self.name_error
E           celestia.utils.factory_error.FactoryError: tmux set-option failed

FAILED …test_iterm_view.py::test_should_open_the_view_when_the_tab_title_option_is_refused
1 failed, 20 passed in 15.49s
```

RED. Each file was restored with `git checkout --`, `__pycache__` cleared, and `git status --porcelain`
printed nothing after each restore.

## 3. AC 1 — the live proof and the pin

The run measured the decider: a `-CC` tab follows tmux `set-titles-string` only when `set-titles` is on;
with it off the tab keeps iTerm2's own `user@host:path` (`summary.md:154-179`, `exp-I` vs `exp-A1`). The
fix sets the pair on the private `celestia` server.

| What | Where | Evidence |
| --- | --- | --- |
| Both options are written, exact argv | `shared/api/impl/tmux_cli_api.py:146` `name_tabs_after_windows`; pinned at `shared/api/impl/test_tmux_cli_api.py:405` | asserts `set-option -g set-titles on` then `set-option -g set-titles-string #{window_name}`, in that order |
| A refusal is ignored | `:420` | a non-zero tmux answer returns `None` after both calls, nothing raises |
| The call sits before the attach | `shared/transports/cli/iterm_view.py:61` `_name_tabs(tmux)`, above `view_attached()` (`:62`) and `open_window` (`:66`) | both iTerm2 paths run it: the open path at `test_iterm_view.py:92`, the attached path at `:117`, each `named == 1` |
| The path that never reaches iTerm2 skips it | `:284` | the never-comes-up test asserts `named == 0` |
| A refused option still opens the view | `test_iterm_view.py:299` | `OPENED` sentence, `named == 1`, one `open_window` |

So AC 1 now has its unit pin (the two options, on both iTerm2 paths, before the attach) plus the live
measurement from the diagnosis that those two options produce the tab labels `Factory` and `Labs`. The
pixel assertion itself stays in `TC-8.6-01`.

## 4. Case edits

### TC-8.6-01

| Change | Why |
| --- | --- |
| Host line records the measured fact: a `-CC` tab follows tmux `set-titles-string` when `set-titles` is on, else the attaching shell's `user@host:path`; the assertion is on iTerm2's tab title, not the shell's | the run's `## Tab label diagnosis` |
| New Given evidence `tc-8601-set-titles-before.txt`; the Given asserts `set-titles off` before the CLI | the fix must be observable: it has to be the CLI that turns it on |
| New When evidence `tc-8601-set-titles.txt` and `tc-8601-set-titles-string.txt`; new Then asserts `set-titles on` and `set-titles-string "#{window_name}"` | the tab titles still asserted, now with the mechanical proof underneath the screenshot |
| Screenshot Then kept, and it now matches against the two option files as well | the pixel proof stays |
| `defaults export … \| plutil -convert json` replaced by two `defaults read` calls | run deviation 1: the iTerm2 domain holds binary keys, so the JSON conversion fails (`<stdin>: invalid object in plist`) |
| `open -a iTerm`, then `close every window`, with `tc-8601-windows-before-cli.txt` asserted `0` | run deviation 2: AppleScript cannot launch a cold iTerm2 on the guest (`-2740`, then `-1728`); this is my earlier T1 edit being corrected for the measured guest |
| Cleanup resets `set-titles off` and the stock `set-titles-string` | the case makes the product change a server option, so it restores it |

### TC-8.6-02

`defaults export … | plutil -convert json` replaced by two `defaults read` calls (run deviation 1); cleanup
resets the two server options. Everything else unchanged; it passed on the live run.

### TC-8.6-03

`open -a iTerm` and `close every window` restored to the Given (run deviation 2, my earlier T1 removal);
Host line records it; cleanup resets the two server options. It passed on the live run.

### TC-8.6-04 — option (a), the `plutil` shim

Chosen over (b) because the shim proves the real branch: the CLI's own `_version` call runs, resolves
`plutil` through `PATH`, gets `3.5.10`, and feeds the real `tmux_tabs_state`, so the sentence under test
is produced by product code. Option (b) would leave AC 4 with unit tests only, and the run already proved
a bundle rewrite is refused (`invalid Info.plist (plist or signature have been modified)`, then
`-1743 Not authorized` on every Apple event).

| Change | Detail |
| --- | --- |
| Shim | `$SHIM_DIR/plutil` answers `3.5.10` for `-extract CFBundleShortVersionString raw`, logs the hit to `$SHIM_LOG`, and `exec /usr/bin/plutil "$@"` otherwise |
| Scope | `PATH="$SHIM_DIR:$PATH"` in the When block only; `SHIM_DIR` and `SHIM_LOG` live under `$RUN_DIR` |
| Proof the shim was used | `tc-8604-shim-count.txt` = `1` |
| Proof the bundle was not touched | `/usr/bin/plutil` reads `3.7.3` before and after; the precondition checks `command -v plutil` is `/usr/bin/plutil`; the cleanup also asks the summary for `codesign --verify` exit 0 |
| Restore | `rm -rf "$SHIM_DIR"`, bundle version after, pair `1` + auto-hide absent, two server options at default, session killed |

Host check of the mechanism, run in `/tmp/verify-8-6-tabs/shim-test` (not the guest):

```text
$ PATH=shim-test:$PATH plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist
3.5.10
$ PATH=shim-test:$PATH plutil -extract CFBundleIdentifier raw -o - /Applications/iTerm.app/Contents/Info.plist
com.googlecode.iterm2
$ /usr/bin/plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist
3.6.10
$ PATH=shim-test:$PATH python -c "…MacosItermApi().tmux_settings()"
ItermTmuxSettings(version='3.5.10', open_tmux_windows_in=0, auto_hide_client_session=False)
$ … tmux_tabs_state(that) 
no-setting
```

The real read and the real rule take the `NO_SETTING` branch with the shim in place, and delegation keeps
every other `plutil` call working.

### Case checks after the edits

| Check | Command | Result |
| --- | --- | --- |
| GWT hard break | `grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.6-*.md \| grep -v '  $'` | no output (exit 1) |
| Machine path | `grep -rn '/Users/\|/home/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| `kill-server` / `send-keys` | `grep -n 'kill-server\|send-keys' …` | no output (exit 1) |
| Stale `prefs.json` command | `grep -n 'prefs.json\|plutil -convert json' …` | no output (exit 1) |
| Cleanup present | `grep -c '^\*\*Cleanup\*\*:' …` | `1, 1, 1, 1` |
| Every block parses | `bash -n` on each ```` ```bash ```` block | `blocks=20 failures=0`, exit 0 |

`tests/uat/test-plan.md`: the `TC-8.6-01` row now names the two server options and the tab labels; the
`TC-8.6-04` row now describes the shim and the untouched bundle instead of the bundle rewrite.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No design edit | `git diff --name-only ad65b78 1da4c7c` — only `runtime/celestia/**` and `tests/uat/**` under the branch; no `designs/` path | PASS |
| No config key | no `runtime/config/` path and no `factory.toml` change | PASS |
| No error code | `git diff ad65b78 1da4c7c \| grep '^+.*CF[0-9]{3}'` — no match | PASS |
| `plutil` only in `api/impl` | `grep -rln plutil runtime/celestia \| grep -v /api/impl/ \| grep -v test_` — no match | PASS |
| No `subprocess` in the transport | `grep -n subprocess runtime/celestia/shared/transports/cli/iterm_view.py` — no match; `_name_tabs` catches `OSError, FactoryError` only | PASS |
| No `subprocess` in `shared/domain/` | `grep -rn subprocess runtime/celestia/shared/domain \| grep -v test_` — no match | PASS |
| `AGENTS.md` not in any branch commit | `git log --name-only ad65b78..1da4c7c \| grep -c '^AGENTS.md$'` → `0` | PASS |

The `subprocess` deviation from the last report is closed: `1da4c7c` carries no `import subprocess` in the
transport, and the new `_name_tabs` guard names only the two faults an `ItermApi`/`TmuxApi` can raise.

## 6. Verdict

**PASS.**

Gates match the baseline (5,982 pytest, 36 node, format and lint clean). All three mutations die. AC 1's
fix is pinned in both options, on both iTerm2 paths, before the attach, and its refusal path still opens
the view; the diagnosis supplies the live measurement that those options produce the `Factory` and `Labs`
tab labels. The cases now record the guest's measured environment (tab label source, cold-start
AppleScript failure, binary prefs keys) and `TC-8.6-04` runs the real version branch through a `plutil`
shim instead of rewriting the signed bundle. Both greps and `bash -n` on all 20 blocks pass.

## 7. What remains unrun

| Item | Why |
| --- | --- |
| `TC-8.6-01` with its new tab-title assertions | needs `factory-lab` with the window up; the previous run's FAIL is what this case edit answers |
| `TC-8.6-02` after the prefs-evidence edit | needs the guest; its live run passed, the edit only replaces a failing capture command |
| `TC-8.6-03` after the Given edit | needs the guest; its live run passed, the edit restores the measured cold-start recipe |
| `TC-8.6-04` on the shim path | needs the guest; the shim proves the branch on the host, but the case's own run is unrun |
| The `cua-vm` screenshot of two tabs labelled `Factory` and `Labs` | screen fact; the assertion is in `TC-8.6-01` |
| `codesign --verify /Applications/iTerm.app` after the case | needs the guest; the case asks the summary to record it |
