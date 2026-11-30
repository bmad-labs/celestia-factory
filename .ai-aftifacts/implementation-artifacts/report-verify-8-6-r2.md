# Verify report — Story 8.6, round 2

Branch `feat/8-6-one-window-two-tabs`, head `d0b14ef`, base `ad65b78`, previous head `cde9232`.
Sources: `triage-8-6-r1.md` (R1-R8), `report-build-8-6-r2.md`.

Commands ran in `/tmp/verify-8-6-r2` (`d0b14ef`). The shared tree was not switched, no product file was
edited, and no VM was touched.

## 1. Gates at `d0b14ef`

| Gate | Command | Result | Exit |
| --- | --- | --- | --- |
| Format | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1136 files already formatted` | 0 |
| Lint | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| Unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5969 passed in 359.50s (0:05:59)` | 0 |
| Installer | `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` | 0 |

Counts match the brief's baseline: 5,969 pytest, 36 node. `git stash list` is empty.

## 2. Mutations

Applied in `/tmp/verify-8-6-r2`, the named tests ran, the file was restored with `git checkout --`, and
`__pycache__` was cleared after each restore (round 1's stale-bytecode trap). `git status --porcelain`
printed nothing after each restore.

### R1 — let `ExpatError` escape the parse

`shared/api/impl/macos_iterm_api.py:85`: `except Exception:` → `except plistlib.InvalidFileException:`.

```text
E           ValueError: invalid literal for int() with base 10: 'x'
/Library/Frameworks/Python.framework/Versions/3.14/lib/python3.14/plistlib.py:276: ValueError

FAILED runtime/celestia/shared/api/impl/test_macos_iterm_api.py::test_should_answer_no_settings_when_the_export_is_malformed[truncated-xml]
FAILED runtime/celestia/shared/api/impl/test_macos_iterm_api.py::test_should_answer_no_settings_when_the_export_is_malformed[bad-integer]
2 failed, 19 passed in 15.54s
```

KILLED. The `ExpatError` case and the `ValueError` case both fail.

### R2 — restore the early return before the settings read

`shared/transports/cli/iterm_view.py`: `if tmux.view_attached(): return ALREADY_ATTACHED` moved ahead of
`settings`/`state`, placeholder moved after it.

```text
E       AssertionError: assert 'The Factory ...w was opened.' == 'The Factory ...elestia open.'
E         - was opened. iTerm2 will not show Factory and Labs as two tabs yet. Set iTerm2 → Settings → General → tmux: … Quit iTerm2 and open it again, then run: celestia open.
E         + was opened.

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_say_the_view_is_already_there_when_a_view_is_attached
1 failed, 17 passed in 0.13s
```

KILLED.

### R4 — drop the `"2"` spelling

`macos_iterm_api.py`: the `if value == "2": return 2` branch removed.

```text
E       AssertionError: assert None == 2
E        +  where None = ItermTmuxSettings(version='3.7.3', open_tmux_windows_in=None, auto_hide_client_session=None).open_tmux_windows_in

FAILED runtime/celestia/shared/api/impl/test_macos_iterm_api.py::test_should_read_the_tmux_window_mode_in_either_spelling[string-2]
1 failed, 20 passed in 0.13s
```

KILLED.

### R5 — trust any client row

`shared/api/impl/tmux_cli_api.py:142`: `any(line.strip() == "1" …)` → `any(line.strip() …)`.

```text
E       assert True is False

FAILED runtime/celestia/shared/api/impl/test_tmux_cli_api.py::test_should_answer_no_view_when_the_client_is_not_a_control_client
1 failed, 41 passed in 0.07s
```

KILLED.

### R6 — print the `-d` attach command in the advice again

`iterm_view.py`: the `TABS_NOT_SET` tail → `f"Then run: {ATTACH_COMMAND}."`.

```text
E        +  where False = <built-in method endswith …>('Quit iTerm2 and open it again, then run: celestia open.')
E        +    where … = "Opened the Factory view in iTerm2, but iTerm2 will not show Factory and Labs as two tabs yet. … Then run: tmux -L celestia -CC attach -d -t factory."

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_print_both_setting_paths_when_the_pair_is_not_set
FAILED runtime/celestia/apps/test_cli_app.py::test_should_print_the_setting_paths_and_exit_zero_when_the_tab_pair_is_off
2 failed, 79 passed in 2.29s
```

KILLED.

### Targeted suite, no mutation

`test_iterm_view.py`, `test_tmux_cli_api.py`, `test_macos_iterm_api.py`, `test_tmux_tabs.py`:
`100 passed in 0.11s`.

## 3. AC map at `d0b14ef`

| # | Criterion | Test (file:line) | Result |
| --- | --- | --- | --- |
| 1 | Two windows as two tabs in one window, `Factory` and `Labs` | `shared/transports/cli/test_iterm_view.py:69` `test_should_open_one_window_when_the_two_tab_settings_are_set` | PASS for the CLI branch (sentence, one `open_window`, one settings read, Labs placeholder). GAP for the pixels: `TC-8.6-01` is the only proof |
| 2 | Setting path printed, view still opens, exit 0 | `test_iterm_view.py:123`; exit 0 end-to-end at `apps/test_cli_app.py:649` | PASS (`Quit iTerm2 …` tail, `ATTACH not in result`, one `open_window`) |
| 3 | Nothing new opens, the command says the view is already there | **attached + pair off**: `test_iterm_view.py:87` `test_should_say_the_view_is_already_there_when_a_view_is_attached`; **attached + pair ready**: `:109` `test_should_say_only_the_view_is_already_there_when_the_pair_is_set` | PASS — the pair-off path carries `ALREADY_ATTACHED` + `TABS_NOT_SET`, one settings read, no `open_window`, and the Labs placeholder; the pair-ready path is the bare sentence with no advice |
| 4 | Manual step named, view still opens, never fails | `test_iterm_view.py:146` `test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting` | PASS (names `3.5.10`, `Update iTerm2 to 3.6 or later`, `ATTACH not in result`) |

Pins added by this round, not one-per-criterion:

| id | Test |
| --- | --- |
| R1 total read | `api/impl/test_macos_iterm_api.py:189` `…when_the_export_is_malformed` — `[truncated-xml]` (`ExpatError`), `[bad-integer]` (`ValueError`), plus the existing `:164` non-plist |
| R1 view survives | `test_iterm_view.py:199` `test_should_still_open_the_view_when_the_settings_read_raises` |
| R3 placeholder first | `test_iterm_view.py:87` asserts the Labs placeholder on the attached path |
| R4 either spelling | `test_macos_iterm_api.py:208` `…[integer-2, string-2, integer-1, text, boolean]` |
| R5 live client only | `api/impl/test_tmux_cli_api.py:366` (attached, exact argv `list-clients -t factory -F '#{client_control_mode}'`), `:381` (empty), `:393` (non-control `0`) |
| R7 reason survives | `test_iterm_view.py:166` `…reason_and_no_advice_when_an_old_iterm2_cannot_open` |
| R8 floor | `test_iterm_view.py:146` asserts `3.6 or later` |

Not asserted: exit 0 for criteria 3 and 4 through `main`. `apps/cli_app.py` wraps every `open_view`
sentence in `Response.ok`, so the exit code cannot differ; criterion 2's CLI test is the only end-to-end
exit-0 check. Accepted as structural, unchanged from round 1.

## 4. Cases

| Check | Command | Result |
| --- | --- | --- |
| GWT hard break | `grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.6-*.md \| grep -v '  $'` | no output after the fix below (exit 1) |
| Machine path | `grep -rn '/Users/\|/home/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| `kill-server` / `send-keys` | `grep -n 'kill-server\|send-keys' …` | no output (exit 1) |
| Cleanup present | `grep -c '^\*\*Cleanup\*\*:' …` | `1, 1, 1, 1` |
| Every block parses | `bash -n` on each ```` ```bash ```` block | `blocks=19 failures=0`, exit 0 |

Sentence drift after R6 and R8:

| Case | Old text | Now |
| --- | --- | --- |
| `TC-8.6-02:81` | `Then run: tmux -L celestia -CC attach -d -t factory.` | `tail -c 80` holds `Quit iTerm2 and open it again, then run: celestia open.` |
| `TC-8.6-02:83` | — | `grep -c 'tmux -L celestia -CC attach -d -t factory'` must print `0` and exit 1 |
| `TC-8.6-04:86` | `Update iTerm2 to 3.7 or later` | `Update iTerm2 to 3.6 or later` |
| `TC-8.6-04:88` | `tail -c 60 … Then run: …attach -d…` | `tail -c 80` holds the `Quit iTerm2 …` tail |
| `TC-8.6-04:90` | — | the `-d` command must be absent |
| `TC-8.6-01` | `OPENED` exactly once | unchanged, still correct: `READY` returns the bare sentence |
| `TC-8.6-03:74` | dependency on another case | now makes its own view with the pair on (`:38-56`), so the bare `ALREADY_ATTACHED` check holds and the case runs alone |

`tests/uat/test-plan.md:519-522` carries the same four sentences: `TC-8.6-02` row quotes the
`Quit iTerm2 …` tail, `TC-8.6-03` row says "with a view attached and the pair on", `TC-8.6-04` row names
`3.6` and "prints no `-d` attach command". No stale quote.

### Case defect fixed in place

`TC-8.6-03:57` had a `**Then**` sentence wrapped over two lines with no hard break, so the first grep
flagged it. The sentence is now on one line ending in two spaces. Content unchanged.

No product defect found. The greps and `bash -n` were re-run after the edit and pass.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No design edit | `git diff --name-only cde9232 d0b14ef` holds only `runtime/celestia/**` and `tests/uat/**`; no `designs/` path | PASS |
| No config key | no `runtime/config/` path and no `factory.toml` change in the commit | PASS |
| No error code | `git diff cde9232 d0b14ef \| grep '^+.*CF[0-9]{3}'` — no match | PASS |
| `plistlib` only in `api/impl` | `grep -rln plistlib runtime/celestia \| grep -v /api/impl/ \| grep -v test_` — no match | PASS |
| No `subprocess` in `shared/domain/` | `grep -rn subprocess runtime/celestia/shared/domain \| grep -v test_` — no match; `test_domain_imports.py` green in the full run | PASS |
| No `subprocess` added to `shared/transports/` | `git diff cde9232 d0b14ef \| grep '^+.*subprocess'` — no match. Pre-existing `install_check.py` and `login_command.py` still call it, unchanged by this Story; the triage accepted the missing structural guard | PASS for this Story |
| `AGENTS.md` not in the commit | `git show --name-only --format= d0b14ef \| grep -c '^AGENTS.md$'` → `0`. The shared tree's `AGENTS.md` is modified in the working tree before this work and was not touched | PASS |

## 6. Verdict

**PASS.**

The four gates match the stated baseline. All five requested mutations are killed, each by the test the
triage asked for: R1's two parse fault classes, R2's attached-plus-pair-off sentence, R4's `"2"`
spelling, R5's non-control client, R6's `-d` tail. The attached-plus-pair-off path now carries advice at
`test_iterm_view.py:87`. One case defect (a missing GWT hard break in `TC-8.6-03`) was fixed; no case
quotes a sentence R6 or R8 changed.

## 7. Unrun list

| Item | Why not run here |
| --- | --- |
| `TC-8.6-01` … `TC-8.6-04` | Need `factory-lab` with its window up; this phase runs no VM and started no runner |
| The screen proof of criterion 1 (two tabs in one window) | `cua-vm` screenshot plus `count tabs of window 1` only; no unit test can see it |
| A real `defaults export` and `plutil` | Unit tests use `FakeRun`; the guest run proves the real argv and the XML body |
| iTerm2 below 3.6 whose pair was written by hand answers `READY` | Disclosed by the builder, not a triage id; needs a `P4` order decision |
| Two reads on one `open` can spend up to 120 s before the window | Needs a shorter tuned read timeout, a design number |
| `defaults export` decoded as UTF-8 text before `plistlib` | A binary answer now fails safe into advice; changing `Run`'s type is a wider edit |
| No structural test forbids `subprocess` in `shared/transports/` | Pre-existing layer-guard gap, accepted for the epic-close sweep |
