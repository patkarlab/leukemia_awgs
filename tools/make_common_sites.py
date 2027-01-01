#!/usr/bin/env python3
"""
make_common_sites.py

The common single-base sites at which bin/one_allele.py asks whether a sample shows both alleles, on GRCh38.
Made once, kept on the server, pinned by its checksum (assets/one_allele_reference_files.tsv).

  tools/make_common_sites.py --sites FOLDER --chain chm13v2-hg38.over.chain.gz --fasta hg38.fa \\
      --leave-out duplicated.txt.gz --leave-out-bed exclude.bed --out common_sites.GRCh38.npz

FOLDER holds one table for each chromosome, <chrom>.tsv: position (1-based), reference base, other base, count of the
other base, count of all, as bcftools query writes them from the sites of the 1000 Genomes Project on T2T-CHM13
(3,202 people, single bases, the rarer allele at 5 per cent or more).

Every site is carried to GRCh38 by the chain. It is kept if it lands on the same chromosome, if GRCh38 has one of its two
bases there, if no other site lands on the same place, and if it lies outside the regions left out (copies
inside the genome, where two places read as one, and the regions the copy number leaves out).

The file: for each chromosome the 0-based positions, both bases (the base of GRCh38 first) and the frequency of the second one
in steps of 1/200, and the length of the chromosome. The record beside it says what was left out at every step.
"""
import argparse
import gzip
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

__version__ = "0.1.0"
PAIR = {"A": "T", "C": "G", "G": "C", "T": "A"}


def opened(path):
    return gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)


def blocks(chain):
    """{chromosome: (start, end, target start, strand)} of the chains that stay on their chromosome; on the minus strand the
    target start is that of the first base, counted down."""
    out, on = {}, False
    with opened(chain) as fh:
        for line in fh:
            x = line.split()
            if not x:
                continue
            if x[0] == "chain":
                on = x[2] == x[7]
                here, there, strand, size, name = int(x[5]), int(x[10]), x[9], int(x[8]), x[2]
            elif on:
                n = int(x[0])
                out.setdefault(name, []).append((here, here + n, there if strand == "+" else size - 1 - there, 1 if strand == "+" else -1))
                if len(x) == 3:
                    here, there = here + n + int(x[1]), there + n + int(x[2])
    return {c: np.array(sorted(v), dtype=np.int64) for c, v in out.items()}


def lifted(pos, table):
    """Place on GRCh38 and strand of every 0-based position; -1 where the chain has none."""
    i = np.searchsorted(table[:, 0], pos, side="right") - 1
    ok = (i >= 0) & (pos < table[np.maximum(i, 0), 1])
    row = table[np.maximum(i, 0)]
    return np.where(ok, row[:, 2] + row[:, 3] * (pos - row[:, 0]), -1), row[:, 3]


def regions(duplicated, beds):
    out = {}
    for path, first in [(p, 1) for p in duplicated] + [(p, 0) for p in beds]:      # the table of UCSC has a column before the place
        with opened(path) as fh:
            for line in fh:
                if line.startswith(("#", "track", "browser")) or not line.strip():
                    continue
                c = line.rstrip("\n").split("\t")
                out.setdefault(c[first], []).append((int(c[first + 1]), int(c[first + 2])))
    joined = {}
    for c, v in out.items():
        m = []
        for a, b in sorted(v):
            if m and a <= m[-1][1]:
                m[-1][1] = max(m[-1][1], b)
            else:
                m.append([a, b])
        joined[c] = np.array(m, dtype=np.int64)
    return joined


def inside(pos, table):
    if table is None or not len(table):
        return np.zeros(len(pos), dtype=bool)
    i = np.searchsorted(table[:, 0], pos, side="right") - 1
    return (i >= 0) & (pos < table[np.maximum(i, 0), 1])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sites", required=True)
    ap.add_argument("--chain", required=True)
    ap.add_argument("--fasta", required=True)
    ap.add_argument("--leave-out", nargs="*", default=[], help="the table genomicSuperDups of the UCSC Genome Browser")
    ap.add_argument("--leave-out-bed", nargs="*", default=[])
    ap.add_argument("--source", default="", help="words for the record: where the sites come from")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    import pysam
    chain, left_out, fasta = blocks(a.chain), regions(a.leave_out, a.leave_out_bed), pysam.FastaFile(a.fasta)
    store, count = {}, dict.fromkeys(("read", "no place on GRCh38", "neither base on GRCh38", "two sites on one place", "in a region left out", "kept"), 0)
    for path in sorted(Path(a.sites).glob("chr*.tsv"), key=lambda p: (len(p.stem), p.stem)):
        name = path.stem
        rows = [x.split("\t") for x in path.read_text().splitlines()]
        rows = [r for r in rows if len(r[1]) == 1 and len(r[2]) == 1 and r[1] in PAIR and r[2] in PAIR]
        count["read"] += len(rows)
        pos = np.array([int(r[0]) - 1 for r in rows], dtype=np.int64)
        there, strand = lifted(pos, chain[name])
        seq, keep = fasta.fetch(name).upper(), []
        for r, p, s in zip(rows, there, strand):
            if p < 0:
                count["no place on GRCh38"] += 1
                continue
            one, two, f = r[1], r[2], int(r[3]) / int(r[4])
            if s < 0:
                one, two = PAIR[one], PAIR[two]
            base = seq[p]
            if base == two:
                one, two, f = two, one, 1 - f
            elif base != one:
                count["neither base on GRCh38"] += 1
                continue
            keep.append((int(p), ord(one), ord(two), round(f * 200)))
        keep = np.array(sorted(keep), dtype=np.int64)
        same = np.zeros(len(keep), dtype=bool)
        same[1:] |= keep[1:, 0] == keep[:-1, 0]
        same[:-1] |= keep[1:, 0] == keep[:-1, 0]
        count["two sites on one place"] += int(same.sum())
        keep = keep[~same]
        out = inside(keep[:, 0], left_out.get(name))
        count["in a region left out"] += int(out.sum())
        keep = keep[~out]
        count["kept"] += len(keep)
        store[f"{name}.pos"] = keep[:, 0].astype(np.int32)
        store[f"{name}.ref"], store[f"{name}.alt"], store[f"{name}.af200"] = (keep[:, i].astype(np.uint8) for i in (1, 2, 3))
        store[f"{name}.length"] = np.array(len(seq))
        print(name, len(rows), len(keep), flush=True)
    np.savez_compressed(a.out, **store)
    got = hashlib.sha256(Path(a.out).read_bytes()).hexdigest()
    Path(a.out).with_suffix(".record.json").write_text(json.dumps(dict(tool=f"make_common_sites.py {__version__}", source=a.source, sha256=got, sites=count), indent=1) + "\n")
    print(json.dumps(count))
    return 0


if __name__ == "__main__":
    sys.exit(main())
