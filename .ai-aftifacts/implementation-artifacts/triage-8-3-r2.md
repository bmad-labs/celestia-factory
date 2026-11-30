# Triage — Story 8.3, round 2

Head: `f617615`. Round 1's H1–H6 and T1–T3 are closed and pinned; the verifier passed 5/5 mutants and the
gap lens closed G1–G8.

## Fix

| id | Sev | Location | Defect | Fix |
| --- | --- | --- | --- | --- |
| J1 | high | `open_pr_usecase.py:157` | The folder rule accepts **any** file under the unit `path`, so a quick unit whose path is its spec folder opens the PR with only `stories.yaml`, and the read-back tells the User "the PR already holds the `SPEC.md` it wrote" — AC 2 false in the head they approve | For a folder path require `<path>/SPEC.md` in the pushed head. Add a `stories.yaml`-only case beside `test_open_pr_usecase.py:401` |
| J2 | medium | `open_pr_usecase.py:160` | The refusal says "commit it before `celestia pr open`" for a folder, which a User cannot do; no test drives a folder the head does not hold | Branch the message: a file says "commit it", a folder says "commit a file under `<path>`". One case each |
| J3 | medium | `skills/factory-po/SKILL.md:407` | It says commit the spec; the check reads the **pushed** tip, so a commit alone leaves the PR refused | Say commit and push, and that the PR head is what the check reads |
| J4 | medium | `tests/uat/testcases/TC-3.5-01-*.md:61`, `TC-6.2-02-*.md:78` | Both open a Plan PR on a branch they never push; with the pushed-tip check they now answer `CF101` and two PASS regressions break | Push the branch after the commit in both cases |
| J5 | low | `TC-8.3-03:74-75,174` | `gh` runs in a plain shell where the guest needs `zsh -lic`, so the Given push fails and the swallowed remote delete leaks the branch | Run those `gh`/`git push` lines under `zsh -lic`, as `TC-8.2-03:114` does |

## Not fixed

| Finding | Reason |
| --- | --- |
| E2: the refusal remedy "commit it" is unactionable for an unpushed commit or a glob path | J2 fixes the folder half; a glob path that names no single file is a plan-writing error the PO's read-back already covers. A third message variant would invent a rule no criterion asks for |
| E3: "is not in" reads oddly when the index is present but blank | The code answers `CF101` with the plan index; the User sees which file is wrong. A wording pass over every refusal belongs to the CLI's own Story, not here |

## Round rule

J1 decides the Story: with it, a Plan PR can satisfy the check while the spec the read-back names is absent.
After the fix: gates, mutants, and one more round of the three lenses, because `open_pr_usecase.py` changed.
