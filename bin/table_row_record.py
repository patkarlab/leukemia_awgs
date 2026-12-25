#!/usr/bin/env python3
"""
table_row_record.py

One row of a delimited table as a record that a later step can read.

A tool that writes its result as one row of a table (a row per sample, of
which a step of this pipeline has one) is read here once, and the row is
written in the two forms the pipeline's own steps take:

  --json   a record: {"row": {column: cell, ...},
                      "check": {"passed": true | false, "message": text},
                      "also": {name: the content of another JSON file}}
  --tsv    the row as a tab-separated table of one row; a cell that is
           empty reads "." so that no cell is empty

The row: the one named by --row COLUMN=VALUE (letter case of the value is
not compared), or the only row of the table when --row is not given. A table
with no such row, or with more than one, stops the script.

The check is the tool's own verdict on the row, read from a column the tool
uses to say what is wrong: the row passed when the cell of
--passed-when-empty is empty, and the text of the cell is the message
otherwise. --passed-message gives the message of a row that passed; a name
in braces is replaced by the cell of that column, and a number format may
follow the name ("{share:.1f}").

--drop leaves columns out of both forms (a path of the machine that wrote
the table, for example). Which table, which columns and which words are all
given on the command line: nothing about a tool is written in this script.
"""
import argparse
import csv
import json
import string
import sys
from pathlib import Path

__version__ = "0.1.0"


def number_or_text(cell):
    try:
        return int(cell)
    except ValueError:
        try:
            return float(cell)
        except ValueError:
            return cell


def fill(template, row):
    """The template with each {column} or {column:format} replaced by the cell of the column."""
    out = []
    for text, name, spec, _ in string.Formatter().parse(template):
        out.append(text)
        if name is None:
            continue
        if name not in row:
            raise SystemExit(f"table_row_record: --passed-message names the column {name}, which the table has not")
        value = number_or_text(row[name]) if spec else row[name]
        try:
            out.append(format(value, spec or ""))
        except (TypeError, ValueError):
            raise SystemExit(f"table_row_record: the cell of {name} ({row[name]!r}) cannot be written as {{:{spec}}}")
    return "".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--delimiter", choices=["comma", "tab"], default=None,
                    help="default: comma for a name ending in .csv, tab otherwise")
    ap.add_argument("--row", default=None, metavar="COLUMN=VALUE", help="the row to take (default: the only row)")
    ap.add_argument("--drop", nargs="*", default=[], metavar="COLUMN", help="columns left out")
    ap.add_argument("--passed-when-empty", default=None, metavar="COLUMN",
                    help="the tool's verdict: the row passed when this cell is empty")
    ap.add_argument("--passed-message", default=None, help="message of a row that passed; {column} is its cell")
    ap.add_argument("--also", action="append", default=[], metavar="NAME=FILE",
                    help="another JSON file, written under also.NAME")
    ap.add_argument("--json", type=Path, default=None)
    ap.add_argument("--tsv", type=Path, default=None)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if args.json is None and args.tsv is None:
        ap.error("one of --json and --tsv is needed")

    delimiter = {"comma": ",", "tab": "\t", None: "," if args.table.name.endswith(".csv") else "\t"}[args.delimiter]
    try:
        with open(args.table, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh, delimiter=delimiter))
    except OSError as exc:
        sys.exit(f"table_row_record: {args.table} cannot be read: {exc}")
    rows = [r for r in rows if any(cell.strip() for cell in r)]
    if not rows:
        sys.exit(f"table_row_record: {args.table} is empty")
    header = [h.strip() for h in rows[0]]
    if len(set(header)) != len(header) or "" in header:
        sys.exit(f"table_row_record: {args.table}: a column has no name or a name is there twice")
    records = []
    for n, cells in enumerate(rows[1:], start=2):
        if len(cells) != len(header):
            sys.exit(f"table_row_record: {args.table}, line {n}: {len(cells)} cells for {len(header)} columns")
        records.append(dict(zip(header, [c.strip() for c in cells])))

    if args.row is not None:
        column, sep, wanted = args.row.partition("=")
        if not sep or column not in header:
            sys.exit(f"table_row_record: --row needs COLUMN=VALUE with a column of the table, not {args.row!r}")
        records = [r for r in records if r[column].lower() == wanted.strip().lower()]
        which = f"with {column} = {wanted}"
    else:
        which = "in all"
    if len(records) != 1:
        sys.exit(f"table_row_record: {args.table}: {len(records)} rows {which}; exactly one is needed")
    row = records[0]

    for column in list(args.drop) + ([args.passed_when_empty] if args.passed_when_empty else []):
        if column not in header:
            sys.exit(f"table_row_record: {args.table} has no column {column}")
    record = {"row": {c: row[c] for c in header if c not in args.drop}}
    if args.passed_when_empty:
        said = row[args.passed_when_empty]
        passed = said == ""
        message = said if not passed else (fill(args.passed_message, row) if args.passed_message else "")
        record["check"] = {"passed": passed, "message": message}
    elif args.passed_message:
        sys.exit("table_row_record: --passed-message is read with --passed-when-empty only")
    also = {}
    for item in args.also:
        name, sep, path = item.partition("=")
        if not sep or not name:
            sys.exit(f"table_row_record: --also needs NAME=FILE, not {item!r}")
        try:
            also[name] = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            sys.exit(f"table_row_record: {path} cannot be read: {exc}")
    if also:
        record["also"] = also

    if args.json is not None:
        args.json.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    if args.tsv is not None:
        kept = [c for c in header if c not in args.drop]
        with open(args.tsv, "w", encoding="utf-8") as out:
            out.write("\t".join(kept) + "\n")
            out.write("\t".join(" ".join(row[c].split()) or "." for c in kept) + "\n")
    sys.stderr.write(f"table_row_record: one row of {args.table.name}, {len(record['row'])} column(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
