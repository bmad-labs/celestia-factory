# Digest — D3 empirical failure evidence, round 1, assistant 1

Accessed 2026-12-06.

## Findings

### MAST and follow-ups
- MAST: 14 modes in 3 categories (FC1 System Design, FC2 Inter-Agent Misalignment, FC3 Task Verification); built from 150 traces, κ = 0.88; MAST-Data "1600+ annotated traces across 7 popular MAS frameworks"; v1 2025-03-17, v3 2025-10-26 — https://arxiv.org/abs/2503.13657 — arXiv (UC Berkeley) — high — primary empirical
- Frequencies (v3 Sections 4, A): FM-1.5 Unaware of termination conditions 12.4% (third largest); FM-3.1 Premature termination 6.2%; FM-2.2 Fail to ask for clarification 6.8%; FM-2.4 Information withholding 0.85%; FM-2.5 Ignored other agent's input 1.9%; others FM-1.1 11.8%, FM-1.2 1.5%, FM-1.3 15.7%, FM-1.4 2.8%, FM-2.1 2.2%, FM-2.3 7.4%, FM-2.6 13.2%, FM-3.2 8.2%, FM-3.3 9.1%; assistant arithmetic: FC1 ≈ 44%, FC2 ≈ 32%, FC3 ≈ 24%; termination modes together ≈ 18.6% — https://arxiv.org/html/2503.13657v3 — high
- Definitions: FM-1.5 "Lack of recognition or understanding of the criteria that should trigger the termination"; FM-3.1 "Ending a dialogue, interaction or task before all necessary information has been exchanged or objectives have been met"; FM-2.2 "Inability to request additional information when faced with unclear or incomplete data"; no mode for "asks the human instead of a peer" or "waits forever" — same — high
- IBM + UC Berkeley ITBench follow-up (310 SRE traces): termination confusion "the prevalent failure mode for Kimi-K2" (Premature Termination "+46%", Unaware of Termination "+43%", baseline not stated); clarification failures "a major failure driver for smaller models" — https://huggingface.co/blog/ibm-research/itbenchandmast — Hugging Face blog (IBM Research) — 2026-02-18 — medium
- "When to Use Subagents" (Yuan et al.): IWPT "Incomplete Workflow and Premature Termination" — the agent "stops before validating the workflow or meeting the resolution criterion"; LD "Local Deadlock" — cyclic waits blocking global progress; multi-agent methods "significantly more prone to Local Deadlock" on tightly coupled benchmarks; no numeric frequencies; DeepSeek-V4-Pro only — https://arxiv.org/html/2609.19759 — arXiv — 2026-11-21 — medium

### Benchmarks and trajectories
- TheAgentCompany §7.3: the agent asked a colleague whom to talk to next, then "decides to not follow up with her, and prematurely considers the task accomplished."; "Most models struggle with RocketChat"; "Deceiving oneself" mode; top model 30.3% full completion — https://arxiv.org/html/2412.14161v3 — arXiv (CMU) — 2025 — high (examples), frequency not quantified
- Harness design study (SWE-Bench Verified 500 + Terminal-Bench 2.1 89, 176 settings): no-edit endings Nemotron-3-30B 68.6% planning off vs 27.8% on (Table 6); Mistral bash-only 32.8% vs 1.2% with predefined tools (Table 12); out-of-interface emissions end 66% of 30B bash-only runs; context overflow 78.7% at 32k vs 8.7% at 128k, zero with managed context — https://arxiv.org/html/2609.20804 — arXiv — 2026-09-17 — high
- Clarification timing (Gulati et al., PwC): ask rates GPT-5.2 52%, Claude Sonnet 4.5 23%, Gemini 3 Flash 0%; a goal clarification at 10% of the trajectory scores 0.78 pass@3 (oracle 0.80), at 70% 0.39 vs 0.40 with none (Table 4) — https://arxiv.org/html/2605.07937 — arXiv — 2026-05-08 — high
- LHAW (Scale AI, 285 variants × 3): over-clarification share GPT-5.2 0.38, Sonnet 4.5 0.22, Opus 4.5 0.15, Gemini 3 Pro 0.12, Gemini 3 Flash 0.08; ask rate varies widely by model and benchmark; in failed tasks under-clarification 48% vs 26% — https://arxiv.org/html/2602.10525v1 — arXiv — 2026-02-11 — high

### Measured mitigations
- MAST Table 5 (accuracy %): ChatDev ProgramDev 25.0 → 34.4 (improved prompt) → 40.6 (new topology); ChatDev HumanEval 89.6 → 90.3 → 91.5; AG2 GSM-Plus GPT-4 84.75 → 89.75 → 85.50 (n.s.); GPT-4o 84.25 → 89.00 → 88.83; text: role specification +9.4%, high-level objective verification +15.6%; "not all failure modes are resolved, and task completion rates still remain low"; a verifier "is not a silver bullet" — https://arxiv.org/html/2503.13657v3 — high (small benchmarks)
- ITBench blog proposes (not measured) external stop conditions, loop detectors, a finite state machine, an evidence gate before exit, a "clarify-or-read-only branch"; cites "up to 53%" from a summarizer plus stricter state machine (unretrieved, unverified) — low for 53%
- Harness changes reduce early stopping: planning on 68.6% → 27.8% no-edit and +11.6 pp resolve for the 30B model; planning hurts strong models (−2.0 pp, −0.4 pp); context management removes overflow termination (35.7 pp gap at 32k); stop hooks, nudges and verification not ablated — https://arxiv.org/html/2609.20804 — high
- SAIGE topology vs single agent: AgentIF-OneDay +18.23, Deep Research Bench II +3.74, Terminal Bench 2.1 −1.21 / −2.01; scaling pool or depth "does not reliably help" — https://arxiv.org/html/2609.19759 — medium-high
- LHAW Table 4 (MCP-Atlas, Sonnet 4.5, n=300): a "Busy Executive" persona cuts questions 186 → 124 (≈ −33%), gain +23.3 → +16.7 pts, gain per question 0.13 — the only measured lever for over-asking — medium (one model, one benchmark)

## Leads
- Prior MAST blog with "up to 53%"; HiL-Bench (over-asking vs missed escalation); SWE-EVO "Gave Up Prematurely"; Fantastic Adaptive Taxonomies "Premature_Termination"; Ambig-SWE "+74%"; TheAgentCompany Table 4; Who-and-When failure attribution.

## Looked for, not found
- A study of routing a question to a human instead of a peer agent, or blocking forever on a human (nearest: Local Deadlock, no numbers); a measured effect of stop hooks, nudges or mandatory handoffs on premature termination; tau-bench early-stop analysis; per-framework FM-1.5/3.1 frequencies.
