# Epic 7 Context: The Factory gets better every day

<!-- Compiled from planning artifacts at commit 571c78a (2026-11-08): `epics.md` Epic 7 (Stories 7.1–7.7),
     `sprint-status.yaml` (7.1–7.6 done, 7.7 backlog), the design package and the code tree at that
     commit. Regenerate if the planning docs change. -->

## Goal

The Factory improves from evidence instead of opinion. Each finished Story leaves a cost that covers
every Role and every round until it merges, so a setting is judged by what a whole Story cost, not by
one turn. One Agent, the Operations Director, owns the Factory Wiki and folds every Wiki Proposal into
it; it reads the day's records and session logs, interviews Agents, and writes a short daily report
with the waste it found. Changes reach the User as small PRs with evidence, and every merged change
can be rolled back (FR-22, FR-23, FR-24, FR-25, FR-26; SM-6, SM-7; AD-13).

## Stories

- Story 7.1: Cost of every finished Story
- Story 7.2: The Librarian keeps the Factory Wiki
- Story 7.3: Daily review report
- Story 7.4: Agent work review from session logs
- Story 7.5: Interview Agents
- Story 7.6: Proposals the User approves
- Story 7.7: Publish the Factory Wiki to `staging`

## Requirements & Constraints

- Cost is judged per finished Story: every round (Lab loops, Review Cycles) and every Role that worked
  on it, until it merges. Two Settings are compared by total Story cost, never by cost per turn.
- A reading is taken at every run-state change and covers every session working on the Story in the
  Lab: the Dev Agent session counts exactly (one Dev session is one Story), the App Validator counts
  exactly. The Review Lead counts for the PR under review: when two reviews overlap, its cost is split
  from the subagent transcripts of each review.
- Delivery Manager, PO, Architect and Operations Director are shared Agents. Their cost is overhead
  per day, split across the Stories active that day, not charged whole to one Story.
- A Story's summary names cost per Role, total cost, Lab loops, Review Cycles, the Profile each Role
  used (model, effort, window), changed lines and files, and the Story kind. The Operations Director
  compares Stories of similar size and kind.
- A reading that drops for one session starts a new baseline and is logged; a session seen for the
  first time starts at $0 for the day. The day boundary is local midnight. The unit is list-price USD.
- Cache cost is visible: each stored reading keeps `cache_write_tokens` and `recache_tokens_if_cold`
  when the status line reported them, so cold-wake waste can be found later.
- The Operations Director reads every open Wiki Proposal, writes Factory Wiki pages, and closes each
  proposal as merged or declined with a reason. Every other Role is refused `CF201` on a Wiki write.
- A lesson without evidence (a Decision Record, a User issue, or a merged PR that passed all checks)
  is declined. The Operations Director can read holdout-bearing logs and must never write holdout
  content to a Wiki, Proposal, Channel, message or GitHub text.
- The daily report is a Factory Wiki page `reports/<date>.md`. It notifies nobody.
- A Proposal reaches the User as a PR with its evidence; nothing changes until the User merges, and a
  merged change can be rolled back.
- The Factory Wiki is shared knowledge of the product repo: the runner publishes `.factory/wiki/` to
  `factory_wiki_path` (default `docs/wiki/`) on `staging`, once a day before the Operations Director's
  run and after each merged Retro PR, only when the wiki content changed. Lab Wikis are not published,
  and no Agent writes the published copy.

## Technical Decisions

- One owner per record (AD-11): the runner writes `cost.reading`, `cost.summary`, `budget.json`,
  `registry/health.json` and the session registry; an Agent writes prose and asks through commands.
- The status line is the only cost source (AD-13): `cost.total_cost_usd` is cumulative per session,
  survives `--resume`, and already includes subagent cost. Every Agent session carries the same
  status-line script at a 30 s refresh.
- Per-Story cost lives in `.factory/runs/<story-id>/cost.jsonl`, never in `budget.json`. The budget
  file keeps the day: line, spend, per-Role spend, plan windows and the guard.
- The runner owns every clock and every deterministic read (AD-12); an Agent decides what a number
  means. A read that fails logs and writes nothing rather than refusing work that already happened.
- `shared/domain/` holds pure decisions and imports the standard library only. Outside reads (git,
  Claude Code transcripts, keychain) reach a use case through an interface in `shared/domain/apis/`.
- Session identity comes from `session.started` records, not the live registry: a session that ended
  still worked on its Story. Records carry the agent id, session id, transcript path and Profile.
- Cost ties to the Story through the run state log: readings are keyed by the state-change
  request id, so a replay of one move writes no second reading, and the summary is keyed by the Story.
- Daily timers are `loop` entries keyed by the day, not cron-style `daily` timers: the daily review is
  `knowledge.daily-review`, and a lost tick is retried by the next loop of the same day.
- The Wiki publish is a third merge path beside the Story and Plan paths: branch `wiki/<date>`, PR to
  `staging`, `factory/graded` at the head, squash merge, outside key `wiki:<date>:<sha>`. Its PR may
  only change `factory_wiki_path`; a `staging` move that touches only that path is not `stale-base`.

## Cross-Story Dependencies

- 7.1's summary is the only cost source 7.3 and 7.4 compare: the daily report reads it per Story and
  per merged PR, and names a Story that cost much more than its peers.
- 7.2's Librarian role writes the Factory Wiki that 7.7 publishes to `staging`; 7.3's report is a
  Factory Wiki page, so it depends on 7.2's write path.
- 7.4's `celestia session-log` slices the transcripts that 7.1 reads for the Review Lead split.
- 7.3, 7.4 and 7.5 all land findings in the same places: Factory Wiki pages, Wiki Proposals,
  Lessons and interview questions in the `interviews` Channel.
- 7.6 turns a Proposal into a PR the User merges; a merged Proposal is what 7.3 checks on the first
  Stories after it.
- 7.7 publishes what 7.2 writes and what 7.3's reports add, and its publish runs before 7.3's daily
  review on the same `loop` tick.
