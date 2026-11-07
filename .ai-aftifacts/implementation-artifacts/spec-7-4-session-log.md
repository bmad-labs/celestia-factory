---
title: '7.4 Agent work review from session logs'
type: 'feature'
created: '2026-11-07'
status: 'done'
route: 'dispatch'
review_loop_iteration: 1
baseline_commit: '92cd31d'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/epics.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/ARCHITECTURE-SPINE.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.session-log.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/modules.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/01-project-structure/shared-domain.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/session.started.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/research/cost-limits.md'
---

## Intent

**Problem:** a costly or failed Story leaves a `cost.summary`, a grade and a Diary, and no way to see
what the Agent actually did. The transcript holds it, but a shared Agent's session is many MB and most of
it belongs to other Stories, so reading it whole costs more than the Story did.

**Approach:** `celestia session-log` cuts each of an Agent's sessions to one Story's run-state windows and
writes one JSONL slice file per session under the runner home, `~/.celestia/<repo>/slices/<story-id>/`,
outside every repository and worktree, then answers their absolute paths, entry counts and `compacted`
flags. Only the Operations Director may call it. Its skill says how to digest a
slice with a Haiku helper in chunks under 100K tokens, which Stories the daily review picks, what faults
it looks for, where each finding goes, and that a transcript lives 30 days while `sessions.jsonl` stays.

## Boundaries & Constraints

**Always:** one slice file per session of the named Agent, even with no turn inside the windows; slice by
entry `timestamp` against `[t_state, t_next_state)` windows built from `runs/<story>/state.jsonl`; keep
`user`, `assistant` and `system` entries plus every subagent file a kept `tool_use` started; mark a slice
`compacted: true` and keep the summary when a `compact_boundary` is kept; `CF102` when no transcript is
kept, naming the 30-day rule; `CF201` from the transport for every Role but the Operations Director;
slices go under the runner home, `slices/<story-id>/` beside `registry/` and `meter/`, never in
`gate/state` and never in a worktree (AD-10), so nothing is committed and no journal entry is needed.

**Never:** no `designs/` edit; no new record kind, schema, error code, snapshot or config key; no copy of a
transcript kept anywhere; no change to `sessions.jsonl`; no commit or push; `shared/domain/` stays
standard library only.

## I/O & Edge-Case Matrix

| Input | Answer |
| --- | --- |
| `{"agent_id": "lab-1-dev", "story_id": "7-4"}` and two sessions with transcripts | two slice files under `<home>/slices/7-4/lab-1-dev-7-4-0.jsonl`, `-1`, each with `session_id`, `path`, `entries`, `compacted` |
| The same call with no `story_id` | one slice file per session under `slices/<session-id>/`, so a whole-session read has a folder too |
| A slice written at all | nothing under `gate/state` and nothing in a worktree changes, so no commit and no journal entry sees it |
| A session whose every turn is outside the windows | one slice file with `entries: 0` |
| An entry of kind `attachment` or `api-request-*` inside a window | dropped |
| An entry at the window's start / at the next state's time | kept / dropped |
| A `compact_boundary` inside a window, with its summary | `compacted: true`, the summary kept, the boundary kept as a `system` entry |
| A kept `assistant` `tool_use` with a subagent file whose `.meta.json` names its id | the subagent's entries written after one `{"type":"subagent",...}` marker line |
| A subagent whose `toolUseId` belongs to a dropped turn | not written |
| `{"agent_id": "lab-1-dev"}` with no `story_id` | the whole session, one slice file |
| `{"agent_id": "lab-1-dev", "session_id": "<id>"}` | that session only |
| No `session.started` record, no `session_id` match, or a Story with no run-state move | `CF102` |
| Every transcript of the Agent deleted (older than 30 days) | `CF102` naming the 30-day rule; `sessions.jsonl` is untouched |
| Any Role but the Operations Director | `CF201`, no slice file written |
| A slice file already at the same path | replaced by this call |

## Code Map

- `runtime/celestia/shared/domain/rules/transcript_slice.py` — `Window`, `run_windows`, `in_window`,
  `kept_entries`, `crosses_compaction`, `started_tool_ids`, `entry_count`
- `runtime/celestia/shared/domain/repositories/transcript_repository.py` — `TranscriptRepository`
- `runtime/celestia/shared/files/repositories/claude_transcript_repository.py` —
  `ClaudeTranscriptRepository.find`, `.slice`
- `runtime/celestia/modules/reading/models/requests/session_log_request.py` — `SessionLogRequest`
- `runtime/celestia/modules/reading/models/presenters/transcript_slice_presenter.py` — `SliceFile`,
  `TranscriptSlicePresenter`
- `runtime/celestia/modules/reading/usecases/read_session_log_usecase.py` — `ReadSessionLogUseCase`
- `runtime/celestia/modules/reading/reading_controller.py`, `reading_module.py` — `agent.session-log`
- `runtime/celestia/apps/runner_app.py` — the use case built with the record store and the transcript
  repository on `home.claude_config`
- `skills/factory-operations-director/SKILL.md` — `## Session logs`, and `## Daily review`'s selection,
  fault list and finding destinations

## Tasks & Acceptance

- [x] AC 1: `celestia session-log` writes slice files of each session inside the Story's run-state
      windows, by `timestamp`, with only `user`, `assistant` and `system` entries plus the subagent files
      a kept tool call started, `compacted: true` with the summary across a `compact_boundary`, and
      answers the paths.
- [x] AC 2: every Role but the Operations Director is refused `CF201`.
- [x] AC 3: the Operations Director's skill digests a slice with a Haiku helper subagent in chunks under
      100K tokens, and reads raw turns only where the digest points.
- [x] AC 4: the daily review picks the costly, slow, rescued, capped, metric-moving, post-Proposal and
      per-Lab sample Stories, looks for the eight faults, and sends each finding to the report, a Lesson,
      a Wiki Proposal, an interview question or a Proposal.
- [x] AC 5: a transcript older than 30 days is gone and `sessions.jsonl` still names the session.

## Implementation Notes

- **The windows follow R54, because the design names them and does not define them.** AD-5 says "run-state
  windows (AD-11)" and `research/cost-limits.md:165` defines one as `[t_state, t_next_state)`. A window
  opens at a move into a running state (`RUNNING_STATES`, so not `parked` or `merged`) and closes at the
  next move out, so a parked and re-claimed Story has two windows and a running one stays open.
- **The slice path leaves the design's example on purpose, for safety.** `agent.session-log.md:76` shows
  `/work/operations-director/.slices/<agent>-<story>-0.jsonl`, inside the caller's worktree. The
  Operations Director may slice the App Validator's transcript, which can hold holdout text, and AD-10
  forbids that text from reaching anywhere it could be committed. A worktree is committed by an Agent, and
  `factory/state` is committed and pushed by the runner, so neither is safe. Slices therefore land in the
  runner home, `home.slices / <story-id>` = `~/.celestia/<repo>/slices/<story-id>/`, beside `registry/`
  and `meter/`, outside every git tree. No `story_id` means no Story folder, so the session id takes its
  place; the file name keeps the design's `<agent>-<label>-<index>.jsonl`, and `index` is the session's
  position among the sessions the query keeps, so a `session_id` query always ends `-0`.
- **No write-journal entry, because nothing committed changes.** The state guard only sees `gate/state`,
  and the runner home is not a repository, so a journal entry would guard nothing. `WriteJournal` was
  dropped from the use case. The files stay until the Operations Director deletes them; every
  `session-log` call rewrites the same names for the same Story.
- **The slice file's format is the one choice the design leaves open.** It is JSONL: the kept parent
  entries in file order, then for each linked subagent one marker line `{"type":"subagent",
  "tool_use_id": ..., "file": ...}` followed by that file's entries, all unchanged. `entries` counts the
  transcript lines and not the markers. A reader can then tell a helper's turns from the parent's, which a
  merged stream would lose.
- **`TranscriptRepository` gains `find` beside `slice`.** `shared-domain.md:112` fixes
  `slice(session_id, windows) -> entries`, which cannot say "no transcript kept" (`CF102`) apart from
  "every turn is outside the windows". `find(session_id)` answers the file or `None`, and the transcript
  path in `session.started` stays the record the design already names.
- **`slice` still takes the session id.** The implementation globs `projects/*/<session id>.jsonl` under
  the Factory config folder, so a resumed session with a moved slug still reads, and a 30-day deletion
  answers empty.
- **A line that does not parse is skipped.** A live session appends while the reader reads; the rest of
  the file is still the work. A missing file is not skipped: it is the `CF102` case.
- **Nothing new is stored.** No record kind, schema, error code, snapshot or config key; the 30-day rule
  is the `cleanupPeriodDays: 30` every settings template already pins (`runtime/settings/*.json:5`,
  AD-1), and `sessions.jsonl` is untouched.
- **The skill's command list already named `session-log`** (generated from `_api.json`), so only prose
  changed.

**Design gaps found, none invented around.** (1) `TranscriptRepository.slice` has no way to report a
missing transcript or a `compacted` flag; `find` was added and `compacted` is derived from the kept
entries. (2) The slice path's session-only shape, its folder and the slice file's format are unspecified;
the folder now differs from the design's worktree example for the AD-10 reason above, and the rest is
chosen from that one example. (3) "Run-state windows" is defined only in
`research/cost-limits.md:165`. No stored path, record field or `CF<NNN>` code was invented: the path
folder, the four result fields and every error come from `agent.session-log.md` and `.schema.json`.

**Two design statements the code does not follow, for `bmad-correct-course`:**

- `modules.md:314` `reading` says `Writes | nothing`. AD-5 and `agent.session-log.md` say the runner
  writes slice files, so this use case writes them under `slices/<story-id>/` in the runner home. That row should say
  the module writes no record but writes slice files.
- `agent.session-log.md:76` shows the slice inside the caller's worktree. The code writes it in the
  runner home instead, so the design's example path and its "in your worktree" wording need a
  `bmad-correct-course` change to `~/.celestia/<repo>/slices/<story-id>/` (AD-10). The `.slices/`
  gitignore gap the verifier found (V1-4) and the state-branch leak (V3-1) both close with that move: no
  worktree files, no committed files, no ignore rule, and no journal entry. The skill's delete rule is
  now enforceable: the Operations Director deletes a plain file in its own home, and no guard restores
  it.

## Verification

**Gates**, run on `feat/7-4-session-log` over the working tree, 2026-11-07:

| Command | Result |
| --- | --- |
| `ruff format --check` | 1061 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5610 passed, 0 failed. 92 of them are new in this Story, counted below |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail (Node 26) |

The 92 new cases sit in four new files plus one RPC case: `test_transcript_slice.py` 20,
`test_claude_transcript_repository.py` 5, `test_read_session_log_usecase.py` 14,
`test_operations_director_skill_session_log.py` 52 (collected: 91 in the four files), and
`test_rpc_server.py` gains `test_should_reach_the_handler_when_the_operations_director_calls_the_session_log`.
The edited reading tests only thread the fourth dependency through; no case was added there.

**Falsification.** Each mutation was applied to the working tree, the named tests run, then the file
restored. `git status` after the round matches the tree before it.

| Mutation | Result |
| --- | --- |
| `in_window`'s `moment < window.end` becomes `<=` (`transcript_slice.py`) | 1 fails: `test_should_keep_the_start_and_drop_the_end_when_a_moment_is_checked[60-False]` |
| The subagent link check drops `tool_use_id not in tool_ids` (`claude_transcript_repository.py`) | 1 fails: `test_should_drop_a_subagent_file_when_its_call_left_the_window` |
| "in chunks under 100K tokens" is cut from `## Session logs` (`SKILL.md`) | 1 fails: `test_should_chunk_the_digest_on_haiku_when_the_od_reads_the_digest_rule[chunks under 100K tokens]` |

**AC to test.**

| AC | Seam | Named tests | Gap |
| --- | --- | --- | --- |
| 1 | `read_session_log_usecase.py` `execute`, `_windows`, `_write`; `transcript_slice.py` `run_windows`, `kept_entries`; `claude_transcript_repository.py` `slice`, `_subagents` | the 20 rule cases, the 5 repository cases, the 14 use-case cases | The use case tests use a fake transcript store, so the file read, the subagent meta and the JSONL write are proven in `test_claude_transcript_repository.py` and `TC-7.4-01`, not in one test |
| 2 | `_refusal` in `rpc_server.py` (existing, driven by the catalog's `roles`) | `test_should_refuse_with_cf201_when_a_role_calls_a_command_of_another_role`, `test_should_reach_the_handler_when_the_operations_director_calls_the_session_log`, `test_agent_commands.py:69-70` | none: the catalog lists only `operations-director` |
| 3 | `skills/factory-operations-director/SKILL.md` `## Session logs` | 6 digest cases, 10 command/slice cases, 3 compaction cases | The digest itself is a live turn: `TC-7.4-02` is BLOCKED and the skill text is all a test can assert |
| 4 | same skill, `## Daily review` | 8 selection cases, 8 fault cases, 8 destination cases | The selection is made by the model; the five criteria and eight faults are asserted as text |
| 5 | same skill's retention paragraph, `runtime/settings/*.json:5` | 6 retention cases | The deletion is Claude Code's own sweep (AD-1); no test can age a real transcript 30 days |

**UAT**, cases `TC-7.4-01` and `TC-7.4-02`, indexed in `tests/uat/test-plan.md`. Neither has run: no VM
run was made for this Story. Both carry the harness gate line.

| Case | Proves | Status |
| --- | --- | --- |
| `TC-7.4-01` | AC 1 and 2 through the real runner and real `celestia session-log`: one slice file under the runner home at `slices/7-4/`, six entries (the `attachment` and post-merge turn gone, the subagent turns and the summary kept), `compacted: true`, and a Dev Agent refused `CF201` with no slice path | NOT RUN |
| `TC-7.4-02` | AC 3 and 4 through a live Operations Director turn: a Haiku helper per chunk under 100K tokens, raw turns only where the digest points, one of the five selection criteria named, and the finding in a named destination | BLOCKED (no harness runs a live turn) |

**Not verified.** No VM run; no live Operations Director turn, so the digest behaviour is proven only as
the skill text the model reads. The 30-day deletion is Claude Code's, not this code's.

### Independent verification — 2026-11-07

A second agent re-ran every gate on the working tree of `feat/7-4-session-log`, from builder commit
`92cd31d`, and made no product edit. The tree held the same 24 `git status` entries before and after
the falsification round.

| Command | Result |
| --- | --- |
| `ruff format --check` | 1061 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5610 passed, 0 failed (4 m 40 s) |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

**Counts.** `5610 - 92 = 5518`, the baseline. The 92 cases: 91 collected in the four new files (20 rule,
5 repository, 14 use case, 52 skill) plus one case in `test_rpc_server.py`. The builder's numbers hold.
The four gates were re-run after the round-3 move to `$FACTORY_HOME/slices/` and gave the same results.

**Falsification, five mutations, each killed and each restored.**

| Mutation | Killed by |
| --- | --- |
| `in_window` end boundary `<` becomes `<=` | `test_should_keep_the_start_and_drop_the_end_when_a_moment_is_checked[60-False]` |
| The subagent link drops `tool_use_id not in tool_ids` | `test_should_drop_a_subagent_file_when_its_call_left_the_window` |
| `crosses_compaction` always answers `False` | `test_should_flag_the_slice_and_keep_the_summary_when_a_boundary_is_kept`, `test_should_flag_the_slice_when_it_crosses_a_compaction` |
| The catalog's `agent.session-log` roles gain `dev` | `test_should_refuse_with_cf201_when_a_role_calls_a_command_of_another_role` |
| `in chunks under 100K tokens` is cut from `## Session logs` | `test_should_chunk_the_digest_on_haiku_when_the_od_reads_the_digest_rule[chunks under 100K tokens]` |

**AC to seam to test, as verified.**

| AC | Seam | Tests that kill a mutation | Left unproven |
| --- | --- | --- | --- |
| 1 | `transcript_slice.py`, `claude_transcript_repository.py` | 20 rule cases, 5 repository cases, 1 use-case case | no test joins the real repository to the use case; `TC-7.4-01` was written for that join and has not run |
| 2 | `rpc_server._refusal` and the catalog's `roles` | 2 RPC cases and 2 catalog cases; the role mutation is killed | none |
| 3 | `SKILL.md` `## Session logs` | 6 digest cases (the 100K mutation is killed) | a live digest turn: `TC-7.4-02` is BLOCKED |
| 4 | `SKILL.md` `## Daily review` | 8 selection, 8 fault and 8 destination cases | the model's own selection and routing |
| 5 | `SKILL.md` retention prose, `runtime/settings/*.json:5` | 6 retention cases assert the text; `cleanupPeriodDays: 30` is read in every settings template | the deletion itself, which is Claude Code's |

No case is vacuous. Two are weaker than they look, and both stay: the use-case cases use `FakeTranscripts`,
so the real file read is proven in the repository cases alone; and `ReadingController.session_log` has no
test of its own, because every RPC case binds `_echo` to `agent.session-log` and only
`test_reading_module.py` asserts the method is in the dict.

**Design conformance.** Every result field, the error set, the window rule, the entry kinds and the
`runs/<story>/slices/` path match `agent.session-log.md` and its schema; the presenter emits exactly
`session_id`, `path`, `entries` and `compacted`, and the schema's `additionalProperties: false` holds. `CF611` is now
unreachable because the method is built; `CF207` and `CF201` come from `_refusal`, `CF102` from the use
case. The four builder-recorded gaps are real, and two of them are code drift from the design:

1. `TranscriptRepository` had only `slice` (`shared-domain.md:112`). **Real gap.** `find` is a coherent
   fix, and it duplicates `ClaudeConfigRepository.has_transcript` (`shared-domain.md:106`) and the
   subagent walk in `shared/api/impl/claude_transcript_api.py:20` (Duplicated Code, no behaviour change).
2. The session-only slice path and the slice-file format are unspecified. **Real gap.** The JSONL plus
   one `{"type":"subagent",...}` marker line is a new de-facto contract the Operations Director skill
   relies on. Owned by `bmad-correct-course`, not by this Story.
3. "Run-state windows" is defined only in `research/cost-limits.md:165`. **Real gap:** AD-5 points at
   AD-11, and AD-11 is a single-writer table with no window rule.
4. `modules.md:314` says `reading` `Writes | nothing`. **Code drift, confirmed:** the use case writes
   slice files under the runner's state tree. The row must say it writes no record but writes slice files.

The slice folder moved again after fix round 1: the code writes `$FACTORY_HOME/slices/<story-or-session>/`
in the runner home, outside every repo and outside the state tree. That closes the AD-10 edge V3-1 raised —
a slice of the App Validator's transcript can no longer reach a worktree or the `factory/state` branch — and
removes the write-journal step the state tree needed. The design package still fixes the path only by its
worktree example, which stays a `bmad-correct-course` item.

Two smaller prose defects found, neither a behaviour bug: the file's `index` is the position among the
sessions a query keeps, not "the session's order among the Agent's sessions", so a `session_id` query
always ends `-0`; and a kept `compact_boundary` also keeps every `isCompactSummary` entry in the file,
including one outside the Story's windows.

**UAT.** Both cases are written and validated; neither has run.

`TC-7.4-01` now asserts the runner home path `slices/7-4/lab-1-dev-7-4-0.jsonl`. Its five seeded
records pass the shipped `run.state-changed` and `session.started` schemas, the `claimed` move now carries
`lab_id` and `sha`, and every record has its own id. Its window, counts and greps were replayed against the
real `run_windows`, `ClaudeTranscriptRepository.slice` and the compact JSONL writer: 6 entries, 7 lines, no
`attachment`, marker and summary present, `compacted True`, and every verify `grep` prints its stated
count. It proves AC 1 and 2 on a real runner and CLI. Status **NOT RUN**: AGENTS.md section 9 makes a
runnable Critical case a gate, so the Story is not done until it runs on the VM.

`TC-7.4-02` now writes its own 116K-token slice in the **Given** — forty turns under the runner home, plus
a copy in `evidence/` — so the first **Then** passes and the case runs in order. Outside the state tree, the
seed needs no journal line. It
proves AC 3's digest rule and AC 4's destinations once a live turn exists. Status **BLOCKED**: no harness
runs a live Operations Director turn, and the skill tests are the only observation.

**RETRO-5-04 by hand**, the four classes:

| Class | Check | Result |
| --- | --- | --- |
| A seeded id no schema accepts | the five seeded records through the shipped schema bundles (`bundled_schema`), with every id distinct | 5/5 accepted; `claimed` carries `lab_id: lab-1` and a 40-hex `sha`; the earlier seed shared one id and lacked both fields, both now fixed |
| A `grep` that cannot match the writer's separator | every `grep -c` replayed against facts files built from the real writer (`separators=(",", ":")`) and against a CLI-shaped `CF201` answer (`json.dumps` defaults) | 14/14 hit their count; the refusal's `"slices"` count is 0 |
| An answer field read outside `data` | `TC-7.4-01` parses `data.slices`; `TC-7.4-02` parses no answer | pass |
| A seed written after the runner loaded its journal | `TC-7.4-01` stops the runner, seeds, journals and restarts; `TC-7.4-02` seeds only under the runner home, which no journal guards | pass |

**Verdict.** Code gates PASS, falsification PASS, design conformance PASS with two drift items for
`bmad-correct-course`. V3-1 is closed by the move to the runner home. The Story
is not done: `TC-7.4-01` has not run, and AC 3, 4 and 5 rest on skill text a live turn would have to
prove. The verifier marks no acceptance criterion done.

### Fix round 1 — slices in the runner state tree, 2026-11-07

Safety fix for V1-4. `ReadSessionLogUseCase` now writes each slice under
`home.factory_root / "runs" / <story-id or session-id> / "slices"` and notes the `.factory/`-relative path
in `FileWriteJournal` before the write, so the state guard keeps the file. Nothing lands in an Agent
worktree: the Operations Director may slice the App Validator's transcript, and a holdout line in a
worktree could be committed (AD-10). No `.gitignore` rule was added. `execute` no longer takes the
caller; the caller's `cwd` is not read.

| Command | Result |
| --- | --- |
| `ruff format --check` | 1061 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5610 passed, 0 failed (4 m 32 s), the 92 cases above |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

New cases this round: `test_should_write_the_slice_under_the_story_state_when_the_operations_director_reads_a_log`
and `test_should_never_write_a_slice_into_an_agent_worktree_when_the_log_is_read` (use case), and the
three wordings of `test_should_name_the_slice_retention_when_the_od_reads_the_state_tree_rule` (skill).
Every path assertion in the use-case cases now names
`<home>/gate/state/.factory/runs/<label>/slices/...`, and the skill's command cases assert
`` `.factory/runs/<story>/slices/` `` and `absolute paths`.

**Not done here.** `tests/uat/` was out of scope this round.

### Fix round 3 — slices outside every committed tree, 2026-11-07

Safety fix for V3-1. The runner state tree is still a git tree: `factory/state` is committed and pushed,
so a slice of the App Validator's transcript could carry holdout text into history. `FactoryHome` gains
`slices`, `~/.celestia/<repo>/slices/`, beside `registry/` and `meter/`, and the use case writes
`home.slices / <story-id or session-id> / <agent>-<label>-<index>.jsonl`. Nothing under `gate/state` and
nothing in a worktree changes, so the write-journal entry and the journal dependency are gone from the use
case. The skill says the slices live in the runner home, outside every repository and worktree, and are
deleted after reading; that delete now sticks, because no guard restores a home file.

| Command | Result |
| --- | --- |
| `ruff format --check` | 1061 files already formatted |
| `ruff check` | All checks passed |
| `pytest` | 5610 passed, 0 failed, the 92 cases above |
| `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail |

`test_should_write_the_slice_under_the_story_state_when_the_operations_director_reads_a_log` is renamed
`test_should_write_the_slice_outside_every_repository_when_the_log_is_read`; it asserts the path under
`<home>/slices/7-4/`, that the file is there, and that it is not under `gate/state`.
`test_should_never_write_a_slice_into_an_agent_worktree_when_the_log_is_read` stays. Every path assertion
and the three skill wordings follow the new folder.

## Review Triage Log

| Round | Finding id | Finding | Change | file:line |
| --- | --- | --- | --- | --- |
| 1 | V1-1 | The AC-to-test table said "the 10 use-case cases"; the file held 13, and 14 after fix round 1 | corrected the count in this spec | this file, AC row 1 |
| 1 | V1-2 | `ReadingController.session_log` has no test of its own: the RPC cases bind `_echo`, so only the module dict assertion reaches it | open, low: one controller case would close it | `reading_controller.py:42` |
| 1 | V1-3 | `modules.md:314` `reading` `Writes nothing`, while the use case writes slice files under the runner state | open, code drift: `bmad-correct-course` amends the row; code stays | `reading/usecases/read_session_log_usecase.py:126` |
| 1 | V1-4 | `.slices/` has no ignore rule, and a slice of the App Validator's transcript can hold holdout text; AD-10 forbids the Operations Director from writing that anywhere | **Closed in fix rounds 1 and 3.** No worktree slice (round 1), then no committed slice either (round 3): the runner home, outside every git tree; no `.gitignore` rule. The design's worktree example needs `bmad-correct-course` | `read_session_log_usecase.py:102-124`; `factory_home.py` `slices` |
| 1 | V1-5 | The slice-file format, the session-only file name and the window rule are absent from the design package | open: `bmad-correct-course` records them in `agent.session-log.md` and AD-5 | `transcript_slice.py:1`, `agent.session-log.md:76` |
| 1 | V1-6 | `find` and the subagent walk duplicate `ClaudeConfigRepository.has_transcript` and `ClaudeTranscriptApi.subagents` | accepted: same layout, different purpose, no behaviour change; a shared walker is a later cleanup | `claude_transcript_repository.py:43`, `shared/api/impl/claude_transcript_api.py:20` |
| 1 | V1-7 | `TC-7.4-01` is runnable and validated, now against the runner home path, but has not run | open, gates the Story: run it on the VM | `tests/uat/testcases/TC-7.4-01-...md` |
| 1 | V1-8 | **Closed in fix round 2.** `TC-7.4-02` asserted a slice file its **Given** never wrote | The **Given** writes a 116K-token slice under the runner home, copies it to `evidence/`, and needs no journal line, so the first **Then** passes and the blocks run in order | `tests/uat/testcases/TC-7.4-02-...md:42-80` |
| 2 | V1-11 | **Closed in fix round 2.** `TC-7.4-01`'s `claimed` seed carried no `lab_id` and no `sha`, which `P_RUN_STATE` requires (RETRO-5-04 class 1) | Both fields added; all five seeds pass the shipped bundles | `tests/uat/testcases/TC-7.4-01-...md:65-72` |
| 2 | V1-12 | **Closed in fix round 2.** Every seeded record shared one id, because the helper read the counter before incrementing it | `counter[0] += 1` before the id; five distinct ids | `tests/uat/testcases/TC-7.4-01-...md:59-62` |
| 3 | V3-1 | Slices sat on the `factory/state` branch, which is committed and pushed, so a slice of the App Validator's transcript could carry holdout text into git history | **Closed in fix round 3.** Slices moved to `$FACTORY_HOME/slices/<story-or-session>/`, outside every repo and every worktree; no journal line, no state commit, no git history. Both cases assert the home path | `read_session_log_usecase.py:102-124`; `factory_home.py` `slices`; `TC-7.4-01-...md:139`; `TC-7.4-02-...md:44-68` |
| 3 | V3-2 | Two gate tables said `5611 passed`, `93 cases` and a `(COUNTS)` placeholder, and named 53 skill cases; collection answers 5610 total, 91 in the four new files (20/5/14/52) plus one RPC case | Corrected both tables to the measured 5610 and 92 | this spec, Verification and Fix round 3 tables |
| 1 | V1-9 | The `index` in a slice file name is the kept-session position, not the Agent's session order | **Closed in fix round 1.** Implementation Notes say "the session's position among the sessions the query keeps" | this file, Implementation Notes |
| 1 | V1-10 | A kept `compact_boundary` also keeps every summary in the file, even one outside the windows | accepted: the design says "keeps the compaction summary"; no test contradicts it | `transcript_slice.py:86` |
| 2 | V1-4 | Slice files in an Agent worktree can carry holdout text into a commit (AD-10) | **Safety fix:** `runs/<story-id>/slices/` under the runner state, journaled first; new path test, worktree test, skill line, and the design deviation recorded above | `read_session_log_usecase.py:109-122`; `SKILL.md` `## Session logs` |
