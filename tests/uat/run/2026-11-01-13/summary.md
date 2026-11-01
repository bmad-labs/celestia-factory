# UAT run 2026-11-01-13 — Story 2.9 Direct messages recorded

**Cases**: TC-2.9-01 .. TC-2.9-06 (TC-2.9-06 BLOCKED).
**Environment**: a scratch home `/tmp/cfuat-29/home` (removed at teardown), served by the real
`runner_app.py` (`--repo cfuat/uat29`) from a scratch copy of `runtime/` whose `config/` holds a filled
`factory.toml`, the shipped `teyvat` Term Set, the five Profiles and the python preset's `quality.toml`, so the
config loads (the 2.8 run had no config; the DM mapping needs the Term Set). A stand-in
`/tmp/cfuat-29/tools/claude/2.1.308/claude` answers `agents --json` with the registry's sessions, so the tick
keeps them and opens no `claude-agents` problem. Each case registered its shell in `registry/sessions.json` with
`write-session.py`, so the runner binds the hook by its process tree (AD-2): `delivery-manager` for TC-2.9-01,
TC-2.9-03 and the first half of TC-2.9-04, `lab-1-dev` for TC-2.9-02, `po` for TC-2.9-04's refusal.
`$RUN_DIR/seed.py` wrote Lab 1's `lab.created` line and the old `contacts.json`.
**Not used**: GitHub, keychain, product repo, Claude Code turns, the User's own tmux server, any launchd job.

| Case | Verdict | Evidence |
| --- | --- | --- |
| TC-2.9-01 a delivered `SendMessage` is recorded in its sorted `dm-` Channel | PASS | `evidence/tc-2901-input.json`, `evidence/tc-2901-hook.exit`, `evidence/tc-2901-hook.json`, `evidence/tc-2901-dm.jsonl`, `evidence/tc-2901-tail.json` |
| TC-2.9-02 a Lab member's name comes from `labs.jsonl`, its file stays shared | PASS | `evidence/tc-2902-input.json`, `evidence/tc-2902-hook.exit`, `evidence/tc-2902-dm.jsonl`, `evidence/tc-2902-lab-folder.txt` |
| TC-2.9-03 an unknown name writes no record and opens one health problem | PASS | `evidence/tc-2903-before.txt`, `evidence/tc-2903-after.txt`, `evidence/tc-2903-problem.json`, `evidence/tc-2903-status.txt`, `evidence/tc-2903-status.json` |
| TC-2.9-04 `contacts set` replaces the file whole; another Role is `CF201` | PASS | `evidence/tc-2904-set.json`, `evidence/tc-2904-contacts.json`, `evidence/tc-2904-lists.txt`, `evidence/tc-2904-po.json`, `evidence/tc-2904-unchanged.txt`, `evidence/tc-2904-archive.txt` |
| TC-2.9-05 every Role skill gives the rule; the generated block is untouched | PASS | `evidence/tc-2905-skills.txt`, `evidence/tc-2905-render.txt` |
| TC-2.9-06 a real Agent's `SendMessage` reaches the DM file | BLOCKED | no Factory-launched Claude Code session, GitHub App, keychain or product repo; the case names the unit and hook evidence |

## TC-2.9-01 — steps observed

1. The hook exited 0 with no stdout and no stderr. The runner answered `recorded: 1`; the hook prints nothing.
2. `channels/dm-delivery-manager-review-lead.jsonl` held one `channel.message`: `agent` `runner`, `from`
   `delivery-manager`, `to` `["review-lead"]`, `channel` `dm-delivery-manager-review-lead`, `via`
   `send-message`, `status` `open`, `topic` and `text` the report's words, `request_id`
   `runner:dm:5d3c7fc1-…:376ac1ef…` (the DM's session id, then a minted id).
3. `celestia records tail --record channel --channel dm-delivery-manager-review-lead --n 1` answered the same
   line, so a DM Channel is readable with Story 2.3's command.

## TC-2.9-02 — steps observed

1. `Kokomi` mapped to `lab-1-validator` from Lab 1's `lab.created` line, not from the Term Set; the DM file is
   `channels/dm-lab-1-dev-lab-1-validator.jsonl`.
2. `labs/lab-1/channels/` did not exist after the call: a `dm-` name has no `lab-<n>-` prefix, and
   `channel_file` maps it to the shared folder — the same path the reads use.

## TC-2.9-03 — steps observed

1. The hook exited 0 with no output; `channels/` held two files before and after the call.
2. `registry/health.json` gained one problem: key `dm-recipient`, message `delivery-manager messaged
   "Sucrose", but no Agent has that display name; the message is not recorded`.
3. `celestia status` printed `1 health problem`; `celestia status --json` carried the message in
   `health_problems`. Both ran from the User's shell: an Agent's shell is refused `CF201` on `control.*`.

## TC-2.9-04 — steps observed

1. `celestia contacts set` as the Delivery Manager exited 0 and answered `{"path": "contacts.json"}`. The file
   held `updated_by` `delivery-manager`, an `updated_at` in UTC, and the two Lab Agents' lists only: the old
   `po` entry was gone.
2. The old version moved to `archive/contacts/20261101T004805330697Z.json`, so the replace ran through the
   snapshot store's temp file, `fsync` and rename.
3. The PO's call exited 3 with `CF201` (`Your Role cannot use this command`) and the file's SHA-256 did not
   change.

## TC-2.9-05 — steps observed

1. All seven skills report `contacts=1 doorbell=1` for the two sentences, one line after the `SendMessage`
   sentence and outside the generated block.
2. `tools/render_agent_commands.py --check` exited 0 and printed nothing.

## Notes

- The runner was started from `/tmp/cfuat-29/runtime`, a copy of the checkout's `runtime/`. `factory.toml`
  fills every required key, `quality.toml` comes from `installer/presets/python/`, and the Term Set,
  Profiles and schemas are the shipped files.
- The `publishing.loop` timer failed 60 s after start on the missing keychain item
  `celestia.cfuat-uat29.app-key` (see `evidence/runner.log`). Every case finished before it, and it changed no
  record the cases assert.
- The scratch home and the runner are gone. `seed.py`, `write-session.py` and `read-session.py` stay in this
  folder so the run can be repeated.
- `write-session.py` derives each Agent's session id from its fixed id (`uuid5`), so two Agents never share a
  session id in one home; the 2.8 helper numbered them by registry length, which collided.
