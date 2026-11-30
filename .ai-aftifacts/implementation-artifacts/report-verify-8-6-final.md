# Verify report — Story 8.6, final round

Branch `feat/8-6-one-window-two-tabs`, head `e83f34d`, base `ad65b78`. Commits on the branch: `cde9232`,
`d0b14ef`, `e83f34d`. Sources: `triage-8-6-r2.md` (S1-S5, T1, T2), `report-build-8-6-r3.md`.

Commands ran in `/tmp/verify-8-6-final` (`e83f34d`). The shared tree was not switched, no product file was
edited, and no VM was touched.

## 1. Gates at `e83f34d`

| Gate | Command | Result | Exit |
| --- | --- | --- | --- |
| Format | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1136 files already formatted` | 0 |
| Lint | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| Unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5980 passed in 375.55s (0:06:15)` | 0 |
| Installer | `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` | 0 |

Both counts match the brief's baseline (5,980 pytest, 36 node). `git stash list` is empty.

## 2. Mutations

Applied in `/tmp/verify-8-6-final`, the named tests ran, the file was restored with `git checkout --`,
and every `__pycache__` was removed after each restore. `git status --porcelain` printed nothing after
each restore.

### S1 — write the placeholder before the attached check

`shared/transports/cli/iterm_view.py`: `open_placeholder` moved above `view_attached()`.

```text
E         Left contains one more item: ('Labs', 'No Lab runs yet. The Delivery Manager opens one for each Story.')

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_say_the_view_is_already_there_when_a_view_is_attached
FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_say_only_the_view_is_already_there_when_the_pair_is_set
2 failed, 19 passed in 0.13s
```

KILLED on both attached paths.

### S2 — widen the guard back to `Exception`

`iterm_view.py:91`: `except OSError, subprocess.TimeoutExpired, FactoryError:` → `except Exception:`.

```text
>       with pytest.raises(RuntimeError, match="a bug"):
E       Failed: DID NOT RAISE RuntimeError

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_raise_a_programming_error_from_the_settings_read
1 failed, 20 passed in 15.99s
```

KILLED.

### S3 — drop the `" 2"` spelling

`shared/api/impl/macos_iterm_api.py` `_mode`: an untrimmed string is refused before the numeric parse.

```text
E       AssertionError: assert None == 2
E        +  where None = ItermTmuxSettings(version='3.7.3', open_tmux_windows_in=None, auto_hide_client_session=None).open_tmux_windows_in

FAILED runtime/celestia/shared/api/impl/test_macos_iterm_api.py::test_should_read_the_tmux_window_mode_in_either_spelling[padded-2]
1 failed, 27 passed in 15.46s
```

KILLED. The other nine spellings stay green, so the one spelling is what the case pins.

### S5 — put the version check before the pair check

`shared/domain/rules/tmux_tabs.py`: the `NO_SETTING` branch moved above the `READY` branch.

```text
E       AssertionError: assert <TmuxTabsState.NO_SETTING: 'no-setting'> is <TmuxTabsState.READY: 'ready'>

FAILED runtime/celestia/shared/domain/rules/test_tmux_tabs.py::test_should_answer_ready_when_an_old_iterm2_has_the_pair_set
1 failed, 40 passed in 0.06s
```

KILLED. The triage's example (old iTerm2, pair off) cannot fail under a version-first order; the pair-on
input the builder added is the one that pins the order.

## 3. AC map at `e83f34d`

| # | Criterion | Test (file:line) | Result |
| --- | --- | --- | --- |
| 1 | Two windows as two tabs in one window, `Factory` and `Labs` | `shared/transports/cli/test_iterm_view.py:72` `test_should_open_one_window_when_the_two_tab_settings_are_set` | PASS for the CLI branch (sentence, one `open_window`, one settings read, Labs placeholder on the open path). GAP for the pixels: `TC-8.6-01` is the only proof |
| 2 | Setting path printed, view still opens, exit 0 | `test_iterm_view.py:125`; exit 0 end-to-end at `apps/test_cli_app.py:649` | PASS (`Quit iTerm2 …` tail, `ATTACH not in result`, one `open_window`, one placeholder) |
| 3a | Attached + pair off | `test_iterm_view.py:90` `test_should_say_the_view_is_already_there_when_a_view_is_attached` | PASS — `ALREADY_ATTACHED` plus `TABS_NOT_SET`, one settings read, no `open_window`, **no tmux window written** (`placeholders == []`), so "nothing new was opened" is true |
| 3b | Attached + pair ready | `test_iterm_view.py:110` `test_should_say_only_the_view_is_already_there_when_the_pair_is_set` | PASS — bare `ALREADY_ATTACHED`, no advice, `placeholders == []` |
| 4 | Manual step named, view still opens, never fails | `test_iterm_view.py:148` `test_should_name_the_manual_step_when_iterm2_is_older_than_the_tab_setting` | PASS (names `3.5.10`, `Update iTerm2 to 3.6 or later`, `ATTACH not in result`) |

Pins from this round:

| id | Test |
| --- | --- |
| S1 attached view untouched | `test_iterm_view.py:90` and `:110`, the `placeholders == []` asserts |
| S2 fault list | `test_iterm_view.py:210` `test_should_still_open_the_view_when_the_settings_read_raises[os-error, timeout, factory-error]` |
| S2 no blanket guard | `test_iterm_view.py:225` `test_should_raise_a_programming_error_from_the_settings_read` |
| S3 spellings | `api/impl/test_macos_iterm_api.py:230`, ten cases (`integer-2`, `string-2`, `padded-2`, `float-2`, `string-float-2`, `integer-1`, `fraction`, `string-fraction`, `text`, `boolean`) |
| S4 read `OSError` | `test_macos_iterm_api.py:243` (`defaults`), `:257` (`plutil`) |
| S5 pair before version | `shared/domain/rules/test_tmux_tabs.py:104` |

Not asserted: exit 0 for criteria 3 and 4 through `main`. `apps/cli_app.py` wraps every `open_view`
sentence in `Response.ok`, so the exit code cannot differ; criterion 2's CLI test is the only end-to-end
exit-0 check. Accepted as structural, unchanged since round 1.

## 4. Cases — T1 and T2 (verifier-owned)

| id | Case | Change |
| --- | --- | --- |
| T1 | `TC-8.6-03` | `open -a iTerm` removed from the Given, so the case starts with iTerm2 quit, writes the pair, and lets the CLI's own AppleScript create the only window; `windows-before` now reads `1`. Header states that reason |
| T2 | `TC-8.6-02` | after the open: `wait_until.sh 60 1` on one control-mode client, then `list-clients -t factory -F '#{client_control_mode}'` into `tc-8602-clients.txt`; "the view did open anyway" now requires one `1` there, the window count kept as a second datum |
| T2 | `TC-8.6-04` | the same client read and assertion, into `tc-8604-clients.txt` |

Two further edits in the same class, reported rather than requested:

- `TC-8.6-01` carried T1's defect: it also ran `open -a iTerm` and then asserted `count windows` is `1`.
  That command removed; the CLI's AppleScript now starts iTerm2, and the header says so.
- `TC-8.6-01` read the window and tab counts before the tmux client could attach, so `count tabs of
  window 1` could read `1`. It now waits on one control-mode client first (the TC-03 pattern) and keeps
  the client row as evidence.

Kept from round 2: the `TC-8.6-03` `**Then**` line join. `TC-8.6-02`/`-04` still run `open -a iTerm`
before the pair is written; the plain window there is harmless now that the pass condition is the live
client, and `TC-8.6-04` needs iTerm2 running across the bundle-plist edit.

`tests/uat/test-plan.md:519-522`: the `TC-8.6-02` and `TC-8.6-04` rows now name the control-mode client
instead of "the view opened anyway" and "opens the view". `TC-8.6-01` and `TC-8.6-03` rows still match
their cases.

| Check | Command | Result |
| --- | --- | --- |
| GWT hard break | `grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.6-*.md \| grep -v '  $'` | no output (exit 1) |
| Machine path | `grep -rn '/Users/\|/home/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| `kill-server` / `send-keys` | `grep -n 'kill-server\|send-keys' …` | no output (exit 1) |
| Cleanup present | `grep -c '^\*\*Cleanup\*\*:' …` | `1, 1, 1, 1` |
| Every block parses | `bash -n` on each ```` ```bash ```` block | `blocks=19 failures=0`, exit 0 |
| `open -a iTerm` left only where harmless | `grep -n 'open -a iTerm' …` | `TC-8.6-02:56`, `TC-8.6-04:48` only |

Risk to watch in the VM run, not a defect this phase can settle: `TC-8.6-01` and `TC-8.6-03` assert
`count windows` is `1` after a CLI-initiated launch of a quit iTerm2. If iTerm2 restores a window of its
own on that launch, the count reads `2` and the assertion — not the product — is wrong. The case already
saves `tc-8601-clients.txt` / `tc-8603-clients.txt`, so the run can tell the two apart: a live client with
`2` windows means the case's count needs the delta form.

No product defect found.

## 5. Claim check

| Claim | Evidence | Result |
| --- | --- | --- |
| No design edit | `git diff --name-only ad65b78 e83f34d` holds only `runtime/celestia/**` and `tests/uat/**`; no `designs/` path | PASS |
| No config key | no `runtime/config/` path and no `factory.toml` change across the three commits | PASS |
| No error code | `git diff ad65b78 e83f34d \| grep '^+.*CF[0-9]{3}'` — no match | PASS |
| `plistlib` only in `api/impl` | `grep -rln plistlib runtime/celestia \| grep -v /api/impl/ \| grep -v test_` — no match | PASS |
| No `subprocess` in `shared/domain/` | `grep -rn subprocess runtime/celestia/shared/domain \| grep -v test_` — no match; `test_domain_imports.py` green in the full run | PASS |
| No `subprocess` added to `shared/transports/` | **Falsified**: `git diff ad65b78 e83f34d` adds `import subprocess` and `except OSError, subprocess.TimeoutExpired, FactoryError:` to `shared/transports/cli/iterm_view.py` (S2) | DEVIATION — authorised by S2, no process call |
| `AGENTS.md` not in any commit on the branch | `git log --name-only ad65b78..e83f34d \| grep -c '^AGENTS.md$'` → `0`; the modified `AGENTS.md` is uncommitted working-tree state that predates this work | PASS |

### The deviation, in full

`iterm_view.py:1` now imports `subprocess`, only to name `subprocess.TimeoutExpired` in the fault tuple;
the module runs no process. `shared/transports/cli/install_check.py` and `login_command.py` already call
`subprocess` before this branch, and no test forbids it in `shared/transports/` (the triage accepted that
guard gap for the epic-close sweep). So the literal claim fails and the layer rule the repo enforces —
`shared/domain/` may not reach outside the process — still holds.

An import-free fix exists if the leader wants the layer clean: `MacosItermApi.tmux_settings` already
catches `TimeoutExpired` on both reads and never raises it, so `_tmux_tabs_settings` could catch
`OSError, FactoryError` only; the `timeout` case of the parametrized test would then describe an
impossible fault and should be dropped. Not applied here: the verifier does not edit product code.

## 6. Verdict

**PASS**, with one claim deviation for the leader to accept or revert: an `import subprocess` in
`shared/transports/cli/iterm_view.py`, authorised by triage S2, naming an exception type only.

The gates match the baseline. All four requested mutations die, each by the test the triage named: S1 on
both attached paths, S2 on the programming-error test, S3 on the `padded-2` spelling, S5 on the pair-on
order. Criterion 3 is pinned on both attached paths and the attached view writes no tmux window. T1 and
T2 are applied, plus the same T1 defect and a missing client wait in `TC-8.6-01`; both case greps and
`bash -n` on all 19 blocks pass.

## 7. Unrun list

| Item | Why not run here |
| --- | --- |
| `TC-8.6-01` | Needs `factory-lab` with its window up, a GUI Terminal and `cua-vm`; this phase starts no VM |
| `TC-8.6-02` | Same, plus a real `defaults export` / `plutil` read |
| `TC-8.6-03` | Same; needs the first view still attached |
| `TC-8.6-04` | Same, plus the bundle-plist edit and its restore to `3.7.3` |
| Criterion 1's pixel proof (two tabs in one window) | Screen fact only: `cua-vm` screenshot read against `count tabs of window 1` |
| `TC-8.6-01` / `TC-8.6-03`'s `count windows == 1` after a CLI-initiated iTerm2 launch | Depends on whether a fresh AppleScript launch restores an iTerm2 window; the run decides, the client row tells the two apart |
| Real `defaults export` output and its `plistlib` parse | Unit tests use `FakeRun`; only the guest proves the real XML body |
| The three disclosed, unfixed items (120 s read budget, UTF-8 decode, transport guard gap) | Named by `triage-8-6-r2.md` as accepted; not this Story's contract |
