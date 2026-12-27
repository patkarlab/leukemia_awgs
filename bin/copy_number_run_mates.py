#!/usr/bin/env python3
"""
copy_number_run_mates.py

Says, for every row of a sample's table of stretches and of its tables of
arms, in how many other samples of the run the same region is of one parent
at unchanged copies. Facts only: no rule of the pipeline and no view of the
report reads these columns, no row is added or removed, and no other cell
changes. A region of one parent at unchanged copies is acquired or
constitutional, and the reads of one sample do not say which; that the same
region reads so in a run-mate is a fact the reader may want beside it.

What is read
------------
  the tables to complete      <sample>.cn_allele_segments.tsv and the arm
                              tables of every hypothesis, <sample>.cn_h*.arms.tsv
                              (chrom, start and end of a row are read)
  of each run-mate            the segments of the hypothesis selected for it,
                              <mate>.cn_selected.segments.tsv. The segments
                              are cut where the copies change and where the
                              minor allele share changes inside an arm, so a
                              region that covers part of an arm is a row there
  the rules table             run_mate_one_parent_min_covered

A region of a run-mate is of one parent at unchanged copies when its allele
values read as one parent (allelic_reading, in the words of the fit) and its
copies are those its hypothesis expects of the chromosome
(state_against_expected: neither a loss nor a gain). A run-mate counts for a
row when such regions cover at least the share of the row that the rules
table states.

Columns added at the end of each table
--------------------------------------
  run_mates_compared               the number of run-mates read
  run_mates_one_parent             how many of them count for the row
  run_mates_one_parent_max_covered the largest share of the row that such
                                   regions cover in one run-mate, two decimals

Without a run-mate the first column reads 0 and the other two "not
assessed". Run-mates are the other samples of the run on the same panel that
have a result of the copy number fit; they are not named.

Usage
-----
  copy_number_run_mates.py --rules assets/copy_number_rules.tsv \\
      --table IN.tsv [IN.tsv ...] --out-dir DIR \\
      [--run-mate MATE.cn_selected.segments.tsv ...]
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from copy_number_tables import Rules, die, read_table  # noqa: E402

__version__ = "0.1.0"

COLUMNS = ("run_mates_compared", "run_mates_one_parent", "run_mates_one_parent_max_covered")
RULE = "run_mate_one_parent_min_covered"
NOT_ASSESSED = "not assessed: the run holds no other sample of the panel with a copy number result"
# The words of the fit (copy_number_fit.py, reading_on_target and
# reading_two_read; copy_number_karyotype.py, state_of).
ONE_PARENT = "one parent"
CHANGED = ("gain", "loss")
NEEDED = ("chrom", "start", "end", "allelic_reading", "state_against_expected")


def regions_of_one_parent(path) -> dict:
    """{chrom: [(start, end)]} of the regions of one parent at unchanged copies of one sample."""
    found = {}
    rows = read_table(path)
    if not rows:
        die(f"{path}: no segment")
    absent = [c for c in NEEDED if c not in rows[0]]
    if absent:
        die(f"{path}: no column {', '.join(absent)}")
    for row in rows:
        if row["allelic_reading"].startswith(ONE_PARENT) and row["state_against_expected"] not in CHANGED:
            found.setdefault(row["chrom"], []).append((int(row["start"]), int(row["end"])))
    return found


def covered(regions, chrom, start, end) -> float:
    """The share of start..end that the regions of one sample cover. The regions of a table do not overlap."""
    if end <= start:
        return 0.0
    return sum(max(0, min(end, b) - max(start, a)) for a, b in regions.get(chrom, [])) / (end - start)


def cells(mates, chrom, start, end, least) -> list:
    if not mates:
        return ["0", NOT_ASSESSED, NOT_ASSESSED]
    shares = [covered(regions, chrom, start, end) for regions in mates]
    return [str(len(mates)), str(sum(share >= least and share > 0 for share in shares)), f"{max(shares):.2f}"]


def complete(path, out, mates, least) -> int:
    """Writes the table with the columns; every line and cell it held stays as it is."""
    with open(path) as fh:
        lines = fh.read().split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    n = 0
    while n < len(lines) and lines[n].startswith("#"):
        n += 1
    if n >= len(lines):
        die(f"{path}: no header line")
    header = lines[n].split("\t")
    held = [c for c in COLUMNS if c in header]
    if held:
        die(f"{path} holds {', '.join(held)} already: the table was completed before")
    absent = [c for c in ("chrom", "start", "end") if c not in header]
    if absent:
        die(f"{path}: no column {', '.join(absent)}")
    at = [header.index(c) for c in ("chrom", "start", "end")]
    said = (f"# copy_number_run_mates.py {__version__}; {', '.join(COLUMNS)}: in how many of the {len(mates)} "
            f"run-mate(s) regions of one parent at unchanged copies cover at least {least:g} of the row, by the "
            f"hypothesis selected for each; facts that feed no rule")
    with open(out, "w") as fh:
        fh.write("".join(line + "\n" for line in lines[:n]) + said + "\n")
        fh.write("\t".join(header + list(COLUMNS)) + "\n")
        for number, line in enumerate(lines[n + 1:], 1):
            row = line.split("\t")
            if len(row) != len(header):
                die(f"{path}: row {number} has {len(row)} cells, the header {len(header)}")
            chrom, start, end = (row[i] for i in at)
            fh.write("\t".join(row + cells(mates, chrom, int(start), int(end), least)) + "\n")
    return len(lines) - n - 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--table", required=True, nargs="+", type=Path, help="the tables to complete")
    ap.add_argument("--run-mate", nargs="*", default=[], type=Path,
                    help="the segments of the selected hypothesis of each run-mate")
    ap.add_argument("--out-dir", required=True, type=Path, help="each table is written there under its own name")
    args = ap.parse_args(argv)

    rules = Rules(args.rules)
    least = rules.f("run_mate_one_parent_min_covered")
    if not 0 < least <= 1:
        die(f"{args.rules}: {RULE} is a share above 0 and up to 1, not {least:g}")
    mates = [regions_of_one_parent(path) for path in args.run_mate]
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in args.table:
        out = args.out_dir / path.name
        if out.resolve() == path.resolve():
            die(f"{out} is the table itself: the step writes a new file and leaves the one it was handed")
        rows = complete(path, out, mates, least)
        sys.stderr.write(f"{path.name}: {rows} row(s), {len(mates)} run-mate(s)\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
