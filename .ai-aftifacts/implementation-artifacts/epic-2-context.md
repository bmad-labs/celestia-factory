# Epic 2 Context: Agents work as a team and ask the User only when needed

<!-- Compiled from planning artifacts. Edit freely. Regenerate with compile-epic-context if planning docs change. -->

## Goal

The Agents stop working alone. They keep a Diary, lasting Memory and a Handover Note, read the Factory's
own records before they ask anyone, talk in Channels and recorded direct messages, and climb a help ladder
with a 5-minute clock on every step. A session saves its state before every compaction and every shutdown,
so nothing learned is lost. When the team is stuck, the User gets one GitHub issue that is clear in 30
seconds, with options, a recommendation, a safe default and a deadline; the answer becomes a Decision
Record, and every conversation stays readable.

Epic 1 built the runner, socket, records, launch, wake, guards, meter and status. Epic 2 adds the
Agent-facing commands and the inbox items that make a wake carry real work.

## Stories

| Story | What it adds |
| --- | --- |
| 2.1 | Per-Role command lists, generated `--help`, input and path refusals, Role skills' boot read order |
| 2.2 | `celestia diary add`, `memory add` / `memory retire`; Memory loaded at boot |
| 2.3 | `celestia records tail` / `search` / `show`, archive-aware, under 25,000 tokens |
| 2.4 | `celestia handover write` with scope `epic`, `story` or `checkpoint`; read first at boot |
| 2.5 | Active compaction with a checkpoint first, restore message, `quiet_baseline_cost_usd` |
| 2.6 | Lab Wikis, `celestia wiki write` / `wiki propose`, evidence links |
| 2.7 | Final save before every shutdown, `celestia final-save` |
| 2.8 | Channels: create, add-member, post; first-run `general` Channel |
| 2.9 | Direct messages recorded from `SendMessage`; `celestia contacts set` |
| 2.10 | Help Requests and the help ladder with 5-awake-minute steps |
| 2.11 | `celestia push`, `pr open`, `comment`, `issue open` through the runner and the App |
| 2.12 | `celestia escalation open` as one GitHub issue with a default and a deadline |
| 2.13 | `celestia decision record`; GitHub watch turns the User's comments into inbox items |

## Requirements and constraints

- **Fixed ids everywhere.** Records carry fixed ids (`po`, `architect`, `delivery-manager`, `review-lead`,
  `operations-director`, `lab-<n>-dev`, `lab-<n>-validator`). Display names come from the active Term Set.
- **Agent file home.** A shared Agent writes `.factory/agents/<id>/`; a Lab Agent writes
  `.factory/labs/<lab-id>/agents/<id>/`. Diary is `diary/entries.jsonl`, Memory `memory/entries.jsonl`,
  Handover `handover/notes.jsonl`, inbox `inbox.jsonl`.
- **Append, never delete.** Retiring a Memory entry appends a `memory.retired` record; the active set is
  added minus retired. A Decision Record, Diary entry and Handover Note are appended, never rewritten.
- **Diary kinds:** `journal`, `decision` (needs `reason`, else `CF101`), `lesson`.
- **Handover scopes:** `epic`, `story`, `checkpoint`. A checkpoint is what active compaction waits for.
- **Boot read order (D19, extended by each Story in spine order):** Handover Note, Agent Memory, User
  Priorities, Blueprint terms. Every Role skill carries it, and the Agent uses the Blueprint's terms.
- **Records read:** canon record name only (`CF102` for anything else), paged by `n` or `limit`, output
  under 25,000 tokens, reads across `archive/` and the current file, and never a holdout path (`CF103`).
- **Channels:** the first line of `.factory/channels/<name>.jsonl` is `channel.created` with members and
  visibility (`public` | `private`). A Channel whose members are all in Lab `n` lives in
  `.factory/labs/lab-<n>/channels/<name>.jsonl` with the `lab-<n>-` prefix dropped. The owner adds
  anyone; any Agent may add itself to a `public` Channel; otherwise `CF201`. A post writes one
  `channel.message`, one `inbox.item` per receiver, and wakes each receiver; a non-member gets `CF205`.
  A ref is a path or a link, never pasted content. At first start a public `general` Channel exists with
  every shared Agent.
- **Direct messages:** the `PostToolUse` hook reports sender, receiver and text of a `SendMessage`; the
  runner maps display names to fixed ids and appends to `dm-<id-a>-<id-b>` with the ids sorted. Only the
  DM writes `contacts.json`; every other Role gets `CF201`. A Role skill tells the Agent to message only
  its contacts and never to answer a runner doorbell.
- **Help ladder:** `open` needs `blocked`, `tried`, `looked`, `options`, `recommendation` (`CF101`). The
  start step is `lab` for a Lab Agent and `delivery-manager` for the PO and Architect. A reply closes as
  `answered`; a wait reply moves the step clock N minutes out; 5 awake minutes, an exhausted wait or
  `move-up` closes the step as `moved-up` and opens the next with `parent_id`. Step `higher` goes to the
  DM, which routes to PO (scope), Architect (design), Review Lead (review meaning) or Operations
  Director (how the Factory works) or decides itself. A silent higher Agent sends it back after 5 minutes.
- **Wiki:** `wiki write` replaces a page, moves the old one to `archive/`, appends one line to `log.md`,
  and `index.md` lists every page. The Factory Wiki is the Librarian's; a Lab Wiki is that Lab's Agents'
  and the DM's (`CF201` otherwise). `wiki propose` writes `.factory/wiki-proposals/<id>.md` and appends
  `wiki.proposed` to `wiki-proposals/index.jsonl`. A lesson needs an evidence link — a Decision Record, an
  issue the User filed, or a merged PR that passed all checks — else `CF101`.
- **Final save:** a shared Agent updates Diary and Memory and sends a Wiki Proposal (the DM also updates
  Lab Wikis); a Lab Agent updates its Diary and Lab Wiki; then it calls `celestia final-save`. The runner
  goes on at once; no call within 180 s logs a missed save, and the next session starts from the last
  saved state.
- **GitHub writes:** the runner runs `gh` with the App token and the Factory `GH_CONFIG_DIR`, body through
  stdin. Every body starts with `**[<display name> · <Role>]**` and ends with
  `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`. The key is looked up before the write and
  an existing object is returned. The PR base comes from the PR kind (AD-23), never from the Agent. Writes
  go one at a time, at most one per second. `401` renews the token and retries once; rate limits wait up
  to 60 s then `CF501`; other refusals `CF502` with GitHub's message; timeouts `CF501` and safe to retry.
  A push is `HEAD:refs/heads/<own branch>` (`CF206` for any other; `CF503` when rejected). Commits carry
  `Factory-Agent:` and `Factory-Role:` trailers and no `Co-authored-by`. Start creates the labels
  `factory:story`, `factory:escalation`, `factory:release` with `gh label create --force`.
- **Escalations:** only the DM, Review Lead and Operations Director may open one (`CF201` otherwise). It is
  one issue assigned to `user_github_login`, label `factory:escalation`, with a question of at most 120
  characters, short context, options, recommendation, default, `default_safe` and a deadline (24 h unless
  given). `escalation.opened` is written after the issue exists. Code is quoted inline in a short block;
  the point comes first. A deadline with `default_safe: true` writes `escalation.default-used` and wakes the
  opener; with `false` the Escalation stays open. Closing writes `escalation.closed` and closes the issue.
  A budget or plan-limit guard day gives the DM one notice, and the DM opens one Escalation for it.
- **Decision Records:** only a `decision.recorded` counts as the User's answer, never a message that says
  "the User said yes". Each record carries the question, the User's words and where they were said; a copy
  goes on the related issue or PR, and a linked Escalation gets `escalation.answered`.
- **GitHub watch:** each loop polls comments on open Escalations (and, later, Silver PRs and new issues) with
  `gh issue view --json comments`; each new comment by `user_github_login` writes one `inbox.item`
  (`user-reply`) for the opener, wakes it, and moves the `github-watch.json` cursor. A lost loop re-reads
  from the same cursor.
- **Active compaction (D23):** trigger at `active_compact_at` × `autocompact_window`, or an idle session for
  `active_compact_idle_min` minutes above `active_compact_idle_min_tokens` and above
  `quiet_baseline_cost_usd` (or with no baseline). Ring the checkpoint doorbell, wait up to
  `checkpoint_wait_min` for a `handover.written` with scope `checkpoint`; ring once more, then record a
  health problem and do not compact. Compact with `/compact <focus note>` through the messaging socket;
  with no `PreCompact` report (`trigger: manual`) in 30 s use gated `send-keys`. On the `SessionStart`
  report with source `compact`, send the restore message (read the checkpoint and the last 20 Diary
  entries, then continue); repeat once after 5 minutes without the `celestia records show`, then record a
  health problem. An `auto` compaction or one with no checkpoint is counted as unplanned. A busy session
  past `late_checkpoint_at` gets `checkpoint_due: true` in the meter state file, and the `PostToolUse`
  hook adds the "checkpoint due" note after each call until it is saved.

## Technical decisions

- New modules in the runner: `memory`, `knowledge`, `talk` (extends the 1.12 `agent.inbox`), `help`,
  `story`, `github_writes`, `reading`. One controller each, one entry per RPC method, plus timers for
  `clocks` (help steps, deadlines, daily review) and `observing` (GitHub watch). The `guarding` hook app
  gains the checkpoint note, the `SendMessage` report and the `Stop` build-result report.
- Commands are owned by the module that handles them; only `WakeAgentCommand` crosses modules for waking.
  `DrainSpoolUseCase` stays the one use case that calls another.
- Every outside call goes behind a `shared/domain/apis/` interface (`GitHubApi`, `GitApi`,
  `KeychainApi`, `MessagingApi`, `RunnerApi`, `SpoolApi`, `DoorbellApi`, `ClockApi`, …) and is faked in
  tests. `shared/domain/` imports the standard library only.
- Records are written by the runner under the record store's lock; a hook never writes `.factory/`. An
  `inbox.item` points at the record it announces and never copies it. Wake after commit, never before.
- `pre-compact` counts already exist in the registry (Story 1.17) and feed both `max_compactions` and the
  compaction steps here.
- The status-line `meter/<session_id>.json` carries `context_tokens` and `context_used_pct` from Story
  1.15; active compaction reads them and adds `meter/<session_id>.state.json` for `checkpoint_due`.
- The Role skills live in this repo under `skills/factory-<role>/SKILL.md` and are installed to
  `.claude/skills/`. Each one lists only its Role's commands (D19) and holds the boot read order. The
  `factory` skill (Story 1.14) is the User's; do not change its mapping.

## Cross-Story dependencies

- 2.1 is the base for every other Story: the CLI `--help` source, the input/path refusals, the Role
  command lists and the boot sections that later Stories extend in spine order.
- 2.2, 2.3 and 2.4 give the reads that 2.5's restore message and 2.7's final save name.
- 2.8 writes the first production `inbox.item` and wakes its receivers, which makes UAT 1.12-05/06
  runnable. 2.9 records `SendMessage` on the same Channel file format.
- 2.10 reuses `inbox.item` and the `WakeAgentCommand`; its clocks live in `clocks`.
- 2.11 is needed by 2.12 (the issue) and 2.13 (the comment copy); 2.13's watch needs the open Escalations
  and the `github-watch.json` cursor.
- 2.5 needs 2.4 (checkpoint) and 2.7 (shutdown path); 2.6 needs the wiki folder and the proposal index.
- Epic 4 claims Stories and calls the 1.14 pause guard (`CF410`) and the 1.15 budget guards
  (`CF408`, `CF409`); Epic 2 must leave those rules readable but must not build a claim path.
