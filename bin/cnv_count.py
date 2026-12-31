#!/usr/bin/env python3
"""
cnv_count.py

One alignment counted over the fixed bins of a panel (bin/derive_cnv_bins.py). A normal is counted once and never again:
a new normal means one more file of counts and a new pool (bin/cnv_pool.py), and no new alignment.

For each bin:

  aligned_bases  bases of reads of min_mapq or more, by the counting step of the pipeline (panel_depth.counted): the M, = and X
                 blocks, supplementary alignments included. A deletion inside a read has no depth
  all_bases      the same of every read, whatever its mapping quality. The two together say what share is placed uniquely
  reads          of an exon bin: the molecules with aligned bases over exon_read_share_pct of it or more. A molecule counts once.
                 '.' for any other bin. bin/cnv_exome_depth.py reads this and not a count of its own: reads that only touch
                 an exon, or pass over it with a deletion, do not show it

The head names the bins by their checksum, the mapping quality, and nothing of the sample.

Dependencies: pysam and numpy.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cnv_normals
import panel_depth

__version__ = "0.1.0"
RULES = ("min_mapq", "exon_read_share_pct")
COLUMNS = ["chrom", "start", "end", "aligned_bases", "all_bases", "reads"]
NONE = "."


def runs(rows):
    """The bins in runs that follow each other without a gap: [(chrom, [(start, end, kind)])]."""
    out = []
    for chrom, start, end, kind in rows:
        if out and out[-1][0] == chrom and out[-1][1][-1][1] == start:
            out[-1][1].append((start, end, kind))
        else:
            out.append((chrom, [(start, end, kind)]))
    return out


def molecules_over(bam, chrom, spans, min_mapq, share_pct):
    """For each span the molecules with aligned bases over share_pct of it or more."""
    import numpy as np
    first = np.array([s for s, _ in spans])
    last = np.array([e for _, e in spans])
    have = [{} for _ in spans]
    for read in bam.fetch(chrom, int(first[0]), int(last.max())):
        if read.is_unmapped or read.is_secondary or read.mapping_quality < min_mapq:
            continue
        lo = int(np.searchsorted(last, read.reference_start, side="right"))
        hi = int(np.searchsorted(first, read.reference_end, side="left"))
        if lo >= hi:
            continue
        blocks = np.array(read.get_blocks())
        for i in range(lo, hi):
            n = int(np.clip(np.minimum(blocks[:, 1], last[i]) - np.maximum(blocks[:, 0], first[i]), 0, None).sum())
            if n:
                have[i][read.query_name] = have[i].get(read.query_name, 0) + n
    return [sum(1 for n in h.values() if n * 100 >= share_pct * (e - s)) for h, (s, e) in zip(have, spans)]


BAM = None


def begin(path):
    global BAM
    import pysam
    BAM = pysam.AlignmentFile(path, "rb")


def one(job):
    chrom, bins, rules = job
    if chrom not in BAM.references:
        return [NONE] * len(bins), [NONE] * len(bins), [NONE] * len(bins)
    starts, end = [b[0] for b in bins], bins[-1][1]
    unique = panel_depth.counted(BAM, chrom, starts, end, rules["min_mapq"])
    every = panel_depth.counted(BAM, chrom, starts, end, 0)
    reads = [NONE] * len(bins)
    exons = [i for i, b in enumerate(bins) if b[2] == "exon"]
    if exons:
        for i, n in zip(exons, molecules_over(BAM, chrom, [bins[i][:2] for i in exons], rules["min_mapq"], rules["exon_read_share_pct"])):
            reads[i] = n
    return unique, every, reads


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bam", required=True, type=Path)
    ap.add_argument("--bins", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    _head, columns, rows = cnv_normals.read_table(a.bins, cnv_normals.BIN_COLUMNS)
    at = {c: i for i, c in enumerate(columns)}
    bins = [(r[at["chrom"]], int(r[at["start"]]), int(r[at["end"]]), r[at["kind"]]) for r in rows]
    # long runs in pieces, so that the work spreads evenly
    jobs = []
    for chrom, run in runs(bins):
        for i in range(0, len(run), 200):
            jobs.append((chrom, run[i:i + 200], rules))
    with ProcessPoolExecutor(a.threads, initializer=begin, initargs=(str(a.bam),)) as ex:
        parts = list(ex.map(one, jobs, chunksize=4))
    out, n = [], 0
    for (chrom, run, _), (unique, every, reads) in zip(jobs, parts):
        for (start, end, _kind), u, e, r in zip(run, unique, every, reads):
            out.append((chrom, start, end, u, e, r))
            n += 1
    if [b[:3] for b in bins] != [o[:3] for o in out]:
        raise cnv_normals.CnvError("the counts do not follow the bins")
    cnv_normals.write_table(a.out, {cnv_normals.KEY: cnv_normals.content_sha256(a.bins), **{k: rules[k] for k in RULES}}, COLUMNS, out)
    print(f"{n:,} bins counted")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
