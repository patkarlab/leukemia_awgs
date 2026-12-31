#!/usr/bin/env python3
"""
test_panel_report_tables.py

Tests bin/panel_report_tables.py, which lays the tables of the report a panel has as its own in
the place of the shared ones. All tables are made up.

  1. a whole table stands for the shared one, under the shared name
  2. the shared file itself is not written to, whether a link or a row is replaced
  3. rows of a panel stand for the rows of the same name; the others, their order and the
     comment lines stay
  4. nothing given: the folder stays as it is
  5. refused, with the folder unchanged: a table the folder does not have, a table that lacks a
     column, other columns or an unknown or doubled row in a table of rows, one table given twice,
     a file that is not there
  6. the rows the repository itself keeps for a panel fit the shared table
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import panel_blocks

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "bin" / "panel_report_tables.py"
passed = failed = 0


def check(name, condition, detail=""):
    global passed, failed
    if condition:
        passed += 1
    else:
        failed += 1
        print(f"FAIL  {name}  {detail}")


SHARED = {"one.tsv": "# a note\n\nname\twording\na\tfirst\nb\tsecond\nc\tthird\n",
          "two.tsv": "name\tvalue\nx\t1\n"}


def made(tmp, tag):
    """A folder of links to shared files, as a step stages it."""
    source, folder = tmp / f"{tag}_shared", tmp / f"{tag}_staged"
    source.mkdir()
    folder.mkdir()
    for name, text in SHARED.items():
        (source / name).write_text(text)
        (folder / name).symlink_to(source / name)
    return source, folder


def run(folder, *given):
    return subprocess.run([sys.executable, str(SCRIPT), "--folder", str(folder),
                           *[part for one in given for part in ("--own", one)]], capture_output=True, text=True)


def texts(folder):
    return {p.name: p.read_text() for p in folder.iterdir()}


with tempfile.TemporaryDirectory() as name:
    tmp = Path(name)
    own = tmp / "panel_two.tsv"
    own.write_text("# of the panel\nname\tvalue\tremark\ny\t2\tnew\n")
    rows = tmp / "panel_rows.tsv"
    rows.write_text("# of the panel\nname\twording\nb\tanother\n")

    source, folder = made(tmp, "whole")
    p = run(folder, f"two.tsv={own}")
    check("1 the table of the panel stands under the shared name",
          p.returncode == 0 and (folder / "two.tsv").read_text() == own.read_text(), p.stderr)
    check("1 the other table is untouched", (folder / "one.tsv").read_text() == SHARED["one.tsv"])
    check("2 the shared file is as it was", texts(source) == SHARED)

    source, folder = made(tmp, "rows")
    p = run(folder, f"one.tsv:rows={rows}")
    check("3 the row of the panel stands for the row of the same name, all else stays",
          p.returncode == 0 and (folder / "one.tsv").read_text()
          == "# a note\n\nname\twording\na\tfirst\nb\tanother\nc\tthird\n", p.stderr)
    check("2 the shared file is as it was, though a row was replaced", texts(source) == SHARED)

    source, folder = made(tmp, "none")
    check("4 nothing given: nothing changes", run(folder).returncode == 0 and texts(folder) == SHARED)

    bad = {"unknown": "name\twording\nz\tnew\n", "twice": "name\twording\na\t1\na\t2\n",
           "columns": "name\ttext\na\t1\n", "short": "name\twording\na\n", "lacking": "name\tremark\nx\t1\n"}
    for tag, text in bad.items():
        (tmp / f"{tag}.tsv").write_text(text)
    for tag, given in [("a table the folder does not have", [f"three.tsv={own}"]),
                       ("a table that lacks a column", [f"two.tsv={tmp / 'lacking.tsv'}"]),
                       ("a table of rows with other columns", [f"one.tsv:rows={tmp / 'columns.tsv'}"]),
                       ("a row that stands for none", [f"one.tsv:rows={tmp / 'unknown.tsv'}"]),
                       ("a row given twice", [f"one.tsv:rows={tmp / 'twice.tsv'}"]),
                       ("a row that is too short", [f"one.tsv:rows={tmp / 'short.tsv'}"]),
                       ("a file that is not there", [f"two.tsv={tmp / 'absent.tsv'}"]),
                       ("a path in the place of a name", [f"../two.tsv={own}"])]:
        source, folder = made(tmp, "bad" + str(abs(hash(tag))))
        p = run(folder, *given)
        check(f"5 refused: {tag}", p.returncode == 1 and "ERROR" in p.stderr and texts(folder) == SHARED,
              f"exit {p.returncode} {p.stderr}")
    source, folder = made(tmp, "again")
    p = run(folder, f"two.tsv={own}", f"two.tsv={own}")
    check("5 refused: one table given twice", p.returncode == 1 and "twice" in p.stderr, p.stderr)

    # ---- 6: the rows the repository keeps
    kept = [(panel, panel_blocks.path(panel, "report_texts")) for panel in panel_blocks.having("report_texts")]
    kept = [(panel, path) for panel, path in kept if REPO in path.parents]
    for panel, path in kept:
        folder = tmp / f"real_{panel}"
        folder.mkdir()
        shared = REPO / "assets" / "report_texts.tsv"
        (folder / shared.name).symlink_to(shared)
        p = run(folder, f"{shared.name}:rows={path}")
        before, after = shared.read_text().splitlines(), (folder / shared.name).read_text().splitlines()
        changed = [new for old, new in zip(before, after) if old != new]
        said = [line for line in path.read_text().splitlines() if not line.startswith("#")][1:]
        check(f"6 the rows of {panel} fit the shared table, and only they change",
              p.returncode == 0 and len(before) == len(after) and sorted(changed) == sorted(said), p.stderr)

print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
