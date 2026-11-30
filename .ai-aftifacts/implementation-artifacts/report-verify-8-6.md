# Verify report — Story 8.6: one window, two tabs

Branch `feat/8-6-one-window-two-tabs`, head `cde9232`, base `ad65b78`, Story `epics.md:2150-2178`
(FR-45). Plan `spec-8-6-one-window-two-tabs.md`; builder report `report-build-8-6.md`.

All commands ran in the scratch worktrees `/tmp/verify-8-6` (`cde9232`) and `/tmp/verify-8-6-base`
(`ad65b78`). The shared tree was not switched and no product file was edited.

## 1. Gates at `cde9232`

| Gate | Command | Result | Exit |
| --- | --- | --- | --- |
| Format | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1136 files already formatted` | 0 |
| Lint | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| Unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5956 passed in 355.54s (0:05:55)` | 0 |
| Installer | `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` | 0 |

Baseline measured in `/tmp/verify-8-6-base` at `ad65b78`:

| Point | Collection |
| --- | --- |
| `ad65b78` (`--collect-only -q`) | `5935 tests collected in 4.22s` |
| `cde9232` (`--collect-only -q`) | `5956 tests collected in 4.31s` |
| Delta | +21 — matches the builder's +21 and its 5,935 baseline. The brief's 5,909 is wrong for this tree. |

`git stash list` is empty; the shared tree is at `cde9232` before and after this report.

## 2. Mutations

Each mutation was applied in `/tmp/verify-8-6`, the named tests ran, and the file was restored with
`git checkout --`. `git status --porcelain` printed nothing after each restore.

### (a) An attached view answers `OPENED` — criterion 3

`shared/transports/cli/iterm_view.py`: `return ALREADY_ATTACHED` → `return OPENED`.

```text
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_say_the_view_is_already_there_when_a_view_is_attached
>       assert result == ALREADY_ATTACHED
E       AssertionError: assert 'Opened the F...d Labs tabs).' == 'The Factory ...w was opened.'
E         - The Factory view is already open in iTerm2, so nothing new was opened.
E         + Opened the Factory view in iTerm2 (Factory and Labs tabs).
1 failed, 14 passed in 18.23s
```

KILLED.

### (b) Skip the pair read, always answer `OPENED` — criterion 2

`iterm_view.py`: the `settings = iterm.tmux_settings()` line and the three state branches removed, so
`open_view` returns `OPENED` after a successful `open_window`.

```text
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_open_one_window_when_the_two_tab_settings_are_set
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_print_both_setting_paths_when_the_pair_is_not_set
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_print_both_setting_paths_when_the_version_cannot_be_read
FAILED runtime/celestia/apps/test_cli_app.py::test_should_print_the_setting_paths_and_exit_zero_when_the_tab_pair_is_off
5 failed, 73 passed in 2.02s
```

KILLED. Criterion 2's test is in the list.

### (c) Ignore the version floor — criterion 4

`shared/domain/rules/tmux_tabs.py`: `version < TMUX_TABS_SINCE` → `version > TMUX_TABS_SINCE`.

```text
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_not_set_when_the_pair_is_not_ready[mode-1]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_not_set_when_the_pair_is_not_ready[mode-absent]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_not_set_when_the_pair_is_not_ready[auto-hide-off]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_not_set_when_the_pair_is_not_ready[auto-hide-absent]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_no_setting_when_iterm2_is_older_than_3_6[3.5.10]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_no_setting_when_iterm2_is_older_than_3_6[3.0.2]
FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_no_setting_when_iterm2_is_older_than_3_6[2.9]
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_print_both_setting_paths_when_the_pair_is_not_set
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting
9 failed, 25 passed in 0.07s
```

KILLED. Criterion 4's test is in the list.

### (d) Read the preferences in `iterm_view.py` with `subprocess` — the P1 boundary

`iterm_view.py`: `iterm.tmux_settings()` replaced by an inline `subprocess.run(["defaults", "export",
…])` plus `subprocess.run(["plutil", …])` and `plistlib.loads`, so the transport reads the prefs
itself.

```text
FAILED runtime/celestia/apps/test_cli_app.py::test_should_open_the_iterm2_view_after_an_ok_start_when_the_switch_is_on
FAILED runtime/celestia/apps/test_cli_app.py::test_should_open_the_view_without_the_runner_when_open_is_run
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_open_one_window_when_the_two_tab_settings_are_set
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting
4 failed, 5952 passed in 378.73s (0:06:18)
```

`test_app_dependencies.py` and `shared/domain/test_domain_imports.py` stayed **green**. Killed, but not
by a boundary test — see the finding below.

`_NoRealView`-style fakes in `test_cli_app.py` are bypassed by this mutation, so the two app tests fail
on the real host read. `test_should_open_one_window…` asserts `mock_iterm.settings_reads == 1`
(`test_iterm_view.py:77`), which is the assertion that pins P1: the pair is read through `ItermApi`.

### Finding on mutation (d)

No structural test guards "a transport keeps no process call". `shared/transports/cli/install_check.py`
and `login_command.py` already call `subprocess` before this Story, so the rule is not the repo's rule
for transports; only `shared/domain/` is guarded. I ran the same mutation in the domain to show the
guard that does exist:

```text
# import subprocess added to shared/domain/rules/tmux_tabs.py
FAILED runtime/celestia/shared/domain/test_domain_imports.py::test_should_find_no_forbidden_import_when_domain_is_scanned
1 failed, 5 passed in 18.68s
```

The domain boundary is pinned; the transport-to-`api/impl` boundary is pinned only by the
`settings_reads` assertion and by review. This is a pre-existing gap, not a Story 8.6 defect. Not filed
as FAIL.

### Pitfall hit during this run

The first full run of mutation (d) reported `11 failed`, seven of them in `test_tmux_tabs.py`. Those
seven were stale bytecode: mutation (c) changed `version < TMUX_TABS_SINCE` to `version > …`, which has
the same byte length, and the restored source reused the mutated `.pyc`. After
`find . -name __pycache__ -prune -exec rm -rf {} +` the same run gave the clean `4 failed` above. A
mutation sequence must clear `__pycache__` after each restore.

## 3. AC map

| # | Criterion | Test (file:line) | Result |
| --- | --- | --- | --- |
| 1 | Two windows appear as two tabs in one window, named `Factory` and `Labs` | `runtime/celestia/shared/transports/cli/test_iterm_view.py:65` `test_should_open_one_window_when_the_two_tab_settings_are_set` | PASS for the CLI branch (sentence, one `open_window`, one settings read, the Labs placeholder). GAP for the on-screen shape: unit tests cannot see tabs; `TC-8.6-01` is the only proof of the pixels |
| 2 | The CLI prints the exact setting path, still opens the view, exits 0 | `test_iterm_view.py:100`; exit 0 end-to-end at `runtime/celestia/apps/test_cli_app.py:649` | PASS |
| 3 | Nothing new opens, the command says the view is already there | `test_iterm_view.py:83` | PASS (no `open_window`, no placeholder, no settings read, sentence `ALREADY_ATTACHED`) |
| 4 | Names the manual step, still opens the view, never fails | `test_iterm_view.py:123` | PASS (version named, manual step named, view opened) |

Supporting tests: `shared/domain/rules/test_tmux_tabs.py:44,79,91` (three states, 12 cases),
`shared/api/impl/test_macos_iterm_api.py:135,149,164,178,200` (`defaults export` + `plutil` argv, absent
domain, non-plist answer, missing app), `test_iterm_view.py:142` (unreadable version is `NOT_SET`).

Not asserted: exit 0 for criteria 3 and 4 through `main`. `cli_app.py:402`
(`response = Response.ok(ErrorCode.OK.message, {"summary": open_view(tmux, iterm)})`) makes every
sentence an ok response, so the exit code cannot differ. Accepted as structural.

## 4. UAT cases

Four files, one scenario each, `tests/uat/testcases/TC-8.6-0{1..4}-*.md`; four `NOT RUN` rows at
`tests/uat/test-plan.md:519-522`.

| Check | Command | Result |
| --- | --- | --- |
| GWT lines end with two spaces | `grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.6-*.md \| grep -v '  $'` | no output (exit 1) — no offender |
| Machine path | `grep -rn '/Users/\|/home/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| Temp path | `grep -rn -- '"/Users\|/tmp/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| `kill-server` / `send-keys` | `grep -n 'kill-server\|send-keys' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| Cleanup present | `grep -c '^\*\*Cleanup\*\*:' …` | `1, 1, 1, 1` |
| Every block parses | `bash -n` on each ```` ```bash ```` block | `blocks=19 failures=0`, exit 0 |
| Precondition flags hold | `grep -c ALREADY_ATTACHED iterm_view.py` / `grep -c TABS_NOT_SET iterm_view.py` | `2` / `2`, the counts TC-01 and TC-02 assert |

Restore checks, read from the files:

| Case | Changes | Restores |
| --- | --- | --- |
| TC-8.6-01 | pair on (`2`, `true`) | `OpenTmuxWindowsIn -int 1` and `defaults delete AutoHideTmuxClientSession` (lines 95-96) — the guest's measured pair |
| TC-8.6-02 | pair off (`1`, `false`) | same two commands (lines 89-90) — measured pair |
| TC-8.6-03 | none | measured pair (lines 75-76) |
| TC-8.6-04 | bundle version `3.7.3` → `3.5.10`, pair off | `plutil -replace … -string 3.7.3` then re-extracts to `tc-8604-version-after.txt` (lines 95-98); measured pair (lines 101-102) |

### Case defects fixed in place

1. `TC-8.6-03` `**Host / environment**` said "It makes the session itself when that view is gone, so it
   can also run alone", and the precondition said "or this case made one". The Given block only reads
   `list-clients`; it makes no session and no view, so the claim was false and a runner following it
   would mark a missing view as a case setup failure. Text corrected: the case needs the view
   `TC-8.6-01` or `TC-8.6-02` left attached.
2. `TC-8.6-04` verify used `head -c 40` for a 39-byte prefix (`Opened the Factory view in iTerm2. This`),
   which prints a trailing space. Changed to `head -c 39`.

No product defect found. The 19 blocks and the greps were re-run after both edits and still pass.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No `designs/` change | `git diff --name-only ad65b78 cde9232` outside `runtime/`, `tests/uat/` is only `spec-8-6-one-window-two-tabs.md`; no `designs/` path | PASS |
| No new config key | no `runtime/config/` or `factory.toml` change; `open_iterm_on_start` appears only as a pre-existing import in `test_cli_app.py` | PASS |
| No new error code | no `CF<NNN>` added in the diff; `Response.ok(ErrorCode.OK…)` unchanged | PASS |
| No `subprocess` in `shared/domain/` | `grep -rn subprocess runtime/celestia/shared/domain` matches only `test_domain_imports.py`; the guard test passes | PASS |
| No `subprocess` in `shared/transports/` from this Story | `grep -rn subprocess runtime/celestia/shared/transports/cli/iterm_view.py` — no match | PASS |
| `plistlib` only in `api/impl` | `grep -rln plistlib runtime/celestia \| grep -v /api/impl/ \| grep -v test_` — no match; the only runtime user is `shared/api/impl/macos_iterm_api.py:86` | PASS |
| Read only, never written | the only new argv is `["defaults", "export", PREFERENCES_DOMAIN, "-"]` and `plutil -extract …`; no `write`, no `-bool`/`-int` argument | PASS |

## 6. Verdict

**PASS.**

Gate counts match the builder (5,956 passed; +21 over the measured 5,935 baseline). All four mutations
are killed; the criterion-2, -3 and -4 tests go red on their own mutation. AC-1's on-screen shape has no
unit proof by nature and is the one UAT case that must decide it. Two case-text defects were fixed; no
product defect was found.

Verified: gates, collection counts, four mutations, AC map, the four cases (greps, `bash -n`, restores),
the claim table. Unverified here: everything that needs `factory-lab` — the four cases are `NOT RUN`,
the VM was not touched in this phase, and mutation (d)'s host-dependent colour is not a VM result.
