#!/usr/bin/env python3
"""
test_placeholder_inputs.py

An optional input that was not supplied reaches a process as the placeholder
assets/NO_FILE, and the process leaves the option out when it sees that name.

Nextflow gives an input that is staged into a folder (stageAs: 'folder/*')
the folder as part of its name: `x.name` is then 'folder/NO_FILE' and never
'NO_FILE'. A process that compares `x.name` with the placeholder for such an
input takes the placeholder for a real file and hands it to its command. The
gene-level copy number step did so for its rules table from the commit that
introduced the table until this test was written: on a panel without a rules
table the task would have stopped with an error.

For every process of the pipeline this test takes the inputs that are staged
into a folder and requires that the process does not read `.name`,
`.getName()`, `.fileName` or `.simpleName` of any of them. The last part of
the path is what the modules read:

    x.toString().tokenize('/').last() == 'NO_FILE'
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


def processes(text: str):
    """(name, body) of every process of a module file."""
    marks = list(re.finditer(r"^process\s+(\w+)\s*\{", text, re.M))
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
        yield m.group(1), text[m.end():end]


def staged_into_folder(body: str) -> set:
    """Names of the inputs that are staged into a folder: path(x, stageAs: 'folder/*') and
    path x, stageAs: 'folder/*'."""
    names = set(re.findall(r"path\(\s*(\w+)\s*,\s*stageAs:\s*['\"][^'\"]*/[^'\"]*['\"]\s*\)", body))
    names |= set(re.findall(r"path\s+(\w+)\s*,\s*stageAs:\s*['\"][^'\"]*/[^'\"]*['\"]", body))
    return names


def reads_of_name(body: str, name: str) -> list:
    """Places where the process reads the name of an input, comments apart."""
    code = "\n".join(line.split("//")[0] for line in body.split("\n"))
    return re.findall(rf"\b{re.escape(name)}\s*\.\s*(?:name|getName\(\)|fileName|simpleName)\b", code)


# ---- the reading itself, on made-up cases
made = ('process A {\n    input:\n    tuple val(meta), path(rules, stageAs: "rules/*"), path(plain)\n'
        '    path extra, stageAs: \'extra/*\'\n    path(renamed, stageAs: \'in.tsv\')\n    script:\n'
        '    def a = rules.name != \'NO_FILE\'\n    def b = plain.name != \'NO_FILE\'\n'
        '    def c = extra.toString().tokenize(\'/\').last() != \'NO_FILE\'\n    // rules.name in a comment\n}\n'
        'process B {\n    input:\n    path(rules)\n    script:\n    def a = rules.name\n}\n')
found = dict(processes(made))
check("every process of a file is read", sorted(found) == ["A", "B"], str(sorted(found)))
check("inputs staged into a folder are found, in both spellings; one staged under another name is not",
      staged_into_folder(found.get("A", "")) == {"rules", "extra"}, str(staged_into_folder(found.get("A", ""))))
check("an input that is not staged into a folder is not held to the rule",
      staged_into_folder(found.get("B", "")) == set())
check("a read of the name is found, a comment is not",
      len(reads_of_name(found.get("A", ""), "rules")) == 1, str(reads_of_name(found.get("A", ""), "rules")))
check("the last part of the path is no read of the name", reads_of_name(found.get("A", ""), "extra") == [])
check("the name of another input is not taken for it", reads_of_name("def a = my_rules.name", "rules") == [])

# ---- every process of the pipeline
files = sorted(REPO.glob("modules/**/*.nf")) + sorted(REPO.glob("subworkflows/**/*.nf")) + \
    sorted(REPO.glob("workflows/**/*.nf")) + [REPO / "main.nf"]
seen, held = 0, 0
for nf in files:
    for name, body in processes(nf.read_text()):
        seen += 1
        for staged in sorted(staged_into_folder(body)):
            held += 1
            reads = reads_of_name(body, staged)
            check(f"{name}: the name of {staged}, staged into a folder, is not read", not reads,
                  f"{nf.relative_to(REPO)}: {', '.join(reads)}")

check("processes were read and some stage an input into a folder", seen > 40 and held > 10, f"{seen} {held}")
print(f"{seen} processes, {held} input(s) staged into a folder")
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
