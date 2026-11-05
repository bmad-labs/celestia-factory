# Epic 6 Context: Finish a Feature and start the next

<!-- Compiled from planning artifacts at commit b13e1bc (2026-11-06): `epics.md` Epic 6 (Stories 6.1–6.6),
     `sprint-status.yaml` (6.1–6.2 done, 6.3–6.6 backlog), the design package and the code tree at that
     commit. Regenerate if the planning docs change. -->

## Goal

A finished Feature becomes something the User can try: one plain GitHub issue says what was built, how to
try it on `staging` and what to check, and it counts as planned User work, not an interruption. Every
problem the User files against that release comes back as a Story and runs the normal loop, so the User
describes the problem and never drives the fix. Each work unit ends with a retrospective merged by PR, and
the Delivery Manager and the Review Lead restart with a written Handover Note so no stale context crosses
an Epic edge. The next unit's plan is proposed while the current one is still building, and a Blueprint
change flags every Story it affects (FR-13, FR-14, FR-26, FR-31, FR-35, SM-9; AD-19, AD-20).

## Stories

- Story 6.1: Release report when a Feature is done
- Story 6.2: Problems the User files become Stories
- Story 6.3: Retrospective at the end of each Epic
- Story 6.4: Delivery Manager and Review Lead restart fresh each Epic
- Story 6.5: Next plan ready before the current Epic ends
- Story 6.6: Blueprint changes flag the Stories they affect

## Requirements & Constraints

- A Release report is one issue assigned to the User with label `factory:release`. It starts with a plain
  summary, quotes code inline only when needed, and holds no internal Factory detail: no run states, Lab
  names or record ids.
- The GitHub watch polls the issues filed by `user_github_login` each loop and turns each new one into one
  `inbox.item`; the cursor moves after the write. An issue carrying the Factory marker is the Factory's own
  and writes nothing.
- The User's issue becomes one `kind: fix` Story inside the current work unit, added by Plan PR. The DM
  comments what changed and how to check it after the merge, and never closes the issue.
- A work unit's end is what starts the retrospective, the restart and the next plan. The restart happens
  after the last Story of the unit is merged or parked and before the DM claims the first Story of the
  next unit.
- A new work unit's Plan PR needs the User's Decision Record; a change inside an approved unit merges on
  the Review Lead's verdict (Story 5.10). No Agent pushes to `main`.
- A Blueprint change makes every Story built on the changed section Bronze (`stale-blueprint`) until it is
  validated and reviewed again.

## Technical Decisions

- BMAD's status in a Story spec is the only record of `done` (AD-11): the merge writes the status line, and
  the plan itself carries no status. Readiness and release logic read the spec frontmatter.
- The runner owns every GitHub read and write (AD-14, AD-16). Agents hold no token, so a fact only GitHub
  knows reaches an Agent as an `inbox.item` whose `ref` points at it and whose summary names it (D10).
- One item per trigger, keyed by its `request_id`; a repeat loop or a repeat claim finds the item and
  writes no second one. A `notice` is the runner's own pointer; it never copies what it points at.
- The runner does what is deterministic (detect, key, wake); an Agent writes the prose. The DM writes the
  Release report, the PO writes the plan.
- Retros run through BMAD (`bmad-retrospective`, headless) with the previous unit's retro document, and the
  Retro PR holds only `epic-*-retro-*.md`, `specs/*/RETROSPECTIVE.md` and the retro keys in
  `sprint-status.yaml`.
- `shared/domain/` holds pure decisions and imports the standard library only; an outside read that fails
  logs and writes nothing rather than refusing work that already happened.

## Cross-Story Dependencies

- 6.1's release report and 6.2's issue watch both extend the `loop` GitHub watch and the record store that
  Story 3.7 and Story 5.9 built.
- 6.2's fix Story reuses the PO's Plan PR path (3.5) and the merge path (5.7, 5.10).
- 6.3's Retro PR feeds 6.4's Epic restart, and its previous-unit lookup reads `factory-plan.yaml` order.
- 6.5's look-ahead runs inside the claim of 4.2 and rings the PO for the plan that 3.2 and 3.3 write; the
  new unit's `approved_by:` line is the one 5.10 checks.
- 6.6 reads the `blueprint_refs` hashes that 3.1 and the Blueprint Change PR path (3.7) maintain.
