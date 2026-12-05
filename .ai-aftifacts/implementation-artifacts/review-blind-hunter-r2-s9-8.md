# Blind Hunter — Story 9.8, round 2

Lens: Blind Hunter. Object: `git diff c0f3e940..4cf437ea` on `feat/9-8-commands-end-sentence`
(head `4cf437ea`, "fix(cli): judge the Factory view by its window and client"), with
`a2ddf5ea..4cf437ea` as context. Story 9.8 (`epics.md:2403-2422`, FR-43, NFR-7).

Method: read the round-2 diff and every file it reaches: `iterm_view.py`, `macos_iterm_api.py`,
`macos_launchd_api.py`, `iterm_api.py`, `timings.py`, `cli_app.py`, `runner_commands.py`,
`tmux_cli_api.py`, the four design rows, the spec, the build report and the UAT case. Read-only,
no edits. Round-1 rows are not repeated unless the round-2 fix is wrong.

Verification run: `pytest` on the five touched test files → **200 passed in 3.46 s**.

Verification measured on the host (macOS 26.7.3):
`launchctl print gui/$(id -u)/<missing>` → exit **113**, `launchctl print gui/999999/<missing>` →
exit **112**. So the `_loaded` 113 rule is right, and a missing GUI domain correctly keeps `CF601`.

Lens question: **what still passes while it is wrong, and what does each fix break?**

Counts: **2 high, 4 medium, 3 low.**

## Findings

### B1 — high — the 2 s probe bound cannot outlive the first `System Events` prompt, so the both-signal fix never fires

`runtime/celestia/shared/domain/constants/timings.py:143`

```python
ITERM_PROBE_TIMEOUT = timedelta(seconds=2)
```

and `runtime/celestia/shared/api/impl/macos_iterm_api.py:67`

```python
            completed = self._run_script(WINDOW_PROBE_SCRIPT, ITERM_PROBE_TIMEOUT.total_seconds())
```

Wrong: `WINDOW_PROBE_SCRIPT` sends an Apple event to `System Events` (`macos_iterm_api.py:22-29`), and
that send needs a separate Automation grant. On first use macOS shows
`"<the calling app>" wants access to control "System Events"`. A person cannot read and answer that
dialog in 2 s, so the probe is killed unanswered, the grant is not recorded, and the probe answers
`None`. The probe is the **first** `osascript` call in the process (`iterm_view.py:82` runs before
`open_window` at `:87`), so this prompt is always the first one. Consequence:

- `window_open()` answers `None` on every run,
- `open_view`'s `is True` test never passes, so `ALREADY_ATTACHED` becomes unreachable in production,
- every `celestia open` (and every `start` with `open_iterm_on_start`) opens another window, and `-d`
  detaches the view that was live, leaving a dead window behind. That is the exact defect the Story
  exists to remove, now on the default path.
- `user-control.md:27` promises "once to let it read `System Events` … the User allows both"; the User
  can never answer that prompt through the product.

Why it passes: every test fakes an instant answer (`test_iterm_view.py:66-68` returns the attribute;
`test_macos_iterm_api.py` injects a `CompletedProcess`), and the UAT case makes the grant a
precondition (`TC-9.8-01:46`), so the first-run path is never observed by any test.

Smallest fix: make "unknown" follow the client, and stop paying for the probe when nobody is attached:

```python
    if tmux.view_attached() and iterm.window_open() is not False:
```

The probe then runs only when a control client exists, a plain `open` on a fresh machine never raises
the dialog, and an unanswered probe keeps the view instead of detaching it. The spec already accepts
the residual case (a stale client in a User window reads as open,
`test_should_treat_a_stale_client_with_a_user_window_as_open_when_both_signals_are_true`), so this
loses nothing the Story claims.

### B2 — high — the round-1 design fix edits four design files in the build, with no `bmad-correct-course`

`designs/03-ingress-api/user-control.md:23,26,27`, `designs/04-egress-api/macos-host.md:27-31`,
`designs/01-project-structure/shared-domain.md:141`, `designs/01-project-structure/configuration.md:113`

```markdown
| First run | macOS asks once to let the calling app (Terminal, iTerm2 or Claude Code's shell) control iTerm2, and once to let it read `System Events` for the window probe; the User allows both |
```

and `spec-9-8-…md`, `## Fix round 1`: "Round 1 corrected those rows in place."

Wrong: `AGENTS.md` Policy says "Never edit the intent, PRD, architecture or design docs under
`.ai-aftifacts/planning-artifacts/` during build; propose the change with `bmad-correct-course` for the
User to approve." Round-1 H5 asked for exactly that proposal. Round 2 wrote the edit instead, and no
approved proposal exists in the repo. This is the Blind Hunter's core failure: once the contract is
edited to match the code, any behaviour passes review. The row at `user-control.md:26` is now the only
document that says `celestia start` exits 0 on a refused view (see B3); it is a build artifact, not an
approved decision.

Why it passes: the diff looks like tidy documentation, and all four rows are factually consistent with
the code, so a reader finds no contradiction.

Smallest fix: revert the four design files to `c0f3e940`, and raise one `bmad-correct-course` change
proposal that carries the same wording for the User to approve. Content is right; the route is not.

### B3 — medium — a refused view on `start` now carries no `CF` code, which AC 4 asks for

`runtime/celestia/apps/cli_app.py:345-354`

```python
    return Response.ok(
        response.message,
        (response.data or {}) | {"summary": f"{plain_summary(response)} {view.sentence}"},
    )
```

Wrong: `_with_view` no longer reads `view.failed` at all. So `celestia start` with a refused view
answers `CF000` and exit 0, while AC 4 says "**Given** the view cannot open / **Then** the answer
carries a `CF` code, one sentence, and no raw AppleScript error" (`epics.md:2420-2422`). The AC does
not name a command, and `start` opens the view. The round-1 H3 loss (the start's fact) is fixed; a new
loss replaces it (the code). `error-codes.md:61` maps `CF613` to failed/exit 1, so exit 0 and "carries
a `CF` code" cannot both hold. The spec's AC table quietly rewords the criterion to `open` alone, and
the design row that legalises the change is B2's unapproved edit.

Why it passes: the new test asserts only the printed line and the exit code
(`test_cli_app.py:936-940`); nothing asserts `start --json`'s `code`, so any code passes.

Smallest fix: keep the fact and the code:

```python
        return Response(ErrorCode.VIEW_FAILED, f"Started. {view.sentence}", response.data)
```

If the User prefers exit 0, then the AC itself needs the correction, not only the design row.

### B4 — medium — an immediate second `open` adds a window and detaches the live view

`runtime/celestia/shared/transports/cli/iterm_view.py:82-98`

```python
    if iterm.window_open() is True and tmux.view_attached():
        return ViewAnswer(_after(ALREADY_ATTACHED, state, settings))
```

Wrong: `osascript` returns as soon as iTerm2 created the window
(`macos_iterm_api.py:58-59`); the `sh -lc tmux -CC attach` in that window has not run yet, so no
control client exists when the CLI exits. `celestia start` then `celestia open`, or two `open`s a few
seconds apart, therefore read window `True` + client `False` and open a **second** window; `-d`
detaches the first. Repeat → a trail of dead windows, which is H1/H2's shape. Before the fix the
window alone said "already open" and no second window appeared. Nothing waits for the client the way
`_session_missing` waits for the session (`:147-155`).

Why it passes: the fakes decide both signals instantly and no test runs `open_view` twice.

Smallest fix: after a successful `open_window`, poll `tmux.view_attached()` for up to
`ITERM_VIEW_SESSION_WAIT` at `ITERM_VIEW_POLL_INTERVAL` before returning `OPENED`, so the next run sees
the client. Same shape as `_session_missing`; no new constant.

### B5 — medium — the E3 fix pins the wrong cause instead of adding one

`runtime/celestia/shared/api/impl/test_macos_iterm_api.py:179-195`

```python
    assert raised.value.message == "osascript did not run"
```

Wrong: `_write_script` raises `DID_NOT_RUN` from both `except OSError` blocks
(`macos_iterm_api.py:110,117`), so an unwritable script folder answers "osascript did not run" while
`osascript` was never asked. Round-1 E3 asked for a fourth cause (`the view script could not be
written`). Round 2 added a test that freezes the wrong sentence, and the design still claims three
fixed causes (`macos-host.md:31`, `shared-domain.md:141`). A User with a read-only home or a full disk
is sent to look at `osascript` and PATH.

Why it passes: the test asserts the defect, so the suite is green and the gap now looks covered.

Smallest fix: add `SCRIPT_NOT_WRITTEN = "the view script could not be written"`, raise it from
`_write_script`'s two handlers, assert it in this test, and name it in `macos-host.md:31` and
`shared-domain.md:141`.

### B6 — medium — UAT scenario 3 restarts the Factory, which opens the view it then claims is closed

`tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md:118-135`

```bash
# Scenario 1 stopped the Factory; start it again before the view path.
"$CELESTIA" start "$PRODUCT" > "$RUN_DIR/evidence/tc-9801-s3-start.txt" 2>&1
```

Wrong: `start` opens the iTerm2 view by default (`open_iterm_on_start` defaults true). So the Given
"iTerm2 quit" is false at the moment the block runs, and the line after it (`"$CELESTIA" open` at
`:125`) meets a window plus a fresh client. Then `osascript -e 'tell application "iTerm2" to quit'`
(`:129`) usually takes the control client with it, and
`tc-9801-s3-clients-before.txt` (`:126`) was captured **before** that quit. So
`tc-9801-s3-stale.txt` records a client that may no longer exist at the When, and the Then's claim
"tmux alone would have answered already open" is unsupported. With B4, the same block also risks the
`:125` open replacing the start's own view.

Why it passes: the case is `NOT RUN`, and its own summary is never the observation; only a reader
notices the ordering.

Smallest fix: set `open_iterm_on_start = false` before the restart (and restore it in Cleanup), and
capture `tmux list-clients` **after** the quit; mark the stale-client clause BLOCKED when that list is
empty.

### B7 — low — the script-folder test names a folder the code does not use

`runtime/celestia/shared/api/impl/test_macos_iterm_api.py:163-176`

```python
def test_should_write_the_script_under_the_factory_data_when_no_folder_is_passed(
…
    assert Path(mock_run.argvs[0][1]).parent == tmp_path / ".celestia"
```

Wrong: `~/.celestia` is the parent of every Factory home (`~/.celestia/<repo>/`), not "the factory
data". The same false claim sits at `macos_iterm_api.py:47-48` ("beside the Factory's own data"). H8
asked to move the folder or document it; round 2 pinned it with a test whose name asserts something
untrue, so the next reader treats a shared, never-cleaned folder as correct by design.

Why it passes: the assertion checks the literal path the code builds, so it cannot fail.

Smallest fix: rename the test and the comment to "under `~/.celestia`, the parent of every Factory
home", and write that location into `macos-host.md`'s D11 row.

### B8 — low — the build report names the wrong commit and still shows the old signature

`.ai-aftifacts/implementation-artifacts/report-build-9-8.md:4` and `:15`

```markdown
**Build commit**: `c0f3e940` (round-1 fixes on top; see the spec's `## Fix round 1`)
```

Wrong: `c0f3e940` is the first build; the round-1 fixes are `4cf437ea` ("fix(cli): judge the Factory
view by its window and client"). The per-file row at `:15` also still reads
`window_open() -> bool`, which the diff changed to `bool | None`. A reader cannot tell which tree the
verification numbers belong to.

Why it passes: nothing checks prose.

Smallest fix: name `4cf437ea`, and update that row to `bool | None` with the `None` meaning.

### B9 — low — `ViewAnswer.failed` now means "open would fail", not "the view failed"

`runtime/celestia/shared/transports/cli/iterm_view.py:44-53`

```python
    """The sentence for the User's summary, and whether the view itself failed (`CF613`).
```

Wrong: `start` ignores the flag (B3), so the same answer renders `CF613` for `open` and `CF000` for
`start`. The field's docstring promises one meaning and the two callers give two.

Why it passes: only `open` reads it, and its test is about `open`.

Smallest fix: say the meaning per caller ("`open` renders `CF613`; `start` keeps its own answer"), or
drop the flag and let `open` read the sentence's source.

## Focus answers

| Focus | Answer |
| --- | --- |
| Both-signal check | The predicate and `is True` are right, and `None` → open is right in isolation. But the probe is unreachable on first use (B1), so the fix never fires; an immediate second `open` still duplicates the window (B4). |
| Probe tri-state, 2 s | Tri-state is correct and both new probe tests are honest. The 2 s bound is below a human answering the first `System Events` prompt, which makes `None` the permanent answer and the design's First-run row unachievable (B1). |
| `start`/`open` exits | `open` is right: `CF613`, one sentence, exit 1. `start` keeps its fact and data but loses the code AC 4 asks for (B3), legalised only by the unapproved row (B2). |
| `_loaded` 113 rule | Correct and measured on this host: 113 = service missing, 112 = domain missing. The trade it makes (a status with no GUI domain answers `CF601`) is documented in the same diff. `write_plist`'s stale-`.previous` branch now keeps the file on an unknown failure, which the new test pins and the fallback wants. |
| Script folder | Still `~/.celestia`, the shared parent, now pinned by a test whose name says otherwise (B7). The write failure reports the wrong cause (B5). |
| Design rows | Content matches the code, but they were edited in the build with no approved `bmad-correct-course` (B2); `start`'s exit 0 rests only on one of them (B3). |

## Not verified

- No VM run here: no first `System Events` prompt, no measured grant, no live second-`open` window. B1
  and B4 are read from the code and the AppleScript text; B1 needs a `tart-box gui` run to confirm
  whether killing `osascript` at 2 s dismisses the prompt.
- `launchctl` 113/112 measured on macOS 26.7.3 only; no older supported release was tested.
- The full suite was not re-run (6 min); only the five touched test files (200 passed).
