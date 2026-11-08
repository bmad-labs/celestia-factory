# TC-7.6-01: A thin Proposal is refused, a complete one lands on `main` from `proposal/<slug>`

Proves Story 7.6 acceptance criteria 1 and 4 (`epics.md:1907-1917`, FR-25): the Operations Director opens a
Proposal PR to `main` from `proposal/<slug>` that holds its evidence, the metric it should move and the
result on past finished Stories, and the runner refuses a body that misses a part before it reaches GitHub.

**Status**: NOT RUN

**Host / environment**: TC-2.11-02's scratch home: the real runner from a scratch copy of `runtime/`
whose `AppTokenOnFirstUse` answers a stand-in token, a local bare `origin` with `main` and `staging`, a
work clone, a stand-in `gh` first on `PATH` that records every call in `$UAT_GH_LOG`, and one registered
shell per Agent (`$RUN_DIR/env.sh`, `$RUN_DIR/write-session.py`). No GitHub, no keychain.

**Harness gate**: Control YES — the real `celestia pr open` from a shell bound to the Operations Director.
Observation YES — the CLI's answer, its exit code, the `gh` call log and the absence of a `pr create` call
for a refused body. The body check reads the local diff, so this case needs no model turn.

## Preconditions

- [ ] The runner serves `$FACTORY_HOME` (verify: `test -S "$FACTORY_HOME/registry/runner.sock"`)  
- [ ] The work clone exists and holds `origin/main` (verify: `git -C "$FACTORY_HOME/work" rev-parse --verify origin/main` prints a 40-hex sha)  
- [ ] The Operations Director's worktree does not exist yet, because the When block creates it (verify: `test ! -e "$FACTORY_HOME/work/operations-director" && echo absent`)  
- [ ] `$UAT_GH_LOG` exists and holds at least one call from TC-2.11-02, so the create count has a real file to read (verify: `test -s "$UAT_GH_LOG" && echo log-ok` prints `log-ok`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-7.6-01: A body with no evidence is refused before any GitHub call

**Priority**: Critical
**Design Ref**: `epics.md:1907-1909`; `prds/prd-celestia-factory-2026-10-29/prd.md` FR-25;
`04-egress-api/github.md` "Open PR"; `agent.pr.open.md`; `01-project-structure/error-codes.md` `CF101`

**Given** the Operations Director in its own worktree, on branch `proposal/cheaper-review`, with no
commit of its own  
**When** it opens a Proposal with a summary, a metric and past cases, but no `## Evidence` section  
```bash
. "$RUN_DIR/env.sh"
mkdir -p "$FACTORY_HOME/work"
git -C "$FACTORY_HOME/work" worktree add -q -B proposal/cheaper-review \
  "$FACTORY_HOME/work/operations-director" origin/main
python3 "$RUN_DIR/write-session.py" operations-director operations-director "Asmoday" >/dev/null
if [ -s "$UAT_GH_LOG" ]; then
  echo "log-present $(awk 'END {print NR}' "$UAT_GH_LOG")" > "$RUN_DIR/evidence/tc-7601-log.txt"
else
  echo "log-present 0" > "$RUN_DIR/evidence/tc-7601-log.txt"
fi
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-creates-before.txt" || true
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-7601-thin.json"
{"request_id": "operations-director:pr:thin", "kind": "proposal", "branch": "proposal/cheaper-review", "title": "Move the Review Lead to Sonnet", "summary": "One review costs about 10 % less.", "body": "## Metric\nSM-6: lower by about 10 %.\n\n## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-7601-thin.json"
cat "$RUN_DIR/evidence/tc-7601-thin.json"
grep -c '"pr", "create"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-creates-after.txt" || true
```  
**Then** the answer is `invalid` with `CF101` and its message names `## Evidence`  
**And** the answer says so in its own fields — verify: `python3 -c 'import json,sys;
d=json.loads(open(sys.argv[1]).readline()); print(d["status"], d["code"], "## Evidence" in d["message"])'
"$RUN_DIR/evidence/tc-7601-thin.json"` prints `invalid CF101 True`  
**And** the exit code is `2` — verify: `grep -c '^exit=2$' "$RUN_DIR/evidence/tc-7601-thin.json"` prints `1`  
**And** no `pr create` reached GitHub — verify: `diff "$RUN_DIR/evidence/tc-7601-creates-before.txt"
"$RUN_DIR/evidence/tc-7601-creates-after.txt"` prints nothing  
**And** the log the count reads is real, not a missing file that would make both counts `0` — verify:
`grep -c '^log-present [1-9][0-9]*$' "$RUN_DIR/evidence/tc-7601-log.txt"` prints `1`  

### TC-7.6-01 (second part): the complete Proposal opens on `main` from its `proposal/<slug>` branch

**Priority**: Critical
**Design Ref**: `epics.md:1907-1909`; `04-egress-api/github.md` "Field sources" Open PR; AD-23

**Given** the same Operations Director on `proposal/cheaper-review`, which changes no file yet  
**When** it opens a Proposal whose summary comes first and whose body carries `## Evidence`, `## Metric`
and `## Past cases`  
```bash
. "$RUN_DIR/env.sh"
python3 "$RUN_DIR/write-session.py" operations-director operations-director "Asmoday" >/dev/null
celestia pr open <<'JSON' > "$RUN_DIR/evidence/tc-7601-open.json"
{"request_id": "operations-director:pr:cheaper-review", "kind": "proposal", "branch": "proposal/cheaper-review", "title": "Move the Review Lead to Sonnet", "summary": "One review costs about 10 % less, and the grade does not move.", "body": "## Evidence\n- `reports/2026-11-07.md`\n- https://github.com/acme/uat211/pull/41\n\n## Metric\nSM-6: lower by about 10 %.\n\n## Past cases\n- Stories 4-2 and 4-5 replayed: both merged Gold."}
JSON
echo "exit=$?" >> "$RUN_DIR/evidence/tc-7601-open.json"
cat "$RUN_DIR/evidence/tc-7601-open.json"
grep '"proposal/cheaper-review"' "$UAT_GH_LOG" > "$RUN_DIR/evidence/tc-7601-calls.jsonl"
cat "$RUN_DIR/evidence/tc-7601-calls.jsonl"
```  
**Then** the answer is `ok` with `base: main` and a PR number  
**And** the answer's own fields name them — verify: `python3 -c 'import json,sys;
d=json.loads(open(sys.argv[1]).readline())["data"]; print(d["base"], d["pr"] > 0)'
"$RUN_DIR/evidence/tc-7601-open.json"` prints `main True`  
**And** the `gh` call is `pr create --head proposal/cheaper-review --base main … --body-file -` — verify:
the call log holds `"--head", "proposal/cheaper-review"` and `"--base", "main"` on one line  
**And** the body ends with the marker — verify: the logged stdin body holds
`key=pr:proposal/cheaper-review:`  

**Cleanup**: remove the worktree and its branch — verify: `git -C "$FACTORY_HOME/work" worktree remove
--force "$FACTORY_HOME/work/operations-director"` then `git -C "$FACTORY_HOME/work" branch -D
proposal/cheaper-review`.

## Notes for the run

- The refusal is the use case's own check, so it runs before `find_pr` and before `gh`. The second part's
  branch holds no commit, so the diff is empty, the change is not a cost Proposal, and `## Cost` is not
  required. A cost Proposal's `## Cost` rule is proved by the unit tests, not here: the scratch origin
  carries no `profiles/` file to change.
- `celestia pr open` binds the caller by the peer process, so it runs from the shell the case registered
  as `operations-director`. An unbound shell answers `CF207`. The Architect asking for `kind: proposal`
  answers `CF201`; TC-2.11-02 already proves that Role rule for another kind.
