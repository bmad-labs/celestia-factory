# UAT run 2026-11-02-09 — Story 3.5 Read-back, Plan PR and the User's approval

**Cases**: TC-3.5-01, TC-3.5-02, TC-3.5-03 (both parts) and TC-3.5-04 (all three parts).
**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Factory checkout
`/Users/admin/celestia-factory` on `feat/epic-3-plan-approval`, base `723d5eb` plus the uncommitted Story
3.5 work. Scratch home `/tmp/cfuat-35/home`; scratch runtime `/tmp/cfuat-35/runtime`.
**Verifier**: independent second pass. No product file, test case, spec or planning document was edited.

| Case | Status | Evidence | Note |
| --- | --- | --- | --- |
| TC-3.5-01 | PASS | `evidence/tc-3501-*.{json,jsonl,txt}`, `tc-3501-run.txt` | both parts, no deviation |
| TC-3.5-02 | PASS | `evidence/tc-3502-*.{json,jsonl}`, `tc-3502-run.txt` | three parts; the PO wake itself is not asserted and did not land (see 5.2) |
| TC-3.5-03 | PASS | `evidence/tc-3503-*`, `tc-3503-run.txt` | two of the case's own observation commands fail as written (5.3); the same facts observed through `origin/plan/epic-3` and the recorded check-run |
| TC-3.5-04 | PASS, one sub-assertion NOT RUN | `evidence/tc-3504-*`, `tc-3504-run.txt` | ran on a fresh scratch home (5.4); "the PO can rebase and record a new answer" not exercised |

## 1. Host gates

Run from the repo root, in the order AGENTS.md names.

| Command | Result |
| --- | --- |
| `uv run --no-project --with ruff==0.17.3 ruff format --check` | `879 files already formatted` |
| `uv run --no-project --with ruff==0.17.3 ruff check` | `All checks passed!` |
| `uv run --no-project --with pytest==9.2.0 ... pytest -q` | `2688 passed in 60.14s` |
| `node --test "installer/**/test_*.mjs"` | `tests 36 / pass 36 / fail 0` |

These match the builder's report (879 / clean / 2688 / 36).

## 2. Falsification of the two review fixes

Each mutation was made by hand, the named test run, then the file restored from a copy taken before the
edit. Restore was proved by `shasum -a 256` on the file and, for the tracked file, on `git diff`.

### H1 — the lost merge answer (`execute_request_usecase.py`)

The H1 fix is the `merged_at` re-read inside `_merge_pr`'s failure path
(`runtime/celestia/modules/delivery/usecases/execute_request_usecase.py:282-284`). Removed those three
lines, then:

```
pytest -q .../test_execute_request_usecase.py::test_should_answer_done_when_the_merge_landed_and_its_answer_was_lost
F  1 failed in 0.66s
    assert first.to_data()["outcome"].startswith(f"PR {PR} squash-merged")
E   KeyError: 'outcome'
    test_execute_request_usecase.py:502
```

RED, on the assertion the test exists for: without the re-read the first answer carries `code: CF402`
instead of an outcome. Restored (sha256 `79f37abe…ff04`, unchanged from before the edit), test GREEN
(`1 passed`).

A second mutation shows the two `merged_at` checks guard different matrix rows. Removing the early return
in `_merge` (`execute_request_usecase.py:156-157`, the `MERGED_ALREADY` row) left the lost-answer test
GREEN and turned `test_should_answer_done_without_a_second_merge_when_the_pr_is_already_merged` RED:

```
assert result.to_data()["outcome"] == f"PR {PR} was already merged"
E  KeyError: 'outcome'      test_execute_request_usecase.py:395
```

Restored, sha256 back to `79f37abe…ff04`.

### M1 — the first-sight cursor guard (`watch_github_usecase.py`)

Reverted the guard (`runtime/celestia/modules/observing/usecases/watch_github_usecase.py:150-152`) to the
pre-fix shape `plan_moved[pull.number] = since or now`:

```
pytest -q .../test_watch_github_usecase.py::test_should_deliver_the_comment_when_the_first_sight_read_failed
F  1 failed in 0.11s
    assert snapshots.document["plan_prs"] == []
E   AssertionError: assert [{'pr': 51, 'seen_until': '2026-11-02T09:00:00Z'}] == []
    Left contains one more item: {'pr': 51, 'seen_until': '2026-11-02T09:00:00Z'}
    test_watch_github_usecase.py:441
```

RED on the guard's own sentence: a failed first read must leave the PR out of the cursor. Restored
(sha256 `e215db46…1161`; `git diff` of the file sha256 `97544d5a…2e5d` before and after), 42 tests in the
two modules GREEN.

## 3. Harness

`setup.py` lays out `/tmp/cfuat-35`: a bare `origin.git` whose `staging` holds `README.md` and
`.ai-aftifacts/planning-artifacts/epics.md`; a `gate` clone with a `state/` worktree on `factory/state`;
a `work` clone with a `po` worktree on `plan/epic-3` holding `factory-plan.yaml` plus the Epic 3 section of
`epics.md`, pushed to `origin plan/epic-3`; a runtime copy whose `AppTokenOnFirstUse` answers
`uat-token-N`; `$FACTORY_HOME/config/factory.toml` with `user_github_login = "octocat"`,
`always_review = ["src/auth/**"]`, and `RUNTIME/config` as one symlink per entry to it, so the case's
`sed` on `$FACTORY_HOME/config/factory.toml` reaches the file the runner reads.
`$RUN_DIR/bin/gh` is the stateful stand-in `fake-gh.py` (it answers `pr list` both shapes, `pr create`,
`pr view` with state and comments, `pr merge`, `issue view`, `issue comment`, and the `check-runs` POST);
`$ROOT/tools/claude/2.1.308/claude` is a stand-in that answers `--version` and `agents --json` from the
registry, so a wake can land on the bell rung. `run-case.py` runs a case file's own ```` ```bash ````
blocks in order, each in one shell that sources `env.sh`. GitHub, the keychain, the product repo and the
User's tmux were never touched.

Commands, verbatim:

```
sh tests/uat/run/2026-11-02-09/start-harness.sh fresh     # runner up, scratch home rebuilt
uv run --no-project python tests/uat/run/2026-11-02-09/run-case.py tests/uat/testcases/TC-3.5-0N-*.md
```

TC-3.5-01, 02 and 03 ran on one scratch home in that order. TC-3.5-04 ran on a second, fresh one.

## 4. Results

### 4.1 TC-3.5-01 — PASS

Part 1, `evidence/tc-3501-run.txt`:

```
{"status": "ok", ..., "data": {"pr": 42, "url": "https://github.com/acme/uat35/pull/42", "base": "staging"}}
.ai-aftifacts/implementation-artifacts/factory-plan.yaml
.ai-aftifacts/planning-artifacts/epics.md
```

`evidence/tc-3501-create-call.jsonl` holds the one `gh` call:

```
["pr", "create", "--head", "plan/epic-3", "--base", "staging", "--title", "The Epic 3 plan",
 "--body-file", "-", "--repo", "acme/uat35"]
```

with `stdin`:

```
**[Nahida · PO]**

**What I understood**

Epic 3 hands the plan to the User in plain words and merges it only after a yes.

**Gaps**

- The Blueprint names no currency for the budget.
- No CI workflow is named.

**Always review**

- `src/auth/**`

<!-- factory-agent=po; key=pr:plan/epic-3:843879bc869a -->
```

Part 2 (`tc-3501-create-empty.jsonl`), `always_review = []`:

```
**Always review**

The Blueprint names no always-review areas. You can add some in `factory.toml` (`always_review`).
```

Every `Then` line holds: `ok` with `base: staging` and a PR number; the argv exactly as the case writes it;
the header, then `**What I understood**` and the summary; then `**Gaps**` with both lines; then
`**Always review**` with `- \`src/auth/**\``; the two Plan paths and no third; the marker with 12 hex.

### 4.2 TC-3.5-02 — PASS

```
plan-items: 1 [('user-reply', 'po', 'https://github.com/acme/uat35/pull/51#issuecomment-2001')]
plan-prs: [{'pr': 51, 'seen_until': '2026-11-02T11:19:27Z'}]
fields: ['escalations', 'issues_since', 'plan_prs', 'silver_prs', 'updated_at']
items: 1 -> 1
plan-prs-now: []
```

`evidence/tc-3502-items.jsonl` holds exactly one `inbox.item`, `request_id runner:user-reply:2001`, `to po`,
`ref` the User's comment URL; the bot's comment (2002) wrote nothing. `seen_until` is the comment's
`createdAt`. The second loop wrote no item, and after PR 51 left the open list the cursor is `[]`.

Part 3 (`tc-3502-decision.json`, `tc-3502-decision-record.jsonl`):

```
{"decision_id": "01a19bfa-5156-77c6-8cb2-fa6118e4fdb6",
 "copy_url": "https://github.com/acme/uat35/pull/51#issuecomment-3001"}
…"kind":"decision.recorded"…"subject":"split"…"pr":51,
 "sha":"ab14619ff0006e24e525531e486e889e8d37071d","work_unit":"epic-3"…
```

The copy reached PR 51 through the stand-in (`gh-calls.jsonl`, `issue comment 51 --body-file -`).

The PO wake the watch fires is not a `Then` line of this case. It was attempted and did not land: the
session registered for `po` in the earlier block had exited, so the wake handler found no live session.

### 4.3 TC-3.5-03 — PASS

```
{"status": "ok", ..., "data": {"request_record_id": "01a19bfe-6db3-…", "state": "accepted",
 "outcome": "PR 51 squash-merged to staging with epic-3 approved by 01a19bfe-6d2f-…"}}
```

`evidence/tc-3503-requests.jsonl` holds one `request.submitted` (DM, pr 51, sha `e513fe1c…`, `epic-3`) and
one `request.done` whose `request_ref` is that submitted id and whose `outside_key` is
`merge:51:e513fe1ceaf01141ffaaed8d88353fc060fed314`.

The one `gh` merge (`tc-3503-merge-call.jsonl`):

```
["pr", "merge", "51", "--squash", "--match-head-commit", "b148f0d49f1cf2ff03317481fa1def6b37c676d3",
 "--repo", "acme/uat35"]
```

The check run (`tc-3503-check-run.txt`, `tc-3503-check-call-origin.jsonl`): `factory/graded` on
`b148f0d4…` with `conclusion: "success"`, `external_id "merge:51:b148f0d4…"`.

The approval commit is one added line and nothing else (`tc-3503-commit-origin.diff`):

```
@@ -3,0 +4 @@ work_units:
+    approved_by: 01a19bfe-6d2f-7727-9a65-9e6d784ae977
```

`tc-3503-plan-after-origin.yaml` parses and carries `approved_by` on `epic-3`, after `- id:`.

The DM got one `request-outcome` item (`tc-3503-dm-inbox.jsonl`) and was woken: the bell rung landed,
`evidence/tc-3503-dm-bell.txt` reads

```
[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message.
```

and `evidence/runner.log` holds no `claude agents --json failed` line.

Retry with the same request id (`tc-3503-merge-again.json`, `tc-3503-merge-count.txt`): the same
`request_record_id` and the same `outcome`, `merge-calls: 1 -> 1`, `requests.jsonl` still one
`request.done`.

### 4.4 TC-3.5-04 — PASS, one sub-assertion NOT RUN

Part 1, no Decision Record (`tc-3504-no-record.json`, `tc-3504-refused.jsonl`, `tc-3504-merges.txt`):

```
{"status": "ok", ..., "data": {"request_record_id": "01a19bfa-9c88-…", "state": "accepted", "code": "CF401"}}
…"code":"CF401","message":"no Decision Record approves PR 51 at ae86c76 for epic-3; the PO records the
User's answer with subject `split` or `new-epic`, this PR, this SHA and the unit"
0
```

Part 2, a code path (`tc-3504-code-path.json`, `tc-3504-code-refused.jsonl`):

```
…"code": "CF412"
…"message":"PR 52 changes src/auth/login.py, which is not a Ticket Tree file; move that change to a Story PR"
```

Part 3, `staging` moved (`tc-3504-stale.json`, `tc-3504-stale-refused.jsonl`):

```
…"code": "CF402"
…"message":"`staging` moved since this Plan PR's branch point fddf7f3, with more than `done` status lines;
rebase the branch, record the answer again at the new head SHA, and ask again"
```

No `pr merge` and no `check-runs` call reached the stand-in in any part (`tc-3504-gh-calls.jsonl`: 0 and
0). PR 51 stayed `OPEN` with `mergedAt: null`, and the gate's `origin/plan/epic-3` still held the SHA the
request named.

NOT RUN: the last `Then`, "the PO can rebase and record a new answer". The refusal names the two steps and
the PO's answer is bound to the SHA it read (`approves_plan`), but this run did not drive the rebase and the
second merge.

## 5. Deviations from the case text

1. **A config path.** The runner reads `RUNTIME/config`; the cases edit `$FACTORY_HOME/config/factory.toml`.
   The harness makes `RUNTIME/config` one symlink per entry to `$FACTORY_HOME/config`, so the case's `sed`
   reaches the file the runner reads. No case command changed.
2. **TC-3.5-02's PO wake.** Not asserted by the case; not landed, because the registered `po` shell had
   exited by the tick. The item, the cursor and the decision record are the case's own assertions and all
   hold.
3. **TC-3.5-03's two observation commands.** `git -C "$FACTORY_HOME/gate" show plan/epic-3` fails: the gate
   is a clone, so it holds `origin/plan/epic-3` and no local `plan/epic-3`. `grep '"check-runs"'` matches
   nothing: the log line holds `"repos/acme/uat35/check-runs"`, so the quoted-token pattern misses it. Both
   are case-text defects, not product defects. The same facts were observed through
   `origin/plan/epic-3` (`tc-3503-commit-origin.diff`, `tc-3503-plan-after-origin.yaml`,
   `tc-3503-origin-head.txt`, `tc-3503-gate-origin-head.txt`) and through the recorded check-run
   (`tc-3503-check-run.txt`). The case's own `tc-3503-commit.diff` and `tc-3503-plan-after.yaml` exist but
   are empty for that reason; `tc-3503-check-call.jsonl` is empty for the same reason.
4. **TC-3.5-04 ran on a fresh scratch home.** Its precondition — "no `decision.recorded` names PR 51 at the
   current head" — cannot hold after TC-3.5-02 recorded exactly that answer at that SHA and TC-3.5-03
   merged it. The case does not say it needs a reset. With one home, part 1 would find the record and merge
   again instead of refusing `CF401`.
5. **TC-3.5-04's last `Then`** is a consequence, not an observation; it was not driven (4.4).

## 6. Acceptance criteria — proof level

| AC (epics.md Story 3.5) | Proof | Level |
| --- | --- | --- |
| AC1 Plan PR targets `staging`, Ticket Tree files only, body opens with the read-back | `test_should_open_a_plan_pr_on_staging_with_the_summary_first…`, `…_the_gaps_and_the_always_review_areas…`, `…_say_that_no_area_is_named…`, `test_read_back.py`; TC-3.5-01 | behaviour, real; "Ticket Tree only" is observed on the branch and enforced at merge (`CF412`), not at open |
| AC2 a User comment becomes one `user-reply` item, cursor moves, second loop silent | `test_watch_github_usecase.py` (five plan tests), `test_github_watch.py`; TC-3.5-02 | behaviour, real |
| AC3 accepted, `request.submitted`, record and path checks, `factory/graded`, squash merge, `request.done`, `approved_by` | `test_execute_request_usecase.py` (21 tests, real `git` over a bare origin), `test_plan_pr_only.py`, `test_approved_by.py`, `test_decision.py`, `test_github_gh_api.py`, `apps/test_runner_app.py`; TC-3.5-03 | behaviour, real |
| AC3 "privileged requests run one at a time" | `ThreadPoolExecutor(max_workers=1)` at `apps/runner_app.py:326` | **inspection only — no test, no UAT** |
| AC4 no record → `CF401`, foreign path → `CF412` | `test_execute_request_usecase.py`, TC-3.5-04 parts 1–2 | behaviour, real |
| AC4 `staging` moved → `CF402`, `sprint-status.yaml` conflict → `CF401` back to the PO | `test_staging_move.py` (table), `…_refuse_cf402_when_staging_moved…`, `…_merge_when_staging_moved_only_by_done_status_lines…`; `…_refuse_cf401_and_leave_the_pr_open_when_github_refuses_the_merge` | `CF402` proven end to end (TC-3.5-04 part 3); the sprint-status conflict is unit-only, no UAT |
| AC5 every Plan PR needs a Decision Record | `test_should_refuse_cf401_and_merge_nothing_when_no_decision_record_names_the_pr`; TC-3.5-04 part 1 | behaviour, real; the Epic 5 lighter rule is correctly absent |

## 7. Verification summary

**Verified.** The four host gates match the report (879 / clean / 2688 / 36). Both reported fixes are
load-bearing: removing each one makes its named test fail on its own assertion (section 2). TC-3.5-01,
02, 03 and 04 pass on the VM against a real runner, a real `git` over a local bare origin and a stand-in
`gh`, with the read-back body, the `user-reply` item and cursor, the single approval commit, the
`factory/graded` check, the squash merge, `request.done` with `merge:51:<sha>`, the DM item plus a landed
bell, the retry with no second merge, and `CF401` / `CF412` / `CF402` with nothing merged.

**Unverified.** "Privileged requests run one at a time" has no test and no UAT; it rests on
`runner_app.py:326`. TC-3.5-04's "the PO can rebase and record a new answer" was not driven. The
`sprint-status.yaml` GitHub-conflict path is unit-only. The PO wake in TC-3.5-02 did not land (not
asserted).

**Needs the User.** (1) Decide whether the TC-3.5-03 `git show plan/epic-3` and `grep '"check-runs"'`
commands should be corrected, and whether TC-3.5-04 should say it needs a fresh home. (2) Decide whether
"one at a time" needs a test before the Story closes. (3) The four case files still say `**Status**: NOT
RUN` and `## Observed` `Not run yet`: this verifier may write only under
`tests/uat/run/2026-11-02-09/`, so the observations live here instead of in the case files.
