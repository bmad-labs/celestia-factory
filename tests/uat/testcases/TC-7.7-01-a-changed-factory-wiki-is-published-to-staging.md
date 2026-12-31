# TC-7.7-01: A changed Factory Wiki is published to `staging`

Proves Story 7.7 acceptance criteria 1 and 2 (`epics.md`, FR-22, AD-4, AD-16, AD-23, D17): the `publishing`
`loop` gate sees a content digest that differs from the last publish, copies `.factory/wiki/` to
`factory_wiki_path` on branch `wiki/<date>`, opens one PR to `staging`, posts `factory/graded` with the
outside key `wiki:<date>:<sha>`, squash-merges at the checked head, and records the digest. A second loop
with no Wiki change writes nothing.

**Status**: PASS 2026-12-30 (VM, run `tests/uat/run/2026-12-30-09/`)

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and its scratch home `/tmp/cfuat-37/home`, served by the real
`runner_app.py`. The harness's `origin` is a local bare repository and its `gh` is a stand-in that records
every call. No real GitHub, keychain, product repo, Claude Code turn or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` starts with `tart-box: factory-lab is running`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] No scratch home exists yet (verify: `test ! -e /tmp/cfuat-37; echo $?` prints `0`)  

---

### TC-7.7-01: one publish, one PR to `staging`, one check, one squash merge

**Priority**: Critical
**Design Ref**: `designs/04-egress-api/git.md:33`; `designs/04-egress-api/github.md:30,39,40,57-59`;
`designs/01-project-structure/modules.md:196`; AD-4; AD-16; AD-23 Wiki publish row; D17

**Given** a fresh harness home with its local `origin`, a stand-in `gh`, and an Operations Director shell  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7701-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7701-harness.txt"
. "$HARNESS/env.sh"
: > "$UAT_GH_LOG"
```

**When** the Operations Director writes one Factory Wiki page with `celestia wiki write`  
```bash
cat > "$RUN_DIR/evidence/tc-7701-write-request.json" <<'JSON'
{"request_id": "operations-director:wiki:runbook-publish", "wiki": "factory",
 "page": "testing/publish.md", "text": "# Publish runbook\n\nThe runner publishes this page to docs/wiki.",
 "log_line": "testing/publish: new page the publish case writes"}
JSON
(
  while [ ! -e "$RUN_DIR/evidence/tc-7701-go" ]; do sleep 1; done
  celestia wiki write < "$RUN_DIR/evidence/tc-7701-write-request.json" \
    > "$RUN_DIR/evidence/tc-7701-write.json" 2>&1
  sleep 3600
) & STANDIN_OD=$!
SESSION_PID=$STANDIN_OD python3 "$HARNESS/write-session.py" operations-director operations-director "Librarian" \
  > "$RUN_DIR/evidence/tc-7701-od-session.txt" 2>&1
printf '%s\n' "$STANDIN_OD" > "$RUN_DIR/evidence/tc-7701-standin.txt"
: > "$RUN_DIR/evidence/tc-7701-go"
for _ in $(seq 1 60); do
  test -s "$RUN_DIR/evidence/tc-7701-write.json" && break
  sleep 1
done
cat "$RUN_DIR/evidence/tc-7701-write.json"
```

**Then** within 150 s the state names a publish digest, not the empty one, and one PR was created on
`wiki/<date>` to `staging`  
```bash
EMPTY_DIGEST=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
for _ in $(seq 1 150); do
  PUBLISHED=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("digest") or "")' \
    "$FACTORY_HOME/registry/wiki-publish.json" 2>/dev/null || true)
  test -n "$PUBLISHED" && test "$PUBLISHED" != "$EMPTY_DIGEST" && break
  sleep 1
done
python3 - "$FACTORY_HOME/registry/wiki-publish.json" "$UAT_GH_STATE" "$UAT_GH_LOG" \
  > "$RUN_DIR/evidence/tc-7701-publish.txt" <<'PY'
import json, sys
state = json.load(open(sys.argv[1]))
gh = json.load(open(sys.argv[2]))
calls = [json.loads(line) for line in open(sys.argv[3])]
creates = [call for call in calls if call["argv"][:2] == ["pr", "create"]]
print("digest_len", len(state.get("digest") or ""))
print("pending", "pending" in state)
print("creates", len(creates))
if creates:
    argv = creates[-1]["argv"]
    print("head", argv[argv.index("--head") + 1])
    print("base", argv[argv.index("--base") + 1])
    print("title", argv[argv.index("--title") + 1])
    print("body", creates[-1]["stdin"].replace("\n", "\\n"))
prs = gh.get("prs") or []
print("pr_head", prs[-1]["head"] if prs else "none")
print("pr_base", prs[-1]["base"] if prs else "none")
PY
cat "$RUN_DIR/evidence/tc-7701-publish.txt"
```
Expected: `digest_len 64`, `pending False`, `creates 1`, `head wiki/<today>`, `base staging`,
`title wiki: publish <today>`, `pr_base staging`, and the body holds
`<!-- factory-agent=runner; key=wiki:<today>:<sha> -->`.

**And** `factory/graded` was posted on the PR head with the key as its `external_id`  
```bash
python3 - "$UAT_GH_STATE" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7701-check.txt" <<'PY'
import json, sys
gh = json.load(open(sys.argv[1]))
calls = [json.loads(line) for line in open(sys.argv[2])]
checks = [json.loads(call["stdin"]) for call in calls
          if call["argv"][:2] == ["api", "repos/acme/uat37/check-runs"] and "--method" in call["argv"]]
print("checks", len(checks))
if checks:
    check = checks[-1]
    print("name", check["name"])
    print("conclusion", check["conclusion"])
    print("head_sha_len", len(check["head_sha"]))
    print("external_id", check["external_id"])
    print("key_sha_matches_head", (check["external_id"] or "").rsplit(":", 1)[-1] == check["head_sha"])
print("head", (gh.get("prs") or [{}])[-1].get("head", "none"))
PY
cat "$RUN_DIR/evidence/tc-7701-check.txt"
```
Expected: `checks 1`, `name factory/graded`, `conclusion success`, `external_id wiki:<today>:<sha>` where
`<sha>` is the PR head, so `key_sha_matches_head True`, and `head wiki/<today>`.

**And** the PR was squash-merged at that head, so `staging` on the local `origin` holds the page  
```bash
python3 - "$UAT_GH_STATE" "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7701-merge.txt" <<'PY'
import json, sys
gh = json.load(open(sys.argv[1]))
calls = [json.loads(line) for line in open(sys.argv[2])]
merges = [call["argv"] for call in calls if call["argv"][:2] == ["pr", "merge"]]
print("merges", len(merges))
if merges:
    argv = merges[-1]
    print("squash", "--squash" in argv)
    print("match_head", "--match-head-commit" in argv)
    print("subject", argv[argv.index("--subject") + 1] if "--subject" in argv else "none")
print("merged_state", (gh.get("pr") or {}).get("state", "none"))
PY
cat "$RUN_DIR/evidence/tc-7701-merge.txt"
STAGING_TREE=$(git --git-dir "$UAT_ORIGIN" ls-tree -r --name-only staging)
printf '%s\n' "$STAGING_TREE" > "$RUN_DIR/evidence/tc-7701-staging-tree.txt"
grep -c '^docs/wiki/testing/publish.md$' "$RUN_DIR/evidence/tc-7701-staging-tree.txt"
grep -c '^labs/' "$RUN_DIR/evidence/tc-7701-staging-tree.txt" || true
```
Expected: `merges 1`, `squash True`, `match_head True`, `subject wiki: publish <today>`, `merged_state MERGED`,
the `docs/wiki/testing/publish.md` count `1`, and the `labs/` count `0`.

**And** a second loop with no Wiki change opens no second PR  
```bash
BEFORE=$(grep -c '"pr", "create"' "$UAT_GH_LOG")
sleep 70
AFTER=$(grep -c '"pr", "create"' "$UAT_GH_LOG")
printf 'creates_before=%s creates_after=%s\n' "$BEFORE" "$AFTER" \
  > "$RUN_DIR/evidence/tc-7701-no-second-publish.txt"
cat "$RUN_DIR/evidence/tc-7701-no-second-publish.txt"
```
Expected: `creates_before=1 creates_after=1`.

## Cleanup

```bash
"$HARNESS/stop-harness.sh" > "$RUN_DIR/evidence/tc-7701-cleanup.txt" 2>&1 || true
kill "$(cat "$RUN_DIR/evidence/tc-7701-standin.txt")" 2>/dev/null || true
```

## Notes

- The digest is 64 hex characters (`wiki_digest` over sorted `(name, text)` pairs), so `digest_len 64` also
  proves the record is the rule's digest and not a boolean flag.
- The publish gate runs on the `loop` timer (60 s), so 150 s allows a start that misses the first tick.
- `pr merge` in the stand-in moves `refs/heads/staging` in the bare `origin` to the merged head, which is
  how the case reads the merged content without GitHub.
