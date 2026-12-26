#!/usr/bin/env python3
"""
test_copy_number_port_source.py

assets/copy_number_port_source.tsv against the scripts, and against the source
where the pinned checkout is present.

  1. the table: no empty cell, one commit, known values of 'ported'
  2. every ported row names a function of ours whose text names its source
  3. every function of ours that says it is ported has a row
  4. every script that holds a ported function names the table in its header
  5. with the pinned checkout (params.sparsh_multiome_dir, or the environment
     variable SPARSH_MULTIOME_DIR): the checkout holds the commit of the table,
     and the lines of every row lie inside the source function named, read at
     that commit. The pin of the add-on may have moved on since the port: the
     source is read from the history of the checkout, not from its files.
"""
import ast
import os
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TABLE = REPO / "assets" / "copy_number_port_source.tsv"
COLUMNS = ["our_file", "our_function", "source_file", "source_function", "source_lines", "source_commit", "ported",
           "what_changed"]
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


lines = [ln.rstrip("\n") for ln in open(TABLE) if not ln.startswith("#")]
header, body = lines[0].split("\t"), [ln.split("\t") for ln in lines[1:] if ln]
check("columns", header == COLUMNS, str(header))
rows = [dict(zip(COLUMNS, r)) for r in body]
check("no empty cell", all(len(r) == len(COLUMNS) and all(c.strip() for c in r) for r in body))
commits = {r["source_commit"] for r in rows}
check("one commit, written in full", len(commits) == 1 and all(re.fullmatch(r"[0-9a-f]{40}", c) for c in commits), str(commits))
check("known values of 'ported'", {r["ported"] for r in rows} <= {"as written", "changed", "not ported"})
check("lines written as first-last", all(re.fullmatch(r"\d+-\d+", r["source_lines"]) for r in rows))
ported = [r for r in rows if r["ported"] != "not ported"]
left = [r for r in rows if r["ported"] == "not ported"]
check("a row that is not ported names no function of ours",
      all(r["our_file"] == "not ported" and r["our_function"] == "not ported" for r in left))
check("no function of ours is listed twice", len({(r["our_file"], r["our_function"]) for r in ported}) == len(ported))


def functions_of(path: Path) -> dict:
    tree = ast.parse(path.read_text())
    return {n.name: (ast.get_docstring(n) or "") for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}


scripts = sorted((REPO / "bin").glob("copy_number_*.py")) + sorted((REPO / "tools").glob("copy_number_*.py"))
docs = {str(p.relative_to(REPO)): functions_of(p) for p in scripts}

# ---- 2. every ported row
for r in ported:
    name = f"{r['our_file']}::{r['our_function']}"
    doc = docs.get(r["our_file"], {}).get(r["our_function"])
    check(f"{name} exists", doc is not None)
    if doc is None:
        continue
    check(f"{name} says where it is from", "orted from" in doc and r["source_function"] in doc, doc[:120])
    if "evaluation/" in doc:
        check(f"{name} names the source file of its row", r["source_file"] in doc, doc[:120])

# ---- 3. every function that says it is ported
listed = {(r["our_file"], r["our_function"]) for r in ported}
for path, fns in docs.items():
    for fn, doc in fns.items():
        if "orted from" in doc:
            check(f"{path}::{fn} has a row", (path, fn) in listed)

# ---- 4. the headers
for path in sorted({r["our_file"] for r in ported}):
    head = ast.get_docstring(ast.parse((REPO / path).read_text())) or ""
    if path.endswith("copy_number_tables.py"):
        continue                                   # shared helpers; its one ported function names its source
    check(f"{path} names the table in its header", "assets/copy_number_port_source.tsv" in head)

# ---- 5. the pinned checkout
pinned = os.environ.get("SPARSH_MULTIOME_DIR")
if not pinned:
    m = re.search(r"sparsh_multiome_dir\s*=\s*'([^']+)'", (REPO / "nextflow.config").read_text())
    pinned = m.group(1) if m else ""
if pinned and (Path(pinned) / "evaluation").is_dir():
    def git(*words):
        return subprocess.run(["git", "-C", pinned, *words], capture_output=True, text=True,
                              env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    commit = sorted(commits)[0] if commits else ""
    held = git("cat-file", "-t", commit).stdout.strip() == "commit"
    check("the pinned checkout holds the commit of the table", held, commit)
    cache = {}
    for r in rows:
        if r["source_file"] not in cache:
            shown = git("show", f"{commit}:{r['source_file']}") if held else None
            cache[r["source_file"]] = shown.stdout.split("\n") if shown is not None and shown.returncode == 0 else None
        text = cache[r["source_file"]]
        name = f"{r['source_file']}::{r['source_function']} {r['source_lines']}"
        check(f"{r['source_file']} is in the checkout", text is not None)
        if text is None:
            continue
        first, last = (int(v) for v in r["source_lines"].split("-"))
        check(f"{name} starts at the function", text[first - 1].startswith(f"def {r['source_function']}("), text[first - 1][:60])
        nxt = next((k + 1 for k in range(first, len(text)) if re.match(r"(def|class) ", text[k])), len(text) + 1)
        check(f"{name} ends inside it", first < last < nxt, f"next definition at {nxt}")
else:
    print("note: the pinned checkout is not present here; the source lines were not checked")

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
