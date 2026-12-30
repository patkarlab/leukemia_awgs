#!/usr/bin/env python3
"""
derive_exon_intervals.py

Writes the table of the exons of a reference: every exon of every transcript
its annotation holds on a chromosome, coding or not, known or predicted, joined
where they overlap or touch. No gene is chosen and none is named.

The step that chooses the rows of the small variants the report carries reads
it (bin/small_variant_exons.py): a row stays that lies in one of these
intervals, or close to one.

A coding stretch counts as an exon too. Some genes of an annotation (those of
the mitochondrion) have a coding sequence and no exon of their own.

The table is an asset, written once per reference and kept under version
control; the pipeline does not run this script. Its head says which annotation
it was derived from: file name, checksum, and the lines of the annotation that
give its build, source and date.

Which sequences
---------------
Only the sequences the annotation calls a chromosome (or the mitochondrion)
are read, under the name the alignments use: the prefix (--prefix, "chr") and
the name the annotation gives the chromosome. How many exons lie on other
sequences, and are left out, is in the head.

  chrom  start  end

start and end are as a BED gives them: start counts from 0, end is the last
base counted from 1.

  derive_exon_intervals.py --gff ANNOTATION.gff[.gz] --out TABLE.tsv.gz
"""
from __future__ import annotations

import argparse
import gzip
import io
import sys
from pathlib import Path

from derive_coding_exons import CHROMOSOME_KINDS, HEAD_KEYS, attributes, md5_of
from derive_transcript_exons import row_order

__version__ = "0.1.0"

COLUMNS = ["chrom", "start", "end"]
KINDS = ("exon", "CDS")


def die(msg: str) -> None:
    sys.stderr.write(f"ERROR: derive_exon_intervals: {msg}\n")
    sys.exit(1)


def read_exons(path: Path, prefix: str):
    """sequence -> {(start, end)}, how many exon records it holds, the name of
    every sequence that is a chromosome, and the head lines."""
    found, records, names, head = {}, {}, {}, []
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                if line.startswith(HEAD_KEYS):
                    head.append(line.rstrip("\n").lstrip("#!"))
                continue
            cells = line.rstrip("\n").split("\t")
            if len(cells) < 9:
                continue
            if cells[2] == "region":
                attrs = attributes(cells[8])
                if attrs.get("genome") in CHROMOSOME_KINDS:
                    name = CHROMOSOME_KINDS[attrs["genome"]] or attrs.get("chromosome") or attrs.get("Name")
                    if name:
                        names[cells[0]] = prefix + name
            elif cells[2] in KINDS:
                start, end = int(cells[3]) - 1, int(cells[4])
                if start < 0 or end <= start:
                    die(f"{path.name}: {cells[2]} of {cells[0]} at {cells[3]}-{cells[4]} is no interval")
                found.setdefault(cells[0], set()).add((start, end))
                if cells[2] == "exon":
                    records[cells[0]] = records.get(cells[0], 0) + 1
    if not names:
        die(f"{path.name}: no sequence that the annotation calls a chromosome")
    return found, records, names, head


def joined(intervals) -> list:
    """The intervals in order, one for those that overlap or touch."""
    out = []
    for start, end in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gff", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--prefix", default="chr")
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args()
    if not args.gff.exists():
        die(f"{args.gff} not found")
    found, records, names, head = read_exons(args.gff, args.prefix)
    without = sorted(names[s] for s in names if s not in found)
    if without:
        die(f"{args.gff.name}: no exon on {', '.join(without)}")
    rows = [[names[sequence], start, end] for sequence in names for start, end in joined(found[sequence])]
    # row_order reads a gene too, as its last tie; there is none here
    rows.sort(key=lambda r: row_order([r[0], r[1], r[2], "", ""]))
    notes = [
        "The exons of a reference: every exon of every transcript of the annotation on a chromosome, coding or",
        "not, known or predicted, joined where they overlap or touch. No gene is chosen. Positions as a BED gives them.",
        f"Written by bin/derive_exon_intervals.py {__version__}; do not edit by hand, derive again.",
        f"annotation: {args.gff.name}, md5 {md5_of(args.gff)}",
    ] + [f"annotation, {h}" for h in head] + [
        f"exon records read: {sum(n for s, n in records.items() if s in names)} on {len(names)} chromosomes; "
        f"left out: {sum(n for s, n in records.items() if s not in names)} on other sequences",
        f"rows: {len(rows)}; bases: {sum(r[2] - r[1] for r in rows)}",
    ]
    text = "".join(f"# {n}\n" for n in notes) + "\t".join(COLUMNS) + "\n"
    text += "".join("\t".join(str(c) for c in r) + "\n" for r in rows)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    if str(args.out).endswith(".gz"):
        # No time and no name in the head of the file: the same input gives the same bytes.
        buffer = io.BytesIO()
        with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, mtime=0) as fh:
            fh.write(text.encode())
        args.out.write_bytes(buffer.getvalue())
    else:
        args.out.write_text(text)
    sys.stderr.write(f"{args.out}: {len(rows)} interval(s) on {len(names)} chromosomes\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
