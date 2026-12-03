---
name: product-demo
description: Use when the user asks to demo, show, walk through, or present a product, feature, CLI, or a live run on screen, especially when one step takes minutes and the user watches while it runs.
---

# Product demo with a presenter

Core principle: the user watches a product, not your tool calls. Run the job in the
background, narrate from verified facts, and fill the wait with something worth reading.

## Two roles

| Role | Who | Owns | Never does |
| --- | --- | --- | --- |
| **Presenter** | the main thread | the chat, the screen, the user's attention | block on the job |
| **Runner** | one background subagent per job | execution, evidence, timings | write prose for the user |

A single thread that runs the job cannot talk while it is blocked. That silence is what the
user complains about. Split the two, and the chat stays alive.

## Preflight, before the first beat

Answer these five, out loud if the answer changes the plan:

1. **Who sees the screen?** A headless VM has a virtual display that only your capture tool
   sees. The user sees nothing. If they asked to watch, the surface must be a real window on
   their machine, or the first message says so.
2. **Can you capture it?** One capture, before any claim. If the capture is wallpaper only,
   the window exists but is not drawn; front it and capture again.
3. **Is something already running?** Check for a job, a subagent, a build. Never start a step
   that stops the machine or the service while another job still writes to it.
4. **What will you restore?** Resolution, prefs, budget caps, processes started for the demo.
5. **Where does the evidence go?** One folder; one file per fact.

## One beat

1. **Announce before any tool call.** One banner sentence naming what the user will see, and
   one sentence on why it matters. Never open with silence.
2. **Dispatch the Runner** in the background. Give it: the exact command, the evidence to
   capture, the definition of done, and a request for measured timings and surprises.
3. **Present while it runs.** One idea per message, marked fact or prediction.
4. **On the Runner's result, verify the artifact yourself** — open the capture, read the
   record, run the check. Then one sentence on what happened, the artifact itself, and the
   surprise if there is one.
5. **Next beat.** Keep the beat order; do not reorder for convenience.

## Runner dispatch (copy this shape)

```text
Job: <exact command, working directory>
Capture to <evidence path>: stdout + stderr, EXIT=<code>, WALL=<measured seconds>
Definition of done: <the file or record that proves the step>
Report back: exact output, exit code, wall seconds, first surprise. No prose.
Also measure: the step without your own harness delay, so the product and the
harness are separated.
```

The Runner returns facts and paths. The Presenter writes every user-facing sentence, after
opening the artifact itself.

## When there is no background subagent

The two roles collapse into one thread; the silent-block risk returns. Then:

- Never run the slow step as a foreground call that blocks the chat.
- Start it detached, writing an artifact that marks the end, then wait in **short** bounded
  rounds and send one beat between them:

  ```sh
  nohup sh -c 'S=$(date +%s); <slow step> >"$EV/out" 2>&1; echo EXIT=$? >"$EV/EXIT"; \
    echo WALL=$(( $(date +%s) - S ))s >"$EV/WALL"' >"$EV/job.log" 2>&1 &
  tests/uat/harness/wait_until.sh 25 5 -- test -f "$EV/EXIT"
  ```

- Wait for the **artifact**, never for a duration. `test -f "$EV/EXIT"` is the readiness check.
- Keep the round short (25 s), not "180 s to be safe": a long round is the silence you are
  trying to remove.
- Prefer several short steps over one long step: more beats, less silence.

## Screen truth

The screen lies in four ways. Check for each one.

| Symptom | What it means | What to do |
| --- | --- | --- |
| Capture is wallpaper only | window exists but is not drawn | front the app, capture again |
| Window is a fraction of the display | it was never framed | set the frame to the screen, or zoom the window |
| A dialog covers the product | an update notice or a modal | dismiss it, then capture |
| A pane says "working" but nothing changes | prose is not state | settle it with a record, a timestamp or an exit code |

Rules:

- Capture before every sentence that describes the screen. No capture, no claim.
- Frame to the full display once, at the start, and check the bounds you actually got.
- Keep the user's view identical to yours: same window, same tab, same size.

## Typing into a surface

`type_text` can deliver a prefix and throw, and in a terminal UI it can deliver nothing. Treat
every call as unverified until the surface echoes it.

1. **Prefer the surface's own input channel** for a terminal pane: `tmux send-keys -l '<text>'`,
   then a separate Enter. The TUI owns the text; synthetic keystrokes often do not reach it.
2. **For a GUI field**, click it first (foreground if the app is not front), then type one chunk
   of at most 20 characters per call.
3. **Never press Enter when the result says `delivered N of M` with N < M.** Clear the partial
   line, then retry in smaller chunks. A partial line plus Enter sends a broken instruction.
4. **Read the input line before typing.** A ghost suggestion may already hold the answer; Enter
   submits it, and typing over it duplicates the instruction.
5. **After Enter, verify a new turn started**: a spinner, a new message, or a record. No echo,
   no Enter.
6. **If typing fails twice, switch channels** instead of repeating the call. Say which channel
   and why.

Measured on iTerm2 + Claude Code TUI (2026-12-03), same call, four tries: `80/243`, `27/63`,
`0/34` background, `0/40` foreground. Four failures, four Enters that could have sent half a
sentence.

## On-screen annotation

When the user watches a desktop or VM screen, put the beat on that screen: a banner, labels with
leader lines, and a status line. Do not rely on chat alone.

The tool is `scripts/overlay.swift`. One window per label, so the user can drag any box; leaders
follow, and the banner stays where it was placed.

```sh
swiftc -O scripts/overlay.swift -o /tmp/cua_overlay
/tmp/cua_overlay &                      # GUI session, not over SSH
```

It re-reads `/tmp/cua-callouts.json` every 0.4 s:

```json
{
  "banner": "BEAT 6 - what the user is looking at, one line",
  "points": [
    { "fx": 0.52, "fy": 0.62, "text": "Domain Keeper: PR parked", "dir": "left" },
    { "fx": 0.02, "fy": 0.90, "text": "STATUS  Running | budget 13%", "dir": "right" }
  ]
}
```

- `fx`/`fy` are fractions of the screen; `dir` is the preferred side.
- Layout avoids collisions; leaders attach to the **closest point on the box edge**, corners
  included, and the line layer redraws on move plus a 33 ms tick.
- Labels are draggable. Do not re-place a box the user moved; change its text or target only
  when the beat changes.
- Three to five boxes. One idea per box, about 90 characters at most.
- Never restart the overlay to change text: restarting throws away the user's drags.
- Re-verify with a capture after every JSON change.

## Concurrency and sequencing

- **One writer per surface.** Two jobs that touch the same machine must be sequenced, not
  raced. A runner that answers an escalation and a runner that stops the VM will lose work.
- **Before a destructive step** (stop, kill, reset), list what is running and name what it
  costs. "The answer being sent now will be lost" is a sentence worth saying before, not after.
- **Check before assuming a job finished.** A subagent's silence is not success; ask for its
  artifact.

## Cadence

- First message before the first tool call.
- At most 60 seconds between messages. At most 30 seconds when the user is watching a surface
  change on screen.
- Every message carries exactly one verified fact, or one clearly labelled prediction.
- When nothing changed, say that. "No change; this step prints only at the end" is honest and
  still useful.

## Fillers that earn their place

- **Mechanism** — which function, guard or record decides the outcome.
- **Contrast** — what would happen on the failing path, and how the user would see it differ.
- **Pre-answer** — the question the user will ask next, answered before they type it.
- **Anchor** — point at the pane, row or tab to look at, by name.

Banned fillers: a progress percentage you do not have, "almost there", restating what is
already visible on screen, apologies longer than one sentence.

## Honesty rules

- Never describe a screen you have not captured.
- Never present a prediction as a result. If the run falsifies it, say "that was wrong, here is
  why" in one sentence, then continue.
- If the slow step belongs to your own harness (a sleep, a build, an install) and not to the
  product, say so before the user credits the product for it.
- When the surface cannot be seen (headless VM, no capture tool), say that once, and settle the
  fact with a record instead of guessing.
- Name the stage: a setup Story writing a README is not the product's feature working. Say which
  one the user is watching.
- Own a repeated mistake in one line, then change the method. Repeating a failing call is not a
  retry; it is the same mistake with a timestamp.

## Handoff contract with the Runner

The Runner returns: measured duration, exact output, artifact paths, the first surprise, and
anything that contradicts the announced expectation. Nothing else. It does not write the
user-facing prose; the Presenter does, after verifying.

## After the demo

- Restore what you changed: resolution, prefs, budget caps, settings.
- Close the helper windows and stop the helper processes you started.
- Leave the machine in the state the user expects, and say which state that is.
- Point at the evidence folder, and at any item the demo exposed as a defect.

## Anti-patterns

| Anti-pattern | What the user experiences | Instead |
| --- | --- | --- |
| Presenter runs the job inline | silence, then one long report | dispatch the Runner, talk while it works |
| One report at the end | nothing to watch | beats, one message per step |
| Prediction stated as fact | a corrected story later | label it, then confirm or correct |
| Fake progress | distrust when the numbers do not move | say "no change" |
| Narrating every tool call | noise | one beat, one idea |
| A long bounded wait "to be safe" | the silence returns | short waits, a beat between them |
| Waiting for a duration | guesses what "done" means | wait for the artifact that marks the end |
| Enter after `delivered N of M` | half an instruction is submitted | clear, chunk, verify the echo |
| Retrying a failed `type_text` | three identical failures and no input | switch to the surface's own channel |
| Claiming a screen from memory | the user sees a different screen | capture, then describe |
| A small window on a big desktop | "you call this a presentation?" | frame to the display and verify bounds |
| Two runners on one machine | one job destroys the other's work | sequence them, and say what a stop costs |

## Before each message

Ask three questions; send only when the first two are yes:

1. **Verified?** Does this rest on an artifact, a record or a capture?
2. **One idea?** Is this a beat, not a log?
3. **Next?** Does it say what follows, or what to look at now?
