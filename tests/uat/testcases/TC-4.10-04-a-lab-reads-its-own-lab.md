# TC-4.10-04: The Dev and Validator skills name their own Lab only

Proves Story 4.10 acceptance criterion 4 (`epics.md:1441-1442`, AD-8 `:288`): the Dev Agent's and the App
Validator's Role skills each tell the Agent to read its own Lab's worktree and nothing else, name the other
`work/lab-*/` folder as not theirs, and say the runner refuses `celestia worktree list` to a Lab Agent;
neither skill carries the shared Agents' read rule.

**Status**: PASS 2026-11-04 (VM, run `tests/uat/run/2026-11-04-13/`), 5/5 checks

**Host / environment**: the VM `factory-lab` and the Factory checkout. No runner is needed: the case reads
the Role skills the installer copies to `<product>/.claude/skills/factory-*/`. No real GitHub, keychain,
product repo or User tmux server is touched.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and `PROJECT_ROOT` names the Factory checkout (verify: `test -f "$PROJECT_ROOT/tests/uat/harness/story-3-7/start-harness.sh"; echo $?` prints `0`)  
- [ ] The VM `factory-lab` is running and this case runs in it (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] The seven Role skills exist (verify: `ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md | wc -l` prints `7`)  
- [ ] `$RUN_DIR/evidence/` exists (verify: `ls "$RUN_DIR/evidence"` prints no error)  

---

### TC-4.10-04: each Lab skill keeps its Agent inside its own Lab

**Priority**: High
**Design Ref**: `skills/factory-dev/SKILL.md:42-47`; `skills/factory-validator/SKILL.md:42-47`;
AD-8 `:288` (Lab Agents read only their own Lab, by Role skill in the MVP);
`03-ingress-api/agent-commands.md` (the `agent.worktree.list` Role list);
`shared/files/repositories/test_shared_skill_lab_work.py`; `epics.md` Story 4.10

**Given** the seven Role skills the installer copies  
```bash
export RUN_DIR
mkdir -p "$RUN_DIR/evidence"
ls "$PROJECT_ROOT"/skills/factory-*/SKILL.md > "$RUN_DIR/evidence/tc-4104-skills.txt"
cat "$RUN_DIR/evidence/tc-4104-skills.txt"
```
**Then** the seven skills are on disk (verify: `wc -l < "$RUN_DIR/evidence/tc-4104-skills.txt"` prints `7`)  

**When** the Lab section of each Lab skill is read, and the shared section of each shared skill for contrast  
```bash
export RUN_DIR
python3 - "$PROJECT_ROOT" > "$RUN_DIR/evidence/tc-4104-sections.txt" <<'PY'
import pathlib, re, sys
skills = pathlib.Path(sys.argv[1]) / "skills"
def section(path, heading):
    text = path.read_text(encoding="utf-8")
    found = re.search(rf"^## {heading}\n(.*?)(?=^## )", text, re.S | re.M)
    return found.group(1) if found else ""
for role in ("dev", "validator"):
    body = section(skills / f"factory-{role}/SKILL.md", "Your Lab only")
    own = "Read your own Lab's" in body
    print(role, f"own={own}", f"nothing-else={'and nothing else' in body}",
          f"another={'belongs to another Lab' in body}",
          f"cf201={'CF201' in body}", f"shared={'Lab work you can read' in body}")
for role in ("po", "architect", "delivery-manager", "review-lead", "operations-director"):
    body = section(skills / f"factory-{role}/SKILL.md", "Lab work you can read")
    print(role, f"section={bool(body)}", f"never-write={'Never write there' in body}",
          f"lab-glob={'work/lab-*/' in body}")
PY
grep -l '^## Your Lab only' "$PROJECT_ROOT"/skills/factory-*/SKILL.md \
  | sed 's#.*/skills/##; s#/SKILL.md##' | sort > "$RUN_DIR/evidence/tc-4104-lab-only-names.txt"
cat "$RUN_DIR/evidence/tc-4104-sections.txt" "$RUN_DIR/evidence/tc-4104-lab-only-names.txt"
```
**Then** the Dev skill names its own Lab and nothing else, names the refusal, and carries no shared read rule (verify: `grep '^dev ' "$RUN_DIR/evidence/tc-4104-sections.txt"` prints `dev own=True nothing-else=True another=True cf201=True shared=False`)  
**And** the Validator skill says the same for its own Lab (verify: `grep '^validator ' "$RUN_DIR/evidence/tc-4104-sections.txt"` prints `validator own=True nothing-else=True another=True cf201=True shared=False`)  
**And** only those two skills carry the Lab-only section (verify: `cat "$RUN_DIR/evidence/tc-4104-lab-only-names.txt"` prints `factory-dev` then `factory-validator`, and `wc -l < "$RUN_DIR/evidence/tc-4104-lab-only-names.txt"` prints `2`)  
**And** each shared skill keeps the read rule, names the Lab glob and forbids writing (verify: `grep -c 'section=True never-write=True lab-glob=True' "$RUN_DIR/evidence/tc-4104-sections.txt"` prints `5`)  

**Cleanup**: none; the case reads the checkout and writes only its evidence.
