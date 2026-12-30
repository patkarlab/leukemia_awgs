#!/usr/bin/env python3
"""
check_exon_rows.py

A second way to the rows that must stand in the table the report carries of
the small variants, without the step that wrote it (bin/small_variant_exons.py)
and without the table of exons: from the descriptions and the terms of the
table of every row alone. Every row stands in the new table that has

  protein   a protein change, on any transcript (VEP) or by CAVA
  coding    a description on a coding transcript that lies in the coding
            sequence, on any transcript
  offset    a description whose distance to its exon is at most the margin,
            on any transcript, coding or not
  splice    a term with "splice", on any transcript
  passes    a Filter that begins with PASS

It also holds that the new table is the rows of the full one, in their order
and cell for cell, with one column more, and that no row stands twice.
Prints counts only; exits 1 when a row is missing or differs.

  check_exon_rows.py --all-rows FULL.tsv.gz --kept EXONS.tsv.gz [--margin 10]
"""
import argparse
import gzip
import re
import sys

CODING = re.compile(r"[:]?c\.\(?(\d[^*]*)$")
DISTANCE = re.compile(r"\d([+-])(\d+)")


def rows(path):
    with gzip.open(path, "rt") as handle:
        names = None
        for line in handle:
            if line.startswith("# "):
                continue
            cells = line.rstrip("\n").split("\t")
            if names is None:
                names = cells
                yield names
                continue
            yield cells


def told(cells, at, margin):
    """Which of the reasons a row of the full table has."""
    entries = [e.split("|") for e in cells[at["VEP_Transcripts"]].split(";") if e.count("|") >= 4]
    coding = [e[3] for e in entries] + [cells[at[n]] for n in ("HGVSc", "CAVA_HGVSc")]
    protein = [e[4] for e in entries] + [cells[at[n]] for n in ("HGVSp", "CAVA_HGVSp")]
    terms = "&".join([cells[at["Consequence"]]] + [e[2] for e in entries])
    out = set()
    if any("p." in p for p in protein):
        out.add("protein")
    for text in coding:
        away = [int(n) for _sign, n in DISTANCE.findall(text.split(":")[-1])]
        if away and min(away) <= margin:
            out.add("offset")
        if not away and CODING.search(text.split(":")[-1]):
            out.add("coding")
    if "splice" in terms:
        out.add("splice")
    if cells[at["Filter"]].startswith("PASS"):
        out.add("passes")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--all-rows", required=True)
    ap.add_argument("--kept", required=True)
    ap.add_argument("--margin", type=int, default=10)
    args = ap.parse_args()
    full, kept = rows(args.all_rows), rows(args.kept)
    names, new = next(full), next(kept)
    at, wrong = {n: i for i, n in enumerate(names)}, []
    if new != names + ["kept_because"]:
        wrong.append("the columns are not those of the full table and one more")
    here, count, asked, missing, held = next(kept, None), 0, {}, {}, 0
    for cells in full:
        count += 1
        there = here is not None and here[:len(names)] == cells
        if there:
            held += 1
            here = next(kept, None)
        for reason in told(cells, at, args.margin):
            asked[reason] = asked.get(reason, 0) + 1
            if not there:
                missing[reason] = missing.get(reason, 0) + 1
    if here is not None:
        wrong.append("a row of the new table is not one of the full table, or stands out of its order")
    print(f"rows {count}; in the new table {held}; " + "; ".join(
        f"{reason}: {asked.get(reason, 0)} asked for, {missing.get(reason, 0)} missing"
        for reason in ("protein", "coding", "offset", "splice", "passes")))
    for line in wrong:
        print(f"WRONG: {line}")
    return 1 if wrong or missing else 0


if __name__ == "__main__":
    sys.exit(main())
