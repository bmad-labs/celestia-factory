# Report: Story 9.22 — the PR an Agent opened is a fact the court can read

Implementation commit: `8e83784eeb4bda0c134007b236feb06c3f99495f`.
Branch: `story/9-22-the-pr-an-agent-opened-is-a-fact-the-court-can-read`, from
`feat/epic-9-reliability` at `6d63f744`. No merge, no push.

## What changed

**AC 1 — the proved PR reaches the record and the Delivery Manager's item.**

`runtime/celestia/shared/domain/rules/build_result.py` gains the proof type beside `BuildOutcome`:

```python
class PrProof:
    present: bool
    number: int | None = None
```

and `BuildOutcome` gains `pr: int | None = None`.

`runtime/celestia/modules/delivery/usecases/read_build_result_usecase.py`:

- `_pr_at_head` answers `PrProof | None`. `None` stays the read fault; `PrProof(False)` is "absent";
  `PrProof(True, pull.number)` is the open PR at `head`.
- `_await_pr` passes `proof.present` to `pr_wait_outcome` and sets the number on an `in-review` outcome:
  `outcome = replace(outcome, pr=proof.number)`.
- `_write` adds the field after `dirty`, under a guard:
  `if outcome.status == IN_REVIEW and outcome.pr is not None: fields["pr"] = outcome.pr`.
  The request key stays `f"{RUNNER}:build:{story_id}:{head_sha[:12]}:{claim_id}"`.
- `_ring` names it: `pr = record.fields.get("pr")` then `text = f"{text} at PR #{pr}"`. The Validator text
  is unchanged.
- `_ring_late` rejects `None` or `not proof.present`.

**AC 2 — one pure recipient rule, and one ring for a lost message.**

`runtime/celestia/shared/domain/rules/display_names.py` gains:

```python
def message_recipient(address: str, names: Mapping[str, str], sessions: Iterable[Session]) -> str | None:
```

Order: display name, exact `agent_id`, exact `session_id`, the `uds:…/<pid>.sock` pid form, then a unique
prefix (with and without the UUID dashes). Zero or two distinct `agent_id`s answer `None`. An unknown socket
pid answers `None` and does not fall through to a prefix.

`runtime/celestia/modules/observing/usecases/record_sent_message_usecase.py`:

- `execute` is `receiver = message_recipient(request.to, names, self._registry.sessions())`.
- `_session_agent` is deleted; the rule holds its socket branch.
- `_report_unnamed` keeps the one `dm-recipient` problem and calls `_ring_sender`.
- `_ring_sender` appends one `notice` to the sender's inbox with `ref` `registry/health.json`, summary
  `"the message was not delivered; resend by display name"`, the request session id, and key
  `f"runner:dm-recipient:{sender}:{request.session_id}:{request.to}"`. It wakes the sender with `NOTICE`
  only when the append wrote a new item. Key scope is Q2: one notice per (sender, session_id, address).
  The health problem writes no wake; the digest's later item is a different fact (Q3).

**AC 3 — the Blueprint Change PR goes to the User.**

`runtime/celestia/modules/github_writes/usecases/open_pr_usecase.py` adds `BLUEPRINT = "blueprint"` and
passes:

```python
assignee=(
    self._config.load().factory.user_github_login
    if request.kind == BLUEPRINT
    else request.assignee
),
```

The existing-PR return stays before the open. For a `blueprint` kind the handler adds `user_github_login`
to that PR, so a retried N7 open still assigns the User; every other kind is not re-assigned.

**UAT.** `tests/uat/testcases/TC-9.22-01-the-pr-an-agent-opened-is-a-fact.md` gains Scenario 4: the sender
ring for `a1f1fd86d406e0b51`. The notice is the observation; the wake is not a pass condition.

**Spec.** `status: 'in-review'`; `## Verification` holds the counts, the red table and the SHA. The AC 2
test map now names the tests that exist (Q1 split).

## Red → green

| AC | Test | Red | Green |
| --- | --- | --- | --- |
| 1 | `test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review` | `KeyError: 'pr'` | pass |
| 1 | `test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review` | summary ended `in-review` | pass |
| 2 | `test_should_write_one_channel_message_when_to_is_a_session_id` | no channel record (0 unpacked) | pass |
| 2 | `test_should_answer_none_when_to_is_the_claude_subagent_id_a1f1fd86d406e0b51` | `ImportError: message_recipient` | pass |
| 2 | `test_should_ring_the_sender_once_when_to_matches_nothing` | empty sender inbox (0 unpacked) | pass |
| 3 | `test_should_assign_the_user_when_the_architect_opens_blueprint_pr_157_with_no_assignee` | `('main', None) != ('main', 'phanes')` | pass |

Guards stayed green before and after: `test_should_write_no_pr_when_the_result_is_blocked`,
`test_should_keep_the_record_key_when_the_pr_is_added`,
`test_should_keep_the_typed_assignee_when_the_kind_is_plan`, `test_should_not_assign_when_the_kind_is_story`,
`test_should_write_no_second_item_or_wake_when_the_same_message_is_reported_again`.

Two existing tests changed their assertion because the sender ring now writes one record on the unmatched
path: `test_should_write_no_record_and_open_one_problem_when_the_name_maps_to_no_agent` and
`test_should_open_the_problem_and_record_nothing_when_the_socket_pid_is_unknown` assert "no channel message"
and one notice. One existing delivery test now expects `at PR #42`.

## Gates

| Command | Result |
| --- | --- |
| `ruff format --check` | `1182 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7241 passed in 683.73s (0:11:23)` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |
| schema parity `diff -u` | exit 0, no difference |

Targeted suites, before the full run: 237 passed across the five touched test files.

## Deviations

1. **Extra rule test.** Added `test_should_resolve_a_session_id_prefix_when_the_dashes_are_left_out`, because
   the rule compares a session-id prefix with and without dashes. The plan's test list had no test for it.
2. **Spec test map.** Corrected the AC 2 row to the tests that exist (Q1 split). The plan called this a
   one-line correction; the spec is the artifact, so it now states it.
3. **Format.** `ruff format` reformatted the one new blueprint test; no other file moved.
4. **Records commit.** The spec and this report land in a second, `docs(9-22)` commit, because the spec
   records the implementation SHA.
5. **UAT NOT RUN.** No VM step ran in this build.

## Review fixes

After the first build, two review lenses found gaps. All seven fixes are tests, plus the code each one
needed.

**Gap lens.**

1. Two different bad addresses in one sender's session now have a test:
   `test_should_ring_the_sender_for_each_lost_address_when_one_session_sends_two` asserts two notices and two
   wakes. A sender-only key fails it.
2. The PO's Blueprint PR test now asserts `opened.assignee == "phanes"`, so a Role-keyed assignee mutant
   fails.
3. `test_should_keep_one_notice_when_the_sender_wake_fails` uses a bus that raises: the notice is still
   recorded and the `dm-recipient` problem still opens, per D16.

**Edge lens.**

1. **High — a `to` that cannot be a `requestId`.** The notice key used the raw address, so a space or a long
   value made the append fail and the sender heard nothing. `_notice_key` (`record_sent_message_usecase.py`)
   now uses the address when it matches `^[A-Za-z0-9:._/-]+$` and the whole id stays within 128 characters,
   else `sha256(address)[:12]`. The digest is stable across retries. Three inputs are tested: a space, a
   leading space, and 80 characters; each writes one notice and one wake after two calls.
2. **Medium — the address `"-"`.** The dashless form normalized to the empty string and matched the only
   session. `message_recipient` now skips the dashless compare when that form is empty;
   `test_should_answer_none_when_the_address_is_only_dashes` covers it.

**Blind r1.**

1. **Medium — a late ring on a pre-9.22 record.** `_ring_late` dropped `proof.number`, and `_ring` read only
   the record. `_ring` now takes `pr` and uses it when the record has no integer `pr`;
   `test_should_name_the_proved_pr_when_a_record_written_before_the_field_is_rung_late` asserts the DM
   summary names `PR #42`.
2. **Medium — a retried Blueprint open.** The existing-PR return skipped the assign. For a `blueprint` kind
   it now calls `assign(existing.number, user_github_login)`; `assign` is idempotent (AD-16).
   `test_should_assign_the_user_when_a_blueprint_pr_already_exists` asserts `[(41, "phanes")]`.

**Gap lens, round 2.**

1. **Digest collision.** The 12-hex digest collided on two real inputs (`"collision 10054453"` and
   `"collision 49390026"` share `34c4d9d16154`), so a second notice was suppressed. `KEY_DIGEST` is now 32
   hex; the whole key stays under 128 characters.
   `test_should_write_two_notices_when_two_unsafe_addresses_would_share_a_short_digest` writes both and
   retries one: two notices, two wakes.
2. **Session in the key.** `test_should_ring_once_for_each_session_when_one_address_is_sent_from_two` sends
   one bad address from two sessions and asserts two notices, so dropping `session_id` from the key fails.
3. **PO retry.** `test_should_assign_the_user_when_the_po_retries_an_existing_blueprint_pr` covers the other
   Role that may open a Blueprint PR; a Role-keyed guard fails it.
4. **Non-Blueprint retry.**
   `test_should_not_assign_the_user_when_a_plan_pr_already_exists` asserts no assign for a plan retry, so an
   unconditional assign fails it.

**Blind r2.**

1. **Doc contradiction.** The spec's AC 3 note and this report now state one truth: an existing Blueprint PR
   gets the additive assign; every other kind is not re-assigned.
2. **Lone surrogate.** `_notice_key` encodes with `errors="surrogatepass"`, so a `to` that cannot be UTF-8
   encoded still gets a key; `test_should_write_one_notice_when_to_holds_a_lone_surrogate` covers it.
3. **Bool `pr`.** `_pr_number` rejects `bool`, because `True` is an `int` and would print as `#True`;
   `test_should_leave_the_pr_out_when_the_record_holds_a_bool` covers it.

Gates re-run after the fixes:

| Command | Result |
| --- | --- |
| `ruff format --check` | `1182 files already formatted` |
| `ruff check` | `All checks passed!` |
| `pytest` | `7255 passed in 521.86s (0:08:41)` |
| `node --test "installer/**/test_*.mjs"` | `37 pass, 0 fail` |

## Unverified

- Scenario 1-4 of `TC-9.22-01` on `factory-lab` (UAT NOT RUN).
- A live court has not yet sent a `SendMessage` to a 17-hex Claude Code subagent id; unit tests cover the
  rule and the use case.

## Smell check (AGENTS.md 10)

- Long Method: `_ring_sender` is 19 lines; `_pr_at_head` grew by four lines. No.
- Data Clumps: `_report_unnamed` now takes the request, not `sender` plus `to`; fixed by the change.
- Duplicated Code: the socket pid branch lives once, in `message_recipient`; `_session_agent` is deleted.
- Primitive Obsession: `PrProof` replaces `bool | None` for the proof; `pr` stays a plain record field (D2).
- Speculative Generality: no abstraction added beyond the one rule the design names.
- Dead Code: `pid_of_socket` stays because the health reason still uses it.
