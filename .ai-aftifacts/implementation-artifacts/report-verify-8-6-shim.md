# Verify report — Story 8.6, `TC-8.6-04` shim-count defect

Run `2026-11-30-05` gave `TC-8.6-01` PASS and `TC-8.6-04` PASS. One defect is in the case, not the
product: `tc-8604-shim-count.txt` read `2` where the case expects `1`, because the case's own Given probe
calls the shim once before the CLI does. No product change and no gate run.

File: `tests/uat/testcases/TC-8.6-04-iterm2-without-the-setting.md`.

## The fix — reset the log, keep the expectation

Chosen: **reset the shim's hit log after the Given probe**, at `:66-68`.

```text
66: # The probe above is the case's own call; clear the log so the count measures the CLI alone.
67: : > "$SHIM_LOG"
68: wc -l < "$SHIM_LOG" > "$RUN_DIR/evidence/tc-8604-shim-log-reset.txt"
```

Why this and not a count of `2`: the assertion at `:124` asks whether the CLI read the version through the
shim. `2` counts the case's own probe as a CLI read, so the number would mean nothing if the probe were
removed or repeated; `1` keeps its meaning and the probe stays as proof the shim answers before the CLI
runs.

What changed, in order:

| Line | Change |
| --- | --- |
| `:66-68` | the hit log is cleared right after the Given probe, and the cleared count is saved as `tc-8604-shim-log-reset.txt` |
| `:71-72` | the `cat` also prints the reset file |
| `:74-77` | the Given's **Then** is now "the shim answers `3.5.10`, the installed bundle still reads `3.7.3`, and the hit log is empty before the CLI runs", with `tc-8604-shim-log-reset.txt` asserted `0` |
| `:124` | unchanged: `tc-8604-shim-count.txt` prints `1` |
| `:116` | unchanged: `wc -l < "$SHIM_LOG"` now measures the CLI run alone |

The probe at `:65` and its own evidence `tc-8604-shim-version.txt` are untouched, so the failure this case
hit cannot come back silently: a run that forgets the reset leaves a `2` in the count and the Given's new
`0` assertion or the `1` at `:124` goes red.

## Checks after the edit

| Check | Command | Result |
| --- | --- | --- |
| GWT hard break | `grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.6-*.md \| grep -v '  $'` | no output (exit 1) |
| Machine path | `grep -rn '/Users/\|/home/' tests/uat/testcases/TC-8.6-*.md` | no output (exit 1) |
| Every block parses | `bash -n` on each ```` ```bash ```` block | `blocks=20 failures=0`, exit 0 |

No other file changed. `tests/uat/test-plan.md` already describes the shim and "records one shim hit", so
it matches the fixed case.

## Verdict

**PASS** for the case edit — the expectation now measures the CLI's single call, and the case's own probe
is accounted for by an explicit reset with its own evidence file.

Still unrun: `TC-8.6-04` with the reset in place, which needs the guest; `TC-8.6-01`'s screenshot and
`TC-8.6-02`/`-03` were run in `2026-11-30-05` and are not affected by this edit.
