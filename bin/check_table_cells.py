#!/usr/bin/env python3
"""
check_table_cells.py

Test on a delivered table: no cell may be empty, and every row must have as
many cells as the header. Reads a plain or a gzip/bgzip-compressed TSV; lines
that start with '#' are notes and are not rows. Exit 1 with the columns and
the number of offending rows when the test fails.

Nothing about the content of the table is known to this script.
"""
import argparse
import gzip
import sys
from pathlib import Path

__version__ = "0.1.0"


def open_table(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    head = None
    empty = {}
    ragged = rows = 0
    with open_table(args.table) as fh:
        for line in fh:
            if head is None and line.startswith("#"):
                continue
            cells = line.rstrip("\n").split("\t")
            if head is None:
                head = cells
                if any(not c.strip() for c in head):
                    sys.stderr.write(f"check_table_cells: {args.table}: a column has no name\n")
                    return 1
                continue
            rows += 1
            if len(cells) != len(head):
                ragged += 1
                continue
            for name, cell in zip(head, cells):
                if not cell.strip():
                    empty[name] = empty.get(name, 0) + 1
    if head is None:
        sys.stderr.write(f"check_table_cells: {args.table}: no header line\n")
        return 1
    if ragged or empty:
        sys.stderr.write(f"check_table_cells: {args.table}: {ragged} row(s) with a wrong number of cells; "
                         f"empty cells in {len(empty)} column(s)\n")
        for name, n in sorted(empty.items(), key=lambda x: -x[1]):
            sys.stderr.write(f"  {name}\t{n} row(s)\n")
        return 1
    sys.stderr.write(f"check_table_cells: {args.table}: {rows} rows, {len(head)} columns, no empty cell\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
