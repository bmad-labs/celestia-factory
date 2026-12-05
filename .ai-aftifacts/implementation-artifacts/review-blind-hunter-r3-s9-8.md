# Blind Hunter — Story 9.8, round 3

Lens: Blind Hunter. Object: `git diff 4cf437ea..1bd153be` on `feat/9-8-commands-end-sentence`
(head `1bd153be`, "fix(cli): let the first view probe wait for its grant"), with
`git diff a2ddf5ea..1bd153be` as context. Story 9.8 (`epics.md:2403-2422`, CAP-8, FR-43, NFR-7).

Method: read the round-3 diff and every file it reaches (`iterm_view.py`, `macos_iterm_api.py`,
`iterm_api.py`, `cli_app.py`, `tmux_cli_api.py`, the five design rows, the two proposal files,
the report, the spec, the UAT case, the new tests). Read-only, no edits. Round-2 rows are not
repeated unless the fix is wrong.

Verification run: `pytest runtime/celestia/shared/transports/cli/test_iterm_view.py
runtime/celestia/shared/api/impl/test_macos_iterm_api.py runtime/celestia/apps/test_cli_app.py`
→ **139 passed in 2.15 s**.

Branch moved during this review: `2dfa5a46` ("docs(design): correct the clause dates to the session
date") adds the dates `2026-12-07` → `2026-12-05`. That future date is therefore not reported. All
line numbers below match both trees except where a quote shows the date.

Finding floor: diff is 86.3 kB; `sqrt(86.3) = 9.29`; `floor(9.29 + 1) = 10`; `min(10, 10) = 10`.
13 findings follow.

Lens question: **what does each fix break, and what still passes while it is wrong?**

Counts: **1 high, 5 medium, 7 low.**

## Findings

### 1 — high — the 60 s first-probe bound is per object, so every CLI command pays it and "later probes 2 s" never runs

`runtime/celestia/shared/api/impl/macos_iterm_api.py:49-50`

```python
        # The first probe may wait for the User to answer macOS's System Events grant; later ones are short.
        self._probe_wait = OSASCRIPT_TIMEOUT.total_seconds()
```

and `:76-77`

```python
        finally:
            self._probe_wait = ITERM_PROBE_TIMEOUT.total_seconds()
```

Wrong: `main()` builds one `MacosItermApi` per CLI process (`cli_app.py:536`
`iterm = iterm or MacosItermApi()`), and `open_view` calls `window_open()` exactly once
(`iterm_view.py:81`). No command can reach a "later" probe, so every `celestia open` and every
`celestia start` is a first probe and waits up to 60 s. The rule the fix adds is unreachable:
`configuration.md:114` "first probe up to 60 s, later probes 2 s", `macos-host.md:29` "later probes
use 2 s, and an unanswered probe cannot stall `open` twice", `user-control.md:26` "later probes 2 s",
`shared-domain.md:141` "first with the 60 s … later with 2 s". An unanswered System Events prompt
therefore stalls **every** command 60 s, then answers `None`, the view opens, `-d` detaches the live
client, and a dead iTerm2 window remains — the loop H1/B1 named. The test cannot see it:
`test_macos_iterm_api.py:152-159` calls `window_open()` twice on the same object.

Smallest fix: persist the grant fact (a marker under the Factory home, or the `defaults` domain) and
use 60 s only until it exists; otherwise drop the two-bound split and correct the four rows. Add a
test that builds a **second** `MacosItermApi` and asserts its first probe bound.

### 2 — medium — `start` still answers `CF000`, while the catalogue and the approved clause say it answers `CF613`

`runtime/celestia/apps/cli_app.py:353-357`

```python
    if view.failed:
        summary = f"{plain_summary(response)} CF613: {view.sentence}"
    return Response.ok(
        response.message,
        (response.data or {}) | {"summary": summary},
    )
```

and `designs/01-project-structure/error-codes.md:61`

```markdown
| failed | CF613 | `VIEW_FAILED` | ... | `celestia open`, `celestia start` |
```

Wrong: the fix puts the code in prose only. A `start --json` answer is `status: ok`, `code: CF000`,
exit 0, while `error-codes.md:61` names `celestia start` as a `CF613` answer, the row's own status is
`failed` (exit 1), and the approved proposal says "`celestia open` and `start` answer it"
(`sprint-change-proposal…html:625`). A skill or script that reads `.code` sees a success. The test
asserts only stdout and exit (`test_cli_app.py:943-946`).

Smallest fix: state the exception in `error-codes.md:61` ("`start` reports it in `summary` and exits
0") and in the proposal's clause 2, or carry `CF613` in the response object with the exit decided
separately. One of the two must stop claiming the other.

### 3 — medium — the domain contract omits the fourth `CF613` cause, and still promises the probe never stalls

`runtime/celestia/shared/domain/apis/iterm_api.py:12-13`

```python
        Returns None when the window opened; else the reason in plain words. Raises `CF613` when iTerm2
        refuses the script, does not answer in time, or `osascript` is missing.
```

and `designs/01-project-structure/shared-domain.md:141`

```markdown
... raises `CF613` when iTerm2 refuses, does not answer in time, or `osascript` is missing ...
```

Wrong: `_write_script` raises a fourth cause, `the view script could not be written in <folder>`
(`macos_iterm_api.py:117-120,125-129`), and `macos-host.md:32` lists four. An implementation written
to the protocol docstring returns nothing for the folder case, and a reviewer reading the contract
sees three. The same file at `:20-21` says the probe has "a short bound, so a check never launches
iTerm2 and never stalls the command"; the first probe now stalls up to 60 s.

Smallest fix: add the folder cause to both, and say the first probe may wait for the System Events
grant.

### 4 — medium — C29 records the script under `~/.celestia/<repo>/`, the row and code use the shared parent

`sprint-change-proposal-2026-12-04-epic-9-contracts.html:527`

```html
<script under <code>~/.celestia/&lt;repo&gt;/</code>, mode <code>0600</code>, removed in <code>finally</code>
```

Wrong: `macos-host.md:25` says "the file is written under `~/.celestia`, the parent of every Factory
home", and `macos_iterm_api.py:48` builds `Path.home() / ".celestia"`. The correction the leader
approved states a per-repo folder that no code writes. A User who audits or cleans the folder follows
the wrong path, and the design check cannot reconcile the two. `2dfa5a46` did not fix this line.

Smallest fix: replace `<repo>/` with "the parent of every Factory home" and re-render the HTML.

### 5 — medium — UAT scenario 4 leaves the scenario-3 view open, so it can never reach the refusal

`tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md:168-186`

```markdown
**Given** macOS refuses the automation grant to iTerm2 ...
"$CELESTIA" start "$PRODUCT" > "$RUN_DIR/evidence/tc-9801-s4-start.txt" 2>&1
```

Wrong: scenario 3 opens the view at `:144` and never closes it. Scenario 4 denies automation **to
iTerm2**, but the window probe asks **System Events**, whose grant the preconditions allow. So
`window_open()` returns `True` and `view_attached()` is `True`; both the `start` at `:174` and the
`open --json` at `:183` answer `ALREADY_ATTACHED` with `CF000`, exit 0. The Then at `:187` requires
`jq -r '.code'` = `CF613`; it cannot pass. The note at `:194` covers only a refused prompt.

Smallest fix: in the Given, quit iTerm2 (or run `tmux -L celestia detach-client -s factory`) and wait
until `exists process "iTerm2"` is false, before the denial and the open.

### 6 — medium — the tmux pair is written while iTerm2 may run, so the quit can undo it

`tests/uat/testcases/TC-9.8-01-every-command-ends-with-a-sentence.md:49-54`

```markdown
  `defaults write com.googlecode.iterm2 OpenTmuxWindowsIn -int 2` and
  `defaults write com.googlecode.iterm2 AutoHideTmuxClientSession -bool true`; quit iTerm2 if it runs,
  then `defaults read ...` prints `2`
```

Wrong: the read follows the quit, but the **write** precedes it. If iTerm2 is running, it holds its
preferences and can rewrite the domain on quit, losing both writes; the read then fails and the case
fails a correct build. Round 2's finding 5 asked to read after the app restarts; moving only the read
does not protect the write.

Smallest fix: quit iTerm2 first, then write, then read, then let the scenario start iTerm2.

### 7 — low — `open_view` still says only a refused script sets `failed`

`runtime/celestia/shared/transports/cli/iterm_view.py:68-69`

```python
    hold. A view that cannot open never fails the command by itself: the sentence gives the attach command
    and the reason, and only a refused script sets `failed` (`CF613`).
```

Wrong: the new guards set `failed` for a tmux `view_attached` fault (`:86-89`) and a placeholder
fault (`:93-96`). The next reader trusts the old rule and can re-introduce the `start` loss N1 fixed.

Smallest fix: "a refused script, or a tmux fault while the view is judged, sets `failed`".

### 8 — low — the script-folder comment still calls the shared parent "the User's Factory data"

`runtime/celestia/shared/api/impl/macos_iterm_api.py:47`

```python
        # D11: `osascript <file>`, never `-e`; the file lives under the User's Factory data, not `/tmp`.
```

Wrong: `~/.celestia` is the parent of every Factory home, not the data folder of one. Round 2's B7
renamed the test and left this comment, so the tree still says two different things.

Smallest fix: use the `macos-host.md:25` wording.

### 9 — low — a placeholder `OSError` names the wrong cause

`runtime/celestia/shared/transports/cli/iterm_view.py:95-96`

```python
    except OSError:
        return _failed_view("the view check did not answer")
```

Wrong: this guard is around `tmux.open_placeholder`, not the view check. The User is told the check
did not answer while it did; the failure is tmux's `new-window`. The `FactoryError` branch passes the
real message, so only the `OSError` path lies.

Smallest fix: `_failed_view("tmux did not answer")`.

### 10 — low — the spec still promises a 2 s probe in four places

`.ai-aftifacts/implementation-artifacts/spec-9-8-every-command-ends-with-a-sentence.md:34`, `:62`,
`:134`, `:140`

```markdown
running process through `System Events` with a 2 s bound and never launches iTerm2; an unanswered probe
```

Wrong: the same file's `## Fix round 2` says the first probe waits 60 s. Line 62 says "with a 2 s
bound"; line 134 says "the probe has its own 2 s bound" and "(timeout 2)"; line 140 says
"`configuration.md` 2 s row" and "build report names `c0f3e940`". Artifacts must hold the latest state.

Smallest fix: say "60 s first, 2 s later" in those lines, and name the round-2 commit.

### 11 — low — the two fixes' central promises are not pinned by a test

`runtime/celestia/shared/api/impl/test_macos_iterm_api.py:152-159` and
`runtime/celestia/apps/test_cli_app.py:943-946`

```python
    result = target.window_open()
    again = target.window_open()
```

Wrong: the probe test reuses one object (finding 1), so the production per-process behaviour is
unproven. The `start` test asserts stdout and exit only, so a regression that returns
`Response.ok(..., {})` — the round-1 H3 loss — passes. The same gap hides a `start --json` shape
change.

Smallest fix: one test builds a second `MacosItermApi`; one asserts `response.data` keeps the start
fields and its `summary`.

### 12 — low — C29 carries a User-approval badge for a leader decision

`sprint-change-proposal-2026-12-04-epic-9-contracts.html:652`

```html
  <li><span class="badge done">approved 2026-12-04</span> <b>Record the view's exits and probe.</b> Leader decision, 2026-12-05; ...</li>
```

and `:7`

```html
  The twenty-nine clauses were approved by the User on 2026-12-04
```

Wrong: clause 29 is a leader decision, and the same page says so at `:621` ("clauses 11 to 29 by
autonomous-mode instruction"). The badge and the header assert a User approval that did not happen.
The file's own rule is "every review row states the recorded answer".

Smallest fix: drop the badge or make it `leader 2026-12-05`, and exclude clause 29 from the header
sentence.

### 13 — low — a failed unlink in `finally` replaces the `CF613` with a traceback and `CF999`

`runtime/celestia/shared/api/impl/macos_iterm_api.py:106-107`

```python
        finally:
            path.unlink(missing_ok=True)
```

Wrong: when `osascript` times out or refuses, `_run_script` raises `FactoryError(CF613)`; if the
`unlink` then raises `OSError` (permissions changed, volume gone), the new exception replaces the
`FactoryError`. `open_view` catches only `FactoryError` around `open_window` (`iterm_view.py:97-102`),
so the `OSError` escapes to `main`'s generic handler: a traceback on stderr, `CF999`, and a `start`
that loses `Started.` — the H3 shape.

Smallest fix: `try: path.unlink(missing_ok=True) except OSError: pass` in that `finally`.

## Focus answers

| Focus | Answer |
| --- | --- |
| First-probe wait | Answerable on the first run, but the bound is per object (finding 1); every command is a first probe, the "later 2 s" rule is unreachable, and the dead-window loop remains when the prompt is not answered. |
| Contained faults | `window_open`/`view_attached`/`open_placeholder` no longer escape, so `start` keeps `Started.` (N1 fixed). The docstring still says only a refused script fails (7); the placeholder `OSError` names the wrong cause (9). |
| `start` sentence | Keeps `Started.`, data and exit 0 (H3 fixed). The code is prose only, so the answer object is `CF000` while the catalogue and clause 2 say `CF613` (2); the kept data is untested (11). |
| Attach wait | Second-open race closed for the no-client case; the wait is advice and never fails the open, as designed. The timeout/never-attaches path has no test (11). |
| Folder cause | Message and test match, and `macos-host.md:32` lists it. `shared-domain.md:141` and `iterm_api.py:12-13` still list three causes (3); the `finally` can still swallow it (13). |
| C29 | Four rules recorded, line citations correct. Two wrong facts remain: the `<repo>` path (4) and the User-approval badge (12). Dates fixed by `2dfa5a46`, outside the object. |

## Not verified

- No VM run: no first System Events prompt, no measured grant, no second `open` window. Findings 1,
  5 and 6 come from the code and the case text.
- The full suite was not re-run (6 min); only the three touched test files (139 passed).
