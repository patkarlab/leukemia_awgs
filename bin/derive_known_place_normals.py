#!/usr/bin/env python3
"""
derive_known_place_normals.py

Writes, into the table of known places (bin/known_places.py), in how many
normals each place was found: the column normals, "3 of 3". For the
maintainer of the table; no step of the pipeline runs it.

A normal carries a place when min_molecules molecules or more of its alignment
to T2T show the junction, counted as bin/count_junction_molecules.py counts the
junctions of a sample (molecule_window_bp, molecule_min_mapq, the junction's
own type). Min_molecules and the others are rows of the panel's evidence
rules. The measured ends are the middles of the ranges. A row of kind one_end is left
as it is: one end alone is no junction that could be looked for.

The table names no normal: it holds two numbers. The counts per file are
printed for the person who runs this, with the files as normal 1, normal 2, ...
in the order in which they were given.

  derive_known_place_normals.py --places TABLE.tsv --rules al_evidence_rules.tsv \\
      --normals A.t2t.bam B.t2t.bam C.t2t.bam
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import count_junction_molecules as counting  # noqa: E402
import evidence_rules  # noqa: E402
import known_places  # noqa: E402

__version__ = "0.1.0"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--places", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--normals", required=True, type=Path, nargs="+", help="Alignments of normals to T2T, with their index.")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)
    import pysam

    rules = evidence_rules.load(args.rules)
    notes, rows = known_places.read_rows(args.places)
    counts = [[] for _ in rows]
    for path in args.normals:
        with pysam.AlignmentFile(str(path)) as bam:
            for row, held in zip(rows, counts):
                if row["kind"] != "junction":
                    continue
                (ca, pa), (cb, pb) = sorted(
                    (row[f"chrom_{e}"], (int(row[f"start_{e}"]) + int(row[f"end_{e}"])) // 2) for e in "ab")
                want = None if row["sv_type"] == "any" else row["sv_type"]
                held.append(len(counting.molecules(bam, ca, pa, cb, pb, rules["molecule_window_bp"],
                                                   rules["molecule_min_mapq"], want)))
    for number, (row, held) in enumerate(zip(rows, counts), start=1):
        if held:
            row["normals"] = f"{sum(n >= rules['min_molecules'] for n in held)} of {len(held)}"
            print(f"row {number}: {row['normals']}; reads " + ", ".join(f"normal {i}: {n}" for i, n in enumerate(held, start=1)))
    text = "\n".join(notes + ["\t".join(known_places.COLUMNS)] + ["\t".join(r[c] for c in known_places.COLUMNS) for r in rows]) + "\n"
    args.places.write_text(text, encoding="utf-8")
    known_places.load(args.places, rules["junction_tolerance_bp"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
