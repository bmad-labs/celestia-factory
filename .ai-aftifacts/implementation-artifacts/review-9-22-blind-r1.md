# Story 9.22 blind hunter review, round 1

Range: `37b5ebaf...b961fdbf` on `story/9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read`.
Read at `b961fdbf`. Diff: 46832 bytes (46.8 kB).

Finding floor: sqrt(46.8) = 6.84; + 1 = 7.84; floor = 7; min(7, 10) = **7**.
Found 13: 1 high, 2 medium, 10 low.

Method: read the diff, the three ACs (`epics.md:2741-2756` at `b961fdbf`), the spec, `plan-9-22.md`,
probe 5 (`probe-report-2026-12-08-epic-9-followup.md:334-425`), `report-9-22.md`,
`designs/02-factory-records/P_BUILD_RESULT.schema.json:44-47`, `shared-domain.md:67`, D31, and the code at
`b961fdbf` around each changed edge. Probes ran in `$TMPDIR/celestia-review-blind-9-22/` against an own copy
(`git archive b961fdbf`). Targeted suites: 237 passed. Installer: 37 pass. No VM, no `tests/uat/` edit, no
planning edit, nothing left running.

## Findings

### High

#### H1. The sender notice's request id embeds the raw address, so a plausible unmatched address loses the notice and the ring

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:143`

```python
            f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}",
```

The envelope schema is strict for writers: `runtime/celestia/shared/files/repositories/schemas/06-data-modeling/_common.schema.json:47-52`

```json
    "requestId": { "type": "string", "minLength": 8, "maxLength": 128,
      "pattern": "^[A-Za-z0-9:._/-]+$" }
```

`request.to` is free text from the hook. It is not a display name that resolved, so it can hold anything.
A display name in this project holds a space: `runtime/config/term-sets/teyvat.toml:16`
`delivery-manager = { name = "Domain Keeper", ... }`, and a Lab member name is
`f"{lab_name} {lab_number} {title}"` (`shared/domain/entities/config.py:181`). So a one-character typo of
"Domain Keeper", or the same name with a trailing space, contains a space. An address over 54 characters
(`delivery-manager`) or 61 (`lab-1-dev`) also breaks `maxLength`.

Probe against the code at `b961fdbf`, `JsonlRecordRepository` + `JsonschemaValidator`, two rounds:

```text
ADDRESS='Domain  Keeper' -> inbox.item request_id: '...:Domain  Keeper' does not match '^[A-Za-z0-9:._/-]+$'
ADDRESS='the domain keeper please' -> inbox.item request_id: '...:the domain keeper please' does not match ...
ADDRESS='uds:/Users/admin/.celestia/bmad-labs-celestia-factory-test/inbox/48211.sock' -> is too long
ADDRESS='lab-1-dev ' -> does not match
ADDRESS='@lab-1-dev' -> does not match
```

What is wrong: `RecordSentMessageUseCase.execute` raises `FactoryError` at `:149`, so `_ring_sender` writes no
notice and no wake. The health problem is written at `:132` before the raise, so `celestia status` still
shows it. The hook is report-only and catches the fault
(`runtime/celestia/modules/guarding/usecases/report_message_sent_usecase.py:36-38`):

```python
        except FactoryError as error:
            logger.warning("the SendMessage report was not delivered: %s", error.message)
            return HookDecisionResponse.allow()
```

So the sender sees nothing, a warning is the only log, and the one ring AC 2 asks for never happens. A
retry with the same address fails again, because the same request id is rebuilt. This is the story's own
case (a lost `SendMessage`) on a common input.

Fix: hash the address in the request id, e.g.
`f"runner:dm-recipient:{sender}:{request.session_id}:{hashlib.sha256(addressed.encode()).hexdigest()[:12]}"`.
Keep the raw address in the health message, which no schema bounds. Add a test with a multi-word name and
with the socket form, against `JsonlRecordRepository`.

### Medium

#### M1. `_ring_late` proves the PR number and throws it away, so the late ring names no PR

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:646-649`

```python
        proof = self._pr_at_head(worktree, story_id, head)
        if proof is None or not proof.present:
            return
        self._ring(story_id, lab_id, record, BuildOutcome(IN_REVIEW))
```

`_ring` reads the number only from the stored record (`:796`):

```python
        pr = record.fields.get("pr")
        if isinstance(pr, int):
            text = f"{text} at PR #{pr}"
```

`_ring_late` holds `proof.number` and drops it. A record written `in-review` before this story has no
`pr` (that is why `_ring_late` exists: `test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head`,
`test_read_build_result_usecase.py:1254`), so a court upgraded from the previous version keeps
`run.build-result` without `pr` and writes a DM item that ends `in-review`.

Probe (own copy, same case as the test above): `summary == 'Story 4-5 build result: in-review'`,
`assert ... == 'Story 4-5 build result: in-review at PR #42'` fails. AC 1 says the record holds `pr` and the
item names `PR #<n>`.

Fix: `_ring` must use the outcome it is given: `pr = outcome.pr if outcome.pr is not None else record.fields.get("pr")`,
and `_ring_late` must pass `BuildOutcome(IN_REVIEW, pr=proof.number)`. If the record must hold the number
(AC 1 says it does), write a corrected record or state that the upgrade path keeps no `pr`.

#### M2. An existing Blueprint PR is returned before the assign, so a retried N7 open stays unassigned

`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py:100-102`

```python
        existing = self._github.find_pr(request.branch)
        if existing is not None:
            return PullRequestPresenter(existing.number, existing.url, base)
```

AC 3 (`epics.md:2755-2756`) reads: "Given a PR from a `blueprint/` branch to `main`, opened by any Role /
Then it is assigned to the User's `user_github_login`". `find_pr` returns any open PR on the branch
(`shared/api/impl/github_gh_api.py:100-104`). N7's #157 was opened by the code before this story, with
`assignees=[]`. A second `pr open` with the same request id, or any Role's retry after the first open
failed at the assign call, returns #157 unchanged. The plan decided this ("An existing PR ... is not
re-assigned"), but the AC states no such limit and the journey object is exactly an already-open, unassigned
PR. The report repeats the decision without naming the gap.

Fix: on the existing path, when `request.kind == BLUEPRINT`, read the PR's assignees and add the User when
empty (one PATCH, keyed idempotently), or record the exclusion in the design with `bmad-correct-course` and
name it in the report.

### Low

#### L1. An ambiguous prefix is reported as "no Agent has that display name"

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py:127-131`

```python
        reason = (
            "no session in the registry has the pid that address names"
            if pid_of_socket(addressed) is not None
            else "no Agent has that display name"
        )
```

The new rule also answers `None` for an ambiguous prefix (`lab-1-` names `lab-1-dev` and `lab-1-validator`,
`display_names.py:65-72`) and for a prefix of an `agent_id`. `registry/health.json` then tells the User and
the Delivery Manager that the name does not exist, which is false and points at the wrong repair (rename
does not help; use a longer prefix or the display name). Fix: answer which form was tried and why it
failed, e.g. "matches more than one Agent" / "matches no Agent or prefix".

#### L2. The rule resolves an empty address to the only session

`runtime/celestia/shared/domain/rules/display_names.py:65-72`

```python
    prefix = {
        session.agent_id
        for session in registered
        if session.agent_id.startswith(address)
```

`str.startswith("")` is true for every string. With exactly one registered session, `message_recipient("", ...)`
answers that Agent. Probe: `message_recipient("", {}, [one session]) == "lab-1-dev"`. Today
`RecordSentMessageRequest.from_params` refuses an empty `to` (`models/requests/record_sent_message_request.py:23-27`),
so the hook cannot reach it, but the rule is the design entry and a later caller can.

Fix: `if not address: return None` after the name lookup.

#### L3. The rule accepts a socket form the design no longer names

`runtime/celestia/shared/domain/rules/display_names.py:55-57` resolves the `uds:…/<pid>.sock` form.
`shared-domain.md:67` at `b961fdbf` lists only "a display name, an `agent_id`, a `session_id`, then a unique
prefix", and D31 (`designs/README.md:248`) says the same. The spec's Implementation Notes call it "the five
resolved forms". A reader of the design believes a socket address is a miss.

Fix: add the socket form to the `message_recipient` row (and D31) in the same change, or drop the form. A
design change goes through `bmad-correct-course`.

#### L4. The typed assignee is validated for a Blueprint PR although the code discards it

`runtime/celestia/modules/github_writes/models/requests/open_pull_request_request.py:80-88` refuses any
typed `assignee` that is not one GitHub login, before the use case overrides it for `kind == "blueprint"`
(`open_pr_usecase.py:119-123`). AC 3 says "whatever the Role typed"; a malformed value that has no effect
still answers `CF101`.

Fix: skip `_assignee` when `kind == BLUEPRINT`, or say in the request docstring that the value is checked
even when unused.

#### L5. The unmatched-address tests bypass the record schema, which hides H1

`runtime/celestia/modules/observing/usecases/test_record_sent_message_usecase.py:341-362` builds the target
with `_target` (`:55-68`), whose default is `FakeRecords`; `FakeRecords` does not validate. The one new test
that uses `JsonlRecordRepository` (`:317-339`) sends only the 17-hex value. So the socket form and a
multi-word name never meet the schema that H1 breaks.

Fix: use `JsonlRecordRepository` + `JsonschemaValidator` in the socket test and add one case per address
shape.

#### L6. The late-ring test never asserts the summary, which hides M1

`runtime/celestia/modules/delivery/usecases/test_read_build_result_usecase.py:1254-1285` asserts only the
item `ref`s and the wakes. Add `assert item.fields["summary"] == f"Story {STORY} build result: in-review at PR #42"`;
it fails today.

#### L7. `_ring_late` proves against the live branch, not the recorded branch (pre-existing, in the changed function)

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:646`
`self._pr_at_head(worktree, story_id, head)` names no `branch`. `_await_pr` passes it (`:544`), and
`test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch` (`:1700`) pins why it
matters. A claimed read whose worktree sits on a side branch can prove the wrong branch here and never
ring. The diff edited this line, so fix it in the same change.

Fix: pass the branch the record names, as `_await_pr` does.

#### L8. `isinstance(pr, int)` accepts a bool as a PR number

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py:797`
`isinstance(True, int)` is true, so a `pr: true` read from a hand-edited record prints `at PR #True`. The
schema rejects a bool at write time, so this is a guard only.

Fix: `type(pr) is int`.

#### L9. AC 2's "a unique prefix of one" is ambiguous, and no test pins the choice

`epics.md:2752` says "a display name, an `agent_id`, a `session_id` or a unique prefix of one". "One" can
read as all three. The rule resolves a prefix of an `agent_id` or a `session_id` only
(`display_names.py:65-72`), and the design row agrees. A display-name prefix (`"Domain"` for
"Domain Keeper") answers `None`; no test states that this is intended.

Fix: name the two id forms in the AC, or add the name-prefix fallback and a test for it.

#### L10. The rule's docstring promises a socket pid never falls through; a non-numeric `*.sock` does

`runtime/celestia/shared/domain/rules/display_names.py:48-49` says "An unknown socket pid also answers None
and never falls through to a prefix". `pid_of_socket("uds:/tmp/agent.sock")` is `None` (the pattern needs
`\d+`, `:21`), so the address reaches the exact and prefix branches at `:58-72`. It cannot match today, but
the guard the comment describes is not in the code.

Fix: detect the `uds:` prefix first and answer `None` when no numeric pid parses, or correct the docstring.

## Checked, no finding

- **The health problem count.** `JsonHealthProblemRepository.add` keeps one row per key
  (`shared/files/repositories/json_health_problem_repository.py:38-42`); `dm-recipient` is one key, so two
  lost messages keep one problem. The notice is per (sender, session, address), as Q2 decided.
- **The record key and a replay.** `_write` keeps
  `f"{RUNNER}:build:{story_id}:{head_sha[:12]}:{claim_id}"`; `has_result` and `append` answer the first
  record, so a second read at the same head writes no second result and no second item.
- **The proof cases.** An open PR at another SHA, a closed PR and a read fault answer `PrProof(False)` /
  `None` correctly and are covered by existing tests (`test_read_build_result_usecase.py:836-885`,
  `:975-1103`).
- **Schema parity.** `diff` between the design `P_BUILD_RESULT.schema.json` and the runtime copy exits 0;
  `pr` refs `prNumber` (`type: integer`, `minimum: 1`).
- **Layers (D18).** `display_names.py` imports the standard library and domain types only.

## Acceptance check, as read

| AC | Verdict | Why |
| --- | --- | --- |
| 1 record holds `pr`, item names `PR #<n>` | PASS on the proof path; **FAIL** on the late ring | M1 |
| 2 one `channel.message`; a miss keeps one problem and rings the sender once | **FAIL** | H1 (the notice is lost for a multi-word or long address), L1, L2 |
| 3 a Blueprint PR is assigned to the User | PASS at open; gap on an existing PR | M2 |

Not verified here: UAT `TC-9.22-01` (NOT RUN, out of scope for this lens). The full suite was not rerun
here; the five touched suites ran 237 green, the installer 37 green, and the report's gate numbers are
taken as claimed.

## Verdict

**FAIL** — 1 high, 2 medium, 10 low. AC 2 is not met on a realistic unmatched address; AC 1 fails on the
late ring; AC 3 is not repaired for a Blueprint PR that already exists.
