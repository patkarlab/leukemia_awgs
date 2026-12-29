#!/usr/bin/env python3
"""
check_retired_names.py

Gate: fails when a table carries an allele name that is retired.

  bin/check_retired_names.py --table <table.tsv> --retired <retired.tsv> \\
      --entry-column entry --columns diplotype,phenotype

The retired table gives, per entry, a name that may not appear (columns
entry, retired, current). A row of the table is searched when its entry
column equals the entry; in it, each column of --columns is searched for the
name as a whole allele name: not followed by a letter, a digit, or a point
and a digit, and not preceded by a letter or digit. So a retired "*1A" is
found in "*1A/*5" and not in "*1/*5", and a retired "*2" is not found in
"*20" or "*2.001".

Exit 0 when nothing is found, 1 with one line per finding otherwise, 2 when
the table lacks a column that was named.

No gene and no allele is named in this script.
"""
import argparse
import csv
import gzip
import re
import sys
from pathlib import Path

__version__ = "0.1.0"


def read_table(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt", newline="") as fh:
        lines = [ln for ln in fh if not ln.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def pattern(name):
    return re.compile(r"(?<![0-9A-Za-z])" + re.escape(name) + r"(?![0-9A-Za-z])(?!\.[0-9])")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--retired", required=True, type=Path)
    ap.add_argument("--entry-column", required=True)
    ap.add_argument("--columns", required=True, help="columns to search, comma-separated")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    retired = read_table(args.retired)
    for need in ("entry", "retired", "current"):
        if retired and need not in retired[0]:
            sys.stderr.write(f"check_retired_names: {args.retired}: column '{need}' missing\n")
            return 2
    rows = read_table(args.table)
    columns = [c for c in args.columns.split(",") if c]
    if rows:
        missing = [c for c in [args.entry_column] + columns if c not in rows[0]]
        if missing:
            sys.stderr.write(f"check_retired_names: {args.table}: column(s) missing: {', '.join(missing)}\n")
            return 2
    found = []
    for rule in retired:
        pat = pattern(rule["retired"])
        for i, row in enumerate(rows, 1):
            if row[args.entry_column] != rule["entry"]:
                continue
            for c in columns:
                if pat.search(row[c] or ""):
                    found.append(f"row {i}, {rule['entry']}, column {c}: retired name {rule['retired']} "
                                 f"(current: {rule['current']}) in '{row[c]}'")
    for line in found:
        sys.stderr.write(f"check_retired_names: {line}\n")
    if found:
        return 1
    sys.stderr.write(f"check_retired_names: {len(rows)} rows, {len(retired)} retired names, none found\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
