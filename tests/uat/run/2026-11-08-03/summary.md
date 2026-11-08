# UAT run 2026-11-08-03 — Story 7.7, TC-7.7-01 and TC-7.7-02

First run for Story 7.7. Branch `feat/7-7-wiki-publish`, uncommitted. VM `factory-lab`, headless
(`tart-box start`); no `cua-vm` call and no desktop step, because every assertion reads a file, a
response object or the stand-in `gh` call log. Host tree synced with the `AGENTS.md` §15 `rsync`
command before the run. Guest local time is UTC.

No case file was edited. A case that cannot state its own Then is BLOCKED, and the product facts it
targets are shown by separate diagnostics that are labelled as such.

## Result

| Case | Verdict | Basis |
| --- | --- | --- |
| TC-7.7-01 | BLOCKED | The case's Then waits for `"digest": "` in `registry/wiki-publish.json`, and a fresh harness home already holds that field with the **empty** digest `e3b0c442…` before the page lands. The Then read the state 60 s before the publish: `creates 0`, `checks 0`, `merges 0`, and `creates_after 1`. The publish itself then ran and did every expected call (PR 42, marker, check, squash merge) — see Diagnostics. |
| TC-7.7-02 | BLOCKED | Block A and Block B read the same empty-digest state, so `creates_before 0` and `digest_unchanged False`. Block B's Lab facts and **all of Block C** passed. |

No product defect found. Two case defects, one per case, of the same cause. One run-hygiene defect,
made by the runner, is named below.

## Harness gate

- Control: YES. The real `celestia wiki write` ran from a shell registered as the Operations Director
  and, for the Lab page, as the Dev Agent, on the story-3-7 scratch home, with the stand-in `gh` first
  on `PATH`. The real `runner_app.py` served the `publishing` `loop`.
- Observation: YES. The verdicts read `registry/wiki-publish.json`, the stand-in `gh` call log
  (`pr create` argv and `stdin`, the `check-runs` `POST` body, `pr merge` argv), the bare `origin`'s
  `refs/heads/staging` and `wiki/<date>` trees, `labs/lab-1/wiki/` on the gate clone, and
  `evidence/runner.log`. The product's own report is not the observation.
- Real GitHub: none. The only `gh` on `PATH` for the runner was `/tmp/cfuat-37/bin/gh`. No keychain
  item was read. The User's product repo, tmux server and Claude Code were not touched.

## Environment and preconditions

`start-harness.sh fresh` ran five times (TC-7.7-01, TC-7.7-02 × 2 blocks, 2 diagnostics) and each time
printed `socket_exit=0 deployed_exit=0 cursor_exit=0` with a `main=` SHA.

| Case | `main=` at start |
| --- | --- |
| TC-7.7-01 | `a506e0a57882e418c8bca17f5dfbc8f182e575db` |
| TC-7.7-02 Block A/B | `d2964b43755b5b1d59e1da528c2515152756a221` |
| TC-7.7-02 Block C | `254387879f175dbf0e11dd7a1f0fbefdf8a1c706` |
| diag-publish | `0a343d991de0a65706039bb23b7fb431098ca05b` |
| diag-refusal | `17d4556468a1e88ac112bd1e4d7ae60d6205ffd8` |

`test ! -e /tmp/cfuat-37` printed `0` before the run and after every cleanup.

## TC-7.7-01, values

The write was accepted:

```json
{"status": "ok", "code": "CF000", "message": "Done", "data": {"path": "wiki/testing/publish.md"}}
```

Every Then read before the publish, from `evidence/tc-7701-*.txt`:

| Check | Expected | Observed |
| --- | --- | --- |
| `digest_len` | 64 | 64 (**the empty digest**, see below) |
| `pending` | False | False |
| `creates` | 1 | **0** |
| `head` / `base` / `title` | `wiki/<today>` / `staging` / `wiki: publish <today>` | absent, no create to read |
| `pr_head` / `pr_base` | `wiki/2026-11-08` / `staging` | `none` / `none` |
| `checks` | 1 | **0** |
| `merges` | 1 | **0** |
| `merged_state` | MERGED | `none` |
| `docs/wiki/testing/publish.md` on `staging` | 1 | **0** |
| `labs/` on `staging` | 0 | 0 |
| `creates_before` / `creates_after` | 1 / 1 | **0 / 1** |

`evidence/tc-7701-publish.txt`, verbatim:

```
digest_len 64
pending False
creates 0
pr_head none
pr_base none
```

Why: `start-harness.sh` returns only after the first `loop` tick (`cursor_exit=0`). That tick runs
`PublishWikiUseCase` over an empty Wiki, and the handler's `_cut` takes the `not pages` branch and saves
`{"digest": "<sha256 of nothing>"}` (`publish_wiki_handler.py:99-102`). The case's Then,
`grep -q '"digest": "'`, matches that record, so it passed through in the first second. The page's own
publish came on the next tick, 60 s later, and the last Then counted it: `creates_after 1`.

## TC-7.7-02, values

Block A — the state the case copied, `evidence/tc-7702-published-state.json`:

```json
{
  "digest": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
}
```

| Block | Check | Expected | Observed |
| --- | --- | --- | --- |
| A | state names the published digest | a published digest | **empty digest `e3b0c442…`** |
| A | `state_unchanged` | True | **False** |
| A | `creates_before` / `creates_after` | 1 / 1 | **0 / 1** |
| B | `creates` | 1 | 1 |
| B | `digest_unchanged` | True | **False** (state moved when Block A's publish landed) |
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

Block C is a full pass, read from `evidence/tc-7702-refusal.txt`. The stray branch head was unchanged
before and after, `wiki/2026-11-08` carried no `docs/wiki/` path, and the stand-in saw no `pr create`,
no `check-runs` `POST` and no `pr merge`.

Block A and Block B fail on the same cause as TC-7.7-01, with no race: Block A starts after
`start-harness.sh` has already let the first tick record the empty digest, then writes the page. The
wait's first test is therefore always true, and `cp` always copies the empty-digest state.

## Diagnostics (not cases)

Two scripts observed the facts the blocked Thens could not read. Neither is a case, and neither
replaces a verdict.

`diag-publish.sh` — it reads the state before any write, then waits for a `pr create` instead of a
digest:

| Check | Expected | Observed |
| --- | --- | --- |
| `empty_digest` before any write | True | True (`e3b0c442…`) |
| `creates` | 1 | 1 |
| `head` / `base` | `wiki/2026-11-08` / `staging` | `wiki/2026-11-08` / `staging` |
| `title` | `wiki: publish 2026-11-08` | `wiki: publish 2026-11-08` |
| `body` marker | `<!-- factory-agent=runner; key=wiki:<date>:<sha> -->` | `<!-- factory-agent=runner; key=wiki:2026-11-08:cc5d4385ccdd1071bab823dbcf1283e84d60857f -->` |
| `check_name` / `check_conclusion` | `factory/graded` / `success` | `factory/graded` / `success` |
| `check_head_len` | 40 | 40 |
| `external_id` | `wiki:<date>:<head sha>` | `wiki:2026-11-08:cc5d4385ccdd1071bab823dbcf1283e84d60857f` |
| `key_sha_matches_head` | True | True |
| `merges` / `squash` / `match_head` | 1 / True / True | 1 / True / True |
| `subject` | `wiki: publish 2026-11-08` | `wiki: publish 2026-11-08` |
| `merged_state` | MERGED | MERGED |
| state digest length, pending | 64, False | 64, False |
| `docs/wiki/testing/publish.md` on `staging` | 1 | 1 |
| `labs/` on `staging` | 0 | 0 |

The page on `staging`, verbatim (`evidence/diag-staging-page.md`):

```
# Publish runbook

The runner publishes this page to docs/wiki.
```

`diag-refusal.sh` — it re-reads Block C's refusal message, because a later harness start overwrote
`evidence/runner.log`. The line, `evidence/diag-refusal-line.txt`:

```
celestia.utils.factory_error.FactoryError: the Wiki publish changes src/stray.py, which is outside `docs/wiki/`; nothing was pushed
```

Its facts: `day_head_unchanged True`, `docs_wiki_on_day_branch 0`, `pr_create 0`, `check_posts 0`,
`merges 0`, `pending False`, count `1`. The refusal fires in `_check_paths` before the push
(`publish_wiki_handler.py:200-206`), so the day branch keeps the stray head.

## Defects

1. **TC-7.7-01, wrong observation point.** The Then's wait
   `grep -q '"digest": "' "$FACTORY_HOME/registry/wiki-publish.json"` cannot tell the published digest
   from the empty digest a fresh home records on its first tick. The case reads ~60 s too early and
   its later `sleep 70` then sees the publish it should have measured. Fix on the case side: wait for a
   digest other than `e3b0c442…`, or for the `pr create` call.
2. **TC-7.7-02, same defect in Block A and Block B.** Block A's `cp` always copies the empty-digest
   state, so `state_unchanged` and `digest_unchanged` cannot be True. Block C is correct and passed.
3. **Run hygiene, made by this runner.** `start-harness.sh` writes `evidence/runner.log`, so the next
   harness start overwrites the previous case's log. TC-7.7-02's refusal log was lost that way; its
   count survives in `evidence/tc-7702-refusal.txt`, and the message was re-read by `diag-refusal.sh`.
   A case needs its own log file name.

No product change is proposed. The publish path, the digest gate, the Lab exclusion and the
out-of-prefix refusal all behaved as the Story describes when observed after the publish.

## Evidence map

| File | What it holds |
| --- | --- |
| `case-7701.log`, `case-7702.log` | the two cases as they ran, verbatim blocks |
| `diag-publish.log`, `diag-refusal.log` | the two diagnostics as they ran |
| `evidence/tc-7701-*.txt/json` | TC-7.7-01's own evidence files |
| `evidence/tc-7702-*.txt/json` | TC-7.7-02's own evidence files |
| `evidence/diag-*` | the diagnostics' files |
| `evidence/gh-calls.jsonl` | the diag-refusal run's calls |
| `evidence/gh-calls.jsonl.20261108T124041Z.prev` | TC-7.7-01's calls: `pr list`, `pr create`, check `POST`, `pr merge 42` |
| `evidence/gh-calls.jsonl.20261108T124411Z.prev` | TC-7.7-02 Block A/B's calls |
| `evidence/gh-calls.jsonl.20261108T124808Z.prev` | TC-7.7-02 Block C's calls (loops only, no publish) |
| `evidence/gh-calls.jsonl.20261108T125128Z.prev` | diag-publish's calls |
| `evidence/runner.log` | the diag-refusal run's log (the only one left, see Defect 3) |

## VM and guest state

`tart-box start` at the run start; `tart-box stop` after the run. The scratch home `/tmp/cfuat-37` was
removed by every `stop-harness.sh` and is absent. No orphan `sleep 3600` process is left. The product
runner for `bmad-labs/celestia-factory-test` (pid 434) was already running when the run started and was
left as found. No config, threshold or profile was changed, so nothing had to be restored.
