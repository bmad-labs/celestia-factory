# TC-7.6-02: The Proposal rule reaches the installed skill, and a live Proposal is authored

Proves Story 7.6 acceptance criteria 1 to 5 (`epics.md:1907-1921`, FR-25): the installed Operations
Director skill holds one small commit per change, the `proposal/<date>`, `proposal/repair-<slug>` and
`proposal/user-<slug>` branches and the `main` base, the plain summary, the evidence, the metric and its movement, the `## Past cases` line, the cost Proposal's
`## Cost` rule, the Blueprint Change PR routing, the locked deploy after the merge, and the rollback.

**Status**: Part A NOT RUN; Part B BLOCKED — no harness runs a live Operations Director turn that writes
a Proposal, replays it over past Stories, and judges the next daily report

**Host / environment**: the product repo `bmad-labs/celestia-factory-test` with the Factory installed
(`.claude/skills/`), and its Factory home `~/.celestia/bmad-labs-celestia-factory-test`. Part B needs a
live Claude Code session launched by `celestia start`, at the User's provider cost, and a real merged PR.

**Harness gate**: Control NO for Part B — the case cannot make the Operations Director choose a change,
replay it, or read a report. Observation YES for Part A — the installed skill file is read from the
product repo, so the copy proves what the Agent loads.

## Preconditions

- [ ] `RUN_DIR` names this run's folder and the VM `factory-lab` is running (verify: `tart-box status` prints `tart-box: factory-lab is on`)  
- [ ] `PRODUCT_ROOT` names the product repo and its `.claude/skills/` holds the eight Factory skills (verify: `ls "$PRODUCT_ROOT/.claude/skills"` lists `factory` and `factory-<role>` folders)  
- [ ] `$RUN_DIR/evidence/` exists and is writable (verify: `ls "$RUN_DIR/evidence"`)  

---

### TC-7.6-02: The installed skill carries the Proposal rule

**Priority**: Critical
**Design Ref**: `epics.md:1907-1921`; `skills/factory-operations-director/SKILL.md` `## Proposals`;
`prds/prd-celestia-factory-2026-10-29/prd.md` FR-25; `04-egress-api/github.md` "Open PR"

**Given** the Factory is installed in the product repo  
**When** the installed Operations Director skill is read  
```bash
export RUN_DIR
: "${PRODUCT_ROOT:?export PRODUCT_ROOT to the product repo}"
SKILL="$PRODUCT_ROOT/.claude/skills/factory-operations-director/SKILL.md"
SECTION="$RUN_DIR/evidence/tc-7602-proposals.md"
awk '/^## Proposals$/{inside=1; next} inside && /^## /{exit} inside' "$SKILL" > "$SECTION"
{
  printf 'section '; grep -c '^## Proposals$' "$SKILL"
  printf 'section-lines '; awk 'END {print NR}' "$SECTION"
  for wording in \
    'Keep each change small' \
    'proposal/<date>' \
    'proposal/repair-<slug>' \
    'proposal/user-<slug>' \
    'The PR base is `main`' \
    'plain summary' \
    '## Evidence' \
    '## Metric' \
    'and the amount' \
    '## Past cases' \
    '## Cost' \
    'per finished Story' \
    'SM-2, SM-3, SM-5 or SM-8' \
    'Blueprint Change PR' \
    'locked deploy' \
    'next daily reports' \
    'rollback Proposal' \
    'You never merge with `gh`'
  do
    printf '%s ' "$wording"; grep -cF -- "$wording" "$SECTION"
  done
} > "$RUN_DIR/evidence/tc-7602-skill.txt"
printf 'missing %s\n' "$(awk 'NR > 2 && $NF < 1 {count++} END {print count + 0}' \
  "$RUN_DIR/evidence/tc-7602-skill.txt")" >> "$RUN_DIR/evidence/tc-7602-skill.txt"
cat "$RUN_DIR/evidence/tc-7602-skill.txt"
```  
**Then** the installed skill holds one `## Proposals` section (verify: `head -1
"$RUN_DIR/evidence/tc-7602-skill.txt"` prints `section 1`)  
**And** the section is not empty — verify: `awk 'NR == 2 && $2 > 30 {print "section-lines ok"}'` over
`tc-7602-skill.txt` prints `section-lines ok`  
**And** every wording is read inside that section and has at least one line there, so a copy elsewhere in
the skill cannot satisfy the check — verify: the last line of `tc-7602-skill.txt` is `missing 0` —
verify: `grep -c '^missing 0$' "$RUN_DIR/evidence/tc-7602-skill.txt"` prints `1`  
**And** it names the small change, the three branches, the `main` base, the plain summary and the four section
headings, the metric with its direction and amount, the past cases, the cost per finished Story, the four
quality metrics, the Blueprint Change PR, the locked deploy, the next daily reports, the rollback and that
the Agent never merges with `gh`  

---

### TC-7.6-02: A live Proposal is checked, opened, merged and watched, then rolled back if a metric drops — BLOCKED

**Priority**: Critical
**Design Ref**: `epics.md:1907-1921`; `skills/factory-operations-director/SKILL.md` `## Proposals` and
`## Daily review`; `01-project-structure/configuration.md` locked deploy; Story 1.17

**Given** the Operations Director's daily report named a change to a Factory rule, an Agent Profile or a
skill, and the Operations Director ran it over past finished Stories  
**When** it writes the Proposal, pushes `proposal/<date>`, opens the PR with `celestia pr open`, and asks for
its merge after the Review Lead's `approve`  
**Then** the Proposal PR of the day holds the change in its own commit, with its `## Evidence`, its `## Metric` with the movement, and one
`## Past cases` line per Story it replayed (verify: the PR body read back with `gh pr view` holds the four
headings and one line per past Story)  
**And** a cost Proposal states its expected cost per finished Story in `## Cost`, with past evidence and
the quality effect, and it expects no drop in SM-2, SM-3, SM-5 or SM-8 (verify: the PR body's `## Cost`
section names the figure, the Stories and the four metrics)  
**And** the runner merged it on the Operations Director's request, after the Review Lead's `approve` at that head
(verify: `requests.jsonl` holds one `merge-proposal` request for the PR, `reviews/<pr>/<sha>.json` holds
`approve`, and the PR's `mergedBy` is the Factory App)  
**And** the locked deploy applies the merged change without an Agent's push (verify: the runner log's
deploy line names the merged SHA, and the runtime copy matches it)  
**And** the next daily report states whether the metric moved (verify: `reports/<date>.md` names the
Proposal and the metric's before and after)  
**And** when SM-2, SM-3, SM-5 or SM-8 dropped after the merge, the same report says so and a rollback
Proposal waits (verify: the report names the dropped metric, and a `proposal/repair-<slug>` PR exists that
reverts the change)  
**BLOCKED**: no harness makes a live Operations Director turn choose a change, replay it over past
Stories and write the Proposal, and no harness runs the following day's report.
The unit tests assert the body the runner refuses and the text the skill holds; the judgement stays the
User's.

---

## Notes for the run

- Part A is the observable half: it reads the **installed** skill, so it also proves the installer copied
  the new text into the product repo. The source checkout's own text is covered by
  `test_operations_director_skill_proposals.py`.
- Part B is BLOCKED on purpose. Its first three **Thens** can be read after the User lets the Operations
  Director open one Proposal; the deploy and the report **Thens** need the next daily run, and the
  rollback **Then** needs a real metric drop, which is not something a test may cause.
- The Blueprint routing has no **Then**: `TC-3.7-01` and `TC-3.7-02` already prove the Blueprint Change PR
  path, and this Story adds no command to it.
