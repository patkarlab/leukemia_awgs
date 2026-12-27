#!/usr/bin/env python3
"""
make_fine_reference_bins.py

Makes assets/reference_bins_100kb.GRCh38.tsv.gz, the reference table of the bins of
100,000 bases, from the files the table of 1,000,000 bases was made from: the GC
content, the mappability and the replication timing that R ichorCNA carries for
GRCh38 (extdata, windows of 50,000 bases). A maintainer's tool, not a step of the
pipeline.

It first shows that the source is the same one: the windows of 1,000,000 bases of
the same folder have to equal the table of the copy number step, bin for bin;
otherwise nothing is written.

A bin of 100,000 bases takes the mean of its two windows; a window without a value
(-1 or NaN) is left out, and a bin without any has -1 for GC and no replication
timing. The arm and the mark for a centromere or a gap are those of the bin of
1,000,000 bases it lies in, so both sizes leave out the same centromeres.

    python3 tools/make_fine_reference_bins.py --extdata DIR --coarse TABLE [--out FILE]
"""
import argparse
import csv
import gzip
import io
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "assets" / "reference_bins_100kb.GRCh38.tsv.gz"
FILES = {"gc": "gc_hg38_{}kb.wig", "map": "map_hg38_{}kb.wig", "reptime": "Koren_repTiming_hg38_{}kb.wig"}
SIZE, WINDOW, COARSE = 100_000, 50_000, 1_000_000


def windows(path):
    """{chromosome: [value or None]} of a wig file with a fixed step."""
    out, at = {}, None
    for line in open(path):
        line = line.strip()
        if line.startswith("fixedStep"):
            name = dict(x.split("=") for x in line.split()[1:])["chrom"]
            at = out.setdefault(name if name.startswith("chr") else "chr" + name, [])
        elif line and not line.startswith("track"):
            value = float(line) if line not in ("NA", "NaN", "nan") else math.nan
            at.append(None if math.isnan(value) else value)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--extdata", required=True, type=Path)
    ap.add_argument("--coarse", required=True, type=Path, help="the reference table of the bins of 1,000,000 bases")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    coarse = list(csv.DictReader(open(args.coarse), delimiter="\t"))
    for column, name in FILES.items():
        held = windows(args.extdata / name.format(COARSE // 1000))
        for row in coarse:
            values, n = held.get(row["chrom"], []), int(row["start"]) // COARSE
            value = values[n] if n < len(values) else None
            same = row[column] == "" if value is None else row[column] != "" and abs(value - float(row[column])) < 1e-4
            if not same:
                sys.exit(f"{column}, {row['chrom']}:{row['start']}: the windows of this folder are not the source of the table")
    fine = {column: windows(args.extdata / name.format(WINDOW // 1000)) for column, name in FILES.items()}
    text = io.StringIO()
    text.write("# tools/make_fine_reference_bins.py; GC, mappability and replication timing of R ichorCNA for GRCh38, windows of\n"
               "# 50,000 bases; arm and centromere or gap of the bin of 1,000,000 bases\n"
               "chrom\tstart\tend\tgc\tmap\treptime\tis_centromere_or_gap\tarm\n")
    n = 0
    for row in coarse:
        for start in range(int(row["start"]), int(row["end"]), SIZE):
            end = min(start + SIZE, int(row["end"]))
            cells = {}
            for column in FILES:
                values = fine[column].get(row["chrom"], [])
                two = [values[i] for i in range(start // WINDOW, math.ceil(end / WINDOW)) if i < len(values)]
                two = [v for v in two if v is not None and not (column == "gc" and v < 0)]
                cells[column] = sum(two) / len(two) if two else {"gc": -1.0, "map": 0.0}.get(column)
            text.write("\t".join([row["chrom"], str(start), str(end), f"{cells['gc']:.4f}".replace("-1.0000", "-1"), f"{cells['map']:.4f}",
                                  "" if cells["reptime"] is None else f"{cells['reptime']:.4f}", row["is_centromere_or_gap"], row["arm"]]) + "\n")
            n += 1
    with open(args.out, "wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as fh:
        fh.write(text.getvalue().encode())
    print(f"{n} bins of {len(coarse)} -> {args.out} ({args.out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
