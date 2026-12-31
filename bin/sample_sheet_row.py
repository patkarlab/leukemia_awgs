#!/usr/bin/env python3
"""
sample_sheet_row.py

The row of the sample sheet of one case, as a table the report shows: one
line per column of the sheet, with its label, what the sheet states and what
the pipeline does with it. The columns, their labels and what is said of them
are rows of assets/sample_sheet_columns.tsv; a column of that table that the
step is told nothing of reads "not stated", or, where its cell `shown` is
"when stated", is left out: a choice that most samples do not make.

A stated value of the sample (its blast percentage, its age) reaches the step
through its environment (--stated-env COLUMN=VARIABLE): it is on no command
line, and no message of this script repeats one. "." in the environment
stands for a value that was not stated.

The input of the sample is a path of the server and is not in the table.

Usage
-----
  sample_sheet_row.py --case ID --columns assets/sample_sheet_columns.tsv \\
      --value panel=PANEL [--value COLUMN=VALUE ...] \\
      [--stated-env COLUMN=VARIABLE ...] --out ID.sample_sheet.tsv
"""

import argparse
import os
import sys
from pathlib import Path

__version__ = "0.2.0"

COLUMNS = ("column", "label", "shown", "about")
SHOWN = ("always", "when stated")
OUT_COLUMNS = ("item", "column", "value", "about")
NOT_STATED = "not stated"


class SheetError(Exception):
    pass


def read_columns(path) -> list:
    with open(path) as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if ln.strip() and not ln.startswith("#")]
    if not rows or tuple(rows[0]) != COLUMNS or any(len(r) != len(COLUMNS) or not all(c.strip() for c in r) for r in rows):
        raise SheetError(f"{path}: the columns are {', '.join(COLUMNS)}, and no cell is empty")
    names = [r[0] for r in rows[1:]]
    if len(set(names)) != len(names):
        raise SheetError(f"{path}: a column is there twice")
    if [r for r in rows[1:] if r[2] not in SHOWN]:
        raise SheetError(f"{path}: shown is {' or '.join(SHOWN)}")
    return rows[1:]


def pairs(items, what) -> dict:
    out = {}
    for item in items:
        name, equals, value = item.partition("=")
        if not equals or not name or name in out:
            raise SheetError(f"{what}: COLUMN=..., each column once")
        out[name] = value
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--case", required=True)
    ap.add_argument("--columns", required=True, type=Path)
    ap.add_argument("--value", action="append", default=[], metavar="COLUMN=VALUE")
    ap.add_argument("--stated-env", action="append", default=[], metavar="COLUMN=VARIABLE")
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        columns = read_columns(args.columns)
        values = pairs(args.value, "--value")
        for name, variable in pairs(args.stated_env, "--stated-env").items():
            if name in values:
                raise SheetError(f"{name} is given twice")
            if variable not in os.environ:
                raise SheetError(f"--stated-env {name}: the environment has no {variable}")
            values[name] = os.environ[variable]
        unknown = sorted(set(values) - {row[0] for row in columns})
        if unknown:
            raise SheetError(f"{args.columns.name} has no column {', '.join(unknown)}")
        stated = 0
        with open(args.out, "w") as out:
            out.write(f"# sample_sheet_row.py {__version__}; what the sample sheet states of the case; the input of the "
                      f"sample is a path of the server and is not here\n")
            out.write("\t".join(OUT_COLUMNS) + "\n")
            for name, label, shown, about in columns:
                value = " ".join(values.get(name, "").split())
                value = NOT_STATED if value in ("", ".", "null") else value
                stated += value != NOT_STATED
                if value == NOT_STATED and shown != "always":
                    continue
                out.write("\t".join((label, name, value, about)) + "\n")
    except (SheetError, OSError) as exc:
        sys.stderr.write(f"sample_sheet_row.py: {exc}\n")
        return 1
    sys.stderr.write(f"sample_sheet_row.py: {stated} of {len(columns)} columns of the sheet are stated\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
