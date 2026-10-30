# 07 — Sequences

One PlantUML sequence diagram per situation. Participant names follow `01-project-structure/modules.md` and
`shared-domain.md`; methods and records follow the canon. Style: [`_style.iuml`](_style.iuml).

**Start here for "what happens when X".** Open `00-overview`; each phase names the detail diagram.

| Situation | File | Main use cases | Governed by | Requirements |
| --- | --- | --- | --- | --- |
| One Blueprint to merged Stories, end to end | [`00-overview`](00-overview.puml) ([svg](00-overview.svg)) | all modules | — | FR-1, FR-4, FR-5, FR-8, FR-9, FR-12, FR-13 |
| The DM claims a Story; a Dev Agent builds it | [`01-claim-and-build`](01-claim-and-build.puml) ([svg](01-claim-and-build.svg)) | `SetRunStateUseCase`, `DispatchStoryUseCase`, `LaunchSessionCommand`, `ReadBuildResultUseCase` | AD-6, AD-20, D20 | FR-7, FR-8, FR-30 |
| The App Validator validates; the Review Lead reviews | [`02-validate-and-review`](02-validate-and-review.puml) ([svg](02-validate-and-review.svg)) | `RecordHoldoutResultUseCase`, `SetRunStateUseCase`, `SubmitVerdictUseCase` | AD-10, AD-21, D5 | FR-8 – FR-11 |
| The runner grades and merges a PR | [`03-grade-and-merge`](03-grade-and-merge.puml) ([svg](03-grade-and-merge.svg)) | `ExecuteRequestUseCase` (`grade`, `merge`), after-merge commands | AD-16, D21 | FR-12, FR-30, FR-32, FR-33 |
| A session nears its compaction point | [`04-active-compaction`](04-active-compaction.puml) ([svg](04-active-compaction.svg)) | `CompactSessionUseCase`, `WakeAgentCommand` | AD-1, D23 | FR-36 |

Not drawn at Medium level (Low level, later): start and resume, the help ladder, an Escalation answered on GitHub,
the Epic restart, the daily Operations Director run, the Wiki publish.

## Conventions

| Item | Rule |
| --- | --- |
| Zones | Agent sessions (indigo), runner modules (green), shared domain (purple), storage (orange), external (red) |
| Activation bars | Manual `activate` / `deactivate`, one pair per call; colours by role in `_style.iuml` |
| Messages | Solid = call; dashed = return. An Agent's `celestia …` is one JSON-RPC call through the transport, which binds the caller (AD-2) |
| Groups | `one append (flock)` = one record written; follow-up steps come after it |
| Notes | Refusal codes in check order, and an "If lost:" note on every step after a write |

## Render and check

```sh
cd 07-sequences
for f in 0*.puml; do plantuml -tsvg -failfast2 "$f"; done
for f in 0*.puml; do echo "$f $(grep -cE '^\s*activate ' $f) $(grep -cE '^\s*deactivate ' $f)"; done
```

The checks prove syntax and bar balance only. The flow is proven by review against `modules.md` and the API docs.
