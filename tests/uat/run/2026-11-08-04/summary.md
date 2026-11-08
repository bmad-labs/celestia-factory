# UAT run 2026-11-08-04 — Story 7.7, TC-7.7-01 and TC-7.7-02

Second run for Story 7.7. Branch `feat/7-7-wiki-publish`, uncommitted. VM `factory-lab`, headless
(`tart-box start`); no `cua-vm` call and no desktop step, because every assertion reads a file, a
response object, a bare repo ref or the stand-in `gh` call log. Host tree synced with the `AGENTS.md`
§15 `rsync` command before the run. Guest local time is UTC (`Sun Nov  8 13:16:15 UTC 2026` at start).

No case file was edited. The two case fixes from run 2026-11-08-03 are present and both hold:
the Then waits for a digest other than the empty-Wiki digest, and `start-harness.sh` moves
`evidence/runner.log` to `runner.log.<utc>.prev` before a second start in the same `RUN_DIR`.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.7-01 | **PASS** | One publish with a 64-char non-empty digest, one PR `wiki/2026-11-08` → `staging`, one `factory/graded` success at the PR head with matching key, one squash merge at the checked head, the page on `staging`, no `labs/` path, and no second PR on the next loop. |
| TC-7.7-02 | **PASS** | Block A: publish lands, then the next loop changes neither the state nor the create count. Block B: the Lab Wiki page is on `factory/state` and listed in the Lab index while the digest and the create count do not move. Block C: `CF412` refusal naming `src/stray.py`, with no push, no check, no PR, no merge, no pending state and an unchanged day-branch head. |

No product defect and no case defect found in this run.

## Harness gate

- Control: YES. The real `celestia wiki write` ran from a shell registered as the Operations Director
  and, for the Lab page, as the Dev Agent, on the story-3-7 scratch home, with the stand-in `gh` first
  on `PATH`. The real `runner_app.py` served the `publishing` `loop`.
- Observation: YES. The verdicts read `registry/wiki-publish.json`, the stand-in `gh` call log
  (`pr create` argv and `stdin`, the `check-runs` `POST` body, `pr merge` argv), the bare `origin`'s
  `refs/heads/staging` and `wiki/<date>` trees and blobs, `labs/lab-1/wiki/` on the gate clone, and
  `evidence/runner.log`.
- Real GitHub: none. The only `gh` on `PATH` for the runner was `/tmp/cfuat-37/bin/gh`. No keychain
  item was read. The User's product repo, tmux server and Claude Code were not touched.

## Environment and preconditions

`start-harness.sh fresh` ran three times (TC-7.7-01, TC-7.7-02 Blocks A/B, TC-7.7-02 Block C) and each
time printed `socket_exit=0 deployed_exit=0 cursor_exit=0` with a `main=` SHA.

| Block | `main=` at start |
| --- | --- |
| TC-7.7-01 | `828859ea0985c91d88dde5d60c0b9db8ea98ab60` |
| TC-7.7-02 Blocks A/B | `db30c47e7c8391e9c5a9a316a5e66bae78a25643` |
| TC-7.7-02 Block C | `19be505b1e8b4834f4669615984ca62945f54c70` |

`test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"` printed `0` and
`test ! -e /tmp/cfuat-37` printed `0` at the start of both cases. The scratch home is absent again
after every `stop-harness.sh`.

## TC-7.7-01, values

The write was accepted:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "wiki/testing/publish.md"}}
```

| Check | Expected | Observed |
| --- | --- | --- |
| `digest_len` | 64 | 64 |
| `pending` | False | False |
| `creates` | 1 | 1 |
| `head` / `base` | `wiki/<today>` / `staging` | `wiki/2026-11-08` / `staging` |
| `title` | `wiki: publish <today>` | `wiki: publish 2026-11-08` |
| PR body marker | `<!-- factory-agent=runner; key=wiki:<today>:<sha> -->` | `<!-- factory-agent=runner; key=wiki:2026-11-08:1b829fcdeb52f5f0d515224d70d4c132f42a9467 -->` |
| `pr_head` / `pr_base` | `wiki/2026-11-08` / `staging` | `wiki/2026-11-08` / `staging` |
| `checks` | 1 | 1 |
| `name` / `conclusion` | `factory/graded` / `success` | `factory/graded` / `success` |
| `head_sha_len` | 40 | 40 |
| `external_id` | `wiki:<today>:<head sha>` | `wiki:2026-11-08:1b829fcdeb52f5f0d515224d70d4c132f42a9467` |
| `key_sha_matches_head` | True | True |
| `merges` | 1 | 1 (PR 42) |
| `squash` / `match_head` | True / True | True / True |
| `subject` | `wiki: publish <today>` | `wiki: publish 2026-11-08` |
| `merged_state` | MERGED | MERGED |
| `docs/wiki/testing/publish.md` on `staging` | 1 | 1 |
| `labs/` on `staging` | 0 | 0 |
| `creates_before` / `creates_after` | 1 / 1 | 1 / 1 |

The page on `staging`, verbatim (`evidence/tc-7701-staging-page.md`):

```
# Publish runbook

The runner publishes this page to docs/wiki.
```

Commands that produced the values:

```
python3 - ... <<'PY'  > evidence/tc-7701-publish.txt   # digest_len, creates, head, base, title, body
python3 - ... <<'PY'  > evidence/tc-7701-check.txt     # checks, name, external_id, key match
python3 - ... <<'PY'  > evidence/tc-7701-merge.txt     # merges, squash, match_head, subject
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging > evidence/tc-7701-staging-tree.txt
git --git-dir "$UAT_ORIGIN" show staging:docs/wiki/testing/publish.md > evidence/tc-7701-staging-page.md
grep -c '"pr", "create"' "$UAT_GH_LOG"                 # before and after sleep 70
```

## TC-7.7-02, values

Block A — the published state the case copied, `evidence/tc-7702-published-state.json`:

```json
{
  "digest": "6917a7e432ab4a5163259284d60e529e5551eb6c093f616c1f9ea630755ef60d"
}
```

| Block | Check | Expected | Observed |
| --- | --- | --- | --- |
| A | recorded digest differs from the empty digest | yes | yes, `6917a7e4…` |
| A | `pr create` count after the publish | 1 | 1 |
| A | `state_unchanged` | True | True |
| A | `creates_before` / `creates_after` | 1 / 1 | 1 / 1 |
| B | `creates` | 1 | 1 |
| B | `digest_unchanged` | True | True |
| B | `lab_page_exit` | 0 | 0 |
| B | Lab Wiki index lists `testing/lab-note.md` | 1 | 1 |
| C | `refusal_naming` | at least 1 | 2 |
| C | `pr_create` | 0 | 0 |
| C | `check_posts` | 0 | 0 |
| C | `merges` | 0 | 0 |
| C | `pending` | False | False |
| C | `day_head_unchanged` | True | True |
| C | `docs_wiki_on_day_branch` | 0 | 0 |

The Lab write was accepted and stayed on `factory/state`:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "labs/lab-1/wiki/testing/lab-note.md"}}
```

Commands:

```
for _ in $(seq 1 150); do ... test "$PUBLISHED" != "$EMPTY_DIGEST" ...   # Block A wait
shasum "$FACTORY_HOME/registry/wiki-publish.json"                        # Block A state_unchanged
grep -c '"pr", "create"' "$UAT_GH_LOG"                                   # Block A and B create counts
test -f "$FACTORY_HOME/gate/state/.factory/labs/lab-1/wiki/testing/lab-note.md"
grep -c 'testing/lab-note.md' "$FACTORY_HOME/gate/state/.factory/labs/lab-1/wiki/index.md"
git --git-dir "$UAT_ORIGIN" rev-parse "refs/heads/wiki/2026-11-08"       # before and after
git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only "wiki/2026-11-08" > evidence/tc-7702-stray-branch-tree.txt
python3 - ... <<'PY' > evidence/tc-7702-refusal.txt                      # the seven Block C facts
```

Block C facts, `evidence/tc-7702-refusal.txt`:

```
refusal_naming 2
pr_create 0
check_posts 0
merges 0
pending False
day_head_unchanged True
docs_wiki_on_day_branch 0
```

The refusal line, `evidence/tc-7702-refusal-line.txt`:

```
celestia.utils.factory_error.FactoryError: the Wiki publish changes src/stray.py, which is outside `docs/wiki/`; nothing was pushed
```

The day-branch head was `42e45a616473b228058c535d3369503a635170d8` before and after.

## Evidence map

| File | What it holds |
| --- | --- |
| `case-7701.sh`, `case-7702.sh` | the two cases as they ran, verbatim blocks |
| `case-7701.log`, `case-7702.log` | the two cases' console output |
| `evidence/tc-7701-*.txt/json/md` | TC-7.7-01's own evidence files |
| `evidence/tc-7702-*.txt/json/md` | TC-7.7-02's own evidence files |
| `evidence/gh-calls.jsonl` | Block C's calls: loops only, no publish |
| `evidence/gh-calls.jsonl.20261108T133309Z.prev` | TC-7.7-01's calls: `pr create`, one check `POST`, `pr merge 42` |
| `evidence/gh-calls.jsonl.20261108T133737Z.prev` | TC-7.7-02 Blocks A/B's calls: `pr create`, one check `POST`, `pr merge 42` |
| `evidence/runner.log` | Block C's runner log, with the two `CF412` refusals |
| `evidence/runner.log.20261108T133739Z.prev` | TC-7.7-02 Blocks A/B's runner log |
| `evidence/runner.log.20261108T133310Z.prev` | TC-7.7-01's runner log |
| `evidence/tc-7702-runner.log` | a copy of Block C's log taken at assertion time |

The three `runner.log` files prove the harness rotation works: the three starts each kept the earlier
log, so no case lost its log to a later start.

## Defects

None found. No product change is proposed. The publish path, the digest gate, the Lab exclusion and
the out-of-prefix refusal all behaved as Story 7.7 describes.

Observation, not a verdict change: each case's Cleanup runs `kill "$(cat …-standin.txt)"`, which stops
the subshell but leaves its `sleep 3600` child. This run left three of them (`3596`, `4181`, `4802`);
the runner killed them before stopping the VM. It affected no assertion.

## VM and guest state

`tart-box start` at the run start; `tart-box stop` after the run. The scratch home `/tmp/cfuat-37` was
removed by every `stop-harness.sh` and is absent. No orphan `sleep 3600` process is left. The product
runner for `bmad-labs/celestia-factory-test` (pids `463`, `622`) was already running when the run
started and was left as found. No config, threshold or profile was changed, so nothing had to be
restored. The guest checkout carries this run's folder; the host tree was not changed by the run.
