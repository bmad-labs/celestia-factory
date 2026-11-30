# Report — plan Story 8.6 (one window, two tabs)

Role: planner subagent, Story 8.6 only. Plan phase only: no source file touched, no test run, no product run.
Tree left at `282953c` as found (no checkout, no stash, no reset). Two new files only:

- `.ai-aftifacts/implementation-artifacts/spec-8-6-one-window-two-tabs.md`
- `.ai-aftifacts/implementation-artifacts/report-plan-8-6.md` (this file)

## Leader claims, confirmed

| Claim | Confirmed at |
| --- | --- |
| `open_view` opens one window and returns a sentence; the attached branch returns `OPENED` and says it opened something it did not | `runtime/celestia/shared/transports/cli/iterm_view.py:15`, `:20-41`, attached check at `:35-36` |
| No iTerm2 preference is read anywhere | `grep OpenTmuxWindowsIn\|AutoHideTmuxClientSession` over the repo returns only planning artifacts and two implementation reports, no code |
| `MacosItermApi` runs one AppleScript and answers a reason or `None` | `runtime/celestia/shared/api/impl/macos_iterm_api.py:20-45` |
| `FACTORY_TAB`, `LABS_TAB`, `tab_of` live in the rule | `runtime/celestia/shared/domain/rules/tmux_tabs.py:9-15` |
| D26 already asks for exactly the fallback this Story builds | `designs/README.md:237`; `designs/04-egress-api/macos-host.md:29-31`; `designs/03-ingress-api/user-control.md:26` |

D26 is not the only settled text: `report-correct-course-epic-8.md:79-98` (C3) fixes the values, the two
settings and the fallback, and `epic-8-context.md:308-335` already names the files, the test names and the four
UAT cases for this Story. The plan follows that file rather than inventing a shape.

## Plan shape

- `ItermApi` grows `tmux_settings() -> ItermTmuxSettings` (new value object, `shared/domain/types/`). Two reads
  in the impl: `defaults export com.googlecode.iterm2 -` parsed with `plistlib` for the pair, and `plutil
  -extract CFBundleShortVersionString raw -o - <app>/Contents/Info.plist` for the version. No `osascript` for
  the read, so the read needs no automation grant.
- One pure rule, `tmux_tabs_state`, answers `READY`, `NOT_SET`, `NO_SETTING` (new `StrEnum` in
  `shared/domain/enums/`). `TMUX_TABS_SINCE = (3, 6)` is the oldest version whose rows the repo documents
  (`designs/README.md:237`; `report-correct-course-epic-8.md:93`), so "a version without the feature" is
  `version < 3.6`; an unreadable version counts as `NOT_SET`, never as too old.
- Three sentences in `iterm_view.py` beside `OPENED`. Criterion 3's is
  `The Factory view is already open in iTerm2, so nothing new was opened.` — different from `OPENED`, which is
  why the existing test at `test_iterm_view.py:78` must change its expectation.
- No `defaults write`, no config key, no `CF<NNN>` code, no CLI change: `cli_app.py:402` and `:419` already
  wrap `open_view` in `Response.ok`, so every new branch exits 0.

## Files the build touches

New: `shared/domain/types/iterm_tmux_settings.py`, `shared/domain/enums/tmux_tabs_state.py`, four UAT case
files.

Edit: `shared/domain/rules/tmux_tabs.py`, `shared/domain/apis/iterm_api.py`,
`shared/api/impl/macos_iterm_api.py`, `shared/transports/cli/iterm_view.py`, and their three test files, plus
`apps/test_cli_app.py` and `tests/uat/test-plan.md`.

Two edits are easy to miss and are in the plan:

- `apps/test_cli_app.py:65-81` `_NoRealView` must gain `tmux_settings`, or the autouse fixture fails before any
  assertion.
- `apps/test_cli_app.py:522-542` the `view` fixture answers `(0, "", "")` for every non-`new-window` call, so
  `defaults export` and `plutil` would answer nothing and the two `OPENED` assertions at `:572` and `:634` would
  break. The fixture must answer the plist pair (`2`, `true`) and `3.7.3`.

## Tests

| Criterion | Test |
| --- | --- |
| 1 | `test_should_open_one_window_when_the_two_tab_settings_are_set` |
| 2 | `test_should_print_both_setting_paths_when_the_pair_is_not_set` |
| 3 | `test_should_say_the_view_is_already_there_when_a_view_is_attached` |
| 4 | `test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting` |

Supporting: three rule tests (one table), five `macos_iterm_api` tests, one `cli_app` test. Names and files are
in the spec.

## UAT

Four cases, `TC-8.6-01` … `TC-8.6-04`. No `celestia start` is needed: the case builds the session's two windows
with `tmux -L celestia new-session -d -s factory -n Factory` plus `new-window -n Labs`, so the run spends no
Claude budget (69 % of the day was used at the last run, `current-situation-epic-8.md:43`). The run uses
`tart-box gui`, because criterion 1 is a picture of two tabs (`AGENTS.md` §15).

Criterion 4 has no real iTerm2 below 3.6 on the guest and none installable. The case edits the live bundle's
`CFBundleShortVersionString` to `3.5.10` with `plutil -replace` while iTerm2 runs, runs `celestia open`, and
restores `3.7.3` in Cleanup with a verified extract. That is a real CLI exit code and a real opened window with
a stubbed version string; if macOS refuses the edited bundle the case is marked BLOCKED with that reason. No run
before this Story has shown the pair produce two tabs on 3.7.3 (`report-correct-course-epic-8.md:105`), so
`TC-8.6-01` is the first proof of D26's claim.

## Open questions

1. Version floor `3.6` — answered from `designs/README.md:237` and `report-correct-course-epic-8.md:93`. Below
   3.6 there is no repo evidence the rows exist, so the CLI names the manual step.
2. Whether a `defaults write` reaches a running iTerm2 — not settled, and no case depends on it: each case quits
   iTerm2, writes, and opens it again.
3. Custom prefs folder (`PrefsCustomFolder`) — deferred; worst case is a `TABS_NOT_SET` sentence for a pair that
   is already right. Never writes, never fails.

No unanswered question blocks the build.

## Contract problems

None. The Story, FR-45 (`epics.md:105`), D26 (`designs/README.md:237`), `macos-host.md:29-31` and
`user-control.md:26` agree: the CLI reads the pair, prints the settings, still opens the view, and exits 0. The
read that D26 implies is stated in no design line as a call; it is a mechanism, not a contract change, so no
`bmad-correct-course` is needed.

One gap worth the leader's eye, not a blocker: `designs/04-egress-api/macos-host.md:29` still carries the
installer sentence "the installer prints this advice once", while `epic-8-context.md:335` puts the advice in the
CLI. `report-correct-course-epic-8.md:110-113` records a sibling doc gap (line 25 lacks `sh -lc`). Story 8.6
touches the CLI only; if the leader wants line 29 corrected, that is a `bmad-correct-course` item.
