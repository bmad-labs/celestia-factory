# Verify report — Story 8.4, UAT case fix

Verifier subagent, same session. Head `cc5d7d6`, branch `story/8.4-stop-progress`. Source of the defect:
`tests/uat/run/2026-11-10-05/summary.md`. Case files edited, product untouched, VM not started or
stopped. Environment: `current-situation-epic-8.md`.

## Why

`TC-8.4-01` was NOT RUN on the VM: its own Given wrote one pane to `tc-8401-panes.txt` and the
registration step raised `KeyError: 'architect'`, so no stop ran. `TC-8.4-03` passed, printing
`Bootstrap failed: 5: Input/output error` because `TC-8.4-01` had left the same launchd label loaded. Both
are case defects.

## What changed, per case, with line numbers

### `tests/uat/testcases/TC-8.4-01-a-stop-says-who-is-still-saving.md`

| Line | Change |
| --- | --- |
| `104` | `list-panes -t uat84` → `list-panes -s -t uat84`. `-t <session>` lists the current window only, and the five `new-window -d` calls leave `po` current; `-s` lists every window of the session, which is what the five Agent panes are |
| `102-103` | One comment stating why `-s` is required, so the next editor does not drop it |
| `118-120` | The registration step now names a missing pane instead of raising `KeyError`: `missing = [role for role in roles if role not in windows]` then `raise SystemExit(f"tc-8401: no pane for {missing}; list-panes printed {sorted(windows)}")` |
| `85-87` | Setup owns the label: `launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true`, `rm -f "$FACTORY_HOME/registry/runner.sock"`, then `launchctl bootstrap`. A loaded label would answer `Bootstrap failed: 5` and its stale socket would satisfy the wait before the new runner binds |
| `44-46` | Setup starts from a fresh home: `rm -f "$FACTORY_HOME/registry/sessions.json" "$FACTORY_HOME/registry/stop.json"`. The cases of one run share `$RUN_DIR/home`, so the Given's `test ! -f …/stop.json` was about whatever the previous case left |

### `tests/uat/testcases/TC-8.4-03-an-empty-stop-prints-the-stopped-summary.md`

| Line | Change |
| --- | --- |
| `75-79` | The same three label steps as `TC-8.4-01`, so the case no longer depends on the label being free |
| `38-40` | The same fresh-home reset, so its Given (`[]` sessions, no `stop.json`) is a state the case sets, not one it hopes for |

### `tests/uat/testcases/TC-8.4-02-the-limit-names-the-agents-and-the-retry.md`

No change. It contains no command block, no tmux call and no launchd call.

## Every `list-panes` / `list-windows` call, checked for the same trap

```
$ grep -n "list-panes\|list-windows" tests/uat/testcases/TC-8.4-*.md
…TC-8.4-01…:102:# `-s` is required: `list-panes -t <session>` lists the current window only, …
…TC-8.4-01…:104:tmux -L celestia list-panes -s -t uat84 -F '#{window_name} #{pane_pid} #{window_id}' \
```

One call site, in `TC-8.4-01`, now with `-s`. No `list-windows` call exists in the three cases, so no
other site can carry the trap.

## The label collision: needs a case change, not acceptable as is

It was luck, not design. The two cases share `$RUN_DIR/home` and `dev.celestia.cfuat-uat84.runner`. When
`TC-8.4-01` fails and keeps its state, `TC-8.4-03`'s `launchctl bootstrap` answers `Bootstrap failed: 5`
and the runner it asserts against is the earlier case's job. That passed this run only because the leftover
plist was byte-identical. A case must own its label, so both cases now boot the label out, drop the stale
socket, and bootstrap their own job. The same reasoning covers the shared home: both cases clear the
session registry and the stop record first, which is the state a fresh home has, so each Given is set by
the case rather than inherited.

## Format gates

```
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.4-*.md | grep -v '  $'
(no output)

$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.4-*.md
(no output)
```

Both print nothing: every GWT line ends in two spaces and no machine path appears.

| Check | Result |
| --- | --- |
| Cleanup kills no shared tmux server | PASS — `grep -n kill-server …` prints nothing; `TC-8.4-01` cleans with `tmux -L celestia kill-session -t uat84` |
| Per-session window id | PASS — the registration writes `windows[role][1]`, the pane's own `#{window_id}` |
| `$PROJECT_ROOT` / `$RUN_DIR` only | PASS — the new lines use `$FACTORY_HOME`, `$LABEL` and `$RUN_DIR`, all defined in the case; no literal path |
| Fences balanced | PASS — three `bash` blocks each in both cases |
| Every block parses | PASS — extracted the six `bash` blocks and ran `bash -n`: `syntax_fail=0` |

## The fix was exercised without the VM

The registration step was run against the pane listing the VM produced with `-s`
(`po/architect/delivery-manager/review-lead/operations-director`, `@0`–`@4`):

```
registered ['architect', 'delivery-manager', 'operations-director', 'po', 'review-lead']
[('po', '@0'), ('architect', '@1'), ('delivery-manager', '@2'), ('review-lead', '@3'), ('operations-director', '@4')]
distinct window ids: True
```

And against the one-line file the old flag produced, to prove the new message replaces the `KeyError`:

```
tc-8401: no pane for ['architect', 'delivery-manager', 'review-lead', 'operations-director']; list-panes printed ['po']
exit=1 (SystemExit, not KeyError)
```

## What remains unrun

| Case | State | Why |
| --- | --- | --- |
| `TC-8.4-01` | `NOT RUN` | The fix is not yet proven on the VM. It needs a re-run on `factory-lab`: five panes, the two `final-save` sends, the 5 s cadence and the count drop |
| `TC-8.4-03` | `PASS` on 2026-11-10-05, before this change | The change only adds the label and home reset, both of which are no-ops on a clean home; the stop assertions are untouched |
| `TC-8.4-02` | `BLOCKED` | Needs a hung runner tick, as `## Deferred` says |

The VM was not started or stopped by this session. The state the failed run left (session `uat84` on
`-L celestia`, label gone) is the leader's to clean before the re-run; `TC-8.4-01`'s own opening
`kill-session -t uat84` and its new label bootout handle both if it is left in place.
