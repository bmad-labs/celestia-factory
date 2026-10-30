"""Check every `gh …` command in 04-egress-api/github.md against the installed gh.

Usage: python3 tools/check_gh.py [doc.md]
For each inline code span that starts with "gh ", it finds the subcommand (the leading lower-case words; for
`gh api` only "api") and every flag (--name or -x), runs `gh <subcommand> --help`, and checks the flag is listed.
It also fails on a subcommand gh does not know. Exit 1 on any problem. It cannot check paths given to `gh api`.
"""
import pathlib
import re
import subprocess
import sys

DOC = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent / "04-egress-api/github.md"
commands = sorted({m.group(1) for m in re.finditer(r"`(gh [^`]+)`", DOC.read_text())})
helps, problems = {}, []
for command in commands:
    tokens = command.split()[1:]
    sub = []
    for token in tokens:
        if not re.fullmatch(r"[a-z][a-z-]*", token):
            break
        sub.append(token)
        if token == "api":
            break
    if not sub:
        continue
    key = " ".join(sub)
    if key not in helps:
        run = subprocess.run(["gh", *sub, "--help"], capture_output=True, text=True, timeout=20)
        helps[key] = (run.returncode, run.stdout + run.stderr)
    code, text = helps[key]
    usage = re.search(r"USAGE\s+(gh [^\n]*)", text)
    if code != 0 or not usage or not usage.group(1).startswith(f"gh {key}"):
        problems.append(f"unknown subcommand: gh {key}")
        continue
    for flag in re.findall(r"(?<!\S)(--[a-z][a-z-]*|-[a-zA-Z])(?=\s|$)", command):
        if not re.search(rf"(?<![\w-]){re.escape(flag)}(?![\w-])", text):
            problems.append(f"gh {key}: flag {flag} not in --help")
for p in problems:
    print(p)
print(f"commands {len(commands)}, subcommands {len(helps)}, problems {len(problems)}")
sys.exit(1 if problems else 0)
