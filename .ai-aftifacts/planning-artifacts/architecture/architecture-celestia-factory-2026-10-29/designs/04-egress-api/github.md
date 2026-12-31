# Calls — GitHub through the `gh` CLI

The runner calls GitHub with the `gh` CLI (D22): high-level commands where `gh` has them, `gh api` for the rest. Port:
`GitHubApi` (`shared/domain/apis/`), implementation `GitHubGhApi` (`shared/api/impl/`). Agents do not call GitHub
themselves; the runner delivers what an Agent needs as an `inbox.item` (D12), and writes go through `celestia`
commands (D20). Owner references: https://cli.github.com/manual and
https://docs.github.com/en/rest. Every command below is checked against the installed `gh` by
[`../tools/check_gh.py`](../tools/check_gh.py).

## Common rules

| Item | Value |
| --- | --- |
| Binary | `gh` `>= 2.103` (Stack); checked at `control.start` |
| Environment per call | `GH_TOKEN=<installation token>`, `GH_CONFIG_DIR=~/.celestia/<repo>/gh/` (never the User's `gh` login), `GH_PROMPT_DISABLED=1`, `GH_NO_UPDATE_NOTIFIER=1`, `NO_COLOR=1` |
| Repository | every command takes `--repo <owner>/<name>`; `gh api` paths spell `repos/<owner>/<name>/…` |
| Input | bodies go through stdin (`--body-file -`, `gh api --input -`), never through argv, so long text and quotes are safe |
| Output | `--json <fields>` or `gh api` JSON on stdout; the runner reads only the fields named below |
| Identity | MVP: one Factory App, for every call (AD-14). Rows say **bot** or **gate**, so the post-MVP split changes no command |
| Token | the only calls outside `gh`: `POST https://api.github.com/app/installations/{id}/access_tokens` with an RS256 JWT (9 min, `iat` 60 s back) signed by the App key from the keychain (`AppTokenApi`, Python standard library); once per runner process `GET /app` (JWT) for `slug` and `GET /users/<slug>[bot]` for the bot user id, the commit author. `gh` cannot sign a JWT. Renewed at 55 min and once on an auth failure. Timeout 30 s. A key that is not an unencrypted RSA PEM: `CF608` naming the keychain item. A success answer without a valid `token`, `slug` or `id`: `CF502`. HTTP 429, or 403 with `retry-after` or "rate limit": `CF501`. The identity is cached in `registry/app-identity.json` and used when GitHub does not answer |
| Timeout | 30 s per command; then the process is killed and the call counts as a timeout |
| Marker | every free-text body ends with `<!-- factory-agent=<fixed id>; key=<outside-action key> -->`; every Agent body starts with `**[<display name> · <Role>]**`, except a review body, which holds only the verdict and the finding count and is found by `commit_id` instead of a key. A question comment to the User ends with `<!-- factory-agent=<fixed id>; question=true; key=<key>; key=<key> -->`: one key per request it answered, oldest first |
| Idempotency | before a write, the runner runs the lookup named per row (AD-16). A match: it returns that object and writes nothing |
| Pace | GitHub writes go one at a time, at most one per second `[ASSUMPTION]`, to stay under the secondary rate limit |

## Commands

| Operation | Command | Identity | Called by (use case) | Reads | Lookup before write |
| --- | --- | --- | --- | --- | --- |
| Open PR | `gh pr create --repo <r> --head <branch> --base <base> --title <title> --body-file - --draft --assignee <login>` | bot (Agent PRs), gate (Wiki publish) | `OpenPrUseCase`, `PublishWikiCommand` handler | PR URL on stdout | `gh pr list --repo <r> --head <branch> --state open --json number,url,headRefOid` |
| Read PR | `gh pr view <n> --repo <r> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title,isDraft,labels,body,author` | gate | `ExecuteRequestUseCase` (`grade`, `merge`), `ShowPrUseCase`, `ClosePrUseCase` | `headRefOid`, `headRefName`, `baseRefName`, `state`, `mergedAt`, `title`, `isDraft`, `labels`, `body`, `author.login` (`app/<slug>` is the Factory) | — |
| Review with inline comments | `gh api repos/<r>/pulls/<n>/reviews --method POST --input -` | bot | `SubmitVerdictUseCase` | `id`, `html_url` | `gh api repos/<r>/pulls/<n>/reviews --paginate` (a body holding the key) |
| Reply in a review thread | `gh api repos/<r>/pulls/<n>/comments/<id>/replies --method POST --input -` | bot | `PostCommentUseCase` (`in_reply_to`) | `id`, `html_url` | `gh api repos/<r>/pulls/<n>/comments --paginate` |
| Read the review comments with their state | `gh api graphql --paginate -f query=<q> -f owner=<owner> -f name=<repo> -F number=<n>`, once for `reviewThreads` and once for `comments` | gate | `SubmitVerdictUseCase` (`approve`), `ExecuteRequestUseCase` (`grade`, `merge`), `MergeProposalUseCase`, `PostCommentUseCase` (`in_reply_to`, `resolves`), `ShowPrUseCase` | `reviewThreads.nodes[]`: `id`, `isResolved`, the first and the last comment; `comments.nodes[]`: `id`, `isMinimized`; for each comment `fullDatabaseId`, `url`, `createdAt`, `body`, `author.login`, `author.__typename` | — |
| Resolve a review thread | `gh api graphql -f query=<resolveReviewThread> -f id=<thread id>` | bot | `PostCommentUseCase` (`resolves`) | exit code | the state read above; resolving twice is harmless |
| Hide a finding at PR level | `gh api graphql -f query=<minimizeComment, classifier RESOLVED> -f id=<comment id>` | bot | `PostCommentUseCase` (`resolves`) | exit code | the state read above; hiding twice is harmless |
| Comment on an issue or PR | `gh issue comment <n> --repo <r> --body-file -` | bot | `PostCommentUseCase`, `RecordDecisionUseCase` (copy), `ReviewBlueprintUseCase` (the first review of a PR) | comment URL on stdout | `gh issue view <n> --repo <r> --json comments` |
| Edit a comment of the Factory | `gh api repos/<r>/issues/comments/<id> --method PATCH --input -` | bot | `OpenEscalationUseCase` (`pr`), `PostCommentUseCase` (`question`), `ReviewBlueprintUseCase` (a new head) | `id`, `html_url` | `gh issue view <n> --repo <r> --json comments` (a marker by the bot: the open question, or a Blueprint review of the PR); for a question on a PR also its reviews |
| Set the grade label | `gh label create <grade> --repo <r> --color <hex> --force` for `gold`, `silver`, `bronze`, then `gh pr edit <n> --repo <r> --add-label <grade> --remove-label <other> --remove-label <other>` | bot | `ExecuteRequestUseCase` (`grade`) | exit code; a failure is logged | — (setting twice is harmless) |
| Set the category label | `gh label create <category> --repo <r> --color <hex> --force`, then `gh pr edit <n> --repo <r> --add-label <category>` | bot | `OpenPrUseCase`, `PublishWikiCommand` handler, `WatchGitHubUseCase` | exit code; a failure is logged, and the next loop tries again on an open PR | the `labels` of the open PR list: a PR that has it gets no write |
| Set the `Manual` label | `gh label create Manual --repo <r> --color <hex> --force`, then `gh pr edit <n> --repo <r> --add-label Manual` | bot | `WatchGitHubUseCase` | exit code; a failure is logged and the next loop tries again | the `labels` of the open PR list: a PR that has it gets no write |
| Changed paths of a PR | `gh api repos/<r>/pulls/<n>/files --paginate` | bot | `WatchGitHubUseCase` (the `Manual` label) | `[].filename`, `[].previous_filename` | — |
| Assign a PR | `gh pr edit <n> --repo <r> --add-assignee <login>` | bot | `WatchGitHubUseCase` (a design PR that waits for the User), `AnnounceSetupReadyUseCase`, `OpenEscalationUseCase` (`pr`), `PostCommentUseCase` (`question`) | exit code | — (adding the same assignee twice is harmless) |
| End the assignment | `gh pr edit <n> --repo <r> --remove-assignee <login>` | bot | `WatchGitHubUseCase` (the question on the PR has its answer) | exit code; a failure is logged and the next loop tries again | the `assignees` of the open PR list |
| Close a PR | `gh pr close <n> --repo <r>` | bot | `ClosePrUseCase` | exit code | `gh pr view` shows `CLOSED` → done |
| Open issue | `gh issue create --repo <r> --title <title> --body-file - --label <label> --assignee <login>` | bot | `OpenIssueUseCase`, `OpenEscalationUseCase` | issue URL on stdout | `gh issue list --repo <r> --app <app-slug> --state all --limit 50 --json number,url,body` |
| Edit an issue body | `gh issue edit <n> --repo <r> --body-file -` | bot | `ReportChangesUseCase` | exit code; a failure keeps the rows for the next loop | — (the whole body is written each time, so a repeat is harmless) |
| Close issue | `gh issue close <n> --repo <r> --reason completed` | bot | `CloseEscalationUseCase` (never with a PR number: the command would close the PR) | exit code | — (closing twice is harmless) |
| CI results by SHA | `gh api repos/<r>/commits/<sha>/check-runs --paginate` | gate | `ExecuteRequestUseCase` (`grade`), `SubmitVerdictUseCase` (`CF304`), `SetRunStateUseCase` (`reviewing`, `CF304`), `GradeReadinessUseCase` (`ci-green`) | `check_runs[].name`, `status`, `conclusion`, `app.slug`, `id`, `external_id`, `output.title`, `output.summary`, `started_at`; `SetRunStateUseCase` also lists the other `github-actions` runs in the review packet, and no gate reads them | — |
| PR of a merged commit | `gh api repos/<r>/commits/<sha>/pulls` | gate | `GradeReadinessUseCase` | the PR number whose `merged_at` is newest and whose base is `staging`; none for a sync push | — |
| Merge gate check | `gh api repos/<r>/check-runs --method POST --input -` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | `id`, `conclusion` | none: posted right before the merge |
| Ready a draft PR | `gh pr ready <n> --repo <r>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler, when `read_pr` answers `isDraft`; `AnnounceSetupReadyUseCase`, on a draft it made itself | exit code | — (readying twice is harmless) |
| Make a PR a draft | `gh pr ready <n> --repo <r> --undo` | bot | `AnnounceSetupReadyUseCase`, on a Setup PR whose Story a Dev Agent repairs | exit code | — (a draft stays a draft) |
| Merge | `gh pr merge <n> --repo <r> --squash --match-head-commit <sha> --subject <title>` | gate | `ExecuteRequestUseCase` (`merge`), `PublishWikiCommand` handler | exit code; a draft PR is marked ready first with `gh pr ready` | `gh pr view` shows `mergedAt` set → done |
| Board: read ids | `gh project view <number> --owner <board_owner> --format json`, `gh project field-list <number> --owner <board_owner> --format json` | bot, or the board PAT (R68) | `SyncBoardCommand` handler (cached in `board.json`) | project id, field ids, option ids | — |
| Board: create field | `gh project field-create <number> --owner <board_owner> --name <name> --data-type TEXT --format json` (also `--data-type NUMBER`) | bot, or the board PAT | `SyncBoardCommand` handler, only when `field-list` has no field with that name | the new field id | the `field-list` name lookup makes it safe to repeat |
| Board: add item | `gh project item-add <number> --owner <board_owner> --url <issue url> --format json` | bot, or the board PAT | `SyncBoardCommand` handler | item `id` | `board.json` |
| Board: set status | `gh project item-edit --id <item> --project-id <project> --field-id <field> --single-select-option-id <option>` | bot, or the board PAT | `ExecuteRequestUseCase` (`board-status`) | exit code | — (setting twice is harmless) |
| Board: set item field | `gh project item-edit --id <item> --project-id <project> --field-id <field> --text <text>` (Epic), `gh project item-edit --id <item> --project-id <project> --field-id <field> --number <n>` (Order) | bot, or the board PAT | `SyncBoardCommand` handler | exit code | `board.json` (the item id) |
| Watch Escalations | `gh issue view <n> --repo <r> --json comments` | gate | `WatchGitHubUseCase` | `comments[].author.login`, `createdAt`, `body`, `url` | — |
| Watch an Escalation's state | `gh issue view <n> --repo <r> --json state` | gate | `WatchGitHubUseCase` (a closed issue, or a `MERGED` or `CLOSED` PR, ends the watch) | `state` | — |
| Watch PRs that wait for the User (an approval, Plan, an open Escalation) | `gh pr view <n> --repo <r> --json comments`; `gh api repos/<r>/pulls/<n>/reviews --paginate` | gate | `WatchGitHubUseCase` | `comments[]` by the User with `body`; `reviews[].id`, `author.login`, `state`, `submittedAt`, `body` | — |
| Watch PR inline review comments | `gh api repos/<r>/pulls/<n>/comments --paginate` | gate | `WatchGitHubUseCase` | `id`, `body`, `path`, `line`, `user.login`, `created_at` | one inline comment becomes a `user-reply` item keyed `review-comment:<id>`; its `ref` is the `#discussion_r<id>` permalink |
| Watch new User issues | `gh issue list --repo <r> --author <user login> --state all --limit 50 --json number,url,title,createdAt,body` | gate | `WatchGitHubUseCase` | issues newer than the cursor with no Factory marker | — |
| Watch open PRs | `gh pr list --repo <r> --state open --limit 100 --json number,headRefName,headRefOid,baseRefName,labels,author,isCrossRepository,isDraft,assignees` | gate | `WatchGitHubUseCase`, `OpenPrUseCase` (the open Plan and Blueprint Change PRs), `AnnounceDailyReviewUseCase` | `number`, `headRefName` (`plan/` is a Plan PR); `headRefOid`, the SHA a Blueprint review must name; for the `Manual` label also `baseRefName`, `labels[].name`, `author.login` (`app/<slug>` is the Factory), `isCrossRepository`; for the end of an assignment `isDraft`, `assignees[].login` | — |
| Merged PRs of a branch | `gh pr list --repo <r> --head <branch> --state merged --json number,url,body` | gate | `OpenPrUseCase`, for a `plan/`, `blueprint/` or `proposal/` branch with no open PR | `number`, `url`, `body` (the outside-action key of a repeated call) | — |
| Watch `main` | `gh api repos/<r>/commits/main` | gate | `WatchGitHubUseCase` | `.sha` | — |
| Labels | `gh label create <name> --repo <r> --force` | bot | `StartFactoryUseCase` (`factory:story`, `factory:escalation`, `factory:release`) | exit code | `--force` makes it safe to repeat |

## Field sources

| Operation | Field | Source in the Factory | Rule |
| --- | --- | --- | --- |
| Open PR | `--title` | `celestia pr open` `title`; Wiki publish `wiki: publish <date>` | Story and Setup PRs start with the Factory Story id |
| Open PR | `--head` | the caller's own branch, or `wiki/<date>` | own branch only (`CF206`) |
| Open PR | `--base` | the PR kind (AD-23): Story, Plan, Retro, Wiki publish → `staging`; Blueprint, Proposal, Setup → `main` | never chosen by the Agent |
| Open PR | body | `summary` + blank line + `body` + marker. For `story` and `setup` the runner puts these parts between the two: the "Your turn" line, then the before/after picture, the change table and `watch_out` from `explanation` | plain summary first (FR-20). The "Your turn" line is fixed text that stays true for the life of the PR, because nothing edits the body; on a Setup PR it says that the User answers and then presses **Merge** |
| Open PR | `--draft` | `celestia pr open` `draft` (RD-6) | present only when the request sets `draft: true` |
| Open PR | `--assignee` | `celestia pr open` `assignee` (RD-6) | present only when the request names a login; a Plan PR's split question goes to the User |
| Review | `commit_id` | `celestia review verdict` `sha` | the graded SHA |
| Review | `event` | always `COMMENT` | approval is the verdict file, never a GitHub approval (AD-14) |
| Review | `body` | `summary` + marker | verdict and finding count only |
| Review | `comments[]` | one per finding with a line: `path`, `line`, `side: RIGHT`, body `<n>. [<severity>] <cites>: <text>` | a finding with no line becomes its own issue comment on the PR (FR-9) |
| Open issue | `--title` | Escalation `question`; else `celestia issue open` `title` | ≤ 120 characters |
| Open issue | body | Escalation: the shared layout below + marker | words that need no source code; the quoted code stands in a closed block (FR-20) |
| Open issue | `--label` | `factory:escalation`, `factory:release`, `factory:story` | |
| Open issue | `--assignee` | `user_github_login` | only for DM, Review Lead, Operations Director (`CF201` otherwise) |
| Merge | `--match-head-commit` | the head after the `done` commit (AD-16) | GitHub refuses if the head moved |
| Merge | `--subject` | `<Factory Story id>: <PR title> (#<n>)`, built from `read_pr`'s `title` | the retrospective matches commits by Story id; a Setup PR is merged by the User, so its title starts with that id and becomes the squash subject |
| Merge gate check | JSON | `name: factory/graded` (DQ-1), `head_sha`, `status: completed`, `conclusion: success`, `external_id: merge:<pr>:<sha>`, `output.title` = grade, `output.summary` = checks passed | |
| Assign a PR | `--add-assignee` | `user_github_login` (config `factory.user_github_login`, `config.py:56`) | always the User; the runner writes it, so the Agent gate `may_assign_user` does not apply (`github_writes.py:125-127`) |

## Text the User reads

The User reads no source and no Factory document. The runner draws every Escalation body, its own and an Agent's,
in one layout (`shared/domain/rules/user_message.py`):

1. The question (`question`).
   A question on a PR says "Answer with a comment on this pull request", one on an issue says "this issue".
2. A numbered reply table: the reply (`options`) and what happens (`option_effects`). The recommended row is marked.
   The User may answer with the number alone, unless the effect asks for more words.
3. The reason for the recommendation (`recommendation`).
4. The default, with its deadline in the Mac's local time.
5. A Mermaid picture of the `steps`, with `current_step` marked. The runner encodes each label, so no label breaks it.
6. The work: what the Factory was doing (`work`).
7. The problem (`context`). An approval question names this part "What this change does".
8. A collapsed `Technical details` block: ids, SHAs, UTC times, Agent ids and `details`. They stand nowhere else.

A record written before this layout has no `work`, `steps` or effects; its body leaves those parts out.

Every picture the runner draws has a title (`accTitle`) and a description (`accDescr`) for a reader who does not see it.
The description names the steps in plain words, without the characters that Mermaid reads as code.

An Agent text that holds a raw record id (UUIDv7) is refused `CF101` before any call to GitHub: every Escalation text
but `details`, the `outcome` that closes one, a comment, an issue or PR title and body, a verdict's `summary` and
findings, and a Decision Record's `question` and `where`. The User's own words are never checked. The message quotes the id. An id inside a fenced code
block or a `<details>` block is allowed. In a text of an `explanation` it is refused there too, because the runner puts each
text in a picture, a table or a sentence, where no block hides it. Agent-to-Agent messages, Diaries and Wikis are not checked.

A mention of `user_github_login` sends the User a notice. So a comment without `question: true`, a PR title or body, an `explanation`, an
issue, the reason of a closed PR, the Agent's words of a decision and a finding of a verdict are refused `CF101` when they mention the User outside code.

An approval question shows what the change does before it shows any code. The Review Lead writes the words with the
`approve` verdict (`explanation`), and the runner draws them:

1. One sentence: what is different for the person who uses the product.
2. A Mermaid picture of the steps before the change and after it.
3. A table: each change and its reason.
4. What no test proved, when there is such a thing.
5. Why the Factory asks: one line per kind of risk.
6. A closed block with each file and its changed lines.

A verdict from before this layout has no `explanation`; the question then says so. An approval question does not name the grade: the PR label shows it. `gold_approver` and
`silver_approver` say which grades of a Story PR ask it. When a changed key makes the question needless, the runner closes the
record and ends the assignment. The comment stays as it is. On a Setup PR (its
base is `main_branch`) it says that the User presses **Merge** after reply 1, because the runner never merges that PR.

## The category label

Each PR the Factory opens says what it is for. The runner sets the label right after it opens the PR, because a Wiki PR
merges within seconds. The watch adds one to an open PR of the Factory that has none. A category that the
User put there instead stays.

| Head branch | Label |
| --- | --- |
| `proposal/` | `Factory Enhancement` |
| `plan/` | `Plan` |
| `wiki/` | `Memory Update` |
| `story/`, `setup/` | `Implement` |
| `blueprint/` | `Design` |
| `retro/` | `Retrospective` |

The grade label and `Manual` stand beside it.

## The `Manual` label

A PR that only the User can merge carries `Manual`: an open PR the Factory opened, whose base is `main_branch` and whose
branch starts with `setup/`; with `proposal/` when the PR changes a path AD-9 keeps for the User or when
`director_merges_proposals` is `false`; or with `blueprint/` when the approver key of its grade is `user` (AD-16) or the PR changes a path AD-9 keeps for the User. The User may put it on any other `blueprint/` or `proposal/` PR: `merge-proposal` then
refuses that PR. The watch adds it within one loop, also to a PR that is already
open. It is separate from the grade label: a Setup PR can carry both, and a new grade leaves `Manual` in place. The Factory
never puts it on a PR it merges itself (Story, Plan, Retro, Wiki).

A PR is assigned to the User only while it waits for them, because GitHub sends a notice for every event of an assigned PR:
a draft Plan PR with the split question, a PR with an open question, a validated Setup PR, and
a Blueprint Change PR when it carries `Manual`. A Story, a Proposal, a Retro and a Blueprint Change PR that merges without
the User have no assignee.

## The Blueprint review comment (D34)

`celestia blueprint review` keeps one comment on the PR. It holds, in plain words: the result (`fits` or `conflicts`, with the
part of the intent or the Decision Record it conflicts with), what the Blueprint said before, what it says now, why, and one
` ```mermaid ` diagram of the change. A closed `Technical details` block below it names the reviewed commit (12 characters), so the User sees
when a newer commit has no review yet. The body ends with the marker
`<!-- factory-agent=operations-director; key=blueprint-review:<pr>:<sha12> -->`, which finds the comment after a lost answer.
A PR has one such comment. A review of a new head edits it, so it shows the last review; the record of each head stays in
`.factory/blueprint-reviews/`. The runner edits only a comment that its bot wrote and that ends with this marker for this PR.

## The issue "Blueprint Changed" (D32, D34)

One issue per day lists every change that merged without the User, and every Blueprint Change PR that the User merged. A PR that the User merged with no review shows its title and says that no review exists. Its title is `Blueprint Changed — <YYYY-MM-DD>`, the day
in the Mac's time zone, and its assignee is the User. The first merge of the day opens it; each later one edits its body, so
the User gets one notification per day. The body is plain words and one table with one row per change, also when one PR holds many:

| Column | Holds |
| --- | --- |
| What changed | the `change` of one entry of the request's `changes`: the old and the new behavior, in words the User knows |
| Why | the `reason` of that entry |
| Pull request | `#<n>`, or `#<n> (change <k>)` when the PR has several rows |

Below the table stands one open block per reviewed Blueprint change, with its summary and its Mermaid diagram. The User can close it. GitHub refuses a body over
65536 characters, so a block that does not fit is left out, and one line names its PR. Then the body says how
to undo a change: write "undo #<n>" in a comment, and name the row when the PR has more than one. The comment reaches the Operations Director,
who opens the revert. The User closes the issue after the review. The runner reads the comments of an issue that nobody closed for 7 days, because each open one costs two reads per loop. The body ends with the marker
`<!-- factory-agent=runner; key=change-issue:<first pr>:<date> -->`, which finds the issue after a lost answer.

## One question comment per place (`ask_once`)

A question about a PR is one comment on that PR. A topic with no PR gets an issue.

1. The place already holds the key of this request: answer that comment and write nothing.
2. The User has not commented or reviewed since the newest question comment: edit it. The marker keeps the earlier keys,
   so a late retry of an older request writes no older words back.
3. The User has: post a new comment.

The runner assigns the PR to the User before the write. The first assignment sends the GitHub notice. An edited comment
sends no notice, and neither does an assignment that already exists. An assignment that fails is logged.

An Agent is refused (`CF101`) while the question of an open Escalation on the PR has no comment or review by the User since
it was posted. The runner is never refused: its Silver question then gets its own comment.

## Answer handling

`gh` exits `0` on success, `1` on an error with `HTTP <code>` and GitHub's message on stderr, and `4` when the token is
missing or refused. The adapter maps stderr to a class:

| Answer | Meaning | The runner does |
| --- | --- | --- |
| exit 0 | Done | Writes the command's record and answers the Agent |
| exit 4, or `HTTP 401` | Token expired or refused | Renews the token once and runs the command again; then `CF502` and a `health.digest` problem |
| `HTTP 403` with "rate limit" | Primary or secondary rate limit | Waits (≤ 60 s inside one call, else `CF501`); the Agent retries with the same `request_id` |
| `HTTP 403` other | Missing permission (for example the App on a user-owned board, R68) | `CF502` with GitHub's message; board commands switch to the PAT when one is configured; when the board sync still fails, `SyncBoardCommand` opens the health problem `board:sync` with GitHub's message, and the next successful sync removes it (`HealthProblemRepository`, `registry/health.json`) |
| `HTTP 404` | Not found or not visible | `CF502`; during `merge` the request is refused |
| merge refused, head moved (`--match-head-commit`) | `stale-base` | `request.refused` `CF402` |
| merge refused, not mergeable (rules, conflict) | | `request.refused` `CF401`; the DM decides |
| `HTTP 422` | Validation failed (for example an inline comment on a line outside the diff) | `CF502`; for a review, one retry with that review's inline comments moved to PR comments, one per finding. GitHub's answer names no comment index, so the refused entry cannot be singled out |
| timeout, `HTTP 5xx`, network error | Unknown | `CF501`; retry is safe: the lookup finds a write that went through |

## GitHub watch (`WatchGitHubUseCase`, D21)

No webhook reaches the Mac, so the runner polls what the User writes, every loop (60 s), with the five Watch
commands above. Each new User message becomes one `inbox.item`: `user-reply` to the Escalation's opener, or to the PO
for a Plan PR; `user-review` to the DM for a parked PR that waits for approval; `user-issue` to the DM for a new issue (FR-14). The cursor
lives in the snapshot `github-watch.json`; a lost loop loses nothing, because the next loop reads from the same
cursor. A new `main` head is not a message: the loop runs one `SyncStagingCommand` and moves `main_sha` on sight,
so one head gets one sync. Cost: about 3 + (open Escalations on issues) + 3 × (PRs with an open Escalation) + 2 × (PRs that wait for approval) + (open Plan PRs) `gh` calls a minute.
