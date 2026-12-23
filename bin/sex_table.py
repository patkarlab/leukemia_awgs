#!/usr/bin/env python3
"""
sex_table.py

Reader of the one-line table of bin/sample_sex.py, and what it says about an
interval: how many copies of it the sample is read as having.

  copies(sex, chrom, start, end)   (BED interval: 0-based start, end exclusive)
      "2"               not on the X chromosome, or touching a region of the X
                        chromosome that is present twice in either sex
      "1"               on the X chromosome outside those regions, sample with
                        one X
      "not determined"  on the X chromosome outside those regions, sample
                        whose sex is not determined; the caller of this
                        function decides what follows (the steps that use it
                        read such an interval as present twice)

Only the X chromosome is handled: the Y chromosome and the mitochondrial
genome read "2". Nothing is named here; chromosome and regions come from the
table.
"""
from __future__ import annotations

__version__ = "0.1.0"
NEED = ("sex", "sex_source", "x_copies", "x_chromosome", "x_two_copy_regions", "statement")


class SexTableError(Exception):
    pass


def read(path):
    """The line of the table as a dict, with 'regions': [(chrom, first, last)] (1-based, inclusive)."""
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if len(rows) != 2:
        raise SexTableError(f"{path}: a header and one line expected")
    sex = dict(zip(rows[0], rows[1]))
    for c in NEED:
        if not sex.get(c):
            raise SexTableError(f"{path}: column '{c}' missing or empty")
    if sex["x_copies"] not in ("1", "2", "not determined"):
        raise SexTableError(f"{path}: x_copies '{sex['x_copies']}'")
    regions = []
    for item in sex["x_two_copy_regions"].split(","):
        item = item.strip()
        if item in ("", "."):
            continue
        chrom, _, span = item.partition(":")
        first, _, last = span.partition("-")
        if not (chrom and first.isdigit() and last.isdigit()):
            raise SexTableError(f"{path}: region '{item}' is not chromosome:first-last")
        regions.append((chrom, int(first), int(last)))
    sex["regions"] = regions
    return sex


def copies(sex, chrom, start, end):
    if chrom != sex["x_chromosome"]:
        return "2"
    first, last = int(start) + 1, int(end)
    if any(c == chrom and a <= last and b >= first for c, a, b in sex["regions"]):
        return "2"
    return sex["x_copies"]
