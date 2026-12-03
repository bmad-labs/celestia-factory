# Finding map

Each finding from `demo-issues-2026-12-03.md` names the capability that closes it. Severity and
evidence stay in that document; this table only routes work.

| Finding | Severity | Capability | What closes it |
| --- | --- | --- | --- |
| D1 stop notice survives a restart | Blocker | CAP-1 | A started court delivers no stop notice from an earlier run |
| D2 hung shell pins an Agent turn | Blocker | CAP-2 | A step timeout that kills the process group and reports it |
| D3 no preflight for named skills | Blocker | CAP-6 | `install-check` and `start` refuse, naming the skill and path |
| D4 `in-review` with no PR | High | CAP-3 | Push and PR must precede the build-result (`01-claim-and-build.puml:92-104`) |
| D5 `in-review` vs `validating` | High | CAP-3, CAP-4 | The runner wakes the Validator (`01:108`); review refuses `CF304` until validation (`02:62-71`); one state order in the guard test |
| D6 wait with no request | High | CAP-5 | A wait names a request id, or becomes a health problem |
| D7 Labs pane never updates | High | CAP-7 | The first Lab Agent kills the placeholder pane (`04-egress-api/tmux.md:9`) |
| D8 Lab panes vanish | High | CAP-7 | An ended session keeps a readable pane; `start` reopens Labs (new rule, open question) |
| D9 budget double count | High | CAP-7 | Readings deduped before the sum |
| D10 `stop` and `status` answers | Medium | CAP-8 | Terminal sentence; `stopped` is a state |
| D11 `open` fails off-GUI, `(-2740)` leak | Medium | CAP-8 | Script from a file; failures carry a `CF` code |
| D12 stale "already open" | Medium | CAP-8 | Check the iTerm2 window, not the tmux client |
| D13 noisy health rows | Medium | CAP-9 | Diff against the previous plan revision |
| D14 unclearable queued input | Medium | CAP-9 | A command cancels queued input |
| D15 `stop` kills mid-step silently | Medium | CAP-9 | `stop` names each terminated Agent |
| D16 `start` needs a positional path | Low | — | Dropped: the positional path is the intended interface (`intent.md`, C5) |

## Evidence anchors

Paths are in `$FACTORY_HOME` on `factory-lab` unless stated.

- D1: `gate/state/.factory/agents/*/inbox.jsonl`, `request_id: runner:notice:stop:<session-id>`,
  written 2026-12-03T08:01:27.637Z and 08:19:56.408Z.
- D2: child of the Delivery Manager session, PID 44186, `celestia request … ; sleep 3; celestia inbox`,
  alive 14 minutes 46 seconds at 08:51.
- D3: product `.claude/skills` held 0 `bmad-*`; `_bmad/` held `custom` only; Dev said
  `Unknown skill: bmad-build-auto`.
- D4: `session.ended` for `lab-1-dev` 08:47:08; PR #28 opened 08:55:10.
- D5: Review Lead pane 08:59, refusal quoted in the findings document.
- D6: Keqing inbox silent 08:40:36 to 09:00:34.
- D7: Labs pane 0 text at 08:41 through 09:00 while `lab.created` was 08:37:47.
- D8: `tmux list-panes -t factory:Labs` went from three panes to one at 08:41 and 09:01.
- D9: `status --json` `budget_used: 1.0891`; Asmoday 08:05 quote; cap raised 100 → 800 with no change.
- D11: `start` output `(29:42: syntax error: A class name can't go after this identifier. (-2740))`.
- D14: Nahida input `delete the old plan branches`, survived `C-u` and `Escape`.
