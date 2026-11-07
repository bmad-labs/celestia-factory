---
title: '7.2 The Librarian keeps the Factory Wiki'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '5f4cace'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/sprint-change-proposal-2026-11-07-epic-7-2-wiki.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/_api.json'
---

## Intent

**Problem:** every Agent may file a Wiki Proposal (`celestia wiki propose`), and nobody folds one in. The
Factory Wiki has no writer: `write_refusal` refuses `factory` to every Role, `closes` is refused outright,
and `agent.wiki.decline` does not exist. A proposal therefore never closes, a lesson without evidence is
never answered, and a broken Wiki — a stale index, a link to no page, two pages under one heading — is
never found.

**Approach:** the Operations Director becomes the Librarian. It reads the open proposals from the one
proposal log, folds them into `index.md`, `log.md` and topic pages with `celestia wiki write`, and closes
each folded one as `merged`; a lesson that stands on nothing is closed as `declined` with a reason through
a new `celestia wiki decline`. A `loop` entry lints the Factory Wiki and every Lab Wiki once a local day
and tells the wiki's owner, one notice per finding, at most ten per wiki.

## Boundaries & Constraints

**Always:** the Factory Wiki's one writer is `Role.OPERATIONS_DIRECTOR`; every other Role answers `CF201`
from the catalog gate before the handler; a Lab Wiki keeps that Lab's Agents and the Delivery Manager; one
proposal closes once, keyed `<agent>:wiki-close:<proposal id>`; a folded close carries `result: merged`
and `page`, a declined one `result: declined` and `reason`; **every refusal runs before the first write**,
then the page lands, its log line follows, then the closes, then `index.md`; a retry is recognised from the
close record when `closes` is set, else from the page and the last line of `log.md`; the lint runs once per
local day and records the day in `registry/wiki-lint.json` only when every wiki read; a finding reaches the
Operations Director for the Factory Wiki and the Delivery Manager for a Lab Wiki; the notice `ref` is the
page path inside `.factory/`, and its key names the finding's target.

**Never:** no new record kind, no schema change, no new `CF` code, no `celestia` command other than
`celestia wiki decline`; no holdout text in a decline reason, a page, a proposal, a notice or a message
(the transport refuses a holdout path in any parameter with `CF103`); no Lab Wiki write by the Operations
Director; no close record for a proposal already declined or folded; no lint of a Wiki on a day it was
already linted; no notice when a wiki has no finding.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| The Operations Director writes a Factory page | written; old version archived; `log.md` gains one line; `index.md` lists it |
| A folded proposal in `closes` | one `wiki.proposal-closed {result: merged, page}` keyed `<agent>:wiki-close:<id>` |
| The same write retried | no second page, archive copy or log line; the path answers again |
| Two proposals in one `closes` | two close records, one per proposal |
| `closes` names a proposal that is still open | the fold lands and closes it |
| `closes` names a proposal nobody filed | `CF101`, and no page, log line or index is written |
| `closes` names a proposal closed under another key | `CF101`, naming the key that closed it, nothing written |
| `closes` names a proposal this agent declined | `CF101`, `closed as declined`, nothing written |
| `closes` names a proposal folded into another page | `CF101`, `closed as merged into <page>`, nothing written |
| Any Role but the Operations Director writes `wiki: factory` | `CF201`, nothing written |
| A Lab Agent writes its own Lab Wiki | written |
| The Delivery Manager writes any Lab Wiki | written |
| An Operations Director writes a Lab Wiki | `CF201`; the DM and that Lab's Agents only |
| `closes` on a Lab Wiki | `CF101`; only the Factory Wiki closes proposals |
| `celestia wiki decline` on an open proposal | one `wiki.proposal-closed {result: declined, reason}` keyed `<agent>:wiki-close:<proposal id>` |
| `celestia wiki decline` retried with the same reason | the first close answers; no second record |
| `celestia wiki decline` retried with another reason | `CF104`; the close stays as first written |
| `celestia wiki decline` on an unknown proposal | `CF101`, `is not a Wiki Proposal` |
| `celestia wiki decline` on a proposal a merged close names | `CF101`, naming the derived key that closed it |
| `celestia wiki decline` on a proposal another key closed | `CF101`, naming that key |
| A Role but the Operations Director calls `celestia wiki decline` | `CF201` from the catalog, before any read |
| A page the index leaves out | one `notice` to that wiki's owner, kind `index-missing` |
| An index entry with no page | one `notice`, kind `index-extra` |
| An index entry listed twice | one `notice`, kind `index-duplicate` |
| A relative `.md` link to no page | one `notice`, kind `link-missing`, resolved from the page's own folder |
| Two broken links on one page | two notices, one per target |
| `http(s)`, `#anchor`, `index.md`, `log.md` in a page | ignored |
| Two pages with the same first H1 case-folded | one `notice` on the later page, kind `heading-repeated` |
| More than ten findings in one wiki | ten notices; the rest wait for the next day's pass |
| The day was already linted | nothing written, no wake |
| A wiki folder cannot be read | logged with its fault; the other wikis still lint and are noticed; the day is **not** recorded, so the next loop retries |
| A wiki has no finding | no item, but the day is recorded |

## Code Map

- `shared/domain/rules/wiki.py` — `write_refusal` allows the Operations Director on `factory` (`:77`, `:84`);
  `close_request_id` (`:99`), `close_problem` (`:107`); `PROPOSED`/`CLOSED`
- `shared/domain/rules/wiki_lint.py` — `lint_wiki` (`:43`), `index_problems` (`:55`), `link_problems`
  (`:86`), `heading_problems` (`:104`), `_targets` (`:126`) with the ignored-link rule, `_resolve` (`:145`)
  for a link inside its page's folder; `WikiProblem.target` keys two findings of one kind apart
- `modules/knowledge/usecases/write_wiki_page_usecase.py` — `execute` (`:55`): `_settle` before the first
  write (`:84`), `_landed` (`:114`) for a retry with no `closes`, `_close` (`:121`), `_closing` (`:141`)
- `modules/knowledge/usecases/decline_wiki_proposal_usecase.py` — `execute` (`:39`) reads the close under
  the derived key first, `_answer` (`:62`) returns it or refuses `CF104`/`CF101`
- `modules/knowledge/usecases/lint_wikis_usecase.py` — `NOTICE_CAP` (`:29`), `DIGEST_LENGTH` (`:37`),
  `execute` (`:57`) with the day gate and the all-read-succeeded rule, `_findings` (`:69`) answering None on
  a failed read, `_notices` (`:82`), `_write_item` (`:102`), `_digest` (`:134`)
- `modules/knowledge/models/requests/decline_wiki_proposal_request.py` — the four fields, `bound_caller`
- `modules/knowledge/models/presenters/decline_presenter.py` — `{record_id}`
- `modules/knowledge/models/requests/lint_wikis_request.py`,
  `modules/knowledge/models/presenters/wiki_lint_presenter.py` — the timer's request and count
- `modules/knowledge/knowledge_controller.py` — `agent_wiki_decline` (`:40`)
- `modules/knowledge/knowledge_module.py` — the third RPC method (`:17`), `timer_entries` (`:21`)
- `shared/domain/repositories/wiki_repository.py` — `page_text`, `folders`
- `shared/files/repositories/wiki_file_repository.py` — `page_text` (`:50`), `folders` (`:60`)
- `shared/domain/repositories/wiki_lint_day_repository.py`,
  `shared/files/repositories/json_wiki_lint_day_repository.py` — `registry/wiki-lint.json`
- `shared/domain/types/factory_home.py` — `wiki_lint_file`
- `apps/runner_app.py` — the controller (`:717`), the lint use case and its timer entry (`:722`)
- `skills/factory-operations-director/SKILL.md` — `## Wiki` (`:118`), `## Holdout Scenarios` (`:33`)

## Tasks & Acceptance

- [x] AC 1: the Operations Director's skill reads every open Wiki Proposal, sorts them into categories, and
      writes or updates Factory pages with `celestia wiki write` (`index.md`, append-only `log.md`, topic
      pages); each folded proposal gets one `wiki.proposal-closed` with `result: merged` and its page; any
      other Role writing the Factory Wiki is refused `CF201`.
- [x] AC 2: a lesson with no evidence (Decision Record, User issue, or merged PR that passed all checks) is
      declined with one `wiki.proposal-closed` with `result: declined` and a reason.
- [x] AC 3: the daily run lints the Factory Wiki and every Lab Wiki for a stale index, a broken relative
      link and a duplicated first heading; the Operations Director fixes the Factory Wiki, and Lab findings
      reach the Delivery Manager as one notice each, ten per wiki at most.
- [x] AC 4: the Operations Director's skill forbids writing any holdout content to a Wiki, Proposal,
      Channel, message or GitHub text, and the transport refuses a holdout path in any parameter.

Named tests, by acceptance criterion and seam:

| AC | Seam | Named tests |
| --- | --- | --- |
| 1 | `wiki.py:84`; `write_wiki_page_usecase.py:84`, `:121`; `wiki.py:99`, `:107` | `test_should_write_the_factory_page_and_close_the_proposal_when_the_librarian_folds_one`, `test_should_write_one_log_line_when_the_same_write_is_retried`, `test_should_write_one_close_record_when_the_same_write_is_retried`, `test_should_refuse_a_fold_when_the_proposal_was_declined`, `test_should_refuse_a_fold_when_the_proposal_was_folded_into_another_page`, `test_should_write_no_page_and_no_log_line_when_a_fold_is_refused`, `test_should_close_each_proposal_when_one_write_folds_two`, `test_should_refuse_every_role_but_the_operations_director_when_a_factory_wiki_write_is_asked`, `test_should_serve_agent_wiki_write_as_the_librarian_when_the_od_session_calls_it`, `test_should_allow_only_the_labs_agents_and_the_dm_when_a_lab_wiki_write_is_asked`, `test_should_refuse_the_factory_wiki_when_the_delivery_manager_asks_for_it`, `test_should_refuse_a_closed_proposal_on_a_lab_wiki_when_the_call_names_one`, `test_should_refuse_with_cf201_when_a_lab_agent_declines_a_wiki_proposal` |
| 1 | `skills/factory-operations-director/SKILL.md:118` | `test_should_name_open_proposals_categories_index_and_log_when_the_od_reads_the_wiki_section` |
| 2 | `decline_wiki_proposal_usecase.py:39`, `:61`; `wiki.py:107` | `test_should_record_the_reason_when_the_librarian_declines_a_lesson_without_evidence`, `test_should_return_the_first_close_when_the_decline_retries`, `test_should_refuse_cf104_when_the_decline_retries_with_another_reason`, `test_should_refuse_an_unknown_proposal_when_the_librarian_declines_one`, `test_should_refuse_a_decline_when_the_proposal_was_merged`, `test_should_refuse_a_decline_when_another_key_closed_the_proposal`, `test_should_answer_the_close_record_when_the_decline_method_runs`, `test_should_answer_the_api_role_list_when_a_role_asks_for_a_method` (the two `wiki.decline` rows) |
| 3 | `wiki_lint.py:43`, `:55`, `:86`, `:104`, `:145`; `lint_wikis_usecase.py:29`, `:57`, `:82`, `:99` | `test_should_write_one_factory_notice_when_the_factory_wiki_index_is_stale`, `test_should_write_one_notice_per_lab_problem_to_the_delivery_manager_when_it_lints`, `test_should_write_one_notice_per_broken_link_when_a_page_has_two`, `test_should_do_nothing_when_the_day_was_linted_already`, `test_should_lint_again_when_a_wiki_could_not_be_read`, `test_should_cap_the_notices_at_ten_per_wiki_when_many_problems_exist`, `test_should_write_no_item_when_the_wiki_has_no_problem`, `test_should_wake_the_owner_once_when_it_wrote_several_notices`, `test_should_read_every_check_over_the_pages_and_the_index_when_a_wiki_is_linted`, `test_should_name_every_page_the_index_leaves_out_when_the_index_is_linted`, `test_should_name_an_entry_with_no_page_when_the_index_is_linted`, `test_should_name_a_page_listed_twice_when_the_index_is_linted`, `test_should_name_a_relative_link_with_no_page_when_a_page_is_linted`, `test_should_resolve_a_link_from_the_pages_own_folder_when_a_page_is_linted`, `test_should_name_the_resolved_page_when_a_relative_link_names_none`, `test_should_ignore_a_remote_link_an_anchor_and_the_runners_own_files_when_a_page_is_linted`, `test_should_name_the_second_page_when_two_pages_share_their_first_heading`, `test_should_compare_a_heading_whatever_its_case_when_two_pages_are_read`, `test_should_answer_the_text_of_a_page_when_the_page_is_read`, `test_should_list_the_factory_wiki_then_each_lab_wiki_when_the_folders_are_read`, `test_should_run_the_wiki_lint_on_the_loop_when_the_timers_are_read` |
| 4 | `skills/factory-operations-director/SKILL.md:33` | `test_should_forbid_holdout_content_in_a_wiki_proposal_channel_or_github_text_when_the_od_reads_the_holdout_section` |

## Implementation Notes

- **The gate is the Role, not the agent id.** `write_refusal` answers the Operations Director by `Role`, so
  a fresh id or a renamed session changes nothing; the runner's catalog gate (`may_call`) refuses every
  other Role with `CF201` before the handler exists in the answer.
- **Every refusal runs before the first write.** `_settle` (`write_wiki_page_usecase.py:84`) answers the
  retry and raises `CF101` for a proposal that cannot fold, and it is called before `replace_page`. A
  refused fold therefore leaves the page, its `log.md` line and `index.md` exactly as they were — the
  round-1 defect wrote the page and the log line first, then refused.
- **One key closes a proposal, whatever the answer.** `close_request_id` builds
  `<agent>:wiki-close:<proposal id>`, the key `02-factory-records/_catalog.json` shows on the merged
  example, and the key stays the close record's own `request_id`. A close already there with
  `result: merged` and this page is this write's own retry; a close that says `declined`, or merged into
  another page, refuses the fold with `CF101` — the round-1 defect treated the derived key alone as a
  retry, so a declined proposal's content was written.
- **The decline keys on `<agent>:wiki-close:<proposal id>`.** The design fixes that key for a declined close
  as it does for a merged one (`modules.md:243`, `_catalog.json:1982`), so one proposal closes once whatever
  its answer. The call's `request_id` is the caller's retry token and no close record stores it: `execute`
  (`decline_wiki_proposal_usecase.py:39`) reads the record under the derived key first, the same reason
  answers its id, another reason is refused `CF104`, a merged close is `CF101`, and a proposal another key
  closed falls through to `close_problem` and is `CF101` too. Round 1 briefly keyed the record on the
  caller's `request_id`; the User reverted that because the design and the UAT fix the derived key.
- **The write's `request_id` is not persisted, and the spec says so.** A page write has no record of its
  own, no record field can hold a caller's `request_id` (both record schemas are strict), and no new record
  kind is allowed, so a retry is recognised from what the first call left behind: the close record when
  `closes` is set, else the page text plus the last `log.md` line. Same input writes nothing and answers
  the path; a differing retry rewrites the page and never answers `CF104`. Reporting this as a
  disagreement with B6, which asks for a `request_id` lookup and a `CF104` that nothing can store.
- **The close lands after the page and before the index.** A crash between page and index leaves a readable
  page the next write relists; a close that fails leaves the proposal open, so the next fold retries it.
  That crash window is why the order is page → log → close: a crash after the closes but before the index
  is repaired by the next write, which sees the closes as its own and only relists.
- **The lint reads pages, not the live title index.** `folders()` answers `wiki` and each
  `labs/<lab-id>/wiki` that exists; `page_names` plus `page_text` give the `(page name, text)` pairs the
  pure checks take, and `index.md` joins them under its own name so one rule set covers it.
- **A notice key is a readable prefix and a digest.** The record schema caps `requestId` at 128 characters,
  and a page name plus a link target passes that: a 120-character page and target wrote no notice at all
  (the store refused the key as too long, and the pass logged it). The key keeps
  `runner:wiki-lint:<day>:<folder>` and ends in twelve hex of a sha256 over the finding's page, kind and
  target (`DIGEST_LENGTH`, `lint_wikis_usecase.py:37`; `_digest`, `:134`), so two findings of one kind on
  one page stay two notices and every key fits.
- **A relative link resolves inside its page's folder.** `_resolve`
  (`shared/domain/rules/wiki_lint.py:145`) joins the link to the page's directory, so `[b](b.md)` in
  `testing/a.md` means `testing/b.md`, and `../notes.md` leaves the folder.
- **The cap is ten notices per wiki per run.** A bulk write can break an index under hundreds of entries;
  one notice each would bury every other item in the inbox. The first ten findings are enough to show the
  fault, and the next day's pass carries the rest while the wiki stays broken. The constant carries that
  reason (`NOTICE_CAP`, `lint_wikis_usecase.py:29`).
- **The day is recorded only when a wiki exists and every wiki read.** A home with no wiki keeps checking
  two `is_dir` calls per loop tick, so a wiki created later that day is still linted. `_findings` answers
  None for a folder that did not read and logs the fault; one such folder keeps the day unrecorded, so the
  next loop retries instead of losing that wiki for the day. The other folders still lint and are noticed.
- **`open_proposals` is gone.** It had no production caller: the Operations Director's read is the two
  `celestia records tail`/`records show` calls in its skill, and the decline path needs `close_problem`,
  which reads the same log. A pure rule no code calls is speculative generality, so it and its test were
  deleted.

## Verification

**Gates**, run on `feat/7-2-librarian-wiki` over the working tree:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1046 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5456 passed, 0 failed (4 m 45 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Design package.** `_api.json` edited and rendered: `python3 tools/render_api.py` writes
`rpc/agent.wiki.decline.{md,schema.json,examples.json}`, `rpc/openrpc.json`, the method index in
`03-ingress-api/README.md` and the Role table in `agent-commands.md`;
`uv run --no-project tools/render_agent_commands.py` writes `agent_command_catalog.py` and the Role command
lists in `skills/*/SKILL.md`. `uv run --with jsonschema --with referencing --with rfc3339-validator
--with rfc3987 python tools/check_api.py`: 45 methods, 274 negative cases, 0 problems.
`uv run --no-project tools/render_agent_commands.py --check`: exit 0. `modules.md`, `shared-domain.md` and
`designs/README.md` were edited by hand, which is what they are for. `02-factory-records/_catalog.json`
names both commands as the writer of `wiki.proposal-closed`; `python3 tools/render_records.py` (40
records) wrote two lines from it, `02-factory-records/README.md` and `wiki.proposal-closed.md`.

**Targeted suites**, after round 1. 178 tests across the wiki rules, the knowledge use cases, the OD skill
and the socket gate:

| Suite | Tests |
| --- | --- |
| `shared/domain/rules/test_wiki.py` | 51 |
| `shared/domain/rules/test_wiki_lint.py` | 11 |
| `modules/knowledge/usecases/test_write_wiki_page_usecase.py` | 34 |
| `modules/knowledge/usecases/test_decline_wiki_proposal_usecase.py` | 6 |
| `modules/knowledge/usecases/test_lint_wikis_usecase.py` | 10 |
| `shared/files/repositories/test_operations_director_skill_wiki.py` | 16 |
| `shared/files/repositories/test_wiki_file_repository.py` | 14 |
| `shared/files/repositories/test_json_wiki_lint_day_repository.py` | 4 |
| `shared/transports/rpc/test_rpc_server.py` | 32 |

**Mutation proof.** Six mutations, each applied to the working copy, the named suites run, and the file
restored with its sha256 checked against the pre-mutation copy.

| Id | Seam mutated | Named failures |
| --- | --- | --- |
| M1 | `wiki.py:84` the Operations Director bypass removed | 5: the factory fold, the retry, the other-key refusal, `…as_the_librarian_when_the_od_session_calls_it`, and the OD factory row of the write-refusal table |
| M2 | `write_wiki_page_usecase.py:78` `_close` returns at once | 3: the factory fold, the retry, the other-key refusal |
| M3 | `write_wiki_page_usecase.py:90` the `_closed_by` skip removed | 1: `test_should_write_one_close_record_when_the_same_write_is_retried` (answered `CF101`) |
| M4 | `wiki_lint.py:37` `lint_wiki` answers `()` | 5: the aggregate rule test and four lint use-case tests |
| M5 | `lint_wikis_usecase.py:29` `NOTICE_CAP` 10 → 100 | 1: `test_should_cap_the_notices_at_ten_per_wiki_when_many_problems_exist` |
| M6 | `lint_wikis_usecase.py:57` the day gate removed | 1: `test_should_do_nothing_when_the_day_was_linted_already` |
| M7 | `decline_wiki_proposal_usecase.py:39` the `close_problem` refusal removed | 2: the unknown-proposal and already-closed refusals |

M5 named nothing until the cap test was rewritten: it built its fixture from `NOTICE_CAP`, so the mutation
moved the fixture with the cap. It now uses a literal twelve entries and a literal ten-notice answer.

**Mutation proof, round 2.** Each mutation was applied to the round-2 working copy, the named suite was
run, and the file restored with its sha256 checked against the pre-mutation copy.

| Id | Seam mutated | Named failures |
| --- | --- | --- |
| B-M1 | `write_wiki_page_usecase.py:55` the page written before `_settle`, the refusal kept | 4: the two refusal-leaves-nothing tests, the retried-write log test, and the page-replacement test the extra write archives |
| B-M2 | `write_wiki_page_usecase.py:98` any own-key close counts as the retry, `result` and `page` dropped | 1: `test_should_refuse_a_fold_when_the_proposal_was_declined` |
| B-M3 | `lint_wikis_usecase.py:109` the digest replaced by `page:kind:target` | 1: `test_should_fit_a_notice_key_in_the_schema_limit_when_the_page_and_target_are_long` (the store refused the key as longer than 128 and the notice was lost) |

**UAT.** Four cases written for `factory-lab`; the run is the leader's.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.2-01` | AC 1: one proposal folded into a Factory page, one `{result: merged, page}` close keyed by the proposal, and no second close, log line or archive copy on a retry | PASS 2026-11-07-11 (VM, run `tests/uat/run/2026-11-07-11/`), 20/20 |
| `TC-7.2-02` | AC 1: `CF201` for the DM and a Dev Agent on the Factory Wiki and on `celestia wiki decline`, with no page, log line or index written; the Librarian's own write lands | BLOCKED 2026-11-07-11, 24/25. Cause: line 156 counted `proposal_id` twice in `--help` (`properties` and `required`). Fix: a presence check; rerun proves AC 1's role gate and the help contract |
| `TC-7.2-03` | AC 2: one `{result: declined, reason}` close, the proposer's read of the reason, the same decline retried answering the first record, `CF104` on another reason, and `CF101` with no page or log line when the declined proposal is folded | BLOCKED 2026-11-07-11, 20/23. Cause: the declined close kept the call's request id, so the derived key was false and the other-reason leg answered `CF101`. Fix: the builder reverts to `<agent>:wiki-close:<proposal>`; the case is unchanged; rerun proves AC 2 |
| `TC-7.2-04` | AC 3: one Factory notice, one Lab notice to the DM, each keyed `runner:wiki-lint:<day>:<folder>:<12 hex>` over page, kind and target and fitting 128 characters, no second lint that day, ten distinct notices for twelve findings | BLOCKED 2026-11-07-11, 15/18. Cause: block 4 wrote `wiki/index.md` with no journal line, so the runner rejected it per AD-5 and the lint saw the old index. Fix: journal line plus the block-1 restart; rerun proves AC 3's cap and the new restart leg |

### Independent verification, round 1 (2026-11-07)

Verifier ran on `feat/7-2-librarian-wiki` over the working tree at `5f4cace` plus the uncommitted Story
7.2 diff. No product edit, no commit.

**Gates.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1046 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5445 passed, 0 failed (4 m 34 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

Baseline at `5f4cace` collected 5378 tests in a throwaway worktree; the branch collects 5445, so the
Story adds 67.

**Design package.**

| Check | Result |
| --- | --- |
| `python3 tools/render_api.py` | 45 methods, 33 agent commands; re-render byte-identical to the working tree |
| `python3 tools/render_records.py` | 40 records; re-render byte-identical |
| `V tools/check_api.py` | 45 methods, 274 negative cases, 0 problems |
| `uv run --no-project tools/render_agent_commands.py --check` | exit 0 |
| `tools/render_record_catalog.py --check` | exit 0 (catalog drift clean) |
| `V tools/check_records_negative.py` | 449 negative cases, 0 wrongly accepted |
| `python3 tools/check_states.py` | 19/19, 4/4, 5/5 edges |

`02-factory-records/` and `01-project-structure/error-codes.md` are unchanged: no new record kind, no
new `CF` code. `wiki.proposal-closed` keeps one writer, the runner, on the Librarian's command (AD-5,
AD-11); the declined and merged closes share `<agent>:wiki-close:<proposal id>`.

**Mutation proof, independent (round 1).** Each mutation was applied to the round-1 working copy, the
named suites were run and the file restored; the restored sha256 matched the pre-mutation value for all
six files. Round 3 moved `_settle` and `_close`, so the line refs below are round 1's; the round-2 B-M
table above proves the new seams.

| Id | Seam mutated | Named failures |
| --- | --- | --- |
| V-M1 | `wiki.py:84` the Operations Director branch removed | 6: the factory fold, the retry, the other-key refusal, the two-proposal fold, `…as_the_librarian_when_the_od_session_calls_it`, and the OD factory row of `test_should_allow_only_the_labs_agents_and_the_dm…` |
| V-M2 | `write_wiki_page_usecase.py:84` `_close` returns at once | 4: the factory fold, the retry, the other-key refusal, the two-proposal fold |
| V-M3 | `decline_wiki_proposal_usecase.py:48` `result` written `merged` | 2: the declined-reason test, and the second-decline test because `P_WIKI_CLOSED` requires `page` for `merged` |
| V-M4 | `lint_wikis_usecase.py:81` every notice goes to the Delivery Manager | 2: the Factory stale-index notice and the ten-notice cap |
| V-M5 | `SKILL.md:44-46` the holdout paragraph deleted | 2: both new-sentence cases of `test_should_forbid_holdout_content…` |
| V-M6 | `rpc_server.py:227` the holdout-path refusal removed | 1: `test_should_refuse_with_cf103_when_an_input_text_names_a_holdout_path` |

**AC to seam to test.**

| AC | Seam | Test | Live? |
| --- | --- | --- | --- |
| 1 Librarian writes the Factory Wiki | `wiki.py:84` | `test_should_refuse_every_role_but_the_operations_director…`; `…as_the_librarian_when_the_od_session_calls_it` | V-M1 fails them |
| 1 one merged close per folded proposal | `write_wiki_page_usecase.py:78-104` | `test_should_write_the_factory_page_and_close_the_proposal…`; `…one_close_record_when_the_same_write_is_retried`; `…each_proposal_when_one_write_folds_two`; `…closed_under_another_key…` | V-M2 fails them |
| 1 the skill reads, sorts, writes `index.md`/`log.md`/pages | `SKILL.md:118-145` | `test_should_name_open_proposals_categories_index_and_log…` (12 wordings) | wording present; text test only |
| 2 decline without evidence | `decline_wiki_proposal_usecase.py:38-54` | `test_should_record_the_reason_when_the_librarian_declines…`; `…refuse_an_unknown_proposal…`; `…refuse_a_closed_proposal…` | V-M3 fails them |
| 3 lint split and cap | `wiki_lint.py:37-131`; `lint_wikis_usecase.py:29,54,76-89` | the 9 rule tests; `…one_factory_notice…`; `…one_notice_per_lab_problem…`; `…nothing_when_the_day_was_linted_already`; `…cap_the_notices_at_ten…`; `…no_item_when_the_wiki_has_no_problem`; `…wake_the_owner_once…` | V-M4 fails the routing tests; the pure-rule mutation was not repeated |
| 4 no holdout text leaves the Librarian | `SKILL.md:44-46`; `rpc_server.py:227` | `test_should_forbid_holdout_content…`; `test_should_refuse_with_cf103…` | V-M5 and V-M6 fail them |

**Test quality flags.** No test is wholly vacuous. Three are weak and named here so a later reader does
not over-read them:

- AC 4: two of the four asserted wordings (`the git history still shows them`, `is forbidden`) are
  pre-7.2 text, so they pass without this Story. The two new-sentence cases do fail without it.
- `test_should_lint_the_wikis_when_the_loop_entry_runs` compares a fieldless `LintWikisRequest()`; it
  proves the timer wiring and the request type, nothing about the pass.
- `test_should_answer_the_close_record_when_the_decline_method_runs` asserts a non-empty id only; the
  kind, key and reason come from the use-case tests.

**UAT, run `2026-11-07-11`.** The VM run drove the real runner, CLI and harness; every verdict reads a
record, a file or the CLI answer.

| Case | Proves | Verdict |
| --- | --- | --- |
| `TC-7.2-01` | AC 1: fold one proposal, one merged close, a retry with no second close, log line or archive copy | **PASS**, 20/20. The derived close key and the idempotent retry hold |
| `TC-7.2-02` | AC 1: `CF201` for the DM and a Dev Agent on the write and the decline, with no page, log line or index; the OD write lands; the decline help prints its contract | BLOCKED, 24/25. Case defect D-7202-01: the help names `proposal_id` under both `properties` and `required`. Fixed by a presence check; the rerun proves the role gate, the silent refusal and the contract |
| `TC-7.2-03` | AC 2: declined close, reason read back, idempotent retry, `CF104` on another reason, `CF101` on a refused fold with no write | BLOCKED, 20/23. Product defect D-7203-01: the close used the call's request id, not the derived key, so the other-reason leg answered `CF101`. The builder reverts to the derived key; the case is unchanged. The rerun proves AC 2 |
| `TC-7.2-04` | AC 3: one Factory notice, one Lab notice, both keys, no second lint, ten distinct notices for twelve findings | BLOCKED, 15/18. Case defect D-7204-01: block 4 did not journal its index edit, so the runner rejected it per AD-5 and the lint read the old index. Fixed with the block-1 journal line and restart. The rerun proves the cap and the new restart leg |

The Operations Director's model turn — reading proposals, sorting them into categories, choosing what to
fold — is BLOCKED by the harness and covered only by the two skill tests, as the test plan already says.

### Round 5: the `2026-11-07-11` run defects (2026-11-07)

Two case fixes and one no-change after the VM run. No product edit, no commit.

| Case | Defect | Fix |
| --- | --- | --- |
| `TC-7.2-02` | Line 156 counted `proposal_id` in `--help` and expected `1`; the help prints the input schema, so the field appears under `properties` and `required` (observed `2`). The product is correct | The verify now proves each of `request_id`, `proposal_id` and `reason` appears at least once, with one `python3 -c` presence check that prints `True`; the first-line and `CF201` checks stay |
| `TC-7.2-04` | Block 4 rewrote `wiki/index.md` and set the day, but wrote no journal line; the runner rejected the edit as a stray change per AD-5, so the lint read the old index and the cap leg saw `capped 0` | Block 4 now appends `wiki/index.md` to `registry/write-journal.txt` and restarts, as block 1 does. The restart is required because `FileWriteJournal` caches its paths in memory; a new process is the one that reads the appended line. A verify asserts the restart's three `exit=0` lines |
| `TC-7.2-03` | D-7203-01, a product defect: the declined close used the call's request id, so the derived key check failed and the other-reason leg answered `CF101` | No case change. The builder reverts the key to `<agent>:wiki-close:<proposal id>`; the case's derived-key and `CF104` assertions then match the design |

**RETRO-5-04 self-check, the two changed cases.**

| Class | Check | Result |
| --- | --- | --- |
| Seeded id no schema accepts | neither case seeds a record by hand; `TC-7.2-04`'s notice keys were validated in round 4, and the run wrote both | pass |
| `grep` cannot match the writer's separator | `TC-7.2-02`'s new presence check replayed on the run's `--help` file prints `True`, and prints `False` after `proposal_id` is removed; `TC-7.2-04`'s new restart check counts the three lines `start-harness.sh` writes, the same pattern as block 1 and TC-6.4 | pass |
| Answer field read outside `data` | `TC-7.2-02` reads `status`, `code` and `data.path`; `TC-7.2-04` reads files and inbox records, no answer field | pass |
| Seed written after the runner loaded its journal | block 4 now journals before it restarts; the run log shows why: `rejected a change the runner did not write: .factory/wiki/index.md` | pass |
| An agent call the runner cannot bind | the two cases' `celestia` calls still run inside their registered subshells; the block-4 restart calls no runner method | pass |

**Gates, round 5.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1046 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5456 passed, 0 failed (4 m 38 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |


### Round 3: case repair and re-verification (2026-11-07)

No product edit, no commit. The builder's fix round had landed; this round repaired only the four UAT
cases, `tests/uat/test-plan.md`, this spec and its log.

**Gates, round 3.**

| Command | Result |
| --- | --- |
| `ruff format --check` | 1046 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5454 passed, 0 failed (4 m 42 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

5454 is 9 more than round 1's 5445 and 76 more than the 5378 baseline.

**Design package, round 3.** `render_records.py` (40) and `render_api.py` (45 methods, 33 agent commands)
re-run byte-identical over the builder's `_catalog.json` writer change; `render_agent_commands.py --check`
and `render_record_catalog.py --check` exit 0; `check_api.py` answers 45 methods, 274 negative cases, 0
problems.

**Case changes.**

| Case | Change |
| --- | --- |
| all four | Each Role registers and calls from its own long-lived subshell; the case's shell no longer registers a Role. Every verify `grep` names its evidence file |
| `TC-7.2-01` | The retry asserts one close, one log line and no `archive/` copy; `log.md` is written once |
| `TC-7.2-02` | Each refusal asserts `notes.md`, `log.md` and `index.md` are absent, so the refusal precedes every write; the OD leg asserts one page, one log line and one index entry |
| `TC-7.2-03` | The second decline is the same request (answers the first record id), another reason answers `CF104`, and a fold of the declined proposal answers `CF101` with `testing/refused.md`, `log.md` and `index.md` absent; the log keeps one close |
| `TC-7.2-04` | The Factory key is `runner:wiki-lint:<day>:wiki:<12 hex>` and the Lab key `runner:wiki-lint:<day>:labs/lab-1/wiki:<12 hex>`, each hex recomputed in the case as `sha256("\x1f".join((page, kind, target)))[:12]`; each key length asserts ≤ 128; the cap leg replaces the index so twelve findings write ten distinct notices and the day's earlier notice makes eleven |

**RETRO-5-04 self-check (by hand, five classes).**

| Class | Check | Result |
| --- | --- | --- |
| Seeded id no schema accepts | `TC-7.2-03`'s `wiki.proposed` and both lint `inbox.item` keys through the shipped schemas | 3/3 accepted; the two notice keys are 45 and 56 characters, inside the 128 limit |
| `grep` cannot match the writer's separator | every `grep -c` names its file; the CLI prints `json.dumps` with spaces, so `"status": "ok"` and `"code": "CF201"` match; the help first line is exact | pass |
| Answer field read outside `data` | proposal and decline answers read `data.record_id`, the tail reads `data.records`, the CLI refusals read `code`/`status` | pass |
| Seed written after the runner loaded its journal | `TC-7.2-03` and `-04` journal every seeded path and restart before the call | pass |
| An agent call the runner cannot bind | every `celestia wiki …` and `records tail` runs inside the subshell whose pid `write-session.py` registered | pass |



## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | V1 | **Closed (R2-8).** The Implementation Notes said a decline after a merge under the same key answers `CF104`; the code answered `CF101` "is closed already" | Note now says `CF101`, and a test covers the merged close | `spec-7-2-librarian-wiki.md:155-157`; `decline_wiki_proposal_usecase.py:39` |
| 1 | V2 | **Closed (R2-8).** `open_proposals` had no production caller | Deleted with its test; the skill's two record reads are the only open-proposal read | `shared/domain/rules/wiki.py:99` |
| 1 | V3 | **Closed (R2-7).** `link_problems` compared the raw target with the top-level page names, so `[b](b.md)` inside `testing/a.md` was flagged missing | `_resolve` joins the link to the page's folder; two tests cover it | `shared/domain/rules/wiki_lint.py:145` |
| 1 | V4 | **Closed round 3.** `TC-7.2-01`, `-02` and `-03` registered several Roles with one `SESSION_PID=$$`; `bind_caller` keys sessions by pid, so the last registered Role answered every call | Each Role registers and calls from its own long-lived subshell, the pattern of `TC-2.1-02`/`TC-6.4` | `TC-7.2-01-…md:46-68`; `TC-7.2-02-…md:56-85`; `TC-7.2-03-…md:75-95`; `bind_caller.py:15` |
| 1 | V5 | **Closed round 3.** `TC-7.2-04` registered only `lab-1-dev` and then asked the Factory write as the Operations Director from a descendant shell; it bound `dev` and answered `CF201` | An Operations Director stand-in writes the Factory page from its own registered shell | `TC-7.2-04-…md:51-68` |
| 1 | V6 | **Closed round 3.** Nine verify commands across the four cases omitted the evidence file and read stdin | Every `grep -c` names its evidence file; a replay check finds none bare | `TC-7.2-01-…md` … `TC-7.2-04-…md` |
| 1 | V7 | **Closed (R2-8).** `WriteWikiPageRequest` said "one page of a Lab Wiki" after the Factory path became its caller | Docstring names both wikis | `write_wiki_page_request.py:14` |
| 1 | V8 | **Accepted (R2-9), low.** Two of the four AC 4 wordings are pre-7.2 text; they pass without this Story | Kept: `test_skill_holdouts.py` requires both phrases in every Role skill | `test_operations_director_skill_wiki.py:54-62` |
| 2 | R2-1 | **Closed.** A refused fold wrote the page and its `log.md` line before `_close` could refuse, so `CF101` left a page the caller never asked for | Every refusal moved into `_settle`, called before `replace_page`; page → log → close → index stays the write order | `write_wiki_page_usecase.py:55`, `:84`; tests `test_should_write_no_page_and_no_log_line_when_a_fold_is_refused`, `test_should_refuse_a_fold_when_the_proposal_was_declined` |
| 2 | R2-2 | **Closed.** `_closed_by` matched the derived key only, and a decline writes that key, so a declined proposal read as the write's own retry and its content was written | A retry needs the existing close's `result: merged` and the same `page`; anything else answers `CF101` before any write | `write_wiki_page_usecase.py:97-107`; test `test_should_refuse_a_fold_when_the_proposal_was_declined` |
| 2 | R2-3 | **Closed.** `wiki decline` ignored the record it had already written under its key: a retry answered `CF101`, and a retry with another reason never answered `CF104` | The close is read under `close_request_id` first: same reason answers its id, another reason `CF104`, a merged close `CF101`, an unrelated closer falls through to `close_problem` | `decline_wiki_proposal_usecase.py:39`, `:61`; tests `test_should_return_the_first_close_when_the_decline_retries`, `test_should_refuse_cf104_when_the_decline_retries_with_another_reason` |
| 2 | R2-4 | **Closed.** The lint notice key held page and kind but not the finding's target, so two broken links on one page collapsed and the second write's `CF104` was swallowed | `WikiProblem.target` carries the page, index entry or resolved link; the key names it through `_key_part` | `shared/domain/rules/wiki_lint.py:37`; `lint_wikis_usecase.py:106`; test `test_should_write_one_notice_per_broken_link_when_a_page_has_two` |
| 2 | R2-5 | **Closed.** One wiki that did not read still recorded the day, so that wiki went unlinted for the rest of the day | `_findings` answers None on a read fault and the day is saved only when every folder read; the warning names the fault | `lint_wikis_usecase.py:57`, `:69`; test `test_should_lint_again_when_a_wiki_could_not_be_read` |
| 2 | R2-6 | **Closed, with a disagreement.** A retried `wiki write` appended a second log line and archive copy. B6 asks for a `request_id` lookup and `CF104`; a page write has no record of its own and neither record schema may carry the caller's id | A retry is recognised from the close record when `closes` is set, else from the page text and the last `log.md` line. Same input writes nothing; a differing retry rewrites and cannot answer `CF104`. See the Implementation Notes | `write_wiki_page_usecase.py:84`, `:114`; test `test_should_write_one_log_line_when_the_same_write_is_retried` |
| 2 | R2-7 | **Closed.** V3: a relative link was compared at the wiki root | `_resolve` joins the link to the page's folder | `shared/domain/rules/wiki_lint.py:145`; tests `test_should_resolve_a_link_from_the_pages_own_folder_when_a_page_is_linted`, `test_should_name_the_resolved_page_when_a_relative_link_names_none` |
| 2 | R2-8 | **Closed.** V1, V2, V7: the note said a decline after a merge answers `CF104`; `open_proposals` had no caller; the request docstring said "Lab Wiki" only | Note now says `CF101`; `open_proposals` and its test deleted; docstring names both wikis. The `_catalog.json` writer note for `wiki.proposal-closed` also names both commands, rendered to two lines | `spec-7-2-librarian-wiki.md:133`; `shared/domain/rules/wiki.py:99`; `shared/domain/rules/test_wiki.py`; `write_wiki_page_request.py:14`; `02-factory-records/_catalog.json:1969` |
| 2 | R2-9 | **Accepted.** V8: two of the four AC 4 wordings are pre-7.2 text | Kept: `test_skill_holdouts.py` requires both phrases in every Role skill, so they cannot be replaced | `test_operations_director_skill_wiki.py:54-62`; `test_skill_holdouts.py:10-11` |
| 2 | R2-10 | **Superseded by R3-1 and R3-2.** V4, V5, V6: the four UAT cases shared one `SESSION_PID` across Roles and several `grep -c` lines omitted their evidence file | Round 3 repaired all four cases | `tests/uat/testcases/TC-7.2-01-…md` … `TC-7.2-04-…md` |
| 2 | R2-11 | **Closed, supersedes R2-3.** `wiki decline` ignored its own `request_id`, the contract's idempotency key, and derived `<agent>:wiki-close:<proposal>` instead | The declined close carries the caller's `request_id`; the store answers the first record on a same-field repeat and raises `CF104` on another reason; a proposal closed under another id answers `CF101`. The merged close keeps the derived key, and the write path still recognises it | `decline_wiki_proposal_usecase.py:35`, `:44`; tests `test_should_record_the_reason_when_the_librarian_declines_a_lesson_without_evidence`, `test_should_return_the_first_close_when_the_decline_retries`, `test_should_refuse_cf104_when_the_decline_retries_with_another_reason`, `test_should_refuse_a_decline_when_the_proposal_was_merged` |
| 2 | R2-12 | **Closed, supersedes R2-4.** The notice key spelled out page, kind and target, so a long page and target passed the schema's 128-character `requestId` and the notice was dropped with a logged refusal | The key keeps the readable `runner:wiki-lint:<day>:<folder>` prefix and ends in twelve hex of a sha256 over page, kind and target | `lint_wikis_usecase.py:37`, `:109`, `:134`; test `test_should_fit_a_notice_key_in_the_schema_limit_when_the_page_and_target_are_long` |
| 2 | R2-13 | **Closed round 4.** `TC-7.2-04` and `test-plan.md:469` named the un-hashed lint key | The case recomputes the hex and asserts the exact key for both wikis, and asserts both lengths ≤ 128; the plan row names the digest shape | `tests/uat/testcases/TC-7.2-04-…md:120-145`; `tests/uat/test-plan.md:469` |
| 2 | R2-14 | **Closed, reverts R2-11.** F1 keyed the declined close on the caller's `request_id`; the design (`modules.md:243`, `_catalog.json:1982`) and the UAT fix `<agent>:wiki-close:<proposal id>`, and the product diverged | The derived key is back: a retry with the same reason answers the first record, another reason `CF104`, a merged close `CF101`, another key `CF101`. The proposal's clause 1 now states both keys plainly: the record keeps the derived key, the input `request_id` is the caller's retry token | `decline_wiki_proposal_usecase.py:39`, `:62`; tests `test_should_record_the_reason_when_the_librarian_declines_a_lesson_without_evidence`, `test_should_return_the_first_close_when_the_decline_retries`, `test_should_refuse_cf104_when_the_decline_retries_with_another_reason`, `test_should_refuse_a_decline_when_the_proposal_was_merged` |
| 3 | R3-1 | **Closed.** V4/V5: two or three Roles shared one registered pid, so the binder answered the last one and the refusal legs were served | Each Role has its own long-lived subshell; the case shell registers no Role; a `kill -0` check proves the pid live | `TC-7.2-01-…md:46-68`; `TC-7.2-02-…md:56-85`; `TC-7.2-03-…md:75-95`; `TC-7.2-04-…md:51-68` |
| 3 | R3-2 | **Closed.** V6: nine verifies read stdin | Every `grep -c` names its evidence file; a replay check over the four files reports none bare | `TC-7.2-01-…md` … `TC-7.2-04-…md` |
| 3 | R3-3 | **Closed round 4.** The case asserted a spelled-out key; the cap leg could not count ten | Keys assert the digest shape from R2-12; the Lab target is still the resolved `testing/notes/gone.md`; the cap leg replaces the index so twelve findings write ten distinct notices | `TC-7.2-04-…md:103-200`; `lint_wikis_usecase.py:109` |
| 3 | R3-4 | **Closed.** The case expected `CF101` on a second decline, which round 2 changed | The same decline retried answers the first record id; another reason answers `CF104`; the log keeps one close | `TC-7.2-03-…md:103-185`; `decline_wiki_proposal_usecase.py:39` |
| 3 | R3-5 | **Closed.** Three new product behaviours had no UAT line | `TC-7.2-02` asserts a Role refusal leaves no page, log line or index; `TC-7.2-01` asserts a retry adds no log line and no archive copy; `TC-7.2-03` asserts a refused fold of a declined proposal writes nothing | `TC-7.2-02-…md:93-157`; `TC-7.2-01-…md:129-159`; `TC-7.2-03-…md:131-185` |
| 3 | R3-6 | **Closed.** RETRO-5-04 asked for a by-hand pre-run check | Five classes run over the four cases; the seeded record and both notice keys pass the shipped schemas, and every `celestia` call runs inside a registered shell | this spec, "Round 3" |
| 3 | R3-7 | **Open.** `agent.wiki.decline` requires a `request_id` and `_api.json` calls it the idempotency key (`CF104` on reuse with other input), but the use case ignores it and keys the close `<agent>:wiki-close:<proposal id>`; one `request_id` reused for two proposals writes both closes | Name the proposal id as the key in the command's description, or store and compare the caller's id | `decline_wiki_proposal_usecase.py:40`; `_api.json` `agent.wiki.decline` input |
| 3 | R3-8 | **Closed by R2-12.** A notice key was not truncated, so a long page plus target passed the 128-character `requestId` limit | The key's tail is twelve hex of a sha256, so its length no longer depends on the page or target | `lint_wikis_usecase.py:109`, `:134` |
| 4 | R4-1 | **Closed.** The case and plan still named the un-hashed key after R2-12 | The case computes the expected hex in its verify lines, asserts the exact Factory and Lab keys and `lint_keys 2` + `lengths_ok True`; the plan row names the digest shape | `TC-7.2-04-…md:120-150`; `test-plan.md:469` |
| 5 | R5-1 | **Closed.** D-7202-01: `TC-7.2-02:156` counted `proposal_id` in the decline `--help` and expected `1`; the schema names it twice | The verify proves `request_id`, `proposal_id` and `reason` are present at least once; replayed on the run's help file it prints `True`, and `False` without `proposal_id` | `TC-7.2-02-…md:156` |
| 5 | R5-2 | **Closed.** D-7204-01: block 4 rewrote `wiki/index.md` with no journal line and no restart, so the runner rejected the edit and the cap leg read the old index | Block 4 journals the path and restarts, as block 1 does; a verify asserts the three exit lines | `TC-7.2-04-…md:174-190` |
| 5 | R5-3 | **Closed by the product revert.** D-7203-02 is void: with the derived `<agent>:wiki-close:<proposal id>` key, the second decline with another reason answers `CF104`, which is what the case asserts | No case change; the case is unchanged | `decline_wiki_proposal_usecase.py`; `TC-7.2-03-…md:180` |
