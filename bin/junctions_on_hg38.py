#!/usr/bin/env python3
"""
junctions_on_hg38.py

On how many reads of each counted junction one alignment to GRCh38 runs through
the break in one piece. A read that T2T-CHM13 splits and GRCh38 does not is
split because of the reference and not because of a junction of the sample.

A fact beside the support, and nothing else: no call, tier, filter or view
reads it, and the table of the junctions is not changed. The step writes a table of its
own, one row for each junction_id of a reportable row:

  junction_id      the id the table of the junctions gives (bin/junction_ids.py)
  reads            the reads that carry the junction on T2T, counted as
                   bin/count_junction_molecules.py counts them (junction_reads)
  reads_compared   of them, those whose own alignments change over at the junction,
                   so that the place of the break in the read is known
  reads_in_one_piece
                   of those, the ones with one alignment to GRCh38 that covers
                   the break and one_piece_flank_bp of the read on each side of it (half of
                   what the read has there, where that is less), without a deletion or
                   an insertion of one_piece_gap_bp or more in that stretch
  hg38_one_piece   the same in words: "0 of 40 reads", or "0 of 38 reads, 2 more not placed" where
                   the break has no place in some of the reads; "not counted" where no read
                   carries it
  hg38_all_in_one_piece
                   yes where every read that carries the junction is one of those in one piece,
                   and there is one at least; no where one read or more is not, or its break has no place;
                   "not counted" where no read carries it

Both limits are rows of assets/alignment_fact_rules.tsv. The alignment to T2T has to be the
one the table was counted from: another number of reads stops the step.

  junctions_on_hg38.py --table S.leukemia_annotated.tsv --bam S.t2t.bam --hg38-bam S.hg38.bam \\
      --rules al_evidence_rules.tsv --fact-rules alignment_fact_rules.tsv [--by-type] \\
      --threads 8 --output S.junctions_on_hg38.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts as facts  # noqa: E402
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402

__version__ = "0.2.0"
COLUMNS = ["junction_id", "reads", "reads_compared", "reads_in_one_piece", "hg38_one_piece", "hg38_all_in_one_piece"]


def pieces_near(bam, names, ends, window, gap_bp):
    """{read: [Piece]}: every alignment of the reads, from the records that lie at either end of a
    junction and from their SA tags."""
    held, tagged = {}, {}
    for chrom, at in ends:
        for read in bam.fetch(chrom, max(0, at - window), at + window):
            if read.query_name not in names or read.is_unmapped or read.is_secondary:
                continue
            of = held.setdefault(read.query_name, {})
            one = facts.of_record(read, gap_bp)
            of[one[:4]] = one
            tagged.setdefault(read.query_name, []).extend(facts.of_tag(read, gap_bp))
    for name, others in tagged.items():
        for one in others:
            if not any(one.chrom == p.chrom and one.start == p.start and one.reverse == p.reverse for p in held[name].values()):
                held[name][one[:4]] = one
    return {name: list(of.values()) for name, of in held.items()}


def breaks(pieces, ends, window):
    """[(lowest, highest place in the read, bases of the read before it, after it)]: where the
    read changes over at the junction, inside one alignment or between two."""
    (chrom_a, a), (chrom_b, b) = ends
    out = []
    if chrom_a == chrom_b:
        for p in pieces:
            for kind, at, size, q in p.gaps if p.chrom == chrom_a else ():
                if kind == "D" and abs(at - a) <= window and abs(at + size - b) <= window:
                    out.append((q, q, q - p.first, p.last - q))
                if kind == "I" and abs(b - a) <= window and abs(at - a) <= window:
                    # the bases put in lie between the two sides, whichever way the read runs
                    low, high = (q - size, q) if p.reverse else (q, q + size)
                    out.append((low, high, low - p.first, p.last - high))
    ordered = sorted(pieces, key=lambda p: p.first)
    for x, one in enumerate(ordered):
        for other in ordered[x + 1:]:
            leaves = (one.chrom, one.start if one.reverse else one.end)
            enters = (other.chrom, other.end if other.reverse else other.start)
            if any(u[0] == chrom_a and v[0] == chrom_b and abs(u[1] - a) <= window and abs(v[1] - b) <= window for u, v in ((leaves, enters), (enters, leaves))):
                out.append((min(one.last, other.first), max(one.last, other.first), one.last - one.first, other.last - other.first))
    return out


def in_one_piece(pieces, at, flank):
    """Whether one alignment covers a break and what lies on both sides of it."""
    low, high, before, after = at
    low, high = low - min(flank, before // 2), high + min(flank, after // 2)
    return any(p.first <= low and p.last >= high and not any(low <= q <= high for _kind, _at, _size, q in p.gaps) for p in pieces)


def in_words(whole, compared, reads):
    def said(n):
        return f"{n} read{'' if n == 1 else 's'}"
    if not reads:
        return "not counted"
    if not compared:
        return f"not placed in {said(reads)}"
    return f"{whole} of {said(compared)}" + (f", {reads - compared} more not placed" if reads > compared else "")


def every(whole, reads):
    """Whether every read that carries a junction is in one piece on GRCh38."""
    return "not counted" if not reads else "yes" if whole == reads else "no"


def on_hg38(path, names, threads, gap_bp):
    """{read: [Piece]}: every alignment of the reads in the alignment to GRCh38, which is read
    once, from its first record to its last."""
    import pysam
    out = {}
    if not names:
        return out
    with tempfile.TemporaryDirectory(dir=".") as folder:
        wanted, found = Path(folder) / "names", Path(folder) / "found.bam"
        wanted.write_text("\n".join(sorted(names)) + "\n")
        pysam.view("-@", str(max(0, threads - 1)), "-b", "-F", "0x104", "-x", "MM", "-x", "ML", "-x", "mv", "-N", str(wanted), "-o", str(found), str(path), catch_stdout=False)
        with pysam.AlignmentFile(str(found), check_sq=False) as bam:
            for read in bam:
                out.setdefault(read.query_name, []).append(facts.of_record(read, gap_bp))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--bam", required=True, type=Path, help="The alignment to T2T the table was counted from.")
    ap.add_argument("--hg38-bam", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--fact-rules", required=True, type=Path)
    ap.add_argument("--by-type", action="store_true", help="As count_junction_molecules.py was called for the table.")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam

    try:
        rules, limits = evidence_rules.load(args.rules), facts.load(args.fact_rules)
    except (evidence_rules.RulesError, facts.FactError) as exc:
        sys.stderr.write(f"junctions_on_hg38: {exc}\n")
        return 1
    window, gap_bp = rules["molecule_window_bp"], limits["one_piece_gap_bp"]
    with open(args.table, encoding="utf-8") as fh:
        rows = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))
    bam = pysam.AlignmentFile(str(args.bam))
    carried, counted = counting.reads_by_junction(rows, bam, rules, args.by_type)
    held = {}
    for row, key in counted:
        if row["junction_reads"] != str(len(carried[key])):
            sys.stderr.write(f"junctions_on_hg38: the table counts {row['junction_reads']} reads at junction {row['junction_id']} and this alignment holds "
                             f"{len(carried[key])}: it is not the one the table was counted from\n")
            return 1
        held.setdefault(row["junction_id"], key)
    there = on_hg38(args.hg38_bam, set().union(*(carried[key] for key in held.values())), args.threads, gap_bp)
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        fh.write(f"# On how many reads of a junction one alignment to GRCh38 runs through the break in one piece: {limits['one_piece_flank_bp']} bases "
                 f"on each side, without a gap of {gap_bp} bases or more. A fact; nothing is filtered by it.\n")
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(COLUMNS)
        for name, key in held.items():
            here = pieces_near(bam, set(carried[key]), key[:2], window, gap_bp)
            places = {read: breaks(here.get(read, []), key[:2], window) for read in carried[key]}
            compared = [read for read in carried[key] if places[read]]
            whole = sum(all(in_one_piece(there.get(read, []), at, limits["one_piece_flank_bp"]) for at in places[read]) for read in compared)
            out.writerow([name, len(carried[key]), len(compared), whole, in_words(whole, len(compared), len(carried[key])), every(whole, len(carried[key]))])
    sys.stderr.write(f"junctions_on_hg38: {len(held)} junctions, {len(there)} of their reads aligned to GRCh38\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
