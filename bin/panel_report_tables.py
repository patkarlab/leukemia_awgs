#!/usr/bin/env python3
"""
panel_report_tables.py

Puts the tables of the report that a panel has as its own in the place of the
shared ones, in the folder of asset tables a step was handed.

The report of a case reads its asset tables by their names (assets/report_*.tsv
and panel_virtual_panels.tsv). A panel may have a table of its own for some of
them (keys report_* of its block, conf/panels.config), under a name of its own.
The step stages the shared tables in one folder; this script takes the entry of
that folder away and lays the panel's table there under the shared name.

  --own NAME=FILE        FILE stands for the shared table NAME, whole
  --own NAME:rows=FILE   the rows of FILE stand for the rows of NAME with the
                         same first cell; every other row stays as it is

The folder holds links to the files of the pipeline: a link is removed and a
new file or link is written, and no shared file is ever opened for writing. The
script stops when NAME is no table of the folder, when the panel's table lacks a
column of the shared one, or when a row of a :rows table has no row to stand for.

  panel_report_tables.py --folder report_assets --own report_x.tsv=panel_x.tsv
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

__version__ = "0.1.0"

ROWS = ":rows"


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: panel_report_tables: {msg}\n")
    sys.exit(1)


def parts(path: Path):
    """(comment lines and blank lines before the header, header cells, [row cells])."""
    head, header, rows = [], None, []
    for line in path.read_text().splitlines():
        if header is None and (not line.strip() or line.startswith("#")):
            head.append(line)
        elif header is None:
            header = line.split("\t")
        elif line.strip() and not line.startswith("#"):
            rows.append(line.split("\t"))
    if header is None:
        die(f"{path.name}: no header line")
    return head, header, rows


def replace(entry: Path, own: Path) -> str:
    _, wanted, _ = parts(entry)
    _, header, rows = parts(own)
    lacking = [c for c in wanted if c not in header]
    if lacking:
        die(f"{own.name}: no column {', '.join(lacking)}, which {entry.name} has")
    entry.unlink()
    entry.symlink_to(own.resolve())
    return f"{entry.name}: {own.name}, {len(rows)} row(s)"


def replace_rows(entry: Path, own: Path) -> str:
    head, header, rows = parts(entry)
    _, own_header, own_rows = parts(own)
    if own_header != header:
        die(f"{own.name}: its columns are not those of {entry.name}")
    new = {}
    for row in own_rows:
        if len(row) != len(header):
            die(f"{own.name}, {row[0]}: {len(row)} cells, {len(header)} columns")
        if row[0] in new:
            die(f"{own.name}: {row[0]} twice")
        new[row[0]] = row
    absent = [name for name in new if name not in {row[0] for row in rows}]
    if absent:
        die(f"{own.name}: {entry.name} has no row {', '.join(absent)}")
    text = "\n".join(head + ["\t".join(c) for c in [header] + [new.get(r[0], r) for r in rows]]) + "\n"
    entry.unlink()
    entry.write_text(text)
    return f"{entry.name}: {len(new)} row(s) of {own.name}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", required=True, type=Path, help="The asset tables of the step, by their shared names.")
    ap.add_argument("--own", action="append", default=[], metavar="NAME[:rows]=FILE")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)
    seen = set()
    for given in args.own:
        name, sign, path = given.partition("=")
        by_rows = name.endswith(ROWS)
        name = name[:-len(ROWS)] if by_rows else name
        entry, own = args.folder / name, Path(path)
        if not sign or "/" in name or not entry.is_file():
            die(f"{name or given}: no table of {args.folder}")
        if name in seen:
            die(f"{name}: given twice")
        if not own.is_file():
            die(f"{path} not found")
        seen.add(name)
        print((replace_rows if by_rows else replace)(entry, own))
    return 0


if __name__ == "__main__":
    sys.exit(main())
