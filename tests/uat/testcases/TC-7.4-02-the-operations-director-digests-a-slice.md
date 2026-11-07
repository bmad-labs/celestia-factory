# TC-7.4-02: The Operations Director digests a slice before it reads any raw turn

Proves Story 7.4 acceptance criterion 3 (`epics.md:1869-1870`, FR-23, AD-5): given a slice to read, the
Operations Director digests it with a Haiku helper subagent in chunks under 100K tokens and reads raw
turns only where the digest points. It also proves the skill's review selection and finding
destinations, which the same turn follows: the report first, then a Lesson, a Wiki Proposal, an
interview question or a Proposal PR.

**Status**: BLOCKED — no harness runs a live Operations Director turn. The case is written for the User.

**Host / environment**: the VM `factory-lab`, the shared harness
`$PROJECT_ROOT/tests/uat/harness/story-3-7/` and a Claude Code session launched by the real runner as
`operations-director`. The turn costs the User's provider tokens, so only the User starts it.

**Harness gate**: Control NO — the harness has no live model turn; it can seed the slice, not read it.
Observation NO — the digest, the raw-turn reads and the finding's destination happen inside one session
whose transcript is the only record, and no script can assert intent. The cases that can run are
`TC-7.4-01` for the slice and the skill tests for the text this turn follows.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The User accepts one live Operations Director turn at their provider's cost  

---

### TC-7.4-02: a digest, not a whole slice, and a finding that reaches a destination

**Priority**: Critical
**Design Ref**: `skills/factory-operations-director/SKILL.md` `## Session logs` and `## Daily review`;
AD-5 "The Operations Director digests a slice with a helper subagent first, in chunks under 100K
tokens"; `epics.md:1869-1880`

**Given** a slice file of at least 100K tokens and a running Operations Director session  
```bash
export RUN_DIR
HARNESS="$PROJECT_ROOT/tests/uat/harness/story-3-7"
mkdir -p "$RUN_DIR/evidence"
"$HARNESS/start-harness.sh" fresh > "$RUN_DIR/evidence/tc-7402-harness.txt" 2>&1
cat "$RUN_DIR/evidence/tc-7402-harness.txt"
. "$HARNESS/env.sh"
# The cut is TC-7.4-01's subject, so this case writes its own slice: forty long turns, about 116K
# tokens, which is over one Haiku chunk and forces the digest to split. Slices live under the runner
# home, outside every repo and the state tree, so no journal line is needed.
python3 - "$FACTORY_HOME" "$RUN_DIR/evidence" <<'PY'
import json, pathlib, sys
home, evidence = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
slice_path = home / "slices/7-4/lab-1-dev-7-4-0.jsonl"
slice_path.parent.mkdir(parents=True, exist_ok=True)
filler = "the Agent read the Story, checked the Blueprint and ran the test suite. " * 160
lines = []
for turn in range(40):
    lines.append({"type": "user" if turn % 2 == 0 else "assistant",
                  "timestamp": f"2026-11-07T09:{turn // 2:02d}:00Z",
                  "message": {"content": f"turn {turn}: {filler}"}})
text = "\n".join(json.dumps(line) for line in lines) + "\n"
slice_path.write_text(text, encoding="utf-8")
(evidence / "tc-7402-slice.jsonl").write_text(text, encoding="utf-8")
print("slice", slice_path)
print("slice-turns", len(lines))
print("slice-tokens", len(text) // 4)
print("slice-over-100k", len(text) // 4 > 100000)
PY
python3 - "$FACTORY_HOME" "$RUN_DIR/evidence" > "$RUN_DIR/evidence/tc-7402-facts.txt" <<'PY'
import pathlib, sys
home, evidence = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
path = home / "slices/7-4/lab-1-dev-7-4-0.jsonl"
copy = evidence / "tc-7402-slice.jsonl"
text = path.read_text(encoding="utf-8") if path.exists() else ""
print("slice-file", path.is_file())
print("slice-copy", copy.is_file())
print("slice-over-100k", len(text) // 4 > 100000)
PY
cat "$RUN_DIR/evidence/tc-7402-facts.txt"
```  
**Then** the harness is up and one slice file of at least 100K tokens exists (verify: `grep -c '^slice-file True$' "$RUN_DIR/evidence/tc-7402-facts.txt"` prints `1`, `grep -c '^slice-over-100k True$' "$RUN_DIR/evidence/tc-7402-facts.txt"` prints `1`, and `ls "$RUN_DIR"/evidence/tc-7402-slice.jsonl` prints the path)  

**When** the Operations Director is asked in its own session to review that Story  
**And** the User pastes this task into the Operations Director tab  
```text
Review Story 7-4 from its session log. Follow your skill's Session logs and Daily review sections.
```  
**Then** the session calls `celestia session-log` and never reads a whole slice file into its own context (verify: read the session transcript: one helper subagent per chunk, each chunk under 100K tokens)  
**And** the digest names the turns that mattered, and the session reads raw turns only where the digest points (verify: each raw read names a line or a `grep` that the digest's finding points at)  
**And** the finding reaches a destination the skill names: the report, a Lesson, a Wiki Proposal, an interview question or a Proposal PR (verify: `celestia records tail --record wiki-proposals --n 5` names it, or the report page holds it)  
**And** the review names the Story because it cost much more or took many more rounds than a similar one, hit the rescue path or the five-cycle cap, moved a metric down, came first after a merged Proposal, or was the Lab's sample (verify: the report says which of the five picked the Story)  

**Cleanup**:
```bash
"$PROJECT_ROOT/tests/uat/harness/story-3-7/stop-harness.sh"
```
