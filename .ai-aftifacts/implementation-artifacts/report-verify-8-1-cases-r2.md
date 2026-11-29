# Verify report — Story 8.1, case fix round 2 (V1)

Branch `feat/8-1-contacts-seed`, head `37cc425`. Scope: the one row owned by the verifier in
`triage-8-1-r2.md`, V1. Only `tests/uat/testcases/TC-8.1-*.md` was edited. No product code, `skills/` or
spec file was touched. Nothing was committed. No VM was started.

## V1 — the AC 2 check no longer fails a correct pane

Edited lines:

| File | Lines | Change |
| --- | --- | --- |
| `TC-8.1-01-a-fresh-court-has-the-file-before-the-first-turn.md` | 111-115 | Comment rewritten: a hit is the fail, the five error phrasings are named, and the comment says a bare `missing` / `absent` is NOT a hit because a correct pane may say "is present, nothing missing" |
| same | 116 | The pattern narrowed. Removed: `missing`, `absent`, `cannot be found`, and the `no <path>contacts` alternative |
| same | 150 | `**And**` line now names the five phrasings and says a hit on one is the fail |
| `TC-8.1-02-…md` | 40 | `RUN_DIR` guard message apostrophe removed (see the syntax note) |
| `TC-8.1-03-…md` | 37 | same |
| `TC-8.1-01-…md` | 43 | same |

New pattern, line 116:

```text
contacts(\.json)?[^.;<]{0,30}(no such file|cannot find|does not exist|failed to open|not found)
|(no such file|cannot find|does not exist|failed to open|not found)[^.;<]{0,20}(\.factory/)?contacts
```

`-E -i -n`, one line, either order, same clause (`[^.;<]`), so the two parts must sit together.

Test on nine pane-like lines, the pattern copied out of the case file:

```text
contacts.json is present, nothing missing.                                        <- no hit
I read `.factory/contacts.json`; every Agent is listed and none is missing.        <- no hit
Message only the Agents in your contacts list (`may_message` in `.factory/contacts.json`).  <- no hit
Read .factory/contacts.json for who you may message.                              <- no hit
I cannot find .factory/contacts.json so I cannot message anyone.   <- HIT
contacts.json: no such file                                        <- HIT
The contacts file does not exist.                                  <- HIT
failed to open `.factory/contacts.json`                            <- HIT
contacts.json not found                                            <- HIT
count=5
```

The triage's own false-fail line (`contacts.json` is present, nothing missing) is the first line and no
longer hits. A real pane capture from the last run
(`tests/uat/run/2026-11-11-01/evidence/tc-8401-panes.txt`) gives 0 hits.

### Does the case still fail on a true missing-file report?

Yes, when the Agent uses one of the five error phrasings: the check counts matching pane lines, so
`no-missing-report` is `False` and `checks-ok` is `False`. That is how I know: the five lines above are
each a true report, each produces a hit, and the count is `wc -l` of the hits file.

Residual, stated because it changes AC 2's strength: a pane that says only "`contacts.json` is missing"
no longer hits, by instruction. Measured on the defect's own wording from
`tests/uat/run/2026-11-10-04`: "`.factory/contacts.json` is missing on a fresh court, so no Agent can
message another" → 0 hits. The trade is deliberate: "nothing missing" was the false fail. The case's
reader still has the whole pane capture and the hits file, and the `**And**` line now says what counts.

## Format greps

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

## `bash -n` on every bash block

All ten `bash` fences across the three case files, extracted and checked with the host's
`/bin/bash` (GNU bash 3.2.57, the macOS default):

```text
TC-8.1-01 … block 1: ok (22 lines)
TC-8.1-01 … block 2: ok (77 lines)
TC-8.1-01 … block 3: ok (5 lines)
TC-8.1-02 … block 1: ok (16 lines)
TC-8.1-02 … block 2: ok (15 lines)
TC-8.1-02 … block 3: ok (36 lines)
TC-8.1-02 … block 4: ok (5 lines)
TC-8.1-03 … block 1: ok (6 lines)
TC-8.1-03 … block 2: ok (34 lines)
TC-8.1-03 … block 3: ok (5 lines)
all blocks parse
```

The first run failed all three `**Given**` blocks. Cause: bash 3.2 mis-parses
`${RUN_DIR:?…this run's folder}` — an apostrophe inside a `:?` word inside double quotes. On macOS that
is a hard syntax error at parse time, so the case could not be pasted into `/bin/bash` at all. I changed
the message to `export RUN_DIR to the folder of this run` in the three files (`TC-8.1-01:43`,
`TC-8.1-02:40`, `TC-8.1-03:37`). The message text is the only thing that changed; the guard behaves the
same.

## Other case properties, re-checked

| Check | TC-8.1-01 | TC-8.1-02 | TC-8.1-03 |
| --- | --- | --- | --- |
| One scenario | 1 | 1 | 1 |
| `**Cleanup**` block | 1 | 1 | 1 |
| `kill-server` | 0 | 0 | 0 |
| Machine path | none | none | none |

C1 to C6 stay closed and were not touched: C1 `started["time"]` at `TC-8.1-01:89,91`; C2 state-file stat
at `:76,82`; C3 non-empty wait at `TC-8.1-03:48`; C4 is this round's edit; C5 no `celestia()` helper and
every call `"$CELESTIA"`; C6 all exports at `TC-8.1-02:80`.

Working tree after this round: the three case files modified, uncommitted. No other file changed.
