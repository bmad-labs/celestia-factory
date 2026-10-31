# UAT run 2026-11-01-09 — Story 2.3

**Cases**: TC-2.3-01 .. TC-2.3-04
**Environment**: a scratch home `/tmp/cfuat-23/home` (symlinked as `home/`), served by the real
`runner_app.py` (`--repo cfuat/uat23`), the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`, and a
shell registered as `po` through `registry/sessions.json`, so the CLI's process tree binds to that session.
`seed-records.py` wrote the `.factory/` lines that the write commands of Stories 2.2–2.4 will write: a `po`
diary, a 200-record Operations Director diary, two `help.opened` records and one `help.opened` in
`archive/help/requests/`, a `lab-1-dev` Handover Note in its Lab folder (D25), a `general` Channel message,
`budget.json` and `wiki/decisions.md`. The config is deliberately missing, so the runner serves the socket with
health problem `config` and publishes nothing.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job of
the User's repo.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.3-01 one log, paged, across its archive | PASS | `evidence/tc-2301-tail.json`, `evidence/tc-2301-search-archive.json`, `evidence/tc-2301-search-limit.json` |
| TC-2.3-02 a page over 25,000 tokens stops early and says so | PASS | `evidence/tc-2302-cap.json` |
| TC-2.3-03 one record by id, one snapshot, two misses | PASS | `evidence/tc-2303-record.json`, `evidence/tc-2303-budget.json`, `evidence/tc-2303-missing-path.json`, `evidence/tc-2303-missing-id.json` |
| TC-2.3-04 `CF102`, `CF101` and `CF103` | PASS | `evidence/tc-2304-*.json` |

## TC-2.3-01 — steps observed

1. `records tail --record diary --n 2` answered the newest two of the `po` diary's three records, oldest
   first: `Story 1-2: planned the login form.` then `Story 1-3: planned the login form.`, in one line of
   JSON, exit 0.
2. `records search --record help --query "seed user"` answered 3 records, message `Done`, newest first:
   `seed user question 2`, `seed user question 1`, `seed user from the archive`. The third record lives only in
   `archive/help/requests/20261101T000000000000Z.jsonl`, so the archive and the current file were read as one
   log.
3. `records search --record help --query "seed user" --limit 1` answered one record with
   `1 of 3 matches, newest first; pass a larger limit for more`.

## TC-2.3-02 — steps observed

The Operations Director's diary holds 200 records of about 3,000 characters. `records tail --record diary
--agent-id operations-director --n 200` answered 23 records, `178 ` through `200 `, in 73,347 characters,
24,449 tokens by the documented estimate, with `Stopped at the 25,000-token cap: returned the newest 23 of 200
records; pass a smaller n`. The newest record was kept; the oldest 177 were dropped. Exit 0: the cut is an
answer, not a failure.

## TC-2.3-03 — steps observed

1. `records show --record handover --id 0199a6f0-0010-…-000000000010` answered the whole note as
   `{"record": {...}}`, from `labs/lab-1/agents/lab-1-dev/handover/notes.jsonl`. The call names no Agent, so
   the id was looked for in every file of that name, in every shared Agent folder and every Lab.
2. `records show --path budget.json` answered `{"path": "budget.json", "text": "{\"day\": \"2026-11-02\", …}"}`
   verbatim.
3. A missing snapshot answered `CF102` `control.json: no such file`, exit 2; an id in no diary file answered
   `CF102` `<uuid>: not found in diary`, exit 2.

## TC-2.3-04 — steps observed

| Command | Answer | Exit |
| --- | --- | --- |
| `records tail --record run-state` | `CF102`, `run-state: no record file without story_id; give story_id and call again` | 2 |
| `records tail --record nope` | `CF101`, `record: 'nope' is not one of [...]` (21 names) | 2 |
| `records show --path .ai-aftifacts/planning-artifacts/holdouts/HS-07.md` | `CF103` | 3 |
| `records search --record help --query "…planning-artifacts/holdouts/HS-07.md"` | `CF103` | 3 |
| `records show --path agents/po/diary/entries.jsonl` | `CF101`, `a snapshot path is a .json or .md file inside .factory/, outside archive/` | 2 |

## Findings

1. **An unknown record name is `CF101`, not `CF102`.** The `record` enum of `_api.json` closes the set, and the
   input check of Story 2.1 runs before the handler, so `--record nope` never reaches `agent.records.tail`.
   `CF102` is the answer when a name names no file (a story record without `story_id`, an id or a path that
   does not exist). The Story's first acceptance criterion says `CF102` for an unknown name; the fix is a
   design change, and it is the first deferred item of the Story spec.
2. **A Lab Agent's own folder is read under D25.** The note of `lab-1-dev` was found in
   `labs/lab-1/agents/lab-1-dev/`, as `designs/README.md` D25 says. The writers built before this Story still
   write `agents/lab-1-dev/`; no Lab exists before Epic 4, and the mismatch is the Story spec's second
   deferred item.
