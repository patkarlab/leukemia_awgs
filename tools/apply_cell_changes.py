#!/usr/bin/env python3
"""
apply_cell_changes.py

Change single cells of an asset table by a list that says what each cell held before.

A maintainer's tool, not a pipeline step: it lives in tools/, which is not on the path of
any task. Where whole rows are added or a rule is changed, apply_review_rows.py is the tool;
this one is for a list of corrections of words.

The list is a tab-separated file. Its last three columns are `column`, `before` and `after`;
the columns before them name the row, each by a column of the table of the same name. Every
line is held to the table before anything is written: the script stops when a row is not found
exactly once, when the table has no such column, when a cell does not hold the text `before`,
or when the list changes one cell twice. Only the named cells change; every other byte of the
table stays, comments and line ends included.

  python3 tools/apply_cell_changes.py --table assets/TABLE.tsv --changes CHANGES.tsv [--check]
"""

import argparse
import sys
from pathlib import Path

__version__ = "0.1.0"
TAIL = ["column", "before", "after"]


class ChangeError(Exception):
    """A list that does not fit the table."""


def changed(table, changes):
    """(the new text of the table, the number of cells, the number of rows), from two texts."""
    listed = [line.split("\t") for line in changes.splitlines() if line and not line.startswith("#")]
    if not listed or listed[0][-3:] != TAIL or len(listed[0]) < 4:
        raise ChangeError(f"the list has the columns that name a row, then {', '.join(TAIL)}")
    named = listed[0][:-3]
    lines = table.split("\n")
    head = next((n for n, line in enumerate(lines) if line and not line.startswith("#")), None)
    if head is None:
        raise ChangeError("the table has no header")
    columns = lines[head].split("\t")
    cells = {n: line.split("\t") for n, line in enumerate(lines) if n > head and line and not line.startswith("#")}
    done = set()
    for number, row in enumerate(listed[1:], 2):
        if len(row) != len(listed[0]):
            raise ChangeError(f"line {number} of the list has {len(row)} cells, not {len(listed[0])}")
        key, (column, before, after) = row[:-3], row[-3:]
        absent = [c for c in named + [column] if c not in columns]
        if absent:
            raise ChangeError(f"line {number}: the table has no column {', '.join(absent)}")
        # a row can end before the last columns, where those hold nothing
        width = max(columns.index(c) for c in named + [column]) + 1
        at = [n for n, held in cells.items() if len(held) >= width and all(held[columns.index(c)] == k for c, k in zip(named, key))]
        if len(at) != 1:
            raise ChangeError(f"line {number}: {' '.join(key)} is found {len(at)} times")
        place = (at[0], columns.index(column))
        if place in done:
            raise ChangeError(f"line {number}: {' '.join(key)}, {column} is changed twice")
        if cells[place[0]][place[1]] != before:
            raise ChangeError(f"line {number}: {' '.join(key)}, {column} holds '{cells[place[0]][place[1]]}', not '{before}'")
        done.add(place)
        cells[place[0]][place[1]] = after
    for n in {n for n, _c in done}:
        lines[n] = "\t".join(cells[n])
    return "\n".join(lines), len(done), len({n for n, _c in done})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--changes", required=True, type=Path)
    ap.add_argument("--check", action="store_true", help="Say what would be done and write nothing.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        text, cells, rows = changed(args.table.read_bytes().decode("utf-8"), args.changes.read_text(encoding="utf-8"))
    except ChangeError as exc:
        sys.stderr.write(f"apply_cell_changes: {exc}; nothing is written\n")
        return 1
    if not args.check:
        args.table.write_bytes(text.encode("utf-8"))
    print(f"{args.table}: {cells} cells of {rows} rows {'would change' if args.check else 'changed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
