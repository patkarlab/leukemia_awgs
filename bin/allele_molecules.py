#!/usr/bin/env python3
"""
allele_molecules.py

How many molecules the reads with the alternate allele of a small variant are. A pore can
read both strands of a molecule, as two reads: they count once, by the same rule as behind
a junction (bin/strand_pairs.py; strand_pair_max_gap_s and strand_pair_min_cover_pct of the
evidence rules).

A fact beside the reads the caller counts, and nothing else: the allele fraction, the
filter, the label and every table of variants stay as they are. The step reads the tables it
is given and writes one of its own, a row for each variant of any of them:

  Chr Start End Ref Alt   the variant, as the tables name it
  alt_reads_found         the reads of the alignment to GRCh38 found with the allele
  alt_molecules_found     the molecules they are
  reads_without_pore      of these reads, those without the tags for pore and time; each
                          counts as a molecule of its own
  alt_molecules           the number in words: "11 molecules"; "11 molecules (13 reads
                          found)" where the caller counts another number of reads; "not
                          counted" for a row that is no change of bases

A read has a changed base when it reads the alternate bases at the place. It has an inserted
or deleted length when its alignment shows one that differs by allele_length_pct at most
within allele_shift_bp of the place; the bases of an insertion are not compared. Reads
aligned below allele_min_mapq are not looked at. The limits are rows of
assets/alignment_fact_rules.tsv.

  allele_molecules.py --table S.pass.tsv --table S.exons.tsv.gz --bam S.hg38.bam \\
      --rules al_evidence_rules.tsv --fact-rules alignment_fact_rules.tsv --threads 8 --output S.allele_molecules.tsv
"""

from __future__ import annotations

import argparse
import csv
import gzip
import re
import sys
from bisect import bisect_left, bisect_right
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import alignment_facts as facts  # noqa: E402
import evidence_rules  # noqa: E402
import strand_pairs  # noqa: E402

__version__ = "0.1.0"
KEY = ["Chr", "Start", "End", "Ref", "Alt"]
COLUMNS = KEY + ["alt_reads_found", "alt_molecules_found", "reads_without_pore", "alt_molecules"]
NOT_COUNTED = "not counted"
BASES = re.compile(r"^[ACGT]+$")
SKIPPED = 0xF04                 # unmapped, secondary, failed, duplicate, supplementary
TAGS = ("RG", "ch", "mx", "st", "du")
REGION_GAP, REGION_MOST = 20_000, 2_000_000      # variants this close are read from the alignment at once


def read_variants(paths):
    """{(Chr, Start, End, Ref, Alt): the reads the caller counts}, in the order of the tables."""
    out = {}
    for path in paths:
        with (gzip.open if str(path).endswith(".gz") else open)(path, "rt", encoding="utf-8") as fh:
            for row in csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"):
                key, reads = tuple(row[c] for c in KEY), row["ALT_COUNT"].strip()
                if out.setdefault(key, reads) != reads:
                    raise facts.FactError(f"{path}: another number of reads for one variant than in the table before it")
    return out


def change_of(ref, alt):
    """(bases before the change, the bases it replaces, the bases it puts in)."""
    same = 0
    while len(ref) != len(alt) and same < min(len(ref), len(alt)) and ref[same] == alt[same]:
        same += 1
    return same, ref[same:], alt[same:]


class Aligned:
    """The blocks and the gaps of one record, walked once for all variants it covers."""

    def __init__(self, read):
        self.read, self.starts, self.blocks, self.gaps = read, [], [], []
        place, at = read.reference_start, 0
        for op, n in read.cigartuples:
            if op in (0, 7, 8):
                self.starts.append(place)
                self.blocks.append((place, place + n, at))
                place, at = place + n, at + n
            elif op in (2, 3):
                self.gaps.append((place, -n))
                place += n
            elif op == 1:
                self.gaps.append((place, n))
                at += n
            elif op == 4:
                at += n
        self.places = [p for p, _n in self.gaps]

    def base(self, place):
        i = bisect_right(self.starts, place) - 1
        if i < 0 or place >= self.blocks[i][1]:
            return None
        return self.read.query_sequence[self.blocks[i][2] + place - self.blocks[i][0]]

    def has(self, start, ref, alt, limits):
        """Whether the read carries the change; `start` is the first base of ref, from 1."""
        if len(ref) == len(alt):
            return all(self.base(start - 1 + n) == b for n, b in enumerate(alt))
        size, shift = len(alt) - len(ref), limits["allele_shift_bp"]
        within = abs(size) * limits["allele_length_pct"] // 100
        first = bisect_left(self.places, start - shift)
        return any((n > 0) == (size > 0) and abs(n - size) <= within for _p, n in self.gaps[first:bisect_right(self.places, start + shift)])


def regions(variants):
    """[(chromosome, [variant])]: the variants of one stretch of the reference together."""
    out = []
    for key in sorted(variants, key=lambda k: (k[0], int(k[1]), int(k[2]))):
        if out and out[-1][0] == key[0] and int(key[1]) - int(out[-1][1][-1][1]) <= REGION_GAP and int(key[1]) - int(out[-1][1][0][1]) <= REGION_MOST:
            out[-1][1].append(key)
        else:
            out.append((key[0], [key]))
    return out


def count_region(job):
    """[(variant, reads, molecules, reads without a pore)] of one stretch."""
    import pysam
    path, chrom, keys, limits, max_gap, min_cover = job
    starts = [int(k[1]) for k in keys]
    longest = max(len(k[3]) for k in keys)
    found = [({}, {}) for _k in keys]
    with pysam.AlignmentFile(path) as bam:
        for read in bam.fetch(chrom, starts[0] - 1, starts[-1] + longest):
            if read.flag & SKIPPED or read.mapping_quality < limits["allele_min_mapq"] or not read.query_sequence:
                continue
            walked = pieces = pore = None
            # every variant with a base under the read
            for i in range(bisect_left(starts, read.reference_start + 2 - longest), bisect_right(starts, read.reference_end)):
                walked = walked or Aligned(read)
                if not walked.has(starts[i], keys[i][3], keys[i][4], limits):
                    continue
                if pieces is None:
                    pieces = strand_pairs.pieces(read)
                    pore = strand_pairs.pore_of({t: str(read.get_tag(t)) for t in TAGS if read.has_tag(t)})
                found[i][0][read.query_name] = pieces
                if pore is not None:
                    found[i][1][read.query_name] = pore
    return [(key, len(of), len(of) - len(strand_pairs.strand_pairs(of, pores, max_gap, min_cover)), len(of) - len(pores)) for key, (of, pores) in zip(keys, found)]


def in_words(counted, reads, molecules):
    said = f"{molecules} molecule{'' if molecules == 1 else 's'}"
    return said if counted == str(reads) else f"{said} ({reads} read{'' if reads == 1 else 's'} found)"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path, action="append", help="A table of small variants; given once for each.")
    ap.add_argument("--bam", required=True, type=Path, help="The alignment to GRCh38, with the tags of the sequencer.")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--fact-rules", required=True, type=Path)
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    try:
        rules, limits = evidence_rules.load(args.rules), facts.load(args.fact_rules)
        max_gap, min_cover = (evidence_rules.needed(rules, name, args.rules) for name in ("strand_pair_max_gap_s", "strand_pair_min_cover_pct"))
        variants = read_variants(args.table)
    except (evidence_rules.RulesError, facts.FactError) as exc:
        sys.stderr.write(f"allele_molecules: {exc}\n")
        return 1
    looked = [k for k in variants if BASES.match(k[3]) and BASES.match(k[4])]
    jobs = [(str(args.bam), chrom, keys, limits, max_gap, min_cover) for chrom, keys in regions(looked)]
    jobs.sort(key=lambda j: -len(j[2]))
    counts = {}
    with ProcessPoolExecutor(max(1, args.threads)) as pool:
        for part in pool.map(count_region, jobs, chunksize=1):
            counts.update({key: rest for key, *rest in part})
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        fh.write(f"# How many molecules the reads with the alternate allele are; the two strands of one count once. Reads aligned below mapping quality "
                 f"{limits['allele_min_mapq']} are not looked at. A fact; nothing is filtered by it.\n")
        out = csv.writer(fh, delimiter="\t", lineterminator="\n")
        out.writerow(COLUMNS)
        for key, counted in variants.items():
            if key in counts:
                reads, molecules, without = counts[key]
                out.writerow([*key, reads, molecules, without, in_words(counted, reads, molecules)])
            else:
                out.writerow([*key, *[NOT_COUNTED] * 4])
    same = sum(counted == str(counts[k][0]) for k, counted in variants.items() if k in counts)
    sys.stderr.write(f"allele_molecules: {len(variants)} variants, {len(counts)} counted, {same} with the number of reads the caller gives\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
