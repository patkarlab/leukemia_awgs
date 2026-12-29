#!/usr/bin/env python3
"""
small_variant_blacklist.py

The blacklist of the small-variant filter: its reader and its matcher, used
by the filter and by the two tools that write blacklist rows. A library; run
as a script it says what the table holds.

The table and the way it is matched are those of the targeted pipeline
(patkarlab/nf-core-tspipe, bin/apply_blacklist.py), with one more column:
the assay each row was derived from.

    match_mode "exact"         chromosome, position, reference and alternate
                               allele agree
    match_mode "region_indel"  any record that is not a single-base change
                               and whose span overlaps the region

The span of a record (0-based, half open), as the targeted pipeline reads it:
    single base change   the base
    insertion            the anchor base and the padding of the rules table
                         on either side
    deletion             the bases of the reference allele
    other                the longer of the two alleles

A record is matched against the rows in the order of the table; the first
row that matches is its reason. A record whose reference or alternate cell
is not an allele ("." or "-") matches no row.

Usage
-----
    small_variant_blacklist.py --blacklist B
"""

import argparse
import sys

from small_variant_assets import AssetError, read_table

__version__ = "0.1.0"

COLUMNS = ("chrom", "start", "end", "match_mode", "pos_exact", "ref_exact",
           "alt_exact", "gene", "reason", "evidence", "date_added",
           "derived_from_assay")
EXACT = "exact"
REGION = "region_indel"
NOT_SET = "."
# How a cell says that it holds no allele; forms of notation.
NO_ALLELE = (".", "-")
CHROMOSOME_PREFIX = "chr"


def chromosome(text):
    """The chromosome name with its prefix, as the table writes it."""
    name = str(text).strip()
    return name if name.startswith(CHROMOSOME_PREFIX) else CHROMOSOME_PREFIX + name


def span(position, reference, alternate, insertion_pad=1):
    """(start, end) of a record, 0-based and half open."""
    start = int(position) - 1
    if len(reference) == 1 and len(alternate) == 1:
        return start, start + 1
    if len(alternate) > len(reference):
        return max(0, start - insertion_pad), start + len(reference) + insertion_pad
    if len(reference) > len(alternate):
        return start, start + len(reference)
    return start, start + max(len(reference), len(alternate))


class Blacklist:
    """The blacklist table. Rows keep their order; hit() gives the first row
    that matches a record."""

    def __init__(self, path, insertion_pad=1):
        self.path = str(path)
        self.insertion_pad = int(insertion_pad)
        self.names, rows = read_table(path, need=COLUMNS)
        self.entries = []
        self._exact = {}
        self._regions = {}
        for place, row in enumerate(rows):
            where = "%s line %d" % (path, row["_line"])
            mode = row["match_mode"].strip()
            if mode not in (EXACT, REGION):
                raise AssetError("%s: match_mode is '%s'" % (where, mode))
            for name in ("gene", "reason", "evidence", "date_added",
                         "derived_from_assay"):
                if not row[name].strip():
                    raise AssetError("%s: %s is empty" % (where, name))
            entry = {name: row[name].strip() for name in COLUMNS}
            entry["chrom"] = chromosome(row["chrom"])
            entry["_place"] = place
            entry["_line"] = row["_line"]
            try:
                if mode == EXACT:
                    entry["_position"] = int(row["pos_exact"])
                else:
                    entry["_start"] = int(row["start"])
                    entry["_end"] = int(row["end"])
            except ValueError:
                raise AssetError("%s: a %s row needs %s as whole numbers"
                                 % (where, mode, "pos_exact" if mode == EXACT
                                    else "start and end"))
            if mode == EXACT:
                if row["ref_exact"] in NO_ALLELE or row["alt_exact"] in NO_ALLELE:
                    raise AssetError("%s: an exact row needs both alleles" % where)
                key = (entry["chrom"], entry["_position"],
                       entry["ref_exact"], entry["alt_exact"])
                self._exact.setdefault(key, entry)
            else:
                if entry["_end"] <= entry["_start"]:
                    raise AssetError("%s: the region is empty" % where)
                self._regions.setdefault(entry["chrom"], []).append(entry)
            self.entries.append(entry)

    def hit(self, chrom, position, reference, alternate):
        """The first row of the table that matches the record, or None."""
        try:
            position = int(str(position).strip())
        except ValueError:
            return None
        reference = str(reference).strip()
        alternate = str(alternate).strip()
        if reference in NO_ALLELE or alternate in NO_ALLELE:
            return None
        chrom = chromosome(chrom)
        found = self._exact.get((chrom, position, reference, alternate))
        if not (len(reference) == 1 and len(alternate) == 1):
            start, end = span(position, reference, alternate, self.insertion_pad)
            for entry in self._regions.get(chrom, ()):
                if found is not None and entry["_place"] > found["_place"]:
                    break
                if start < entry["_end"] and end > entry["_start"]:
                    found = entry
                    break
        return found


def main():
    ap = argparse.ArgumentParser(
        description="Read the blacklist of the small-variant filter and say "
                    "what it holds; exit 1 when it cannot be read.")
    ap.add_argument("--blacklist", required=True)
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()
    try:
        table = Blacklist(args.blacklist)
    except (AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    modes = {}
    for entry in table.entries:
        modes[entry["match_mode"]] = modes.get(entry["match_mode"], 0) + 1
    print("blacklist: %d rows (%s); assays: %s"
          % (len(table.entries),
             ", ".join("%s %d" % pair for pair in sorted(modes.items())),
             "; ".join(sorted({e["derived_from_assay"] for e in table.entries}))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
