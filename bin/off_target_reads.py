#!/usr/bin/env python3
"""
off_target_reads.py

The reads outside the targets of the panel, for the add-on SPARSH multiome.

Which reads are left out is read from the alignment on GRCh38: every read with an
alignment, primary, supplementary or secondary, that comes within the distance of the
rules table (target_distance_bp) of a region of the target file. The distance is that
between the two nearest bases; neighbours are 1 apart, and a read at exactly the
distance is left out. A read without an alignment on GRCh38 is kept.

The reads that remain are taken by name from the alignment on the reference of the
tool, every record of a read alike, in their order and with every tag as it is: the
methylation calls are not touched. Nothing is thinned.

The table (one row)
  reads_..., bases_...   reads and their bases, each read counted once
  no_hg38_alignment      reads kept because GRCh38 holds no alignment of them
  depth_all, depth_kept  aligned bases of the primary and supplementary alignments on
                         the autosomes of the tool's reference, against the length of
                         these autosomes; for depth_kept less the length of the left
                         out stretches of the autosomes (measured on GRCh38)
A read that is left out and has no record in the second alignment stops the step, as
does a record of the second alignment without a primary one: the two are not of the
same reads.

  off_target_reads.py --sample ID --targets-bam HG38.bam --bed TARGETS_HG38.bed \\
      --bam GRCH37.bam --rules assets/multiome_input_rules.tsv --out KEPT.bam --table OUT.tsv

Read names are neither printed nor written.
"""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import pysam

__version__ = "0.1.0"
COLUMNS = ["sample", "input", "reads_all", "reads_kept", "reads_left_out", "bases_all", "bases_kept", "bases_left_out", "share_of_bases_kept",
           "no_hg38_alignment", "depth_all", "depth_kept", "target_regions", "target_distance_bp", "left_out_mb", "statement"]
INPUT = "reads outside the targets"
AUTOSOME = re.compile(r"^(chr)?([1-9]|1[0-9]|2[0-2])$")
CIGAR_ON_REFERENCE = (0, 2, 7, 8)       # M, D, = and X; an intron does not occur in genomic reads


class ReadsError(Exception):
    pass


def distance_of(path) -> int:
    for line in Path(path).read_text().splitlines():
        cells = line.split("\t")
        if cells[0] == "target_distance_bp":
            if not re.fullmatch(r"\d+", cells[1]):
                raise ReadsError(f"{path}: target_distance_bp is a whole number, not {cells[1]!r}")
            return int(cells[1])
    raise ReadsError(f"{path}: no row target_distance_bp")


def stretches(bed, distance, lengths) -> tuple:
    """(regions read, {chromosome: [[start, end]]}): the regions widened by the distance
    and joined where they meet. An alignment within the distance overlaps one of them."""
    read, held = 0, {}
    for n, line in enumerate(Path(bed).read_text().splitlines(), 1):
        if not line.strip() or line.startswith(("#", "track", "browser")):
            continue
        cells = line.split("\t")
        if cells[0] not in lengths:
            raise ReadsError(f"{bed}, line {n}: {cells[0]} is no sequence of the alignment")
        start, end = int(cells[1]), int(cells[2])
        if not 0 <= start < end:
            raise ReadsError(f"{bed}, line {n}: not a region")
        read += 1
        held.setdefault(cells[0], []).append([max(0, start - distance), min(lengths[cells[0]], end + distance)])
    if not read:
        raise ReadsError(f"{bed}: no region")
    for chrom, found in held.items():
        joined = []
        for start, end in sorted(found):
            if joined and start <= joined[-1][1]:
                joined[-1][1] = max(joined[-1][1], end)
            else:
                joined.append([start, end])
        held[chrom] = joined
    return read, held


def names_near(samtools, bam, held, threads) -> set:
    """The names of the reads with an alignment that overlaps one of the stretches."""
    with tempfile.NamedTemporaryFile("w", suffix=".bed", dir=".") as bed:
        bed.write("".join(f"{c}\t{s}\t{e}\n" for c, found in held.items() for s, e in found))
        bed.flush()
        run = subprocess.Popen([samtools, "view", "-@", str(threads), "-F", "4", "-M", "-L", bed.name, "--keep-tag", "", str(bam)],
                               stdout=subprocess.PIPE)
        names = {line.split(b"\t", 1)[0].decode() for line in run.stdout}
        if run.wait():
            raise ReadsError(f"samtools ended with {run.returncode} on the alignment on GRCh38")
    return names


def names_unaligned(samtools, bam, threads) -> set:
    """The names of the reads without an alignment on GRCh38."""
    run = subprocess.Popen([samtools, "view", "-@", str(threads), "-f", "4", "-F", "0x900", "--keep-tag", "", str(bam)], stdout=subprocess.PIPE)
    names = {line.split(b"\t", 1)[0].decode() for line in run.stdout}
    if run.wait():
        raise ReadsError(f"samtools ended with {run.returncode} on the alignment on GRCh38")
    return names


def on_reference(record) -> int:
    return sum(n for op, n in record.cigartuples or () if op in CIGAR_ON_REFERENCE)


def select(bam, out, left_out, unaligned, threads) -> dict:
    """Writes the records of the reads that remain, and counts."""
    n = dict.fromkeys(("reads_all", "reads_kept", "bases_all", "bases_kept", "on_all", "on_kept", "no_hg38_alignment"), 0)
    with pysam.AlignmentFile(str(bam), threads=threads) as given:
        autosomes = {i for i, name in enumerate(given.references) if AUTOSOME.match(name)}
        n["autosomes"] = sum(given.lengths[i] for i in autosomes)
        with pysam.AlignmentFile(str(out), "wb", template=given, threads=threads) as kept:
            for record in given.fetch(until_eof=True):
                keep = record.query_name not in left_out
                if keep:
                    kept.write(record)
                if not record.is_secondary and not record.is_unmapped and record.reference_id in autosomes:
                    covered = on_reference(record)
                    n["on_all"] += covered
                    n["on_kept"] += covered if keep else 0
                if record.is_secondary or record.is_supplementary:
                    continue
                n["reads_all"] += 1
                n["bases_all"] += record.query_length
                if keep:
                    n["reads_kept"] += 1
                    n["bases_kept"] += record.query_length
                    n["no_hg38_alignment"] += record.query_name in unaligned
    return n


def row_of(sample, n, regions, held, distance) -> dict:
    away = sum(e - s for c, found in held.items() if AUTOSOME.match(c) for s, e in found)
    depth = f"{n['on_kept'] / (n['autosomes'] - away):.2f}" if n["autosomes"] > away else "not assessed"
    return dict(
        sample=sample, input=INPUT, reads_all=n["reads_all"], reads_kept=n["reads_kept"], reads_left_out=n["reads_all"] - n["reads_kept"],
        bases_all=n["bases_all"], bases_kept=n["bases_kept"], bases_left_out=n["bases_all"] - n["bases_kept"],
        share_of_bases_kept=f"{n['bases_kept'] / n['bases_all']:.3f}" if n["bases_all"] else "none", no_hg38_alignment=n["no_hg38_alignment"],
        depth_all=f"{n['on_all'] / n['autosomes']:.2f}" if n["autosomes"] else "not assessed",
        depth_kept=depth,
        target_regions=regions, target_distance_bp=distance, left_out_mb=f"{sum(e - s for f in held.values() for s, e in f) / 1e6:.1f}",
        statement=f"{INPUT}: a read with an alignment on GRCh38 within {distance:,} bases of a target is left out; no thinning; "
                  f"{n['reads_kept']:,} of {n['reads_all']:,} reads kept, depth outside the targets {depth}{'x' if depth[0].isdigit() else ''}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sample", required=True)
    ap.add_argument("--targets-bam", required=True, type=Path, help="the alignment on GRCh38 (indexed)")
    ap.add_argument("--bed", required=True, type=Path, help="the target file of the panel on GRCh38")
    ap.add_argument("--bam", required=True, type=Path, help="the alignment on the reference of the tool")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--samtools", default="samtools")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        distance = distance_of(args.rules)
        with pysam.AlignmentFile(str(args.targets_bam)) as given:
            lengths = dict(zip(given.references, given.lengths))
        regions, held = stretches(args.bed, distance, lengths)
        left_out = names_near(args.samtools, args.targets_bam, held, args.threads)
        unaligned = names_unaligned(args.samtools, args.targets_bam, args.threads)
        n = select(args.bam, args.out, left_out, unaligned, args.threads)
        if n["reads_all"] - n["reads_kept"] != len(left_out):
            raise ReadsError(f"{len(left_out)} reads are near a target on GRCh38 and {n['reads_all'] - n['reads_kept']} of them have a primary "
                             "record in the second alignment: the two alignments are not of the same reads")
        if not n["reads_kept"]:
            raise ReadsError("no read is left outside the targets")
        pysam.index("-@", str(args.threads), str(args.out))
    except (ReadsError, ValueError, OSError) as exc:
        sys.stderr.write(f"off_target_reads: {exc}\n")
        return 1
    row = row_of(args.sample, n, regions, held, distance)
    args.table.write_text("\t".join(COLUMNS) + "\n" + "\t".join(str(row[c]) for c in COLUMNS) + "\n")
    sys.stderr.write(f"off_target_reads: {row['statement']}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
