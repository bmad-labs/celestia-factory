# Review — Edge Cases Hunter, Story 9.17, round 1

Diff `0c336f02...13325e9e` on `feat/epic-9-reliability` (the Story-only range; `e493a073` also carries
Story 9.15), read at `13325e9e`. Lens: list the reachable paths that lack handling. No edits. One probe
ran in `/tmp/s917probe` and was removed.

Context read: `spec-9-17`, `plan-9-17.md`, `report-builder-9-17.md`,
`sprint-change-proposal-2026-12-07-9-17-board-escalation-docs`, `epics.md:2592-2622`, AD-14 Progress
Board line, `designs/README.md` (AD-16 Silver), `modules.md:226`, `github.md` board rows,
`escalation.opened` record text, the runtime schema copies, `factory-plan.schema.json:122-133`.

## Verdict

FAIL. No high. Six medium, six low. The medium findings split into three that leave the R22 defect
reachable (stale superseded issues, a non-atomic supersede, a re-grade at an old SHA), one opener-rule
bypass, one User-closed issue the watch never ends, and one plan-value format that still raises a false
Silver. The AC 2 merge test seeds both legacy records on **one** issue, so it cannot fail the stale-issue
case.

## What was checked

- Every hunk of the 45 Story files, every call site of `is_watched`, `open_silver_escalations`,
  `_escalate_silver`, `_close_silver_escalations`, `_close_merged_silver`, `board_owner_of`,
  `board_acquire`, `_comment_issue`, `_flag_records`, `_licence`.
- **Probe A** (`/tmp/s917probe`, removed): `dependency_flags` + `risk_flags` + `escalation_context` with
  `pyproject.toml` and `uv.lock` each adding `ruff==0.17.3` and `mypy==1.19.0`, against four plan
  `dependencies` spellings. Observed: bare names silence both packages; `("ruff==0.17.3",)` and
  `("ruff 0.17.3",)` still raise both `unplanned-dependency` flags; two manifests give four blocks, each
  package named and recommended twice.
- Corner list results are in "Other". The four gates were not re-run; the builder reports 7048 passed.
  UAT `TC-9.17-01` is NOT RUN (leader-owned).

## Findings

### 1. [medium] Superseded Silver issues stay open forever; the R22 symptom survives the legacy shape

- **Changed surface:** `execute_request_usecase.py:620-632` closes the earlier **record** only
  (`closed_record(..., "superseded by <sha12>")`); it never calls `close_issue`. The only close paths,
  `_close_silver_escalations` (`:1430`) and `_close_merged_silver`
  (`watch_github_usecase.py:211`), iterate `open_silver_escalations`, which filters `is_watched`
  (`shared/domain/rules/escalation.py:115-123`) — a superseded record is `CLOSED` and is excluded.
- **Trigger:** the scratch-repo legacy shape (R22: #84, #89, #90 on three distinct issues). The next
  Silver grade closes the #84/#89 records, comments the new question on #90, and no later path ever
  calls `close_issue(84|89)`. On merge or PR close only #90 closes.
- **Consequence:** after the merge the earlier issues stay open, exactly the R22 line
  ("the earlier issues stayed open after the merge"), and a User who answers one of them answers into a
  void: the record is closed, so `_watch_escalations` (`:160-162`) never reads that issue. AC 2's
  literal "closes that issue" holds for the reused issue, but the Story's stated goal does not.
- **Demonstration:** `test_should_close_every_silver_escalation_of_the_pr_when_it_merges`
  (`test_execute_request_usecase.py:4347-4379`) seeds **both** legacy records with `"issue": 77`, so
  `github.closed == [77, 77]` passes on the one-issue shape and cannot fail this case.
- **Disposition:** `patch`. On supersede, close the issue too (`gh issue close` is idempotent), or on
  merge/PR close also scan the PR's silver records closed with outcome `superseded by …` and close their
  issues. Seed the merge test with two distinct issues.

### 2. [medium] The runner closes a Silver Escalation an Agent opened, bypassing the opener rule

- **Changed surface:** `open_silver_escalations` filters kind, PR and `is_watched`; it never reads
  `escalation.opener`. `_close_silver_escalations` (`:1423-1445`) and `_close_merged_silver`
  (`watch_github_usecase.py:185-226`) therefore close any Agent-opened `silver-review` record with
  `agent=RUNNER`. The `_close_silver_escalations` docstring says "The runner opened these questions,
  so the runner closes them", which the filter does not enforce.
- **Trigger:** a DM / Review Lead / Operations Director opens `escalation_kind: silver-review` through
  `agent.escalation.open`. The ingress schema allows the kind for any of the three roles
  (`agent_command_catalog.py:681,725`; `_api.json:2074-2147`), and `from_params`
  (`open_escalation_request.py:40`) takes it unconditionally.
- **Consequence:** the runner closes another Agent's open question on merge; the opener's later
  `CloseEscalationUseCase` call meets a closed record, and the DM loses its escalation mid-answer. This
  contradicts `close_escalation_usecase.py:63` and the AD "the opener acts on the answer".
- **Disposition:** `patch`. Filter `escalation.opener == RUNNER` in the close paths (the rule docstring
  already says "the Escalation the User can still answer" only), or have the runner ask the opener.

### 3. [medium] Supersede is close-then-open with no rollback; a failed open retry opens a second issue

- **Changed surface:** `_escalate_silver` appends the earlier `escalation.closed` records
  (`execute_request_usecase.py:620-632`) **before** `self._bus.execute(OpenEscalationCommand(...))`
  (`:634-653`). The log append is durable; the command is not in the same unit.
- **Trigger:** the comment or record write inside `OpenEscalationUseCase` raises (`gh` fault, a schema
  rejection). The earlier record is already closed.
- **Consequence:** the PR is left with **no open** Silver escalation, so the watch does not poll the
  issue; the DM's retry recomputes `earlier = ()`, passes `issue=None`, and `_open_issue` creates a
  **new** issue (`open_escalation_usecase.py:68-72`). The old issue stays open too: two questions on
  one PR, the pre-Story defect reproduced. On a crash between the close and the open of the *same*
  SHA the retry hits the same path (the old request id has no record and `find_issue` has no issue).
- **Disposition:** `patch`. Open first (the command is idempotent by `outside_action_key`), then close
  the earlier records; or write the close records only after the new record exists.

### 4. [medium] An issue the User closes by hand is never read as closed; the Escalation stays watched

- **Changed surface:** `_watch_escalations` (`watch_github_usecase.py:143-183`) calls
  `issue_comments` only; nothing reads the issue's state, and `is_watched`
  (`shared/domain/entities/escalation.py:84-86`) is record-only. The only closers are
  `CloseEscalationUseCase` and the Silver paths.
- **Trigger:** the User closes the escalation issue on GitHub (allowed, and the natural act when they
  are done) without an Agent running `celestia escalation close`.
- **Consequence:** the record stays `OPEN`/`ANSWERED`, so the loop reads the closed issue every tick
  forever, `apply_escalation_deadlines_usecase.py:40` may still use the default on an open one, and
  `celestia status` keeps counting it. A Silver re-grade also comments the new question onto the closed
  issue (`open_escalation_usecase._comment_issue`, `:101-119`), where it is invisible in the open list.
- **Disposition:** `patch`. Read `gh issue view --json state` in the same call (or a cheap state field),
  and on `CLOSED` write `escalation.closed` for the runner-owned record or a health note for an
  Agent-owned one; skip a supersede comment onto a closed issue.

### 5. [medium] A plan `dependencies` entry with a version never silences its package

- **Changed surface:** `skills/factory-po/SKILL.md:153-159` tells the PO to list packages "as each
  manifest names them" and "as its manifest names it". A manifest names `ruff==0.17.3`.
  `dependency_flags` (`risk_flags.py:101`) compares `_package_name(name)` (`:152-157`), which folds case
  and `-`/`_` but does not strip a version specifier.
- **Trigger:** the PO writes `ruff==0.17.3` or `ruff 0.17.3` (both are the manifest's own text) in the
  Story's `dependencies`.
- **Consequence (probe A):** `dependency_flags(..., ("ruff==0.17.3",))` still returns
  `unplanned-dependency at pyproject.toml: ruff 0.17.3`; the story is Silver on a package the plan
  names. AC 3's PO half is textually met and its purpose is not, so the fix lands as a false Silver the
  next time a PO follows the new rule literally.
- **Disposition:** `patch`. Say "the package name alone, without a version" in the skill, and/or
  normalise a planned entry through `_REQUIREMENT`/`_package_name` before the comparison. Add the
  versioned-entry case to `test_risk_flags.py`.

### 6. [medium] Re-grading at a SHA whose Silver escalation was superseded reuses the closed record

- **Changed surface:** `_escalate_silver` closes every open record at another SHA
  (`execute_request_usecase.py:620-632`), then sends request id
  `runner:grade-escalation:<pr>:<sha12>` (`:638`). `OpenEscalationUseCase.execute`
  (`open_escalation_usecase.py:59-61`) returns `_answer_again` for that id without checking the
  record's status (`:121-136`).
- **Trigger:** the PR head returns to an earlier graded SHA (force-push back after a revert) and the
  DM grades again. The old `escalation.opened` for that SHA is already `CLOSED`.
- **Consequence:** `_escalate_silver` closes the only open record (the newer SHA), then `_answer_again`
  answers the closed old record. No new open record is written, so nothing watches the issue and the
  merge path has nothing to close: the question is lost and the issue stays open.
- **Disposition:** `patch`. In `_answer_again`, when the record found is `CLOSED`, open a fresh record
  (new request id, e.g. keyed by a sequence) or refuse with a clear `CF` code; do not treat a closed
  record as the answer.

### 7. [low] Two manifests that add the same package name it twice and recommend it twice

- **Changed surface:** `dependency_flags` emits one flag per `(path, package)`; `risk_flags`
  (`risk_flags.py:203-210`) dedupes by `(flag, path, subject)`; `escalation_context`
  (`silver_review.py:115-136`) renders one block per flag with no cross-path grouping.
- **Trigger (probe A):** `pyproject.toml` and `uv.lock` both add the same two packages.
- **Consequence:** four blocks and four recommendations, the same package named twice ("Approve if ruff
  0.17.3 …" twice). AC 3 holds ("each package is named") but the ask a 30-second read is meant for is
  duplicated, and the User is asked to approve one package twice.
- **Disposition:** `patch` (small). Group dependency flags by subject for the text, or name the package
  once and list its paths.

### 8. [low] A corrected (edited) answer never reaches an Agent

- **Changed surface:** `IssueComment` (`github_objects.py:146-157`) holds `created_at` only;
  `issue_comments` reads `createdAt` (`github_gh_api.py:181-192`); `reply_item`
  (`github_watch.py:186-200`) keys the item on `comment.id`, and `_append_item`
  (`watch_github_usecase.py:413-425`) suppresses a second item for the same id. The docstring calls the
  edit "no new item either".
- **Trigger:** the User edits their answer from `1` to `2` after the loop read it.
- **Consequence:** the item's `text` is the first words; the `ref` opens the current text, but the Agent
  acts on `text`. A corrected answer is silently dropped, which is a form of the "answer into a void"
  the Story targets.
- **Disposition:** `patch` (low). Re-read the body when `created_at` is at/after the cursor and write a
  `user-reply` keyed by `(comment id, edited)`; or record that only comments count as answers and say
  so in the skill.

### 9. [low] `grade.pr.risk_flags` under-reports a multi-package flag set

- **Changed surface:** `_flag_records` (`execute_request_usecase.py:2329-2343`) writes one row per
  distinct `(flag, path)`. Three new packages on one manifest write **one** row.
- **Trigger:** any PR that adds two or more packages in one manifest.
- **Consequence:** the `grade.pr` record's flag list no longer matches the grade it names; a reader or
  an audit of the records sees 1 of 3. The Silver text and the Escalation still name each package (the
  report records this as a deviation), so nothing downstream breaks today.
- **Disposition:** `accept` for the MVP as the report states; note it in the record's description so a
  reader is not surprised.

### 10. [low] The board-owner loader test pins `None` while claiming the login default

- **Changed surface:** `test_load_config.py:228-237`
  `test_should_default_board_owner_to_the_user_login_when_the_key_is_absent` asserts
  `config.factory.board_owner is None`; the resolution to the login lives in `board_owner_of` and in
  `test_board.py`.
- **Trigger:** a later change that makes `_factory_settings` return `""` or drops the default leaves the
  test green.
- **Consequence:** false confidence in the AC 5 loader half; the name claims a behaviour it does not
  exercise. The rule test does cover the resolution.
- **Disposition:** `patch` (low). Rename to `…_when_the_key_is_absent_the_rule_answers_the_login`, or
  assert `board_owner_of(config.factory.board_owner, login) == login`.

### 11. [low] Three skills carry a double full stop

- **Changed surface:** `skills/factory-delivery-manager/SKILL.md:543`,
  `skills/factory-operations-director/SKILL.md:123`, `skills/factory-review-lead/SKILL.md:186`:
  `… merged or closed..`.
- **Trigger:** none; a copy edit.
- **Consequence:** the AC 4 sentence is present in all three; the typo is cosmetic and ships to every
  installed product.
- **Disposition:** `patch`.

### 12. [low] A merge with no board logs a false "cache holds no item" warning

- **Changed surface:** `_board_merged` (`execute_request_usecase.py:1447-1470`) runs for every merge;
  at `board_project_number = 0`, `_cached_board` answers `None` and `:1458` logs "the board cache holds
  no item; the merge continues".
- **Trigger:** any merge on a product running without a board.
- **Consequence:** a warning that reads as a board fault on every merge, when the config says no board.
  Harmless, but it is exactly the signal a health reader chases.
- **Disposition:** `patch` (low). Return before the log when the number is `0`, as `_board_status` does.

## Claim check

- **`report-builder-9-17.md`, T5 "one Silver Escalation per PR, on one issue":** holds on the happy path
  (comment on the newest issue, earlier records closed). Falsified as a guarantee by finding 1 (legacy
  distinct issues stay open), finding 3 (a failed open leaves none, a retry opens a new issue) and
  finding 6 (a re-grade at a superseded SHA leaves none). Confidence high.
- **`_close_silver_escalations` docstring, "The runner opened these questions, so the runner closes
  them":** falsified; `open_silver_escalations` has no opener filter (finding 2). Confidence high.
- **`report-builder`, T6 "closes every silver escalation of the PR when it merges":** holds for the
  records that are open at the merge; the test seeds both on issue 77, so it cannot show that the
  superseded issues never close (finding 1). Confidence high.
- **`report-builder`, T10 "`board_owner` at every cache site":** verified. `board_owner_of` is used at
  the handler (`sync_board_handler.py:151`), the use case (`sync_board_usecase.py:51`), `open_pr`
  (`:230`), `_board_merged` (`:1454`) and `_board_status` (`:1900`). Verified.
- **`report-builder`, "`board_owner = ""` normalizes to `None`":** verified in `_factory_settings`
  (`load_config.py:241`) and `_stack_setting` (`:229-231`).
- **`report-builder`, "the manifest version text is read whole … `_first_number` keeps the major
  comparison":** verified by probe A and by `_first_number` (`risk_flags.py:390-393`).
- **`report-builder`, "`grade.pr` rows are deduplicated by `(flag, path)` … the Silver text names every
  package":** verified (finding 9 records the record-side consequence).
- **`report-builder`, "a second Decision Record keys its own `escalation.answered`":** verified in
  `record_decision_usecase.py:98-102` and `escalation.py:176-183`; no status guard, two rows, distinct
  decision ids.
- **`report-builder`, "the first question is the issue body; the comment path starts at the second
  SHA":** verified; `_escalate_silver` passes `issue=None` at the first grade and `latest.issue` after.

## Other

- **Answered Escalation, follow-up, second reply:** handled. `is_watched` covers `ANSWERED` and
  `DEFAULT_USED`; `new_comments` filters by the User's login; the follow-up is bot-authored and ignored;
  the item is keyed `runner:user-reply:<comment id>` and `_append_item` finds an existing one. Tested
  with a cursor; finding 8 is the edit case.
- **Issue closed by the User:** finding 4.
- **Comment edited/deleted:** finding 8; a deleted comment writes nothing (no read).
- **Silver PR at three SHAs, increasing:** handled; the loop closes each earlier record and reuses the
  newest issue. The third grade comments on the same issue. No three-SHA test exists, but the loop is
  SHA-agnostic.
- **PR closed without merge:** handled. `_close_merged_silver` answers `state.upper() == "CLOSED"` with
  outcome `PR n closed` (`watch_github_usecase.py:207-208`), tested.
- **DM-owned Silver Escalation:** finding 2.
- **Lock file with no licence:** handled. `_licence` answers `None` for any non-`package-lock.json`;
  `recommendation` writes "licence: not in the lock file". An empty `license` string is also treated as
  absent (`flag.licence or …`). Within the AC's stated limit.
- **Three packages in one manifest:** handled (probe A and the unit test); two manifests is finding 7.
- **`board_owner` an org with no project:** handled. `board_read` passes `--owner <org>`; the failure
  matches `board_is_missing` for `(organization.projectV2)` and the onboarding item now names all three
  ways out. The message does not print the owner tried, which is cosmetic.
- **`0` with an old config:** handled. `_check_required_keys_filled` passes a non-string `0`; an absent
  `board_owner` defaults to `None` then the login; `factory.toml` carries `board_owner = ""`. Tested.
- **A board fault:** handled. `SyncBoardHandler.execute` keeps the `board:sync` problem on a real fault
  and opens the onboarding item only for a missing board; `SyncBoardUseCase` clears the problem at `0`.
  Finding 12 is the merge-time log only.
- **Second Decision Record on an answered Escalation:** handled (two rows, different decision ids, no
  `CF104`). A second answer on a **closed** record is accepted and leaves the status `CLOSED` — no error
  to the caller; `plan-9-17` §8.4 accepts this for the superseded case.
- **`user-reply` for a closed issue:** skipped by `is_watched`; the issue leaves the saved cursor
  (`_save` replaces the map, `test_should_stop_reading_an_escalation_when_it_is_closed`). Intended.
- **Watch cursor reset:** no duplicate items. A missing or torn `github-watch.json` reads as no cursor
  (`watch_snapshot`), `new_comments` returns every User comment, and `_append_item` dedupes by comment
  id; `find_by_request_id` reads archived logs too (`jsonl_record_repository._files`). The loop re-reads
  history but writes and wakes nothing twice. Not a finding.
