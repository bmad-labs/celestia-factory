# UAT run 2026-11-01-12 — Story 2.8 Channels

**Cases**: TC-2.8-01 .. TC-2.8-05 (TC-2.8-04 and TC-2.8-05 BLOCKED); TC-1.12-05/06 re-checked and still
BLOCKED.
**Environment**: a scratch home `/tmp/cfuat-28/home` (symlinked as `home/`), served by the real
`runner_app.py` (`--repo cfuat/uat28`) and the real `celestia` CLI shim at `$FACTORY_HOME/bin/celestia`. Each
case registered its shell in `registry/sessions.json` with `write-session.py`, so the CLI's process tree binds
to that session: `po` for TC-2.8-01, `lab-1-dev`/`architect` for TC-2.8-02, `lab-1-dev`/`lab-1-validator`/
`architect` for TC-2.8-03. The config is deliberately missing, so the runner serves the socket with health
problem `config` and publishes nothing; the wake therefore stops at its pin gate, and the log names that.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.8-01 create writes the header in the right folder, three refusals | PASS | `evidence/tc-2801-create-shared.json`, `evidence/tc-2801-create-lab.json`, `evidence/tc-2801-taken.json`, `evidence/tc-2801-no-prefix.json`, `evidence/tc-2801-mixed.json`, `evidence/runner.log` |
| TC-2.8-02 add-member follows owner and public rules | PASS | `evidence/tc-2802-owner-add.json`, `evidence/tc-2802-self-join.json`, `evidence/tc-2802-private.json`, `evidence/tc-2802-other.json`, `evidence/tc-2802-unknown.json` |
| TC-2.8-03 post writes the message and items, then rings; four refusals | PASS | `evidence/tc-2803-post.json`, `evidence/tc-2803-wake-attempt.log`, `evidence/tc-2803-inbox-read.json`, `evidence/tc-2803-tail.json`, `evidence/tc-2803-non-member.json`, `evidence/tc-2803-ref-newline.json`, `evidence/tc-2803-ref-long.json`, `evidence/tc-2803-ref-holdout.json` |
| TC-2.8-04 `general` on the first start | BLOCKED | no GitHub App, keychain or product repo for `control.start`; unit evidence named in the case |
| TC-2.8-05 a Channel post wakes a real Agent | BLOCKED | no Factory-launched Claude Code session; stand-in wake in `evidence/wake-standin.py`, `evidence/tc-2803-wake-rung.txt`, `evidence/tc-2803-bell.txt` |
| TC-1.12-05 live wake | BLOCKED | same missing live session; the item writer now exists (Story 2.8) |
| TC-1.12-06 paused Factory wakes only for a notice | BLOCKED | same missing live session |

## TC-2.8-01 — steps observed

1. The shared create answered `record_id` `01a19476-42bc-7314-9416-a9aec1a63090`, exit 0.
   `gate/state/.factory/channels/team-room.jsonl` opened with `channel.created`, `agent` `po`, `owner` `po`,
   `visibility` `public`, `members` `["po","architect"]`.
2. The Lab create answered `record_id` `01a19476-5590-74d8-939d-f3793c8b7669`, exit 0. The header is in
   `gate/state/.factory/labs/lab-1/channels/general.jsonl` — the `lab-1-` prefix is dropped — with `agent`
   `lab-1-dev`, `visibility` `private`, `members` `["lab-1-dev","lab-1-validator"]`; no
   `channels/lab-1-general.jsonl` exists.
3. A second `team-room` create with another request id answered `CF302` "A Channel named team-room exists;
   join it or choose another name", exit 3, and the file kept one line.
4. `standup` with Lab members answered `CF101` "channel: every member is in lab-1; name the Channel
   lab-1-<name> so its file stays in that Lab's folder", exit 2. `lab-1-mixed` with `po` answered `CF101`
   "channel: the name puts the file in lab-1, but not every member is in lab-1; drop the prefix", exit 2.
   Neither wrote a file.

## TC-2.8-02 — steps observed

1. `lab-1-dev` added `architect` to `lab-1-tc2802`: `record_id` `01a19478-a505-76bb-a0c8-91e604a8e01e`, exit
   0; the Lab file gained `channel.member-added` with `agent` `lab-1-dev`, `member` `architect`.
2. `architect` added itself to the public `tc-2802-public`: `record_id`
   `01a19478-a581-7460-879a-7deed3e127d0`, exit 0; the public file gained the same kind with `agent`
   `architect`.
3. `architect` joining the private Lab Channel answered `CF201`, exit 3, and wrote nothing. `architect`
   adding `review-lead` to the public Channel answered `CF201`, exit 3. `nope` answered `CF102`, exit 2.

## TC-2.8-03 — steps observed

1. The post answered `record_id` `01a19479-d4ec-703a-9e1a-aaf07f25569c` and `delivered_to`
   `["lab-1-validator"]`, exit 0. The Lab Channel held the header and one `channel.message` with `from`
   `lab-1-dev`, `to` `["lab-1-validator"]`, `topic` `test data`, `status` `open`, `via` `channel-post`,
   `refs` `["docs/spec.md"]`.
2. The item is in `labs/lab-1/agents/lab-1-validator/inbox.jsonl`: `item` `message`, `ref` the message id,
   `summary` `New message in lab-1-tc2803 from lab-1-dev: test data`, and no `text` field.
3. The runner log holds `lab-1-validator: no session to wake` at 07:19:34,767, 2 ms after the item at
   07:19:34,765: the wake ran after the commit through the real `WakeAgentCommand`.
4. `celestia inbox` as `lab-1-validator` answered the item and wrote one `inbox.acked`.
   `records tail --record channel --channel lab-1-tc2803 --n 1` answered the message whole, so Story 2.3's
   read works on a Lab Channel.
5. `CF205` for the non-member, exit 3; `CF101` for the newline ref ("refs: a ref holds a line break; give the
   path or the link, never the file body") and for the 2049-character ref ("refs: a ref is 2049 characters;
   the limit is 2048"), exit 2; `CF103` for the holdout ref, exit 3. The Channel stayed at two lines.

## Wake path — what was and was not observed

Observed, through the real runner: a Channel post wrote its item, then sent `WakeAgentCommand` for the
receiver; the handler stopped because no session named `lab-1-validator` was registered (log line above). With
a stand-in session registered, the next post reached the handler's pin gate and logged `no wake without the
Claude Code pin`, still without a rung because this home has no valid config.

Observed, with the product's real `WakeAgentHandler` and a stand-in whose `claude agents --json` answer was
faked (`evidence/wake-standin.py`): the handler sent rung 2 and wrote
`registry/doorbell/lab-1-validator.bell` with
`[factory-wake id=w-1] New work is waiting. Run \`celestia inbox\`. Do not reply to this message.`

Not observed: a real Claude Code session going `busy` after the doorbell, or a real Agent running
`celestia inbox` and acking. Both need a Factory-launched session and its tokens, so TC-2.8-05, TC-1.12-05 and
TC-1.12-06 stay BLOCKED for the User.

## Teardown

The runner was stopped with `SIGTERM` and the scratch home `/tmp/cfuat-28` was removed. No tmux server, no
launchd job and no file of the User's repo was touched.
