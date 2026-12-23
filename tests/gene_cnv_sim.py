#!/usr/bin/env python3
"""
gene_cnv_sim.py

Small constructed alignments for the tests of the gene-level copy number
step (bin/call_gene_cnv.py). Nothing here is a real sample, a real gene or a
real coordinate: the contigs are short, the regions are named SIMA to
SIMX and every change is put in by hand, so that a test knows what the
step ought to find.

A sample is two copies of every contig (one of the contig named chrX, as in
a male). Reads are laid on each copy at random starts from a seeded
generator, so the same call always writes the same alignment. A change is
put on one copy:

  loss      the copy lacks the interval. A read that reaches the interval
            from the left carries it as a deletion and continues on the
            other side; no read starts inside it.
  gain      further copies of the interval: reads of those copies, cut at
            the ends of the interval (the rest of each read is soft-clipped).
  empty     no read of either copy overlaps the interval.

Reads carry no bases (SEQ is '*'): the step reads positions and CIGAR only.
"""
from __future__ import annotations

import random
from pathlib import Path

import pysam

CONTIGS = [("chr1", 450_000), ("chr2", 450_000), ("chr3", 450_000), ("chrX", 200_000)]

# name -> (contig, start, end). SIMU is in the panel and is never
# enriched: no sample has a read there.
PANEL = {
    "SIMA": ("chr1", 20_000, 220_000),
    "SIMB": ("chr1", 250_000, 330_000),
    "SIMC": ("chr1", 350_000, 420_000),
    "SIMD": ("chr2", 20_000, 140_000),
    "SIME": ("chr2", 160_000, 240_000),
    "SIMF": ("chr2", 260_000, 380_000),
    "SIMU": ("chr2", 400_000, 430_000),
    "SIMG": ("chr3", 20_000, 140_000),
    "SIMH": ("chr3", 160_000, 200_000),
    "SIMI": ("chr3", 220_000, 320_000),
    "SIMJ": ("chr3", 340_000, 430_000),
    "SIMX": ("chrX", 20_000, 150_000),
}
UNENRICHED = ("SIMU",)

# The changes of the tested sample and of the first run-mate.
LOSS_A = ("chr1", 100_000, 151_000)      # 51 bins of SIMA, one copy lost
GAIN_D = ("chr2", 70_000, 75_000)        # 5 bins of SIMD, two copies gained
GAIN_I = ("chr3", 260_000, 265_000)      # 5 bins of SIMI, one copy gained
EMPTY_H = ("chr3", 150_000, 210_000)     # all of SIMH, both copies lost
LOSS_G_MATE = ("chr3", 60_000, 90_000)   # 30 bins of SIMG, in a run-mate only

# Exons of two transcripts of SIMA. The longer one is what the step picks
# when no transcript is named; the shorter one stands for a named reference
# transcript. The loss covers exons 3 and 4 of the longer and exons 2 and 3 of
# the shorter, and neither of its ends lies within 10 kb of an exon boundary.
EXONS_LONG = [(30_000, 30_500), (60_000, 60_400), (120_000, 120_300), (130_000, 130_200),
              (180_000, 180_500), (210_000, 211_000)]
EXONS_SHORT = [(60_000, 60_400), (120_000, 120_300), (130_000, 130_200), (180_000, 180_500)]
# SIMD has one transcript; the gain covers its exon 2 exactly.
EXONS_D = [(30_000, 30_400), (71_000, 74_000), (120_000, 120_500)]

DEPTH_PER_COPY = 40.0
READ_MIN, READ_MAX = 3_000, 8_000
PAD = 12_000


def write_panel(path: Path) -> None:
    with open(path, "w") as out:
        for name, (chrom, start, end) in PANEL.items():
            out.write(f"{chrom}\t{start}\t{end}\t{name}\n")


def write_gff(path: Path) -> None:
    """A GFF with the two transcripts of SIMA and the one of SIMD."""
    rows = []

    def transcript(gene, tid, chrom, exons):
        rows.append((chrom, "sim", "mRNA", exons[0][0] + 1, exons[-1][1], ".", "+", ".",
                     f"ID={tid};gene={gene}"))
        for s, e in exons:
            rows.append((chrom, "sim", "exon", s + 1, e, ".", "+", ".", f"Parent={tid};gene={gene}"))

    transcript("SIMA", "rna-XM_000001.1", "chr1", EXONS_LONG)
    transcript("SIMA", "rna-NM_000001.2", "chr1", EXONS_SHORT)
    transcript("SIMD", "rna-NM_000002.1", "chr2", EXONS_D)
    with open(path, "w") as out:
        out.write("##gff-version 3\n")
        for r in rows:
            out.write("\t".join(str(x) for x in r) + "\n")


def islands():
    """Enriched stretches: every panel region but the unenriched ones, with a margin."""
    out = {}
    for name, (chrom, start, end) in PANEL.items():
        if name in UNENRICHED:
            continue
        out.setdefault(chrom, []).append((max(0, start - PAD), end + PAD))
    return out


def lay_reads(rng, start, end, depth):
    """Read intervals at random starts with the given mean depth over start..end."""
    mean_len = (READ_MIN + READ_MAX) / 2
    n = int(round(depth * (end - start + READ_MAX) / mean_len))
    reads = []
    for _ in range(n):
        s = rng.randrange(start - READ_MAX, end)
        reads.append((s, s + rng.randrange(READ_MIN, READ_MAX + 1)))
    return reads


def copy_reads(rng, chrom, length, losses, depth=DEPTH_PER_COPY):
    """Reads of one copy of a contig as (start, cigar tuples); losses are intervals it lacks."""
    M, D = 0, 2
    out = []
    for i_start, i_end in islands().get(chrom, []):
        for s, e in lay_reads(rng, i_start, min(i_end, length), depth):
            s, e = max(s, 0), min(e, length)
            if e - s < 500:
                continue
            hit = [iv for iv in losses if s < iv[1] and iv[0] < e]
            if not hit:
                out.append((s, [(M, e - s)]))
                continue
            a, b = hit[0]
            if a <= s:                      # the read would start inside what this copy lacks
                continue
            right = min(e - a, length - b)
            if right < 1:
                out.append((s, [(M, a - s)]))
            else:
                out.append((s, [(M, a - s), (D, b - a), (M, right)]))
    return out


def gain_reads(rng, interval, depth=DEPTH_PER_COPY):
    """Reads of one further copy of an interval, cut at its ends."""
    M, S = 0, 4
    a, b = interval
    out = []
    for s, e in lay_reads(rng, a, b, depth):
        cs, ce = max(s, a), min(e, b)
        if ce - cs < 1:
            continue
        cigar = []
        if cs > s:
            cigar.append((S, cs - s))
        cigar.append((M, ce - cs))
        if e > ce:
            cigar.append((S, e - ce))
        out.append((cs, cigar))
    return out


def write_sample(path: Path, seed: int, losses=(), gains=(), empties=(), x_copies=1) -> None:
    """One alignment. losses, empties: lists of (contig, start, end); gains: lists of
    (contig, start, end, further copies)."""
    rng = random.Random(seed)
    header = pysam.AlignmentHeader.from_dict({
        "HD": {"VN": "1.6", "SO": "coordinate"},
        "SQ": [{"SN": c, "LN": n} for c, n in CONTIGS]})
    serial = 0
    with pysam.AlignmentFile(str(path), "wb", header=header) as out:
        for tid, (chrom, length) in enumerate(CONTIGS):
            copies = x_copies if chrom == "chrX" else 2
            reads = []
            for copy in range(copies):
                lost = [(a, b) for c, a, b in losses if c == chrom] if copy == 0 else []
                reads.extend(copy_reads(rng, chrom, length, lost))
            for c, a, b, further in gains:
                if c == chrom:
                    for _ in range(further):
                        reads.extend(gain_reads(rng, (a, b)))
            for c, a, b in empties:
                if c == chrom:
                    reads = [r for r in reads
                             if not (r[0] < b and a < r[0] + sum(n for op, n in r[1] if op != 4))]
            reads.sort(key=lambda r: (r[0], len(r[1]), r[1][0][1]))
            for start, cigar in reads:
                seg = pysam.AlignedSegment(header)
                serial += 1
                seg.query_name = f"read{serial}"
                seg.flag = 0
                seg.reference_id = tid
                seg.reference_start = start
                seg.mapping_quality = 60
                seg.cigartuples = cigar
                out.write(seg)
    pysam.index(str(path))


def write_run(folder: Path) -> dict:
    """The tested sample and two run-mates, the panel and the annotation."""
    folder.mkdir(parents=True, exist_ok=True)
    paths = {"panel": folder / "panel.bed", "gff": folder / "annotation.gff",
             "sample": folder / "sample.bam", "mate1": folder / "mate1.bam",
             "mate2": folder / "mate2.bam"}
    write_panel(paths["panel"])
    write_gff(paths["gff"])
    write_sample(paths["sample"], 11, losses=[LOSS_A], gains=[GAIN_D + (2,), GAIN_I + (1,)],
                 empties=[EMPTY_H])
    write_sample(paths["mate1"], 12, losses=[LOSS_G_MATE])
    write_sample(paths["mate2"], 13)
    return paths
