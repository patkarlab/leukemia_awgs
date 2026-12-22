#!/usr/bin/env python3
"""
check_expected_variants.py

Optional check for any sample: every variant expected in the sample must be a
row of the all-rows small-variant table (plain or compressed). For each, the Filter label of its
row is reported. The check fails (exit 1) when an expected variant has no row
at all; a row with a label other than PASS is reported, not failed.

The expected list is a TSV given by the laboratory (it is patient data and
is not kept in the repository). Columns:
  sample    as in the sample sheet; rows of other samples are ignored
  gene      gene symbol                         (with protein, or alone)
  protein   protein change as VEP writes it, e.g. p.Gln61His; may be empty:
            then every row of the gene is reported and one is enough
  chrom, pos, ref, alt   instead of gene and protein, an exact allele

No gene or sample is named in this script.
"""
import argparse
import csv
import gzip
import sys
from pathlib import Path

__version__ = "0.2.0"
SHOW = ["chrom", "pos", "ref", "alt", "SYMBOL", "HGVSp", "Consequence", "CALLED_BY",
        "best_alt_reads", "best_depth", "best_allele_fraction", "Filter", "Filter_all"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--expected", required=True, type=Path)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    with open(args.expected, newline="") as fh:
        expected = [r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")
                    if (r.get("sample") or "").strip() == args.sample]
    opener = gzip.open if str(args.table).endswith(".gz") else open
    with opener(args.table, "rt", newline="") as fh:
        rows = list(csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"))
    missing = 0
    with open(args.out, "w", newline="") as out:
        w = csv.writer(out, delimiter="\t", lineterminator="\n")
        w.writerow(["sample", "expected", "found"] + SHOW)
        for e in expected:
            g = (e.get("gene") or "").strip()
            p = (e.get("protein") or "").strip()
            if (e.get("chrom") or "").strip():
                name = f"{e['chrom']}:{e['pos']} {e['ref']}>{e['alt']}"
                hits = [r for r in rows if (r["chrom"], r["pos"], r["ref"], r["alt"]) ==
                        (e["chrom"].strip(), e["pos"].strip(), e["ref"].strip(), e["alt"].strip())]
            else:
                name = f"{g} {p}".strip()
                hits = [r for r in rows if r.get("SYMBOL") == g and
                        (not p or r.get("HGVSp", "").replace("%3D", "=").endswith(":" + p))]
                if not p:
                    name += " (any call in the gene)"
            if not hits:
                missing += 1
                w.writerow([args.sample, name, "NO ROW"] + [""] * len(SHOW))
            for r in hits:
                w.writerow([args.sample, name, "row present"] + [r.get(c, "") for c in SHOW])
    sys.stderr.write(f"check_expected_variants: {len(expected)} expected for {args.sample}, "
                     f"{missing} without a row\n")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
