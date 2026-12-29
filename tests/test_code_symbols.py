#!/usr/bin/env python3
"""
test_code_symbols.py

bin/check_code_symbols.py on constructed files. Every symbol and label
here is made up; the repository's own code is not read.

    python3 tests/test_code_symbols.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "bin" / "check_code_symbols.py"
PASSED = 0


def check(cond, what):
    global PASSED
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)
    PASSED += 1


def tree(files):
    d = Path(tempfile.mkdtemp())
    for rel, text in files.items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    (d / "genes.bed").write_text("chr1\t10\t20\tGENEA\nchr1\t30\t40\tGENEB,GENEC\n")
    (d / "table.tsv").write_text("# c\nfirst\tscope\nGENED\tWIDE\n")
    (d / "patterns.tsv").write_text(
        "kind\tpattern\tmeaning\n"
        "sample_label\t\\bRUN[0-9]{2}\\b\ta run label\n"
        "case_description\t(?i)\\bknown positive\\b\ta case\n"
        "not_a_symbol\tGENEC\tnot a gene\n")
    return d


def run(d, exceptions=None, labels_only=True):
    cmd = [sys.executable, str(TOOL), "--base", str(d), "--code", str(d / "code"),
           "--gene-bed", str(d / "genes.bed"), "--gene-table", f"{d / 'table.tsv'}:first",
           "--patterns", str(d / "patterns.tsv"), "--out", str(d / "hits.tsv")]
    if labels_only and (d / "checks").is_dir():
        cmd += ["--labels-only", str(d / "checks")]
    if exceptions is not None:
        (d / "exceptions.tsv").write_text(exceptions)
        cmd += ["--exceptions", str(d / "exceptions.tsv")]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p


HEAD = "file\tsymbol\tclass\tphase\treason\n"

# 1. clean code passes; comments and docstrings may name a gene
d = tree({"code/a.py": '"""Docstring about GENEA."""\n# GENEB in a comment\nx = load(table)\n',
          "code/m.nf": "// GENEA explained in general terms\nprocess P { }\n"})
p = run(d)
check(p.returncode == 0 and " 0 open;" in p.stdout, "genes in comments only: passes")

# 2. a gene in code fails, with file and line
d = tree({"code/a.py": 'x = 1\nif gene == "GENEA":\n    pass\n',
          "code/m.nf": 'def g = "GENED"\n'})
p = run(d)
check(p.returncode == 1, "gene in code: exit 1")
check("OPEN\tcode/a.py:2\tgene_symbol\tGENEA" in p.stdout, "python hit named with its line")
check("OPEN\tcode/m.nf:1\tgene_symbol\tGENED" in p.stdout, "symbol of a table column found")

# 3. word boundaries, hyphenated forms, and tokens that are not symbols
d = tree({"code/a.py": 'a = "GENEAX"\nb = "XGENEA"\nc = "GENEC"\nd = "GENEB-like"\n'})
p = run(d)
check("GENEAX" not in p.stdout and "XGENEA" not in p.stdout, "no hit inside a longer word")
check("\tGENEC\t" not in p.stdout, "not_a_symbol is not looked for")
check("code/a.py:4\tgene_symbol\tGENEB" in p.stdout, "a hyphenated form is a hit")

# 4. labels and case wording: found in comments too, and in labels-only dirs
d = tree({"code/a.py": "# seen on RUN07\nx = 1\n",
          "code/b.py": '"""The known positive must stay."""\n',
          "checks/t.py": 'g = "GENEA"\n# as in RUN12\n'})
p = run(d)
check("code/a.py:1\tsample_label" in p.stdout, "sample label in a comment")
check("code/b.py:1\tcase_description" in p.stdout, "case wording in a docstring")
check("checks/t.py:2\tsample_label" in p.stdout, "sample label in a labels-only directory")
check("checks/t.py:1" not in p.stdout, "gene symbol allowed in a labels-only directory")

# 5. markdown, fixtures and backups
d = tree({"code/notes.md": "GENEA is discussed here\n",
          "code/fixtures/rows.tsv": "GENEA\tGENEB\n",
          "code/old.py.bak": 'x = "GENEA"\n'})
p = run(d)
check(p.returncode == 0, "markdown, fixtures and backups: no gene hit")

# 6. exceptions: keyed by file and symbol, cover every line of that pair
d = tree({"code/a.py": 'x = "GENEA"\ny = "GENEA"\nz = "GENEB"\n'})
exc = "# ceiling: 2\n" + HEAD + "code/a.py\tGENEA\tdisplay_text\tlater\tan example\n"
p = run(d, exc)
check(p.returncode == 1 and "code/a.py:3\tgene_symbol\tGENEB" in p.stdout
      and "GENEA" not in p.stdout.split("symbols;")[0].replace("lower", ""),
      "one entry accepts both lines; the other symbol stays open")
exc2 = exc + "code/a.py\tGENEB\tasset_biology\tnext\tto be moved\n"
p = run(d, exc2)
check(p.returncode == 0 and "2 open exception(s) (ceiling 2)" in p.stdout,
      "all accepted: passes and prints the count")

# 7. the count may only go down
p = run(d, exc2.replace("ceiling: 2", "ceiling: 1"))
check(p.returncode == 1 and "TOO MANY EXCEPTIONS" in p.stdout, "more entries than the ceiling: fails")
p = run(d, exc2.replace("ceiling: 2", "ceiling: 5"))
check(p.returncode == 0 and "lower the ceiling to 2" in p.stdout, "fewer than the ceiling: says to lower it")

# 8. an entry that matches no hit must be removed
p = run(d, exc2 + "code/a.py\tGENED\tdisplay_text\tlater\tgone\n")
check(p.returncode == 1 and "UNUSED EXCEPTION\tcode/a.py\tGENED" in p.stdout, "unused entry fails")

# 9. an entry without phase or reason is refused
p = run(d, HEAD + "code/a.py\tGENEA\tdisplay_text\t\tan example\n")
check(p.returncode != 0 and "has no phase" in (p.stderr + p.stdout), "entry without a phase is refused")

# 10. the table of hits
rows = (d / "hits.tsv").read_text().split("\n")
check(rows[0].split("\t")[:5] == ["file", "line", "kind", "symbol", "status"], "hit table header")

print(f"all {PASSED} checks passed")
