#!/usr/bin/env python3
"""
derive_cnv_bins.py

The fixed bins of a panel on one reference, for copy number read against normals.

Target bins lie inside the regions of the panel. Each exon of the reference transcript of a gene of the panel has a
bin of its own; the stretches between exons and beside them are cut into equal bins. The ends of a region are
left out (trim_bp), unless an exon lies there: that bin stays and says so (note "edge").

Background bins lie outside. Left out are a zone around each region (background_zone_bp: a read that begins outside
and reaches the region is sequenced whole, so the depth is higher there), stretches without sequence (gaps, and the copy of
the pseudoautosomal regions that is masked on Y), and every stretch of the files of --leave-out (centromeres and
satellites, duplicated regions, telomeres). Single repeats cannot be left out, half of the genome is made of them:
each bin says what share of it they fill.

Written: the bins, with the share of G and C, of masked bases and of repeats; and a table of the exons and genes with the
bins that belong to them. The head of the bins names what they were made from. The checksum of the bin file (cnv_bins_sha256)
stands in the head of every count, reference and result made with them, and a reader stops where it is another.

Which share of the alignments at a bin is placed uniquely is measured on the normals and stands in the counts.

Dependencies: numpy and pysam.
"""
from __future__ import annotations

import argparse
import gzip
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cnv_normals
import panel_depth
import panel_labels

__version__ = "0.1.0"
RULES = ("trim_bp", "background_zone_bp", "target_bin_bp", "exon_bin_min_bp", "background_bin_bp", "background_bin_min_bp")


def merged(spans):
    out = []
    for lo, hi in sorted(spans):
        if out and lo <= out[-1][1]:
            out[-1][1] = max(out[-1][1], hi)
        elif hi > lo:
            out.append([lo, hi])
    return [tuple(x) for x in out]


def without(lo, hi, holes):
    """The parts of lo to hi that no hole covers; holes sorted and merged."""
    out = []
    for a, b in holes:
        if b <= lo:
            continue
        if a >= hi:
            break
        if a > lo:
            out.append((lo, a))
        lo = max(lo, b)
    if lo < hi:
        out.append((lo, hi))
    return out


def tiles(lo, hi, size):
    """lo to hi in equal pieces not longer than size."""
    n = max(1, -(-(hi - lo) // size))
    cut = [lo + (hi - lo) * i // n for i in range(n + 1)]
    return list(zip(cut, cut[1:]))


def exons_of(path):
    """{gene: [(chrom, start, end, number)]} of a table of transcript exons (bin/derive_transcript_exons.py)."""
    out = {}
    columns = None
    with gzip.open(path, "rt") as fh:
        for line in fh:
            if line.startswith("#"):
                continue
            f = line.rstrip("\n").split("\t")
            if columns is None:
                columns = f
                continue
            r = dict(zip(columns, f))
            starts, ends = r["exon_starts"].split(","), r["exon_ends"].split(",")
            out.setdefault(r["gene"].upper(), []).extend((r["chrom"], int(s), int(e), i) for i, (s, e) in enumerate(zip(starts, ends), 1))
    return out


def target_bins(regions, genes, exons, rules):
    """([(chrom, start, end, region, kind, note)], [(gene, exon, chrom, start, end, region)])"""
    trim, size, least = rules["trim_bp"], rules["target_bin_bp"], rules["exon_bin_min_bp"]
    bins, units = [], []
    for chrom, start, end, name in regions:
        inside = []
        for gchrom, _gs, _ge, gene in genes:
            if gchrom != chrom or _ge <= start or _gs >= end:
                continue
            for echrom, lo, hi, number in exons.get(gene.upper(), []):
                if echrom == chrom and lo >= start and hi <= end:
                    inside.append((lo, hi))
                    units.append((gene, number, chrom, lo, hi, name))
        wide = []
        for lo, hi in inside:
            more = max(0, least - (hi - lo))
            wide.append((max(start, lo - more // 2), min(end, hi + more - more // 2)))
        wide = merged(wide)
        lo, hi = start + trim, end - trim
        if hi - lo < size:
            lo, hi = start, end
        cut = [(a, b, "exon", "edge" if a < start + trim or b > end - trim else "") for a, b in wide]
        for a, b in without(lo, hi, wide):
            if b - a >= least:
                cut += [(x, y, "between", "") for x, y in tiles(a, b, size)]
        bins += [(chrom, a, b, name, kind, note) for a, b, kind, note in sorted(cut)]
    return bins, sorted(set(units), key=lambda u: (u[2], u[3], u[0], u[1]))


def background_bins(chrom, length, regions, holes, rules):
    zone, size, least = rules["background_zone_bp"], rules["background_bin_bp"], rules["background_bin_min_bp"]
    taken = merged([(s - zone, e + zone) for c, s, e, _ in regions if c == chrom] + holes)
    out = []
    for lo, hi in without(0, length, taken):
        if hi - lo >= least:
            out += [(chrom, a, b, "background", "background", "") for a, b in tiles(lo, hi, size)]
    return out


def bed_spans(path, chrom):
    import numpy as np
    out = []
    with (gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)) as fh:
        key = chrom + "\t"
        for line in fh:
            if line.startswith(key):
                f = line.split("\t", 3)
                out.append((int(f[1]), int(f[2])))
    return np.array(out, dtype=np.int64).reshape(-1, 2)


def masked_runs(sequence, least=1000):
    """Stretches of N of `least` bases or more."""
    import numpy as np
    n = np.frombuffer(sequence.upper().encode(), dtype="S1") == b"N"
    edge = np.flatnonzero(np.diff(np.concatenate(([0], n.view(np.int8), [0]))))
    return [(int(a), int(b)) for a, b in edge.reshape(-1, 2) if b - a >= least]


def one_chromosome(job):
    import numpy as np
    import pysam
    chrom, fasta, regions, targets, leave_out, repeats, rules = job
    with pysam.FastaFile(fasta) as fa:
        sequence = fa.fetch(chrom)
    length = len(sequence)
    holes = masked_runs(sequence)
    for path in leave_out:
        holes += [(int(a), int(b)) for a, b in bed_spans(path, chrom)]
    bins = targets + background_bins(chrom, length, regions, merged(holes), rules)
    base = np.frombuffer(sequence.upper().encode(), dtype="S1")
    gc = np.concatenate(([0], np.cumsum((base == b"G") | (base == b"C"))))
    n = np.concatenate(([0], np.cumsum(base == b"N")))
    spans = merged([(int(a), int(b)) for a, b in bed_spans(repeats, chrom)])
    flag = np.zeros(length + 1, dtype=np.int32)
    for a, b in spans:
        flag[a] += 1
        flag[b] -= 1
    rep = np.concatenate(([0], np.cumsum(np.cumsum(flag[:length]))))
    out = []
    for c, a, b, name, kind, note in sorted(bins, key=lambda x: (x[1], x[2])):
        known = (b - a) - (n[b] - n[a])
        out.append((c, a, b, name, kind, note, f"{(gc[b] - gc[a]) / known if known else 0:.4f}", f"{(n[b] - n[a]) / (b - a):.4f}", f"{(rep[b] - rep[a]) / (b - a):.4f}"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--panel-bed", required=True, type=Path)
    ap.add_argument("--genes-bed", required=True, type=Path, help="the genes of the panel on the same reference")
    ap.add_argument("--transcripts", required=True, type=Path, help="bin/derive_transcript_exons.py on the same reference")
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--leave-out", nargs="+", default=[], type=Path, help="stretches without background bins")
    ap.add_argument("--repeats", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--chromosomes", nargs="+", default=[f"chr{x}" for x in [*range(1, 23), "X", "Y"]])
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out-bins", required=True, type=Path)
    ap.add_argument("--out-exons", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = ap.parse_args(argv)
    rules = cnv_normals.read_rules(a.rules, RULES)
    regions = panel_depth.panel_regions(a.panel_bed)
    genes = [(c, s, e, g) for c, s, e, label in panel_depth.panel_regions(a.genes_bed) for g in panel_labels.token_list(label)]
    targets, units = target_bins(regions, genes, exons_of(a.transcripts), rules)
    jobs = [(c, str(a.reference), regions, [t for t in targets if t[0] == c], a.leave_out, a.repeats, rules) for c in a.chromosomes]
    with ProcessPoolExecutor(a.threads) as ex:
        rows = [r for part in ex.map(one_chromosome, jobs) for r in part]
    head = {"panel_sha256": panel_depth.sha256_of(a.panel_bed), "transcripts_sha256": panel_depth.sha256_of(a.transcripts),
            "left_out": " ".join(f"{p.name}:{panel_depth.sha256_of(p)[:12]}" for p in a.leave_out) or "none",
            **{k: rules[k] for k in RULES}}
    cnv_normals.write_table(a.out_bins, head, cnv_normals.BIN_COLUMNS, rows)
    key = {"cnv_bins_sha256": cnv_normals.content_sha256(a.out_bins)}
    cnv_normals.write_table(a.out_exons, key, cnv_normals.EXON_COLUMNS, units)
    kinds = {}
    for r in rows:
        kinds.setdefault(r[4], []).append(r[2] - r[1])
    print("; ".join(f"{k}: {len(v):,} bins, {sum(v) / 1e6:.1f} Mb" for k, v in sorted(kinds.items()))
          + f"; {len(units):,} exons of {len({u[0] for u in units})} genes; bins {key['cnv_bins_sha256'][:12]}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, panel_depth.DepthError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
