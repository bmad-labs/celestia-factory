# Story 8.6 — The court opens as one window with two tabs

Source: `.ai-aftifacts/planning-artifacts/epics.md:2150-2169`. Requirement: FR-45 (`epics.md:105`).
Defect: D7 of run `2026-11-10-04` (two iTerm2 windows on the guest). Commit base `6b6cbd4`.

As the User,
I want the Factory and Labs windows in one iTerm2 window as two tabs,
So that the court is one place on my screen (FR-45).

**Acceptance Criteria:**

| # | Given | Then | Lines |
| --- | --- | --- | --- |
| 1 | iTerm2 3.7.x with the tmux integration | When `celestia open` runs, the session's two windows appear as two tabs in one window, named `Factory` and `Labs` | `epics.md:2158-2160` |
| 2 | iTerm2 cannot be told to do it | the CLI prints the exact setting path, still opens the view, and exits 0 | `epics.md:2162-2163` |
| 3 | a view is already attached | nothing new opens, and the command says the view is already there | `epics.md:2165-2166` |
| 4 | an iTerm2 version without the feature | the command still opens the view and names the manual step, and never fails | `epics.md:2168-2169` |

The CLI never writes an iTerm2 setting (`epic-8-context.md:335`). It reads two settings and prints advice.
No new config key and no new error code. Every path exits 0 (`designs/README.md:237`, D26).

## Implementation Notes

### What the code does today (confirmed)

- `runtime/celestia/shared/transports/cli/iterm_view.py:20-41` `open_view` waits for the session, then
  `tmux.view_attached()` (`:35`) returns `OPENED` (`:15`) and tells the User it opened a view that it did not
  open. Nothing reads `OpenTmuxWindowsIn` or `AutoHideTmuxClientSession`.
- `runtime/celestia/shared/api/impl/macos_iterm_api.py:20-45` `open_window` runs one `osascript` and answers a
  reason or `None`.
- `runtime/celestia/shared/domain/apis/iterm_api.py:4-12` declares `open_window` only.
- `runtime/celestia/shared/domain/apis/tmux_api.py:25-27` `view_attached`; `shared/api/impl/tmux_cli_api.py:135-138`
  answers it from `list-clients`.
- `runtime/celestia/shared/domain/rules/tmux_tabs.py:9-15` holds `FACTORY_TAB`, `LABS_TAB`, `tab_of`.
- Guest facts (measured): iTerm2 3.7.3; `OpenTmuxWindowsIn = 1`; `AutoHideTmuxClientSession` unset. Criterion 2's
  state exists on the VM today with no setup.

### Decisions this Story adds

| # | Decision | Evidence |
| --- | --- | --- |
| P1 | The read lives in `ItermApi` (`tmux_settings()`), implemented by `MacosItermApi`; `shared/transports/` keeps no process call and `shared/domain/` stays standard-library only | AGENTS §8; `designs/01-project-structure/README.md` layer rules (D18); `epic-8-context.md:312-313` |
| P2 | The version comes from the app bundle, `plutil -extract CFBundleShortVersionString raw -o - <app>/Contents/Info.plist`, not from AppleScript, so the read needs no automation grant and no running iTerm2 | `macos_iterm_api.py:8` already holds `ITERM_APP`; `osascript` stays the only AppleScript call (`macos-host.md:25`) |
| P3 | The two settings come from `defaults export com.googlecode.iterm2 -`, parsed with `plistlib`; an absent key stays `None`, a failing or non-plist answer gives both `None` | a single call answers presence and value; `plistlib` is standard library and runs in `api/impl` only |
| P4 | Three states, one pure rule in `shared/domain/rules/tmux_tabs.py`: `READY` (`2` and on), `NOT_SET` (not ready, version readable and `>= 3.6`, or no readable version), `NO_SETTING` (version readable and `< 3.6`) | criteria 2 and 4 need different sentences; `TMUX_TABS_SINCE = (3, 6)` is the oldest version whose rows the repo documents (`designs/README.md:237`; `report-correct-course-epic-8.md:93` gives the 3.6.10 labels from an installed nib). No repo evidence exists for the pair below 3.6, so a lower version gets the manual step, not a row name |
| P5 | The sentences live in `iterm_view.py` beside `OPENED`; the rule answers a state only | current pattern (`iterm_view.py:15`); `epic-8-context.md:315` allows either |
| P6 | Advice is appended only after `open_window` answered `None`. A failed open keeps today's attach-command sentence | `macos-host.md:31` already defines that sentence; two fallbacks on one line would be noise |
| P7 | No `defaults write`, no `open_iterm_on_start` change, no `CF<NNN>` code; the sentence is the whole answer | `epic-8-context.md:312,335`; `configuration.md:18` |

Exact new sentences (asserted in the unit tests, grepped in the UAT):

```text
ALREADY_ATTACHED = "The Factory view is already open in iTerm2, so nothing new was opened."

TABS_NOT_SET = (
    "Opened the Factory view in iTerm2, but iTerm2 will not show Factory and Labs as two tabs yet. "
    "Set iTerm2 → Settings → General → tmux: 'Open tmux windows as tabs in the attaching window', "
    "and turn on 'Automatically bury the tmux client session after connecting'. "
    "On 3.6.10 the first row is 'When attaching, restore windows as: Tabs in the attaching window'. "
    f"Then run: {ATTACH_COMMAND}."
)

TABS_UNSUPPORTED = (
    f"Opened the Factory view in iTerm2. This iTerm2 is {version}, older than 3.6, the oldest version "
    "whose tmux tab rows the Factory knows. Update iTerm2 to 3.7 or later, or move the Factory and Labs "
    f"windows into one window by hand. Then run: {ATTACH_COMMAND}."
)
```

Criterion 3's sentence is `ALREADY_ATTACHED`, which differs from `OPENED` and names no action.
The menu path `iTerm2 → Settings → General → tmux` is D26's `Settings > General > tmux`; the row names are the
3.7.x labels from `designs/README.md:237` and `report-correct-course-epic-8.md:92`, with the 3.6.10 label in the
same sentence so a 3.6 User can find the row.

### Files

| File | Change |
| --- | --- |
| `runtime/celestia/shared/domain/types/iterm_tmux_settings.py` (new) | Frozen dataclass `ItermTmuxSettings(version: str \| None, open_tmux_windows_in: int \| None, auto_hide_client_session: bool \| None)`; `None` = iTerm2 answered nothing for that key |
| `runtime/celestia/shared/domain/enums/tmux_tabs_state.py` (new) | `StrEnum` `TmuxTabsState`: `READY = "ready"`, `NOT_SET = "not-set"`, `NO_SETTING = "no-setting"` |
| `runtime/celestia/shared/domain/rules/tmux_tabs.py` (edit) | Add `TMUX_TABS_SINCE = (3, 6)`, `tmux_tabs_state(settings)` and a private `_version_pair(version)`; keep `FACTORY_TAB`, `LABS_TAB`, `tab_of` unchanged |
| `runtime/celestia/shared/domain/apis/iterm_api.py` (edit) | Add `def tmux_settings(self) -> ItermTmuxSettings` with a docstring that says it reads and never writes |
| `runtime/celestia/shared/api/impl/macos_iterm_api.py` (edit) | Add `tmux_settings`, `_preferences` (`defaults export` + `plistlib`), `_version` (`plutil`); both guards return "nothing" when `self._app` is missing; reuse `OSASCRIPT_TIMEOUT`; `open_window` unchanged |
| `runtime/celestia/shared/transports/cli/iterm_view.py` (edit) | Add `ALREADY_ATTACHED`, `TABS_NOT_SET`, `TABS_UNSUPPORTED`; in `open_view` replace the `OPENED` return at `:36`, and after a successful `open_window` append the advice of `tmux_tabs_state(iterm.tmux_settings())` |
| `runtime/celestia/apps/cli_app.py` (no change) | `open` and `start` both call `open_view(tmux, iterm)` already (`:402`, `:419`) |

`open_view` after the change, in order:

1. `_session_missing` → today's sentence.
2. `tmux.view_attached()` → `ALREADY_ATTACHED`; no placeholder, no settings read, no window.
3. `tmux.open_placeholder(LABS_TAB, LABS_PLACEHOLDER)`.
4. `settings = iterm.tmux_settings()`.
5. `reason = iterm.open_window(ATTACH_COMMAND)`; `reason` → today's attach-command sentence.
6. `tmux_tabs_state(settings)` → `READY` gives `OPENED`; `NOT_SET` gives `TABS_NOT_SET`; `NO_SETTING` gives
   `TABS_UNSUPPORTED.format(version=settings.version)`.

### Tasks, in order

1. Add `ItermTmuxSettings` and `TmuxTabsState`. Verify: `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest runtime/celestia/shared/domain` still passes.
2. Add `tmux_tabs_state` and `TMUX_TABS_SINCE` to `tmux_tabs.py`, with `test_tmux_tabs.py` cases (table below).
   Verify: the rule tests fail before the rule returns the three states, pass after.
3. Add `tmux_settings` to the `ItermApi` protocol.
4. Implement `macos_iterm_api.py` `tmux_settings`, `_preferences`, `_version`; tests in
   `test_macos_iterm_api.py` with `FakeRun` (`shared/api/impl/run_fakes.py:9-25`). Verify: no real `defaults`,
   `plutil` or `osascript` runs; `mock_run.argvs` holds the exact argv.
5. Rewrite `open_view` and its three sentences. Update `test_iterm_view.py` `FakeIterm` with
   `tmux_settings()` and a `settings` field; update the attached-view test's expectation; add the criterion 2
   and 4 tests.
6. Update `apps/test_cli_app.py`: add `tmux_settings` to `_NoRealView` (`:65-81`); make the `view` fixture
   (`:522-542`) answer `defaults export` with a plist holding `OpenTmuxWindowsIn = 2` and
   `AutoHideTmuxClientSession = true`, and `plutil` with `3.7.3`, so the existing `OPENED` assertions at
   `:572` and `:634` stay true; add one `open` test for criterion 2 at exit 0.
7. Write the four UAT cases and the `tests/uat/test-plan.md` rows.
8. Run the four gates, then the UAT on the VM (below).

### Tests, one per criterion

| Criterion | File | Test |
| --- | --- | --- |
| 1 | `runtime/celestia/shared/transports/cli/test_iterm_view.py` | `test_should_open_one_window_when_the_two_tab_settings_are_set` |
| 2 | `runtime/celestia/shared/transports/cli/test_iterm_view.py` | `test_should_print_both_setting_paths_when_the_pair_is_not_set` |
| 3 | `runtime/celestia/shared/transports/cli/test_iterm_view.py` | `test_should_say_the_view_is_already_there_when_a_view_is_attached` (replaces the expectation of today's `test_should_open_no_second_window_when_a_view_is_already_attached` at `:68-80`; keep the "no window, no placeholder" assertions and add `result != OPENED`) |
| 4 | `runtime/celestia/shared/transports/cli/test_iterm_view.py` | `test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting` |

Supporting tests, not one-per-criterion:

| File | Test |
| --- | --- |
| `runtime/celestia/shared/domain/rules/test_tmux_tabs.py` | `test_should_answer_ready_when_the_pair_is_set`; `test_should_answer_not_set_when_the_pair_is_not_ready` (table: mode `1`, mode absent, auto-hide off, auto-hide absent, version `3.6.10`, version unreadable); `test_should_answer_no_setting_when_iterm2_is_older_than_3_6` |
| `runtime/celestia/shared/api/impl/test_macos_iterm_api.py` | `test_should_read_both_tmux_tab_settings_when_iterm2_wrote_them`; `test_should_answer_no_settings_when_the_defaults_domain_does_not_exist`; `test_should_answer_no_settings_when_defaults_prints_no_plist`; `test_should_read_the_version_from_the_app_bundle_when_plutil_answers`; `test_should_answer_no_version_without_plutil_when_the_app_is_missing` |
| `runtime/celestia/apps/test_cli_app.py` | `test_should_print_the_setting_paths_and_exit_zero_when_the_tab_pair_is_off` |

Every test body: `# Arrange`, `# Act`, `# Assert`; the system under test is `target`; fakes are `mock_<name>`.

### Gates

```sh
uv run --no-project --with ruff==0.17.3 ruff format --check
uv run --no-project --with ruff==0.17.3 ruff check
uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest
node --test "installer/**/test_*.mjs"
```

Gate 4 must pass unchanged: no installer file changes. `line-length = 110` (`pyproject.toml:9`), so the three
sentences are split into adjacent literals; `ruff format` decides the split.

### How the UAT proves each criterion on the VM

Run on `factory-lab` with the window up: `tart-box stop` then `tart-box gui` (a visible screen needs gui;
`tart-box start` is headless and `cua-vm` then sees no window — AGENTS §15). `$PROJECT_ROOT` is the synced
Factory checkout `/Users/admin/celestia-factory`; `$RUN_DIR` is
`tests/uat/run/<date>-<nn>/`. No `celestia start` is needed, so the run spends no Claude tokens: the case
creates the session's two windows with `tmux -L celestia new-session -d -s factory -n Factory` and
`new-window -n Labs`, which is the same shape `open` reads (`tmux_api.py:13-27`). The CLI runs from the
checkout, as `TC-1.9-02` does (`tests/uat/testcases/TC-1.9-02-open-attaches-one-tab-per-agent.md:36-39`).

| Criterion | Case | Command that proves it | Evidence | Not proven here |
| --- | --- | --- | --- | --- |
| 1 | `TC-8.6-01-two-tabs-in-one-window` | quit iTerm2, `defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 2`, `defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool true`, `open -a iTerm`, then `uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open` | `tc-8601.out` (prints `OPENED`), `tc-8601.exit` (`exit=0`), `tc-8601-windows.txt` (`osascript -e 'tell application "iTerm2" to count windows'` prints `1`), `tc-8601-tabs.txt` (`... count tabs of window 1` prints `2`), `tc-8601-names.txt` (`tmux -L celestia list-windows -t factory -F '#{window_name}'` prints `Factory` and `Labs`), `tc-8601-window.png` (the `cua-vm` screenshot: two tabs titled `Factory` and `Labs` in one window) | The screenshot is read against `tc-8601-tabs.txt`; tab titles come from the tView, not from the CLI |
| 2 | `TC-8.6-02-setting-path-when-the-pair-is-off` | quit iTerm2, `defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 1`, `defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool false`, `open -a iTerm`, then `celestia open` (the guest's measured state) | `tc-8602.out` holds `iTerm2 → Settings → General → tmux`, both row names, and the attach command; `tc-8602.exit` prints `exit=0`; `tc-8602-windows.txt` shows the view did open | Menu wording is observed in the CLI's line only; the rows themselves are not clicked |
| 3 | `TC-8.6-03-a-second-open-opens-nothing` | run `celestia open` a second time with the view from -01 or -02 still attached | `tc-8603.out` is `ALREADY_ATTACHED`; `tc-8603-windows.txt` still prints `1`; `tc-8603-clients.txt` (`tmux -L celestia list-clients -F '#{client_control_mode}'`) prints one `1` | — |
| 4 | `TC-8.6-04-iterm2-without-the-setting` | rewrite the installed bundle's version: `plutil -replace CFBundleShortVersionString -string 3.5.10 /Applications/iTerm.app/Contents/Info.plist`, then `celestia open`; Cleanup restores `3.7.3` with `plutil -replace` and verifies it | `tc-8604.out` names `3.5.10` and the manual step, `tc-8604.exit` prints `exit=0`, `tc-8604-version-before.txt` and `tc-8604-version-after.txt` (`plutil -extract CFBundleShortVersionString raw -o - /Applications/iTerm.app/Contents/Info.plist`) | A real iTerm2 below 3.6 is not installed and not installable on the guest, so the version string is edited on a copy of the live bundle's plist; iTerm2 stays running so Gatekeeper never re-checks it. If macOS refuses the edited bundle, the case is marked BLOCKED with that reason |

Every case restores what it changed: prefs back to the guest's measured pair (`1`, auto-hide unset: `defaults
delete com.googlecode.iterm2 AutoHideTmuxClientSession`), and the bundle version back to `3.7.3`. The run
summary says so. Evidence goes to `$RUN_DIR/evidence/` and the result into this file's `## Verification`, as
`TC-<story>-<nn>` with PASS/FAIL/BLOCKED and the run folder.

The VM is stopped with `tart-box stop` before the run summary, and `tart-box status` plus `tart list` are read
first and last.

### Open questions

1. **What does "a version without the feature" mean?** The version is below `3.6`. D26 documents the two rows
   on 3.6.10 and 3.7.x only (`designs/README.md:237`; `report-correct-course-epic-8.md:92-93`), so below 3.6
   the CLI cannot name a row it knows and names the manual step. `TMUX_TABS_SINCE = (3, 6)` carries that
   reason. A version that cannot be read is treated as "not set", not as "too old", so a modern iTerm2 never
   gets told to update.
2. **Does iTerm2 apply a `defaults write` made while it runs?** Not settled in the repo, so the cases do not
   depend on it: each sets the prefs with iTerm2 quit and starts it again (`open -a iTerm`) before `open`.
3. **Where does the version come from?** The app bundle's `Info.plist` through `plutil`, because that read needs
   no automation grant and works with iTerm2 closed. AppleScript keeps its one call, the window.
4. **What if the User loads iTerm2 preferences from a custom folder?** Not read: `defaults export
   com.googlecode.iterm2` then reports the stale domain, and the worst result is a `TABS_NOT_SET` sentence for
   settings that are already right. The command still opens the view and exits 0. Deferred below.
5. **Does `open` still exit 0 in every new branch?** Yes: `open_view` returns a sentence and `cli_app.py:402`
   wraps it in `Response.ok`; the two new branches change the sentence only.

No design change is needed: D26 (`designs/README.md:237`), `macos-host.md:29-31` and `user-control.md:26` already
say the CLI prints both settings, still opens the view, and exits 0. No `bmad-correct-course` is required.

## Deferred

- iTerm2 preferences loaded from a custom folder (`PrefsCustomFolder` / `LoadPrefsFromCustomFolder`) are not
  read; the CLI answers `TABS_NOT_SET` for a pair that is already right. It never writes and never fails.
- The installer prints the two settings once (`macos-host.md:29`); this Story does not change installer text.

## Verification

Gates at `1da4c7c`: `ruff format --check` 1136 files already formatted, `ruff check` all checks passed,
`pytest` **5982 passed**, `node --test` **36 pass, 0 fail** (`report-verify-8-6-tabs.md`).

UAT on `factory-lab` with the window up (`tart-box gui`), every case in a GUI Terminal:

| Case | Result | Run | The observation |
| --- | --- | --- | --- |
| `TC-8.6-01` | PASS | `2026-11-30-05` | one window, two tabs, read back as `↣ Factory` and `↣ Labs`; `set-titles on` and `set-titles-string '#{window_name}'` set; exit 0; screenshot shows one window and that tab bar |
| `TC-8.6-02` | PASS | `2026-11-30-04` | pair off: exit 0, the setting path `iTerm2 → Settings → General → tmux`, both row names and the 3.6.10 label present, the view opened (one control client), no `-d` attach line |
| `TC-8.6-03` | PASS | `2026-11-30-04` | second `open` says the view is already open, opens nothing, one window and one client |
| `TC-8.6-04` | PASS | `2026-11-30-06` | `plutil` shim answers `3.5.10`: exit 0, the sentence names `3.5.10` and the manual step, no attach line, bundle `3.7.3` and `codesign --verify` 0 afterwards |

One Story defect was found by the UAT and fixed before the merge: iTerm2 titles `-CC` tabs from tmux's
`set-titles-string` when `set-titles` is on, so the tabs read the shell's session name. The measured
diagnosis (run `2026-11-30-04`, `## Tab label diagnosis`) showed that `automatic-rename off`,
`allow-rename off` and pane or OSC titles change nothing, that no iTerm2 preference governs it, and that
`set-titles on` with `set-titles-string '#{window_name}'` produces the names the criterion asks for.
`1da4c7c` sets both options from `open_view` before the attach.

Not observed: a real iTerm2 older than 3.6 (the shim answers the version only), and a machine without
iTerm2 installed.
