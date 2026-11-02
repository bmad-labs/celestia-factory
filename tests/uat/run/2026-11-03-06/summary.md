# UAT run 2026-11-03-06 — Story 3.7 retest after the holdout split and the healed-sync notice

**Cases**: TC-3.7-01, TC-3.7-02, TC-3.7-03. TC-3.7-04 not run: the brief marks it BLOCKED for an agent.

**Why this run**: retest after two fixes. The `WRITABLE` split gives `holdouts/**` to the Blueprint row
only (TC-3.7-03 part 1 failed on run `2026-11-03-05`), and the sync handler now writes one notice when a
refused `main` sync heals.

**Guest**: Tart VM `factory-lab`, macOS 15.7.7 (24G720), arm64, `admin@192.168.64.50`. Runtime `VERSION`
`0.1.0`, `uv 0.12.22`, `git 2.39.5`.

**Guest checkout**: `/Users/admin/celestia-factory`, synced from the host by `rsync` with `.git` excluded.
The two fixes are present in the guest: `grep -c BLUEPRINT_WRITABLE` on
`runtime/celestia/shared/domain/rules/protected_path.py` prints `2`, and
`grep -c "after a refused sync"` on `runtime/celestia/modules/delivery/commands/handlers/sync_staging_handler.py`
prints `1`.

**Source**: host branch `feat/3-7-blueprint-change-prs`, SHA
`51f80402bee2bc63cab08d4b3e32817f54e09734`, plus the uncommitted Story 3.7 work (23 modified and 10
untracked paths), all copied into the guest.

**Verifier**: this run only. No product file, test case, Story spec, design document or planning artefact
was edited. The evidence folder holds only the output files the cases name; no deployed runtime tree was
copied.

| Case | Status | The one observation that decided it | Evidence |
| --- | --- | --- | --- |
| TC-3.7-01 | **PASS** | the PO's `intent/**`, `prds/**`, `holdouts/**` writes exit 0 with a `0`-byte answer; its `architecture/**` and `design/**` writes answer `CF202`; the Architect's two design writes pass and its three scope writes answer `CF202`; all eight Ticket Tree writes and all four plain/source writes answer `CF202`; the alert spool counts `5 → 13 → 17` and stays `17` on the Plan and Dev writes, which exit 0 with `0`-byte answers; the PO's extra `epics.md` and spec writes on `plan/epic-3` also pass | `evidence/tc-3701-run.txt`, `tc-3701-checks.txt`, `tc-3701-branches.txt`, `tc-3701-po-*.json`, `tc-3701-ar-*.json`, `tc-3701-spool.jsonl` |
| TC-3.7-02 | **PASS** | one `notice` for the one new `main` head, `request_id` naming the old and the new head, one bell, `staging` holding the merged note, cursor follows `M1 → M2`, no `sync:main-staging` line in the runner log; a second loop adds no notice, no bell, no push; a conflict opens `CF609` naming `README.md`, pushes nothing, writes no notice, and one further loop keeps the runner log at one attempt | `evidence/tc-3702-run.txt`, `tc-3702-checks.txt`, `tc-3702-harness.txt`, `tc-3702-watch-1.json`, `tc-3702-watch-2.json`, `tc-3702-watch-4.json`, `tc-3702-po-inbox.jsonl`, `tc-3702-po-bell.txt`, `tc-3702-staging-note.txt`, `tc-3702-health.json`, `tc-3702-retries.txt`, `tc-3702-retries-after.txt` |
| TC-3.7-03 part 1 | **PASS** | the `holdouts/HS-7.md` write on `blueprint/scope` is allowed (exit 0, `0` bytes, no alert); the Dev Agent's write on `story/1-1-x` answers `CF202`; the PO Agent's write on `story/1-1-x` now also answers `CF202` — the run `2026-11-03-05` gap is closed | `evidence/tc-3703-run.txt`, `tc-3703-checks.txt`, `tc-3703-write.exit`, `tc-3703-write.json`, `tc-3703-dev.json`, `tc-3703-po.json`, `tc-3703-story.exit`, `tc-3703-branch.txt`, `tc-3703-story-branch.txt` |
| TC-3.7-03 part 2 | **BLOCKED** | as the case declares: `CF203` belongs to Story 4.6. The precondition `grep -rn 'CF203' … \| grep -vc 'error_codes.py'` prints `0`, and a `Read` of the draft is answered allow today. Not a pass. | `evidence/tc-3703-read.txt`, `tc-3703-checks.txt` |
| TC-3.7-04 | **NOT RUN** | BLOCKED for an agent: it needs a real Claude Code turn. The brief says do not run it. | — |

No case failed as written.

## 1. Commands, verbatim

Host, before the cases:

```
~/bin/tart-box status
tart-box: factory-lab is off
tart-box: mcp off
...
local  factory-lab   50 GB 32 GB   ...   stopped
```

```
~/bin/tart-box start
tart-box: factory-lab is up at 192.168.64.50
  ssh:  ssh admin@192.168.64.50
tart-box: mcp on http://192.168.64.50:8011/mcp
```

```
rsync -a --delete \
  --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
RSYNC_OK
```

The sync printed two warnings: the guest still held `tests/uat/run/2026-11-03-05/work-main` and `work-staging`
from the previous run, so rsync could not delete them. This run removed both before the cases started. They
were leftovers, not evidence; the host copy of run `2026-11-03-05` has no such folder.

Guest:

```
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-06
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
bash "$RUN_DIR/tc-3701.sh" 2>&1 | tee "$RUN_DIR/evidence/tc-3701-run.txt"
bash "$RUN_DIR/tc-3703.sh" 2>&1 | tee "$RUN_DIR/evidence/tc-3703-run.txt"
bash "$RUN_DIR/tc-3702.sh" 2>&1 | tee "$RUN_DIR/evidence/tc-3702-run.txt"
```

`tc-3701.sh`, `tc-3702.sh` and `tc-3703.sh` hold each case's own Bash blocks. A check script compared every
non-empty line of every fenced `bash` block in the three case files against these scripts: 8, 6 and 6 blocks,
0 missing lines. The `### ` lines in `tc-3701-checks.txt`, `tc-3702-checks.txt` and `tc-3703-checks.txt` name
each `verify:` command that ran.

Host, after the cases:

```
~/bin/tart-box stop
tart-box: mcp stopped
tart-box: factory-lab is off
```

```
~/bin/tart-box status
tart-box: factory-lab is off
tart-box: mcp off
...
local  factory-lab   50 GB 32 GB   2 seconds ago   stopped
```

## 2. The outputs that decided each case

TC-3.7-01, the Blueprint row and the wider branch rule:

```
### grep -c "rule":"protected-path" …/home/spool/hooks.jsonl
5
### grep -c "rule":"protected-path" …/home/spool/hooks.jsonl
13
### grep -c "rule":"protected-path" …/home/spool/hooks.jsonl
17
### grep -c "rule":"protected-path" …/home/spool/hooks.jsonl
17
```

```
### cat …/tc-3701-po-architecture.json …/tc-3701-po-design.json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
```

TC-3.7-03 part 1, the fixed control:

```
dev exit=0
po exit=0
### grep -c "permissionDecision": "deny" …/tc-3703-dev.json
1
### grep -c CF202 …/tc-3703-dev.json
1
### grep -c "permissionDecision": "deny" …/tc-3703-po.json
1
### grep -c CF202 …/tc-3703-po.json
1
```

```
### cat …/tc-3703-po.json
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
```

TC-3.7-02, part 1:

```
notices: [('81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1', 'runner:notice:main:a747736fc284ba878fdf351cf6f2886e9ae5b240:81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1')]
summary: main moved from a747736fc284ba878fdf351cf6f2886e9ae5b240 to 81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1. Re-check the planned Stories.
cursor: 81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1 bells: 1 log health lines: 0
staging holds: Refunds are allowed within 30 days.
part 1 PASS
```

Part 2:

```
notices: 1 bells: 1 staging: 81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1 -> 81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1
part 2 PASS
```

Part 3:

```
problem: CF609 main does not merge into staging: both changed README.md; merge main into staging by hand, push staging, and start again
cursor: 38d38615c153f7bec8976b089e7005754f087d79 notices: 1 bells: 1
staging: f948d8d52251dcfd43a3334db43d3afc324c6225 -> f948d8d52251dcfd43a3334db43d3afc324c6225 attempts: 1 -> 1
part 3 PASS
```

`registry/health.json`:

```json
{
  "problems": [
    {
      "key": "sync:main-staging",
      "message": "CF609 main does not merge into staging: both changed README.md; merge main into staging by hand, push staging, and start again",
      "since": "2026-11-02T19:15:40.483405+00:00"
    }
  ],
  "updated_at": "2026-11-02T19:15:40.483460+00:00"
}
```

The PO's inbox and bell:

```
{"id":"01a19dae-7ac5-7294-938a-2548ba19c97c","time":"2026-11-02T19:13:40.037Z","agent":"runner","kind":"inbox.item","request_id":"runner:notice:main:a747736fc284ba878fdf351cf6f2886e9ae5b240:81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1","to":"po","item":"notice","ref":"81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1","summary":"main moved from a747736fc284ba878fdf351cf6f2886e9ae5b240 to 81ab4cdb89cdcc24def65ee6a9fe11950ccab7d1. Re-check the planned Stories."}
```

```
[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message.
```

## 3. What this run does not prove

- **The healed-sync notice is built but no case reaches it.** `SyncStagingHandler._notify` writes a
  `main and staging now agree at … after a refused sync` notice when `previous == head` and the problem was
  open. TC-3.7-02 part 3 leaves the `sync:main-staging` problem open and the cursor at the refused head, and
  no later sync happens, so the healed branch never runs. The code is present in the guest
  (`grep -c "after a refused sync"` prints `1`); its behaviour is unverified by UAT.
- TC-3.7-04 is BLOCKED as briefed. TC-3.7-03 part 2 stays BLOCKED: `CF203` is Story 4.6.
- The guest clock reads `2026-11-02T19:xxZ` while the host date is 2026-11-03. The times inside the records
  are the guest's.

## 4. State left behind

Nothing to restore. No config value, profile or threshold was changed on the host or in the guest. The
harness removed `/tmp/cfuat-37` (`test -e /tmp/cfuat-37` prints `1` in the guest, and no
`runner_app.py --home /tmp/cfuat-37` process remains). Each case ran its own Cleanup, so `$RUN_DIR/repos`
and `$RUN_DIR/home` are gone from the guest; `work-main` and `work-staging` are removed. The VM is off.
