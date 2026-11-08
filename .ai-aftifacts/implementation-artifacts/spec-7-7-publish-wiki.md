---
title: '7.7 Publish the Factory Wiki to `staging`'
type: 'feature'
created: '2026-11-08'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: '571c78a'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/README.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/git.md'
---

## Intent

**Problem:** the Factory Wiki lives only in `.factory/wiki/` on `factory/state`, so the knowledge the
Factory earned never reaches the product repo. FR-22 and AD-4 say it must be shared knowledge of the
repo: the runner publishes it to `factory_wiki_path` on `staging`, so it reaches `main` with each Release.
Nothing publishes it, no rule keeps a publish to that path, and no digest stops an unchanged Wiki from
being copied again.

**Approach:** a `publishing` gate compares the content digest of `.factory/wiki/` with
`registry/wiki-publish.json` and sends `PublishWikiCommand` only when it changed — before the daily review
on the same `loop` tick, and after a merged Retro PR, which sends the command itself. The handler copies
the Factory Wiki into the gate's `merge/` worktree on `wiki/<date>`, commits, pushes, opens one PR to
`staging`, refuses any path outside `factory_wiki_path` with `CF412` naming it, posts `factory/graded` and
squash-merges. The outside key is `wiki:<date>:<sha>`; a cut publish is finished from the open PR on the
next trigger.

## Boundaries & Constraints

**Always:** only `.factory/wiki/` is read (never `labs/<lab-id>/wiki/`, never `.factory/wiki/archive/`);
one publish branch per local day, `wiki/<date>`, one PR to `staging`; every changed path passes
`wiki_publish_only(paths, factory_wiki_path)` before the push and again before the merge, and the refusal
names the first offender; the check run is `factory/graded` with `external_id` = the key; the merge is a
squash at the checked head (`--match-head-commit`); the digest is recorded only after the merge, and a
pending entry is written before the push; an unchanged digest writes nothing and calls no `git` or `gh`;
the trigger is the `publishing` `loop` entry, which runs before `knowledge.daily-review`.

**Never:** no Agent writes `factory_wiki_path` (`CF202`), no design change to the Protected-path guard, no
new record kind, no new `CF` code, no Lab Wiki published, no second PR for a publish that was cut, no
`staging` sync or board write from this path, no commit or push from the `publish` gate when the content
is the digest already published.

## I/O & Edge-Case Matrix

| Input / state | Answer |
| --- | --- |
| Digest differs from `registry/wiki-publish.json` | one branch, one PR to `staging`, one `factory/graded`, one squash merge |
| Digest equals the published digest | nothing: no `git`, no `gh`, no state write |
| A publish was cut (`pending` set) and its PR is open | the PR is finished at its head; no second branch or PR |
| A publish was cut and its PR already merged | the digest is recorded, no second merge |
| A publish was cut and no PR names the branch | the pending entry is cleared; the next trigger cuts a fresh publish |
| The day already published (branch `wiki/<date>` exists) | the new commit starts on the day branch, so the push is a fast-forward |
| A page name would land outside `factory_wiki_path` | `CF412` naming it; nothing pushed |
| The PR diff holds a path outside the prefix | `CF412` naming it; no check run, no merge |
| `.factory/wiki/` has no page | the empty digest is recorded, no branch |
| `factory_wiki_path` is empty | `CF604` before any read, naming the key |
| A Lab Wiki page changed and the Factory Wiki did not | nothing published |
| A merged Retro PR | `PublishWikiCommand("retro")`; the digest decides whether anything happens |

## Code Map

- `shared/domain/rules/wiki_publish.py` — `wiki_publish_only` (`:18`) mirrors `plan_pr_only.py`;
  `wiki_branch` (`:28`), `wiki_key` (`:33`), `wiki_digest` (`:38`), the prefix match `_under` (`:50`)
- `shared/domain/rules/plan_pr_only.py` — the rule this one mirrors: returns the first offender, not a bool
- `shared/domain/types/wiki_publish.py` — `WikiPublishPending`, `WikiPublishState`
- `shared/domain/repositories/wiki_publish_repository.py`, `shared/files/repositories/json_wiki_publish_repository.py`
  — `registry/wiki-publish.json`, runner-only, like `json_wiki_lint_day_repository.py`
- `shared/domain/types/factory_home.py` — `wiki_publish_file` (`:59`)
- `modules/publishing/usecases/wiki_pages.py` — `factory_wiki_pages`: `page_names` plus `index.md` and
  `log.md`; `page_names` already skips `archive/` and every Lab folder
- `modules/publishing/usecases/publish_wiki_usecase.py` — the digest gate, `loop`
- `modules/publishing/commands/publish_wiki_command.py` — `{reason}`, as `modules.md:196` writes it
- `modules/publishing/commands/handlers/publish_wiki_handler.py` — `_cut` (`:92`), `_finish` (`:115`),
  `_open` (`:131`), `_merge` (`:148`), `_check_paths` (`:179`), `_copy` (`:189`), `_worktree` (`:200`)
- `modules/publishing/publishing_controller.py` — the `loop` order: prepare → publish wiki → board → commit
- `modules/delivery/usecases/execute_request_usecase.py` — `_publish_wiki` after the Retro merge, beside
  `_epic_restart` (`:1235`)
- `apps/runner_app.py` — `_publishing_controller` (`:1111`), `PublishWikiHandler` in `_command_handlers`
- `tests/uat/harness/story-3-7/` — the scratch home with a local bare `origin` and a stand-in `gh`
- Reuse, do not change: `staging_move_harmless` already treats a `factory_wiki_path` move as harmless
  (`shared/domain/rules/staging_move.py`), so a Story merge is not `stale-base` after a publish.

## Tasks & Acceptance

- [ ] AC 1: the daily run's `loop` compares the digest of `.factory/wiki/` with the last published digest
      and, when it changed, publishes on `wiki/<date>` to `staging`, posts `factory/graded` and
      squash-merges.
- [ ] AC 2: a cut publish is finished by the next trigger from the open PR found by `wiki:<date>:<sha>`.
- [ ] AC 3: every path of a publish passes `wiki_publish_only`; the first offender is refused `CF412`.
- [ ] AC 4: Lab Wikis are never published, and an unchanged digest writes nothing.
- [ ] AC 5: every Agent write to `factory_wiki_path` stays denied.
- [ ] AC 6: the Operations Director's `## Wiki` says the runner publishes and the OD does not.

Named tests, by acceptance criterion and seam:

| AC | Seam | Named tests |
| --- | --- | --- |
| 1 | `publish_wiki_usecase.py`, `publish_wiki_handler.py:92`, `:148` | `test_should_send_one_publish_when_the_factory_wiki_changed_since_the_last_publish`, `test_should_copy_only_the_factory_wiki_path_when_a_publish_is_cut`, `test_should_push_the_day_branch_and_open_one_pr_to_staging_when_a_publish_is_cut`, `test_should_post_factory_graded_and_squash_merge_at_the_head_when_the_publish_lands`, `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed` |
| 2 | `publish_wiki_handler.py:115` | `test_should_finish_the_open_pr_when_a_cut_publish_was_left_pending`, `test_should_record_the_digest_without_a_merge_when_the_pending_pr_merged_already`, `test_should_clear_the_pending_cut_when_no_open_pr_names_it`, `test_should_send_the_publish_again_when_a_cut_publish_was_left_pending`, `test_should_keep_the_digest_when_the_merge_is_refused` |
| 3 | `wiki_publish.py:18`, `publish_wiki_handler.py:179`, `:148` | `test_should_answer_none_when_every_path_is_under_the_prefix`, `test_should_name_the_first_path_outside_the_prefix_when_the_publish_changes_one`, `test_should_refuse_cf412_naming_the_first_path_outside_the_prefix_when_the_publish_changes_one` |
| 4 | `wiki_pages.py`, `publish_wiki_usecase.py` | `test_should_read_no_lab_wiki_page_when_a_lab_wiki_has_pages`, `test_should_read_no_archived_page_when_the_factory_wiki_kept_old_versions`, `test_should_copy_no_lab_wiki_page_when_a_lab_wiki_has_pages`, `test_should_send_nothing_when_the_factory_wiki_digest_is_the_published_one`, `test_should_send_nothing_when_a_second_trigger_finds_the_same_pages`, `test_should_write_nothing_when_the_digest_is_the_published_one`, `test_should_refuse_cf604_when_the_wiki_path_is_empty` |
| 5 | `protected_path.py:may_write` | `test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` (already covered every Role on `docs/wiki/index.md`; no second case) |
| 6 | `skills/factory-operations-director/SKILL.md` `## Wiki` | `test_should_name_the_runner_publish_and_the_no_publish_rule_when_the_od_reads_the_wiki_section` |

## Implementation Notes

- **The gate lives in `publishing.loop`, before `knowledge.daily-review`.** `entries["loop"]` is built in
  registration order and `config_is_good` registers `publishing.*` before the knowledge entries
  (`apps/runner_app.py`), so the publish answer exists by the time the Operations Director is rung. A
  second sender keeps the "after a merged Retro PR" edge: `_merge_retro` sends `PublishWikiCommand`
  after the merge, and a refusal there is only logged, because the digest gate retries on the next loop.
- **The digest is over `(name, text)`, not over the folder.** `wiki_digest` (`wiki_publish.py:38`) sorts
  the names and hashes `name \x1f text \x1f`, so re-reading a directory in another order does not
  publish, and moving a page does. `page_names` already skips `archive/` and every `labs/<lab>/wiki`, so
  no Lab Wiki can enter the copy by construction, and `factory_wiki_pages` adds only `index.md` and
  `log.md`.
- **A cut is durable before its first network write.** `_cut` commits, checks the paths, writes the
  `pending` entry and only then pushes: a crash after the push leaves `wiki:<date>:<sha>` in
  `registry/wiki-publish.json`, which is what `_finish` looks the PR up by. The order is pinned as one
  list by `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed`:
  save pending → push → check run → merge → save digest. The digest recorded on the finish is
  `pending.digest`, the content that was copied, not the content at the next trigger, because the
  Operations Director may write while a publish waits; a refused merge saves no digest, so the next
  trigger finishes the same cut (`test_should_keep_the_digest_when_the_merge_is_refused`).
- **One branch per day, not one publish per day.** `wiki/<date>` is AD-7's branch name. When the day
  branch already exists, `_worktree` starts the new commit on it, so the push is a fast-forward and the
  new PR's diff holds only what changed since the first publish of that day.
- **Only the PR merge is authorised by `factory/graded`.** The check is posted at the head just merged,
  with `external_id` = `wiki:<date>:<sha>`, and the merge names that head, as `ExecuteRequestUseCase`
  does for a Story (`_merge_pr`, `:1937`). `_merge` posts the check before it calls `merge_pr`, and the
  ordering test asserts both calls name the same head.
- **`CF412` is reused, not added.** `designs/01-project-structure/error-codes.md` has one "path outside
  the PR kind" code per kind (Plan, Retro) and none for a Wiki publish. A new code would be a design
  change, so the refusal carries `CF412` with the Wiki's own message naming the offender, as `epics.md`
  asks. Reported as a design gap below.
- **The published folder is replaced, not merged.** `_copy` deletes `factory_wiki_path` in the worktree
  before writing, so a page the Librarian removed leaves the product repo too, and no stale page survives
  a publish.
- **The empty Wiki records an empty digest.** A home where nobody wrote the Factory Wiki (`pages == {}`)
  records `wiki_digest({})` and creates no branch; otherwise the gate would send a command on every
  tick. This is the only state write a gate-adjacent path makes without a publish.
- **Protected path is unchanged.** `guard_paths` feeds `may_write` the configured `factory_wiki_path`,
  and it is refused to every Role, so the existing hook already covers the published copy;
  `test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` runs every Role over
  `docs/wiki/index.md`, and `story_pr_offenders` still makes another PR that touches it Bronze.

## Deviations & design gaps

- **The sender is `publishing.loop`, not the `clocks` daily timer.** `modules.md:100` writes
  `StartDailyReviewUseCase` on the `clocks` `daily` timer, and `modules.md:107` lists `clocks` as the
  `PublishWikiCommand` sender. Story 7.3 already moved the daily review to `knowledge.daily-review` on
  the `loop` timer, so the publish gate follows it there, as row `:196` allows; the daily sender row
  `:107` is now stale for this command. Design correction is the leader's call.
- **No `CF` code names a Wiki publish path refusal.** `error-codes.md` has `CF412` for a Plan PR path and
  the Retro rule reuses it too; this Story reuses `CF412` with its own message. A dedicated code would be
  a design change, and this Story makes none.
- **`modules.md:196` says "when `.factory/wiki/` changed since the last publish" but names no store.**
  The digest lives in `registry/wiki-publish.json`, like `registry/wiki-lint.json` for the lint day.


## Verification

Independent verifier run, 2026-11-08, branch `feat/7-7-wiki-publish`, working tree uncommitted. No
product edit was kept: each falsification mutated one file, ran the named tests, and restored the file
from a copy. A builder fix round changed the handler tests while this round ran; every number below is
read from the tree after it, which holds 12 modified and 18 untracked paths (one untracked path is the VM
run folder `tests/uat/run/2026-11-08-03/`).

**Gates**, run over the working tree:

| Command | Result |
| --- | --- |
| `ruff format --check` | PASS: 1084 files already formatted |
| `ruff check` | PASS: All checks passed |
| `pytest` | PASS: 5745 passed in 308 s, 0 failed. The builder's one failure (`test_should_merge_when_staging_moved_only_by_a_done_status_line`) did not recur |
| `node --test "installer/**/test_*.mjs"` | PASS: 36 pass, 0 fail |

Counts: baseline 5692, current 5745 after fix round 1, so the Story adds 53 tests.

| Suite | Tests |
| --- | --- |
| `shared/domain/rules/test_wiki_publish.py` | 13 |
| `shared/files/repositories/test_json_wiki_publish_repository.py` | 6 |
| `modules/publishing/usecases/test_publish_wiki_usecase.py` | 4 |
| `modules/publishing/usecases/test_wiki_pages.py` | 4 |
| `modules/publishing/commands/handlers/test_publish_wiki_handler.py` | 14 |
| `shared/files/repositories/test_operations_director_skill_wiki_publish.py` | 8 |
| `modules/delivery/usecases/test_execute_request_usecase.py` | +3 (the Retro edge) |
| `shared/api/impl/test_main_untouched.py` | +1 (the second designed merge path) |

F8's seven-case duplicate is gone: `test_protected_path.py`'s
`test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` already runs every Role over
`docs/wiki/index.md`, so it is the one case kept.

### Falsification

Each row mutates the named line, then runs the named suite. A row that fails no test is a gap.

| Seam | Mutation | Result |
| --- | --- | --- |
| Path rule, `wiki_publish.py:18` | `wiki_publish_only` answers `None` | 4 fail: the 3 refusal tests and the handler `CF412` test |
| Path rule before push, `publish_wiki_handler.py:179` | `_check_paths` returns at once | 1 fail: `test_should_refuse_cf412_...` (it asserts no push and no state write) |
| Digest shape, `wiki_publish.py:38` | drop the page name from the hash | 2 fail: the move test and the pinned digest |
| Digest gate, `publish_wiki_usecase.py:44` | delete the `wiki-current` return | 2 fail: both no-send tests |
| Digest gate, `publish_wiki_handler.py:96` | delete the `digest == state.digest` return | 1 fail: `test_should_write_nothing_when_the_digest_is_the_published_one` |
| Lab exclusion, `wiki_pages.py:17` | read every folder with its own text | 2 fail: the `wiki_pages` and the handler Lab tests. A first attempt that reused the Factory folder for text passed, which proves nothing; the second attempt is the falsifier |
| Branch name, `wiki_publish.py:28` | answer `wikis/<day>` | 1 fail: the rule test. The handler test still passes, because it compares against `wiki_branch(DAY)` (F10) |
| Outside key, `publish_wiki_handler.py:166,135` | empty `pending.key` in the check and the marker | 3 fail: push/PR, check/merge, and finish |
| Resume path, `publish_wiki_handler.py:87` | always `_cut`, never `_finish` | 3 fail: finish, already-merged, and no-open-PR |
| AC 5, `protected_path.py:172` | drop the `wiki` glob from the required-path check | 13 fail, including the pre-existing every-Role test and the new one |
| Check before merge, `publish_wiki_handler.py:165-169` | merge first, post the check second | 2 fail after fix round 1: the ordering case and the merge-refused case. Before fix round 1 the same mutation passed all 11 handler cases (F1) |
| Pending before push, `publish_wiki_handler.py:106-110` | push first, save pending second | 1 fail after fix round 1: `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed` (F2) |
| Digest after merge, `publish_wiki_handler.py:112-113` | save the digest before the merge | 2 fail after fix round 1: the ordering case and the merge-refused case (F2) |

### Findings and triage

| ID | Severity | Finding | Triage |
| --- | --- | --- | --- |
| F1 | High | No test fixes the order "post `factory/graded`, then merge". Swapping the two passes all 11 handler tests. AC 1 and AD-16 say the check authorises the merge. | **Closed fix round 1.** `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed` records one list and asserts the exact sequence; the code already posted the check first, so no code change |
| F2 | High | No test fixes "pending before the push" or "digest only after the merge"; both mutations pass. `test_should_post_factory_graded_...` asserts the two saved states, not their order against `push` and `merge`. | **Closed fix round 1.** The ordering test asserts `save-pending, push, check, merge, save-digest`; `test_should_keep_the_digest_when_the_merge_is_refused` proves a refused merge saves no digest and the next trigger finishes the cut |
| F3 | High | `TC-7.7-02` Block C cannot produce its refusal. `start-harness.sh fresh` gives an empty Factory Wiki, `_cut` records `wiki_digest({})` and returns at `publish_wiki_handler.py:98`, so `_check_paths` never runs and the hand-pushed `src/stray.py` is never read. The case would fail at its last block. | **Fixed fix round 2.** Block C pushes the stray branch first, then writes one Factory Wiki page, so the gate cuts on the day branch that holds the stray path |
| F4 | Medium | Block C expects one refusal line (`1`), but the `loop` retries every 60 s and each retry refuses again, so the count can be 2 or more. | **Fixed fix round 2.** The Then asserts `refusal_naming >= 1` and pins the zero counts and the unchanged branch head |
| F5 | Medium | Block B greps the Lab `index.md` for `labs/lab-1/wiki/testing/lab-note.md`, but `index_text` (`wiki.py:140`) writes links relative to the Wiki folder, `testing/lab-note.md`. The count is 0, the case expects 1. | **Fixed fix round 2.** The grep names `testing/lab-note.md`, and the page file is checked on `factory/state` |
| F6 | Low | `TC-7.7-01` writes its second-loop evidence to `tc-7702-no-second-publish.txt`. | **Fixed fix round 2.** Renamed to `tc-7701-...` |
| F7 | Low | `TC-7.7-01` says the `external_id` sha is the PR head, but it prints only `head_sha_len` and never compares the two. | **Fixed fix round 2.** `key_sha_matches_head` compares the `external_id` suffix with `check["head_sha"]`, and the Then requires it `True` |
| F8 | Low | The +7 `test_should_refuse_every_role_when_a_published_wiki_page_is_written` duplicate `test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` (`test_protected_path.py:136`), which already checks `docs/wiki/index.md` for every `Role`. | **Closed fix round 1.** The duplicate is deleted; the older every-Role test is the one kept |
| F9 | Low | AC 2 says the next trigger finds the open PR "by its key `wiki:<date>:<sha>`". The code finds it by branch (`find_pr`, `publish_wiki_handler.py:117`) and never checks that `pr.head_sha` equals the pending key's sha. Under one branch per day this is equivalent, but the key does not do the lookup the AC names. | Accept as an AC-text/code mismatch or change the AC wording; no functional defect found |
| F10 | Low | The handler branch test compares against `wiki_branch(DAY)`, so a wrong prefix passes it. Only the rule test pins `wiki/<day>`. | Acceptable: the rule test and `TC-7.7-01` pin the shape |
| F11 | Info | `modules.md:107` still lists `clocks` as the `PublishWikiCommand` sender, and `modules.md:100` still puts the daily review on a `daily` timer. Confirmed against the file; the spec already reports this as a design gap. | Leader's call with `bmad-correct-course`; nothing to change in code |
| F12 | Info | No test covers `factory_wiki_path` empty (`CF604`, I/O matrix row) or the no-common-history refusal (`publish_wiki_handler.py:151`). | **Half closed fix round 1:** `test_should_refuse_cf604_when_the_wiki_path_is_empty` covers the empty path; the no-common-history refusal still has no case, and neither is an AC |
| F13 | Info | The Story 3.7 `fake-gh` ignores `--state open` for `pr list` and never removes a merged PR from `state["prs"]`, so a second publish on the same day would find a merged PR as open. Not exercised by either case. | Harness limit; name it in any future same-day case |
| F14 | High | Both cases waited on `grep -q '"digest": "' registry/wiki-publish.json`. The first `loop` tick on an empty Wiki already writes `wiki_digest({})`, which is the empty SHA-256 `e3b0c442…`, so the wait returned before the publish landed and `creates 1` could read 0. This one defect blocks both cases. Observed in run `2026-11-08-03`: `TC-7.7-01` read `creates 0` and `TC-7.7-02` Block A read `creates_before 0 creates_after 1`, both with `digest e3b0c442…` | **Fixed fix round 3.** The wait reads the state and breaks only on a digest that is non-empty and not `e3b0c442…`; a missing file and the empty digest both keep waiting. Pending a VM rerun |
| F15 | Medium | `start-harness.sh` truncated `evidence/runner.log` on every start, so Block C's second start erased the first blocks' log. The failure mode is silent: the case reads a file that no longer holds what it checked | **Fixed fix round 3.** A non-empty `runner.log` is moved to `runner.log.<utc-stamp>.prev` before the new runner starts, as the harness already does for the `gh` log |

### AC to seam to test

| AC | Code seam | Named tests | Status |
| --- | --- | --- | --- |
| 1 | `publish_wiki_usecase.py:40`, `publish_wiki_handler.py:92,148` | the 4 AC-1 tests, plus `test_should_record_the_empty_digest_without_a_branch_when_the_factory_wiki_has_no_page`, `test_should_start_the_second_publish_of_a_day_on_the_day_branch_when_it_published_already` and `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed` | Behaviour covered; F1 and F2 closed in fix round 1, the ordering test fails if the pending save, the push, the check or the merge move |
| 2 | `publish_wiki_handler.py:115` | 3 finish tests + `test_should_send_the_publish_again_when_a_cut_publish_was_left_pending` + `test_should_keep_the_digest_when_the_merge_is_refused` | Covered and falsified. AC text says "by its key"; code uses the branch (F9) |
| 3 | `wiki_publish.py:18`, `publish_wiki_handler.py:179,148` | 3 rule tests + the `CF412` handler test + `test_should_refuse_a_sibling_folder_that_only_shares_the_prefix_text_when_it_is_named` | Covered and falsified; the pre-push assertion holds |
| 4 | `wiki_pages.py:14`, `publish_wiki_usecase.py:44` | 2 Lab tests + 1 archive test + 3 no-send tests | Covered and falsified |
| 5 | `protected_path.py:may_write` (`:172`) | `test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` | Covered and falsified by the verifier (13 failures). The duplicate is removed (F8). The end-to-end `CF202` answer comes from the existing guarding hook and its tests |
| 6 | `skills/factory-operations-director/SKILL.md` `## Wiki` | the 8-wording section test | Covered; a text test, so it proves the words, not the behaviour |

F1, F2, F8 and the `CF604` half of F12 are closed in fix round 1; the done verdict stays with the leader's review.

### Fix round 1 (2026-11-08)

No commit. Five changes, all in tests except none in the handler: the code already ordered the pending
save, the push, the check and the merge correctly, so F1 and F2 were test gaps, not defects.

| Item | Change |
| --- | --- |
| F2, pins F1 | `test_should_save_the_pending_publish_before_the_first_network_call_when_the_wiki_changed`: one `events` list, asserted `[save-pending, push, check, merge, save-digest]`, plus the two saved states and `checks[0].head_sha == merges[0].head_sha == HEAD` |
| F2 | `test_should_keep_the_digest_when_the_merge_is_refused`: the refused merge saves only the pending entry (no digest) with `CF403` raised, then the next trigger finishes the same cut at the same head and saves `pending.digest` |
| F1 | Checked the code: `_merge` posts `factory/graded` (`publish_wiki_handler.py`) before `merge_pr`, and both name the same head. The ordering test now fails if that swaps. No code change |
| F8 | Deleted the seven-case duplicate; `test_should_refuse_the_user_priorities_and_the_wiki_path_to_every_role` is the one case kept |
| F12 | `test_should_refuse_cf604_when_the_wiki_path_is_empty`: `CF604`, no `git` call, no commit, no state write |

**Gates, fix round 1**, over the working tree:

| Command | Result |
| --- | --- |
| `ruff format --check` | PASS: 1084 files already formatted |
| `ruff check` | PASS: All checks passed |
| `pytest` | PASS: 5745 passed in 297 s, 0 failed |
| `node --test "installer/**/test_*.mjs"` | PASS: 36 pass, 0 fail |

### UAT validation

| Case | Proves | State |
| --- | --- | --- |
| `TC-7.7-01` | A content change makes one publish: one PR `--head wiki/<date> --base staging` with the runner marker and `wiki:<date>:<sha>`, one `factory/graded` with that key at the head, one squash merge with `--match-head-commit`, `docs/wiki/testing/publish.md` on `staging`, no `labs/` path, no second PR on an unchanged Wiki | **BLOCKED — fix pending a VM run.** The digest wait now skips the empty-Wiki digest, and the harness keeps the previous `runner.log`; neither is proven until the case runs |
| `TC-7.7-02` | An unchanged digest writes no state and opens no PR; a Lab-only write lands on `factory/state` and changes no digest; a publish whose diff holds a path outside `factory_wiki_path` is refused before any push, check or PR, and leaves no pending publish | **BLOCKED — fix pending a VM run.** The same digest wait and the log rotation apply; Block C's two-fact setup was fixed in round 2 and is still unproven |

BLOCKED for both, independent of the defects: real GitHub, the App token, the real `factory/graded`
ruleset and the User's product repo. The cases prove the runner's intent and its tree on a local
`origin`, never that GitHub accepts the check and merges the PR.

The VM harness can drive and observe this Story: no live Agent turn is needed, and the scratch home,
local bare `origin` and stand-in `gh` are the Story 3.7 ones. Run both cases in one guest, then stop
the VM.

### Fix round 2 (verifier, UAT cases, 2026-11-08)

The two case files changed; no product code changed. Each fix closes one verifier finding.

| ID | Change |
| --- | --- |
| F3 | `TC-7.7-02` Block C now pushes `wiki/<day>` with `src/stray.py` **first**, then writes one Factory Wiki page with `celestia wiki write`. The next loop starts the cut on `origin/wiki/<day>`, copies `docs/wiki/` there, and `_check_paths` refuses the diff that holds the stray path. Before the fix the fresh home recorded `wiki_digest({})` and returned before any check |
| F4 | The refusal Then no longer counts refusal lines. It asserts the stable facts: `pr_create 0`, `check_posts 0`, `merges 0`, `pending False`, `day_head_unchanged True`, `docs_wiki_on_day_branch 0`, and only `refusal_naming >= 1` |
| F5 | Block B greps the Lab `index.md` for `testing/lab-note.md`, the name `index_text` writes relative to the Wiki folder, and checks the page file exists on `factory/state` |
| F6 | The second-loop evidence file is `tc-7701-no-second-publish.txt` |
| F7 | `TC-7.7-01` prints `key_sha_matches_head`, comparing the `external_id` suffix with `check["head_sha"]`, and the Then requires it `True` |

**RETRO-5-04 by hand, four classes**, run against both case files after the fixes:

| Class | Check | Result |
| --- | --- | --- |
| A seeded Story id no schema accepts | the only id either case seeds is `write-session.py … 7-7`; it was matched against `_common.schema.json#/$defs/storyId` (`^([1-9][0-9]*-[1-9][0-9]*\|…)$`) with `re.fullmatch` | accepted (`7-7`). No record, plan or run line is seeded, so there is no other id to validate |
| A `grep` that cannot match the writer's separator | every pattern replayed against content from the real writer: a `fake-gh` log line (`json.dumps` defaults, so `"argv": ["pr", "create", …]`), a state file from `JsonWikiPublishRepository.save` (`indent=2`, so `"digest": "`, `"pending"`), a Lab index from `index_text` (`- [testing/lab-note.md](testing/lab-note.md)`, one line), a `git ls-tree` line, and a `logger.exception` traceback carrying the `FactoryError` message | 6 of 6 hit their value: `"pr", "create"`, `"digest": "`, `"pending"`, `testing/lab-note.md`, `^docs/wiki/…$`, `changes src/stray.py` |
| An answer field read outside `data` | no block parses a CLI answer. The three `celestia wiki write` calls print the raw answer to an evidence file; the parsed inputs are the stand-in `gh` log, `registry/wiki-publish.json`, `runner.log`, the branch tree and the two head files | pass |
| A seed written after the runner loaded its journal | the Factory page is written through `celestia` (journaled by `FileWriteJournal`), `write-session.py` writes `registry/sessions.json` (outside the committed tree), and the stray commit is pushed to `origin`, not to `factory/state` | pass |

Both case files were also syntax-checked: 15 bash blocks pass `bash -n` and the 6 embedded Python blocks
parse with `ast.parse`.

**Gates after fix round 2**, over the working tree (the same tree as fix round 1, plus the two case
files and this spec):

| Command | Result |
| --- | --- |
| `ruff format --check` | PASS: 1084 files already formatted |
| `ruff check` | PASS: All checks passed |
| `pytest` | PASS: 5745 passed in 308 s, 0 failed |
| `node --test "installer/**/test_*.mjs"` | PASS: 36 pass, 0 fail |

No AC is marked done: the two cases are still NOT RUN, and the VM run is the Story's last step.

### Fix round 3 (verifier, digest wait and runner log, 2026-11-08)

Both cases were BLOCKED by one wait: the state file exists from the first `loop` tick with the empty
Wiki's digest, so `grep '"digest": "'` succeeded before any publish. The harness also overwrote
`evidence/runner.log` on a second start, which hid the first blocks' output.

| Finding | Change |
| --- | --- |
| F14, `TC-7.7-01:67-74` | the wait reads `registry/wiki-publish.json` and breaks only when the digest is non-empty and not the empty SHA-256; `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` is named in the block. A missing file waits |
| F14, `TC-7.7-02:62-68` | the same wait replaces Block A's `grep` |
| F15, `start-harness.sh:28-35` | a non-empty `evidence/runner.log` is moved to `runner.log.<utc-stamp>.prev` before the new runner starts |

**Observed before the fix**, VM run `2026-11-08-03` (its evidence is in `tests/uat/run/2026-11-08-03/`):
`TC-7.7-01` read `digest_len 64`, `pending False`, `creates 0`, then `creates_before=0 creates_after=1` on
the second-loop check; `TC-7.7-02` Block A read `creates_before 0 creates_after 1` with digest `e3b0c442…`,
and Block B then read `digest_unchanged False` because it compared against that early state. Block C read
`refusal_naming 2` with `pr_create 0`, `check_posts 0`, `merges 0`, `pending False`,
`day_head_unchanged True`, `docs_wiki_on_day_branch 0`, and Block B read `lab_page_exit=0` with index
count `1`. So the F3, F4 and F5 fixes hold on the VM; the digest wait is the one defect left.

The empty-digest literal is checked against the product: `wiki_digest({})` is that string, and a content
digest differs (`21715c9d…` for `index.md = "# Index\n"`). The wait body was replayed against three
states: a missing file waits, the empty digest waits, a content digest breaks. The rotation was replayed
on a scratch `RUN_DIR`: the old log moves to `.prev` and the new start writes a fresh `runner.log`.

**RETRO-5-04 by hand, four classes**, re-run over the changed blocks:

| Class | Check | Result |
| --- | --- | --- |
| A seeded Story id no schema accepts | unchanged: the only seed is `7-7`, which the `storyId` pattern accepts | pass |
| A `grep` that cannot match the writer's separator | the two changed waits no longer grep; they parse the state with `json.load`, so a separator cannot break them. The remaining greps were replayed in round 2 and none changed | pass |
| An answer field read outside `data` | no block parses a CLI answer | pass |
| A seed written after the runner loaded its journal | unchanged; the rotation moves a log file, not a seed | pass |

**Gates after fix round 3**, over the working tree:

| Command | Result |
| --- | --- |
| `ruff format --check` | PASS: 1084 files already formatted |
| `ruff check` | PASS: All checks passed |
| `pytest` | PASS: 5745 passed in 264 s, 0 failed |
| `node --test "installer/**/test_*.mjs"` | PASS: 36 pass, 0 fail |

Case syntax after the change: 15 bash blocks pass `bash -n`, `sh -n` passes on `start-harness.sh`, and the
6 embedded Python blocks parse. Both cases stay **BLOCKED**: the fix is not proven until the VM run.

## Design Notes

The gate and the handler both read the Wiki, and both must read it the same way, so `wiki_pages.py` is the
one reader. The handler re-checks the digest it is handed, because a `retro` send can arrive after the
`loop` gate already published the same content: the re-check is what makes a duplicate send free, not a
second guard in the caller.
