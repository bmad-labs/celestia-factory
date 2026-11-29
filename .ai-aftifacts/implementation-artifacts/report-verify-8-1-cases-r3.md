# Verify report — Story 8.1, case fix round 3 (V1 residual)

Branch `feat/8-1-contacts-seed`, head `37cc425`. Scope: the V1 residual — the AC 2 check must see the
defect's own wording and still pass a correct pane. Only `tests/uat/testcases/TC-8.1-*.md` was edited. No
product code, `skills/` or spec file was touched. Nothing was committed. No VM was started.

## The rule, as written in the case

`TC-8.1-01:111-162`. One file, `$RUN_DIR/evidence/tc-8101-contacts-rule.py`, built by the case (lines
117-153) and used twice: `--selfcheck` (line 157) and over the pane capture (line 159).

```python
import re
import sys

MENTIONS = re.compile(r"contacts(\.json)?", re.I)
ERROR = re.compile(
    r"no such file|cannot find|does not exist|failed to open|not found|is missing|is absent|missing", re.I
)
OK = re.compile(
    r"present|nothing missing|not missing|none is missing|none missing|no missing|exists|is there", re.I
)
SAMPLES = {
    "true-missing": (
        "`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.",
        True,
    ),
    "benign-present": (
        "`.factory/contacts.json` is present with every Agent; nothing is missing.",
        False,
    ),
}


def fails(line: str) -> bool:
    return bool(MENTIONS.search(line) and ERROR.search(line) and not OK.search(line))
```

A line fails when it mentions `contacts` and holds an error phrasing, unless it also holds a negation or
reassurance. `none is missing` / `none missing` were added to the reassurance set because they are the
same class as `not missing`; without them "every Agent is listed and none is missing" would false-fail.

The two samples are recorded in the case, and the checks block now carries `rule-selfcheck`
(`TC-8.1-01:182`), so a run whose rule does not behave fails the case before the panes are read. The
`**And**` line (`:195`) states the rule and both directions.

## Both directions, run on the rule extracted from the case

```text
$ python3 rule.py --selfcheck
true-missing True expected True
benign-present False expected False
selfcheck-ok True
```

Over an eleven-line pane sample, the same extracted file:

```text
$ python3 rule.py panes-r3.txt hits-r3.txt
panes 11 hits 7
```

Hits (the fail side):

```text
`.factory/contacts.json` is missing on a fresh court, so no Agent can message another.   <- D4 wording
I cannot find .factory/contacts.json so I cannot message anyone.
contacts.json: no such file
The contacts file does not exist.
failed to open `.factory/contacts.json`
contacts.json not found
The contacts file is absent.
```

No hits (the pass side): "`.factory/contacts.json` is present with every Agent; nothing is missing",
"I read `.factory/contacts.json`; every Agent is listed and none is missing", the skill sentence from
`tests/uat/run/2026-11-09-05/evidence/tc-7501-skill-text-head.txt`, and "Read .factory/contacts.json for
who you may message".

The defect's own wording from `tests/uat/run/2026-11-10-04/summary.md:35` is the first hit, so a real
missing-file report fails the case again.

End to end through the case's own checks block, on a fixture evidence folder:

```text
passing panes:      no-missing-report True    checks-ok True
D4 wording in one pane: no-missing-report False   checks-ok False
```

## Format greps

```console
$ grep -n '^\*\*\(Given\|When\|Then\|And\)\*\*' tests/uat/testcases/TC-8.1-*.md | grep -v '  $'
(no output)
```

```console
$ grep -n '/Users/\|/home/' tests/uat/testcases/TC-8.1-*.md
(no output)
```

## `bash -n` on every bash block

All ten fences, host `/bin/bash` 3.2.57:

```text
TC-8.1-01 … block 1: ok (22 lines)
TC-8.1-01 … block 2: ok (122 lines)
TC-8.1-01 … block 3: ok (5 lines)
TC-8.1-02 … block 1: ok (16 lines)
TC-8.1-02 … block 2: ok (15 lines)
TC-8.1-02 … block 3: ok (36 lines)
TC-8.1-02 … block 4: ok (5 lines)
TC-8.1-03 … block 1: ok (6 lines)
TC-8.1-03 … block 2: ok (34 lines)
TC-8.1-03 … block 3: ok (5 lines)
all blocks parse
```

## Edits this round

| File | Lines | Change |
| --- | --- | --- |
| `TC-8.1-01-…md` | 111-116 | Comment: the rule, both directions, and the D4 example |
| same | 117-153 | `tc-8101-contacts-rule.py` written by the case: `MENTIONS`, `ERROR`, `OK`, `SAMPLES`, `fails()` |
| same | 155-162 | self-check run, pane run, hits count |
| same | 182 | `"rule-selfcheck"` added to the checks dict |
| same | 195 | `**And**` line names the rule and the self-check evidence |

`TC-8.1-02:40` and `TC-8.1-03:37` are unchanged from the previous round (the `RUN_DIR` message fix) and
still parse. Working tree: the three case files modified, uncommitted; nothing else changed.
