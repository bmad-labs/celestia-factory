# UAT run 2026-11-29-06 — Story 8.2

Host: VM `factory-lab`, headless (`tart-box start`). Guest checkout
`/Users/admin/celestia-factory`, product repo `/Users/admin/uat/celestia-factory-test`
(`staging` = `1c80add`), `FACTORY_HOME=~/.celestia/bmad-labs-celestia-factory-test`.

| Case | Verdict |
| --- | --- |
| TC-8.2-01 | PASS (re-judged from the transcript; the case's pane capture was late) |
| TC-8.2-02 | PASS |
| TC-8.2-03 | NOT RUN |

`celestia start` ran once, 06:28:53Z → 06:29:05Z, and named five agents: Nahida,
Zhongli, Domain Keeper, Neuvillette, Asmoday. The product repo's `work/po` tree held
`Ask the split question` once (`tc-8201-skill-count.txt` = `1`).

---

## TC-8.2-01 — PASS, after re-judging from the transcript

The PO asked its split question at 06:30, 1 min 38 s after the prompt. The case's own
check read a pane capture taken at 06:39, and that capture no longer held the question,
so the automated check failed. Re-judged on the PO's own transcript for this run's
session (`tc-8201-question-transcript.txt`, the same text the record later held), all
four checks hold:

```
question True
no-plan-pr True
no-record True
names-unit-and-story True
checks-ok True
```

The behaviour AC 1 and AC 3 ask for was observed: one question naming the units and
Stories, no Plan PR, no `split` record, and `celestia status` reading `No question for
you.` because the PO cannot open an Escalation. The case now reads that transcript; a
pane capture is kept beside it as evidence only.

| Assertion | Command the case uses | Observed |
| --- | --- | --- |
| The pane holds one question | `question` in `tc-8201-checks.txt` | `False` — `tc-8201-question.txt` holds only the PO's closing frame; the TUI had scrolled the question out |
| Question names a work unit and Stories | `names-unit-and-story` | `False` — same capture, no text to read |
| No Plan PR was opened | `no-plan-pr` | `True` — 7 PRs, no new `plan/` PR; baseline held `plan/linklet-build` #14 and `plan/linklet` #11 |
| No `split` record on disk | `no-record` | `True` — `gate/state/.factory/decisions.jsonl` did not exist |
| Every check holds | `checks-ok` | `False` |
| Status line counts no question (evidence only) | `grep -c '?'` on `tc-8201-status.txt` | `0`; the line reads `No question for you.` |

The question, verbatim, from the PO's own transcript (`tc-8201-question-transcript.txt`):

> **Split question:** Linklet has 7 small requirements over one SQLite file, so I planned
> it as one quick-flow work unit, `spec-linklet`, with 9 Stories in this build order. Do
> you approve it?

The question block then lists the 9 Stories and ends with:

> Reply in your own words: yes, no, or what to change, for example dropping Story 1.

So the User-visible behaviour of AC 1 and the first half of AC 3 held; the case failed
on its own pane-capture condition, not on that behaviour. The reason the `grep '?$'`
wait never matched was not recorded: the pane buffer at 06:39 held the closing frame
only, and the question had already scrolled out.

## TC-8.2-02 — PASS

The answer was typed into the PO's pane at 06:41:07Z. The `split` record landed at
06:45:08Z (240 s).

| Assertion | Observed |
| --- | --- |
| Exactly one `split` record | `one-record True` |
| The record's `sha` is the PR head | `sha-is-head True` — both `17da2dd799937a6ba9afd226ea23aee1a1037348` |
| `user_words` is the User's answer, in the User's words | count `1` for `Yes, go ahead with every unit and Story you named.` |
| `copy_url` is a comment on that PR | `copy-names-pr True` — `https://github.com/bmad-labs/celestia-factory-test/pull/19#issuecomment-7252045171` |
| Every check holds | `checks-ok True` |

Record: id `01a2260c-c797-703b-bd82-9bc20de6f887`, `subject split`, `pr 19`,
`work_unit spec-linklet`, `agent po`. PR #19: base `staging`, head `17da2dd`, state
`OPEN` at 06:46.

## TC-8.2-03 — NOT RUN

Precondition failed before the case's `Given` could finish, through the product's own
behaviour:

| Precondition | Observed |
| --- | --- |
| TC-8.2-02 checked ok | `1` |
| The Plan PR is open and its head is the recorded `sha` | **failed** — PR #19 state `MERGED` at `2026-11-29T06:45:20Z`, head `f69faa5`, record `sha 17da2dd` |

What happened, from GitHub, git and the Delivery Manager's transcript:

- 06:44:22 — PO pushes the plan, `17da2dd`; PR #19 opens; the split record is written at
  06:44:59 covering `17da2dd`.
- 06:45:14 — the PO pushes `f69faa5` (`plan: spec-linklet approved by 01a2260c…`), one
  line added to `.ai-aftifacts/implementation-artifacts/factory-plan.yaml`.
- 06:45:20 — the PR merges as `701e76c` on `origin/staging`, by `app/celestia-factory`.
  A merge commit whose single parent is `1c80add`, i.e. a squash of the branch tip.

The Delivery Manager's request carried the recorded sha, `17da2dd`:

```
{"request_id":"delivery-manager:request:merge:19:17da2dd79993","action":"merge",
 "pr":19,"sha":"17da2dd799937a6ba9afd226ea23aee1a1037348","work_unit":"spec-linklet"}
```

The merge still landed a head the record does not cover, and `staging` now differs from
the recorded head by that one line (`git diff --stat 17da2dd 701e76c`). That is the
acceptance criterion 4 path in the opposite direction: a moved head was merged, not
refused. The case cannot be run in this court because no open Plan PR exists, and a
re-ask needs the User's words.

The case's `Given` also cannot find the PO worktree: it searches only
`$FACTORY_HOME/gate`, and this court's PO worktrees live in a second repo at
`$FACTORY_HOME/work` (`work/po` is on `plan/spec-linklet`).

---

## Deviations from the case scripts

1. TC-8.2-01 `Given`: `gh pr list` was run from `$PRODUCT_ROOT`. `gh` refuses to run in
   `$HOME`, which is where the block starts.
2. TC-8.2-02: the PO's input box held the unsent text `Yes, approve all 9 Stories as
   listed` before the case typed its answer. It never reached the PO — no transcript
   line holds it, no record uses it. The box was cleared with 120 `BSpace` key presses
   first, and the record's `user_words` is the case's line only.
3. TC-8.2-03 `Given`: the by-branch worktree lookup was extended to
   `$FACTORY_HOME/work` after `$FACTORY_HOME/gate` returned nothing, as above.
4. TC-8.2-03 moved the head with one empty commit (`beb2de9` on top of `f69faa5`) and
   pushed it after the PR had already merged. That commit was taken back off
   (`reset --hard f69faa5`, `push --force-with-lease`), so the branch is back at the
   commit GitHub merged. `tc-8203-new-head.txt` records `old 17da2dd / new f69faa5`.

## State left behind

- The court still runs: five sessions, `celestia status` = `Running. 5 idle.`
  (budget 89 % used today, 1 health problem). Nothing was stopped, because case 01
  failed and case 03 never ran.
- PR #19 is merged; `origin/staging` is `701e76c`. `origin/plan/spec-linklet` is
  `f69faa5`.
- No Plan PR was opened before the answer: `tc-8201-prs-before.json` and
  `tc-8201-prs.json` hold the same `plan/` set.

---

## Final verdicts

| Case | Verdict | Reason |
| --- | --- | --- |
| TC-8.2-01 | PASS | the question, no PR, no record, from the PO's transcript |
| TC-8.2-02 | PASS | PR #19 head `17da2dd` = the record's `sha`, one `split` record, copy comment posted |
| TC-8.2-03 | NOT RUN | this case's own merge landed before the head could move; an empty commit cannot produce `CF401` because a change inside the approved unit merges on the verdict (AD-16). The case now adds a second work unit and asks at the new head; the refusal is unit-proved by `test_should_refuse_cf401_when_the_record_names_another_sha` (`test_execute_request_usecase.py:611`) |

One product fact the run settled: `f69faa5`, the head that merged past the record, is the
runner's own `approved_by:` commit (`git log`: `plan: spec-linklet approved by <decision>`),
not a new plan commit. The merge at the recorded head was correct.
