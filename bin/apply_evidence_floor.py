#!/usr/bin/env python3
"""
apply_evidence_floor.py

Applies the support floor of assets/al_evidence_rules.tsv to an annotated
fusion table that bin/count_junction_molecules.py has counted. Adds the
column "evidence" and sets "reportable" to "no" on a row below the floor.
No row is removed: a junction below the floor stays in the table, listed
and not reportable, with its figures.

Which rows the floor applies to is not decided here. The annotator has the
gene model and the anchor windows and writes the decision into the column
"floor" ("applies" or "exempt") with its ground in "floor_basis"; see the
header of the rules table.

  evidence
    ""                                       the row was not reportable
    "exempt: <floor_basis>"                  reportable, floor does not apply
    "at floor: 14 molecules, 2 callers"      reportable, floor met
    "below floor: 2 molecules, 1 caller"     reportable set to "no"

A reportable row whose "floor" is empty stops the script: it would mean a
table annotated without the rules being given a floor.

Without alignments (--reads-as-molecules)
-----------------------------------------
A stored analysis has no BAM, so no molecule can be counted. With this
option the largest read count any caller reported for the junction stands
in, and the evidence text says "reads" where it would say "molecules" and
ends in "(no alignments)". Without the option an uncounted row under the
floor stops the script.

Usage
-----
  apply_evidence_floor.py --table S.counted.tsv \\
      --rules assets/al_evidence_rules.tsv --output S.leukemia_annotated.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402

__version__ = "0.1.0"


class FloorError(Exception):
    pass


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def decide(row, rules, reads_as_molecules=False):
    """(evidence, reportable) for one counted row."""
    if row.get("reportable") != "yes":
        return "", row.get("reportable", "")
    floor = (row.get("floor") or "").strip()
    basis = (row.get("floor_basis") or "").strip()
    # Only the callers the rules name count. A junction that no counted
    # caller reports is listed and not reportable, whatever its name: a
    # caller that is run to be looked at cannot make a call by itself.
    # The callers that are not counted stay visible in junction_callers.
    seen = [c.strip() for c in (row.get("junction_callers") or "").split(",")
            if c.strip()]
    callers = [c for c in seen if c.lower() in rules["callers_counted"]]
    if seen and not callers:
        return (f"below floor: called only by {', '.join(seen)}, which the "
                f"rules do not count"), "no"
    if floor == "exempt":
        return f"exempt: {basis}", "yes"
    if floor != "applies":
        raise FloorError(
            f"reportable row {row.get('sv_id', '?')} has floor '{floor}'; "
            f"the table was not annotated with the evidence rules")
    counted = (row.get("support_molecules") or "").strip()
    unit, tail = "molecule", ""
    if counted == "":
        if not reads_as_molecules:
            raise FloorError(
                f"row {row.get('sv_id', '?')} is under the floor and has no "
                f"molecule count; give a BAM to count_junction_molecules.py "
                f"or use --reads-as-molecules")
        counted = (row.get("junction_reads") or row.get("support_reads")
                   or "0").strip() or "0"
        unit, tail = "read", " (no alignments)"
    try:
        n = int(counted)
    except ValueError:
        n = 0
    figures = f"{plural(n, unit)}, {plural(len(callers), 'caller')}{tail}"
    if n >= rules["min_molecules"] and len(callers) >= rules["min_callers"]:
        return f"at floor: {figures}", "yes"
    return f"below floor: {figures}", "no"


def junction_reads(rows, tolerance):
    """Per row, the largest support_reads among the rows of its junction."""
    def ends(row):
        try:
            a = (row["chrom_a"], int(row["pos_a"]))
            b = (row["chrom_b"], int(row["pos_b"]))
        except (KeyError, TypeError, ValueError):
            return None
        return (a, b) if a <= b else (b, a)

    def reads(row):
        try:
            return int(row.get("support_reads") or 0)
        except ValueError:
            return 0

    keyed = [ends(r) for r in rows]
    groups = {}
    for i, e in enumerate(keyed):
        if e is not None:
            groups.setdefault((e[0][0], e[1][0]), []).append(i)
    out = [reads(r) for r in rows]
    for idx in groups.values():
        for i in idx:
            out[i] = max(reads(rows[j]) for j in idx
                         if abs(keyed[j][0][1] - keyed[i][0][1]) <= tolerance
                         and abs(keyed[j][1][1] - keyed[i][1][1]) <= tolerance)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, type=Path)
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--reads-as-molecules", action="store_true")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        rules = evidence_rules.load(args.rules)
        with open(args.table) as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            columns = list(reader.fieldnames or [])
            rows = list(reader)
        if args.reads_as_molecules:
            for row, n in zip(rows, junction_reads(
                    rows, rules["junction_tolerance_bp"])):
                row["junction_reads"] = str(n)
        n_below = n_at = n_exempt = 0
        for row in rows:
            row["evidence"], row["reportable"] = decide(
                row, rules, args.reads_as_molecules)
            n_below += row["evidence"].startswith("below floor")
            n_at += row["evidence"].startswith("at floor")
            n_exempt += row["evidence"].startswith("exempt")
    except (evidence_rules.RulesError, FloorError) as exc:
        sys.stderr.write(f"apply_evidence_floor: {exc}\n")
        return 1

    out_cols = columns + (["evidence"] if "evidence" not in columns else [])
    with open(args.output, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=out_cols, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    sys.stderr.write(
        f"apply_evidence_floor: {len(rows)} rows; exempt {n_exempt}, at the "
        f"floor {n_at}, below it {n_below} (floor {rules['min_molecules']} "
        f"molecules and {rules['min_callers']} callers) -> {args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
