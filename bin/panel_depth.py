#!/usr/bin/env python3
"""
panel_depth.py
==============

The depth of one alignment over bins that a file gives, counted once and read
by every step that needs it.

  bins    writes the bins of a panel BED: whole bins of --binsize from the
          start of each region, as call_gene_cnv.py cuts them. The rest of a
          region that does not fill a bin is no bin; a region shorter than one
          bin is one bin, which ends where the region ends.
  count   counts one alignment over the bins of such a file. It makes no bins
          of its own: any table of the same columns is counted the same way.

What is counted: the aligned bases (the M, = and X blocks) that the reads of
--min-mapq or more have inside a bin, supplementary alignments included,
secondary ones left out. A deletion inside a read has no depth: see bin_depth
of call_gene_cnv.py for why. The table holds that number of bases, a whole
number, so nothing is rounded; the depth of a bin is the number over the
bin size. A bin on a contig the alignment does not have holds '.'.

The head of both tables names what the numbers rest on: the panel file by its
checksum, the bin size and, of a count, the mapping quality. A reader asks for
all three (read_depth, check_head) and stops where one differs, so that tables
made in different ways are never set against each other. The head names no
sample and no path.

Dependencies: pysam and numpy, for count alone.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import sys
from pathlib import Path

__version__ = "0.1.0"

BIN_COLUMNS = ["chrom", "start", "end", "region"]
DEPTH_COLUMNS = BIN_COLUMNS + ["aligned_bases"]
HEAD = ("panel_sha256", "binsize", "min_mapq")
ABSENT = "."                          # the alignment does not have the contig


class DepthError(ValueError):
    pass


def sha256_of(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def panel_regions(path) -> list:
    """[(chrom, start, end, name)] of a panel BED, as call_gene_cnv.load_panel reads it."""
    out = []
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.startswith(("#", "track")):
            continue
        f = line.split("\t")
        if len(f) >= 4:
            out.append((f[0], int(f[1]), int(f[2]), f[3]))
    return out


def bins_of(regions, binsize) -> list:
    out = []
    for chrom, start, end, name in regions:
        for b in range(max(1, (end - start) // binsize)):
            lo = start + b * binsize
            out.append((chrom, lo, min(lo + binsize, end), name))
    return out


# ------------------------------------------------------------------- the files

def opened(path, mode):
    return gzip.open(path, mode) if str(path).endswith(".gz") else open(path, mode)


def write_table(path, head, columns, rows):
    def lines():
        for key in HEAD:
            if key in head:
                yield f"#{key}={head[key]}\n"
        yield "\t".join(columns) + "\n"
        for row in rows:
            yield "\t".join(str(c) for c in row) + "\n"
    text = "".join(lines()).encode()
    if str(path).endswith(".gz"):     # no time and no name in the head of the gzip: same numbers, same file
        with open(path, "wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as fh:
            fh.write(text)
    else:
        Path(path).write_bytes(text)


def read_table(path, columns):
    """(head, rows) of a table this script wrote."""
    head, rows, seen = {}, [], False
    with opened(path, "rt") as fh:
        for n, line in enumerate(fh, 1):
            line = line.rstrip("\n")
            if not seen and line.startswith("#"):
                key, _, value = line[1:].partition("=")
                head[key] = value
            elif not seen:
                if line.split("\t") != columns:
                    raise DepthError(f"{Path(path).name}: the columns are not {', '.join(columns)}")
                seen = True
            else:
                row = line.split("\t")
                if len(row) != len(columns):
                    raise DepthError(f"{Path(path).name}, line {n}: {len(row)} cells, {len(columns)} expected")
                rows.append(row)
    if not rows:
        raise DepthError(f"{Path(path).name}: no bins")
    return head, rows


def check_head(name, head, wanted):
    """Stops where a table does not rest on what the reader works with."""
    for key, value in wanted.items():
        if head.get(key) != str(value):
            raise DepthError(f"{name}: {key} is {head.get(key, 'not stated')}, and {value} is needed: "
                             "depth counted in another way is not compared")


def read_depth(path, wanted) -> dict:
    """{bins: {(chrom, start): depth}, region: {(chrom, start): name}} of a counted
    table, the shape of call_gene_cnv.sample_bins."""
    head, rows = read_table(path, DEPTH_COLUMNS)
    check_head(Path(path).name, head, wanted)
    binsize = int(head["binsize"])
    bins, region = {}, {}
    for chrom, start, _end, name, bases in rows:
        if bases != ABSENT:
            bins[(chrom, int(start))] = int(bases) / binsize
            region[(chrom, int(start))] = name
    return {"bins": bins, "region": region}


# ----------------------------------------------------------------- the counting

def stretches(rows):
    """The bins in runs that follow each other without a gap: [(chrom, [starts], end)]."""
    out = []
    for chrom, start, end, _name in rows:
        start, end = int(start), int(end)
        if end <= start:
            raise DepthError(f"a bin of {chrom} ends at or before its start ({start}, {end})")
        if out and out[-1][0] == chrom and out[-1][2] == start:
            out[-1][1].append(start)
            out[-1][2] = end
        else:
            out.append([chrom, [start], end])
    return out


def counted(bam, chrom, starts, end, min_mapq):
    """The aligned bases inside each bin of one run, whole numbers."""
    import numpy as np
    edges = np.array([*starts, end], dtype=np.int64)
    first, last = [], []
    for read in bam.fetch(chrom, starts[0], end):
        if read.is_unmapped or read.is_secondary or read.mapping_quality < min_mapq:
            continue
        for lo, hi in read.get_blocks():
            if hi > lo:
                first.append(lo)
                last.append(hi)

    def before(points):
        """For every edge the sum of (edge - point) over the points left of it."""
        points = np.sort(np.array(points, dtype=np.int64))
        left = np.searchsorted(points, edges, side="left")
        total = np.concatenate(([0], np.cumsum(points)))
        return edges * left - total[left]
    # aligned bases left of an edge = what the blocks begun there would hold, less what lies past their ends
    return [int(x) for x in np.diff(before(first) - before(last))]


def count(bam_path, rows, min_mapq, threads=1) -> list:
    import pysam
    out = []
    with pysam.AlignmentFile(str(bam_path), "rb", threads=threads) as bam:
        there = set(bam.references)
        for chrom, starts, end in stretches(rows):
            out += counted(bam, chrom, starts, end, min_mapq) if chrom in there else [ABSENT] * len(starts)
    return [(*row, n) for row, n in zip(rows, out)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="what", required=True)
    b = sub.add_parser("bins", help="write the bins of a panel BED")
    b.add_argument("--panel-bed", required=True, type=Path)
    b.add_argument("--binsize", required=True, type=int)
    b.add_argument("--out", required=True, type=Path)
    c = sub.add_parser("count", help="count one alignment over the bins of a file")
    c.add_argument("--bam", required=True, type=Path)
    c.add_argument("--bins", required=True, type=Path)
    c.add_argument("--min-mapq", required=True, type=int)
    c.add_argument("--threads", type=int, default=1, help="threads that unpack the alignment [1]")
    c.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        if args.what == "bins":
            if args.binsize < 1:
                raise DepthError("--binsize is a whole number of bases, 1 or more")
            rows = bins_of(panel_regions(args.panel_bed), args.binsize)
            if not rows:
                raise DepthError(f"no regions in {args.panel_bed.name}")
            write_table(args.out, {"panel_sha256": sha256_of(args.panel_bed), "binsize": args.binsize}, BIN_COLUMNS, rows)
        else:
            head, rows = read_table(args.bins, BIN_COLUMNS)
            for key in ("panel_sha256", "binsize"):
                if key not in head:
                    raise DepthError(f"{args.bins.name}: the head does not state {key}")
            rows = count(args.bam, rows, args.min_mapq, args.threads)
            write_table(args.out, {**head, "min_mapq": args.min_mapq}, DEPTH_COLUMNS, rows)
        sys.stderr.write(f"panel_depth: {args.what}: {len(rows)} bins\n")
    except (DepthError, OSError, ValueError) as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
