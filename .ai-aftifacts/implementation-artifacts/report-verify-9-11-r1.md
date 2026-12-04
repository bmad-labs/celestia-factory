# Verify report — Story 9.11: The User's words reach the Agent

Object: branch `feat/9-11-user-words`, head `1057388`, base `main` `6d9e69c` (clauses 11–13 at
`b1c6633`). Verdict: **PASS**, one low finding.

Head moved to `8683f34` while this verification ran (concurrent build work). This report judges
`1057388` only. Gates ran on a pristine `git archive 1057388` export at `/tmp/verify-9-11-head`;
mutations ran on a copy at `/tmp/verify-9-11`. No product file, design file, record or test was
edited, and no VM, merge or push was started.

## Gates (on `1057388`)

| Gate | Command | Result |
| --- | --- | --- |
| 1 | `ruff format --check` | 1137 files already formatted — PASS |
| 2 | `ruff check` | All checks passed — PASS |
| 3 | `pytest` | **6107 passed, 0 failed** — PASS (matches the record) |
| 4 | `node --test "installer/**/test_*.mjs"` | 36 pass, 0 fail — PASS |

Design checks: `tools/check_api.py` 47 methods / 280 negative cases / 0 problems;
`tools/check_gh.py` 31 commands / 16 subcommands / 0 problems;
`tools/render_agent_commands.py --check` clean. PASS.

## Mutations (each made in the copy, each reverted after)

| Mutation | Test that failed | Failure |
| --- | --- | --- |
| `github_watch.py:295` cap removed (`return body.strip()`) | `test_should_cut_the_text_at_four_thousand_characters_when_the_words_are_longer` | `assert 4001 == 4000` (`test_github_watch.py:215`) |
| `reply_item` loses `**_words(comment.body)` (`github_watch.py:196`) | `test_should_carry_the_users_words_in_text_when_a_reply_item_is_written` | `KeyError: 'text'` (`test_github_watch.py:180`) |
| `AskUserQuestion` branch removed (`check_tool_use_usecase.py:54-56`) | `test_should_deny_cf208_and_report_nothing_when_the_agent_asks_the_user_a_question` | `None != deny` (`test_check_tool_use_usecase.py:60`) |
| `draft`/`assignee` dropped from `NewPullRequest` (`open_pr_usecase.py:112-113`) | `test_should_open_a_draft_plan_pr_assigned_to_the_user_when_a_split_is_asked` | `(False, None) != (True, 'octocat')` (`test_open_pr_usecase.py:126`) |
| Quote lines dropped from `escalation_context` (`silver_review.py:92`) | `test_should_quote_each_flags_code_and_recommend_a_next_step_when_a_silver_escalation_opens` | `'+ LOCKED = True' not in context` (`test_silver_review.py:158`) |

All five mutations turn the named AC test red, and each test is green at `1057388`.

## AC verdict

| AC | Verdict | Evidence |
| --- | --- | --- |
| 9.11-1 words in `text`, link in `ref` | PASS | `github_watch.py:35` `WORDS_LIMIT = 4000`; `:288-295` `user_words` strips and cuts; `:298-300` `_words` omits empty text; `:196,208,226,238,283` on reply, Plan reply, review, Silver comment and issue; ids keep the comment/review/issue key at `:198,210,228,240,285`; bodies typed at `github_objects.py:143-154` (`IssueComment`), `:158-171` (`PullReview`), `:124-139` (`UserIssue`); parsed at `github_gh_api.py:180-188`, `:193-215`, `:261-269`, `:274-288`; answer carries it at `inbox_presenter.py:22,27,46`; schema `agent.inbox.schema.json:76-81` (`maxLength: 4000`) and `P_INBOX_ITEM.schema.json:54-58` |
| 9.11-2 `AskUserQuestion` denied `CF208` | PASS (test coverage gap, F1) | `check_tool_use_usecase.py:54-56` denies before write and holdout, no `_report`; all seven `runtime/settings/*.json` matchers end `|AskUserQuestion`; `test_render_settings.py:269-279` renders 6 of the 7 templates |
| 9.11-3 draft Plan PR assigned to the User | PASS (open half) | `open_pull_request_request.py:32-33,57-58`; `open_pr_usecase.py:112-113`; `github_gh_api.py:118-121` adds `--draft` and `--assignee` only when set; PO skill `skills/factory-po/SKILL.md:398-406` (`draft: true`, `assignee` from `user_github_login`) and `:458-459` (waits for `user-reply` `text`); tests pin it. Merge of a draft is deferred, see below |
| 9.11-4 Silver quotes code and recommends | PASS | `silver_review.py:32-46` per-flag `RECOMMENDATIONS`; `:82-95` `escalation_context` quotes each flag then its recommendation; `:98-101` fence per flag with code; `execute_request_usecase.py:468-473` one `quotes` map shared by ask and Escalation; `:587` passes it |

## Remaining checks

- **`agent.inbox` `text`/`detail`.** The design now lists both (`agent.inbox.md` result table;
  `agent.inbox.schema.json:76-88`). The presenter carries `text` only (`inbox_presenter.py:22-46`).
  `detail` is the red-check item of Story 9.12 and is not due here. No conflict: both fields are
  optional in the closed item schema.
- **Draft-PR blocker.** Recorded with an owner, not dropped:
  `spec-9-11-...md:9` (deferred, owner `9.11 follow-up / correct-course`) and
  `deferred-work.md:533-535`, whose Unblock says "9.12 adds the `gh pr ready` egress row and the merge
  marks a draft ready first."
- **UAT.** `TC-9.11-01` is `NOT RUN`, never `BLOCKED`, for the court + real GitHub App comment reason
  (`TC-9.11-01-...md:8-30`; `test-plan.md:631`).
- **Story record counts.** `## Verification` says 1137 / all checks / 6107 passed / 36 pass — all match
  the measured gates. PASS.

## Findings

| # | Severity | Finding |
| --- | --- | --- |
| F1 | Low | AC2's "every shipped template" test omits `Role.DEV`: `test_render_settings.py:269` parametrizes `(*SHARED_ROLES, Role.VALIDATOR)` = 6 roles, while `runtime/settings/dev.json` is the seventh shipped template. The file does name `AskUserQuestion` (checked by hand), so behaviour is correct; a future drift in `dev.json` would not be caught. The record (`spec-9-11-...md:57,76`) and report (`report-build-9-11.md:70`) call it "all seven templates"; that is an overclaim. Fix: add `Role.DEV` to the parametrization in a follow-up (test-only change). |

Pre-existing, outside this Story: `04-egress-api/github.md` names `gh issue list --state all` for new
User issues, while `github_gh_api.py:201-203` reads `--state open`. The row is unchanged by this Story;
not fixed here.

## Not verified

The live GitHub round trip (real `gh` body parse, real App comment), a real court acting on the words,
and the draft-PR merge (`gh pr ready`) remain unproven, as the record states.
