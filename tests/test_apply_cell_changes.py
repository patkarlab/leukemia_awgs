#!/usr/bin/env python3
"""
test_apply_cell_changes.py

The tool that changes single cells of an asset table (tools/apply_cell_changes.py), on made-up
tables: only the named cells change and every other byte stays; it stops, and writes nothing,
where a row is not found once, a cell holds another text, a column is not there, or a cell is
named twice.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / "tools" / "apply_cell_changes.py"
TABLE = "# a note\tof two cells\na\tb\tname\tpaper\n\nX\tY\tone\tP1\nX\tZ\ttwo\t\nY\tX\tthree\tP1\nW\tW\tfour\tP4\nW\tW\tfive\tP5\nS\tT\tshort"
HEAD = "a\tb\tcolumn\tbefore\tafter\n"
passed = failed = 0


def check(label, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
        print(f"FAIL: {label} {detail}")


def run(changes, *more, table=TABLE):
    folder = Path(tempfile.mkdtemp(prefix="cell_changes_"))
    (folder / "t.tsv").write_bytes(table.encode("utf-8"))
    (folder / "c.tsv").write_text(changes, encoding="utf-8")
    done = subprocess.run([sys.executable, str(TOOL), "--table", str(folder / "t.tsv"), "--changes", str(folder / "c.tsv"), *more],
                          capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr, (folder / "t.tsv").read_bytes().decode("utf-8")


good = HEAD + "X\tY\tpaper\tP1\tP2 (Boško)\nX\tY\tname\tone\teins\nX\tZ\tpaper\t\tP3\n"
code, said, text = run(good)
check("the named cells change and every other byte stays", code == 0 and text ==
      TABLE.replace("X\tY\tone\tP1", "X\tY\teins\tP2 (Boško)").replace("two\t\n", "two\tP3\n"), said)
check("it says how many", "3 cells of 2 rows changed" in said, said)
code, said, text = run(good, "--check")
check("--check writes nothing", code == 0 and text == TABLE and "would change" in said, said)
code, said, text = run(HEAD + "S\tT\tname\tshort\tkurz\n")
check("a row that ends early keeps its number of cells", code == 0 and text == TABLE.replace("S\tT\tshort", "S\tT\tkurz"), said)
for label, line, words in (
        ("a cell the row does not reach", "S\tT\tpaper\t\tP2\n", "found 0 times"),
        ("a row that is not there", "Q\tY\tpaper\tP1\tP2\n", "found 0 times"),
        ("a row that is there twice", "W\tW\tpaper\tP4\tP2\n", "found 2 times"),
        ("a cell with another text", "X\tY\tpaper\tP9\tP2\n", "holds 'P1', not 'P9'"),
        ("a column the table does not have", "X\tY\tyear\tP1\tP2\n", "no column year"),
        ("a cell named twice", "X\tY\tpaper\tP1\tP2\nX\tY\tpaper\tP2\tP3\n", "changed twice"),
        ("a line with too few cells", "X\tY\tpaper\tP1\n", "4 cells")):
    code, said, text = run(HEAD + "Y\tX\tname\tthree\tdrei\n" + line)
    check(f"{label}: it stops and writes nothing", code == 1 and words in said and text == TABLE, said)
code, said, text = run("a\tb\tcolumn\tfrom\tto\n")
check("a list with other columns is refused", code == 1 and text == TABLE, said)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
