# UAT run 2026-11-02-11 — Story 3.6 the plan on the GitHub Progress Board

**Cases**: TC-3.6-01 (three parts) and TC-3.6-02 (two parts), rerun after the two case fixes and the
`pyyaml` dependency fix.
**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Guest checkout
`/Users/admin/celestia-factory`, synced from the host with this run's harness, base `d96bb8b` plus the
uncommitted Story 3.6 work. Scratch home `/tmp/cfuat-36/home`, repo `acme/uat36`.
**Verifier**: this run only. No product file, test case, Story spec, design document or planning artefact
was edited. The case files still carry their own `**Status**`; every observation lives in this folder.

| Case part | Status | The one observation that decided it | Evidence |
| --- | --- | --- | --- |
| TC-3.6-01 Part 1 | **PASS** | 3 `issue create`, 3 `project item-add 3 --owner octocat`, 2 `field-create` (Epic/TEXT, Order/NUMBER), 6 `item-edit`, and `board.json` with `project_number: 3` and three `items[]` | `evidence/tc-3601-run.txt`, `tc-3601-checks.txt`, `tc-3601-board.json`, `tc-3601-issues.jsonl`, `tc-3601-items.jsonl`, `tc-3601-fields.jsonl`, `tc-3601-created.jsonl`, `tc-3601-tree.txt` |
| TC-3.6-01 Part 2 | **PASS** | `issues 3 -> 3`, `items 3 -> 3`, `edits 6 -> 12`, and `board.json` still holds the same three `issue`/`item_id` pairs | `evidence/tc-3601-counts-2.txt`, `tc-3601-board-after-2.json`, `tc-3601-merge-again.json` |
| TC-3.6-01 Part 3 | **PASS** | `issues 3 -> 4`, `items 3 -> 4`, the last `issue create` is `3-7: The retry that keeps its place`, and `board.json` holds four items with the same `project_id`, `epic_field_id`, `order_field_id` | `evidence/tc-3601-counts-3.txt`, `tc-3601-board-after-3.json`, `tc-3601-last-issue.jsonl` |
| TC-3.6-02 Part 1 | **PASS** | all 10 board calls appear twice, `uat-token-1` then `uat-board-pat`; `board-pat-outside-board: 0`; `board.json` holds two items; `health: []` | `evidence/tc-3602-run.txt`, `tc-3602-board.json`, `tc-3602-board-calls.jsonl`, `tc-3602-health.json`, `tc-3602-requests.jsonl` |
| TC-3.6-02 Part 2 | **PASS** | one `board:sync` problem whose message is `gh project: HTTP 403: Resource not accessible by integration`, carried in `status --json`; `items: 4 -> 4`; tree porcelain empty | `evidence/tc-3602-health.json`, `tc-3602-status.json`, `tc-3602-item-count.txt`, `tc-3602-tree.txt`, `tc-3602-requests-2.jsonl` |

**Harness gate.** Control: the agent drives the product through its own CLI over the runner socket, its
`loop` timer, real `git` over a local bare origin, and (for the keychain step only) the guest's GUI iTerm
session through cua-driver. Observation: each `Then` is read from stored bytes the product wrote
(`.factory/board.json`, `registry/health.json`, `requests.jsonl`, `celestia status --json`) or from the
stand-in `gh` call log — never from a summary the product composes about itself.

## 1. Harness and deviations

`tests/uat/run/2026-11-02-11/` holds the harness, copied from `2026-11-02-10/` with these changes:

- `start-harness.sh` starts the runner **without** `--with pyyaml==6.0.2`; the PEP 723 header now declares
  it. `fresh` moved the previous stand-in log to `<name>.<timestamp>.prev` instead of truncating it, because
  two cases share this run folder. The final runs laid the home out with `setup.py` directly and started the
  runner from the GUI window (1.1), so `start-harness.sh` itself was not used for the two runs.
- `setup.py`, `fake-gh.py`, `write-session.py`, `run-case.py`, `env.sh` are unchanged from the last run.
  `setup.py` still gives `origin/main` an installed `.factory-runtime/` (else the deploy loop opens health
  problem `runtime`), gives `work/po` an empty `.ai-aftifacts/implementation-artifacts/` (the case writes
  the plan there), and `write-session.py` registers the deployed runtime SHA (a session on another SHA is
  restarted, and the restart signals its pid).

Commands in the guest, verbatim:

```
# the scratch home, laid out without a runner
uv run --no-project python setup.py
# the runner, typed into the guest's GUI iTerm window (see 1.1)
export PATH=/tmp/cfuat-36/bin:/opt/homebrew/bin:... UAT_GH_STATE=... UAT_GH_LOG=... UAT_BOARD_STATE=... UAT_ORIGIN=...
nohup uv run --no-project /tmp/cfuat-36/runtime/celestia/apps/runner_app.py --home /tmp/cfuat-36/home --repo acme/uat36 > evidence/runner.log 2>&1 &
# the cases, over SSH
uv run --no-project python tests/uat/run/2026-11-02-11/run-case.py tests/uat/testcases/TC-3.6-01-the-plan-reaches-the-board.md
UAT36_APP_REFUSED=1 uv run --no-project python setup.py     # the board TC-3.6-02 needs
uv run --no-project python tests/uat/run/2026-11-02-11/run-case.py tests/uat/testcases/TC-3.6-02-board-falls-back-to-the-pat.md
```

### 1.1 The runner must run in the GUI session (new deviation)

The keychain item now exists and the **GUI** session reads it. The **SSH** session cannot:
`security find-generic-password -s celestia.acme-uat36.board-pat -a octocat -w` exits `36` there
(`evidence/tc-3602-keychain-ssh-read.txt`). The runner reads the board PAT through that same `security`
call, so a runner started over SSH gets `None` and never reaches the PAT. Both runners were therefore
started from the guest's own iTerm window, which is how the User starts the Factory. The socket, the CLI
and the `gh` stand-in work the same as before.

This is not a product defect: macOS gates keychain reads by session, and the product reads the keychain the
way the design says. It does mean that **any** keychain read in this VM needs a GUI-session process —
including the Factory's App key.

## 2. Keychain setup through cua-vm (the step that was blocked twice)

In the guest iTerm window (pid 342, window 17), typed with `type_text` + `press_key`:

```
security add-generic-password -s celestia.acme-uat36.board-pat -a octocat -w uat-board-pat -U
security find-generic-password -s celestia.acme-uat36.board-pat -a octocat -w
uat-board-pat
```

Screenshot: `evidence/tc-3602-keychain-gui.png`. No authorisation dialog appeared; the command exited 0 and
the read printed the value. The value is a scratch stand-in, not a real token.

Deleted after the cases, in the same window:

```
security delete-generic-password -s celestia.acme-uat36.board-pat -a octocat
security find-generic-password -s celestia.acme-uat36.board-pat -a octocat -w
security: SecKeychainSearchCopyNext: The specified item could not be found in the keychain.
find_exit=44
```

Screenshot: `evidence/tc-3602-keychain-deleted.png`. The add/delete pair was run once more afterwards, to
capture the SSH-session refusal into `tc-3602-keychain-ssh-read.txt` as a file; the item is deleted again in
that same pass, and `find-generic-password` exits `44` at the end.

## 3. TC-3.6-01 — PASS, three parts

Merges: PR 51 `accepted`, PR 52 `accepted`, PR 53 `accepted` — no `CF402` this run; the case now fetches
and resets `work/po` onto `origin/staging` before each new Plan PR (`evidence/tc-3601-run.txt`, all seven
blocks exit 0).

### Part 1 (`tc-3601-checks.txt`)

```
merge: accepted | PR 51 squash-merged to staging with epic-3 approved by 01a19d2b-28cc-…
request.done: 2026-11-02T16:50:13.918Z | first project call epoch: 1793638216.15017   (16:50:16)
issue creates: 3 ["3-5: Read-back, Plan PR and the User's approval", '3-6: The plan on the GitHub Progress Board', 'password-reset.1: Reset password by email link']
labels: ['factory:story', 'factory:story', 'factory:story']
order in body: ['1', '2', '3']
field-creates: [('Epic','TEXT'), ('Order','NUMBER')]
text edits: [('ITEM_1','epic-3 · Hand over a Blueprint, get an approved plan on GitHub'), ('ITEM_2', same), ('ITEM_3','spec-password-reset · Password reset by email')]
number edits: [('ITEM_1','1'), ('ITEM_2','2'), ('ITEM_3','3')]
single-select edits: []
board: {'owner':'octocat','project_number':3,'project_id':'PVT_board3','status_field_id':'PVTF_status','status_options':{'Todo':'PVTSS_todo','Done':'PVTSS_done'},'epic_field_id':'FIELD_EPIC','order_field_id':'FIELD_ORDER','synced_at':'2026-11-02T16:50:29Z'}
board items: [('3-5',60,'ITEM_1'), ('3-6',61,'ITEM_2'), ('password-reset.1',62,'ITEM_3')]
staging tree porcelain bytes: 0
```

The sync ran after the merge answered: `request.done` at 16:50:13, first `project` call at 16:50:16, which
is the `loop` timer, not the merge.

### Part 2

```
counts: issues: 3 -> 3 | items: 3 -> 3 | edits: 6 -> 12
board items: the same ('3-5',60,'ITEM_1'), ('3-6',61,'ITEM_2'), ('password-reset.1',62,'ITEM_3')
```

Both fields were written again on all three Stories, and no issue, item or id changed.

### Part 3

```
counts: issues: 3 -> 4 | items: 3 -> 4
last issue create: 3-7: The retry that keeps its place
board items once the sync of PR 53 finished: [('3-5',60,'ITEM_1'), ('3-6',61,'ITEM_2'), ('password-reset.1',62,'ITEM_3'), ('3-7',63,'ITEM_4')] synced_at 2026-11-02T16:52:44Z
project_id PVT_board3 -> PVT_board3 same
epic_field_id FIELD_EPIC -> FIELD_EPIC same
order_field_id FIELD_ORDER -> FIELD_ORDER same
```

The one new Story got exactly one issue (`3-7`) and one board item (`ITEM_4`), and the ids the first part
wrote are unchanged.

## 4. TC-3.6-02 — PASS, both parts

The board is built with `"app_can_write": false`, so the stand-in refuses every `project` call for the App
token with `HTTP 403: Resource not accessible by integration` and answers it for `uat-board-pat`.

### Part 1 — the PAT does the writes

`evidence/tc-3602-run.txt`, block 2, and `tc-3602-board-calls.jsonl`:

```
project-calls: 20 board-pat-outside-board: 0
uat-token-1   project view 3 --owner octocat --format json
uat-board-pat project view 3 --owner octocat --format json
uat-token-1   project field-list 3 …
uat-board-pat project field-list 3 …
… (field-create Epic, field-create Order, item-add 60, item-edit ITEM_1 ×2, item-add 61, item-edit ITEM_2 ×2)
every project call: App token, then uat-board-pat
health: []
```

`tc-3602-board.json`: `project_number: 3`, two `items[]` (`3-5`/60, `3-6`/61), `synced_at 16:55:00Z`.
`tc-3602-requests.jsonl`: one `request.submitted`, one `request.done`, no `request.refused`. No non-board
command carries `uat-board-pat`.

### Part 2 — without the PAT, GitHub's message is recorded

PR 62 merged from the new `staging` (no `CF402`). `tc-3602-health.json`:

```
{"problems": [{"key": "board:sync",
               "message": "gh project: HTTP 403: Resource not accessible by integration",
               "since": "2026-11-02T16:56:00.896155+00:00"}], "updated_at": "2026-11-02T16:56:00.896204+00:00"}
```

`tc-3602-status.json` `data.health_problems` holds that same message.
`tc-3602-requests-2.jsonl`: two `request.submitted`, two `request.done` (PR 61 and PR 62), **no**
`request.refused`. `tc-3602-item-count.txt`: `items: 4 -> 4` — the four lines are the two physical items,
each logged once for the refused App attempt and once for the PAT; no new item was added.
`tc-3602-tree.txt`: 0 bytes.

One harness artefact in the status text: it opens `Stopping. Each Agent saves its work first.` The runner was
carrying out a **session restart** (`registry/stop.json`: `mode: restart`, `end_reason: runtime-update`, the
`delivery-manager` session), because that session was registered in the window before the deploy wrote
`registry/runtime.json`, so `write-session.py` recorded the fallback SHA. No `Then` line depends on the
status prefix; `health_problems`, and the health count (`1 health problem`), are correct.

## 5. The factory starts without the pyyaml workaround — confirmed

`evidence/pyyaml-start-proof.txt`:

```
# /// script
# requires-python = ">=3.14"
# dependencies = ["jsonschema==4.26.0", "pyyaml==6.0.2"]
# ///
--- the runner process line ---
20343 uv run --no-project /tmp/cfuat-36/runtime/celestia/apps/runner_app.py --home /tmp/cfuat-36/home --repo acme/uat36
--- the uv environment that header resolves to ---
/Users/admin/.cache/uv/environments-v2/runner-app-f6e43d4333349a4c
pyyaml-6.0.2.dist-info
yaml
--- the same header run without --with, no arguments (imports run, argparse refuses) ---
usage: runner_app [-h] --home HOME --repo REPO
runner_app: error: the following arguments are required: --home, --repo
```

The process line has no `--with`; the environment holds `yaml`; and a bare `uv run --no-project` of the app
reaches argparse, so the line-146 import of `pyyaml_parser` succeeded.

## 6. Restored

- The scratch keychain item `celestia.acme-uat36.board-pat` is deleted (§2, `tc-3602-keychain-deleted.png`);
  `find-generic-password` now exits `44`.
- The scratch runner for `/tmp/cfuat-36` is stopped. The VM is left running. The product's own runner
  (`.celestia/bmad-labs-celestia-factory-test`) was not touched.
- A host→guest `rsync -an -i` with the run folder excluded lists no difference: every product file in the
  guest equals the host's.
- `/tmp/cfuat-36` stays on the guest disk with the TC-3.6-02 home; `evidence/superseded/` keeps the two
  interrupted attempts from this session (before the GUI step was available).
- The guest iTerm window keeps the two commands and their output on screen, which is the screenshot evidence.

## 7. Result

**Verified.** All five parts, from product state: one issue and one board item per Story with the `Epic` and
`Order` fields and no status write; a repeat Plan PR adds no issue and no item and rewrites both fields; a
new Story adds exactly one issue and one item and keeps the field ids; a board the App may not write is
written with the keychain PAT, every board call retried once with it and nothing else; and with no PAT the
sync records `board:sync` with GitHub's own `403` message, still merges, and adds no item.

**Not verified.** Nothing in either case is unexercised this run. Outside the cases: the `celestia status`
prefix during a session restart, and keychain reads from an SSH-started runner, are harness conditions, not
case assertions.

**Needs the User.** (1) Nothing blocking a PASS. (2) A future UAT that needs a keychain item must start the
runner in the guest's GUI session or authorise the read; an SSH-started runner cannot read the keychain in
this VM (§1.1). (3) The two case files still carry their old `**Status**`/`## Observed` text; only the User
edits cases.

UAT 3.6 rerun: 5 pass, 0 fail, 0 blocked.
