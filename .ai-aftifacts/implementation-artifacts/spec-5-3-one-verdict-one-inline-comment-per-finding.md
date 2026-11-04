---
title: '5.3 One verdict, one inline comment per finding'
type: 'feature'
created: '2026-11-04'
status: 'done'
route: 'dispatch'
review_loop_iteration: 0
baseline_commit: 'a3cee65c6276bb7833333ad28e253923fd242e0a'
context:
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/03-ingress-api/rpc/agent.review.verdict.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/02-factory-records/review.verdict.md'
  - '{project-root}/.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/04-egress-api/github.md'
deferred:
  - summary: >-
      On `HTTP 422` the retry demotes every inline comment of that review, not only the finding GitHub
      refused, because GitHub's answer names no comment index.
    evidence: >-
      Platform fact: GitHub's 422 body for a review names `pull_request_review_thread.line` and
      `pull_request_review_thread.diff_hunk`, never which entry of `comments[]` failed, so per-finding
      mapping from the answer is not implementable. `04-egress-api/github.md:85` says "one retry with
      that finding moved to an issue comment"; `:62` builds `comments[]` one per finding. The bounded
      design: one retry, one review without inline comments, one PR comment per finding. This is a design
      correction for the correct-course list, tier: detail, boundary `04-egress-api/github.md:85`.
      Blocker: `04-egress-api/github.md:85` must say "one retry with that review's inline comments moved".
      Severity: medium.
  - summary: >-
      The verdict file holds only `review_url`, so no record names the comment (or thread id) of one
      finding; Story 5.4 cannot answer a finding in its own thread from the record.
    evidence: >-
      `02-factory-records/P_VERDICT.schema.json` requires `review_url` and gives `findings[]` only `n`,
      `path`, `line`, `severity`, `cites` and `text`; `modules.md:285` names the review, not its
      comments. Story 5.4 needs a thread id per finding (`epics.md:1536-1542`). Blocker:
      `02-factory-records/P_VERDICT.schema.json` must carry each finding's comment id or url.
      Severity: high.
  - summary: >-
      `github.md` gives two shapes for a review body: the common Marker row starts every Agent body with
      the display-name header, and the Review row sources the body as `summary` + marker only.
    evidence: >-
      `04-egress-api/github.md:15` versus `:61`. The AC (`epics.md:1524`) and the frozen design both say
      the body holds the verdict and the finding count and nothing else, so the code follows `:61` and a
      review carries neither a header nor a marker. The lookup therefore cannot use a key in the body
      (blocker of fix round 1: it uses `commit_id` and the rendered line instead). Blocker:
      `04-egress-api/github.md`, one clause that excepts a review body from the Marker row. Severity:
      low.
  - summary: >-
      A PR + SHA that already has a verdict file answers `CF104` for a second, different call, which the
      design describes as a request id reused with other input.
    evidence: >-
      `review.verdict` is `snap, written once` (`designs/README.md:112`) and D5 keys it by PR + SHA
      (`:214`). A retry with the same `request_id` and the same input is answered, never refused; only a
      different `request_id` on that PR + SHA, or the same id with other input, is refused as `CF104`
      (`error-codes.md:17`), because silently answering with the first verdict would tell the Review Lead
      its new verdict was posted. Blocker: `02-factory-records/review.verdict.md` has no row for "this SHA
      already has its verdict". Severity: medium.
  - summary: >-
      `shared-domain.md` lists the `GitHubApi` methods and omits `check_runs`, `find_review` and
      `create_review`, so the interface table does not carry what two Stories read and write.
    evidence: >-
      `04-egress-api/github.md:31` and `:36` name the calls; `shared/domain/apis/github_api.py` carries
      them. Inherited from Story 5.2's last-but-one `deferred:` entry. Blocker: the design package.
      Severity: low.
  - summary: >-
      The runner refuses a `summary` that is not the rendered verdict line, and no design row says the
      field must be that line.
    evidence: >-
      `03-ingress-api/rpc/agent.review.verdict.md` describes `summary` as "Short overall message:
      verdict and finding count" and its two examples ("Send back: 2 findings.", "Approve.") are exactly
      what the rule renders; the refusal is `CF101`. Blocker: `03-ingress-api/rpc/agent.review.verdict.md`,
      one sentence naming the exact line. Severity: low.
  - summary: >-
      A retried call whose posted review holds the same verdict and count but different finding text is
      adopted, and the repair writes a file whose findings the posted review does not carry.
    evidence: >-
      The lookup proves a review by `commit_id` and the rendered body (`Approve.` / `Send back: N
      findings.`), and neither a record nor a GitHub read returns a review's inline comment text per
      finding, so two calls with the same verdict and count are indistinguishable. This is the residual
      risk of the cut-after-post repair. Blocker: `02-factory-records/P_VERDICT.schema.json` has no
      per-comment id or url to compare. Severity: medium.
  - summary: >-
      A verdict on a SHA that is no longer the PR head is accepted, because nothing reads the head and
      GitHub accepts a review on an older commit of the PR.
    evidence: >-
      `error-codes.md` has no code for "the SHA is not the PR head", and `agent.review.verdict.md` names
      none; `github.md:59-62` posts the review at the caller's `sha` without reading the head. Refusing
      would need a new code. Blocker: `01-project-structure/error-codes.md` must name a code for a SHA
      that is not the PR head, and `agent.review.verdict.md` must add it to the error table. Severity:
      medium.
---

<frozen-after-approval reason="human-owned intent — do not modify unless human renegotiates">

## Intent

**Problem:** `celestia review verdict` answers `CF611` today: the method is in `CONTRACT_METHODS`
(`shared/domain/rules/agent_command_catalog.py:1373`) and no module serves it, so the Review Lead can
review a PR but cannot deliver one verdict. Nothing stops a finding with no citation, nothing posts one
comment per finding on its line, and nothing makes a retried call post one review.

**Approach:** build `SubmitVerdictUseCase` behind the designed contract. It reuses Story 5.2's
`review_refusal` gate (`CF304`), renders the review body and every comment from pure rules, posts one
`COMMENT` review through a new `GitHubApi.create_review`, gives each finding a line comment or a PR
comment, then writes `reviews/<pr>/<sha>.json` once. The lookup finds a posted review by its `commit_id`
and rendered body, so a retry posts nothing twice.

## Boundaries & Constraints

**Always:** one review per call, event `COMMENT`; the review is posted before any PR comment of that call;
its body is the rendered verdict line, nothing else; one inline comment per finding that
has `path` and `line`, body exactly `<n>. [<severity>] <cites>: <text>`; a finding with no line becomes
one PR comment; every citation is checked before any GitHub call; `CF304` is Story 5.2's gate, unchanged;
the verdict file is a snap written once, after the review exists; a retry with the same `request_id` and
the same input answers the first record; `shared/domain/` stays standard library only.

**Never:** no GitHub approval (`event: APPROVE`) and no review request change; no state move, no merge,
no `pr_grade`; no new `CF<NNN>`; no edit to `review_packet.py`, to any record schema, or to the design
package; no holdout text, Lab Diary or Lab note in any body; no `.factory/` write for a refused call.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| SEND_BACK | green CI and a passing holdout at the SHA, `send-back`, 2 findings with `path` + `line` | one `COMMENT` review, 2 inline comments, body `Send back: 2 findings.`; file with `verdict: send-back`, `review_url`, `findings[].n` 1 and 2 | N/A |
| APPROVE | `approve`, 0 findings | one `COMMENT` review with `comments: []`, body `Approve.`; file `verdict: approve` | N/A |
| NO_LINE | one finding with `cites` and `text`, no `path`/`line` | that finding becomes one PR comment; the review holds the others | N/A |
| NO_CITATION | `cites: ""` or `" "` | nothing posted, nothing written | `CF101`, naming the finding's `n` |
| LINE_NO_PATH | `line: 18` and no `path` | nothing posted | `CF101`, `path: finding 1 names a line but no path` |
| SUMMARY_OTHER | `summary` is not the rendered line | nothing posted | `CF101`, naming the line it expects |
| GATE | a red check, another `validating` SHA, or no holdout at the SHA | nothing posted, nothing written | `CF304`, Story 5.2's detail |
| REFUSED_422 | GitHub answers `HTTP 422` to the review; the review is posted before any PR comment, so nothing of that call is on GitHub | exactly one retry: one review with `comments: []`, then exactly one PR comment per finding — the lined ones that were demoted and the no-line ones, once each | N/A |
| REFUSED_422_AGAIN | the retry also answers `HTTP 422` | no second retry, no file | `CF502` with GitHub's reason |
| RETRY_SAME_ID | same `request_id`, same input, the review whose body holds this key is already on GitHub, and no verdict file | no second write to GitHub; the file is written from that review's `review_url`, and the answer carries that record | N/A |
| FILE_SAME | the file exists with this `request_id` and the same input | the file's answer, plus the comment reads a repair needs, and no write | N/A |
| FILE_OTHER | the file exists with this `request_id` and different input | nothing posted | `CF104`, naming the file |
| SHA_USED | the file exists with a different `request_id` for this PR + SHA | nothing posted, nothing written | `CF104`, naming the file and the SHA |
| SHA_UNKNOWN | the run log holds no `validating` move for the Story | nothing posted | `CF304` |

</frozen-after-approval>

## Code Map

- `runtime/celestia/modules/story/story_controller.py:16-37` -- three use cases and three methods; add
  `submit_verdict` and `review_verdict` beside `worktree_list`.
- `runtime/celestia/modules/story/story_module.py:9-14` -- the method map; the order is asserted by
  `test_story_module.py:42`, and `agent.review.verdict` sits third (catalog order, `_api.json`).
- `runtime/celestia/shared/domain/rules/review_verdict.py` -- NEW: the pure half, shaped like
  `readiness_grade.py:1-37` (docstring, constants, one frozen dataclass, small functions):
  `verdict_path(pr, sha)`, `verdict_line(verdict, findings)`, `summary_refusal(summary, verdict,
  findings)`, `citation_refusal(findings)`, `inline_body(n, finding)`, `comment_text(n, finding)`.
- `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py` -- NEW: the call in `modules.md:285`
  order: the two `CF101` rules, the file, the gate, the key lookup, the post, the PR comments, the file.
- `runtime/celestia/modules/story/models/requests/submit_verdict_request.py` -- NEW: `Finding` and
  `SubmitVerdictRequest.from_params`, shaped like `holdout_result_request.py:22-45`.
- `runtime/celestia/modules/story/models/presenters/verdict_presenter.py` -- NEW: `verdict_path` and
  `review_url`, the two Result fields of `agent.review.verdict.md`.
- `runtime/celestia/shared/domain/types/github_objects.py:58-63` -- `Comment` is the shape to copy for
  `Review(id, url)`, `ReviewComment(path, line, body)` and `NewReview(commit_id, body, comments)`.
- `runtime/celestia/shared/domain/apis/github_api.py:34-40` -- `find_comment`/`comment`; add
  `find_review(number, key)` and `create_review(number, review)`, and `ReviewLineRefused(Exception)` for
  the one answer the caller must treat differently.
- `runtime/celestia/shared/api/impl/github_gh_api.py:116-147` -- the two methods to mirror; `_documents`
  `:342` reads `--paginate` pages, `_json` `:330` a single answer, `_call` `:357` owns renewal and pace,
  `_answer_failure` `:454` maps stderr to `CF501`/`CF502`. `create_review` re-reads the `HTTP 4xx` the
  message carries and raises `ReviewLineRefused` only for `422`.
- `runtime/celestia/shared/domain/rules/review_packet.py:25-49` -- `review_refusal` is the whole `CF304`
  gate; call it, change nothing.
- `runtime/celestia/shared/domain/entities/run.py:69,89` -- `Run.from_records` and `validated_sha`, the
  SHA the last `validating` move recorded.
- `runtime/celestia/shared/domain/rules/record_files.py:69-77` -- `record_source("run-state"|"holdouts",
  story_id=…)` answers the two logs the gate reads.
- `runtime/celestia/shared/files/repositories/json_snapshot_repository.py:32-64` -- `read` answers `None`
  for a file never written, `replace` archives then renames; "written once" is this Story's read-first,
  and the file path must end `.json` for `relative_path` (`factory_files.py:14-27`).
- `runtime/celestia/shared/domain/rules/github_writes.py:63-85` -- `body_for`, `agent_marker` and
  `outside_action_key`; the key is `outside_action_key("review", f"{pr}-{sha}", request_id)`.
- `runtime/celestia/modules/github_writes/usecases/post_comment_usecase.py:23-33` -- the lookup-then-write
  shape for one Agent comment.
- `runtime/celestia/modules/github_writes/usecases/fakes.py:24-60` -- `FakeGitHub`; add `check_runs`,
  `find_review`, `create_review` so one runner test can serve the command.
- `runtime/celestia/apps/runner_app.py:622-634` -- the story controller is built here; `github`, `records`,
  `snapshots` and `sessions.registry` are all in scope.
- `runtime/celestia/apps/test_runner_app.py:1478` -- `FakeGitHub` arrives through `_outside(github=…)`;
  the `CF611` test at `:1460` is about `request grade` and stays.
- `skills/factory-review-lead/SKILL.md:61-90` -- `## Review a Story PR`; the new `## Post the verdict`
  goes after it, with the finding it lists.
- `runtime/celestia/shared/files/repositories/test_review_lead_skill_review.py:13-66` -- the wording
  test to copy: one assertion per clause, and the section's place.
- `tests/uat/harness/story-3-7/fake-gh.py:248-254` -- the `api` branches; it needs `pulls/<n>/reviews`
  (POST and `--paginate`), `pulls/<n>/reviews/<id>/comments` (the repair's anchor read),
  `issues/<n>/comments` (the marker read) and a seeded `commits/<sha>/check-runs` answer.

## Tasks & Acceptance

**Execution:**
- [x] `runtime/celestia/shared/domain/rules/review_verdict.py` -- NEW: path, verdict line, the two `CF101`
  details, the inline body, the PR-comment text, the stable comment key, the canon body and the review-id
  parse -- one pure place for every string the call writes.
- [x] `runtime/celestia/shared/domain/rules/test_review_verdict.py` -- NEW: one case per matrix row the
  rule owns, both verdicts, singular and plural, `cites` blank and whitespace, and the exact comments.
- [x] `runtime/celestia/shared/domain/types/github_objects.py` -- EDIT: `Review`, `ReviewComment`,
  `NewReview` -- the objects the two API methods carry.
- [x] `runtime/celestia/shared/domain/apis/github_api.py` -- EDIT: `find_review`,
  `review_comments`, `pull_comment_bodies`, `bot_login`, `create_review` and `ReviewLineRefused` -- the
  outside-call interface the use case fakes.
- [x] `runtime/celestia/shared/api/impl/github_gh_api.py` -- EDIT: those methods, `event: COMMENT`,
  `commit_id`, `side: RIGHT`, the bot-login filter, the `line or original_line` read and the `422` mapping
  -- the one place `gh` runs.
- [x] `runtime/celestia/shared/api/impl/test_github_gh_api.py` -- EDIT: the reviews argv, the payload
  `create_review` sends, the found review, `422` raising `ReviewLineRefused`, and `404` staying `CF502`.
- [x] `runtime/celestia/modules/story/models/requests/submit_verdict_request.py` -- NEW: the seven fields
  and `Finding`, with the type guards the other Story requests carry.
- [x] `runtime/celestia/modules/story/models/presenters/verdict_presenter.py` -- NEW: the two Result
  fields, and nothing else.
- [x] `runtime/celestia/modules/story/usecases/submit_verdict_usecase.py` -- NEW: the order in Design
  Notes, the one retry, and the file written last.
- [x] `runtime/celestia/modules/story/usecases/test_submit_verdict_usecase.py` -- NEW: every matrix row,
  plus the posted payload, the file's exact bytes, the retry counting exactly one review and one comment
  per finding, and one test each for the three idempotency cases (RETRY_SAME_ID, FILE_OTHER, SHA_USED).
- [x] `runtime/celestia/modules/story/story_controller.py` and `story_module.py` -- EDIT: the fourth
  method, in catalog order.
- [x] `runtime/celestia/modules/story/test_story_module.py` -- EDIT: four methods in order, and the
  verdict answer.
- [x] `runtime/celestia/modules/github_writes/usecases/fakes.py` and `apps/runner_app.py` -- EDIT: fake
  the review methods; pass `github`, `records`, `snapshots` and `sessions.registry`.
- [x] `runtime/celestia/apps/test_runner_app.py` -- EDIT: one review-lead call that answers `CF000` with
  both fields, posts one `COMMENT` review, and writes the file.
- [x] `skills/factory-review-lead/SKILL.md` -- EDIT: `## Post the verdict` after `## Review a Story PR`:
  call `celestia review verdict` **once per PR SHA** with the Story, the PR, the SHA, the verdict, the
  exact summary line and every finding; **never approve on GitHub**, because the approval is the verdict
  file and the runner's review is always a comment; give `path` and `line` when the line is in the diff
  and **omit both when it is not**, so that finding becomes its own PR comment; `cites` names a Blueprint
  section, a Story criterion or a failed holdout id, and **a blank `cites` is refused**; a finding about
  the PR as a whole leaves `path` and `line` out; the answer's `review_url` is the review it posted; a
  `CF304` goes back to the Delivery Manager, and a `CF101` is fixed and called again with the same
  `request_id`.
- [x] `runtime/celestia/shared/files/repositories/test_review_lead_skill_verdict.py` -- NEW: one wording
  per clause above, and the section's place between `## Review a Story PR` and `## Ask for help`.
- [x] `tests/uat/testcases/TC-5.3-*.md` and `tests/uat/test-plan.md` -- NEW: the five cases below.

**Acceptance Criteria:**
- Given a Story PR at a SHA whose CI is green and whose holdout passed, when the Review Lead calls
  `celestia review verdict` with `send-back` and two findings, then one GitHub review with event `COMMENT`
  carries two inline comments in the AC's format and a body of the verdict and the count, and the file
  holds the same two findings numbered from 1.
- Given a finding whose `cites` is blank, when the call runs, then it answers `CF101` naming that finding
  and posts nothing.
- Given a finding with no line, when the call runs, then that finding is one PR comment and the review
  carries the others.
- Given GitHub refuses the review with `HTTP 422`, then the call retries once and the findings that had a
  line reach PR comments, and a second `422` answers `CF502`.
- Given the same `request_id` and the same input twice, then the second call finds the review by its
  `commit_id` and rendered body, posts nothing, writes the verdict file from that review's `review_url`
  when the file is missing, and answers the same `review_url` with status `ok` — never `CF104`; an
  existing file with that input is answered unchanged.
- Given a used PR + SHA whose file holds another `request_id`, or the same `request_id` with different
  input, then the call answers `CF104` naming the file and posts nothing.
- Given an `approve` verdict, then the review's event is `COMMENT` and the approval exists only in the
  verdict file.

## Implementation Notes

## Spec Change Log

## Review Triage Log

## Design Notes

**Code or skill text.** The runner owns every fact the AC can be refused or proved on: the RPC, the
`CF101` citation and summary checks, the `CF304` gate, the review and comment posts, the record and the
idempotency key (AC 1 to 7 as the matrix rows SEND_BACK, APPROVE, NO_CITATION, NO_LINE, FILE_SAME,
REFUSED_422, RETRY_SAME_ID). The skill owns only judgement and wording: when the Review Lead calls it,
that a finding names the file and line it is about, the three severities, and how it words `cites` and
`text` (AC 1's content and AC 2's citation, which no rule can invent), and that it never approves on
GitHub (AC 7's wording). The skill states the exact summary line, because the runner refuses any other.

**Post, then write.** `modules.md:285` orders it: "posts one GitHub review … then writes the verdict
file (D5)". The record makes it necessary too: `review_url` is a required field of `P_VERDICT`, so the
document cannot be built before the review answers. A cut between the two is repaired by the retry,
which finds the review by its `commit_id` and rendered body and writes the file.

**The order of the checks: input, file, recorded SHA, lookup, evidence, post, file, comments.** The two
`CF101` rules run first, so a call the runner cannot accept touches no file and no GitHub. The file comes
next, so a repeated call answers its record. The recorded `validating` SHA is compared before any `gh` read,
so a SHA no move validated is refused `CF304` even when GitHub is down. The review lookup follows, and CI
and the holdouts are read only when something will be posted: a retry that answers its file, or adopts the
review of this SHA, must still answer after CI turns red, or a cut after the post could never be repaired.
`agent.review.verdict.md` keeps `CF304` before `CF501`/`CF502` because that compare is local.

**The body is rendered, and the caller's `summary` must equal it.** `Approve.` with no findings,
`Send back: 2 findings.` with one or more. That makes the AC's "body with only the verdict and the finding
count" a fact of the code, not a promise of the skill, and both examples in
`agent.review.verdict.examples.json` are exactly what it renders. A mismatch is `CF101` naming the line.
The body carries no marker, because AC 1 allows nothing but the verdict and the count.

**`blocking flags` is `severity: blocking`.** The AC names "findings and blocking flags"; the request has
no separate flag, and `agent.review.verdict.md`'s `severity` enum is `blocking`, `should-fix`,
`suggestion`. Nothing else is added.

**The lookup is `commit_id`, the rendered body and the Factory bot, because the body holds no key.** AC 1
fixes the review body to the verdict and the finding count, so the outside-action key cannot ride in it
(fix round 1's blocker). The lookup lists the PR's reviews and keeps only the Factory App's own, by the
bot login the adapter already reaches (`identity().author_name`), because a human or Copilot review at
that SHA is not the verdict (fix round 2's blocker). Of those, the one whose `commit_id` is this SHA and
whose body is this call's rendered line is adopted; a Factory review of that SHA with another body answers
`CF104`; every other review is ignored. Bodies compare with surrounding whitespace stripped. Every PR
comment this call posts carries the canon marker of `github.md:21` and AD-16,
`<!-- factory-agent=<fixed id>; key=review.verdict:<story_id>:<pr>-<sha12>#<n> -->`: the key names the
record, the Story, the PR, the short SHA and the finding, so a retry with any `request_id` finds it, and a
person editing the visible text cannot break it. The body keeps the display header of the PR-comment row
(`ARCHITECTURE-SPINE.md:606`). A text that may hold an unclosed fence puts the marker first on its line, so
the fence cannot swallow it.

**Demoting on `422`, exactly once.** GitHub refuses the whole review and posts nothing, and this Story
posts no PR comment before the review answers, so a refused attempt leaves nothing on GitHub. Only a
validation failure (`HTTP 422`) on a review that carried at least one inline comment demotes: `gh` prints
`HTTP 422: Validation Failed (<url>)` and need not name the thread field, so the code does not require it.
A `422` on a review with no inline comment is `CF502` at once, because the retry would be byte-identical;
so is any other refusal. The one retry keeps the body and `commit_id`, drops every inline comment, and
then posts exactly one PR comment per finding: the lined findings it demoted, prefixed with their
`path:line` because the anchor is gone, and the findings that never had a line, once each. A finding
therefore ends with one comment and no finding is commented twice. A second `422` is not retried: the call
answers `CF502` and writes no file. The downgrade is not silent: every demoted finding gets a marker PR
comment, and a persistent cause still surfaces as `CF502` on the retry. Demoting all of them rather than
the offending one is the first `deferred:` entry: the platform's 422 body names no comment index, so the
mapping the design's wording implies cannot be built.

**Idempotency, stated once.** A call with the same `request_id` and the same input answers its file, and a
call that finds no file adopts the Factory review of this SHA whose body is the rendered line. In both
cases the PR comments are then completed from the markers, and the file is written from the review's
`review_url` when it was missing. Nothing is posted twice and the answer is not an error. `CF104` answers
three cases: a Factory review of this SHA whose body differs, the same `request_id` with different input
(including a flipped `verdict`), and a different `request_id` for a PR + SHA that already has its verdict
file. Each case has its own test.

**The file is written before any PR comment, and the comments are best effort.** `review_url` comes from
the review, so the file follows the post; and because a read or a post after it can fail, the file is
written first and the comments are completed second. A completion failure logs and answers `CF502` with the
file already in place, so the next call reads the file and finishes the comments from it. The file answer
completes too, best effort: a stored record whose review GitHub no longer serves is still answered as
written (the accepted finding below).

**A review comment's anchor survives an outdated diff.** GitHub reports `line: null` with `original_line`
set for a comment the diff moved; the adapter reads `line or original_line` and never refuses the read, so
the anchor still matches the finding and no duplicate PR comment is posted. The read is server-scoped:
`pulls/<n>/reviews/<id>/comments --paginate`, an additive read of the Review row (`github.md:31`).

**The repair cannot compare the posted comments.** A review body holds the verdict and the count only, and
`P_VERDICT` holds no per-comment id, so a retry whose render matches adopts the review even if its finding
text differs: the file then records this call's text while GitHub holds the first call's comments. That is
the residual risk of the cut-after-post repair and the second-to-last `deferred:` entry.

**A cut inside the PR-comment loop is completed by the markers.** On adoption, or on a stored-file answer,
the retry reads the review's inline comments and the PR's comment bodies, and posts a marker comment for
each finding that has neither an inline anchor in that review nor its own marker from the Factory bot. A
demoted review's lined findings are recovered, a comment of another SHA, one a person wrote, or a marker a
person pasted suppresses nothing, and a retry with any `request_id` posts no second comment. The AC fixes
only the inline comment format (`epics.md:1522`), so the PR comment body is free to carry the marker and the
display header.

**The request refuses a SHA that is not canonical.** A short or uppercase `sha` would write
`reviews/<pr>/<sha>.json` and never match a review's `commit_id`, so every retry would post a fresh review;
the request therefore requires the full 40 lowercase hex form the design schema uses.

**Accepted findings, no code change.** Three review findings stand, with their reason. A stored verdict
file whose `review_url` points at a review that was later deleted is answered as written, because the file
is the record and `review.verdict` is snap-written-once (D5); asking GitHub again would make a written
record depend on a later state. A SHA still in the PR but no longer its head is accepted, because GitHub
accepts a review on an older commit of the PR and nothing here reads the head: the Review Lead must review
the current head, which the skill says. A `422` that names the review thread field together with another
field still demotes, which is the safe direction, because no finding is lost.

**The gate's SHA check comes before the GitHub reads.** `agent.review.verdict.md` puts `CF304` before
`CF501`/`CF502`, so the recorded `validating` SHA is compared first: a full 40-hex SHA GitHub never saw is
refused `CF304`, not `CF501`, and neither the review lookup nor `check_runs` is made for it.

**The PR comment key is AD-16's form.** It reads `review.verdict:<story_id>:<pr>-<sha12>#<n>`, which names
the record kind, the Story, the PR, the short SHA and the finding, and stays the same across any retry.

**An anchor is a line or a rendered body.** A finding counts as commented when the review holds an inline
comment on its line, or one whose body is the rendered inline body; the body match keeps an outdated
comment anchored when GitHub reports neither `line` nor `original_line`. A finding with no line is never
anchored by an anchor, so a path-only finding that shares a file with an inline one still gets its marker
comment.

**The file is checked against the design, in the test.** The use case writes a fixed document; the test
validates the written bytes against `02-factory-records/P_VERDICT.schema.json` through
`bundled_schema`, so a design change breaks a test rather than a run.

## Verification

**Commands (2026-11-04, `feat/5-3-one-verdict-one-inline-comment`, fix round 6):**
- `uv run --no-project --with ruff==0.17.3 ruff format --check` -- `936 files already formatted`.
- `uv run --no-project --with ruff==0.17.3 ruff check` -- `All checks passed!`.
- `uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 --with pyyaml==6.0.2 pytest` --
  `4223 passed`, 119 more than the 4104 baseline, no failure.
- `node --test "installer/**/test_*.mjs"` -- `tests 36, pass 36, fail 0`.

**What runs, and what is only static:**
- Runs: `test_review_verdict.py` (25 cases: the path, both verdict lines, singular and plural, the summary
  refusal, a blank and a whitespace `cites`, the exact inline and PR-comment bodies, a path-only finding,
  the AD-16 key, the canon body, the fence ordering, the review-id parse, a recorded finding),
  `test_submit_verdict_request.py` (10 cases: a valid call, and the `CF101` guards for `severity`,
  `verdict`, `pr`, a short and an uppercase `sha`, `text`, `cites`, `line` and `path`),
  `test_submit_verdict_usecase.py` (39 cases: every I/O matrix row, the posted payload, the file's exact
  bytes and its `P_VERDICT` validation, the retry counting one review and one comment per finding, its
  body and `commit_id` kept, the cut-after-post repair with its repair reads pinned, the demoted-adoption
  repair with its reads pinned, the marker rules (missing, already present, same text without a marker, a
  marker from a person, all present), a path-only finding beside an inline one and beside an anchorless
  comment, a body anchor for an outdated comment, only the adopted review's comments counting, a failing
  comment on the post path, on the adoption path and on a stored-file retry (the first two keep the file
  and answer `CF502`, the last answers the record), `CF304` before any `gh` read with no lookup made, a
  file deleted and rebuilt under a new `request_id`, a red gate answered from the file and from the
  adopted review, a `CF104` from a review with another body and from a flipped verdict, and the two file
  `CF104` cases), `test_github_gh_api.py` (the review lookup by `commit_id`, body and Factory bot login, a
  human review with the same body and with another body both ignored, the whitespace comparison, one
  review's inline comments by the server-scoped path, `line: null` read as `original_line`, an anchorless
  comment, the PR comment authors and bodies in GitHub's REST `user.login` shape, the bot login, the
  payload `create_review` sends, `ReviewLineRefused` for a `422` on a review with comments whether or not
  it names the thread field, `CF502` when the review carried none, and `404`), `test_story_module.py` (four
  methods in catalog order), `test_story_controller.py` (the verdict answer), `test_runner_app.py` (one
  bound review-lead call that answers `CF000` with both fields, posts one `COMMENT` review and writes the
  file), and `test_review_lead_skill_verdict.py` (24 wording cases and the section's place).
- UAT, all five PASS on the VM: see `### UAT` below.
- Not covered by a test: a repair whose render matches cannot compare the posted comment text (the
  second-to-last `deferred:` entry), and a verdict on a SHA that is no longer the PR head is accepted (the
  last one). A cut inside the comment loop is repaired by the canon marker; a read or post failure keeps
  the file, and the next call finishes the comments from it.

### UAT

Runs `tests/uat/run/2026-11-05-03/` and `tests/uat/run/2026-11-05-04/` on the VM `factory-lab`, headless:
5 PASS, 0 FAIL, 0 BLOCKED. No product defect. Each case used the Story 3.7 scratch harness in the guest,
with a shimmed `gh`, a scratch Factory home and the private tmux server; the User's Mac, keychain and
product repo were untouched. Every observation reads the `gh` stand-in log, a record or a file; no case
needed `cua-vm`.

| Case | Result | Run | The one observation that decided it |
| --- | --- | --- | --- |
| TC-5.3-01 | PASS | `tests/uat/run/2026-11-05-03/` | one `POST` on `pulls/42/reviews`, `event COMMENT`, body `Send back: 2 findings.`, two inline comments (`src/auth/lock.py:18` `1. [blocking] PRD FR-12 AC2: …` and `src/auth/lock.py:7` `2. [should-fix] architecture §4.3: …`), no `issue comment 42`, and `reviews/42/<sha>.json` holds both findings numbered from 1 (15/15) |
| TC-5.3-02 | PASS | `tests/uat/run/2026-11-05-04/` | `answer invalid CF101`, message `cites: finding 1 names no citation; cite a Blueprint section, a Story criterion or a failed holdout id`, `github writes 0`, `file exists False` (7/7) |
| TC-5.3-03 | PASS | `tests/uat/run/2026-11-05-03/` | the review carries one inline comment (`1. [blocking] PRD FR-12 AC2: The lock never ends.`) and exactly one `issue comment 42`, headed `**[Aether · Review Lead]**`, whose finding line is `2. [suggestion] Story 4-2 criterion 3: …` (10/10) |
| TC-5.3-04 | PASS | `tests/uat/run/2026-11-05-03/` | after the seeded `HTTP 422`, the retry posted `event COMMENT` with 0 inline comments and the PR got one comment per lined finding, each with its `path:line` and its own marker `<!-- factory-agent=review-lead; key=review.verdict:4-2:42-3f9a1c2b7d4e#1 -->` / `#2`; the deleted file was rebuilt on a second call with 2 review posts in total, so adoption posted no comment (18/18) |
| TC-5.3-05 | PASS | `tests/uat/run/2026-11-05-03/` | both calls answered `ok CF000` with the same `review_url`, `review posts 1`, `review lookups 1`, `pr comments 0`, and the file kept the first URL (11/11) |

Run `tests/uat/run/2026-11-05-03/` is history: 4 PASS, 1 FAIL. The FAIL was case material, not a product
defect: TC-5.3-02 expected the status word `refused`, where `error-codes.md:14` gives `CF101` the status
`invalid`, and expected only the first clause of the message. The corrected case re-ran green in
`2026-11-05-04/`.

**AC coverage:** AC 1 by TC-5.3-01; AC 2 by TC-5.3-02; AC 3 by TC-5.3-03; AC 5 by TC-5.3-05; AC 4's one
retry by TC-5.3-04 and AC 4's second `422` answering `CF502` by
`test_submit_verdict_usecase.py:462`. AC 6's two `CF104` cases are proven by
`test_submit_verdict_usecase.py` only, and no UAT case builds them. AC 7 by
`test_should_send_one_comment_review_with_no_inline_comment_when_the_verdict_is_approve`
(review has no inline comment, body `Approve.`, file `approve`) and by the `create_review` payload test
that asserts `"event": "COMMENT"` (`test_github_gh_api.py:1210`); no UAT case builds it.

**Gaps that stay:** a repair whose render matches cannot compare the posted comment text (the
second-to-last `deferred:` entry), and a verdict on a SHA that is no longer the PR head is accepted (the
last one). Both have unit tests of the accepted behaviour and no design row that would refuse them.

## Deferred

The eight items are in this spec's `deferred:` frontmatter, and each names its `Blocker:`. The build
mirrors them into `.ai-aftifacts/implementation-artifacts/deferred-work.md`.

## UAT cases

- `tests/uat/testcases/TC-5.3-01-a-send-back-posts-one-review-with-two-inline-comments.md` -- Given green CI
  and a passing holdout at the PR SHA, when the Review Lead sends back two findings, then the shim logs one
  `pulls/42/reviews` POST with `event: COMMENT`, two `comments[]` entries in the AC's format and a body of
  `Send back: 2 findings.`, and `reviews/42/<sha>.json` holds both findings.
- `tests/uat/testcases/TC-5.3-02-a-finding-with-no-citation-is-refused.md` -- Given a finding whose `cites`
  is blank, when the call runs, then `celestia` prints `invalid CF101` naming finding 1, the shim logs no
  review POST and no verdict file exists.
- `tests/uat/testcases/TC-5.3-03-a-finding-with-no-line-becomes-a-pr-comment.md` -- Given one finding with a
  line and one without, then the review carries one inline comment and the PR gets one `issue comment`
  whose body names that finding.
- `tests/uat/testcases/TC-5.3-04-a-refused-inline-comment-moves-to-a-pr-comment.md` -- Given the shim answers
  `HTTP 422` to the first review POST, then one retry posts a review with no inline comments and the PR gets
  one comment per finding that had a line.
- `tests/uat/testcases/TC-5.3-05-the-same-request-id-posts-one-review.md` -- Given a first call that posted
  its review, when the same JSON runs again, then the shim logs one review POST in total and no second
  comment, and both calls answer status `ok` (never `CF104`) with the same `review_url`.
