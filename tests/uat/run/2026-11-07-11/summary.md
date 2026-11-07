# UAT run 2026-11-07-11 — Story 7.2, TC-7.2-01 … TC-7.2-04

Branch `feat/7-2-librarian-wiki`, uncommitted. VM `factory-lab`, headless boot (`tart-box start`).
Host tree synced with the `AGENTS.md` §15 `rsync` command before the run. Guest paths are
`/Users/admin/celestia-factory/...`. Case scripts were generated from the case files with
`build-case.py`, so every bash block ran verbatim and every verify command came from the case prose.
No real GitHub, keychain, product repo or User tmux server was touched. No PR, issue or branch was
created, so the guest credentials were not used.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.2-01 | PASS | 20 of 20 verify lines match. The proposal, the fold, the one merged close, its derived key and the idempotent retry all behave as the case states. |
| TC-7.2-02 | BLOCKED | 24 of 25 match. Line 156 counts `proposal_id` on the `--help` text and expects `1`; the help prints the input schema, so the field appears twice (`properties` and `required`). Case defect. |
| TC-7.2-03 | BLOCKED | 20 of 23 match. Line 136 exposes a product defect: the declined close is keyed by the decline call's request id, not the derived `<agent>:wiki-close:<proposal id>`. Line 180 expects `CF104` where the design says `CF101`; case defect. |
| TC-7.2-04 | BLOCKED | 15 of 18 match. Block 4 writes `wiki/index.md` without a journal line, so the loop rejects the stray change and the lint never sees the twelve broken entries. Case defect. |

No Story 7.2 acceptance criterion is fully proved by this run. TC-7.2-01 proves AC 1's merge path.
The rest wait for corrected cases and for the product defect below.

## Harness gate

- Control: YES. The cases drove the real `runner_app.py`, the real `celestia` CLI and the shared
  Story 3.7 harness on the VM. `cua-vm` was not needed: every assertion reads a record, a file or the
  CLI answer.
- Observation: YES. Every verdict reads `wiki-proposals/index.jsonl`, the Factory and Lab Wiki trees,
  `agents/*/inbox.jsonl`, `registry/wiki-lint.json`, the CLI answers and `runner.log`. The product's
  own report was not the observation.
- Real GitHub: NO. `gh-calls.jsonl` holds only the harness stand-in's calls for `acme/uat37`.

## Verify lines

Expected `1` on the FAIL rows; the generator's log echo also carries `observed=` and `rc=`.

#### TC-7.2-01

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 120 | `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt"` | `1` | `1` | PASS |
| 120 | `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7201-harness.txt"` | `1` | `1` | PASS |
| 121 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7201-dev-session.txt"` | `1` | `1` | PASS |
| 121 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7201-od-session.txt"` | `1` | `1` | PASS |
| 122 | `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7201-standins.txt")"; echo $?` | `0` | `0` | PASS |
| 123 | `grep -c '^proposal ' "$RUN_DIR/evidence/tc-7201-proposal-id.txt"` | `1` | `1` | PASS |
| 123 | `grep -c '^path wiki-proposals/test-users.md$' "$RUN_DIR/evidence/tc-7201-proposal-id.txt"` | `1` | `1` | PASS |
| 124 | `grep -c '^open 1$' "$RUN_DIR/evidence/tc-7201-open.txt"` | `1` | `1` | PASS |
| 125 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write.json"` | `1` | `1` | PASS |
| 125 | `grep -c '"path": "wiki/testing/test-users.md"' "$RUN_DIR/evidence/tc-7201-write.json"` | `1` | `1` | PASS |
| 126 | `grep -c '^page # Test users$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 126 | `grep -c '^listed True$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 126 | `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 127 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 127 | `grep -c '^result merged testing/test-users.md$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 127 | `grep -c '^key True$' "$RUN_DIR/evidence/tc-7201-wiki.txt"` | `1` | `1` | PASS |
| 149 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7201-write-2.json"` | `1` | `1` | PASS |
| 150 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7201-retry.txt"` | `1` | `1` | PASS |
| 151 | `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7201-retry.txt"` | `1` | `1` | PASS |
| 151 | `grep -c '^archive False$' "$RUN_DIR/evidence/tc-7201-retry.txt"` | `1` | `1` | PASS |

#### TC-7.2-02

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 89 | `grep -c 'socket_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` | `1` | `1` | PASS |
| 89 | `grep -c 'deployed_exit=0' "$RUN_DIR/evidence/tc-7202-harness.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered delivery-manager delivery-manager' "$RUN_DIR/evidence/tc-7202-dm-session.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7202-dev-session.txt"` | `1` | `1` | PASS |
| 90 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7202-od-session.txt"` | `1` | `1` | PASS |
| 91 | `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7202-standins.txt")"; echo $?` | `0` | `0` | PASS |
| 108 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 108 | `grep -c '"status": "refused"' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 109 | `grep -c 'Librarian' "$RUN_DIR/evidence/tc-7202-dm-write.json"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 110 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dm-paths.txt"` | `1` | `1` | PASS |
| 129 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-write.json"` | `1` | `1` | PASS |
| 130 | `grep -c '"code": "CF201"' "$RUN_DIR/evidence/tc-7202-dev-decline.json"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/notes.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 131 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7202-dev-paths.txt"` | `1` | `1` | PASS |
| 154 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7202-od-write.json"` | `1` | `1` | PASS |
| 154 | `grep -c '"path": "wiki/notes.md"' "$RUN_DIR/evidence/tc-7202-od-write.json"` | `1` | `1` | PASS |
| 155 | `grep -c '^page # Notes$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 155 | `grep -c '^log_lines 1$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 155 | `grep -c '^listed True$' "$RUN_DIR/evidence/tc-7202-od-page.txt"` | `1` | `1` | PASS |
| 156 | `grep -c '^celestia wiki decline — agent.wiki.decline$' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `1` | `1` | PASS |
| 156 | `grep -c 'proposal_id' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `1` | `2` | FAIL |
| 156 | `grep -c 'CF201' "$RUN_DIR/evidence/tc-7202-decline-help.txt"` | `1` | `1` | PASS |

#### TC-7.2-03

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 105 | `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7203-harness-2.txt"` | `3` | `3` | PASS |
| 106 | `test -s "$FACTORY/wiki-proposals/team-speed.md"; echo $?` | `0` | `0` | PASS |
| 107 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7203-od-session.txt"` | `1` | `1` | PASS |
| 107 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7203-dev-session.txt"` | `1` | `1` | PASS |
| 108 | `kill -0 "$(awk '{print $1}' "$RUN_DIR/evidence/tc-7203-standins.txt")"; echo $?` | `0` | `0` | PASS |
| 134 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline.json"` | `1` | `1` | PASS |
| 134 | `grep -c '"record_id"' "$RUN_DIR/evidence/tc-7203-decline.json"` | `1` | `1` | PASS |
| 135 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 135 | `grep -c '^result declined$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 135 | `grep -c '^reason The lesson links no Decision Record, issue or merged PR, so it stands on nothing$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `1` | PASS |
| 136 | `grep -c '^key True$' "$RUN_DIR/evidence/tc-7203-closed.txt"` | `1` | `0` | FAIL |
| 178 | `grep -c '^closed 1$' "$RUN_DIR/evidence/tc-7203-read.txt"` | `1` | `1` | PASS |
| 178 | `grep -c '^proposer_reads_reason True$' "$RUN_DIR/evidence/tc-7203-read.txt"` | `1` | `1` | PASS |
| 179 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7203-decline-retry.json"` | `1` | `1` | PASS |
| 179 | `grep -c '^same True$' "$RUN_DIR/evidence/tc-7203-retry.txt"` | `1` | `1` | PASS |
| 180 | `grep -c '"code": "CF104"' "$RUN_DIR/evidence/tc-7203-decline-again.json"` | `1` | `0` | FAIL |
| 180 | `grep -c 'another reason' "$RUN_DIR/evidence/tc-7203-decline-again.json"` | `1` | `0` | FAIL |
| 181 | `grep -c '"code": "CF101"' "$RUN_DIR/evidence/tc-7203-fold.json"` | `1` | `1` | PASS |
| 181 | `grep -c 'closed as declined' "$RUN_DIR/evidence/tc-7203-fold.json"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/testing/refused.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/log.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 182 | `grep -c '^wiki/index.md=1$' "$RUN_DIR/evidence/tc-7203-fold-paths.txt"` | `1` | `1` | PASS |
| 183 | `grep -c '^closes 1$' "$RUN_DIR/evidence/tc-7203-retry.txt"` | `1` | `1` | PASS |

#### TC-7.2-04

| Case line | Command | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 101 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-lab-write.json"` | `1` | `1` | PASS |
| 101 | `grep -c '"status": "ok"' "$RUN_DIR/evidence/tc-7204-factory-write.json"` | `1` | `1` | PASS |
| 102 | `grep -c 'registered lab-1-dev dev' "$RUN_DIR/evidence/tc-7204-dev-session.txt"` | `1` | `1` | PASS |
| 102 | `grep -c 'registered operations-director operations-director' "$RUN_DIR/evidence/tc-7204-od-session.txt"` | `1` | `1` | PASS |
| 103 | `grep -c 'socket_exit=0\|deployed_exit=0\|cursor_exit=0' "$RUN_DIR/evidence/tc-7204-harness-2.txt"` | `3` | `3` | PASS |
| 144 | `grep -c '^agent operations-director 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 144 | `grep -c '^ref wiki/gone.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 145 | `grep -c "^key runner:wiki-lint:$(date +%F):wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' gone.md index-extra gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c '^agent delivery-manager 1$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c '^ref labs/lab-1/wiki/testing/seed-user.md$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 146 | `grep -c "^key runner:wiki-lint:$(date +%F):labs/lab-1/wiki:$(python3 -c 'import hashlib,sys; print(hashlib.sha256("\x1f".join(sys.argv[1:]).encode()).hexdigest()[:12])' testing/seed-user.md link-missing testing/notes/gone.md)$" "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 147 | `grep -c '^lint_keys 2$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 147 | `grep -c '^lengths_ok True$' "$RUN_DIR/evidence/tc-7204-notices.txt"` | `1` | `1` | PASS |
| 148 | `grep -c "^day $(date +%F)$" "$RUN_DIR/evidence/tc-7204-day.txt"` | `1` | `1` | PASS |
| 166 | `grep -c '^notices 1$' "$RUN_DIR/evidence/tc-7204-notices-2.txt"` | `1` | `1` | PASS |
| 196 | `grep -c '^capped 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `0` | FAIL |
| 197 | `grep -c '^distinct 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `0` | FAIL |
| 198 | `grep -c '^total 11$' "$RUN_DIR/evidence/tc-7204-capped.txt"` | `1` | `0` | FAIL |

## Defects

### D-7202-01 — case: the decline help names `proposal_id` twice

`case-7202.log`, case line 156:

```
grep -c 'proposal_id' "$RUN_DIR/evidence/tc-7202-decline-help.txt"
  out: 2
  rc: 0
```

`help_text` in `runtime/celestia/shared/transports/cli/agent_command.py:27-44` prints the contract as
the design asks: description, flag list, the full input schema, errors. The schema names
`proposal_id` once under `properties` and once under `required`. The product is correct; the case
assertion is not. A corrected case asserts presence (`grep -c` of a line that names the field once, or
`grep -q`), not a count of one.

### D-7203-01 — product: the declined close keeps the decline request id

`case-7203.log`, case line 136:

```
grep -c '^key True$' "$RUN_DIR/evidence/tc-7203-closed.txt"
  out: 0
  rc: 1
```

The close record is:

```json
{"id":"01a1b583-4123-7672-8547-e30778f3eeaf","time":"2026-11-07T10:17:20.419Z",
 "agent":"operations-director","kind":"wiki.proposal-closed",
 "request_id":"operations-director:wiki-decline:team-speed",
 "proposal_id":"0199a6f0-0720-7000-8000-000000000720","result":"declined",
 "reason":"The lesson links no Decision Record, issue or merged PR, so it stands on nothing"}
```

`designs/01-project-structure/modules.md:243` says the decline writes one `wiki.proposal-closed`
"keyed `<agent>:wiki-close:<proposal id>`", and `designs/02-factory-records/wiki.proposal-closed.md`
shows `operations-director:wiki-close:0199a6f0-0600-...`. The merge path follows that rule and
TC-7.2-01 proves it (`key True`). The decline path does not: `decline_wiki_proposal_usecase.py:49`
passes `request.request_id` as the record key.

This is a design divergence. The case is consistent with `modules.md`; the code and its docstring
(`decline_wiki_proposal_usecase.py:21`) are not. Fix the code or correct the design with
`bmad-correct-course`; do not close Story 7.2 on the current behaviour.

### D-7203-02 — case: `CF104` is expected where the design says `CF101`

`case-7203.log`, case line 180:

```
grep -c '"code": "CF104"' "$RUN_DIR/evidence/tc-7203-decline-again.json"
  out: 0
  rc: 1
```

The command answered:

```json
{"status": "invalid", "code": "CF101",
 "message": "proposal_id: 0199a6f0-0720-7000-8000-000000000720 is closed already by `operations-director:wiki-decline:team-speed`; a Wiki Proposal closes once"}
```

The second decline uses a new request id (`operations-director:wiki-decline:team-speed:2`) on an
already-closed proposal. `designs/03-ingress-api/rpc/agent.wiki.decline.md` gives `CF101` for "the
proposal is unknown or already closed" and `CF104` only for "request id reused with other input".
`modules.md:243` also says `CF101` when the proposal is closed already. The product matches the
design; the case expectation does not.

### D-7204-01 — case: block 4 does not journal the edited index

`case-7204.log`, case line 196:

```
grep -c '^capped 10$' "$RUN_DIR/evidence/tc-7204-capped.txt"
  out: 0
  rc: 1
```

Block 1 journals each direct edit before the restart (case lines 91-94). Block 4 writes
`wiki/index.md` with the twelve `gone-N.md` entries but adds no journal line. The next loop's state
commit rejects the change (`evidence/runner.log:84`):

```
2026-11-07 10:22:07,093 WARNING celestia.modules.publishing.usecases.commit_state_usecase:
rejected a change the runner did not write: .factory/wiki/index.md
(kept as .factory/archive/rejected/20261107T102207076349Z/.factory/wiki/index.md)
```

The tracked index is restored, so the lint reads the old index and writes no notice:
`capped 0`, `distinct 0`, `total 1`. The snapshot `evidence/7204-after-4/factory-wiki/index.md` holds
the pre-block-4 index. This is the AD-5 stray-change rule working; the case forgot its journal line.
The cap behaviour itself is unverified by this run.

## Evidence

`tests/uat/run/2026-11-07-11/`

| Path | Holds |
| --- | --- |
| `case-720N.sh`, `case-720N.log` | Generated case scripts and their full output, one `VERIFY` line per assertion |
| `build-case.py`, `run-case.sh` | The builder and the guest runner used for this run |
| `evidence/tc-7201-*` | Proposal answer, proposal id and path, write answer, retry answer, wiki read, open count |
| `evidence/7201-after-1/`, `7201-after-2/` | `wiki/testing/test-users.md`, `index.md`, `log.md`, `wiki-proposals/index.jsonl` before and after the retry |
| `evidence/tc-7202-*` | Four CLI answers, the `--help` text, path checks, page read |
| `evidence/7202-after-4/` | The Librarian's `wiki/notes.md`, `index.md`, `log.md` |
| `evidence/tc-7203-*` | Seeded proposal, decline, same-reason retry, other-reason retry, refused fold, close read, retry read |
| `evidence/7203-after-1..3/` | `wiki-proposals/index.jsonl` and `team-speed.md` at each leg |
| `evidence/tc-7204-*` | Both write answers, both notice reads, the lint day, the cap read |
| `evidence/7204-after-2..4/` | Factory and Lab Wikis, `agents/operations-director/inbox.jsonl`, `agents/delivery-manager/inbox.jsonl`, `registry/wiki-lint.json` |
| `evidence/gh-calls.jsonl` | Stand-in `gh` calls only (`acme/uat37`) |
| `evidence/runner.log` | Runner log of the last case; line 84 holds the rejected index |

## VM and guest

- `tart-box stop` ran after the four cases. `tart-box status` reads `tart-box: factory-lab is off`.
- The guest is restored: `/tmp/cfuat-37` is absent, the `-L celestia` tmux server is gone, the harness
  runner is gone, and the guest copy of the run folder and `/tmp/case-720*.log` are deleted.
- The host keeps the branch worktree unmodified apart from this untracked run folder. No commit, no
  push, no GitHub object.
