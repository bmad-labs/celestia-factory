# TC-1.17-01: A new runtime SHA on `main` is deployed read-only and the shims move to it

Proves Story 1.17 acceptance criterion 1 on the real runner: the runner reads the tree SHA of
`.factory-runtime/` on `origin/main`, copies that tree read-only to `~/.celestia/<repo>/runtime/<sha>/`,
records it, and points `celestia`, `celestia-hook`, `celestia-statusline` and `celestia-guard` at the copy.

**Status**: PASS (2026-11-01, `tests/uat/run/2026-11-01-06`).

**Host / environment**: a scratch home `/tmp/cfuat-17/home` served by the real `runner_app.py` from a
scratch copy of `runtime/` at `/tmp/cfuat-17/runtime` whose `config/` is the installer's `node` layout. The
gate clone points at a local bare repo `/tmp/cfuat-17/origin.git` that holds `main` with `.factory-runtime/`
(the same runtime copy) and an empty `factory/state`. A stand-in `claude` at
`/tmp/cfuat-17/tools/claude/2.1.308/claude` answers `agents --json` with `[]`. The App token stand-in in the
scratch copy answers `local-token`: a local bare repo needs no auth and no App key is on this Mac. No
GitHub, no keychain, no product repo, no Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` and `$RUN_DIR/evidence/` exist (verify: `ls "$RUN_DIR/evidence"`)
- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)
- [ ] No `runtime.json` is recorded yet (verify: `test ! -f "$FACTORY_HOME/registry/runtime.json"`)

---

### TC-1.17-01: Two commits to `.factory-runtime/`, two deploys

**Priority**: Critical
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-9 "After each merge to `main`, the runner deploys … the runner checks its hash every loop"; AD-22; `01-project-structure/README.md` "Layout on the User's Mac"

**Given** `main` holds `.factory-runtime/` at tree `474cb8ea…` and nothing is deployed  
**When** the 60 s `loop` runs  
```bash
grep "deployed runtime" "$RUN_DIR/evidence/runner-tc1701-tc1702.log"
```  
**Then** the log names `474cb8ea…` and `$FACTORY_HOME/runtime/474cb8ea…/` holds the tree  
  — verify: `ls "$FACTORY_HOME/runtime"` prints `474cb8ea728c85e356377ad3828a595b22bcb135`  
**And** no file and no folder of the copy keeps a write bit  
  — verify: `find "$FACTORY_HOME/runtime/474cb8ea…" -type f -perm +222 | wc -l` prints `0`, and the same for
  `-type d`  
**And** the copy is byte-identical to the tree git archives from `main`  
  — verify: `diff -r /tmp/cfuat-17/main-tree "$FACTORY_HOME/runtime/474cb8ea…"` prints nothing  
**And** `registry/runtime.json` names that SHA with its digest  
**And** the four shims run the apps of that SHA  
  — verify: `grep celestia/apps "$FACTORY_HOME/bin/celestia" "$FACTORY_HOME/bin/celestia-hook" "$FACTORY_HOME/bin/celestia-statusline" /tmp/cfuat-17/bin/celestia-guard`  
**When** a later commit changes `.factory-runtime/VERSION` on `main` (tree `111e3e78…`)  
**Then** the next loop deploys `111e3e78…`, its `VERSION` reads `0.1.1-uat`, and the shims name it  
**And** the first tree stays in place, since a session may still run it  

**Cleanup**:
```bash
tmux -L celestia has-session -t factory 2>/dev/null  # left alone: the User's Factory may own it
rm -rf /tmp/cfuat-17
```

## Observed (2026-11-01)

See `tests/uat/run/2026-11-01-06/summary.md`.
