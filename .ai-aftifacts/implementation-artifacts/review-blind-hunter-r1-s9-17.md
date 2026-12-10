# Blind Hunter — Story 9.17, round 1

Diff: `0c336f02..13325e9e` (45 files, 1188 insertions), read at `13325e9e`.
Floor: 108 504 bytes = 106.0 kB; sqrt(106.0) = 10.3; floor(10.3 + 1) = 11; capped at 10 → **N = 10**.
16 findings below. No edits; the probes ran inline and wrote nothing.

## Findings

1. **[medium] Two AC 2 tests that the report and the spec claim do not exist.**
   `report-builder-9-17.md:14` and `spec-9-17-…:181` name
   `test_should_open_no_new_issue_when_the_command_names_an_issue` and
   `test_should_comment_the_question_once_when_the_same_command_is_retried`
   (`plan-9-17.md:205-206` too). `git grep` at `13325e9e` finds neither, and
   `runtime/celestia/modules/help/usecases/test_open_escalation_usecase.py` has nine tests, none of them
   these. The `_comment_issue` path (`open_escalation_usecase.py:101`) is reached only through the delivery
   test, and the retry case there (`test_should_write_no_second_comment_or_close_when_the_same_sha_is_graded_twice`)
   returns from `_answer_again` (`:59`) before the comment runs. So "ask each question once" on a retry has
   no direct test, and the builder report's T4 row is false.

2. **[medium] The supersede close is written before the ask, so a failed ask opens a second issue.**
   `execute_request_usecase.py:618-633` appends `escalation.closed` for the earlier record, then
   `:634` sends `OpenEscalationCommand`. If the ask is refused (`execute` → `_refuse`, `:321`), the close
   record persists. On the retry `open_silver_escalations` (`escalation.py:115`) returns `()`, so
   `latest = None` and `issue=None` (`:633`), and `OpenEscalationUseCase` falls to `_open_issue`
   (`open_escalation_usecase.py:71`). One transient GitHub fault after a successful close therefore
   produces the second issue AC 2 forbids.

3. **[medium] A record closed `superseded by` never has its issue closed on merge or PR close.**
   `_close_silver_escalations` (`execute_request_usecase.py:1430`) and `_close_merged_silver`
   (`watch_github_usecase.py:211`) both loop `open_silver_escalations`, which filters `is_watched`
   (`escalation.py:122`). A legacy record at another issue (#84/#89/#90) is closed as superseded at the
   next grade, so the merge loop skips it and `close_issue` never runs on its issue. The R22 leftover
   ("the earlier issues stayed open after the merge") survives for any PR that already had more than one
   issue. The merge test seeds two records on **one** issue, so it cannot see this.

4. **[medium] The changed `risk_flags()` dedupe key has no test.**
   `risk_flags.py:209` is now `{(flag.flag, flag.path, flag.subject): flag …}`. No test passes two flags
   with the same path and different subject: `test_risk_flags.py:269`
   (`test_should_sort_and_dedupe_every_group_when_the_paths_are_shuffled`) uses only `always-review`
   flags. `test_should_raise_one_flag_per_package_when_a_manifest_adds_three` calls `dependency_flags`
   directly (`test_risk_flags.py:476`), before the dedupe. Reverting `:209` to `(flag, path)` keeps every
   test green while AC 3's three packages collapse to one in the Silver text.

5. **[medium] Every unplanned dependency is called "the dev tool you agreed", including runtime packages.**
   `silver_review.py:61`:
   `f"Approve if {flag.subject} is the dev tool you agreed (licence: {licence}); otherwise send "`.
   `dependency_flags` covers `dependencies`, `require`, `[project].dependencies`, not only dev groups.
   Probe: a new `left-pad` in `package.json` answers
   `Approve if left-pad ^1.2.0 is the dev tool you agreed …`. That is a false statement to the User in the
   exact text AC 3 asks to be real.

6. **[medium] The PO skill says "as each manifest names them", but the matcher takes a bare name.**
   `factory-po/SKILL.md:153,159` tells the PO to write packages "as each manifest names them". A manifest
   names `ruff==0.17.3`; `_package_name` (`risk_flags.py:152`) only case-folds and collapses `-`/`_`.
   Probe: `dependency_flags(…, ("ruff==0.17.3",))` still returns
   `RiskFlag('unplanned-dependency', 'pyproject.toml', 'ruff 0.17.3')`; only `("ruff",)` silences it.
   A PO who follows the new rule literally reintroduces R16.

7. **[medium] The design edits are applied while the proposal still says they are not, and no artifact
   records the approval the spec claims.**
   `sprint-change-proposal-2026-12-07-9-17-board-escalation-docs.md:5` reads
   `Status: **Proposed — not applied.**` and `:277` `Final review | Open — the build leader records
   approval`. The Story commit edits `designs/04-egress-api/github.md`, `designs/01-project-structure/modules.md`
   and `P_ESCALATION_OPENED.schema.json`, and `spec-9-17-…:200` says "the approved detail corrections
   C1–C3 … are applied". No artifact shows who approved. AGENTS.md Policy requires approval before a
   design edit. AC 4's only check is also the unrun UAT, so the Story's `## Verification` claims more
   evidence than the tree holds.

8. **[low] Double period in all three skills.**
   `skills/factory-delivery-manager/SKILL.md:544`, `skills/factory-operations-director/SKILL.md:124`,
   `skills/factory-review-lead/SKILL.md:187` all end `… merged or closed..`. The plan's required text
   (`plan-9-17.md` §5.4) has one period.

9. **[low] The PR-state sentence is placed after the "open an Escalation" paragraph.**
   In each `## Ask the User`, the paragraph "Run `celestia escalation open` … The runner opens one GitHub issue …"
   comes first, then the new "Before an Escalation about a PR, read its state" sentence. AC 4 says the
   skill reads the state first; a reader who acts on the first paragraph asks before it reads.

10. **[low] `_licence` misses nested `node_modules`.**
    `risk_flags.py:139-149` looks up `packages["node_modules/<name>"]` and `dependencies[name]`. A real npm
    conflict writes `node_modules/a/node_modules/b`; `_package_lock` names it `b`
    (`risk_flags.py:324`), so the lookup misses. Probe: a nested `b` with `"license": "MIT"` answers
    `None`, and the User reads "licence: not in the lock file" for a lock file that holds it.

11. **[low] One package on two paths prints the same recommendation twice.**
    A real change adds `ruff` to both `pyproject.toml` and `uv.lock`; both flags carry
    `subject="ruff 0.17.3"`. Probe: `escalation_context` then holds
    `Approve if ruff 0.17.3 is the dev tool you agreed …` twice. AC 3 asks to name each package; the User
    reads it as two separate decisions.

12. **[low] "not in the lock file" on a flag whose own path is the lock file.**
    For a `uv.lock` or `go.mod` flag, `silver_review.py:61` writes
    `(licence: not in the lock file)` next to `` at `uv.lock` ``. The plan mandates the phrase, but the line
    reads as a contradiction and invites the User to check a file that cannot hold a licence.

13. **[low] The no-board `board.status` test cannot fail on a health write.**
    `test_execute_request_usecase.py:3378` asserts `list(world.health.open) == []` on a fake nobody seeded.
    The early return could write `board:sync` and this assertion would still pass. Seed a problem first,
    as `test_should_run_no_sync_and_clear_the_problem_when_board_project_number_is_zero` does.

14. **[low] `RECOMMENDATIONS[UNPLANNED_DEPENDENCY]` is now unreachable from production flags.**
    `silver_review.py:41` still holds "Confirm the package and its licence: the plan does not name it.",
    and `test_silver_review.py:221` pins it, but every `dependency_flags` flag now carries a subject, so
    `recommendation` (`:58`) always takes the new branch. Dead text that a reader will treat as live.

15. **[low] The absent-key test name claims a behaviour it does not check.**
    `test_should_default_board_owner_to_the_user_login_when_the_key_is_absent`
    (`test_load_config.py:228`) asserts `config.factory.board_owner is None`, not the login. The login
    default lives in `board_owner_of` (`board.py:74`), tested separately. The AC 5 map
    (`spec-9-17-…:184`) points at this test for "default to the user login", which it does not prove.

16. **[low] `_board_status`'s docstring still describes only the cache path.**
    `execute_request_usecase.py:1884` documents "A cache for another board … each answer `CF411`", but the
    method now returns done before the cache read at `:1893`. The one place a reader looks for the `0`
    rule does not mention it.
