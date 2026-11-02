# UAT run 2026-11-03-04 — Story 3.7 Blueprint Change PRs

**Cases**: TC-3.7-01, TC-3.7-02, TC-3.7-03 (part 1 run, part 2 BLOCKED by the case), TC-3.7-04 not run.
**Where**: Tart VM `factory-lab`, macOS 15.7.7 (24G720), arm64, `admin@192.168.64.50`.
**Guest checkout**: `/Users/admin/celestia-factory`, synced from the host by `rsync` with `.git` excluded, so the
guest holds the branch tree and not its history. Runtime `VERSION` `0.1.0`.
**Source**: host branch `feat/3-7-blueprint-change-prs`, SHA
`51f80402bee2bc63cab08d4b3e32817f54e09734` plus the uncommitted Story 3.7 work (17 modified, 6 untracked paths).
**Verifier**: this run only. No product file, test case, Story spec, design document or planning artefact was
edited. Every observation lives in this folder.

| Case | Status | The one observation that decided it | Evidence |
| --- | --- | --- | --- |
| TC-3.7-01 | **PASS** | the PO's three 3 globs exit 0 with a `0`-byte answer; its `architecture/**` and `design/**` writes answer `CF202`; the Architect's two design writes pass and its three scope writes answer `CF202`; all eight Ticket Tree writes answer `CF202`; the spool holds 13 alerts; the Plan and Dev writes on their own branches pass at 13 | `evidence/tc-3701-checks.txt`, `tc-3701-branches.txt`, `tc-3701-po-*.json`, `tc-3701-ar-*.json`, `tc-3701-spool.jsonl` |
| TC-3.7-02 | **PASS** (attempt 2) — attempt 1 **FAIL**, see §3 | one `notice` per new `main` head with `request_id` `runner:notice:main:<head>` and a summary naming both heads; one bell line per wake; `staging` holds `blueprint-note.md` then `holdout-note.md`; the cursor follows `M1 → M2 → M3`; no problem was opened | `evidence/tc-3702-run.txt`, `tc-3702-po-inbox-final.jsonl`, `tc-3702-watch-2.json`, `tc-3702-watch-3.json`, `tc-3702-po-bell-final.txt`, `tc-3702-staging-note.txt`, `tc-3702-staging-note-3.txt`, `tc-3702-gh-calls.jsonl`, `tc-3702-runner.log`, `attempt-1/` |
| TC-3.7-03 part 1 | **PASS** | the `holdouts/HS-7.md` write on `blueprint/scope` exits 0, answers `0` bytes, and writes no alert: `test ! -s spool` → `test=0`; the PO skill still carries the write-only line at `skills/factory-po/SKILL.md:376` | `evidence/tc-3703-checks.txt`, `tc-3703-write.exit`, `tc-3703-write.json`, `tc-3703-branch.txt`, `tc-3703-before.txt` |
| TC-3.7-03 part 2 | **BLOCKED** | as the case declares: `CF203` is Story 4.6. The probe answers a `Read` of the draft with `exit=0` and a `0`-byte answer, so the read is allowed today. Not a pass. | `evidence/tc-3703-read.txt`, `tc-3703-read.exit`, `tc-3703-read.json`, `tc-3703-write.err` |
| TC-3.7-04 | **BLOCKED** (not run) | needs a real Claude Code turn; the brief excludes it | — |

## 1. Commands, verbatim

Host, before and after the cases:

```
~/bin/tart-box status
~/bin/tart-box start
rsync -a --delete --exclude .git --exclude _input --exclude __pycache__ \
  --exclude .pytest_cache --exclude .ruff_cache --exclude .factory-runtime \
  -e "ssh -i $HOME/.ssh/factory_lab -o IdentitiesOnly=yes -o UserKnownHostsFile=$HOME/.tart-box/known_hosts" \
  /Users/tannt/Work/GIT/Personal/Sources/celestia-factory/ \
  admin@192.168.64.50:/Users/admin/celestia-factory/
~/bin/tart-box stop
~/bin/tart-box status
```

Guest:

```
export PROJECT_ROOT=/Users/admin/celestia-factory
export RUN_DIR=/Users/admin/celestia-factory/tests/uat/run/2026-11-03-04
export PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin
bash "$RUN_DIR/tc-3701.sh"                                  # TC-3.7-01 blocks + verify lines
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home" "$RUN_DIR/hook.sh"  # the case's own Cleanup block
bash "$RUN_DIR/tc-3703.sh"                                  # TC-3.7-03 blocks + verify lines
bash "$RUN_DIR/start-harness.sh" fresh                      # the 3.6 harness, /tmp/cfuat-37
bash "$RUN_DIR/tc-3702.sh" 2>&1 | tee evidence/tc-3702-run.txt
```

`tc-3701.sh`, `tc-3703.sh` and `tc-3702.sh` hold each case's own Bash blocks with no change to a block; the
`### ` lines in `tc-3701-checks.txt` and `tc-3703-checks.txt` name each `verify:` command that ran.

## 2. Observations, quoted

The PO's Ticket Tree answers and the spool count, from `tc-3701-checks.txt`:

```
### grep -c "permissionDecision": "deny" ... tc-3701-po-epics.json ... tc-3701-ar-spec.json
.../tc-3701-po-epics.json:1
.../tc-3701-po-plan-yaml.json:1
.../tc-3701-po-sprint.json:1
.../tc-3701-po-spec.json:1
.../tc-3701-ar-epics.json:1
.../tc-3701-ar-plan-yaml.json:1
.../tc-3701-ar-sprint.json:1
.../tc-3701-ar-spec.json:1
### grep -c "rule":"protected-path" .../home/spool/hooks.jsonl
13
```

The two notices and the third cursor, from `tc-3702-run.txt`:

```
notices: [('2d6c11c', 'main moved from b26846f55f877af077839a4349b7fb16f3be040e to 2d6c11cb845692505d8e31280e46c2c7497cf62c. Re-check the planned Stories.'), ('f64705d', 'main moved from 2d6c11cb845692505d8e31280e46c2c7497cf62c to f64705d0560a9138162e7a20d9efd4ffb0287abd. Re-check the planned Stories.')] cursor: f64705d
part 3 PASS
```

The ones, from the same transcript:

```
notices: [('2d6c11cb845692505d8e31280e46c2c7497cf62c', 'po', 'runner:notice:main:2d6c11cb845692505d8e31280e46c2c7497cf62c')]
cursor: 2d6c11cb845692505d8e31280e46c2c7497cf62c bells: 1
staging holds: Refunds are allowed within 30 days.
main-calls: 2 argv: ['api', 'repos/acme/uat37/commits/main']
part 1 PASS
```
```
notices: 1 bells: 1 staging: 2d6c11cb845692505d8e31280e46c2c7497cf62c -> 2d6c11cb845692505d8e31280e46c2c7497cf62c
part 2 PASS
```

The doorbell file, `tc-3702-po-bell-final.txt`, one line per wake:

```
[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message.
[factory-wake id=w-2] New work is waiting. Run `celestia inbox`. Do not reply to this message.
```

The runner wrote no problem. `registry/health.json` was never created, and `tc-3702-runner.log` holds no
health line; its only warnings are the last wake rung, which is shut because the scratch home has no tmux
session:

```
2026-11-02 18:23:57,971 INFO ...deploy_runtime_usecase: deployed runtime d6bb0e65... at /tmp/cfuat-37/home/runtime/d6bb0e65...
2026-11-02 18:25:09,151 WARNING ...wake_agent_handler: po: the keys were not sent: FactoryError("tmux display printed '', not '0' or '1'")
```

The read deny that is not built, from `tc-3703-checks.txt`:

```
### cat .../tc-3703-read.exit
exit=0
### wc -c .../tc-3703-read.json
       0 .../tc-3703-read.json
```

## 3. Deviations and case defects

Two harness gaps blocked TC-3.7-02 as literally written. Attempt 1 ran the case against an unmodified copy of
the Story 3.6 harness and **failed its own assertions**; its evidence is kept whole under `evidence/attempt-1/`.

1. **The stand-in never answered the head of `main`.** Story 3.6's `setup.py` writes `gh-state.json` without
   `main_sha`, so `fake-gh.py` falls back to forty zeros:
   `runtime/…/fake-gh.py:240` `return json.dumps({"sha": state.get("main_sha", "0" * 40)})`. The Given then
   cannot hold, because the watch stores the zero head. The run folder's `setup.py` now seeds it from the
   origin: `main_head = run("git", "--git-dir", str(ORIGIN), "rev-parse", "main")`. The case text does not name
   this step.
2. **The Given's "first loop already done" needs a warm-up.** `write-session.py` falls back to a fixed SHA when
   `registry/runtime.json` does not exist yet (`write-session.py:20-29`). A PO registered before the deploy
   completes is then a `runtime-update` restart, and Story 1.17 writes its own notice, rings its own bell and
   sends SIGTERM. Attempt 1 shows all three:

   ```
   notices: [('runtime/d6bb0e652cfe8581abfc4db3532babaccf5d0570', 'po', 'runner:notice:restart:c1eef621-…'),
             ('86fa844c…', 'po', 'runner:notice:main:86fa844c…')]
   bells: 2
   AssertionError: one notice for the one new head
   ```

   Attempt 2 waits until `registry/runtime.json` and the watch cursor exist before the Given's registration, which
   is what the Given says. Every checkpoint then passes. The case should state that warm-up, or the session should
   be registered on the deployed SHA.

Two smaller case defects, recorded and not worked around:

3. The precondition `git --git-dir "$UAT_ORIGIN" rev-parse --verify main staging` exits 128 with
   `fatal: Needed a single revision`; `--verify` takes one revision. The intent holds, checked with
   `git rev-parse main staging` (two SHAs).
4. The checkpoint "`registry/health.json` holds no `sync:main-staging`" is checked by a `cp … 2>/dev/null` and a
   python default of `{"problems": []}`, so it passes when the file is absent, as it was. It does not observe the
   product. The runner log is the stronger evidence here and agrees.

Nothing was relaxed: no threshold, config value or case checkbox was changed to get a pass.

## 4. Cleanup and restore

- TC-3.7-01's own Cleanup block ran; TC-3.7-03's own Cleanup block ran.
- The 3.7-02 harness home `/tmp/cfuat-37` was removed after the run (`chmod -R u+w` first, because the deployed
  runtime is installed read-only); `ls -d /tmp/cfuat-37` returns nothing and no `runner_app.py --home
  /tmp/cfuat-37` process is left.
- No commit, push, keychain item or token touched the guest. No product file or test case was edited.
- The VM is off: `tart-box: factory-lab is off`, `tart-box: mcp off`.

## 5. Run log — `tart-box status`

Before the run:

```
tart-box: factory-lab is off
tart-box: mcp off
local  factory-lab   50 GB 32 GB 1 hour ago stopped
```

After the run:

```
tart-box: factory-lab is off
tart-box: mcp off
local  factory-lab   50 GB 32 GB 2 seconds ago stopped
```
