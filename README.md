# celestia-factory

An AI software factory ruled by Asmoday. Hand over a BMAD-METHOD Blueprint, and a court of Genshin-inspired agents builds, judges and ships it in their own Domains — calling on you only when it matters.

## Why

Running many coding-agent sessions by hand raises output but burns focus: you switch, wait and watch all day. Celestia Factory turns that around. You spend your focus on one clear Blueprint (intent, PRD, spec, architecture, technical design, made with BMAD-METHOD). The factory splits it into stories, builds each one, reviews every PR against the Blueprint, merges what is safe, and improves itself over time.

## The cast

Names come from a **term set** you choose in the settings. Two ship with the factory — **Teyvat** (default) and **Enterprise** for work environments — and you can write your own.

| Role | Teyvat | Enterprise | Job |
|---|---|---|---|
| Administrator | **Asmoday** | Operations Director | Studies the factory every day, interviews agents, researches, proposes improvements, keeps the factory wiki. |
| Supervisor | **Neuvillette** | Review Lead | Reviews every PR against the Blueprint and grades it: Gold merges, Silver goes to you, Bronze goes back. |
| Leader | **Domain Keeper** | Delivery Manager | Runs all labs: picks the next story, checks every lab every 15 minutes, escalates when the team is stuck. |
| PO Agent | **Nahida** | Product Owner | Splits the Blueprint into epics and stories. |
| Architect Agent | **Zhongli** | Solution Architect | Guards the design; the Blueprint is the contract. |
| You | **Traveler** | Sponsor | Own the Blueprint, answer the few questions that need a human, test each release. |
| Lab | **Domain** | Squad | One builder and one checker working on one story. |
| Factory wiki | **Irminsul** | Knowledge Base | Shared memory of everything the factory learned. |

Lab names and member names are not fixed. Each time the Leader creates a lab, it generates new names with the term set's **naming prompt**, so every lab and member name is different. Example output:

| # | Teyvat Domain — builder / checker | Enterprise Squad — builder / checker |
|---|---|---|
| 1 | Mondstadt — Albedo / Sucrose | Alpha — Alpha Engineer / Alpha QA |
| 2 | Liyue — Keqing / Ganyu | Bravo — Bravo Engineer / Bravo QA |
| 3 | Inazuma — Yoimiya / Shikanoin Heizou | Charlie — Charlie Engineer / Charlie QA |
| 4 | Sumeru — Alhaitham / Cyno | Delta — Delta Engineer / Delta QA |
| 5 | Fontaine — Freminet / Clorinde | Echo — Echo Engineer / Echo QA |
| 6 | Natlan — Kinich / Chasca | Foxtrot — Foxtrot Engineer / Foxtrot QA |
| 7 | Snezhnaya — Tartaglia / Arlecchino | Golf — Golf Engineer / Golf QA |

## Status

Planning. Documents:

- Intent: [`.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md`](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/intent.md)
- PRD: [`.ai-aftifacts/planning-artifacts/prds/prd-into-the-multiverse-asmoday-2026-10-29/prd.md`](.ai-aftifacts/planning-artifacts/prds/prd-into-the-multiverse-asmoday-2026-10-29/prd.md)
- Diagrams: [agent structure](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/diagrams/agent-structure.svg), [escalation model](.ai-aftifacts/planning-artifacts/intent/ai-software-factory/diagrams/escalation-model.svg)

Next step: architecture (`bmad-architecture`).

## License

MIT
