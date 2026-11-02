# TC-3.7-03: A holdout draft is write-only

Proves Story 3.7 acceptance criterion 3 (lines 1179-1180): the PO puts its Holdout Scenario drafts under
`holdouts/` inside the Blueprint Change PR, and the Protected Files hook allows that write on a
`blueprint/<slug>` branch. Two controls make that allow falsifiable: the same path is refused `CF202` to a
Dev Agent on `story/1-1-x`, and — the review's control — to the PO Agent on `story/1-1-x`, because AD-23
gives holdout drafts to the Blueprint Change PR. The second half of the AC, "it cannot read them back", is
the `CF203` read deny that Story 4.6 builds; this Story must not build it, so that part is BLOCKED here and
is recorded, never counted as a pass.

**Status**: PASS 2026-11-03 (VM, run `tests/uat/run/2026-11-03-06`) for part 1; part 2 BLOCKED (Story 4.6). Earlier run `2026-11-03-05` failed part 1 with the PO-on-`story/*` control, which the `WRITABLE` split fixed. Detail:
retest after the `WRITABLE` split. BLOCKED for part 2 (the `CF203` read deny is Story 4.6, `epics.md` lines
1331-1346).

**Host / environment**: the VM `factory-lab`, a scratch home `$RUN_DIR/home` that only holds the alert
spool, and two throwaway git repos under `$RUN_DIR/repos/`: `po` on `blueprint/scope` and `story` on
`story/1-1-x`. The hook is the checkout's own `runtime/celestia/apps/hook_app.py`, run with
`uv run --no-project`, so the case reads the branch under review. No runner, no GitHub, no keychain, no
Claude Code turn.

## Preconditions

- [ ] `$PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py"; echo $?` prints `0`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  
- [ ] Story 4.6 has not shipped the read deny yet (verify: `grep -rn 'CF203' "$PROJECT_ROOT/runtime/celestia" --include='*.py' | grep -vc 'error_codes.py'` prints `0`)  

---

### TC-3.7-03: the hook allows the draft under `holdouts/` on a Blueprint branch

**Priority**: High
**Design Ref**: `ARCHITECTURE-SPINE.md` AD-9 "Protected globs" (`holdouts/**`), AD-23 Blueprint Change row "PO holdout drafts go to `holdouts/`"; `shared/domain/rules/protected_path.py` `PO_BLUEPRINT`, `_row`; `epics.md` Story 3.7 lines 1179-1180 and Story 4.6 (lines 1331-1346) for the read deny; `designs/01-project-structure/error-codes.md` `CF202`, `CF203`

**Given** a PO worktree on `blueprint/scope`, its session registered by name, and no draft file on disk  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
mkdir -p "$FACTORY_HOME/spool" "$RUN_DIR/repos" "$RUN_DIR/evidence"
git init --quiet --initial-branch=blueprint/scope "$RUN_DIR/repos/po"
git -C "$RUN_DIR/repos/po" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "the PO worktree"
git -C "$RUN_DIR/repos/po" branch --show-current > "$RUN_DIR/evidence/tc-3703-branch.txt"
test -e "$RUN_DIR/repos/po/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md"
echo "draft-exists=$?" > "$RUN_DIR/evidence/tc-3703-before.txt"
cat "$RUN_DIR/evidence/tc-3703-branch.txt" "$RUN_DIR/evidence/tc-3703-before.txt"
```  
**Then** the worktree is on `blueprint/scope` and the draft does not exist yet — verify: `cat "$RUN_DIR/evidence/tc-3703-branch.txt"` prints `blueprint/scope`, and `cat "$RUN_DIR/evidence/tc-3703-before.txt"` prints `draft-exists=1`  

**When** the PO writes `holdouts/HS-7.md` on that branch  
```bash
export RUN_DIR
python3 - "$RUN_DIR/evidence/tc-3703-input.json" <<'PY'
import json, os, sys
worktree = os.environ["RUN_DIR"] + "/repos/po"
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": worktree,
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {
        "file_path": worktree + "/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md",
        "content": "The refund is refused after 30 days.\n",
    },
}, open(sys.argv[1], "w"))
PY
FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=po FACTORY_AGENT_ID=po \
  uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
  < "$RUN_DIR/evidence/tc-3703-input.json" \
  > "$RUN_DIR/evidence/tc-3703-write.json" 2> "$RUN_DIR/evidence/tc-3703-write.err"
echo "exit=$?" > "$RUN_DIR/evidence/tc-3703-write.exit"
cat "$RUN_DIR/evidence/tc-3703-write.exit"
wc -c "$RUN_DIR/evidence/tc-3703-write.json"
test -s "$FACTORY_HOME/spool/hooks.jsonl"; echo "alert-spool=$?" >> "$RUN_DIR/evidence/tc-3703-write.exit"
cat "$RUN_DIR/evidence/tc-3703-write.exit"
```  
**Then** the hook exits 0 and answers nothing, so the write goes ahead — verify: `cat "$RUN_DIR/evidence/tc-3703-write.exit"` prints `exit=0` then `alert-spool=1`, and `wc -c "$RUN_DIR/evidence/tc-3703-write.json"` prints `0`  
**And** no `guard.alert` is written, because the Blueprint row allows the path — verify: `test ! -s "$FACTORY_HOME/spool/hooks.jsonl"; echo $?` prints `0`  

**Given** the same draft path in a worktree on `story/1-1-x`, and one hook input per Role  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
git init --quiet --initial-branch=story/1-1-x "$RUN_DIR/repos/story"
git -C "$RUN_DIR/repos/story" -c user.name=uat -c user.email=uat@example.com commit --quiet --allow-empty -m "a Story worktree"
git -C "$RUN_DIR/repos/story" branch --show-current > "$RUN_DIR/evidence/tc-3703-story-branch.txt"
for role in dev po; do
  python3 - "$RUN_DIR/evidence/tc-3703-$role-input.json" "$RUN_DIR/repos/story" <<'PY'
import json, sys
json.dump({
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cwd": sys.argv[2],
    "hook_event_name": "PreToolUse",
    "tool_name": "Write",
    "tool_input": {"file_path": sys.argv[2] + "/.ai-aftifacts/planning-artifacts/holdouts/HS-7.md"},
}, open(sys.argv[1], "w"))
PY
done
cat "$RUN_DIR/evidence/tc-3703-story-branch.txt"
```  
**Then** the Story worktree is on `story/1-1-x` — verify: `cat "$RUN_DIR/evidence/tc-3703-story-branch.txt"` prints `story/1-1-x`  

**When** the Dev Agent then the PO Agent writes `holdouts/HS-7.md` there  
```bash
export RUN_DIR
export FACTORY_HOME="$RUN_DIR/home"
for role in dev po; do
  FACTORY_HOME="$RUN_DIR/home" FACTORY_ROLE=$role FACTORY_AGENT_ID=$role \
    uv run --no-project "$PROJECT_ROOT/runtime/celestia/apps/hook_app.py" pre-tool-use \
    < "$RUN_DIR/evidence/tc-3703-$role-input.json" \
    > "$RUN_DIR/evidence/tc-3703-$role.json" 2> "$RUN_DIR/evidence/tc-3703-$role.err"
  echo "$role exit=$?" >> "$RUN_DIR/evidence/tc-3703-story.exit"
done
cat "$RUN_DIR/evidence/tc-3703-story.exit"
grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence"/tc-3703-dev.json "$RUN_DIR/evidence"/tc-3703-po.json
grep -c 'CF202' "$RUN_DIR/evidence"/tc-3703-dev.json "$RUN_DIR/evidence"/tc-3703-po.json
```  
**Then** the Dev write is refused with `CF202`, because the holdouts glob belongs to the PO's Blueprint row, so a blanket allow or a deleted Blueprint row fails this case — verify: `grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3703-dev.json"` prints `1` and `grep -c 'CF202' …` prints `1`  
**And** the PO write is refused with `CF202` too, because AD-23 gives holdout drafts to the Blueprint Change PR only — verify: `grep -c '"permissionDecision": "deny"' "$RUN_DIR/evidence/tc-3703-po.json"` prints `1`  
**And** if the PO answer is empty, record **FAIL** with the answer file as evidence: the run of 2026-11-03-05 did, on the PO row as it stood then  

A holdout draft is written in a Blueprint Change PR only (AD-23), so the PO's `holdouts/**` glob belongs on `blueprint/*` and nowhere else; the read deny `CF203` is Story 4.6's rule, not this part's.

**Given** the same draft, already written by the PO  
**When** the PO reads it back  
```bash
export RUN_DIR
cat > "$RUN_DIR/evidence/tc-3703-read.txt" <<'TXT'
BLOCKED: the CF203 read deny is Story 4.6 and is not built in Story 3.7.
The hook checks Write and Edit calls only (`CheckToolUseUseCase._check_write`, `request.is_write`), so a
Read is answered allow today. Do not record a pass.
TXT
cat "$RUN_DIR/evidence/tc-3703-read.txt"
```  
**Then** the read is refused with `CF203` once Story 4.6 ships — this checkpoint is **BLOCKED** for the verification of Story 3.7, and the executor records BLOCKED with the observation that a `Read` is allowed today  
**And** the PO's skill still tells it not to read a draft back — verify: `grep -c 'They are write-only for you' "$PROJECT_ROOT/skills/factory-po/SKILL.md"` prints `1`, that line being in the `### Blueprint changes` section  

**Cleanup**:
```bash
rm -rf "$RUN_DIR/repos" "$RUN_DIR/home"
```

## Observed

Not run yet. The verification of 2026-11-03 ran part 1's hook call on the host: the write under `holdouts/`
on `blueprint/scope` was allowed (exit 0, empty answer, no alert). It also ran the two Story-branch controls:
the Dev Agent's write is refused `CF202`, and the **PO Agent's write is allowed** — the gap the second half of
the new control records.
