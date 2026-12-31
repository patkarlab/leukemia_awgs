#!/usr/bin/env python3
"""
mobile_elements.py

Of a junction with one end in a mobile element that copies itself to other places: was the
whole element inserted at the other end, or was something else joined to it?

A copy of the element at another place is no translocation, although its two edges read as
junctions between the two places. A break of a true rearrangement can fall into the element
as well, so an end there says nothing by itself. The two are told apart by the reads at the
partner, the end outside the element:

  inserted   reads join the partner to BOTH edges of the element: the piece to the left of the
             place to one edge, the piece to its right to the other, the two places on the
             partner not more than mobile_element_gap_bp apart, and in every one of these reads
             the piece of the element lies inside it. The element then stands between the two
             pieces of the partner, and nothing beyond it was joined.
  else       the words of the table stay that ask to look

A translocation joins the partner to one break in the element, not to its two edges, and its
reads run on beyond the element. A caller may miss one of the two edges, so they are read from
the alignment and not from the table; one read at each edge is asked for, since a read that joins
exactly this edge to exactly this place does not come about by chance.

A partner in an immunoglobulin or T-cell receptor locus is never said to be an insertion: there the
tier stays, with the words that ask to look, whatever the reads show.

The places are the rows of kind mobile_element of the panel's table (bin/known_places.py), which
hold both words. Two cells of a row change, known_place and known_place_event; nothing is filtered.
Without such a row at a junction the table comes out byte for byte.

  mobile_elements.py --table S.tsv --bam S.t2t.bam --known-places TABLE.tsv --rules al_evidence_rules.tsv \\
      [--receptor-loci LOCI.tsv --panel-genes-bed PANEL_t2t_genes.bed] --output OUT.tsv
"""

from __future__ import annotations

import argparse
import csv
import re
import shutil
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402
import known_places  # noqa: E402

__version__ = "0.1.0"
CIGAR = re.compile(r"(\d+)([MIDNSHP=X])")


def pieces(read):
    """[(start in the read, chrom, start, end, forward)] of the record and its SA entries in the order in
    which the read runs through them; places counted from 1, both ends included."""
    out = [(read.reference_name, read.reference_start, not read.is_reverse, read.cigarstring)]
    for part in read.get_tag("SA").rstrip(";").split(";") if read.has_tag("SA") else ():
        chrom, start, strand, cigar = part.split(",")[:4]
        out.append((chrom, int(start) - 1, strand == "+", cigar))
    found = []
    for chrom, start, forward, cigar in out:
        ops = [(int(n), op) for n, op in CIGAR.findall(cigar)]
        clip = ops[0] if forward else ops[-1]
        found.append((clip[0] if clip[1] in "SH" else 0, chrom, start + 1, start + sum(n for n, op in ops if op in "MDN=X"), forward))
    return sorted(found)


def edges(bam, element, chrom, pos, gap, near, min_mapq):
    """{(side of the partner that is kept, edge of the element): [(place on the partner, read name)]} of the
    reads that run from the partner into the element at an edge of it and stay inside."""
    name, first, last = element
    out = {}
    for read in bam.fetch(chrom, max(0, pos - 2 * gap), pos + 2 * gap):
        if read.is_unmapped or read.is_secondary or read.mapping_quality < min_mapq or not read.has_tag("SA"):
            continue
        run = pieces(read)
        for one, two in zip(run, run[1:]):
            for partner, inside, before in ((one, two, True), (two, one, False)):
                if partner[1] != chrom or inside[1] != name or not (first - near <= inside[2] and inside[3] <= last + near):
                    continue
                # the end of each piece that touches the other one in the read
                touches = partner[3] if partner[4] == before else partner[2]
                kept = "left" if partner[4] == before else "right"
                at = inside[2] if inside[4] == before else inside[3]
                edge = "first" if inside[4] == before else "last"
                if abs(touches - pos) <= gap and abs(at - (first if edge == "first" else last)) <= near:
                    out.setdefault((kept, edge), set()).add((touches, read.query_name))
    return out


def inserted(found, gap):
    """(place, bases between the two ends, reads at each edge) where the element stands whole between the two
    pieces of the partner, or None."""
    for one, other in (("first", "last"), ("last", "first")):
        left, right = found.get(("left", one)), found.get(("right", other))
        if left and right:
            a, b = (statistics.median_low(p for p, _n in side) for side in (left, right))
            if abs(a - b) <= gap:
                return min(a, b), abs(a - b), (len({n for _p, n in left}), len({n for _p, n in right}))
    return None


def in_loci(chrom, pos, loci):
    return any(chrom == c and start <= pos <= end for c, start, end, *_name in loci)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("table", "bam", "known-places", "rules", "output"):
        ap.add_argument(f"--{name}", type=Path, required=True)
    ap.add_argument("--receptor-loci", type=Path, help="The receptor loci of the panel; with --panel-genes-bed.")
    ap.add_argument("--panel-genes-bed", type=Path, help="The regions of the panel on the reference of the alignment, whose entries --receptor-loci names.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args()
    if (args.receptor_loci is None) != (args.panel_genes_bed is None):
        ap.error("--receptor-loci and --panel-genes-bed are given together")
    try:
        rules = evidence_rules.load(args.rules)
        gap = evidence_rules.needed(rules, "mobile_element_gap_bp", args.rules)
        places = known_places.load(args.known_places, rules["junction_tolerance_bp"], gap)
    except (known_places.PlaceError, evidence_rules.RulesError) as exc:
        sys.stderr.write(f"mobile_elements: {exc}\n")
        return 1
    lines = args.table.read_text(encoding="utf-8").splitlines(keepends=True)
    head = next(n for n, ln in enumerate(lines) if not ln.startswith("#"))
    table = csv.DictReader(lines[head:], delimiter="\t")
    rows = list(table)
    here = [(row, *found) for row in rows if (found := known_places.element_of(places, row))]
    if not here:
        shutil.copyfile(args.table, args.output)
        sys.stderr.write("mobile_elements: no junction has one end in a mobile element of the table\n")
        return 0
    loci = []
    if args.receptor_loci:
        import pgx_depth_facts
        loci = pgx_depth_facts.receptor_loci(args.receptor_loci, args.panel_genes_bed)
    import pysam
    whole, receptor = 0, 0
    with pysam.AlignmentFile(str(args.bam)) as bam:
        for row, element, chrom, pos in here:
            if in_loci(chrom, pos, loci):
                receptor += 1
                continue
            if inserted(edges(bam, element["element"], chrom, pos, gap, rules["junction_tolerance_bp"], rules["molecule_min_mapq"]), gap):
                row[known_places.COLUMN], row[known_places.EVENT_COLUMN] = element["whole"], known_places.INSERTED
                whole += 1
    with open(args.output, "w", newline="", encoding="utf-8") as fh:
        fh.writelines(lines[:head])
        out = csv.DictWriter(fh, table.fieldnames, delimiter="\t", lineterminator="\n")
        out.writeheader()
        out.writerows(rows)
    sys.stderr.write(f"mobile_elements: {len(here)} junction(s) with one end in an element; {whole} at a place where the whole element stands; {receptor} beside a receptor locus\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
