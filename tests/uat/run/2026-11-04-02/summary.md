# Story 4.5 UAT run 2026-11-04-02

The eight Story 4.5 cases on the Tart VM `factory-lab`. Every case ran in order and every case failed.
Each failure is a defect in the case or in the shared harness, not in the product: a probe that adds the
one missing session field shows the product meets the acceptance criterion in five of the five hook cases,
and the PR case opens the PR the case describes.

A real Claude Code turn was never started. No real GitHub, keychain, product repo or User tmux server was
touched.

## Environment

| Item | Value |
| --- | --- |
| Guest | VM `factory-lab` with the GUI window, `admin@192.168.64.50`, host name `Manageds-Virtual-Machine.local`, macOS 15.7.7, arm64 |
| Guest checkout | `/Users/admin/celestia-factory`, no `.git` |
| Host SHA | `9099383124b702304bd3117219346e5c8ec25a1f` (`docs(uat): use the guest desktop when a case needs it`), on `feat/4-5-read-build-result-and-open-story-pr`, 26 modified paths in the working tree |
| Sync point | the host working tree. `shasum -a 256` of `runtime/celestia/shared/domain/rules/build_result.py`, `runtime/celestia/apps/runner_app.py`, `tests/uat/harness/story-3-7/write-session.py` and the eight case files matched host and guest |
| Guest toolchain | `node v26.10.0`, `uv 0.12.22`, `tmux 3.7c`, `python3 3.14.8` |
| Run folder | guest `/tmp/cfuat-run/2026-11-04-02` → host `tests/uat/run/2026-11-04-02/evidence` (102 files) |
| Harness | `tests/uat/harness/story-3-7/`, `start-harness.sh fresh` in each Given, `stop-harness.sh` in each Cleanup |
| VM at the end | running, as told. `/tmp/cfuat-37` is gone, no `runner_app.py --home /tmp/cfuat-37` process runs, `tmux -L celestia` answers `no server running` |

Deviations, all stated in the case results below:

1. Every case that opens a pane calls `tmux -L celestia new-window -t factory` and never creates the
   `factory` session, which `start-harness.sh fresh` has just killed. The plan's own Setup line
   (`tests/uat/test-plan.md:128`) was inserted after `. "$HARNESS/env.sh"` in the Given of cases 01, 02,
   03, 04, 05, 06, 07 and 08:
   `tmux -L celestia has-session -t factory 2>/dev/null || tmux -L celestia new-session -d -s factory -n runner-log`
   Every other case line ran unchanged. Run `2026-11-03-13` recorded the same gap for TC-4.4-06.
2. After each verbatim run, a probe was run to separate a case defect from a product defect. A probe adds
   only `story_id: "4-5"` to the `lab-1-dev` registry entry (cases 01, 02, 03, 04, 07) or sends the same
   `pr open` request as valid JSON (case 08). Probe output is in the same `evidence/tc-* -checks.txt`
   file, under `### probe:`.

## Result

| Case | Result | The observation that decided it | Checks |
| --- | --- | --- | --- |
| TC-4.5-01 | FAIL — case harness | `Stop` wrote no record: the harness registers `lab-1-dev` with no `story_id`, so `read_build_result_usecase.py:100` returns at once. With `story_id` added the probe wrote one `in-review` result, one DM item, `session.ended story-end` = 1 and the design notice = 1 | 6/11 |
| TC-4.5-02 | FAIL — case harness | Same missing `story_id`: no record. Probe: one `blocked`, reason `status stayed in-progress: no flip to in-review`, one DM item | 6/10 |
| TC-4.5-03 | FAIL — case defect | Same missing `story_id`, and the case writes `sprint-status.yaml` then `git commit -am`, which never adds a new file: `git status` reads `?? .../sprint-status.yaml` and `HEAD` changes only the spec, so the probe result is `in-review` with `dirty: true`, not `blocked` | 6/10 |
| TC-4.5-04 | FAIL — case defect | Same two causes: `?? .../spec-4-5-second.md` is untracked, so the probe reads `in-review`, not `blocked` naming both files | 6/10 |
| TC-4.5-05 | FAIL — case defect | The seeded run log is gone before the 70 s pass ends: `cp` reads `No such file or directory`; `commit_state` rejected it at 17:38:00. The probe reads the archived copy: 3 rows, one `run.build-result`, two state moves, no window, no session | 2/5 |
| TC-4.5-06 | FAIL — case defect | Same: the seed is rejected in the same tick, before `delivery`'s reconcile runs, so no window and no session appear. `grep` on the absent `sessions.json` also errors | 4/8 |
| TC-4.5-07 | FAIL — case harness | Same missing `story_id`: no record and both evidence files stay in the worktree. Probe: both moved to `runs/4-5/`, `evidence` = `['runs/4-5/bmad-build-auto-result-1.md', 'runs/4-5/intent-gap.patch']`, `dirty: false` | 4/8 |
| TC-4.5-08 | FAIL — case defect | `tc-4508.json` puts raw newlines inside the `body` string, so `pr open` answers `CF101 The pr open input is not JSON`. Probe with valid JSON: `ok ['base', 'pr', 'url']`, base `staging`, one `pr create`, title `4-5: read the build result`, `Closes #40` present | 5/10 |

Counts: 0 PASS, 8 FAIL, 0 BLOCKED. 72 checks ran, 39 PASS, 33 FAIL. No product defect was found.

## Desktop observation

None, and no desktop step was added. Every assertion in this Story is settled by tmux window text, a
record under `.factory/`, the worktree, the `gh` stand-in log or the CLI answer. A screenshot of the Dev
pane would repeat the pane text and prove nothing new.

## Failures

### 1. Every hook case: the harness registers a session with no `story_id`

Command and observed line, from `evidence/tc-4501-checks.txt` (probe section):

```
$ python3 -c '... print([s for s in d["sessions"] if s["agent_id"]=="lab-1-dev"][0])' "$FACTORY_HOME/registry/sessions.json"
{'agent_id': 'lab-1-dev', 'role': 'dev', 'session_id': '3a347d25-...', 'display_name': 'Ganyu', 'pid': 2698, ...}
```

`tests/uat/harness/story-3-7/write-session.py` writes every field of the entry except `story_id`.
`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:100` is then:

```python
if session.role is not Role.DEV or session.story_id is None:
    return BuildResultResponse()
```

The `Stop` hook exits `0` and answers nothing, and writes no record. The case checks then fail:

```
### one run.build-result, in-review
IndexError: list index out of range
### one DM inbox build-result item
FileNotFoundError: .../agents/delivery-manager/inbox.jsonl
### session ended story-end
FileNotFoundError: .../labs/lab-1/agents/lab-1-dev/sessions.jsonl
```

A real Dev Agent session gets `story_id` from its `SessionStart` report (the field's comment in
`shared/domain/entities/session.py`), so the product is right and the harness stand-in is incomplete. With
the field added the record appears with every value the case names, except the two checks of failures 2 and
3, which cannot hold as written; case 03 then also fails on failure 4.

### 2. Cases 01–04: `baseline_revision == HEAD` cannot hold

Command and observed line, from `evidence/tc-4502-checks.txt` (probe section):

```
$ python3 -c '... print(r["spec_path"], len(r["head"]), r["baseline_revision"] == sys.argv[2])' ... "$(git -C ... rev-parse HEAD)"
.ai-aftifacts/implementation-artifacts/spec-4-5-build.md 40 False
```

The case expects `... 40 True`. `baseline_revision` is the claim's `sha`
(`shared/domain/rules/build_result.py:37-48`), and the build commits after the claim, so it never equals
`HEAD`; `test_read_build_result_usecase.py:152` asserts `(head, baseline_revision) == (HEAD, BASELINE)`.
The record's own `baseline_revision == rows[0]["sha"]` is `True`. The check should compare with the claim's
`sha`, not with `HEAD`.

### 3. Cases 01–04: `rows[-1]["to"]` raises `KeyError`

Command and observed line, from `evidence/tc-4501-checks.txt` (probe section):

```
$ python3 -c '... print(rows[-1]["to"], len([x for x in rows if x["kind"]=="run.state-changed"]))' "$LOG"
KeyError: 'to'
```

The runner appends the `run.build-result` after the two `run.state-changed` rows, and a build result has no
`to` field. The check expects `building 2`, which needs the last state row, for example:

```
python3 -c 'import json,sys; rows=[json.loads(l) for l in open(sys.argv[1])]; s=[x for x in rows if x["kind"]=="run.state-changed"]; print(s[-1]["to"], len(s))'
```

### 4. Cases 03 and 04: `git commit -am` never adds the new file

Commands and observed lines, from `evidence/tc-4503-status-after.txt` and `evidence/tc-4503-head-stat.txt`:

```
$ git -C "$WORKTREE" status --porcelain
?? .ai-aftifacts/implementation-artifacts/sprint-status.yaml
$ git -C "$WORKTREE" show --stat --oneline HEAD
7837614 build
 .ai-aftifacts/implementation-artifacts/spec-4-5-build.md | 4 ++--
```

`git commit -am` stages tracked changes only. The Ticket Tree file and the second spec stay untracked, so
the branch does not change them and the probe record reads `in-review` with `dirty: true`. The Given needs
`git add --all` before the build commit.

### 5. Cases 05 and 06: `commit_state` deletes the seeded run log before the pass reads it

Command and observed line, from `evidence/tc-4505-checks.txt` and `evidence/runner.log`:

```
$ cp "$FACTORY_HOME/gate/state/.factory/runs/4-5/state.jsonl" "$RUN_DIR/evidence/tc-4505-run.jsonl"
cp: /tmp/cfuat-37/home/gate/state/.factory/runs/4-5/state.jsonl: No such file or directory
rejected a change the runner did not write: .factory/runs/4-5/state.jsonl (kept as .factory/archive/rejected/...)
```

`publishing_controller.loop` runs `commit_state` first, and publishing's entries are registered before
delivery's (`runtime/celestia/apps/runner_app.py:404` before `:586`), so a hand-seeded `.factory` file is
removed at the start of every tick. Neither `read_build_result` nor `reconcile_runs` can see it. The case
must seed through a runner writer, or read the archived copy.

Two more checks fail for their own reasons in these two cases:

```
$ grep -c '"agent_id": "lab-1-dev"' "$FACTORY_HOME/registry/sessions.json"
grep: /tmp/cfuat-37/home/registry/sessions.json: No such file or directory
```

The case expects `0`, and `grep` on an absent file prints nothing and exits `2`. Also, case 05 seeds rows
with `json.dumps` spaces (`"kind": "run.build-result"`), so `grep -c '"kind":"run.build-result"'` counts
`0` on the seeded row.

### 6. Case 08: the request file is not JSON

Command and observed line, from `evidence/tc-4508-checks.txt`:

```
$ cat "$RUN_DIR/evidence/tc-4508-pr.exit" "$RUN_DIR/evidence/tc-4508-pr.json"
pr_exit=0
{"status": "invalid", "code": "CF101", "message": "The pr open input is not JSON"}
```

`tests/uat/testcases/TC-4.5-08-the-story-pr-names-the-story-and-links-its-issue.md:76-86` writes the
`body` value with real line breaks inside the JSON string. A JSON string cannot hold a raw line break. The
probe with `\n` escapes answers `ok`, base `staging`, one `pr create`, title `4-5: read the build result`.

The link check also reads the wrong line:

```
$ python3 -c '... print(lines[-1])' "$RUN_DIR/evidence/tc-4508-gh-calls-valid.jsonl"
<!-- factory-agent=lab-1-dev; key=pr:4-5:46aa5f65f159 -->
```

`04-egress-api/github.md:21` says every body ends with that marker, so `Closes #40` is the second-to-last
non-blank line. The check should assert `"Closes #40" in body`, not `lines[-1]`.
