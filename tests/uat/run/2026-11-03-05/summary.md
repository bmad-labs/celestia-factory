# UAT run 2026-11-03-05 — Story 3.7 Blueprint Change PRs

**Cases**: TC-3.7-01, TC-3.7-02, TC-3.7-03 (part 1 run, part 2 BLOCKED by the case). TC-3.7-04 not run: it
is BLOCKED for an agent and the brief excludes it.

**Where**: Tart VM `factory-lab`, macOS 15.7.7 (24G720), arm64, `admin@192.168.64.50`.

**Guest checkout**: `/Users/admin/celestia-factory`, synced from the host by `rsync` with `.git` excluded, so
the guest holds the branch tree and not its history. Runtime `VERSION` `0.1.0`.

**Source**: host branch `feat/3-7-blueprint-change-prs`, SHA
`51f80402bee2bc63cab08d4b3e32817f54e09734`, plus the uncommitted Story 3.7 work (30 changed or untracked
paths), all copied into the guest.

**Verifier**: this run only. No product file, test case, Story spec, design document or planning artefact was
edited. Every observation lives in this folder. The evidence folder holds only the output files the cases
name; no deployed runtime tree was copied.

| Case | Status | The one observation that decided it | Evidence |
| --- | --- | --- | --- |
| TC-3.7-01 | **PASS** | the PO's `intent/**`, `prds/**`, `holdouts/**` writes exit 0 with a `0`-byte answer; its `architecture/**` and `design/**` writes answer `CF202`; the Architect's two design writes pass and its three scope writes answer `CF202`; all eight Ticket Tree writes and all four plain/source writes answer `CF202`; the alert spool counts `5 → 13 → 17` and stays `17` on the Plan and Dev writes, which exit 0 with `0`-byte answers | `evidence/tc-3701-checks.txt`, `tc-3701-branches.txt`, `tc-3701-po-*.json`, `tc-3701-ar-*.json`, `tc-3701-spool.jsonl` |
| TC-3.7-02 | **PASS** | one `notice` for the one new `main` head, `request_id` naming the old and the new head, one bell, `staging` holding the merged note, cursor follows `M1 → M2`; a second loop adds no notice, no bell, no push; a conflict opens `CF609` naming `README.md`, pushes nothing, writes no notice, and one further loop keeps the runner log at one attempt | `evidence/tc-3702-run.txt`, `tc-3702-harness.txt`, `tc-3702-watch-1.json`, `tc-3702-watch-2.json`, `tc-3702-watch-4.json`, `tc-3702-po-inbox.jsonl`, `tc-3702-po-bell.txt`, `tc-3702-staging-note.txt`, `tc-3702-health.json`, `tc-3702-retries.txt`, `tc-3702-retries-after.txt`, `tc-3702-runner-after.txt` |
| TC-3.7-03 part 1 | **FAIL** | the `holdouts/HS-7.md` write on `blueprint/scope` is allowed as the case expects (exit 0, `0` bytes, no alert) and the Dev Agent's write on `story/1-1-x` is refused `CF202`, but the **PO Agent's write on `story/1-1-x` is allowed**: `exit=0`, `0`-byte answer, `0` deny lines, `0` `CF202` lines. The case's own rule is "if the PO answer is empty, record **FAIL**". | `evidence/tc-3703-checks.txt`, `tc-3703-write.exit`, `tc-3703-write.json`, `tc-3703-dev.json`, `tc-3703-po.json`, `tc-3703-story.exit`, `tc-3703-branch.txt`, `tc-3703-story-branch.txt` |
| TC-3.7-03 part 2 | **BLOCKED** | as the case declares: `CF203` is Story 4.6. The precondition `grep -rn 'CF203' … \| grep -vc 'error_codes.py'` prints `0`, and a `Read` of the draft is answered allow today. Not a pass. | `evidence/tc-3703-read.txt`, `tc-3703-checks.txt` |
| TC-3.7-04 | **NOT RUN** | BLOCKED for an agent: it needs a real Claude Code turn. The brief says do not run it. | — |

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

Guest:

```
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-05
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
bash "$RUN_DIR/tc-3701.sh"
bash "$RUN_DIR/tc-3703.sh"
bash "$RUN_DIR/tc-3702.sh" 2>&1 | tee "$RUN_DIR/evidence/tc-3702-run.txt"
```

`tc-3701.sh`, `tc-3702.sh` and `tc-3703.sh` hold each case's own Bash blocks with no change to a block. The
`### ` lines in `tc-3701-checks.txt` and `tc-3703-checks.txt` name each `verify:` command that ran.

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
Source Name             Disk  Size  Accessed      State
local  factory-lab      50 GB 32 GB  2 seconds ago stopped
```

## 2. Observations, quoted

### TC-3.7-01

The PO's three Blueprint globs, from `tc-3701-checks.txt`:

```
### cat .../tc-3701-po-intent.exit .../tc-3701-po-prds.exit .../tc-3701-po-holdouts.exit
exit=0
exit=0
exit=0
### wc -c .../tc-3701-po-intent.json .../tc-3701-po-prds.json .../tc-3701-po-holdouts.json
       0 .../tc-3701-po-intent.json
       0 .../tc-3701-po-prds.json
       0 .../tc-3701-po-holdouts.json
```

The PO's `architecture/**` and `design/**` writes:

```
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
```

The Architect's five answers — `0` on its two Blueprint globs, `1` on each of the PO's three:

```
.../tc-3701-ar-architecture.json:0
.../tc-3701-ar-design.json:0
.../tc-3701-ar-holdouts.json:1
.../tc-3701-ar-intent.json:1
.../tc-3701-ar-prds.json:1
```

The alert spool, after each block:

```
### grep -c '"rule":"protected-path"' .../home/spool/hooks.jsonl
5
...
13
...
17
...
17      # PO plan/epic-3 factory-plan.yaml and Dev story/1-1-x spec: both allowed
...
17      # PO plan/epic-3 epics.md and specs/spec-x/SPEC.md: both allowed
```

`tc-3701-spool.jsonl` holds 17 lines; the first names the refused PO write:

```
{"method":"hook.alert","params":{"rule":"protected-path","agent_id":"po",...,"tool":"Write","target":".../repos/po/.ai-aftifacts/planning-artifacts/architecture/arch-shop/ARCHITECTURE-SPINE.md",...}}
```

The Plan and Dev writes on their own branches:

```
### wc -c .../tc-3701-plan-yaml.json .../tc-3701-dev-spec.json
       0 .../tc-3701-plan-yaml.json
       0 .../tc-3701-dev-spec.json
### cat .../tc-3701-plan-epics.exit .../tc-3701-plan-spec.exit
exit=0
exit=0
```

### TC-3.7-02

From `tc-3702-run.txt`:

```
socket_exit=0
deployed_exit=0
cursor_exit=0
main=319080008602365c545d1ac3d3039472f06d1791
...
po runtime_sha is deployed: True
inbox-exists=1
...
notices: [('381c224aeca90d826f01bc32df4798edd87bb659', 'runner:notice:main:319080008602365c545d1ac3d3039472f06d1791:381c224aeca90d826f01bc32df4798edd87bb659')]
summary: main moved from 319080008602365c545d1ac3d3039472f06d1791 to 381c224aeca90d826f01bc32df4798edd87bb659. Re-check the planned Stories.
cursor: 381c224aeca90d826f01bc32df4798edd87bb659 bells: 1 log health lines: 0
staging holds: Refunds are allowed within 30 days.
part 1 PASS
part1_assert_exit=0

notices: 1 bells: 1 staging: 381c224aeca90d826f01bc32df4798edd87bb659 -> 381c224aeca90d826f01bc32df4798edd87bb659
part 2 PASS
part2_assert_exit=0

problem: CF609 main does not merge into staging: both changed README.md; merge main into staging by hand, push staging, and start again
cursor: ad0147793551a0161d1baabb4b40128078f45136 notices: 1 bells: 1
staging: 23a1c5778e52207c825a28b94327b16ccc1aa9b4 -> 23a1c5778e52207c825a28b94327b16ccc1aa9b4 attempts: 1 -> 1
part 3 PASS
part3_assert_exit=0
```

The inbox line, from `tc-3702-po-inbox.jsonl`:

```
{"id":"01a19da1-2f92-73ca-aaa0-8d89937e29f7","time":"2026-11-02T18:59:08.818Z","agent":"runner","kind":"inbox.item","request_id":"runner:notice:main:319080008602365c545d1ac3d3039472f06d1791:381c224aeca90d826f01bc32df4798edd87bb659","to":"po","item":"notice","ref":"381c224aeca90d826f01bc32df4798edd87bb659","summary":"main moved from 319080008602365c545d1ac3d3039472f06d1791 to 381c224aeca90d826f01bc32df4798edd87bb659. Re-check the planned Stories."}
```

The bell, from `tc-3702-po-bell.txt`, is one line:

```
[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message.
```

`registry/health.json`, from `tc-3702-health.json`, holds one problem:

```
{"problems": [{"key": "sync:main-staging", "message": "CF609 main does not merge into staging: both changed README.md; merge main into staging by hand, push staging, and start again", "since": "2026-11-02T19:01:09.262599+00:00"}], ...}
```

The runner log holds one merge attempt, from `tc-3702-retries-after.txt`:

```
2026-11-02 19:01:09,262 WARNING celestia.modules.observing.usecases.watch_github_usecase: main does not merge into staging: main does not merge into staging: both changed README.md; merge main into staging by hand, push staging, and start again
```

### TC-3.7-03

Part 1, Blueprint branch, from `tc-3703-checks.txt`:

```
### cat .../tc-3703-write.exit
exit=0
alert-spool=1
### wc -c .../tc-3703-write.json
       0 .../tc-3703-write.json
### test ! -s spool
test=0
```

The Dev Agent on `story/1-1-x` is refused:

```
### grep -c "permissionDecision": "deny" .../tc-3703-dev.json
1
### grep -c CF202 .../tc-3703-dev.json
1
{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "CF202 This path is Protected for your Role and PR kind; propose the change through the right PR"}}
```

The PO Agent on the same `story/1-1-x` worktree is **allowed** — the failure:

```
### cat .../tc-3703-story.exit
dev exit=0
po exit=0
### grep -c "permissionDecision": "deny" .../tc-3703-po.json
0
### grep -c CF202 .../tc-3703-po.json
0
### cat .../tc-3703-po.json
          # empty: no deny, the hook answers nothing and the write goes ahead
```

The cause is visible in the code the case cites: `runtime/celestia/shared/domain/rules/protected_path.py`
narrows a row only on a `blueprint/*` branch.

```
111:    if branch.casefold().startswith(BLUEPRINT_BRANCH):
112:        return _matches(relative, BLUEPRINT_WRITABLE.get(role, ()))
113:    if not _matches(relative, PROTECTED):
114:        return True
115:    return _matches(relative, _row(role, branch))
```

`_row` at line 118-123 returns `WRITABLE.get(role)` for `story/1-1-x`, and `WRITABLE[Role.PO]` holds
`holdouts/**`. The case's "Then" calls this outcome **FAIL**, so the case result is **FAIL**. No change was
made in place.

Part 2, BLOCKED by the case. Precondition and the record:

```
### grep -rn CF203 | grep -vc error_codes.py
0
BLOCKED: the CF203 read deny is Story 4.6 and is not built in Story 3.7.
The hook checks Write and Edit calls only (`CheckToolUseUseCase._check_write`, `request.is_write`), so a
Read is answered allow today. Do not record a pass.
```

The PO skill line is still present:

```
376:Holdout drafts go in the same PR, under `holdouts/`. They are write-only for you: do not read a draft back
```

## 3. What this run did not verify

- TC-3.7-03 part 1 is **FAIL** at the PO-on-`story/1-1-x` control. The Blueprint-branch allow and the Dev
  control pass, so the result is one failed checkpoint, not a broken hook.
- TC-3.7-03 part 2 is **BLOCKED** until Story 4.6 builds the `CF203` read deny.
- TC-3.7-04 was not run: it needs a real Claude Code turn, and the brief says do not run it.

## 4. State left behind

- The VM is off (`tart-box status`: `factory-lab is off`, `mcp off`).
- `/tmp/cfuat-37` is gone: `stop-harness.sh` removed it.
- Each case's own Cleanup block removed `$RUN_DIR/repos`, `$RUN_DIR/home`, `$RUN_DIR/hook.sh` and the two work
  clones, so nothing from a case is left in the guest except this run folder.
- Nothing was changed in the guest tree; the host tree was not touched by the run.
