# Blind Hunter — Story 9.8, round 1

Lens: Blind Hunter. Object: `git diff a2ddf5ea..c0f3e940` on `feat/9-8-commands-end-sentence`
(head `c0f3e940`, "feat(cli): end stop, status and open with a sentence"). Story 9.8
(`epics.md:2403-2422`, CAP-8, FR-43, NFR-7). Spec: `spec-9-8-every-command-ends-with-a-sentence.md`.

Method: read the diff and every file it reaches (`cli_app.py`, `runner_commands.py`, `iterm_view.py`,
`macos_iterm_api.py`, `macos_launchd_api.py`, `iterm_api.py`, `launchd_api.py`, `tmux_api.py`,
`tmux_cli_api.py`, the two design rows it changes, the new tests). Read-only, no edits.

Verification run: `pytest runtime/celestia/shared/transports/cli/test_iterm_view.py
runtime/celestia/shared/api/impl/test_macos_iterm_api.py runtime/celestia/apps/test_cli_app.py` →
`127 passed in 2.11s`.

Lens question: **what could a wrong implementation still pass?** Every finding below answers it.

Counts: **1 high, 4 medium, 4 low.**

## Findings

### H1 — high — any iTerm2 window counts as the Factory view

`runtime/celestia/shared/transports/cli/iterm_view.py:78`

```python
    if iterm.window_open():
        return ViewAnswer(_after(ALREADY_ATTACHED, state, settings))
```

Wrong: `MacosItermApi.window_open()` asks `count of windows of process "iTerm2"` (`macos_iterm_api.py:22-29`).
It answers True for **any** iTerm2 window: a shell the User keeps open, or even the Settings window.
The User closes the Factory tab (the runner then reopens the tmux window, but no client attaches), keeps
iTerm2 open, runs `celestia open`, and gets
"The Factory view is already open in iTerm2, so nothing new was opened." Nothing opens, the Labs
placeholder is skipped, and a repeat run never fixes it. The code replaces one wrong signal
(`tmux.view_attached()`, true for a stale client) with a worse one (true for an unrelated window).
The design it claims to follow says "opens nothing when a view is already attached"
(`03-ingress-api/user-control.md:26`); a window is not an attachment.

Why it passes: the only new tests set a bare boolean — `FakeIterm(window=True)` at
`test_iterm_view.py:112,134` — so no test asks whether the window is the Factory view. The one AC case
(`test_iterm_view.py:145-150`, iTerm2 closed with a stale client) passes too.

Smallest fix: require both signals, which also answers H6.

```python
    if iterm.window_open() and tmux.view_attached():
```

A stale client with the app closed → opens. An unrelated window with no client → opens. Both true →
"already open" is a true sentence.

### H2 — medium — a failed window probe is read as "no window", so `open` adds dead windows

`runtime/celestia/shared/api/impl/macos_iterm_api.py:62-70`

```python
    def window_open(self) -> bool:
        """An iTerm2 window exists; the probe never launches the app and a fault answers False."""
        ...
        except FactoryError:
            return False
```

Wrong: the probe needs Automation → **System Events**, and `count of windows of process` also needs
Accessibility trust for the caller. A denied or unanswered probe is indistinguishable from "no window".
The caller then opens another window, and `attach -d` detaches the old one, which is left as a dead
iTerm2 window. Repeat `celestia open` → more dead windows. This is the silent-degradation shape the
Story exists to remove. Two secondary effects: the probe is a **new** TCC prompt on first use (the
design says macOS asks once, for iTerm2 — `user-control.md:27`), and it costs up to `OSASCRIPT_TIMEOUT`
= 60 s (`timings.py:144`) before the real open starts.

Why it passes: `test_macos_iterm_api.py:185-194` asserts `False` for a refused probe — the test pins the
wrong answer. `open_view` cannot see the difference at all.

Smallest fix: let the API say "unknown" and treat unknown as "do not open a second window":

```python
    def window_open(self) -> bool | None:   # None = the probe could not answer
```

then `if iterm.window_open() is not False and tmux.view_attached():` or fall back to
`tmux.view_attached()` when the probe answers None. At minimum, document the System Events permission
in the design's First-run row.

### H3 — medium — a refused view after a good `start` hides that the Factory started

`runtime/celestia/apps/cli_app.py:345-350`

```python
def _with_view(response: Response, view: ViewAnswer) -> Response:
    """The start's answer with the view's sentence; a refused view is `CF613` and nothing else is lost."""
    if view.failed:
        return Response.failure(ErrorCode.VIEW_FAILED, view.sentence)
```

Wrong: `Response.failure` takes no `data` (`utils/response.py:18-19`), so the start's message and every
field of its data are dropped. After a successful `celestia start` the User sees only
`Open the Factory view with: tmux ... (iTerm2 refused the command).` and exit 1. The sentence claims
nothing was started; the Factory is running. CAP-8 is "a finished command never looks broken" — this
turns a good start into a broken-looking one. The docstring's "nothing else is lost" is false.

Why it passes: `test_cli_app.py:918-938` asserts the exit code and the printed line only, never that
`Started` or the start's data survived.

Smallest fix: keep one sentence, keep the start's fact:

```python
        return Response.failure(ErrorCode.VIEW_FAILED, f"Started. {view.sentence}")
```

### H4 — medium — `open_window` still promises a returned reason but now raises

`runtime/celestia/shared/domain/apis/iterm_api.py:9-13`

```python
    def open_window(self, command: str) -> str | None:
        """Open a window with the default profile that runs `command`.

        Returns None when the window opened; else the reason in plain words.
```

Wrong: `MacosItermApi.open_window` now raises `FactoryError(CF613)` for a refusal, a timeout and a
missing tool (`macos_iterm_api.py:50-60,84-97`). The domain contract does not name the raise, so an
implementation written to the docstring would **return** the reason, `open_view` would take
`if reason is not None:` (`iterm_view.py:91`), `failed` would stay False, and `celestia open` would
exit 0 on exactly the refusal AC 4 says must answer `CF613`. No test would catch that: the new test
injects a `FactoryError` from a fake (`test_iterm_view.py:351-365`), not a returned reason.

Smallest fix: say the raise in the protocol docstring ("raises `CF613` when iTerm2 refuses or does not
answer") and keep the returned string for the missing-app advice only, or narrow the return to that one
case explicitly.

### H5 — medium — three design rows now contradict the code; the Story needs `bmad-correct-course`

- `designs/03-ingress-api/user-control.md:23`: "Every other command prints \"the Factory runner is not
  running\" and exits 1". `celestia status` now prints `Stopped. No Agent runs.` and exits 0.
- `designs/03-ingress-api/user-control.md:26`: "... or when macOS refuses the automation, the CLI prints
  the attach command instead and still exits 0". It now answers `CF613` and exits 1, for `open` and for
  `start`.
- `designs/04-egress-api/macos-host.md:31`: "automation refused (`osascript` exit ≠ 0, reason = last
  stderr line)". The code now always says `iTerm2 refused the command` (`macos_iterm_api.py:33`), by
  design, because the last stderr line is the raw AppleScript text the Story forbids.

Wrong: Policy says a code/design conflict stops and is proposed with `bmad-correct-course`, never left
silent. The ACs in `epics.md` win here, so the code is right and the rows are stale; but the Story is
not complete until the correction is approved.

Smallest fix: one change proposal that updates those three rows (and the First-run row, H2), then the
Story's Verification notes it.

### H6 — low — `tmux.view_attached` is dead, and its docstring promises the rule nothing enforces

`runtime/celestia/shared/domain/apis/tmux_api.py:40-42`

```python
    def view_attached(self) -> bool:
        """True when an iTerm2 control client is attached, so `open` must not add a second window."""
```

Wrong: the only production caller was removed by this diff; `TmuxCliApi.view_attached`
(`tmux_cli_api.py:225`) and its three tests remain. `report-build-9-8.md:32` keeps it on purpose, but
AGENTS section 10 says delete, not deprecate, and the leftover method documents a rule the code no
longer follows — an invitation to reintroduce either bug.

Smallest fix: use it in H1's conjunction (preferred, because it is the missing half), or delete the
protocol method, the implementation and the tests.

### H7 — low — the stopped answer has 2 of the 8 documented `data` fields

`runtime/celestia/shared/transports/cli/runner_commands.py:290`

```python
    return Response.ok(ErrorCode.OK.message, {"state": "stopped", "summary": HEADLINES["stopped"]})
```

Wrong: `StatusPresenter.to_data()` (`modules/control/models/presenters/status_presenter.py:47-57`)
documents `state`, `summary`, `agents`, `budget_used`, `open_escalations`, `guard`, `health_problems`,
`runtime_sha`. A `celestia status --json` consumer that reads `data.agents` or `data.guard` now finds
nothing. Nothing in the repo reads those fields today, so this is a contract question, not a live
break — but the AC test asserts only the exit code and the first line
(`test_cli_app.py:380-395`), so a shape change is invisible.

Smallest fix: state the stopped shape in `03-ingress-api/user-control.md` (or answer the same keys with
empty values).

### H8 — low — view scripts collect at `~/.celestia`, the parent of every Factory home

`runtime/celestia/shared/api/impl/macos_iterm_api.py:48`

```python
        self._script_folder = script_folder or Path.home() / ".celestia"
```

Wrong: the file location is not the Factory home (`~/.celestia/<repo>/`); it is the shared parent of
all of them. `mkdir` also creates that directory 0755 when it is absent. `finally` deletes the file on
every exception path, but SIGKILL or a power loss leaves `view-*.applescript` there for good, and no
cleanup looks at that folder. The design only says "a file" (`macos-host.md:25`).

Smallest fix: let the CLI pass a folder inside the Factory home (e.g. `<home>/tmp`), or write the
location into the design and add it to whatever clears the home.

### H9 — low — `is_loaded` reads any `launchctl` failure as "no job", so an SSH `status` says stopped

`runtime/celestia/shared/api/impl/macos_launchd_api.py:71-79`

```python
    def _loaded(self, label: str) -> bool:
        """True while launchd knows the label; a `launchctl` that does not answer keeps the fallback."""
        try:
            return self._launchctl("print", f"gui/{self._uid}/{label}").returncode == 0
        except FactoryError:
            return True
```

Wrong: only a `FactoryError` keeps the fallback. Any other nonzero exit means "not loaded", including
`launchctl print gui/<uid>/<label>` failing with "Could not find domain" in an SSH session that has no
GUI domain. So `celestia status` over SSH, while the runner is starting or wedged, answers
`Stopped. No Agent runs.` with exit 0 — the one case the new docstring says must keep `CF601`
(`runner_commands.py:274-282`). The AC's own UAT runs on the host GUI session, so it passes.

Smallest fix: treat only launchctl's "Could not find service" (exit 113) as not loaded; any other
failure keeps `True`, as the docstring already promises.

## Answers to the questions asked

| Question | Answer |
| --- | --- |
| `window_open` | Real probe, but it answers for the whole app, not the Factory view (H1). Builds a window-free check at the price of two new TCC gates and a silent False (H2). |
| Stopped `status` | Behaviour matches AC 2 and exit 0. Shape is narrower than the live answer (H7); `_loaded` over-reports "not loaded" over SSH (H9). |
| Stale client | The AC case is right and tested (`test_iterm_view.py:146`). The reverse case — window open, no client — is wrong and untested (H1). |
| `CF613` | Raised on refusal, timeout and a missing `osascript`; no AppleScript text leaks; exit 1 through `Status.FAILED`. But a `start` loses its own result (H3) and the domain contract still permits a silent exit 0 (H4). |
| `osascript <file>` | Correct: `mkstemp` 0600, file deleted in `finally` on every path, argv is `["osascript", path]`, the script text is never in the message. Location and crash leak are the only defects (H8). |
| `tmux.view_attached` | Unused in production, still in the protocol, impl and tests. It is the right half of the fix for H1, not dead weight to delete alone (H6). |
| Design package | Three rows contradict the new behaviour; needs an approved `bmad-correct-course` (H5). |

## Not verified

- No run on `factory-lab`: no automation prompt, no System Events/Accessibility denial, no unrelated
  iTerm2 window. H1 and H2 are read from the code and from the AppleScript source text.
- `launchctl print` exit codes over SSH (H9) are not measured here.
