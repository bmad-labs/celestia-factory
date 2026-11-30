# Story 8.3 UAT run, 2026-11-29-07

**VM**: `factory-lab`, booted headless (`tart-box start` before this session). Every command ran in the guest
through `zsh -lic`. Host was never the test bed.
**Guest checkout**: `/Users/admin/celestia-factory` (`PROJECT_ROOT`).
**Product repo**: `/Users/admin/uat/celestia-factory-test` (`PRODUCT_ROOT`), on `staging` = `97d4513`,
`origin/main` = `af4291f`, no `bmad-spec` skill, PO skill carries Story 8.3 order (count 1 at HEAD and at
`origin/staging`). `FACTORY_HOME` = `~/.celestia/bmad-labs-celestia-factory-test`.

| Case | Verdict |
| --- | --- |
| TC-8.3-01 The question names the spec path and the `bmad-spec` source | **NOT RUN** |
| TC-8.3-02 The approved head already holds `SPEC.md` | **NOT RUN** |
| TC-8.3-03 An unwritable `path` is refused `CF101`, and no PR opens | **PASS** (second attempt; first attempt hit a stale runner, see below) |

---

## TC-8.3-01 — NOT RUN

**Why.** The PO answered the typed line `Plan the Blueprint.` in its own pane, but it asked no question.
The case halts on its own observation step (`grep -q '?$'` on the pane), which never matched inside the
600 s wait; the run was already 648 s past `start`, inside the 12-minute bound.

Timeline (UTC): `start` 09:15:06, PO `idle` 09:15:52, line typed 09:15:52, question wait expired
09:25:54. `tc-8301-pane.txt` and `tc-8301-question.txt` hold the full text.

**Cause (precondition, not product).** `staging` already holds an approved, merged plan: PR #19
(`plan/spec-linklet`, MERGED 06:45:20Z) put `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`
with one unit `spec-linklet`, `path: .ai-aftifacts/specs/spec-linklet/SPEC.md`, `stories` for 9 Stories.
The PO read it, so there is nothing to plan and the ring (last Story of the unit claimed) has not rung.
The case's Given, a Blueprint with a unit still to plan, is therefore not met on this product repo.

**Quote of the read-back's spec section (verbatim, last assistant texts):**

> The plan for `spec-linklet` has already merged. I'll check it against the whole Blueprint before deciding
> whether anything is left to plan.
>
> The Blueprint hasn't changed since PR #19. I'll check how far the Labs have got so I can report where the
> build stands.
>
> The Blueprint is already planned, so there is nothing new to plan and I opened no Plan PR. The plan is the
> `spec-linklet` work unit, which merged in PR #19 with your approval recorded.

**Does it name the unit `path` and the `bmad-spec` source before the question?** No. It names the unit id
`spec-linklet`, not its `path`: `grep -c '\.ai-aftifacts/specs/spec-linklet/SPEC\.md'` = 0. It says nothing
about `bmad-spec`: `grep -c 'bmad-spec'` = 0. It asks no question: `grep -c '?$'` = 0.

**Assertions, as observed over the transcript** (`tc-8301-checks.txt`, the case's own script):

| Assertion | Expected | Observed |
| --- | --- | --- |
| `names-spec-path` | True | **False** (no spec `path` in the text) |
| `names-bmad-source` | True | **False** (no `bmad-spec`, no "not installed") |
| `no-plan-pr` | True | **True** (no new `plan/` PR after baseline) |
| `checks-ok` | True | **False** (the two above) |

Verdict is NOT RUN, not FAIL: the PO never reached the state the assertion measures. A run needs a product
repo whose Blueprint has an unplanned requirement.

Preconditions: VM running yes; PO skill count at HEAD `1`, at `origin/staging` `1`; no
`.claude/skills/bmad-spec` yes; no `decisions.jsonl` after the court reset yes. `tc-8301-prs-before.json`
was first written empty because `gh` ran from `$HOME` (no repo); it was re-recorded from `$PRODUCT_ROOT`
at 09:26 and the check script was re-run over the same transcript. No Plan PR was opened at any time.

## TC-8.3-02 — NOT RUN

Precondition 1 fails (`tc-8301-checks.txt` prints `checks-ok False`): there is no question to answer.
Nothing was typed into the PO's pane, no `split` record exists, and this case's five assertions
(`spec-at-head`, `record-at-head`, `no-later-commit`, `still-open`, `checks-ok`) were never observed.

## TC-8.3-03 — PASS

**Attempt 1 (09:26:55) — invalid environment, kept as `evidence/attempt1-stale-runner/`.** The call
answered `CF000 Done` and opened PR #22, exit `0`. Cause: the CLI shim pointed at the deployed runtime
`runtime/5a5d07b2…`, but the CLI is a thin client and the **runner** was
`runtime/512213f…`, whose `open_pr_usecase.py` has no `_refuse_unwritable_paths` (`grep -c` = 0). The
launchd plist `dev.celestia.bmad-labs-celestia-factory-test.runner.plist` (written 09:15:06) pinned that
stale tree while `registry/runtime.json` named `5a5d07b2…`.

**Repair (outside `runtime/`, no product or case file touched).** PR #22 closed, branch
`plan/uat-bad-path` deleted locally and on the remote, then the plist `ProgramArguments` path changed from
`runtime/512213f…` to `runtime/5a5d07b2…`, `launchctl unload` + `load`. New runner `21175` serves
`5a5d07b2…`, whose usecase refuses the path.

**Attempt 2 (09:29:32).** Fixture head `5add71f`, request `po:pr:uat-bad-path`, run from the PO's own pane
(`! sh …/tc-8303-open.sh`). Answer, verbatim from `tc-8303-answer.json`:

```json
{"status": "invalid", "code": "CF101", "message": "`src/uat-spec.md` is not a Plan path, and work unit spec-uat-bad-path names it; a Plan PR carries only `.ai-aftifacts/specs/**`, `epics.md`, the plan index, `sprint-status.yaml` and an epic context. Correct the plan and open the PR again"}
```

Exit code `2`.

| Assertion | Expected | Observed |
| --- | --- | --- |
| `cf101` | True | **True** (`"code": "CF101"`) |
| `names-path` | True | **True** (message names `src/uat-spec.md`) |
| `no-pr` | True | **True** (no new PR for `plan/uat-bad-path`; `tc-8303-prs.json` holds only attempt 1's #22, `CLOSED`) |
| `exit-2` | True | **True** (`tc-8303-exit.txt` = `2`) |
| `checks-ok` | True | **True** |

**Was a PR created?** No. Attempt 1 created PR #22 (stale runner); it was closed before the retry.
Attempt 2 created none.

**Precondition note.** This case's precondition 1 asks for TC-8.3-02 PASS and it did not run. The subject
of this case, the unwritable-path refusal on a pushed plan branch, does not depend on the PO's answer, so
it was run in the same court. The court was running, `work/po` was clean, and no
`plan/uat-bad-path` branch existed.

---

## State left

- Court stopped: `celestia stop`, tmux session `factory` gone, launchd runner job unloaded, no
  `runner_app.py` process.
- State worktree removed, branch `factory/state` deleted, `work/`, `logs/`, `spool/`, registry runtime
  files removed as the case's cleanup lists. `registry/runtime.json` kept.
- `plan/uat-bad-path` deleted locally and on the remote; PR #22 CLOSED.
- Plan PR #19 (merged) and open PRs #17, #14, #11, #9 untouched, as TC-8.3-02 asks.
- **Host-side change to keep:** the launchd plist now pins `runtime/5a5d07b2…`, the deployed tree. It
  pinned the stale `512213f…` tree when this session started, which is why `start` served a runner without
  the Story 8.3 check. Backup of the old plist: `/tmp/runner.plist.bak` in the guest.
- `work/po` ended on a local `staging` branch at `origin/staging`; it was on a detached HEAD before
  attempt 1 (`tc-8303-previous-branch.txt` = `HEAD`, so the case's switch-back was a no-op).

## Evidence index

| File | Holds |
| --- | --- |
| `tc-8301-start.txt` | `celestia start` output |
| `tc-8301-pane.txt` | PO pane, 200 lines at the end of the question wait |
| `tc-8301-question.txt` | PO transcript text for the run's session |
| `tc-8301-prs-before.json`, `tc-8301-prs.json` | Plan PR list before and after |
| `tc-8301-checks.txt`, `tc-8301-skill-count.txt` | Assertion verdicts, PO skill count |
| `tc-8302-*` | absent: the case never ran |
| `tc-8303-request.json`, `tc-8303-open.sh`, `tc-8303-head.txt` | Fixture request, script, branch head |
| `tc-8303-answer.json`, `tc-8303-exit.txt`, `tc-8303-pane.txt` | CLI answer, exit code, PO pane |
| `tc-8303-prs-before.json`, `tc-8303-prs.json`, `tc-8303-checks.txt` | PR baseline, PR list, verdicts |
| `attempt1-stale-runner/` | Attempt 1 answer (`CF000`, PR #22), checks, head, runner `ps`, stale refusal count |
