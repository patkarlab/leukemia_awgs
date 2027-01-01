#!/usr/bin/env python3
"""
variant_strands.py

For every small variant of the clinical table: its reads on each strand, whether it is a C to
T or G to A change at a CpG of GRCh38, and the same change at the same place in the normals
of the panel (bin/normal_reads.py explains how the two are compared).

At a methylated CpG the pore can read a C as a T, or the G opposite as an A, on one of the
strands. Many true hotspots are changes of that kind too, so the line of words that names the
pattern (rules strand_line and strand_line_unread of assets/normal_read_rules.tsv) is a fact
beside the row: the filter, the label, the view and what the outside services say stay.

The line stands where all three hold:
  1. the change is of that kind;
  2. its reads are on one strand, although the other has enough reads to show it;
  3. its share does not stand above that of the normals, and the normals have it.
Where the normals were not read at the place the second sentence stands instead.

Which reads are looked at, and when a read has the change, is as in
bin/allele_molecules.py, without a limit for the quality of the base.

  variant_strands.py --table S.pass.tsv --bam S.hg38.bam --reference hg38.fa \\
      --normals normals.tsv --read-rules normal_read_rules.tsv --fact-rules alignment_fact_rules.tsv --output S.variant_strands.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts  # noqa: E402
import allele_molecules  # noqa: E402
import normal_record  # noqa: E402
import normal_reads as shared  # noqa: E402

__version__ = "0.1.0"
KEY = allele_molecules.KEY
NOT_COUNTED, NONE = allele_molecules.NOT_COUNTED, "none"
COUNTS = ["alt_forward", "alt_reverse", "reads_forward", "reads_reverse"]
COLUMNS = KEY + COUNTS + ["cpg_change"] + [f"normals_{c}" for c in COUNTS] + ["normals_with_it", "normals_read", "strand_reads", "normals_reads", "normals_word", "strand_line"]


def counted(bam, key, limits):
    """[alt forward, alt reverse, reads forward, reads reverse] of a variant in an alignment.
    A read counts where it covers the place from end to end."""
    chrom, start, ref, alt = key[0], int(key[1]), key[3], key[4]
    out = [0, 0, 0, 0]
    names = set()
    for read in bam.fetch(chrom, start - 1, start - 1 + len(ref)):
        if not shared.usable(read, limits) or read.reference_start > start - 1 or read.reference_end < start - 1 + len(ref) or read.query_name in names:
            continue
        names.add(read.query_name)
        out[2 + read.is_reverse] += 1
        out[read.is_reverse] += allele_molecules.Aligned(read).has(start, ref, alt, limits)
    return out


def of_cpg_kind(reference, key):
    """Whether every base the variant changes is C to T or G to A at a CpG."""
    ref, alt = key[3], key[4]
    places = [n for n, (a, b) in enumerate(zip(ref, alt)) if a != b]
    return len(ref) == len(alt) and bool(places) and all(shared.at_cpg(reference, key[0], int(key[1]) - 1 + n, ref[n], alt[n]) for n in places)


def facts(key, bam, normals, reference, limits, rules, words):
    """{column: value} of one variant."""
    ours = counted(bam, key, limits)
    theirs = [counted(b, key, limits) for _n, b in normals or []]
    kind = of_cpg_kind(reference, key)
    said, k, n = shared.in_normals([(c[0] + c[1], c[2] + c[3]) for c in theirs], rules, words)
    verdict = shared.word(ours[0] + ours[1], ours[2] + ours[3], k, n, rules)
    together = [sum(c[i] for c in theirs) for i in range(4)]
    line = NONE
    if kind and shared.one_strand(*ours, rules):
        if n < rules["normals_min_reads"]:
            line = words["strand_line_unread"]
        elif verdict == shared.AS_IN:
            line = words["strand_line"]
    deep = [c for c in theirs if c[2] + c[3] >= rules["normal_min_reads"] or c[0] + c[1]]
    if normals is None:
        said = verdict = NONE
    return dict(zip(COUNTS, ours), cpg_change="yes" if kind else "no", **{f"normals_{c}": v for c, v in zip(COUNTS, together)},
                normals_with_it=sum(1 for c in deep if c[0] + c[1]), normals_read=len(deep),
                strand_reads=f"{ours[0]} forward, {ours[1]} reverse, of {ours[2]} and {ours[3]} reads",
                normals_reads=said + (f"; {together[0]} forward, {together[1]} reverse" if k else ""),
                normals_word=words.get(verdict, verdict), strand_line=line)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--bam", required=True, type=Path)
    ap.add_argument("--reference", required=True, type=Path)
    ap.add_argument("--normals", type=Path, help="The table of the normals of the panel; without it nothing is compared.")
    ap.add_argument("--read-rules", required=True, type=Path)
    ap.add_argument("--fact-rules", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam
    try:
        limits, (rules, words) = alignment_facts.load(args.fact_rules), shared.load_rules(args.read_rules)
        variants = allele_molecules.read_variants([args.table])
        normal_record.use(args.reference)
        normals = shared.normals_of(args.normals, args.bam, normal_record.opened)
    except (alignment_facts.FactError, shared.ReadError, OSError, ValueError) as exc:
        sys.stderr.write(f"variant_strands: {exc}\n")
        return 1
    lines = 0
    with pysam.AlignmentFile(str(args.bam)) as bam, pysam.FastaFile(str(args.reference)) as reference, open(args.output, "w", newline="", encoding="utf-8") as fh:
        fh.write(f"# The reads of each variant on each strand of GRCh38, and the same change in {len(normals or [])} normals. Facts; nothing is filtered by them.\n")
        out = csv.DictWriter(fh, COLUMNS, delimiter="\t", lineterminator="\n")
        out.writeheader()
        for key in variants:
            row = dict(zip(KEY, key))
            if allele_molecules.BASES.match(key[3]) and allele_molecules.BASES.match(key[4]):
                row.update(facts(key, bam, normals, reference, limits, rules, words))
                lines += row["strand_line"] != NONE
            else:
                row.update(dict.fromkeys(COLUMNS[len(KEY):], NOT_COUNTED), strand_line=NONE)
            out.writerow(row)
    sys.stderr.write(f"variant_strands: {len(variants)} variants, {lines} with a line on the strand; {len(normals or [])} normals\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
