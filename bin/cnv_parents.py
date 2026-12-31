#!/usr/bin/env python3
"""
cnv_parents.py

The molecules of the regions of a panel with the parent each comes from: the reading of allele fractions, on phased variants.

A B-allele fraction reads one site at a time. A long read carries several heterozygous sites, and where the variants are phased every
molecule can be given to one of the two copies of the chromosome. A piece that one copy has lost is then read by the molecules of
that copy alone, also where the piece itself holds no heterozygous site.

  1. On GRCh38, where the variants were called and phased, each molecule is given to a copy (1 or 2) of its phase set by the
     alleles it has at the phased heterozygous single bases: parent_site_share_pct of its sites or more have to agree.
  2. On the reference of the bins, the alignments of the same molecules are written with their copy. An alignment is cut where a
     deletion of parent_gap_bp or more lies inside it, so that a molecule has no part in a piece it does not have.

Written: a table with a row for each piece of an alignment: region, start, end, a number for the molecule, its phase set and
copy ('.' where none could be given: no heterozygous site on it, or sites that disagree). No name of a read stands in it.
"1" and "2" mean nothing beyond their phase set. balance() reads an interval from the table.

A region is found on GRCh38 by its name; a region that GRCh38 does not have is written without copies.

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
RULES = ("min_mapq", "parent_gap_bp", "parent_site_share_pct", "parent_base_min_quality")
COLUMNS = ["region", "chrom", "start", "end", "molecule", "phase_set", "copy"]
SKIPPED = 0xF04                          # unmapped, secondary, failed, duplicate, supplementary
NONE = "."


def phased_sites(vcf, chrom, start, end):
    """[(position from 0, reference base, other base, copy that has the other base, phase set)] of the phased heterozygous single bases."""
    out = []
    for v in vcf.fetch(chrom, max(0, start), end):
        if len(v.ref) != 1 or not v.alts or len(v.alts) != 1 or len(v.alts[0]) != 1 or list(v.filter) not in (["PASS"], []):
            continue
        s = v.samples[0]
        if not s.phased or sorted(s["GT"]) != [0, 1] or s.get("PS") is None:
            continue
        out.append((v.start, v.ref.upper(), v.alts[0].upper(), 1 if s["GT"][0] == 1 else 2, s["PS"]))
    return out


def alleles(bam, chrom, start, end, sites, min_mapq, min_quality):
    """{molecule: [(index of the site, copy whose allele it has)]} of the primary alignments."""
    import numpy as np
    out = {}
    if not sites:
        return out
    where = np.array([s[0] for s in sites])
    for read in bam.fetch(chrom, start, end):
        if read.flag & SKIPPED or read.mapping_quality < min_mapq:
            continue
        lo, hi = np.searchsorted(where, (read.reference_start, read.reference_end))
        if lo == hi:
            continue
        sequence, quality = read.query_sequence, read.query_qualities
        got, i, at, here = [], int(lo), read.reference_start, 0
        for op, n in read.cigartuples:
            if op in (0, 7, 8):
                while i < hi and where[i] < at + n:
                    q = here + int(where[i]) - at
                    if quality is None or quality[q] >= min_quality:
                        base = sequence[q].upper()
                        if base == sites[i][2]:
                            got.append((i, sites[i][3]))
                        elif base == sites[i][1]:
                            got.append((i, 3 - sites[i][3]))
                    i += 1
                at += n
                here += n
            elif op in (2, 3):
                at += n
                while i < hi and where[i] < at:
                    i += 1
            elif op in (1, 4):
                here += n
            if i >= hi:
                break
        if got:
            out[read.query_name] = got
    return out


def copy_of(got, sites, share_pct):
    """(phase set, copy) of one molecule from its alleles, or None."""
    sets = {}
    for i, copy in got:
        sets.setdefault(sites[i][4], [0, 0])[copy - 1] += 1
    phase_set, n = max(sets.items(), key=lambda kv: (sum(kv[1]), -kv[0]))
    return (phase_set, 1 if n[0] > n[1] else 2) if max(n) * 100 >= share_pct * sum(n) and n[0] != n[1] else None


def pieces(bam, chrom, start, end, min_mapq, gap):
    """[(molecule, start, end)] of the alignments over a stretch, cut at deletions of `gap` bases or more."""
    out = []
    for read in bam.fetch(chrom, start, end):
        if read.is_unmapped or read.is_secondary or read.mapping_quality < min_mapq:
            continue
        lo = at = read.reference_start
        for op, n in read.cigartuples:
            if op in (0, 7, 8):
                at += n
            elif op in (2, 3):
                if n >= gap:
                    if at > lo:
                        out.append((read.query_name, lo, at))
                    lo = at + n
                at += n
        if at > lo:
            out.append((read.query_name, lo, at))
    return [(name, a, b) for name, a, b in out if b > start and a < end]


FILES = {}


def begin(bam, hg38, vcf):
    import pysam
    FILES.update(bam=pysam.AlignmentFile(bam, "rb"), hg38=pysam.AlignmentFile(hg38, "rb"), vcf=pysam.VariantFile(vcf))


def one(job):
    (chrom, start, end, name), partner, rules = job
    copies, n_sites = {}, 0
    if partner:
        sites = phased_sites(FILES["vcf"], *partner[:3]) if partner[0] in FILES["vcf"].header.contigs else []
        n_sites = len(sites)
        for molecule, got in alleles(FILES["hg38"], *partner[:3], sites, rules["min_mapq"], rules["parent_base_min_quality"]).items():
            copy = copy_of(got, sites, rules["parent_site_share_pct"])
            if copy:
                copies[molecule] = copy
    number, out = {}, []
    for molecule, a, b in pieces(FILES["bam"], chrom, start, end, rules["min_mapq"], rules["parent_gap_bp"]):
        n = number.setdefault(molecule, len(number) + 1)
        out.append((name, chrom, a, b, n, *copies.get(molecule, (NONE, NONE))))
    return out, n_sites


def balance(rows, start, end, least_bp=1):
    """The two copies over an interval, from the rows (start, end, molecule, phase set, copy) of its region:
    (weight of the larger copy, of the smaller, z, share of the molecules with a copy, molecules).

    Every molecule weighs the bases it has inside. Were both copies there alike, the difference of the two weights in one phase set has a
    spread of the root of the sum of the squared weights; z is the difference over that spread. Copies of different phase sets cannot be
    set against each other: each set gives its own larger and smaller copy, and their z are joined as the root of the mean square.
    """
    weight, sets, seen = {}, {}, {}
    for a, b, molecule, phase_set, copy in rows:
        n = min(b, end) - max(a, start)
        if n > 0:
            weight[molecule] = weight.get(molecule, 0) + n
            seen[molecule] = (phase_set, copy)
    weight = {m: w for m, w in weight.items() if w >= least_bp}
    for m, w in weight.items():
        phase_set, copy = seen[m]
        if copy != NONE:
            s = sets.setdefault(phase_set, [0, 0, 0])
            s[int(copy) - 1] += w
            s[2] += w * w
    total = sum(weight.values())
    if not sets:
        return 0, 0, None, 0.0, len(weight)
    larger, smaller = sum(max(s[:2]) for s in sets.values()), sum(min(s[:2]) for s in sets.values())
    z = (sum((s[0] - s[1]) ** 2 / s[2] for s in sets.values()) / len(sets)) ** 0.5
    return larger, smaller, z, (larger + smaller) / total, len(weight)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bam", required=True, type=Path, help="the alignment to the reference of the bins")
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--hg38-bam", required=True, type=Path)
    ap.add_argument("--hg38-panel-bed", required=True, type=Path)
    ap.add_argument("--phased-vcf", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    partner = {r[3]: r for r in panel_depth.panel_regions(a.hg38_panel_bed)}
    regions = panel_depth.panel_regions(a.panel_bed)
    order = sorted(range(len(regions)), key=lambda i: regions[i][1] - regions[i][2])        # the long ones first
    with ProcessPoolExecutor(a.threads, initializer=begin, initargs=(str(a.bam), str(a.hg38_bam), str(a.phased_vcf))) as ex:
        done = dict(zip(order, ex.map(one, [(regions[i], partner.get(regions[i][3]), rules) for i in order])))
    rows = [r for i in range(len(regions)) for r in done[i][0]]
    given = sum(r[6] != NONE for r in rows)
    cnv_normals.write_table(a.out, {"panel_sha256": panel_depth.sha256_of(a.panel_bed), **{k: rules[k] for k in RULES}}, COLUMNS, rows)
    print(f"{len(rows):,} pieces in {len(regions)} regions; {100 * given / max(1, len(rows)):.0f} per cent with a copy; "
          f"{sum(d[1] for d in done.values()):,} phased sites; {sum(1 for r in regions if r[3] not in partner)} regions that GRCh38 does not have")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
