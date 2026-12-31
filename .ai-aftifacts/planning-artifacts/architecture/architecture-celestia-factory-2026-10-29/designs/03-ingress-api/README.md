# 03 — Ingress API

What the Factory serves: one runner control socket, no network server, no MCP server (D20). Every call arrives as
one JSON-RPC method, sent by the `celestia` CLI or by a hook script.

| Caller | Methods | Through | Rules | Protocol file |
| --- | --- | --- | --- | --- |
| Agents | `agent.*` (31) | `celestia <command>` in `Bash` | [`agent-commands.md`](agent-commands.md) | [`rpc/openrpc.json`](rpc/openrpc.json) (OpenRPC 1.3) |
| User | `control.*` (6) | the `factory` skill → `celestia` | [`user-control.md`](user-control.md) | same |
| Hook scripts | `hook.*` (6) | `RunnerApi` in the hook app | [`../05-claude-code-integration/hooks.md`](../05-claude-code-integration/hooks.md) | same |

Socket rules for every caller: [`runner-socket.md`](runner-socket.md).

## Identity and response shape

| Item | Rule |
| --- | --- |
| Agent caller | The runner reads the socket peer's pid and walks its parents to the nearest `claude` process in the registry; that session's fixed id and Role are the caller (AD-2). No command takes an identity. Unregistered tree: `CF207` |
| User and hook callers | `control.*` is open only to a caller outside any Factory session (the User's shell or the User's own Claude Code); an Agent gets `CF201`. Hook methods carry `session_id`, checked against the registry and the peer's process tree. The socket file is mode `0600` |
| Scope | Each command lists the Roles that may call it (`Called by`); the runner refuses others with `CF201`. Each Role skill documents only its Role's commands (D19). Record ownership: canon Record catalog |
| Writes | Every write command takes `request_id`. A repeat with the same input returns the first result; with other input it is refused (`CF104`) |
| Success | `status: ok`, `code: CF000`, `message`, `data` |
| Failure | `status` (`invalid`, `refused`, `failed`), `code`, `message`; no `data` ([`../01-project-structure/error-codes.md`](../01-project-structure/error-codes.md)). The CLI prints the same object |
| Shape file | [`_response.schema.json`](_response.schema.json) |

## Index

<!-- index:start -->
### Agent commands (`agent.*`)

| Command | Method | Group | Called by | Use case | Doc |
| --- | --- | --- | --- | --- | --- |
| `celestia diary add` | `agent.diary.add` | memory | every Role | `AddDiaryEntryUseCase` | [doc](rpc/agent.diary.add.md) |
| `celestia memory add` | `agent.memory.add` | memory | every Role | `AddMemoryUseCase` | [doc](rpc/agent.memory.add.md) |
| `celestia memory list` | `agent.memory.list` | memory | every Role | `ListMemoryUseCase` | [doc](rpc/agent.memory.list.md) |
| `celestia memory retire` | `agent.memory.retire` | memory | every Role | `RetireMemoryUseCase` | [doc](rpc/agent.memory.retire.md) |
| `celestia handover write` | `agent.handover.write` | memory | every Role | `WriteHandoverUseCase` | [doc](rpc/agent.handover.write.md) |
| `celestia final-save` | `agent.final-save` | memory | every Role | `ConfirmFinalSaveUseCase` | [doc](rpc/agent.final-save.md) |
| `celestia turn done` | `agent.turn.done` | memory | every Role | `EndTurnUseCase` | [doc](rpc/agent.turn.done.md) |
| `celestia wiki propose` | `agent.wiki.propose` | wiki | every Role | `ProposeWikiChangeUseCase` | [doc](rpc/agent.wiki.propose.md) |
| `celestia wiki write` | `agent.wiki.write` | wiki | `operations-director`, `delivery-manager`, `dev`, `validator` | `WriteWikiPageUseCase` | [doc](rpc/agent.wiki.write.md) |
| `celestia wiki decline` | `agent.wiki.decline` | wiki | `operations-director` | `DeclineWikiProposalUseCase` | [doc](rpc/agent.wiki.decline.md) |
| `celestia channel create` | `agent.channel.create` | talk | every Role | `CreateChannelUseCase` | [doc](rpc/agent.channel.create.md) |
| `celestia channel add-member` | `agent.channel.add-member` | talk | every Role | `AddChannelMemberUseCase` | [doc](rpc/agent.channel.add-member.md) |
| `celestia channel post` | `agent.channel.post` | talk | every Role | `PostToChannelUseCase` | [doc](rpc/agent.channel.post.md) |
| `celestia inbox` | `agent.inbox` | talk | every Role | `ReadInboxUseCase` | [doc](rpc/agent.inbox.md) |
| `celestia contacts set` | `agent.contacts.set` | talk | `delivery-manager` | `SetContactsUseCase` | [doc](rpc/agent.contacts.set.md) |
| `celestia help-request open` | `agent.help-request.open` | help | every Role | `OpenHelpUseCase` | [doc](rpc/agent.help-request.open.md) |
| `celestia help-request reply` | `agent.help-request.reply` | help | every Role | `ReplyHelpUseCase` | [doc](rpc/agent.help-request.reply.md) |
| `celestia help-request move-up` | `agent.help-request.move-up` | help | every Role | `MoveHelpUpUseCase` | [doc](rpc/agent.help-request.move-up.md) |
| `celestia escalation open` | `agent.escalation.open` | help | `delivery-manager`, `review-lead`, `operations-director` | `OpenEscalationUseCase, CloseEscalationUseCase` | [doc](rpc/agent.escalation.open.md) |
| `celestia decision record` | `agent.decision.record` | help | every Role | `RecordDecisionUseCase` | [doc](rpc/agent.decision.record.md) |
| `celestia run set` | `agent.run.set` | story | `delivery-manager`, `dev`, `validator`, `review-lead` | `SetRunStateUseCase` | [doc](rpc/agent.run.set.md) |
| `celestia holdout result` | `agent.holdout.result` | story | `validator` | `RecordHoldoutResultUseCase` | [doc](rpc/agent.holdout.result.md) |
| `celestia review verdict` | `agent.review.verdict` | story | `review-lead` | `SubmitVerdictUseCase` | [doc](rpc/agent.review.verdict.md) |
| `celestia worktree list` | `agent.worktree.list` | story | `po`, `architect`, `delivery-manager`, `review-lead`, `operations-director` | `ListWorktreesUseCase` | [doc](rpc/agent.worktree.list.md) |
| `celestia board status` | `agent.board.status` | story | `delivery-manager` | `ExecuteRequestUseCase` | [doc](rpc/agent.board.status.md) |
| `celestia request` | `agent.request` | runner | `delivery-manager`, `operations-director`, `po` | `ExecuteRequestUseCase` | [doc](rpc/agent.request.md) |
| `celestia blueprint review` | `agent.blueprint.review` | runner | `operations-director` | `ReviewBlueprintUseCase` | [doc](rpc/agent.blueprint.review.md) |
| `celestia push` | `agent.push` | github | every Role | `PushOwnBranchUseCase` | [doc](rpc/agent.push.md) |
| `celestia pr open` | `agent.pr.open` | github | every Role | `OpenPrUseCase` | [doc](rpc/agent.pr.open.md) |
| `celestia pr show` | `agent.pr.show` | github | `delivery-manager`, `review-lead`, `operations-director` | `ShowPrUseCase` | [doc](rpc/agent.pr.show.md) |
| `celestia pr close` | `agent.pr.close` | github | `po`, `architect`, `delivery-manager`, `operations-director` | `ClosePrUseCase` | [doc](rpc/agent.pr.close.md) |
| `celestia comment` | `agent.comment` | github | every Role | `PostCommentUseCase` | [doc](rpc/agent.comment.md) |
| `celestia issue open` | `agent.issue.open` | github | every Role | `OpenIssueUseCase` | [doc](rpc/agent.issue.open.md) |
| `celestia records tail` | `agent.records.tail` | read | every Role | `TailRecordsUseCase` | [doc](rpc/agent.records.tail.md) |
| `celestia records search` | `agent.records.search` | read | every Role | `SearchRecordsUseCase` | [doc](rpc/agent.records.search.md) |
| `celestia records show` | `agent.records.show` | read | every Role | `ShowRecordUseCase` | [doc](rpc/agent.records.show.md) |
| `celestia session-log` | `agent.session-log` | read | `operations-director` | `ReadSessionLogUseCase` | [doc](rpc/agent.session-log.md) |

### User control (`control.*`)

| Method | Called by | Use case | Doc |
| --- | --- | --- | --- |
| `control.start` | user | `StartFactoryUseCase` | [doc](rpc/control.start.md) |
| `control.status` | user | `GetStatusUseCase` | [doc](rpc/control.status.md) |
| `control.pause` | user | `PauseFactoryUseCase` | [doc](rpc/control.pause.md) |
| `control.resume` | user | `ResumeFactoryUseCase` | [doc](rpc/control.resume.md) |
| `control.stop` | user | `StopFactoryUseCase` | [doc](rpc/control.stop.md) |
| `control.hold` | user | `SetHoldUseCase` | [doc](rpc/control.hold.md) |
| `control.auth` | user | `LoginCoordinator` | [doc](rpc/control.auth.md) |
| `control.login` | user | `LoginCoordinator` | [doc](rpc/control.login.md) |

### Hook reports (`hook.*`)

| Method | Called by | Use case | Doc |
| --- | --- | --- | --- |
| `hook.session-start` | hook | `RegisterSessionStartUseCase` | [doc](rpc/hook.session-start.md) |
| `hook.message-sent` | hook | `RecordSentMessageUseCase` | [doc](rpc/hook.message-sent.md) |
| `hook.alert` | hook | `RecordAlertUseCase` | [doc](rpc/hook.alert.md) |
| `hook.stop` | hook | `ReadBuildResultUseCase` | [doc](rpc/hook.stop.md) |
| `hook.turn-check` | hook | `CheckTurnOutcomeUseCase` | [doc](rpc/hook.turn-check.md) |
| `hook.pre-compact` | hook | `RecordCompactionUseCase` | [doc](rpc/hook.pre-compact.md) |
| `hook.stop-failure` | hook | `HandleRateLimitUseCase` | [doc](rpc/hook.stop-failure.md) |
<!-- index:end -->

## Files and how to change them

| File | Role |
| --- | --- |
| `_api.json` | **Source**: every method — command, callers, handler, input, output, errors in check order, examples |
| `_response.schema.json` | **Source**: success and failure shape |
| `agent-commands.md` (top part), `runner-socket.md`, `user-control.md` | **Source**: transport rules, written by hand |
| `rpc/openrpc.json`, `rpc/*.{md,schema.json,examples.json}`, the Index above, the Role table in `agent-commands.md` | **Generated**: `python3 tools/render_api.py` |

In `_api.json`, `{"$ref": "common:<name>"}` names a definition of
[`../06-data-modeling/_common.schema.json`](../06-data-modeling/_common.schema.json). The generator turns it into a
file reference in the exchange schemas and a `#/components/schemas/<name>` reference in `openrpc.json`.

## Checks

```sh
python3 tools/render_api.py
V <skill>/scripts/validate_json.py 03-ingress-api .
V tools/check_api.py
```

`check_api.py` validates `openrpc.json` against the OpenRPC meta-schema (copy in [`../tools/vendor/`](../tools/vendor/))
and runs the negative tests.
