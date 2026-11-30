# Verify report — Story 8.6, micro-fix gate re-run

Branch `feat/8-6-one-window-two-tabs`, head `5302267`, previous head `e83f34d`. Commit:
`refactor(view): keep the process types in the API`. Gates only; the case set and the AC map were not
re-opened.

Commands ran in `/tmp/verify-8-6-micro` (`5302267`). The shared tree was not switched and no product file
was edited.

## 1. Gates at `5302267`

| Gate | Command | Result | Exit |
| --- | --- | --- | --- |
| Format | `uv run --no-project --with ruff==0.17.3 ruff format --check` | `1136 files already formatted` | 0 |
| Lint | `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` | 0 |
| Unit | `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` | `5979 passed in 363.44s (0:06:03)` | 0 |
| Installer | `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` | 0 |

5,979 is the brief's baseline: `e83f34d`'s 5,980 less the deleted `timeout` parametrize row. `git stash
list` is empty.

## 2. The two remaining faults still give advice and still open the view

Test: `test_iterm_view.py:208` `test_should_still_open_the_view_when_the_settings_read_raises`, which
asserts the sentence starts `Opened the Factory view in iTerm2, but iTerm2 will not show`, names
`iTerm2 → Settings → General → tmux`, and that `open_window` ran once (`commands == [ATTACH]`).

### Drop `OSError`

`iterm_view.py`: `except OSError, FactoryError:` → `except FactoryError:`.

```text
        if self.error is not None:
>           raise self.error
E           OSError: defaults did not run

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_still_open_the_view_when_the_settings_read_raises[os-error]
1 failed, 19 passed in 0.04s
```

RED. The `os-error` row is the only failure, so `OSError` is what carries that row: without the catch the
read raises out of `open_view` and no view opens.

### Drop `FactoryError`

`iterm_view.py`: `except OSError, FactoryError:` → `except OSError:`.

```text
        if self.error is not None:
>           raise self.error
E           celestia.utils.factory_error.FactoryError: the read failed

FAILED runtime/celestia/shared/transports/cli/test_iterm_view.py::test_should_still_open_the_view_when_the_settings_read_raises[factory-error]
1 failed, 19 passed in 15.39s
```

RED, same shape. Both files were restored with `git checkout --`, `__pycache__` cleared, and
`git status --porcelain` printed nothing after each restore.

Unmutated at head, the same file is `20 passed in 15.95s`.

Pins that stay green and were not mutated here: `test_should_raise_a_programming_error_from_the_settings_read`
(`:223`) still proves a `RuntimeError` escapes, so the guard is still narrow.

## 3. Diff `e83f34d..5302267`

`git diff --name-only e83f34d 5302267`:

```text
runtime/celestia/shared/transports/cli/iterm_view.py
runtime/celestia/shared/transports/cli/test_iterm_view.py
```

`git diff --stat` — 2 files, `5 insertions(+), 6 deletions(-)`. Nothing else on the branch moved: no
`designs/`, no `runtime/config/`, no `AGENTS.md` in any commit from `ad65b78` to `5302267`
(`git log --name-only ad65b78..5302267 | grep -c '^AGENTS.md$'` → `0`).

The import is gone: `grep -n subprocess runtime/celestia/shared/transports/cli/iterm_view.py` prints
nothing (exit 1), and the module now reads

```python
    except OSError, FactoryError:
```

The only other `subprocess` users under `shared/transports/` are the pre-existing
`install_check.py` and `login_command.py`, untouched by this branch. `plistlib` still appears only under
`api/impl/` outside tests.

The deleted row is the `timeout` id and the `import subprocess` in the test file; the docstring now says
a timeout never reaches this boundary because `MacosItermApi` catches its own — which
`macos_iterm_api.py:79,106` do (`except subprocess.TimeoutExpired, OSError` on both reads).

## 4. Does the AC map at `e83f34d` still hold?

Holds unchanged in content. Every criterion test still passes its assertions; the only movement is
one line up in `test_iterm_view.py` because a parametrize row was removed:

| # | Test at `e83f34d` | Test at `5302267` | Result |
| --- | --- | --- | --- |
| 1 | `test_iterm_view.py:72` | `:71` | PASS (branch); pixels stay a UAT-only proof |
| 2 | `test_iterm_view.py:125` + `apps/test_cli_app.py:649` | `:124` + `:649` | PASS |
| 3a attached + pair off | `test_iterm_view.py:90` | `:89` | PASS |
| 3b attached + pair ready | `test_iterm_view.py:110` | `:109` | PASS |
| 4 | `test_iterm_view.py:148` | `:147` | PASS |

The S2 pin keeps its name and its role; its fault list is now `[os-error, factory-error]`, and the
`factory-error` row plus the `os-error` row above are what pin it.

## 5. Verdict

**PASS.**

The gates match the baseline (5,979 pytest, 36 node, format and lint clean). The guard still converts both
faults an `ItermApi` can raise at this boundary into advice and still opens the view, and still lets a
programming error surface. The diff touches only the guard and its test, the `import subprocess` is gone
from `shared/transports/cli/iterm_view.py`, and the AC map at `e83f34d` holds with its line numbers one up.

Unchanged from the last report: the four UAT cases are still `NOT RUN` (they need `factory-lab`), and the
criterion-1 pixel proof plus the `count windows == 1` assumption are still settled only by that run.
