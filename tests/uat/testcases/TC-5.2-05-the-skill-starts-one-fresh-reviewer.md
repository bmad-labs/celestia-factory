# TC-5.2-05: The skill starts one fresh reviewer subagent per PR SHA

Proves Story 5.2 acceptance criteria 2 and 3 (`epics.md:1502-1507`, AD-21): the `factory-review-lead`
skill starts one fresh reviewer subagent for the PR and its SHA, hands it only the packet, the Blueprint
sections in `blueprint_refs`, the Story and the diff, and tells it to review every changed file and line.

**Status**: BLOCKED — a reviewer subagent is a Claude Code `Task` call inside a live session, and the
guest cannot show the prompt a subagent received. The skill text is static-proofed by
`runtime/celestia/shared/files/repositories/test_review_lead_skill_review.py`, and the packet is proved by
TC-5.2-01. One real Review Lead turn on the User's Mac is the only observation of this case.

**Host / environment**: a real Factory home on the User's Mac with Claude Code at the pinned version, one
Story PR, and a real Review Lead session. Not the VM, not the host test bed.

## Preconditions

- [ ] The User runs this case on their own Mac (verify: `tart-box status` prints `tart-box: factory-lab is off`)  
- [ ] A Factory session runs with the pinned Claude Code (verify: `celestia status --json` prints the `runtime_sha` and five Agents)  
- [ ] One Story PR is at `reviewing` with its packet already answered (verify: `celestia records tail --record run-state --n 1` names `to: reviewing`)  

---

### TC-5.2-05: one subagent, one SHA, only the packet

**Priority**: High
**Design Ref**: `skills/factory-review-lead/SKILL.md` `## Review a Story PR`; AD-21; `05-claude-code-integration/`;
`epics.md:1502-1507`

**Given** the Review Lead session at a PR that has moved to `reviewing`  
**When** it starts the review of that PR  
**Then** exactly one reviewer subagent starts for that PR SHA, and a second review of the same SHA starts a new one  
**And** its prompt holds the packet, the Story's `blueprint_refs`, the Story and the diff, and no Holdout Scenario text, Lab Diary or Lab note  
**And** the subagent's report names every changed file and line, with Blueprint fit and maintainability findings  

**Cleanup**:
```bash
# Nothing to clean: the review writes only its verdict in Story 5.3.
```
