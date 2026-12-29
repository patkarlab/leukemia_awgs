#!/usr/bin/env python3
"""
test_apply_review_rows.py

tools/apply_review_rows.py on constructed tables. Every symbol here is
made up; no asset table of the repository is read or written.

    python3 tests/test_apply_review_rows.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / "tools" / "apply_review_rows.py"
PASSED = 0


def check(cond, what):
    global PASSED
    if not cond:
        print(f"FAIL: {what}")
        sys.exit(1)
    PASSED += 1


PAIRS = ("# a comment line\n"
         "first\tsecond\tname\ttier\tnotes\n"
         "GENEA\tGENEB\tt(1;2)\tdefining\tkept\n"
         "GENEA\tGENEC\tt(1;3)\temerging\n"
         "GENED\tGENEE\tt(4;5)\tdefining\told note\n")
SITES = "site\tclass\nGENEA\tfirst_class\n"
HEAD = ("# review\nid\tnote\tapply_table\tapply_action\tapply_key\tapply_set"
        "\tmark\n")


def run(review_rows, extra=(), pairs=PAIRS, sites=SITES):
    d = Path(tempfile.mkdtemp())
    (d / "pairs.tsv").write_text(pairs)
    (d / "sites.tsv").write_text(sites)
    (d / "review.tsv").write_text(HEAD + review_rows)
    cmd = [sys.executable, str(TOOL), "--review", str(d / "review.tsv"),
           "--table", f"pairs={d / 'pairs.tsv'}",
           "--table", f"sites={d / 'sites.tsv'}", *extra]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p, d


ADD = ("R1\tx\tpairs\tadd\tfirst=GENEA | second=GENEF\t"
       "name=t(1;6) | tier=emerging\taccept\n")

# 1. add: beside the rows that share the first key value, mark set
p, d = run(ADD, ["--no-gate"])
check(p.returncode == 0, "add exits 0")
rows = (d / "pairs.tsv").read_text().split("\n")
check(rows[4] == "GENEA\tGENEF\tt(1;6)\temerging\t", "added row, placed, at the usual width")
check(rows[0] == "# a comment line" and rows[5].startswith("GENED"),
      "comment and other rows untouched")
check((d / "review.tsv").read_text().rstrip("\n").endswith("\tapplied"),
      "mark becomes applied")

# 2. running again changes nothing
before = (d / "pairs.tsv").read_text()
p2 = subprocess.run([sys.executable, str(TOOL), "--review", str(d / "review.tsv"),
                     "--table", f"pairs={d / 'pairs.tsv'}", "--no-gate"],
                    capture_output=True, text=True)
check(p2.returncode == 0 and "nothing to do" in p2.stdout, "second run: nothing to do")
check((d / "pairs.tsv").read_text() == before, "second run writes nothing")

# 3. --check writes nothing
p, d = run(ADD, ["--check"])
check(p.returncode == 0 and "would: R1: added" in p.stdout, "--check says what it would do")
check((d / "pairs.tsv").read_text() == PAIRS, "--check leaves the table")
check("\taccept\n" in (d / "review.tsv").read_text(), "--check leaves the mark")

# 4. change and delete; rows not marked accept are skipped
p, d = run("R2\tx\tpairs\tchange\tfirst=GENED | second=GENEE\ttier=review | notes=new note\taccept\n"
           "R3\tx\tpairs\tdelete\tfirst=GENEA | second=GENEC\t\taccept\n"
           "R4\tx\tpairs\tdelete\tfirst=GENEA | second=GENEB\t\thold\n"
           "R5\tx\tsites\tadd\tsite=GENEZ\tclass=second_class\taccept\n"
           "R6\told history row\t\t\t\t\tapplied\n", ["--no-gate"])
check(p.returncode == 0, "change, delete, add in one run")
t = (d / "pairs.tsv").read_text()
check("GENED\tGENEE\tt(4;5)\treview\tnew note\n" in t, "change sets the columns")
check("GENEC" not in t, "delete removes the row")
check("GENEA\tGENEB\tt(1;2)\tdefining\tkept\n" in t, "a held row is not applied")
check((d / "sites.tsv").read_text() == SITES + "GENEZ\tsecond_class\n", "second table")
marks = [l.split("\t")[-1] for l in (d / "review.tsv").read_text().split("\n")[2:] if l]
check(marks == ["applied", "applied", "hold", "applied", "applied"], "marks after the run")

# 5. failures write nothing
BAD = {
    "unknown column": "R\tx\tpairs\tchange\tfirst=GENEA | second=GENEB\tcolour=red\taccept\n",
    "key matches no row": "R\tx\tpairs\tchange\tfirst=GENEQ\ttier=review\taccept\n",
    "key matches two rows": "R\tx\tpairs\tdelete\tfirst=GENEA\t\taccept\n",
    "add over other values": "R\tx\tpairs\tadd\tfirst=GENEA | second=GENEB\ttier=emerging\taccept\n",
    "unknown table": "R\tx\tother\tadd\tfirst=GENEA\t\taccept\n",
    "unknown action": "R\tx\tpairs\tmerge\tfirst=GENEA\t\taccept\n",
    "empty key": "R\tx\tpairs\tadd\t\ttier=review\taccept\n",
}
for what, row in BAD.items():
    # a good row first: it must not be written either
    p, d = run(ADD + row, ["--no-gate"])
    check(p.returncode == 1 and "Nothing was written" in p.stderr, f"{what}: exit 1")
    check((d / "pairs.tsv").read_text() == PAIRS, f"{what}: table untouched")
    check("applied" not in (d / "review.tsv").read_text(), f"{what}: marks untouched")

# 6. an add that is already there is not an error
p, d = run("R\tx\tpairs\tadd\tfirst=GENEA | second=GENEB\ttier=defining\taccept\n", ["--no-gate"])
check(p.returncode == 0 and "already has" in p.stdout, "identical add: already there")
check((d / "pairs.tsv").read_text() == PAIRS, "identical add writes no row")

# 7. a failing gate puts every file back
d0 = Path(tempfile.mkdtemp())
(d0 / "fail.sh").write_text("exit 1\n")
(d0 / "pass.sh").write_text("exit 0\n")
p, d = run(ADD, ["--gate-script", str(d0 / "fail.sh")])
check(p.returncode == 1 and "put back" in p.stderr, "failing gate: exit 1")
check((d / "pairs.tsv").read_text() == PAIRS, "failing gate: table restored")
check((d / "review.tsv").read_text() == HEAD + ADD, "failing gate: review table restored")
p, d = run(ADD, ["--gate-script", str(d0 / "pass.sh")])
check(p.returncode == 0 and "GENEF" in (d / "pairs.tsv").read_text(), "passing gate: applied")

print(f"all {PASSED} checks passed")
