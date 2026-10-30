"""Diff the edges of each state diagram in 06-data-modeling with its canon table (README.md "Status transitions").

Usage: python3 tools/check_states.py
A table row "A, B | C" gives edges A->C and B->C; "—" is the start [*]. A diagram edge "x --> y" uses the state
aliases declared with `state "name" as alias`; edges into [*] (end) are ignored. Exit 1 when any set differs.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
canon = (ROOT / "README.md").read_text()
PAIRS = {"Story run state": ("run-states.puml", None), "Help Request": ("help-escalation-states.puml", "h_"),
         "Escalation": ("help-escalation-states.puml", "e_")}


def table_edges(section):
    body = canon.split(f"### {section}\n", 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]
    edges = set()
    for row in re.findall(r"^\| (.+?) \| (.+?) \| .+ \|$", body, re.M):
        if row[0] in ("From", "---"):
            continue
        targets = re.findall(r"`([a-z-]+)`", row[1])
        sources = ["[*]"] if row[0].strip() == "—" else re.findall(r"`([a-z-]+)`", row[0])
        edges |= {(s, t) for s in sources for t in targets}
    return edges


def diagram_edges(file, prefix):
    text = (ROOT / "06-data-modeling" / file).read_text()
    names = dict((alias, name) for name, alias in re.findall(r'state "([^"]+)" as (\w+)', text))
    edges = set()
    for src, dst in re.findall(r"^\s*(\[\*\]|\w+) --> (\[\*\]|\w+)", text, re.M):
        if dst == "[*]":
            continue
        if prefix and not ((src == "[*]" or src.startswith(prefix)) and dst.startswith(prefix)):
            continue
        edges.add((names.get(src, src), names.get(dst, dst)))
    return edges


bad = 0
for section, (file, prefix) in PAIRS.items():
    t, d = table_edges(section), diagram_edges(file, prefix)
    for e in sorted(t - d):
        print(f"{section}: in table, not in {file}: {e}"); bad += 1
    for e in sorted(d - t):
        print(f"{section}: in {file}, not in table: {e}"); bad += 1
    print(f"{section}: table {len(t)} edges, diagram {len(d)} edges")
sys.exit(1 if bad else 0)
