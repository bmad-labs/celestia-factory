# AI Makes Us WAY Faster but Fries Our Focus (Here's What I Do About It)

- **Channel:** Cole Medin
- **URL:** https://www.youtube.com/watch?v=zj1TJlP7c9Y
- **Duration:** 16:21
- **Evidence:** YouTube automatic English captions (`en-orig`) + 49 frames sampled across the full video
- **Full transcript:** [transcript.md](transcript.md)

## Thesis

AI coding agents raise output, but running many agent sessions in parallel forces constant context switching, which destroys focus and leaves people exhausted. This is a transitional state ("the in-between"): agents are capable enough to run in parallel but not reliable enough to run unsupervised. The way out is to invest in agent autonomy (harness engineering, a "software factory") instead of opening more parallel sessions.

## Structure

| Time | Section | On screen |
|---|---|---|
| 00:00 | The problem: "fried brain effect" | Tweet by Tibo (@tibo_maker, Oct 14 2026, ~691K views): "AI was supposed to make us work less. I've never been this tired in my life." Up to 10 agents at once, context switching "100x more" than 5 years ago, "we got superpowers, and somehow the pressure only went up." |
| 01:08 | Why: attention does not parallelize | Kyle Cook (Web Dev Simplified) video quoting Cal Newport: "The ability to focus is becoming the scarcest commodity of the 21st century." Article: "Your cognitive bandwidth doesn't parallelize" (Addy Osmani) |
| 01:48 | Personal before/after | Diagram "We're Losing Focus": 2 years ago = one problem, four hours straight, music on. Now = many short colored blocks (second brain, YouTube content, YouTube recording, course planning, Archon work) |
| 02:45 | Guilt of waiting | If you can ship 10x, you feel you must ship 10x every day; idle waiting on an agent feels wasteful |
| 02:57–04:54 | Sponsor: Revolut Business | Agent creates its own virtual card via API: $50/week limit, software category only, US only, expires end of month. Limits enforced on the card, not in prompts. Webhook receiver logs each charge to a daily note |
| 04:54 | "Stuck in the in-between" | Timeline: Before AI (focused on one thing) → Now (split across everything, "We are here") → Next (one thing in front, the big work behind) |
| 06:13 | "The ratchet" | Loop: I improve my system → agents do more alone → I add one more session → more switching. Bar chart of sessions at once rising 2 → 3 → 4 → 5 over time |
| 06:32 | "Why it's draining" | Focus-over-day chart, 6 AM to 4 PM. Blue line (one problem) stays high; red line (four sessions) is a sawtooth that decays. Three causes: **Switching** (the goal I left fades the moment I jump), **Waiting** (agents take minutes, attention drifts after ~10 s), **Watching** (supervising feels passive but drains all day) |
| 07:23 | Not going back | Productivity gain is worth it, but focus loss is real. Plays chess on lichess.org as a deliberate "focus craving" outlet, compared to going to the gym after sitting all day |
| 08:25 | "Where do you invest your time?" | Fork: **More in parallel** (start another session, then another; every session needs me all day → more switching) vs **More autonomy** (intent up front: grilling and a plan I check; harness engineering: rules, workflows, checks it must pass; decisions come to me batched, I check when I choose → fewer switches, more done). "That's why I'm building my software factory." |
| 10:48 | Why `/goal` is not enough | Built-in goal modes (e.g. Codex `/goal`) lack your custom validation, so you still babysit at the end |
| 11:27 | Software factory | Diagram "How My AI Software Factory Runs": Plan the release (me + an agent) → Split into issues → The loop (Pick → Ship → App validation → Code review → Merge; manager agent checks every few hours) → Staging (I test the whole release) → Production. Problems found become new issues |
| 12:26 | What ends the in-between | Two drivers: **Agents that run for days** ("like a trained employee: harness engineering is the training", marked "most likely") and **Near-instant responses** (hundreds of tokens/s, no reason to start another session while waiting, marked "my guess"). End state: one primary session for planning and testing, big work running behind |
| 14:53 | Counterpoint from community | Dynamis members: "What if we just context switch between factories?" He concedes it may happen; his goal is delegating everything through one primary session |
| 16:04 | Outro | Building the software factory in public |

## Key takeaways

1. **Root cause is supervision, not volume.** Agents are not yet reliable enough to run unattended, so each session demands periodic human input. More sessions = more interrupts.
2. **The ratchet.** Every system improvement tempts you to add a session rather than reduce supervision, so switching load keeps rising.
3. **Three drains:** switching (lost goal context), waiting (attention drift in seconds), watching (passive supervision is still tiring).
4. **Recommended investment:** spend short-term productivity on autonomy instead of parallelism:
   - Define intent up front; let the agent question you until the plan is agreed.
   - Encode how you work and validate: rules, skills, workflows, checks the agent must pass (plan → implement → validate loop).
   - Batch decisions: agent escalates to you; you review on your schedule.
   - Review output in batch in a staging environment.
5. **Generic goal modes are insufficient** because validation is specific to each person's work.
6. **Expected end state:** one primary conversation for high-leverage planning and validation, with long-running background workflows checked about once a day, helped by faster models.
7. **Sponsor segment idea worth noting independent of the sponsor:** put agent spending guardrails in the payment instrument itself (per-card limits, merchant category, country, expiry) instead of in prompts, and log every charge via webhook.

## People and sources cited

- Tibo (@tibo_maker) — tweet on the "fried brain effect"
- Kyle Cook (Web Dev Simplified) — video "AI Is Rotting Your Brain"
- Cal Newport — quote on focus as a scarce commodity
- Addy Osmani — "Your cognitive bandwidth doesn't parallelize"
- Tools named: Codex `/goal`, Archon, "Muse", "Grokbot" (names from automatic captions; spelling unverified)
