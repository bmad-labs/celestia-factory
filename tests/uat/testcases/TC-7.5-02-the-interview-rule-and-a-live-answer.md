# TC-7.5-02: The interview rule reaches the installed skills, and an Agent answers

Proves Story 7.5 acceptance criteria 2 and 3 (`epics.md:1893-1897`, FR-24, Q25): an Agent's Role skill
answers open interview questions in the `interviews` Channel at its next session start or idle moment, one
reply per question, and the next daily report holds a short summary of the questions and answers.

**Status**: Part A PASS, run `tests/uat/run/2026-11-08-01` (3 of 3 checks, read from the installed copy in
the product repo); Part B BLOCKED — no harness runs a live Agent answer or a live Operations Director report
and judges the prose

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` with the Factory installed
(`.claude/skills/`), and its Factory home `~/.celestia/bmad-labs-celestia-factory-test`. Part B needs live
Claude Code sessions launched by `celestia start`, at the User's provider cost.

**Harness gate**: Control NO for Part B — the case cannot make an Agent choose to answer or make the
Operations Director write its report. Observation YES for Part A — the installed skill files are read from
the product repo, so the copy proves what the Agent reads, not what the source checkout holds.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PRODUCT_ROOT` names the product repo and its `.claude/skills/` holds the eight Factory skills (verify: `ls "$PRODUCT_ROOT/.claude/skills"` lists `factory` and `factory-<role>` folders)  
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-7.5-02: Every installed skill carries the interview rule

**Priority**: Critical
**Design Ref**: `epics.md:1893-1897`; Q25 in `prds/prd-celestia-factory-2026-10-29/reconcile-user-inputs.md`;
`skills/factory-operations-director/SKILL.md` `## Interviews` and `## Daily review`;
`skills/factory-*/SKILL.md` Boot step 6

**Given** the Factory is installed in the product repo  
**When** the installed skills are read  
```bash
export RUN_DIR
: "${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
SKILLS="$PRODUCT_ROOT/.claude/skills"
grep -c '## Interviews' "$SKILLS/factory-operations-director/SKILL.md" \
  > "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'celestia channel post' "$SKILLS/factory-operations-director/SKILL.md" \
  >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'celestia records tail --record channel --channel interviews' \
  "$SKILLS/factory-operations-director/SKILL.md" >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
grep -c 'next daily report' "$SKILLS/factory-operations-director/SKILL.md" \
  >> "$RUN_DIR/evidence/tc-7502-od-section.txt"
for role in po architect delivery-manager review-lead dev validator; do
  printf '%s ' "$role" >> "$RUN_DIR/evidence/tc-7502-roles.txt"
  grep -c 'Answer your interview questions' "$SKILLS/factory-$role/SKILL.md" \
    >> "$RUN_DIR/evidence/tc-7502-roles.txt"
done
cat "$RUN_DIR/evidence/tc-7502-od-section.txt" "$RUN_DIR/evidence/tc-7502-roles.txt"
```  
**Then** the installed Operations Director skill holds the interview section (verify: `sed -n 1p "$RUN_DIR/evidence/tc-7502-od-section.txt"` prints `1`)  
**And** it names the post command, the Channel read and the report summary (verify: `sed -n 2,4p "$RUN_DIR/evidence/tc-7502-od-section.txt"` prints three lines, each `1`)  
**And** all six other installed skills tell their Role to answer (verify: `grep -c ' 1$' "$RUN_DIR/evidence/tc-7502-roles.txt"` prints `6`)  

---

### TC-7.5-02: A live Agent answers its question, and the report summarizes it — BLOCKED

**Priority**: Critical
**Design Ref**: `epics.md:1893-1897`; `skills/factory-po/SKILL.md` Boot step 6; `channel.message.md`
`reply_to`; `skills/factory-operations-director/SKILL.md` `## Daily review` part 6

**Given** the Operations Director posted an interview question to the PO in `interviews`, and the PO is
idle (the state TC-7.5-01 leaves); `QUESTION` is that question's record id, the `id` of the first
`channel.message` in `channels/interviews.jsonl` that carries `topic` `interview` and is addressed to `po`
```bash
export FACTORY_HOME
FACTORY_HOME="${FACTORY_HOME:-$HOME/.celestia/bmad-labs-celestia-factory-test}"
export FACTORY_HOME
QUESTION=$(python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" <<'PY'
import json, sys
lines = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
questions = [
    line for line in lines
    if line["kind"] == "channel.message"
    and line["topic"] == "interview"
    and line["to"] == ["po"]
]
print(questions[0]["id"] if questions else "")
PY
)
cat "$QUESTION"
test -n "$QUESTION"
```  
**When** the PO takes its next session start or idle moment  
**Then** the PO posts one reply in `interviews` with `celestia channel post`, `--reply-to` naming the
question, and one answer in plain words (verify: `python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" "$QUESTION" <<'PY'` prints `1`)  
```bash
python3 - "$FACTORY_HOME/gate/state/.factory/channels/interviews.jsonl" "$QUESTION" <<'PY'
import json, sys
lines = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
print(sum(
    1 for line in lines
    if line["kind"] == "channel.message" and line.get("reply_to") == sys.argv[2]
))
PY
```  
**And** the next `reports/<date>.md` page holds a short summary of the questions and the answers (verify:
`grep -c 'interview' "$FACTORY_HOME/gate/state/.factory/wiki/reports/<date>.md"` is at least `1`)  
**BLOCKED**: no harness makes a live PO turn answer, and no harness judges whether the report's summary is
short and true. The unit tests assert the text both skills hold; the prose stays the User's to read.

---

## Notes for the run

- Part A is the observable half: it reads the **installed** skill, so it also proves the installer copied
  the new text into the product repo. The source checkout's own text is covered by
  `test_operations_director_skill_interviews.py` and `test_skill_interviews.py`. It passed 3 of 3 in run
  `2026-11-08-01`.
- Part B is BLOCKED on purpose. Its first **Then** can be read after the User lets the PO answer; its
  second **Then** needs a live Operations Director report, which Story 7.3 also leaves BLOCKED.
- Part B's `QUESTION` names one record, so the run is a substitution, not a template: the value is the
  `id` of the `channel.message` that TC-7.5-01 posted, and the verify counts the replies whose `reply_to`
  equals it. `channel.message.md:34` types `reply_to` as a `uuid7` and names the message it answers.
