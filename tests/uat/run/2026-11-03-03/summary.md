# UAT run 2026-11-03-03 — TC-2.5-10 with the compact-submit fixes

**Case**: TC-2.5-10, a real Claude Code session compacts and restores. Two runs: one on `d954425` (the
Enter retry) and one on `b1eb0d9` (the `/compact` → Tab → note → Enter sequence).

**Where**: the Tart VM `factory-lab` (macOS 15.7.7), `admin@192.168.64.50`. Product repo
`/Users/admin/uat/celestia-factory-test`, Factory home `~/.celestia/bmad-labs-celestia-factory-test`,
Claude Code 2.1.308 through the host's LiteLLM proxy.

## 1. Source sync and suite

`rsync -a --delete` from the host checkout to `admin@192.168.64.50:/Users/admin/celestia-factory/`,
excluding `.git _input __pycache__ .pytest_cache .ruff_cache .factory-runtime`. The guest suite ran once in
`~/celestia-factory`:

```
$ uv run --no-project --with pytest==9.2.0 --with jsonschema==4.26.0 pytest -q
2464 passed in 29.26s
```

## 2. Runtime install and deploy

| Step | Value |
| --- | --- |
| Installer | `node ~/celestia-factory/installer/cli.mjs install --stack python`; all 5 tools pass; 10 config files kept |
| d954425 runtime commit | `30cd015`, deployed tree `194b0ec` |
| Profile commit (0.02) | `0aef329`, deployed tree `438ffc5` — the tree run A used |
| b1eb0d9 runtime commit | `5e9db17`, deployed tree `639e41a` — the tree run B used |
| Profile restore commit | `85916bc` |

The runner after the b1eb0d9 restart, from `ps`:

```
/Users/admin/.celestia/.../runtime/639e41ae2cabff19f4a1bbee0fb5a34fb82964cb/celestia/apps/runner_app.py
```

Its launchd plist names the same path (`evidence/plist-program.txt`). The smoke test did not re-run: the
pin's passing record from 10:53 today was reused — `passed: true`, all eight checks true
(`settings-hooks`, `pre-tool-use-deny`, `pre-trust`, `messaging-socket`, `status-line-cost`,
`file-changed-wake`, `stop-failure-input`, `agent-statuses`).

## 3. Trigger

`profiles/po.toml active_compact_at` was set to `0.02` (original saved as
`evidence/po-profile-original.toml`) and the Factory restarted, so the launch Profile read `0.02`. The PO's
context sat at 3.8–4.2 % of the 1,000,000-token window, so the context trigger fired on every idle tick.

## 4. Run A — `d954425`, Enter retry

The compaction **did start, but only through the safety net**: every round logged two retries before the
`/compact` line submitted.

```
$ grep -c "Enter sent again" evidence/tc-2510-enter-runner-log.txt
20
2026-11-01 13:49:54,479 po: the typed focus note was still a draft; Enter sent again
2026-11-01 13:49:59,595 po: the typed focus note was still a draft; Enter sent again
```

What the run observed, from the records:

- Checkpoint before each compaction: `01a19758-…`, `01a1975a-…`, `01a1975b-…`.
- `registry/sessions.json` for the PO: `compactions 3, compactions_unplanned 0` — every one counted as
  planned (`trigger: manual`), never as an auto compaction (`evidence/tc-2510-enter-po-registry.json`).
- Restore messages in the pane, all through the wake path:
  `[factory-wake id=w-22] This session was just compacted. Restore your state:` … and `w-24`
  (`evidence/tc-2510-enter-wake-lines.txt`).
- The Agent wrote what it restored from, naming the wake id:
  `"## State\nRestored after compaction (wake w-24) from checkpoint 01a1975f-1b17-…"`
  (`evidence/tc-2510-enter-handover.jsonl`).
- Meter: `phase restore-sent`, `quiet_baseline_cost_usd 0.4286638`.

## 5. Run B — `b1eb0d9`, `/compact` then Tab

`ps` confirms the runner on `runtime/639e41a`. The typed path now issues `/compact`, Tab, the note, Enter,
with the Enter retry left as a safety net.

**Did Tab land?** The mechanism is right, and it works from a clean prompt. A manual probe in the live
Architect tab, captured frame by frame:

```
after typing /compact:   ❯ /compact
                         /compact   Free up context by summarizing the conversation so far
                         /autocompact  Set how full the context gets before auto-summarizing
after Tab:               ❯ /compact  <optional custom summarization instructions>
after typing the note:   ❯ /compact note
```

(`evidence/tab-probe-clean-1-menu.txt` … `tab-probe-clean-3-note.txt`.) Tab closes the menu and hands the
command its custom-instruction argument, so the sequence is the one Claude Code accepts.

**But the runner's own attempt still needed the retry**, because its prompt was not empty when it typed:
the same probe on a prompt that already held a draft shows Tab doing nothing and the text appending to the
draft (`❯ /compact Keep the current task… /compactprobe note`, `evidence/tab-probe-1-typed.txt` …
`tab-probe-3-note.txt`). With a draft in the box the slash menu never opens.

The transcript pins the submit to the retry, not to the sequence's own Enter:

```
2026-11-01T14:04:23.736  log: the typed focus note was still a draft; Enter sent again   (retry 1)
2026-11-01T14:04:28.870  log: the typed focus note was still a draft; Enter sent again   (retry 2)
2026-11-01T14:04:28.874  transcript: user  "/compact Keep the current task, open threads…"
2026-11-01T14:04:28.876  transcript: user  "<command-name>/compact</command-name>…"
2026-11-01T14:04:56.292  transcript: "This session is being continued from a previous conversation…"
```

So the command submitted at the second retry Enter, and the compaction then ran to completion.

What run B observed after that compaction:

- The next checkpoint `01a1976e-291e-73eb-ba11-2f4019bae151` says
  `"## State\nRestored after compaction (wake w-2) from checkpoint 01a19769-3b61…"`
  (`evidence/tab-handover.txt`) — the restore message arrived and the Agent read the checkpoint.
- Meter went `compact-sent` → `restore-sent` (14:05:02) → `normal` (14:05:13)
  (`evidence/tab-timeline.txt`).
- `registry/sessions.json` for the PO: `compactions 2, compactions_unplanned 0`
  (`evidence/tab-po-registry.json`).
- No `compaction:*` problem during the completed round. The second round stalled for a different reason,
  below.

**Why the second round stalled — the provider key, not the submit.** The guest's LiteLLM key reached its
$20 cap (`meter/*.json` summed `$23.49`). From then on every model call answered
`429 Budget has been exceeded! Key=factory-…`, so Claude Code queued the input instead of running it
(`❯ Press up to edit queued messages`, `evidence/tab-probe-4-after-enter.txt`) and the runner opened
`compaction:po — po started no compaction within 30 s of the typed focus note` at 14:06:52. That is a
budget wall, not a submit failure: the typed line at 14:06:21 is in the transcript as a real user message.

## 6. Verdict

TC-2.5-10 **PASS**, with one finding for the fix.

- The step runs end to end on a live session: context trigger, checkpoint, manual `PreCompact` counted as
  planned, a real compaction, the `SessionStart` restore message, the Agent reading its checkpoint, the
  quiet baseline, and no `compaction:*` problem in the round that completed.
- Both fixes make it work only through the Enter retry. `d954425` needs two retries on every round.
  `b1eb0d9`'s Tab sequence only works from an empty prompt; the runner types into whatever the pane holds,
  and after the first round that is the previous `/compact` line, so the menu never opens and the retry
  still submits.
- Two secondary checks would close the gap: clear the prompt (or refuse to type into a non-empty one)
  before the Tab sequence, and read the draft from the input line only. The current 2-second check reads
  the pane transcript, which keeps the `/compact` line visible after a compaction, so it reports "still a
  draft" even when the prompt is empty.

## 7. Evidence

`evidence/` holds: the suite output is quoted above; `deployed-sha.txt`, `runner-ps.txt`,
`runner-ps2.txt`, `tab-runner-ps.txt`, `plist-program.txt`; `tc-2510-enter-*` for run A;
`tab-*` for run B, including `tab-timeline.txt`, `tab-runner-log.txt`, `tab-handover.txt`,
`tab-wake-lines` (`p2-wake-lines.txt`), `tab-health.json`, `tab-panel` captures and the two probes.

## 8. Spend and final state

Meter total `$23.49`; `celestia status` read `Budget used today: 94 %` at the stop, and the guest key is
past its `$20` cap. That cap is what ended run B, not the product.

The Profile is back to `active_compact_at = 0.70` (`85916bc`). `celestia stop` answered
`Stopped. No Agent runs.`; `launchctl list` has no
`dev.celestia.bmad-labs-celestia-factory-test.runner`; `tmux -L celestia` has no server. The VM is left
running.
