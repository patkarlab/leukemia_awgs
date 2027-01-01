#!/usr/bin/env python3
"""
measure_cnv_junctions.py

Does a caller see the junction of a small loss? Losses made in the reads of a normal, which are aligned again and called by the callers of the
pipeline (docs/copy_number_normals/WORK_2.md, point 7). tools/measure_cnv_changes.py takes for granted that every junction is seen that enough
molecules cross; this tool gives the share that is.

  make    cuts a piece out of the reads of one copy of the chromosome, in a share of the cells, and writes the reads of the regions of the genes
          as the sequencer gives them: not aligned. Beside it a table of what was made.
  count   looks for each made loss in the files of the callers and in the structural table of the pipeline.

A molecule is given to a copy of the chromosome as in bin/cnv_parents.py; one without a copy is given to one at random. Of the molecules of copy 1
that reach into the piece the share of the cells is picked. From a picked read the bases are taken out that are aligned inside the piece, in
whatever alignment of the read they lie; what is left is joined. A read that lies inside the piece as a whole, or of which less than
--least-bp is left, is gone. No other base changes: the errors of the sequencer stay as they are, and the aligner finds the junction or
does not.

A junction counts as found by a caller where it has a record with an end within --near bases of each edge, whatever its filter says, and as
in the structural table where that table has such a deletion. Molecules are those of the made reads with junction_flank_bp or more
on each side.

The list of the genes stays beside the panel, and the made reads stay on the server. Dependencies: numpy and pysam.
"""
from __future__ import annotations

import argparse
import gzip
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "bin"), str(REPO / "tools")]

import cnv_normals                       # noqa: E402
import cnv_parents                       # noqa: E402
import measure_cnv_changes as made_by_hand                       # noqa: E402
import panel_depth                       # noqa: E402

AROUND = 20000                           # bases to each side of a region whose reads come along
MADE_COLUMNS = ["gene", "region", "size", "cells_pct", "chrom", "start", "end", "length_bp", "molecules", "picked", "gone"]
CALLERS = ("sniffles", "cutesv", "severus", "savana", "nanomonsv")


def aligned(read):
    """[(start in the read, its end, start on the reference, its end)] of the blocks of an alignment, counted on the read as it was sequenced."""
    at, here, blocks = read.reference_start, 0, []
    for op, n in read.cigartuples:
        if op in (0, 7, 8):
            blocks.append((here, here + n, at, at + n))
            at, here = at + n, here + n
        elif op in (2, 3):
            at += n
        elif op in (1, 4, 5):
            here += n
    return [(here - b, here - a, s, e) for a, b, s, e in blocks] if read.is_reverse else blocks, here


def cut(blocks, reverse, start, end):
    """The stretch of the read between the first and the last base aligned inside the piece, or None."""
    inside = []
    for a, b, s, e in blocks:
        lo, hi = max(s, start), min(e, end)
        if hi > lo:
            inside.append((a + e - hi, a + e - lo) if reverse else (a + lo - s, a + hi - s))
    return (min(x[0] for x in inside), max(x[1] for x in inside)) if inside else None


def without(sequence, quality, stretches):
    """The read without some stretches of it."""
    keep, at = [], 0
    for a, b in sorted(stretches):
        if a > at:
            keep.append((at, a))
        at = max(at, b)
    keep.append((at, len(sequence)))
    return "".join(sequence[a:b] for a, b in keep), [q for a, b in keep for q in quality[a:b]]


def make(a) -> int:
    import numpy as np
    import pysam
    rules = cnv_normals.read_rules(a.rules, cnv_parents.RULES)
    genes = cnv_normals.read_table(a.genes, made_by_hand.GENE_COLUMNS)[2]
    spans = {}
    for gene, _n, _c, start, end, region in cnv_normals.read_table(a.exons, cnv_normals.EXON_COLUMNS)[2]:
        spans.setdefault((gene, region), []).append((int(start), int(end)))
    regions, partner = ({r[3]: r for r in panel_depth.panel_regions(p)} for p in (a.panel_bed, a.hg38_panel_bed))
    bam, hg38, vcf = pysam.AlignmentFile(a.bam, "rb"), pysam.AlignmentFile(a.hg38_bam, "rb"), pysam.VariantFile(a.phased_vcf)
    pick, rows, written = np.random.default_rng([a.seed, a.cells, made_by_hand.SIZES.index(a.size)]), [], set()
    header = pysam.AlignmentHeader.from_dict({"HD": {"VN": "1.6", "SO": "unsorted"}})
    with pysam.AlignmentFile(a.out, "wb", header=header) as out:
        for gene, region, *_ in genes:
            chrom, low, high, _name = regions[region][:4]
            start, end = made_by_hand.interval_of(spans[(gene, region)], a.size)
            copies = {}
            if region in partner:          # a region that GRCh38 does not have under this name is read without copies
                sites = cnv_parents.phased_sites(vcf, *partner[region][:3])
                copies = {m: cnv_parents.copy_of(got, sites, rules["parent_site_share_pct"])
                          for m, got in cnv_parents.alleles(hg38, *partner[region][:3], sites, rules["min_mapq"], rules["parent_base_min_quality"]).items()}
            whole, alignments = {}, {}
            for read in bam.fetch(chrom, max(0, low - AROUND), high + AROUND):
                if read.is_secondary or read.is_unmapped:
                    continue
                alignments.setdefault(read.query_name, []).append((*aligned(read), read.is_reverse, read.reference_start, read.reference_end))
                if not read.is_supplementary:
                    whole[read.query_name] = (read.get_forward_sequence(), list(read.get_forward_qualities()))
            molecules = picked = gone = 0
            for name, (sequence, quality) in whole.items():
                if name in written:
                    continue
                written.add(name)
                mine = alignments[name]
                if any(n != len(sequence) for _b, n, *_ in mine):
                    raise cnv_normals.CnvError("an alignment and its read differ in length")
                stretches = [s for s in (cut(b, r, start, end) for b, _n, r, *_ in mine) if s]
                if stretches and a.cells:
                    copy = copies.get(name)
                    if (copy[1] if copy else int(pick.integers(1, 3))) == 1 and pick.random() * 100 < a.cells:
                        picked += 1
                        flank = made_by_hand.JUNCTION_FLANK
                        molecules += min(s for *_x, s, _e in mine) <= start - flank and max(e for *_x, e in mine) >= end + flank
                        sequence, quality = without(sequence, quality, stretches)
                        if len(sequence) < a.least_bp:
                            gone += 1
                            continue
                new = pysam.AlignedSegment(header)
                new.query_name, new.flag, new.query_sequence = name, 4, sequence
                new.query_qualities = pysam.qualitystring_to_array("".join(chr(q + 33) for q in quality))
                out.write(new)
            rows.append((gene, region, a.size, a.cells, chrom, start, end, end - start, molecules, picked, gone))
    cnv_normals.write_table(a.out_made, {"seed": a.seed}, MADE_COLUMNS, rows)
    print(f"{a.size}, {a.cells} per cent: {len(rows)} genes, {len(written)} reads, {min(r[8] for r in rows)} to {max(r[8] for r in rows)} molecules over a junction")
    return 0


def records(path):
    """[(chromosome, start, end)] of the records of a caller's file that join two places of one chromosome."""
    out = []
    with (gzip.open if str(path).endswith(".gz") else open)(path, "rt") as handle:
        lines = [ln.rstrip("\n").split("\t") for ln in handle if not ln.startswith("##")]
    if not lines:
        return out
    columns, lines = lines[0], lines[1:]
    if "Chr_1" in columns:                 # the table of nanomonsv
        at = [columns.index(n) for n in ("Chr_1", "Pos_1", "Chr_2", "Pos_2")]
        return [(c, *sorted((int(p), int(q)))) for c, p, d, q in ([x[i] for i in at] for x in lines) if c == d]
    for x in lines:
        info = dict(f.partition("=")[::2] for f in x[7].split(";"))
        mate = re.search(r"[\[\]]([^\[\]:]+):(\d+)[\[\]]", x[4])
        if mate:
            if mate[1] == x[0]:
                out.append((x[0], *sorted((int(x[1]), int(mate[2])))))
        elif info.get("SVTYPE") == "DEL":
            out.append((x[0], int(x[1]), int(info["END"]) if "END" in info else int(x[1]) + abs(int(info["SVLEN"]))))
    return out


def at_both_edges(found, chrom, start, end, near):
    return any(c == chrom and abs(a - start) <= near and abs(b - end) <= near for c, a, b in found)


def count(a) -> int:
    import csv
    head, _c, made = cnv_normals.read_table(a.made, MADE_COLUMNS)
    found = {caller: records(getattr(a, caller)) for caller in CALLERS if getattr(a, caller)}
    with open(a.table) as handle:
        rows = [r for r in csv.DictReader((ln for ln in handle if not ln.startswith("#")), delimiter="\t") if r["sv_type"] == "DEL" and r["chrom_a"] == r["chrom_b"]]
    table = [(r["chrom_a"], *sorted((int(r["pos_a"]), int(r["pos_b"]))), int(r["support_reads"]) if r["support_reads"].isdigit() else 0) for r in rows]
    out = []
    for r in made:
        chrom, start, end = r[4], int(r[5]), int(r[6])
        own = max((x[3] for x in table if at_both_edges([x[:3]], chrom, start, end, a.near)), default=None)
        out.append((*r, *("." if c not in found else "yes" if at_both_edges(found[c], chrom, start, end, a.near) else "no" for c in CALLERS),
                    "no" if own is None else "yes", "." if own is None else own))
    cnv_normals.write_table(a.out, {**head, "near_bp": a.near}, [*MADE_COLUMNS, *CALLERS, "in_table", "support_reads"], out)
    print(f"{sum(r[-2] == 'yes' for r in out)} of {len(out)} in the table")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="what", required=True)
    m = sub.add_parser("make")
    for name in ("bam", "hg38-bam", "phased-vcf", "panel-bed", "hg38-panel-bed", "genes", "exons", "out", "out-made"):
        m.add_argument(f"--{name}", required=True, type=Path)
    m.add_argument("--rules", type=Path, default=REPO / "assets/cnv_normal_rules.tsv")
    m.add_argument("--size", required=True, choices=made_by_hand.SIZES[:2])
    m.add_argument("--cells", required=True, type=int, help="per cent of the cells; 0 changes nothing")
    m.add_argument("--least-bp", type=int, default=200)
    m.add_argument("--seed", type=int, default=1)
    c = sub.add_parser("count")
    for caller in CALLERS:
        c.add_argument(f"--{caller}", type=Path, help="the file of this caller")
    c.add_argument("--made", required=True, type=Path)
    c.add_argument("--table", required=True, type=Path, help="the structural table of the pipeline")
    c.add_argument("--near", type=int, default=200)
    c.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    return make(a) if a.what == "make" else count(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (cnv_normals.CnvError, OSError) as exc:
        sys.exit(f"ERROR: {exc}")
