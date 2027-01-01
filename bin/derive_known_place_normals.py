#!/usr/bin/env python3
"""
derive_known_place_normals.py

Writes, into the table of known places (bin/known_places.py), in how many
normals each place was found: the column normals, "3 of 3", and the column
normals_any, for which one read is enough. For the maintainer of the table; no
step of the pipeline runs it.

A normal carries a place when min_molecules molecules or more of its alignment
to T2T show the junction, counted as bin/count_junction_molecules.py counts the
junctions of a sample (molecule_window_bp, molecule_min_mapq, the junction's
own type). Min_molecules and the others are rows of the panel's evidence
rules. The measured ends are the middles of the ranges. A row of kind one_end is left
as it is: one end alone is no junction that could be looked for.

The table names no normal: it holds numbers. The counts per file are
printed for the person who runs this, with the files as normal 1, normal 2, ...
in the order in which they were given.

With --seen-in it also looks for places the table does not have yet. Of two samples
or more are given the annotated junctions, the segments of the gene-level copy number
step (bin/gene_cnv_junctions.py) and the alignment to T2T. A junction is looked for in
the normals when it stands at both edges of a segment of one sample and more than one
sample has it. A sample has it when its junction table does (the same kind of
junction, both ends within junction_tolerance_bp) or when its alignment shows it as
often as a normal has to. It gets a row of the table when a normal carries it. No list
of names is asked for and none is kept: every such junction is looked for. Its words
are those of --words-in-every for its kind where every normal carries it, and those
of --words otherwise; its event is yes.

  derive_known_place_normals.py --places TABLE.tsv --rules al_evidence_rules.tsv \\
      --normals A.t2t.bam B.t2t.bam C.t2t.bam \\
      [--seen-in S1.leukemia_annotated.tsv S1.gene_cnv_segments.tsv S1.t2t.bam --seen-in ... \\
       --words "Also in {normals} normals." --words-in-every DEL "..." --basis "..."]
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402
import known_places  # noqa: E402
import normal_record  # noqa: E402

__version__ = "0.3.0"


def table(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def same(one, other, tolerance):
    """Whether two junctions (kind, end, end) are one."""
    return one[0] == other[0] and all(a[0] == b[0] and abs(a[1] - b[1]) <= tolerance for a, b in zip(one[1:], other[1:]))


def junctions_in(path):
    """[(sv_id, (kind, end, end), row)] of a table of annotated junctions."""
    held = [(row["sv_id"], counting.ends(row), row) for row in table(path)]
    return [(name, (counting.row_class(row), *ends), row) for name, ends, row in held if ends is not None]


def at_both_edges(junctions, segments):
    """The junctions of a sample that stand at both edges of one of its segments. The table
    of the segments gives two distances for such a junction, one to each edge."""
    by_name = {}
    for name, junction, row in junctions:
        by_name.setdefault(name, []).append((junction, row))
    out = []
    for segment in table(segments):
        for name, distances in zip(segment["junctions"].split(";"), segment["junction_distances_bp"].split(";")):
            if "," not in distances:
                continue
            near = tuple(int(d) for d in distances.split(","))
            for junction, row in by_name.get(name, []):
                (chrom, a), (other, b) = junction[1:]
                if chrom == other == segment["chrom"] and (abs(a - int(segment["start"])), abs(b - int(segment["end"]))) == near:
                    out.append((junction, row))
    return out


def new_places(seen_in, places, rules, open_alignment):
    """[(kind, end, end)]: the junctions at both edges of a segment that more than one sample
    has and no row of the table with two ends holds for, each at the middle of where it was seen."""
    tolerance = rules["junction_tolerance_bp"]
    samples = [(junctions_in(junctions), segments) for junctions, segments, _bam in seen_in]
    bams = [open_alignment(str(bam)) for _junctions, _segments, bam in seen_in]
    found = []
    for junctions, segments in samples:
        for junction, row in at_both_edges(junctions, segments):
            place = known_places.place_of(places, row)
            if (place and place["b"]) or any(same(junction, held, tolerance) for held in found):
                continue
            everywhere = [[j for _n, j, _r in listed if same(junction, j, tolerance)] for listed, _s in samples]
            shown = carried(bams, rules, *junction[1:], junction[0])
            if sum(1 for listed, reads in zip(everywhere, shown) if listed or reads >= rules["min_molecules"]) < 2:
                continue
            seen = [j for listed in everywhere for j in listed]
            middle = [(min(j[n][1] for j in seen) + max(j[n][1] for j in seen)) // 2 for n in (1, 2)]
            found.append((junction[0], (junction[1][0], middle[0]), (junction[2][0], middle[1])))
    return sorted(found, key=lambda j: (j[1], j[2], j[0]))


def carried(bams, rules, one, other, want):
    """The reads of each normal that show the junction."""
    return [len(counting.molecules(bam, *one, *other, rules["molecule_window_bp"], rules["molecule_min_mapq"], want)) for bam in bams]


def in_words(counts, rules):
    """(how many of the normals have min_molecules reads or more, how many have one)."""
    return tuple(f"{sum(n >= least for n in counts)} of {len(counts)}" for least in (rules["min_molecules"], 1))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--places", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--normals", required=True, type=Path, nargs="+", help="Alignments of normals to T2T, or the t2t.cram of their records, with their index.")
    ap.add_argument("--seen-in", type=Path, nargs=3, action="append", default=[], metavar=("JUNCTIONS", "SEGMENTS", "ALIGNMENT"),
                    help="The two tables of a sample and its alignment to T2T, to look for places the table does not have yet; given for two samples or more.")
    ap.add_argument("--words", help="What a new row says; {normals} stands for the count.")
    ap.add_argument("--words-in-every", nargs=2, action="append", default=[], metavar=("KIND", "WORDS"),
                    help="What a new row of this kind (DEL, DUP, ...) says where every normal carries it.")
    ap.add_argument("--basis", help="Where a new row comes from.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    if args.seen_in and (len(args.seen_in) < 2 or not args.words or not args.basis):
        ap.error("--seen-in needs the tables of two samples or more, --words and --basis")

    rules = evidence_rules.load(args.rules)
    notes, rows = known_places.read_rows(args.places)
    bams = [normal_record.opened(path) for path in args.normals]
    tolerance, every = rules["junction_tolerance_bp"], dict(args.words_in_every)

    def listed(held):
        return ", ".join(f"normal {i}: {n}" for i, n in enumerate(held, start=1))
    for number, row in enumerate(rows, start=1):
        if row["kind"] != "junction":
            continue
        one, other = sorted((row[f"chrom_{e}"], (int(row[f"start_{e}"]) + int(row[f"end_{e}"])) // 2) for e in "ab")
        held = carried(bams, rules, one, other, None if row["sv_type"] == "any" else row["sv_type"])
        row["normals"], row["normals_any"] = in_words(held, rules)
        print(f"row {number}: {row['normals']}, with one read {row['normals_any']}; reads " + listed(held))
    for kind, one, other in new_places(args.seen_in, known_places.load(args.places, tolerance), rules, normal_record.opened) if args.seen_in else ():
        held = carried(bams, rules, one, other, kind)
        said, with_one = in_words(held, rules)
        print(f"{kind} {one[0]}:{one[1]} to {other[0]}:{other[1]}: {said}; reads {listed(held)}" + ("" if not said.startswith("0 ") else "; no row"))
        if said.startswith("0 "):
            continue
        words = every.get(kind, args.words) if said.split(" of ")[0] == said.split(" of ")[1] else args.words
        rows.append(dict(zip(known_places.COLUMNS, (
            "junction", one[0], str(one[1] - tolerance), str(one[1] + tolerance), other[0], str(other[1] - tolerance), str(other[1] + tolerance),
            kind, said, with_one, "yes", words, args.basis))))
    text = "\n".join(notes + ["\t".join(known_places.COLUMNS)] + ["\t".join(r[c] for c in known_places.COLUMNS) for r in rows]) + "\n"
    args.places.write_text(text, encoding="utf-8")
    known_places.load(args.places, rules["junction_tolerance_bp"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
