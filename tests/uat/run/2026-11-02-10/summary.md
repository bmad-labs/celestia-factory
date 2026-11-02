# UAT run 2026-11-02-10 — Story 3.6 the plan on the GitHub Progress Board

**Cases**: TC-3.6-01 (three parts) and TC-3.6-02 (two parts).
**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Factory checkout
`/Users/admin/celestia-factory`, synced from the host with the run's harness, base `d96bb8b` plus the
uncommitted Story 3.6 work. Scratch home `/tmp/cfuat-36/home`, repo `acme/uat36`.
**Verifier**: this run only. No product file, test case, Story spec, design document or planning artefact
was edited. The case files still say `**Status**: NOT RUN`; every observation lives in this folder.

| Case | Status | The one observation that decided it | Evidence |
| --- | --- | --- | --- |
| TC-3.6-01 part 1 | **PASS** | `board.json` holds `project_number: 3`, three `items[]`, and the stand-in log holds 3 `issue create`, 3 `project item-add 3 --owner octocat`, 2 `field-create` (Epic/TEXT, Order/NUMBER) and 6 `item-edit` with no `--single-select-option-id` | `evidence/tc-3601-run.txt`, `tc-3601-part1-checks.txt`, `tc-3601-board.json`, `gh-calls.jsonl` |
| TC-3.6-01 parts 2–3 | **BLOCKED** (case defect) | both merges answer `CF402`: the case never moves the PO worktree onto the new `staging`, so the runner's own `approved_by` line makes the next Plan PR stale | `evidence/tc-3601-parts2-3-refusal.txt`, `tc-3601-counts-2.txt`, `tc-3601-merge-again.json` |
| TC-3.6-02 | **BLOCKED** (guest keychain) | `security add-generic-password` answers `User interaction is not allowed.`, exit 36 — the scratch board-PAT item does not exist, so the PAT half cannot run | `evidence/tc-3602-keychain-add.txt`, `tc-3602-run.txt` |

**Harness gate.** Control: the agent drives the product only through its own CLI over the runner socket,
its timer loop, and real `git` over a local bare origin — which is how these two cases are written; no GUI
action is asserted. Observation: every `Then` is read from stored bytes the product wrote (`.factory/board.json`,
`registry/health.json`, `requests.jsonl`) or from the stand-in `gh` call log — never from the product's own
report. Both hold for the parts that ran.

## 1. Host gates

Not re-run: this run is a UAT, not a build gate. The four commands are the builder's and the leader's.

## 2. Harness

`tests/uat/run/2026-11-02-10/` holds the harness, copied from `tests/uat/run/2026-11-02-09/` as the case
says, with the paths changed to `/tmp/cfuat-36` and the repo to `acme/uat36`:

- `setup.py` — bare `origin.git` with `staging` (README plus `epics.md`), a `main` branch holding the
  installed `.factory-runtime/`, a `gate` clone with its `state/` worktree on `factory/state` and the
  runner's detached `gate/merge/` worktree, a `work` clone with `po` on `plan/epic-3`, the runtime copy with
  `AppTokenOnFirstUse` answering `uat-token-N`, `$FACTORY_HOME/config/factory.toml` with
  `user_github_login = "octocat"` and `board_project_number = 3`, and `RUNTIME/config` as one symlink per
  entry to it.
- `fake-gh.py` — the stateful stand-in `gh` of the 3.5 run plus the five `project` calls: `view`,
  `field-list`, `field-create`, `item-add`, `item-edit` answer from `$UAT_BOARD_STATE` and update it, so a
  second call sees the field, the issue and the item the first one made. `pr merge` moves the local bare
  origin's `staging` to the merged head. Every call appends `argv`, stdin, `GH_TOKEN`, and the time to
  `$UAT_GH_LOG`. A board with `"app_can_write": false` refuses every `project` call while `GH_TOKEN` is not
  `uat-board-pat`, with `HTTP 403: Resource not accessible by integration`.
- `run-case.py` runs a case file's own ```` ```bash ```` blocks in order, each in one shell that sources
  `env.sh`, and prints each block's exit code.
- `start-harness.sh fresh` kills the previous scratch runner, truncates the call log, rebuilds the home and
  starts `runner_app.py --home /tmp/cfuat-36/home --repo acme/uat36`.

Commands, verbatim:

```
sh tests/uat/run/2026-11-02-10/start-harness.sh fresh
uv run --no-project python tests/uat/run/2026-11-02-10/run-case.py tests/uat/testcases/TC-3.6-01-the-plan-reaches-the-board.md
UAT36_APP_REFUSED=1 sh tests/uat/run/2026-11-02-10/start-harness.sh fresh
uv run --no-project python tests/uat/run/2026-11-02-10/run-case.py tests/uat/testcases/TC-3.6-02-board-falls-back-to-the-pat.md
```

### Deviations from the case text

1. **The runner needs `pyyaml`, and its app header does not say so.** Story 3.6 makes `runner_app.py:146`
   import `celestia.shared.api.impl.pyyaml_parser`, which runs `import yaml`, but the PEP 723 header at
   `runtime/celestia/apps/runner_app.py:1-4` still names only `jsonschema==4.26.0`. The first start died
   (`ModuleNotFoundError: No module named 'yaml'`, `evidence/harness-first-start-failure.log`). The harness
   starts the runner with `--with pyyaml==6.0.2` instead of patching the product. See finding F1.
2. **`origin/main` holds an installed `.factory-runtime/`.** Without it the deploy loop opens health problem
   `runtime` on its first tick, and `celestia status` can never say `1 health problem`. The tree is built
   from the runtime copy plus the scratch `config/`, as a product repo has it.
3. **The `po` worktree starts with an empty `.ai-aftifacts/implementation-artifacts/`.** The case writes
   `factory-plan.yaml` into it but never creates it; a product repo has it.
4. **`write-session.py` registers the deployed runtime SHA.** A session on another SHA is restarted by the
   runner (Story 1.17), and the restart sends SIGTERM to the registered pid, which is the case's own shell.
   Two of my harness iterations lost blocks that way (`evidence/harness-iterations/attempt-2`, `attempt-3`);
   the final runs show no `exited -15` or `-9`.
5. **`start-harness.sh fresh` truncates `$UAT_GH_LOG`.** A stale log makes the case's own
   `request.done <= first project call` assertion compare against an earlier run.
6. **The stand-in answers `gh api repos/acme/uat36/commits/main`.** The `observing.watch-github` timer reads
   the head of `main` every loop; without an answer it opens `timer:observing.watch-github`.

`evidence/harness-iterations/` holds the two superseded attempts (one before the plan folder existed, one
with a stale call log). They are kept for the record and are not the result.

## 3. TC-3.6-01 part 1 — PASS

`evidence/tc-3601-run.txt` (blocks 1–2, both exit 0), `tc-3601-part1-checks.txt`:

```
merge: accepted | PR 51 squash-merged to staging with epic-3 approved by 01a19d06-f392-…
request.done: 2026-11-02T16:10:40.996Z | first project call: 1793635887.376574 ['project','view','3','--owner','octocat','--format','json']
titles: ["3-5: Read-back, Plan PR and the User's approval", '3-6: The plan on the GitHub Progress Board', 'password-reset.1: Reset password by email link']
labels: ['factory:story', 'factory:story', 'factory:story']
item-adds: [['item-add','3','--owner','octocat','--url'], … ×3]
field-creates: [('Epic','TEXT'), ('Order','NUMBER')]
text edits: [('ITEM_1','epic-3 · Hand over a Blueprint, get an approved plan on GitHub'), ('ITEM_2', same), ('ITEM_3','spec-password-reset · Password reset by email')]
number edits: [('ITEM_1','1'), ('ITEM_2','2'), ('ITEM_3','3')]
single-select edits: []
board keys: ['epic_field_id','items','order_field_id','owner','project_id','project_number','status_field_id','status_options','synced_at']
```

| Then line | Holds | The bytes |
| --- | --- | --- |
| merge answers `accepted`; `request.done` time at or before the first `project` call | yes | `tc-3601-merge.json`; the block's own assertion prints `the board sync ran after request.done` |
| three `issue create`, one per Story, `--label factory:story`, title `<id>: <title>` | yes | 3 lines in `tc-3601-issues.jsonl`, titles and labels above; bodies carry `Order: 1/2/3` |
| one `project item-add 3` per issue URL, `--owner octocat` | yes | 3 lines in `tc-3601-items.jsonl`, URLs `/issues/60`, `61`, `62` |
| two `field-create`, `--name Epic --data-type TEXT` and `--name Order --data-type NUMBER` | yes | 2 lines in `tc-3601-created.jsonl` |
| every item gets one `item-edit --text` with the Epic label text | yes | 3 `--text` edits, `ITEM_1`/`ITEM_2` epic text, `ITEM_3` spec text |
| every item gets one `item-edit --number`, orders `1`, `2`, `3` | yes | 3 `--number` edits |
| no `item-edit` carries `--single-select-option-id` | yes | 0 matches in `tc-3601-fields.jsonl` |
| `board.json` holds the nine keys, three `items[]`, `synced_at` | yes | `tc-3601-board.json`, printed above |
| `git status --porcelain` in the runner's staging tree prints nothing | yes | `tc-3601-tree.txt` is 0 bytes |

The board is synced by the `loop` timer, not by the merge: the first `project` call is at 16:11:27 and the
`request.done` at 16:10:40, 46 s earlier.

## 4. TC-3.6-01 parts 2 and 3 — BLOCKED by a case defect

Both merges answer `accepted` with `code: CF402` (`tc-3601-merge-again.json`, `tc-3601-merge-3.json`) and
the counts do not move (`tc-3601-counts-2.txt`: `issues 3 -> 3`, `items 3 -> 3`, `edits 6 -> 6`;
`tc-3601-counts-3.txt` likewise). `tc-3601-parts2-3-refusal.txt` holds the two `request.refused` records:

```
"code":"CF402","message":"`staging` moved since this Plan PR's branch point badced7, with more than `done` status lines;
rebase the branch, record the answer again at the new head SHA, and ask again"
```

and the cause, read from the bare origin:

```
staging       d6c94a0  plan: epic-3 approved by 01a19d06-f392-…
plan/epic-3b  fa8f4f0  plan/epic-3b: one plan reason
merge-base staging plan/epic-3b = badced7   (the pre-approval head)
diff badced7..staging:  +    approved_by: 01a19d06-f392-…
po worktree HEAD = badced7/fa8f4f0/e160605   (the case's own branches, never moved onto staging)
```

The first Part's merge writes `approved_by` onto the plan and lands it on `staging`. Part 2 then runs
`git checkout -q -b plan/epic-3b` in `$FACTORY_HOME/work/po`, whose HEAD is the *pre-approval* commit, so the
PR's branch point is one commit behind `staging`. `CF402` is the design's answer to exactly that
(`designs/01-project-structure/error-codes.md`, AD-23 Plan row), so the product is right and the case is
missing a step: a `git fetch origin && git reset --hard origin/staging` (or a rebase) in `work/po` before
each new Plan PR. The same gap hits Part 3 and TC-3.6-02 Part 2.

Not judged: the three part-2 `Then` lines and the three part-3 `Then` lines. Their subject — that a repeat
sync adds no issue and no item, and that a new Story adds exactly one — was not exercised.

## 5. TC-3.6-02 — BLOCKED on the guest keychain

The case's own precondition needs one scratch item:

```
$ security add-generic-password -s celestia.acme-uat36.board-pat -a octocat -w uat-board-pat -U
security: SecKeychainItemCreateFromContent (<default>): User interaction is not allowed.
add_exit=36
```

`evidence/tc-3602-keychain-add.txt`. The SSH session has no GUI session to authorise the write;
`launchctl asuser 501 security …` answers `Could not switch to audit session 0x186a3: 1: Operation not
permitted`. No item is created, so the PAT half of the case cannot run and no PASS is claimed.

**What the case did observe without the item** (the board was built with `app_can_write: false`, so the App
is refused on every `project` call, and there is no PAT to fall back to). `evidence/tc-3602-run.txt`:

```
project-calls: 3 board-pat-outside-board: 0
uat-token-1 project view 3 --owner octocat --format json      (×3, one per loop tick, never retried)
board:sync problems: 1
message: gh project: HTTP 403: Resource not accessible by integration
items: 0 -> 0
```

That is the negative half of AC4 working as the design says: a refused board write is recorded as health
problem `board:sync` with GitHub's own message, no board item is added, and the merge still answers
`accepted`. It does **not** make the case pass — Part 1 of the case needs the PAT retry pair.

Two more case defects showed in that run:

- `celestia status --json` carries `health_problems` as **messages**, not keys, so the Then line "carries
  `board:sync`" cannot hold. `designs/03-ingress-api/rpc/control.status.md:35` says "one message each", so
  the case should assert the message text.
- `celestia status` printed `2 health problems`, not `1`: the harness also had `claude-agents`
  (`po ended within 10 s of its start twice`), because the case registers the `po` shell and it exits at once.
  The count assertion is only true on a harness whose sessions stay up.

Part 2 also met the Part 2/3 defect of §4: PR 62's merge answers `CF402`, so `requests.jsonl` holds two
`request.refused` records and the case's "no `request.refused` is written" Then fails for that reason, not
because of the board.

## 6. Findings

| # | Kind | Finding |
| --- | --- | --- |
| F1 | **product** | `runtime/celestia/apps/runner_app.py:1-4` declares `dependencies = ["jsonschema==4.26.0"]`, but line 146 imports `pyyaml_parser`, which imports `yaml`. `uv run --no-project runtime/celestia/apps/runner_app.py` dies at import on any machine whose uv cache lacks pyyaml, so the Factory cannot start. `evidence/harness-first-start-failure.log`. Needs a `pyyaml` entry in the header (and the same check for the 3.6 modules that parse YAML). |
| F2 | case | TC-3.6-01 parts 2–3, and TC-3.6-02 part 2, open the next Plan PR from a `work/po` that is still on the pre-approval commit. Nothing in the case moves it onto the new `staging`, so the merge is refused `CF402`. |
| F3 | case | TC-3.6-02 says `celestia status --json` carries `board:sync`; the design and the code carry one message per problem, not the key. |
| F4 | case | TC-3.6-02 says `celestia status` counts `1 health problem`; the case's own registered sessions make the harness open `claude-agents` as well. |

## 7. Falsification — the loop can fail

Weakest assertion chosen: "one `project item-add 3` runs per issue URL" and "`board.json` holds
`project_number: 3`" — the weakest because every other Then line still passes if the sync writes to the
wrong project.

Mutation, in the guest checkout only (`evidence/falsification/falsification-mutation.diff`):

```
runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py:106
-        owner, number = settings.user_github_login, settings.board_project_number
+        owner, number = settings.user_github_login, settings.board_project_number + 1
```

Re-run, same harness, same case (`evidence/falsification/falsification-tc-3601-run.txt`,
`falsification/falsification-observation.txt`):

```
["project","view","4", …]           (was 3)
["project","item-add","4", …] ×3    (was 3)
"project_number": 4                 (was 3)
```

The case fails on exactly those two Then lines, and nothing else in Part 1 changes: the issues, the field
names, the Epic texts and the orders `1`/`2`/`3` are still right, and the case's own
`request.done <= first project call` assertion still passes. The observation is the mutation's own effect,
not a timeout or a crash. A further consequence is visible and correct: because `board.json` names project
4 while `factory.toml` names 3, `cache_synced_at` reads the cache as no cache and the sync repeats on the
next loop (`edits 6 -> 12` in `evidence/falsification/tc-3601-counts-2.txt` of that run).

## 8. What was restored

- `runtime/celestia/modules/publishing/commands/handlers/sync_board_handler.py` — put back from the host
  after the falsification run. Guest sha256 `e57c4567bf01fae206c0fe3db48a9bbcfbcf31b8cbd401813f15a7fc62cb3042`,
  the host's sha256, and `diff -q` against the saved original prints nothing.
- A full `rsync -an -i` host→guest dry run, with the run folder excluded, lists no difference: every product
  file in the guest equals the host's.
- The guest keychain: no `celestia.acme-uat36.board-pat` item exists (`find-generic-password` exit 44), so
  there was nothing to delete. No other keychain item, no User secret and no PEM was read or copied.
- The scratch runner for `/tmp/cfuat-36` is stopped. The VM is left running for the leader, and the
  product's own runner (`.celestia/bmad-labs-celestia-factory-test`) was never touched.
- `/tmp/cfuat-36` stays on the guest disk with the last (clean, TC-3.6-01 Part 1) home, for inspection.

## 9. Result

**Verified.** TC-3.6-01 Part 1: one issue per Story with `factory:story`, one board item each with
`--owner octocat`, the `Epic` and `Order` fields created and set, orders `1`/`2`/`3`, no status write,
`board.json` with every named key, and a clean staging tree — all read from the stand-in's call log and the
stored snapshot, after a merge that answered before the sync ran.

**Not verified.** Parts 2 and 3 of TC-3.6-01 (no duplicate issue/item; a new Story adds one) — blocked by
F2. The whole of TC-3.6-02's PAT path — blocked by the guest keychain. AC4's negative half (App refused,
no PAT, `board:sync` with GitHub's message) was observed as a side effect and holds.

**Needs the User.** (1) Fix F1 before any machine starts the Factory from a clean uv environment.
(2) Decide the `CF402`-after-every-merge step for the three cases (F2), (3) the `status --json` key (F3),
(4) the health-problem count (F4), and (5) whether the guest keychain item can be authorised once so TC-3.6-02
can run — `security add-generic-password -s celestia.acme-uat36.board-pat -a octocat -w uat-board-pat -U`
from a GUI session in the guest, then `tart-box mcp-start` and this run folder reused.

UAT 3.6: 0 pass, 0 fail, 2 blocked (TC-3.6-01 Part 1 PASS, Parts 2–3 blocked on a case defect).
