---
id: SPEC-factory-reliability
companions:
  - issue-map.md
  - reliability-decisions.md
  - ../../implementation-artifacts/demo-issues-2026-12-03.md
sources: []
---

> **Canonical contract.** This SPEC and the files in `companions:` are the complete, preservation-validated contract for what to build, test, and validate. Source documents listed in frontmatter are for traceability. The findings document under `companions:` carries the evidence quotes; `issue-map.md` maps each finding to the capability that fixes it; `reliability-decisions.md` holds the accepted settings and the reasoning.

# Factory court reliability

## Why

**A pain to solve.** The live court run of 2026-12-03 stalled three times and never finished a Story,
although every part of the pipeline had passed review. The Delivery Manager froze for fifteen minutes
on a shell that never exited. After a `stop`, the resumed Agents read the old shutdown notice and
refused new work. A Story was accepted as `in-review` with no PR, and the Review Lead then refused it
because the run was not at `validating`. The budget meter claims about 880 USD while the Agent panes
total about 139 USD.

The design already forbids each of these outcomes: `01-claim-and-build.puml` puts the push and the PR
before the build-result and has the runner wake the App Validator itself, `02-validate-and-review.puml`
refuses review with `CF304` until validation passes, and `AD-13` keys every meter reading by session.
So the gap is execution against a written contract, not a missing design. This spec holds the contract
that closes the gap, so the User can restart a run and trust what the screen and `status` say.

## Capabilities

- **CAP-1 Restart-safe court** (D1)
  - **intent:** The User can stop the Factory and start it again, and every Role takes new work without
    manual state repair.
  - **success:** After `stop` then `start`, no resumed Agent acts on a shutdown notice from an earlier
    run, because the notice carries the session id it was written for (`reliability-decisions.md`,
    RD-4); an inbox item handed to each Role is accepted within one clock tick. `AD-1` sends the shutdown
    and `FR-36` requires the final save, while `NFR-4` says any session can restart and continue; the
    two hold at once only when the notice ends with the run it was written for.

- **CAP-2 Step liveness** (D2)
  - **intent:** A child process an Agent started cannot pin its turn, so the court keeps moving or says
    why it cannot.
  - **success:** A child that outlives its turn by the configured limit is killed with its process group,
    the turn ends, and `status` reports exactly one health problem naming the Agent and the command.
    `AD-1` already kills leftover children at shutdown with a grace; the same supervision must cover a
    step, and `FR-34` already says no Role stays silent for more than 5 minutes.

- **CAP-3 Provable build handoff** (D4, D5)
  - **intent:** A Story reaches review only after the sequence the design fixes: the branch is pushed and
    the PR is open, the build-result names that head, the App Validator has moved the run to
    `validating`, and only then does the Review Lead start.
  - **success:** A build-result is refused unless its `head` matches an open Story PR
    (`07-sequences/01-claim-and-build.puml:92-104`); the runner wakes the App Validator itself on that
    result, as the sequence shows, without the Delivery Manager relaying it; the Review Lead's
    `reviewing` move refuses with `CF304` until CI and validation pass at that SHA
    (`07-sequences/02-validate-and-review.puml:62-71`).

- **CAP-4 One Story state order** (D5)
  - **intent:** Every Role skill accepts the same Story state sequence, so no Role refuses work another
    Role just handed it.
  - **success:** A guard test walks the order in `designs/README.md` "Status transitions" and fails for
    any entry state a Role skill names that the order does not contain, including the split between
    BMAD's Story status and the Factory's run state (`ARCHITECTURE-SPINE.md`, Consistency Conventions).

- **CAP-5 Request-bound waits** (D6)
  - **intent:** A Role that waits for another Role names the request it waits on, so a silent wait
    becomes visible.
  - **success:** A fixture where a Role declares a wait with no outbound request produces one health
    problem within a tick; a live run shows no wait without a request id, and the 5-minute ladder of
    `FR-34` measures the wait.

- **CAP-6 Install preflight** (D3)
  - **intent:** The User learns that a required skill is missing before a Role discovers it, and before
    the Run starts.
  - **success:** Removing any skill a Role skill names, including its fallback, makes `install-check` and
    `start` refuse with a `CF` code and one sentence naming the missing skill and the product path. This
    follows the existing refusal rule for a missing Blueprint document (`FR-1`) and for an empty setting
    or a wrong Claude Code version (`AD-22`).

- **CAP-7 Truthful surfaces** (D7, D8, D9)
  - **intent:** The Labs tab and the budget total show what the records hold, so the User can read the
    run from the screen.
  - **success:** The placeholder pane is killed when the first Lab Agent opens
    (`04-egress-api/tmux.md:9`); every open Lab shows one pane per Agent; a session that ends leaves its
    pane with `session ended <reason> at <time>`; destroying a Lab closes its panes
    (`reliability-decisions.md`, RD-5); and the same meter reading delivered twice leaves the spend sum
    unchanged, because `AD-13` keys every reading by session id and starts one baseline per session.

- **CAP-8 Terminal answers** (D10, D11, D12)
  - **intent:** Every command ends with one sentence that says what happened, including when it failed.
  - **success:** `stop` prints its terminal sentence, `status` reports `stopped` as a state with exit 0
    as `control.stop` already defines, `open` reports a failed view with a `CF` code and never prints a
    raw AppleScript error, and `open` opens a window when iTerm2 is closed even if a stale tmux client
    exists (`AD-1`, D26: the view is opened from the User's own session).

- **CAP-9 Obvious failures speak once** (D13, D14, D15)
  - **intent:** A health row, a queued input line, and a stop that ends a step each cost the User one
    clear sentence, not an investigation.
  - **success:** A plan merge produces no `depends_on changed from none` rows; a queued draft can be
    cancelled by a command, since `04-egress-api/tmux.md` "Draft check" makes a draft block every wake;
    and `stop` names every Agent it terminated mid-step, as `AD-1` already requires a missed save to be
    logged per Agent.

## Constraints

- A fix that needs a spine decision stops and goes through `bmad-correct-course` before any code.
- Every fix ships with a regression test that fails before the fix and passes after it.
- No new runtime dependency; `shared/domain/` keeps the standard library only (AD-18).
- No fix requires manual surgery in `FACTORY_HOME`; a command must repair the state.
- Budget and meter data are never deleted or reset to clear a guard.
- BMAD is installed into the product, never forked or patched.
- A new or changed record field carries its `P_*` schema and record schema change in the same Story
  (`02-factory-records/`); a record is never extended in code alone.
- The Labs tab has one writer, `open_view` (`04-egress-api/tmux.md:9`); no second process draws into it.
- The sequence diagrams in `07-sequences/` are the order of record: a fix that changes who calls whom
  updates its diagram in the same Story.
- Timed values are named in `reliability-decisions.md`, never hard-coded in a module.

## Non-goals

- Sandbox, permission, or TCC work: the post-MVP sandbox stays out.
- Any change to the Linklet product; the scratch repo is test material only.
- Performance, throughput, or cost reduction.
- A new visual design for the iTerm2 view; only its truthfulness changes.
- Rewriting the 2026-11 UAT records.
- Changing `factory start <blueprint path>` into a no-argument command. The intent fixes the skill
  signature (`intent.md`, C5), so the positional path stays.

## Success signal

A fresh court runs the documented demo end to end on `factory-lab` with no manual state edit: plan,
claim, build, validate, review, merge. A `stop` and `start` in the middle of that run resumes it. The
Labs tab, the Story state, and the budget total each match the records for the whole run.

## Assumptions

- The findings document is authoritative, and its quoted evidence is accurate.
- `factory-lab` stays the only test bed for these fixes.

## Open Questions

Answered from the design package, recorded here so the answer is not relitigated:

- **A PR is not recorded on the build-result, but it exists before it.** `run.build-result` carries
  `status`, `head` and `dirty` (`02-factory-records/run.build-result.md:27-30`), while
  `01-claim-and-build.puml:92-104` has the Dev push and open the PR before the Stop hook writes the
  result. D4 is a broken order, not a missing field.
- **Review is gated by the run state, not by a PR field.** `02-validate-and-review.puml:62-71` refuses
  `reviewing` with `CF304` until CI and validation pass at that SHA.
- **The runner wakes the App Validator itself.** `01-claim-and-build.puml:108` does it from the
  build-result. The Delivery Manager relaying that request at 09:00 was the defect, not the design.
- **The Labs tab belongs to the transport.** `open_view` makes the window with a placeholder pane, and
  the first Lab Agent kills that pane (`04-egress-api/tmux.md:9`).
- **A positional blueprint path is the intended interface.** `intent.md`, C5 and the `factory start
  <blueprint path>` signature in `designs/README.md`. D16 is dropped from scope.

No question remains open. The four decisions are recorded in `reliability-decisions.md`:

- A shutdown notice is scoped to its session id (RD-4).
- The step watchdog and its keys are fixed (RD-1).
- An ended session keeps its pane with one end line; a destroyed Lab closes its panes (RD-5).
- A stuck draft is cleared by `celestia hold <agent> --clear-draft` (RD-2).
