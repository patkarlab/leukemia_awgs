#!/usr/bin/env python3
"""
copy_number_fine_bins.py

Reads per bin of 100,000 bases and their corrected depth, for the drawing of a
chromosome. The bins serve the drawing only: no segment, call or hypothesis is made
from them.

The rules are those of the bins of 1,000,000 bases, taken from the same functions
(copy_number_bins.py): a read counts once at its leftmost aligned base, with the
same flags left out; the same limits on GC and mappability, the same centromeres and
the same exclusion lists; the same correction for GC, replication timing and the
bases of the panel, fitted anew at this size. The sex and the number of X
chromosomes are read from the record of the bins of 1,000,000 bases.

The two sizes are put on one scale: the corrected values are shifted by one number,
the median difference to the bin of 1,000,000 bases each lies in, over the
autosomes. Nothing is smoothed.

The record states how far the bins scatter: the spread between neighbouring bins of
one arm (1.4826 times the median absolute difference, divided by the square root of
two), over the used autosomal bins.

Columns of <sample>.cn_fine_bins.tsv.gz
  chrom start end panel_bp raw_reads used log2_ratio, as in <sample>.cn_bins.tsv
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import copy_number_bins as coarse  # noqa: E402
from copy_number_tables import Rules, die, fmt, read_bed, read_beds, read_table  # noqa: E402

__version__ = "0.1.0"
COLUMNS = ["chrom", "start", "end", "panel_bp", "raw_reads", "used", "log2_ratio"]


def count(bam_path, bins, rules, threads):
    """The reads of every bin, counted by the function of the larger bins."""
    import pysam
    size = int(bins["end"][0] - bins["start"][0])
    first, n = {}, {}
    for i, chrom in enumerate(bins["chrom"]):
        first.setdefault(chrom, i)
        n[chrom] = n.get(chrom, 0) + 1
    with pysam.AlignmentFile(str(bam_path), "rb") as bam:
        if not bam.check_index():
            die(f"{bam_path}: the alignment has no index")
        names = set(bam.references)
    jobs = []
    for chrom in first:
        name = chrom if chrom in names else chrom[3:]
        if name not in names:
            die(f"{bam_path}: the alignment has no contig {chrom}")
        jobs.append((str(bam_path), name, n[chrom], size, rules.i("count_exclude_flags"), rules.i("sex_min_mapq"), None))
    out = np.zeros(len(bins["chrom"]))
    with ProcessPoolExecutor(max_workers=max(1, min(threads, len(jobs), os.cpu_count() or 1))) as pool:
        for chrom, got in zip(first, pool.map(coarse._count_one_contig, jobs)):
            out[first[chrom]: first[chrom] + n[chrom]] = got[1]
    return out


def shift_to(bins, log2, rows, x_name):
    """The one number that puts these bins on the scale of the larger ones."""
    held = {(r["chrom"], int(r["start"])): float(r["log2_ratio"]) for r in rows if r["used"] == "yes" and r["log2_ratio"] != "not used"}
    size = int(rows[0]["end"]) - int(rows[0]["start"])
    apart = [log2[i] - held[(c, int(s) // size * size)] for i, (c, s) in enumerate(zip(bins["chrom"], bins["start"]))
             if c != x_name and np.isfinite(log2[i]) and (c, int(s) // size * size) in held]
    return float(np.median(apart)) if apart else 0.0


def scatter(bins, log2, x_name):
    """The spread between neighbours of one arm, over the autosomes."""
    steps = [log2[i + 1] - log2[i] for i in range(len(log2) - 1)
             if bins["chrom"][i] == bins["chrom"][i + 1] != x_name and bins["arm"][i] == bins["arm"][i + 1]
             and np.isfinite(log2[i]) and np.isfinite(log2[i + 1])]
    return float(1.4826 * np.median(np.abs(steps)) / np.sqrt(2)) if steps else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--sample", required=True)
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--bam", type=Path)
    source.add_argument("--counts", type=Path, help="a table with chrom, start, raw_reads, for tests")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--bins", required=True, type=Path, help="the reference table of the small bins")
    ap.add_argument("--coarse-bins", required=True, type=Path, help="<sample>.cn_bins.tsv")
    ap.add_argument("--coarse-record", required=True, type=Path, help="<sample>.cn_bins.json")
    ap.add_argument("--panel-bed", type=Path)
    ap.add_argument("--exclude-bed", type=Path, nargs="+")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--json", required=True, type=Path)
    args = ap.parse_args(argv)
    rules = Rules(args.rules)
    record = json.loads(args.coarse_record.read_text())
    bins = coarse.load_reference_bins(args.bins)
    panel_bp = coarse.bases_per_bin(bins, read_bed(args.panel_bed) if args.panel_bed else [])
    excluded = coarse.bases_per_bin(bins, read_beds(args.exclude_bed)) >= rules.i("exclude_bin_min_overlap_bp")
    if args.bam:
        raw = count(args.bam, bins, rules, args.threads)
    else:
        given = {(r["chrom"], int(r["start"])): float(r["raw_reads"]) for r in read_table(args.counts)}
        raw = np.array([given.get((c, int(s)), 0.0) for c, s in zip(bins["chrom"], bins["start"])])
    norm = coarse.normalise_bins(bins, raw, panel_bp, excluded, int(record["x_normal_copies"]), rules)
    x_name, log2, ok = rules.s("sex_x_chromosome"), norm["log2_ratio"], norm["status"] == "ok"
    shift = shift_to(bins, log2, read_table(args.coarse_bins), x_name) if ok else 0.0
    log2 = log2 - shift
    spread = scatter(bins, log2, x_name) if ok else None
    text = io.StringIO()
    text.write(f"# copy_number_fine_bins.py {__version__}; rules {args.rules.name}; for the drawing only\n" + "\t".join(COLUMNS) + "\n")
    for i in range(len(raw)):
        used = norm["used"][i]
        text.write("\t".join([bins["chrom"][i], str(int(bins["start"][i])), str(int(bins["end"][i])), str(int(panel_bp[i])), str(int(raw[i])), used,
                              fmt(log2[i]) if used == "yes" and ok else "not used"]) + "\n")
    with open(args.out, "wb") as fh, gzip.GzipFile(fileobj=fh, mode="wb", mtime=0, filename="") as packed:
        packed.write(text.getvalue().encode())
    used = norm["used"] == "yes"
    summary = {"sample": args.sample, "version": __version__, "status": norm["status"], "bin_size_bp": int(bins["end"][0] - bins["start"][0]),
               "bins": int(len(raw)), "bins_used": int(used.sum()), "median_reads_of_a_used_bin": float(np.median(raw[used])) if used.any() else None,
               "shift_to_the_large_bins_log2": round(shift, 4), "scatter_log2": None if spread is None else round(spread, 4),
               "serves": "the drawing of a chromosome; no segment, call or hypothesis"}
    args.json.write_text(json.dumps(summary, indent=1, sort_keys=True) + "\n")
    print(f"{args.sample}: {summary['bins_used']} of {summary['bins']} bins used, scatter {summary['scatter_log2']}, status {norm['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
