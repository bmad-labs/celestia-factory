# Build report — Story 8.6: one window, two tabs

Branch `feat/8-6-one-window-two-tabs` from `main` at `ad65b78`; commit `cde9232`.
Plan: `spec-8-6-one-window-two-tabs.md` (approved 2026-11-30). Acceptance criteria: `epics.md:2150-2178`,
FR-45. Implement phase only: the UAT is the leader's phase, and the VM was not touched.

## Files

| File | Lines |
| --- | --- |
| `runtime/celestia/shared/domain/types/iterm_tmux_settings.py` (new) | 1-14 |
| `runtime/celestia/shared/domain/enums/tmux_tabs_state.py` (new) | 1-10 |
| `runtime/celestia/shared/domain/rules/tmux_tabs.py` | 8-9 (imports), 13-15 (`TMUX_TABS_SINCE`), 22-48 (`tmux_tabs_state`, `_version_pair`) |
| `runtime/celestia/shared/domain/rules/test_tmux_tabs.py` | 6-14 (imports), 44-101 (three tests, 12 cases) |
| `runtime/celestia/shared/domain/apis/iterm_api.py` | 3-4 (import), 15-21 (`tmux_settings` in the protocol) |
| `runtime/celestia/shared/api/impl/macos_iterm_api.py` | 1 (plistlib), 10-15 (constants), 54-112 (`tmux_settings`, `_preferences`, `_version`); `open_window` unchanged at 27-52 |
| `runtime/celestia/shared/api/impl/test_macos_iterm_api.py` | 2, 10, 13 (imports, `DEFAULTS_ARGV`), 119-210 (five tests, two helpers) |
| `runtime/celestia/shared/transports/cli/iterm_view.py` | 11-12 (imports), 17-31 (`ALREADY_ATTACHED`, `TABS_NOT_SET`, `TABS_UNSUPPORTED`), 47-49 (docstring), 50-65 (`open_view` body) |
| `runtime/celestia/shared/transports/cli/test_iterm_view.py` | 5-15 (imports, `TABS_SET`), 38-49 (`FakeIterm`, `tmux_settings`), 65-81, 83-98, 100-155 (five tests) |
| `runtime/celestia/apps/test_cli_app.py` | 54 (import), 85-86 (`_NoRealView.tmux_settings`), 536-546 (`view` fixture answers `defaults` and `plutil`), 649-679 (criterion-2 test) |
| `tests/uat/testcases/TC-8.6-01-two-tabs-in-one-window.md` (new) | 1-103 |
| `tests/uat/testcases/TC-8.6-02-setting-path-when-the-pair-is-off.md` (new) | 1-97 |
| `tests/uat/testcases/TC-8.6-03-a-second-open-opens-nothing.md` (new) | 1-82 |
| `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md` (new) | 1-109 |
| `tests/uat/test-plan.md` | 519-522 (four rows, `NOT RUN`) |

`runtime/celestia/apps/cli_app.py` is unchanged: `open` and `start` already call `open_view(tmux, iterm)`.

## Tests

| Measure | Value |
| --- | --- |
| Tests collected at `ad65b78` (worktree, measured) | 5,935 |
| Tests collected after the change | 5,956 |
| Delta | +21 (12 rule cases, 5 API tests, 3 net in `test_iterm_view.py`, 1 in `test_cli_app.py`) |
| Full run | `5956 passed in 354.58s` |

The brief's baseline of 5,909 passed does not match the tree at `ad65b78`: a clean worktree there collects
5,935. The measured 5,935 is the number used above.

## Gates

| Gate | Result |
| --- | --- |
| `ruff format --check` | `1136 files already formatted`, exit 0 |
| `ruff check` | `All checks passed!`, exit 0 |
| `pytest` | `5956 passed in 354.58s`, exit 0 |
| `node --test "installer/**/test_*.mjs"` | `tests 36, pass 36, fail 0`, exit 0 |

## Mutation per new test that pins a behaviour

Each mutation was applied to the source, the named test ran alone, and the file was restored.

| Test | Mutation | Result |
| --- | --- | --- |
| `test_should_answer_ready_when_the_pair_is_set` | `READY` → `NOT_SET` | KILLED |
| `test_should_answer_not_set_when_the_pair_is_not_ready` | `_version_pair(None)` → `(0, 0)` | KILLED |
| `test_should_answer_no_setting_when_iterm2_is_older_than_3_6` | `< TMUX_TABS_SINCE` → `> TMUX_TABS_SINCE` | KILLED |
| `test_should_read_both_tmux_tab_settings_when_iterm2_wrote_them` | `OpenTmuxWindowsIn` key misspelt | KILLED |
| `test_should_answer_no_settings_when_the_defaults_domain_does_not_exist` | a failed export answers `{OpenTmuxWindowsIn: 2}` | KILLED |
| `test_should_answer_no_settings_when_defaults_prints_no_plist` | the parse failure answers `{OpenTmuxWindowsIn: 2}` | KILLED |
| `test_should_read_the_version_from_the_app_bundle_when_plutil_answers` | `plutil` path → `self._app` | KILLED |
| `test_should_answer_no_version_without_plutil_when_the_app_is_missing` | the missing-app guard removed | KILLED |
| `test_should_open_one_window_when_the_two_tab_settings_are_set` | the last `return OPENED` → `return TABS_NOT_SET` | KILLED |
| `test_should_print_both_setting_paths_when_the_pair_is_not_set` | the menu path → `Set iTerm2 > Preferences:` | KILLED |
| `test_should_say_the_view_is_already_there_when_a_view_is_attached` | `ALREADY_ATTACHED` → `OPENED` | KILLED |
| `test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting` | `.format(version=settings.version)` → a fixed `3.7.3` | KILLED |
| `test_should_print_both_setting_paths_when_the_version_cannot_be_read` | `_version_pair(None)` → `(0, 0)` | KILLED |
| `test_should_print_the_setting_paths_and_exit_zero_when_the_tab_pair_is_off` | the `NOT_SET` branch → `OPENED` | KILLED |

One mutation was discarded as too weak: changing `auto_hide_client_session is True` to `is not None` on
the `READY` line survives, because the ready test's input is `True`. The auto-hide requirement is pinned by
the `auto-hide-off` and `auto-hide-absent` cases of the not-set table, and the READY line itself is pinned
by the mutation above.

## Deviations

1. The criterion-4 unit test uses the pair off (`OpenTmuxWindowsIn = 1`, auto-hide `None`). `P4` checks
   `READY` before the version, so a pair-set `3.5.10` answers `READY`; an app below 3.6 cannot hold the
   rows, and `TC-8.6-04` gives the same Given. No sentence or state changed.
2. The plan's criterion-1 test name replaced today's `test_should_open_the_attach_command_in_iterm2_when_the_session_runs`
   (a rename), so `test_iterm_view.py` gains 3 tests, not 4.
3. All four UAT cases run `uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/cli_app.py" open`, the
   plan's own method sentence, including criterion 2 where the table writes `celestia open`. The checkout
   is the branch under test; the shim runs the deployed runtime.
4. Two tests beyond the plan's table cover branches the table implies: the rule's `no readable version`
   path (criterion 2) and `""` / `3.x` versions. No other behaviour is added.
5. `_preferences` also answers `None` when the app is missing, as the plan's line 83 says; the
   `defaults` read itself does not need the bundle.
6. Smell pass on the diff: no smell fixed or accepted. `open_view` is one branch chain of six steps; the
   three sentences are data beside `OPENED`, not logic; no new abstraction for a single caller.

## Not verified here

- The VM and every UAT case: the leader's phase. The four cases are `NOT RUN` in `tests/uat/test-plan.md`.
- A real `defaults export` and `plutil` call: the unit tests use `FakeRun`, and the guest run proves the
  real argv.
