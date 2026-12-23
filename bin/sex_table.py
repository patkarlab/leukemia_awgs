#!/usr/bin/env python3
"""
sex_table.py

Reader of the one-line table of bin/sample_sex.py, and what it says about an
interval: how many copies of it the reads of an alignment show in a sample
of that sex whose sex chromosomes are unchanged.

  copies(sex, chrom, start, end, reference)
      (BED interval: 0-based start, end exclusive; reference: the label of
      the alignment the interval is given in, one of those the table names)

      "2"               not on a sex chromosome, or on the X chromosome and
                        touching a region whose reads show two copies in
                        either sex in that reference
      "1"               on the X chromosome outside those regions, sample with
                        one X; on the Y chromosome outside its masked part,
                        sample with a Y
      "0"               on the Y chromosome, sample without one; or inside
                        the part of Y that is masked in that reference, where
                        no read lies in any sample (its sequence is read on X)
      "not determined"  on a sex chromosome outside those regions, sample
                        whose sex is not determined; the caller of this
                        function decides what follows (the pharmacogenomic
                        steps read such an interval as present twice)

The answer is what the sex of the sample predicts. A gain or loss of a sex
chromosome in the tumour cells is not in it.

The mitochondrial genome reads "2". Nothing is named here: chromosomes,
regions and reference labels come from the table.
"""
from __future__ import annotations

__version__ = "0.2.0"
NEED = ("sex", "sex_source", "x_copies", "y_copies", "x_chromosome", "y_chromosome", "statement")
X_REGIONS, Y_REGIONS = "x_two_copy_regions_", "y_masked_regions_"


class SexTableError(Exception):
    pass


def _regions(path, cell):
    """[(chrom, first, last)] of a cell (1-based, inclusive); a dot or nothing is no region."""
    regions = []
    for item in cell.split(","):
        item = item.strip()
        if item in ("", "."):
            continue
        chrom, _, span = item.partition(":")
        first, _, last = span.partition("-")
        if not (chrom and first.isdigit() and last.isdigit()):
            raise SexTableError(f"{path}: region '{item}' is not chromosome:first-last")
        regions.append((chrom, int(first), int(last)))
    return regions


def read(path):
    """
    The line of the table as a dict, with
      'two_copy': {reference: [(chrom, first, last)]}   regions of X read twice in either sex
      'masked':   {reference: [(chrom, first, last)]}   the masked part of Y
    """
    rows = [ln.rstrip("\n").split("\t") for ln in open(path) if ln.strip() and not ln.startswith("#")]
    if len(rows) != 2:
        raise SexTableError(f"{path}: a header and one line expected")
    sex = dict(zip(rows[0], rows[1]))
    for c in NEED:
        if not sex.get(c):
            raise SexTableError(f"{path}: column '{c}' missing or empty")
    if sex["x_copies"] not in ("1", "2", "not determined"):
        raise SexTableError(f"{path}: x_copies '{sex['x_copies']}'")
    if sex["y_copies"] not in ("0", "1", "not determined"):
        raise SexTableError(f"{path}: y_copies '{sex['y_copies']}'")
    two_copy = {c[len(X_REGIONS):]: _regions(path, v) for c, v in sex.items() if c.startswith(X_REGIONS)}
    masked = {c[len(Y_REGIONS):]: _regions(path, v) for c, v in sex.items() if c.startswith(Y_REGIONS)}
    if not two_copy:
        raise SexTableError(f"{path}: no column '{X_REGIONS}<reference>'")
    if set(two_copy) != set(masked):
        raise SexTableError(f"{path}: the columns '{X_REGIONS}...' and '{Y_REGIONS}...' do not name the same references")
    sex["two_copy"], sex["masked"] = two_copy, masked
    return sex


def copies(sex, chrom, start, end, reference):
    if reference not in sex["two_copy"]:
        raise SexTableError(f"reference '{reference}': the table holds regions for {', '.join(sorted(sex['two_copy']))}")
    first, last = int(start) + 1, int(end)
    if chrom == sex["x_chromosome"]:
        if any(c == chrom and a <= last and b >= first for c, a, b in sex["two_copy"][reference]):
            return "2"
        return sex["x_copies"]
    if chrom == sex["y_chromosome"]:
        if any(c == chrom and a <= first and last <= b for c, a, b in sex["masked"][reference]):
            return "0"
        return sex["y_copies"]
    return "2"
