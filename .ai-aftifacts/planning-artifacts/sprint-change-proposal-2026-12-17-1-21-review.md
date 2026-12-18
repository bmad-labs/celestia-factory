# Sprint Change Proposal — Story 1.21 review round 1: login helper contract corrections

Date: 2026-12-17. Tree: `fa90f02f` on `chore/close-epic-1`. Author: `correct-course-1-21-review` (DeepSeek V4.1 Flash, medium). Status: **approved by user 2026-12-17, applied by leader 2026-12-17** (C1–C6; `check_states.py` 25/4/5, `check_api.py` 49/291/0).

Review pack for the User: `sprint-change-proposal-2026-12-17-1-21-review.html` (same folder).

Path shorthand:

- `DES/` = `.ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29/designs/`
- `IMPL/` = `.ai-aftifacts/implementation-artifacts/`

## 0. Approval record

User decisions #20 and #21 in `IMPL/epic-1-close-decisions.md:24-25`, answered 2026-12-17 (both recommended options):

- **#20** — Review BH1: `--clipboard` hides the authorize URL when `open_browser=false` or `open` fails. Answer: print `Sign in at <url>` before waiting when the URL is not opened; update the helper design row. Source: `user: chose "Print URL when not opened (Recommended)"`.
- **#21** — Review BH3: an unreadable first clipboard read loses the baseline. Answer: distinguish `""` empty from `None` unreadable; retry the baseline until readable before opening the URL; update the design row. Source: `user: chose "Distinguish empty vs unreadable (Recommended)"`.

Triage record: `IMPL/triage-1-21-r1.md:36-37`. Required code fixes that follow these decisions: R1 (`IMPL/triage-1-21-r1.md:10`), R3 (`:12`), R5 (`:14`).

Tier for every clause: **`design-contract`** (technical design contract). The User approved the direction in decisions #20 and #21. No clause changes the intent, PRD, architecture spine, or Story acceptance criteria.

Boundary: 4 design rows in 4 files, 6 clauses (C1-C6). No code, test, config schema or record change in this proposal.

## 1. Issue summary

Story 1.21 review round 1 found two contract gaps between the design rows and the approved behaviour.

- **BH1 (High, `IMPL/review-1-21-blind-hunter-r1.md:11-18`)**: `DES/01-project-structure/modules.md:72` says the helper prints "only" five outcome sentences, so the helper hides the authorize URL when `open_browser` is false or `open_url` fails. The User then has no sign-in page and waits for `login_timeout_min`. Decision #20 settles the output rule.
- **BH3 (Medium, `IMPL/review-1-21-blind-hunter-r1.md:30-37`)**: `DES/01-project-structure/shared-domain.md:152` gives `ClipboardApi.read() -> str | None` with `None` meaning "empty or unreadable". An unreadable first read loses the baseline, so a stale pre-existing code is later sent and rejected. Decision #21 settles the read contract and the retry order.
- **E2 (Medium, `IMPL/review-1-21-edge-cases-hunter-r1.md:21-29`)**: `errors="replace"` turns invalid UTF-8 into `U+FFFD`, which passes `login_code_shape` and is sent as a code. Decision #21 plus triage R5 requires strict UTF-8 decode: invalid bytes are unreadable (`None`).

## 2. Impact analysis

| Area | Effect |
| --- | --- |
| Epic 1 | No new clause. Story 1.21 needs this contract before its review fixes are accepted. |
| PRD | No change. `PRD:179` (FR-39) stays true: the helper reads the clipboard; the authorize URL is not the clipboard value or the code. |
| Architecture | No change. AD-25 and `ARCHITECTURE-SPINE.md:610` stay as approved in the Option 2 proposal. |
| Design package | 4 rows in 4 files: `shared-domain.md`, `macos-host.md`, `modules.md`, `configuration.md`. |
| Code | None in this proposal. It records the contract for fixes R1, R3 and R5. |
| Stored data | None. The clipboard value, the code and the authorize URL never reach a log or a record. |
| Rollback | One commit reverts 4 design files. |

## 3. Recommended approach

Direct adjustment. Apply C1-C6 to the design rows. The rows catch up with the user-approved behaviour in decisions #20 and #21. No option, deferral, or PRD change is needed.

Owner: **Story 1.21**. Blocking status: **blocks Story 1.21 close** (the design rows would contradict the fixed code and leave BH1, BH3 and E2 open against the contract). Does not block other Stories or Epic 1 retrospective work after 1.21.

## 4. Detailed change proposals

All OLD strings were read at `fa90f02f` and checked to occur exactly once in the cited line. C4 and C5 edit two disjoint sentences of the same row (`DES/01-project-structure/modules.md:72`).

### C1 — `ClipboardApi` read contract

- Where: `DES/01-project-structure/shared-domain.md:152`
- Decision: #21. Evidence: BH3, E2, triage R3, R5.
- Tier: `design-contract` (the User approved the split empty/unreadable in decision #21; boundary: this row is the one-line outside-call contract for `ClipboardApi`, inside the approved Option 2 batch E6).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
| `ClipboardApi` | `MacosClipboardApi` | `read() -> str \| None` (None: empty or unreadable) — `celestia login --clipboard` only |
```

NEW:

```
| `ClipboardApi` | `MacosClipboardApi` | `read() -> str \| None` (strict UTF-8 decode: `""` is an empty clipboard; `None` is unreadable, including invalid UTF-8 bytes) — `celestia login --clipboard` only |
```

### C2 — Clipboard read rule: baseline retry and strict decode

- Where: `DES/04-egress-api/macos-host.md:60`
- Decision: #21. Evidence: BH3, E2, triage R3, R5.
- Tier: `design-contract` (the User approved "retry baseline until readable before opening URL" in decision #21; boundary: the `Read rule` row of the approved `## Clipboard` section added by E7).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
| Read rule | the value present when the helper starts is the baseline and is ignored; the first code-shaped value (`login_code_shape`) that differs from the baseline is sent once through `control.login code`; the same value is never sent twice |
```

NEW:

```
| Read rule | `ClipboardApi.read` decodes strict UTF-8: `""` is an empty clipboard and `None` is unreadable (`pbpaste` missing, timeout, non-zero exit, or invalid UTF-8 bytes). The value present when the helper starts is the baseline and is ignored; when the first read is `None`, the helper retries it every 1 s (checking `control.login status` every 5th retry) until a readable value sets the baseline, and only then opens the URL; the first code-shaped value (`login_code_shape`) that differs from the baseline is sent once through `control.login code`; the same value is never sent twice |
```

### C3 — Clipboard output rule: URL allowed when not opened

- Where: `DES/04-egress-api/macos-host.md:61`
- Decision: #20. Evidence: BH1, triage R1.
- Tier: `design-contract` (the User approved printing `Sign in at <url>` when not opened in decision #20; boundary: the `Output` row of `## Clipboard`, E7/E10, now names the one allowed line that is not an outcome sentence).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
| Output | the clipboard value and the code never reach the helper's stdout, stderr, exit message, logs or any record; the starter learns only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`) |
```

NEW:

```
| Output | the clipboard value and the code never reach the helper's stdout, stderr, exit message, logs or any record; when `open_browser` is false or opening the URL fails, it prints `Sign in at <url>` before waiting (the authorize URL is not the clipboard value or the code, and it never reaches a log or a record); apart from that URL, the starter learns only the outcome (`logged in`, `not a code; still waiting`, `rejected; run it again`, `login ended`) |
```

### C4 — `WaitForLoginCodeUseCase`: retry unreadable baseline before opening URL

- Where: `DES/01-project-structure/modules.md:72`
- Decision: #21. Evidence: BH3, triage R3.
- Tier: `design-contract` (decision #21; boundary: the `Does` cell of the `WaitForLoginCodeUseCase` row added by E8, inside the approved Option 2 batch).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
polls `ClipboardApi.read` every 1 s and `control.login status` every 5 s; sends a new code-shaped value once with `control.login code`;
```

NEW:

```
reads the baseline with `ClipboardApi.read` (`""` empty or text is a valid baseline; `None` is unreadable); while the baseline is `None`, retries every 1 s and checks `control.login status` every 5th retry, and opens the URL only after a readable baseline; polls `ClipboardApi.read` every 1 s and `control.login status` every 5 s; sends a new code-shaped value once with `control.login code`;
```

### C5 — `WaitForLoginCodeUseCase`: print `Sign in at <url>` before waiting when not opened

- Where: `DES/01-project-structure/modules.md:72`
- Decision: #20. Evidence: BH1, triage R1.
- Tier: `design-contract` (decision #20; boundary: the printed-lines sentence of the `WaitForLoginCodeUseCase` row, E8/E10).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
Prints only `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `Claude Code is logged in.`, `The code was rejected; run \`celestia login --clipboard\` again.` or `The login ended.`; stdout, stderr, exit message and logs never hold the clipboard value or the code, so the starter (the User or the User's assistant session in the background) learns only the outcome.
```

NEW:

```
Prints `Sign in at <url>` before waiting when `open_browser` is false or opening the URL fails (the authorize URL is not the clipboard value or the code, and it never reaches a log or a record), and otherwise prints only `Waiting for you to click Copy code…`, `The clipboard value is not a code; still waiting.`, `Claude Code is logged in.`, `The code was rejected; run \`celestia login --clipboard\` again.` or `The login ended.`; stdout, stderr, exit message and logs never hold the clipboard value or the code, so the starter (the User or the User's assistant session in the background) learns the outcome, plus the authorize URL when the URL was not opened.
```

### C6 — `open_browser` row: `--clipboard` prints URL when not opened

- Where: `DES/01-project-structure/configuration.md:28`
- Decision: #20. Evidence: BH1, triage R1.
- Tier: `design-contract` (decision #20; boundary: the `open_browser` key row, already amended by E9 in the Option 2 batch).
- Owner: Story 1.21. Blocks Story 1.21 close: yes.

OLD:

```
`celestia login --clipboard` opens the URL once through the same `start` call and never opens it again (FR-39)
```

NEW:

```
`celestia login --clipboard` opens the URL once through the same `start` call and never opens it again; when `open_browser` is `false` or the open fails, `--clipboard` prints `Sign in at <url>` before waiting (FR-39)
```

## 5. Tier count

| Tier | Clauses |
| --- | --- |
| `intent` | 0 |
| `prd` | 0 |
| `architecture` | 0 |
| `design-contract` | 6 (C1-C6), all covered by user decisions #20 and #21 |
| `detail` | 0 |

## 6. Implementation handoff

Scope: **Moderate** (documents before the Story 1.21 fix verification). Leader applies C1-C6, in order C1, C2, C3, C4, C5, C6. No renderer runs: none of the 4 files is generated. After the edits, run the design package checks from `DES/`: `python3 tools/check_states.py` and `python3 tools/check_api.py` per `DES/tools/README.md`, expect no new problems, and confirm each NEW string is present once.

Success criteria:

1. All 6 OLD strings are gone and all 6 NEW strings are present in the 4 files.
2. No change to `EPICS`, PRD, spine, code, tests, schemas or `sprint-status.yaml`.
3. Story 1.21 fixes R1, R3 and R5 match the updated rows: URL printed when not opened; `""` vs `None`; baseline retried before URL open; strict UTF-8 decode.
4. Rollback: one commit reverts the 4 design files.
