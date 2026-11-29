# Verify report — Story 8.1, case fix round 1

Branch `feat/8-1-contacts-seed`, head `6efd811`. Scope: the six rows owned by the verifier in
`triage-8-1-r1.md` (C1 to C6). Files touched: `tests/uat/testcases/TC-8.1-01-…md`,
`TC-8.1-02-…md`, `TC-8.1-03-…md`. No product code, `runtime/`, `skills/` or spec file was edited.
Nothing was committed. No VM was started.

## Per id

| id | What changed | Lines |
| --- | --- | --- |
| C1 | `started["at"]` → `started["time"]` in the mtime reader, and the local variable renamed `started_at`. Field name proven against a real record (section below) | `TC-8.1-01:89,91` |
| C2 | The mtime reader now stats the state worktree file, not the evidence copy: argv `"$STATE/.factory/contacts.json"` replaces `"$RUN_DIR/evidence/tc-8101-contacts.json"`, and the comment says why | `TC-8.1-01:73-76,82` |
| C3 | Wait requires non-empty `git log` output **and** a clean `git status` for the path. This was already in place from the previous round and is re-verified here with a live shell test | `TC-8.1-03:45-50` |
| C4 | Missing-file proof widened from one two-word regex to a set of wordings, matched in either order and written to a hits file as well as a count; the `**And**` line and the case comment now say what a hit means | `TC-8.1-01:111-118,150-151` |
| C5 | The `celestia()` shell function is gone. Every call uses `"$CELESTIA"`; the `**When**` block exports every variable it uses before its first command | `TC-8.1-01:49-53,67,69` |
| C6 | `PRODUCT_ROOT` and `CELESTIA` added to the export line that `:81-84` rely on | `TC-8.1-02:80` |

## C1 — the field is `time`

`LaunchSessionHandler._record_start` builds the record with `Record.create(RUNNER, "session.started",
request_id, fields, started)` (`runtime/celestia/modules/sessions/commands/handlers/launch_session_handler.py:249-250`).
Real line from an earlier run, `tests/uat/run/2026-11-03-11/evidence/tc-4304-session-records.jsonl`:

```json
{"id":"01a1a194-8002-74a0-a8a8-b8fb7ca968ce","time":"2026-11-03T13:23:46.305Z","agent":"runner","kind":"session.started","request_id":"runner:session:15188092-0b77-4ec0-ad94-32f7f131bdf0:start","agent_id":"lab-1-dev","session_id":"15188092-0b77-4ec0-ad94-32f7f131bdf0","resumed":false,…
```

A second run agrees: `tests/uat/run/2026-11-07-10/evidence/7102-after-3/agents/review-lead.jsonl` starts
`{"id": …, "time": "2026-11-07T09:00:00Z", "agent": "runner", "kind": "session.started", …}`.

Proof both ways, on a fixture built from that real line:

```text
old field at -> ABSENT
started po 2026-11-03T13:23:46.305Z 1793712226.305
… (five Agents)
contacts-first True
contact-before-first-turn True
```

So `at` raises `KeyError` on a correct product; `time` reads. The edited script ran clean on the fixture.

## C2 — the stat is on the state file

`cp` without `-p` stamps the copy, so the old stat proved nothing. Proof on the fixture:

```text
source 1767200400 state/.factory/contacts.json
copy   1794333815 copy.json
```

The reader now takes `"$STATE/.factory/contacts.json"` as its second argument (`TC-8.1-01:76`), and
`os.stat` runs on that path (`:82`). The evidence copy stays as the run's record, and the compared
mtime is the seeded file's own.

## C3 — the wait fails on empty output

The old check passed instantly, as the finding says:

```text
$ git log --format=%H -n 1 -- .factory/never-there | wc -c
       0
$ wait_until.sh 2 1 -- git -C /tmp/c3 log --format=%H -n 1 -- .factory/never-there
met after 0s (attempt 1): git -C /tmp/c3 log --format=%H -n 1 -- .factory/never-there
old-check exit=0
```

The case's current wait, run against a scratch repo:

```text
--- no commit on path:
  0s: not yet
  1s: not yet
not met after 2s (attempt 3): sh -c git -C "$1" log … | grep -q . && test -z "$(… status --porcelain …)"
exit=1
--- after the file is committed:
met after 0s (attempt 1): …
exit=0
```

## C4 — the widened wording

```text
(^|[^a-z])no (\.factory/)?contacts(\.json)?
|contacts(\.json)?[^.;<]{0,30}(missing|absent|no such file|cannot find|cannot be found|not found)
|(missing|absent|no such file|cannot find|cannot be found|not found)[^.;<]{0,20}(\.factory/)?contacts
```

`-E -i -n`. Applied to a sample of ten pane-like lines: the three benign lines (including the real skill
text "Message only the Agents in your contacts list (`may_message` in `.factory/contacts.json`)", taken
from `tests/uat/run/2026-11-09-05/evidence/tc-7501-skill-text-head.txt`) print no hit; the seven
failure wordings ("I cannot find .factory/contacts.json", "contacts.json is missing", "There is no
.factory/contacts.json", "The contacts file was absent", "contacts: not found", "No such file:
contacts.json", "The contacts file cannot be found.") all hit. The same regex copied out of the case
file gives the same 7 hits, so the file holds the tested version.

The count is `wc -l` of the hits file, so it prints `0` with no hit and the `**And**` line asks for both
the count and the hits file. The case comment states that a hit is a fail and that a boot instruction
naming the file without a failure word is not one.

## C5, C6 — helper and exports

No shell function is defined or called. No bare `celestia` command remains; the only occurrences are
prose and `tmux -L celestia`. `TC-8.1-02:80` now reads
`export RUN_DIR PROJECT_ROOT PRODUCT_ROOT FACTORY_HOME BLUEPRINT STATE CELESTIA`, which covers `cd
"$PRODUCT_ROOT"` (`:81`) and `"$CELESTIA"` (`:82,84`).

## Format greps

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

## Structural checks

| Check | TC-8.1-01 | TC-8.1-02 | TC-8.1-03 |
| --- | --- | --- | --- |
| One scenario (`### TC-8.1-nn`) | 1 | 1 | 1 |
| `**Cleanup**` block | 1 | 1 | 1 |
| `kill-server` | 0 | 0 | 0 |
| Machine path | none | none | none |
| `$PROJECT_ROOT` / `$RUN_DIR` for the case's own files | yes | yes | yes |

Each case also uses `$FACTORY_HOME`, `$STATE`, `$CELESTIA` or `$PRODUCT_ROOT` for the guest court, as
`TC-E2E-01` does; every one is exported before it is used. Each tmux action names the Factory's private
server (`tmux -L celestia`) and kills one session, never the server.

## Not fixed

None of C1 to C6 is left open. C3 needed no new edit in this round because the previous round's fix in
the same file already tests the output; it was re-proven above so the row is closed with evidence.
