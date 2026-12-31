#!/usr/bin/env python3
"""
test_task_hash_names_helpers.py

A resumed run must not take a result from the cache after the code that made
it has changed.

Nextflow makes a script of bin/ part of a task's hash only where the text of
the task script names it as a word of its own, and only if the file is
executable. A script that the command imports (a Python module of bin/) and
that the task does not name is no part of the hash: after a change in it,
`-resume` serves the old result.

For every process of the pipeline this test reads the task script, takes the
scripts of bin/ that it names, follows their imports of other scripts of
bin/ (directly or through another), and requires each of those

  - to be named in the same task script (a comment is enough), and
  - to be executable.

The scripts that the task script names have to be executable as well: a command
of its own that is not stops the step in a real run, and a stub run does not
show it, since its commands are not run.

OPEN lists the processes that do not meet this. It is empty since the nine
processes of earlier phases were corrected, and its ceiling is zero: every
process must pass.
"""

import ast
import os
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BIN = REPO / "bin"

# Processes whose task script does not name every script that its command imports. Nine
# processes of earlier phases were found on 23 Dec 2026 when the copy number steps were
# corrected, and were corrected the same day on the laboratory's decision (each ran again
# once on the next resume). None is left, and none may be added.
OPEN = set()
OPEN_CEILING = 0

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def bin_entries(folder: Path) -> dict:
    return {p.name: p for p in folder.iterdir() if p.is_file() and not p.name.endswith(".bak")}


def imported(path: Path, entries: dict, seen=None) -> set:
    """Scripts of bin/ that a Python script imports, directly or through another."""
    seen = set() if seen is None else seen
    try:
        tree = ast.parse(path.read_text())
    except (SyntaxError, UnicodeDecodeError):
        return seen
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module.split(".")[0]]
        for n in names:
            f = f"{n}.py"
            if f in entries and f != path.name and f not in seen:
                seen.add(f)
                imported(entries[f], entries, seen)
    return seen


def words(script: str) -> set:
    """The words of a task script as Nextflow splits them when it looks for scripts of bin/."""
    return set(re.split(r"[ \t\n\r\f()\[\]{};&|<>`]+", script))


def processes(text: str):
    """(name, task script) for every task script of every process of a module file."""
    for m in re.finditer(r"^process\s+(\w+)\s*\{", text, re.M):
        body = text[m.end():]
        nxt = re.search(r"^process\s+\w+\s*\{", body, re.M)
        body = body[:nxt.start()] if nxt else body
        s = re.search(r"^\s*script:\s*$", body, re.M)
        if not s:
            continue
        rest = body[s.end():]
        stub = re.search(r"^\s*stub:\s*$", rest, re.M)
        rest = rest[:stub.start()] if stub else rest
        # a process can have more than one task script (one for each side of an if)
        for q in re.finditer(r'"""(.*?)"""', rest, re.S):
            yield m.group(1), q.group(1)


def findings(script: str, entries: dict):
    """Imported scripts that the task script does not name, and named or imported scripts that are not executable."""
    named = words(script) & set(entries)
    need = set()
    for n in named:
        if n.endswith(".py"):
            need |= imported(entries[n], entries)
    return sorted(need - named), sorted(h for h in need | named if not os.access(entries[h], os.X_OK))


# ---- the reading itself, on small made-up cases
entries = bin_entries(BIN)
check("bin/ holds scripts", len(entries) > 20, str(len(entries)))
check("a word in a comment is a word", "helper.py" in words("# reads: helper.py\nmain.py --x 1"))
check("a word inside $( ) is a word", "main.py" in words('v=$(main.py --version | cut -c1)'))
check("a name with a colon behind it is not that word", "main.py" not in words("main.py: 1"))
made = list(processes('process A {\n    script:\n    """\n    one.py\n    """\n\n    stub:\n    """\n    two.py\n    """\n}\n'
                      'process B {\n    script:\n    def x = 1\n    """\n    three.py\n    """\n}\n'
                      'process C {\n    script:\n    if (x)\n    """\n    four.py\n    """\n    else\n    """\n    five.py\n    """\n}\n'))
check("every task script of each process is read, without its stub",
      [(n, s.strip()) for n, s in made] == [("A", "one.py"), ("B", "three.py"), ("C", "four.py"), ("C", "five.py")], str(made))
some = next((n for n in entries if n.endswith(".py") and imported(entries[n], entries)), None)
check("an import of another script of bin/ is followed", some is not None)

# ---- every process of the pipeline
files = sorted(REPO.glob("modules/**/*.nf")) + sorted(REPO.glob("subworkflows/**/*.nf")) + \
    sorted(REPO.glob("workflows/**/*.nf")) + [REPO / "main.nf"]
seen, with_scripts, still_open = set(), 0, set()
for nf in files:
    for name, script in processes(nf.read_text()):
        seen.add(name)
        not_named, not_executable = findings(script, entries)
        if words(script) & set(entries):
            with_scripts += 1
        if name in OPEN:
            if not_named or not_executable:
                still_open.add(name)
            continue
        check(f"{name}: the task script names every script that its command imports", not not_named,
              f"{nf.relative_to(REPO)}: not named: {', '.join(not_named)}")
        check(f"{name}: every script that it names or its command imports is executable", not not_executable,
              f"{nf.relative_to(REPO)}: not executable: {', '.join(not_executable)}")

check("processes were read", len(seen) > 40 and with_scripts > 20, f"{len(seen)} {with_scripts}")
check("every process of the open list exists", OPEN <= seen, str(sorted(OPEN - seen)))
check("no process of the open list passes already (take it off the list)", still_open == OPEN,
      str(sorted(OPEN - still_open)))
check("the open list is not longer than its ceiling", len(OPEN) <= OPEN_CEILING, f"{len(OPEN)} > {OPEN_CEILING}")

print(f"{len(seen)} processes, {with_scripts} name a script of bin/; {len(still_open)} open "
      f"(ceiling {OPEN_CEILING}): {', '.join(sorted(still_open)) or 'none'}")
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
