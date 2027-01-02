#!/usr/bin/env python3
"""
The stub run needs nothing outside the repository.

A parameter of nextflow.config that names a path of the laboratory's server,
and that the workflow opens itself (file(...), at launch), must be set in the
stub profile to a path inside the repository, and what it names must be
there. Without this a stub run passes on the server, where the path exists,
and stops anywhere else.

Usage: python3 tests/test_stub_profile_paths.py
"""

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SERVER_PATH = re.compile(r"""^\s+(\w+)\s*=\s*['"]((?:/|\$\{params\.root_)[^'"]+)['"]""", re.M)
STUB_LINE = re.compile(r"""^\s+params\.(\w+)\s*=\s*"\$\{projectDir\}/([^"]+)"\s*$""", re.M)


def split_config(text):
    """The text before the stub profile, and the body of the stub profile."""
    head, _, rest = text.partition("\n    stub {\n")
    body, end, _ = rest.partition("\n    }\n")
    if not end:
        raise ValueError("nextflow.config has no stub profile of the known form")
    return head, body


def opened_by(code):
    """The parameters a file(...) call opens, with what follows the name in the
    path. A call that only asks whether the file is there, or for its folder,
    opens nothing."""
    found = {}
    for name, rest in re.findall(r"""file\(\s*params\.(\w+)\b()(?!\s*\)\.(?:exists|parent)\b)""", code) + \
            re.findall(r"""file\(\s*"\$\{params\.(\w+)\}([^"]*)\"""", code):
        found.setdefault(name, set()).add(rest)
    for name in re.findall(r"""checkedFolder\(\s*params\.(\w+)\b""", code):       # a folder, read by its list of checksums
        found.setdefault(name, set()).add("/MD5SUMS.txt")
    return found


def problems(config, code, listed, exists):
    """One line for each parameter that would reach outside the repository."""
    head, body = split_config(config)
    server = {name for name, _ in SERVER_PATH.findall(head)}
    stub = dict(STUB_LINE.findall(body))
    out = []
    for name, rests in sorted(opened_by(code).items()):
        if name not in server:
            continue
        if name not in stub:
            out.append(f"{name}: a path of the server, not set in the stub profile")
            continue
        for rest in sorted(rests):
            names = [rest] if "${" not in rest else ["/" + entry for entry in listed]
            out += [f"{name}: {stub[name]}{end} is not in the repository"
                    for end in names if not exists(stub[name] + end)]
    return out


def main():
    config = (REPO / "nextflow.config").read_text()
    code = "\n".join(path.read_text() for folder in ("workflows", "subworkflows", "modules")
                     for path in sorted((REPO / folder).rglob("*.nf")))
    code += (REPO / "main.nf").read_text()
    table = [line.split("\t")[0] for line in (REPO / "assets/annovar_files.tsv").read_text().splitlines()
             if line and not line.startswith("#")][1:]
    there = lambda path: (REPO / path).exists()
    failed = 0

    def check(what, right):
        nonlocal failed
        failed += not right
        print(("ok    " if right else "FAIL  ") + what)

    found = problems(config, code, table, there)
    for line in found:
        print("      " + line)
    check("every file the workflow opens is in the repository under the stub profile", not found)

    # The test sees what it is for: a line taken out of the profile, and a
    # stand-in that is missing.
    lines = [line for line in split_config(config)[1].splitlines() if "tests/refs/server/" in line]
    check("the stub profile sets stand-ins for files of the server", bool(lines))
    for line in lines:
        name = line.split("=")[0].split(".")[1].strip()
        check(f"without {name} in the profile the test fails",
              any(text.startswith(name + ":") for text in problems(config.replace(line + "\n", ""), code, table, there)))
    check("a listed file without its stand-in is found",
          bool(problems(config, code, table + ["not_there"], there)))
    print("FAILED" if failed else "all checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
