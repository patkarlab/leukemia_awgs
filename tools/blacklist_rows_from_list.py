#!/usr/bin/env python3
"""
blacklist_rows_from_list.py

Turns a hand list of alleles into rows of the blacklist of the small-variant
filter. A port of bin/blacklist_gen.py of the targeted pipeline
(patkarlab/nf-core-tspipe, commit 1199a60), for this repository's form of
the table, which has one more column: the assay the rows were derived from.

The list has the columns Chr, Start (the position of the call file), Ref and
Alt, separated by blanks or tabs. As in the targeted pipeline:
  - a single-base change becomes an "exact" row;
  - anything else becomes a "region_indel" row from the base before the
    position to the end of the longer allele, so that the same event written
    another way is hit too.

The rows are added behind those of the table; a row that is there already
is not added twice. The result is read back with the reader of the filter
before it is kept.

Usage
-----
    blacklist_rows_from_list.py --list L --assay "name of the assay" \\
        --blacklist assets/small_variant_blacklist.tsv --rules R --out O \\
        [--gene G] [--reason X] [--evidence E] [--date YYYY-MM-DD]
"""

import argparse
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPOSITORY / "bin"))
from small_variant_assets import AssetError, Rules  # noqa: E402
from small_variant_blacklist import COLUMNS, EXACT, NOT_SET, REGION, Blacklist  # noqa: E402

LIST_COLUMNS = ("Chr", "Start", "Ref", "Alt")


class ListError(Exception):
    pass


def rows_of_list(path, gene, reason, evidence, day, assay):
    """The blacklist rows of a hand list, in its order."""
    rows, names = [], None
    with open(path) as handle:
        for number, raw in enumerate(handle, start=1):
            cells = raw.split()
            if not cells or cells[0].startswith("#"):
                continue
            if names is None:
                names = cells
                absent = [name for name in LIST_COLUMNS if name not in names]
                if absent:
                    raise ListError("%s has no column %s" % (path, ", ".join(absent)))
                continue
            if len(cells) != len(names):
                raise ListError("%s line %d: %d cells, the header has %d"
                                % (path, number, len(cells), len(names)))
            entry = dict(zip(names, cells))
            try:
                position = int(entry["Start"])
            except ValueError:
                raise ListError("%s line %d: Start is '%s'" % (path, number, entry["Start"]))
            reference, alternate = entry["Ref"], entry["Alt"]
            if len(reference) == 1 and len(alternate) == 1:
                rows.append([entry["Chr"], str(position - 1), str(position), EXACT,
                             str(position), reference, alternate])
            else:
                end = position + max(len(reference), len(alternate)) - 1
                rows.append([entry["Chr"], str(position - 1), str(end), REGION,
                             NOT_SET, NOT_SET, NOT_SET])
            rows[-1] += [gene, reason, evidence, day, assay]
    if names is None:
        raise ListError("%s has no header line" % path)
    return rows


def what_it_matches(cells):
    """What a row of the table matches: an allele, or a region."""
    if cells[3] == EXACT:
        return (cells[0], EXACT, cells[4], cells[5], cells[6])
    return (cells[0], cells[3], cells[1], cells[2])


def add_rows(blacklist, rows, out):
    """Write the table with the rows behind its own; give the number added."""
    text = Path(blacklist).read_text()
    if not text.endswith("\n"):
        text += "\n"
    present = {what_it_matches(line.split("\t")) for line in text.split("\n")
               if line and not line.startswith("#")}
    added = []
    for row in rows:
        if what_it_matches(row) in present:
            continue
        present.add(what_it_matches(row))
        added.append("\t".join(row))
    result = text + "".join(line + "\n" for line in added)
    folder = os.path.dirname(os.path.abspath(out))
    with tempfile.NamedTemporaryFile("w", dir=folder, delete=False, suffix=".tmp") as handle:
        handle.write(result)
        name = handle.name
    try:
        Blacklist(name)
    except AssetError:
        os.unlink(name)
        raise
    os.replace(name, out)
    return len(added)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Add the alleles of a hand list to the "
                                             "blacklist of the small-variant filter.")
    ap.add_argument("--list", required=True, help="the hand list: Chr, Start, Ref, Alt")
    ap.add_argument("--assay", required=True,
                    help="the assay the alleles were seen in (column derived_from_assay)")
    ap.add_argument("--blacklist", required=True, help="the blacklist table to add to")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--out", required=True, help="the table with the rows added")
    ap.add_argument("--gene", default=NOT_SET)
    ap.add_argument("--reason", help="default: the rules table's")
    ap.add_argument("--evidence", help="default: the rules table's")
    ap.add_argument("--date", default=str(date.today()))
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        if not args.assay.strip() or args.assay.strip() == NOT_SET:
            raise ListError("--assay names no assay")
        rows = rows_of_list(args.list, args.gene,
                            args.reason or rules.value("blacklist_from_list", "reason"),
                            args.evidence or rules.value("blacklist_from_list", "evidence"),
                            args.date, args.assay.strip())
        if any("\t" in cell or not cell for row in rows for cell in row):
            raise ListError("a cell is empty or holds a tab")
        assert all(len(row) == len(COLUMNS) for row in rows)
        added = add_rows(args.blacklist, rows, args.out)
    except (ListError, AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("%d allele(s) in the list, %d row(s) added, %d there already; written to %s"
          % (len(rows), added, len(rows) - added, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
