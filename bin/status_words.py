#!/usr/bin/env python3
"""
status_words.py

Adds words to one column of a status table of one row, after what stands there:
what a later step knows of how the tool was run. The words are the cell of a
column of another table of one row, between two texts given on the command line.
Every other cell stays as it was.

  status_words.py --status STATUS.tsv --column tool_options \\
      --table READS.tsv --words statement --before "the tool was given only the " --out OUT.tsv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

__version__ = "0.1.0"


def one_row(path, column) -> tuple:
    """(header, cells) of a table of one row that has the column."""
    lines = [line.split("\t") for line in Path(path).read_text().splitlines() if line.strip() and not line.startswith("#")]
    if len(lines) != 2 or len(lines[0]) != len(lines[1]):
        raise ValueError(f"{path}: a table of one row is read, not of {len(lines) - 1}")
    if column not in lines[0]:
        raise ValueError(f"{path}: no column {column}")
    return lines[0], lines[1]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--status", required=True, type=Path)
    ap.add_argument("--column", required=True)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--words", required=True, help="the column of --table that holds the words")
    ap.add_argument("--before", default="")
    ap.add_argument("--after", default="")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        header, cells = one_row(args.status, args.column)
        names, said = one_row(args.table, args.words)
    except (OSError, ValueError) as exc:
        sys.stderr.write(f"status_words: {exc}\n")
        return 1
    at = header.index(args.column)
    words = f"{args.before}{said[names.index(args.words)]}{args.after}"
    cells[at] = words if cells[at] in ("", "none") else f"{cells[at]}; {words}"
    args.out.write_text("\t".join(header) + "\n" + "\t".join(cells) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
