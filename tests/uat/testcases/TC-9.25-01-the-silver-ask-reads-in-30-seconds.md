# TC-9.25-01: The Silver ask reads in 30 seconds

Proves Story 9.25 against the deployed runtime: the Silver ask built from the issue #138 flags shows the
`uv.lock` quote once with one line per flag, and a `uv.lock` that holds the project's own editable package
raises no flag for it.

**Status**: NOT RUN.

**Host / environment**: the VM `factory-lab` (`tart-box start`), the Factory source at `$PROJECT_ROOT`, the
Factory home at `$FACTORY_HOME` with the deployed runtime. No court and no tokens are needed.

**Harness gate**: Control YES: the case calls the deployed runtime's own rule functions with fixture input
taken from the 2026-12-08-01 evidence. Observation YES: the produced Escalation context and flag list are
written to files and read. Limit: this is a runner-function case, not a live Silver grade; the next journey
run observes the live Escalation (its `findings.md` must hold no J7 shape).

**Priority**: Medium.

**Design ref**: `epics.md:2797-2809`; FR-17, FR-20; spec `spec-9-25-the-silver-ask-reads-in-30-seconds.md`;
evidence `tests/uat/run/2026-12-08-01/evidence/run2/escalations-final.jsonl` (issue #138).

## Preconditions

- [ ] The VM is up: `tart-box status` reports `factory-lab is up`  
- [ ] The run folder exists: `ls "$RUN_DIR/evidence" "$RUN_DIR/fixture"`  
- [ ] The deployed runtime holds Story 9.25: the runtime folder under `$FACTORY_HOME/runtime/` is the one built from the Story's commit  

```bash
export PROJECT_ROOT="${PROJECT_ROOT:?export PROJECT_ROOT to the Factory source}"
export FACTORY_HOME="${FACTORY_HOME:?export FACTORY_HOME to the Factory home}"
export RUN_DIR="${RUN_DIR:?export RUN_DIR to this run folder}"
export RUNTIME="$(ls -d "$FACTORY_HOME"/runtime/*/ | tail -1)"
```

## Fixture

`$RUN_DIR/fixture/uv.lock`: a `uv.lock` with the project's own entry
`[[package]] name = "todo" version = "0.1.0" source = { editable = "." }` and the 19 registry packages issue
#138 named (`ast-serialize 0.13.1`, `chardet 7.7.0`, `click 8.5.1`, `colorama 0.4.6`, `coverage 7.18.0`,
`grimp 3.20`, `iniconfig 2.3.1`, `jinja2 3.1.6`, `librt 0.17.0`, `markdown-it-py 4.3.0`, `markupsafe 3.0.4`,
`mdurl 0.1.2`, `mypy-extensions 1.2.0`, `packaging 26.4`, `pathspec 1.1.1`, `pluggy 1.7.0`, `pygments 2.21.0`,
`rich 15.0.0`, `typing-extensions 4.16.0`), each with `source = { registry = "https://pypi.org/simple" }`.
Copy it from the PR #137 head if the scratch repo still holds `origin/story/todo-cli.1-*`; otherwise write it
from the list above.

## Scenario 1: one quote per path, one line per flag

**Given** 20 `unplanned-dependency` flags on `uv.lock`, as issue #138 had  
**When** the deployed runtime builds the Escalation context and the PR comment from them  
**Then** the context holds the `uv.lock` fenced quote once  
**And** it holds 20 numbered flag lines, and is shorter than 9 260 characters (issue #138's context)  

```bash
cd "$RUNTIME" && uv run --no-project python -I -c '
import sys
sys.path.insert(0, ".")
from celestia.shared.domain.rules.risk_flags import RiskFlag
from celestia.shared.domain.rules.silver_review import escalation_context, review_comment
names = open(sys.argv[1]).read().split(",")
flags = [RiskFlag("unplanned-dependency", "uv.lock", n.strip(), None) for n in names]
quotes = {"uv.lock": "@@ -0,0 +1,662 @@\n+version = 1\n+revision = 5"}
open(sys.argv[2], "w").write(escalation_context(137, "71982beecf80" + "0" * 28, flags, quotes))
open(sys.argv[3], "w").write(review_comment(137, flags, quotes))
' "ast-serialize 0.13.1,chardet 7.7.0,click 8.5.1,colorama 0.4.6,coverage 7.18.0,grimp 3.20,iniconfig 2.3.1,jinja2 3.1.6,librt 0.17.0,markdown-it-py 4.3.0,markupsafe 3.0.4,mdurl 0.1.2,mypy-extensions 1.2.0,packaging 26.4,pathspec 1.1.1,pluggy 1.7.0,pygments 2.21.0,rich 15.0.0,todo 0.1.0,typing-extensions 4.16.0" \
  "$RUN_DIR/evidence/s1-context.md" "$RUN_DIR/evidence/s1-comment.md"
grep -c '@@ -0,0 +1,662 @@' "$RUN_DIR/evidence/s1-context.md" "$RUN_DIR/evidence/s1-comment.md" > "$RUN_DIR/evidence/s1-quote-count.txt"
grep -c '^[0-9]*\. `unplanned-dependency`' "$RUN_DIR/evidence/s1-context.md" > "$RUN_DIR/evidence/s1-flag-lines.txt"
wc -c < "$RUN_DIR/evidence/s1-context.md" > "$RUN_DIR/evidence/s1-size.txt"
```

**Pass when**: `s1-quote-count.txt` reads `1` for each file; `s1-flag-lines.txt` reads `20`; `s1-size.txt` is
below `9260`. Check the `RiskFlag` constructor fields against the runtime before the run; fix the fixture
call, never the expectation.

## Scenario 2: the project's own package is not flagged

**Given** the fixture `uv.lock` that marks `todo 0.1.0` as `source = { editable = "." }`  
**When** the deployed runtime computes the dependency flags against an empty base and an empty plan  
**Then** 19 `unplanned-dependency` flags come back  
**And** none of them names `todo`  

```bash
cd "$RUNTIME" && uv run --no-project python -I -c '
import sys
sys.path.insert(0, ".")
from celestia.shared.domain.rules.risk_flags import dependency_flags
flags = dependency_flags({"uv.lock": ("", open(sys.argv[1]).read())}, ())
open(sys.argv[2], "w").write("\n".join(f"{f.flag} {f.subject}" for f in flags) + "\n")
' "$RUN_DIR/fixture/uv.lock" "$RUN_DIR/evidence/s2-flags.txt"
wc -l < "$RUN_DIR/evidence/s2-flags.txt" > "$RUN_DIR/evidence/s2-count.txt"
grep -c ' todo ' "$RUN_DIR/evidence/s2-flags.txt" > "$RUN_DIR/evidence/s2-todo.txt" || true
```

**Pass when**: `s2-count.txt` reads `19`; `s2-todo.txt` reads `0`.

## Cleanup

- [ ] Nothing to restore: no court ran and no repo changed  
- [ ] Copy every evidence file to the host before any host-to-guest sync; record the result in `spec-9-25`'s `## Verification`  
- [ ] Stop the VM with `tart-box stop`; record the result only after `tart-box status` says `factory-lab is off`  
