#!/usr/bin/env python3
"""
describe_junction_evidence.py

Describes the support of each reportable junction of an annotated fusion
table that bin/count_junction_molecules.py has counted. It gates nothing:
"reportable" is left as the annotator wrote it (name, anchor, tier and
exclusion list), and no row is removed. Evidence is filtered by the reader
in the dashboard. (Laboratory, 22 Dec 2026. The script keeps its name; up
to version 0.1.0 it set "reportable" to "no" below a support floor.)

Five columns are added (the last two, igv_page_a and igv_page_b, name the
alignment page of each breakend of a row that has pages: a row of the
default view or one the dictionary names; the snapshot step writes exactly
those pages):

  evidence      "" on a row that is not reportable; otherwise the figures,
                for example
                "3 molecules; 2 callers (CuteSV, SAVANA); 1 counted for the
                default view"
  default_view  "" on a row that is not reportable; otherwise "yes" when
                the junction has min_molecules molecules or more and
                min_callers or more of the callers named in
                callers_counted. For a junction the dictionary names, with
                each breakend at what the name rests on (the annotator's
                column named_near_gene is "yes"), the caller condition is
                waived and the molecule condition is not: such a junction
                is in the default view at min_molecules molecules or more,
                whatever its caller count (named_near_v2, laboratory,
                24 Dec 2026: the ruling of 21 Dec 2026 stands, a window
                does not exempt a junction). Nothing is waived for a
                junction whose call type contradicts the type its name
                states (the annotator's match_quality is type_mismatch):
                it may not be the named rearrangement. Otherwise "no".
                Both values
                are those of assets/al_evidence_rules.tsv and are the
                default view of the dashboard, nothing more: a reader can
                set any value, including all.
  default_view_reason
                "not applicable" on a row that is not reportable; otherwise
                why the row is in the default view: "support", "support;
                named near its gene", or "named near its gene: caller
                condition waived". Or why it is not: "support below the
                default view"; for a named junction at its genes,
                "named near its gene: molecules below the default view";
                for one whose call type contradicts its name, "named near
                its gene, call type differs from the name: caller condition
                not waived".

Without alignments (--reads-as-molecules)
-----------------------------------------
A stored analysis has no BAM, so no molecule can be counted. With this
option the largest read count any caller reported for the junction stands
in, and the evidence text says "reads" where it would say "molecules" and
adds "(no alignments)". Without the option an uncounted reportable row
stops the script.

Usage
-----
  describe_junction_evidence.py --table S.counted.tsv \\
      --rules assets/al_evidence_rules.tsv --output S.leukemia_annotated.tsv
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402

__version__ = "0.7.0"

# What default_view_reason says, and the annotator's column it reads.
NAMED_COLUMN = "named_near_gene"
BY_SUPPORT = "support"
BY_NAME = "named near its gene"
WAIVED = "named near its gene: caller condition waived"
BELOW = "support below the default view"
NAMED_BELOW = "named near its gene: molecules below the default view"
NOT_WAIVED = ("named near its gene, call type differs from the name: "
              "caller condition not waived")
# The annotator's column and value for a call whose type contradicts the
# type its name states.
QUALITY_COLUMN = "match_quality"
TYPE_MISMATCH = "type_mismatch"
NOT_APPLICABLE = "not applicable"
# Holds, inside this script, the reads that stand in for molecules where
# there is no alignment to count from. Not a column of the table.
STAND_IN = "reads_standing_in"


class FloorError(Exception):
    pass


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def both_strands(molecules, reads):
    """What the text adds where molecules were read on both strands: the
    reads they were counted from. '' where every read is a molecule."""
    try:
        twice = int(reads or "") - molecules
    except ValueError:
        return ""
    if twice <= 0:
        return ""
    return (f" ({plural(int(reads), 'read')}; {plural(twice, 'molecule')} "
            f"read on both strands)")


def page_stem(value):
    """An identifier reduced to characters that are safe in a file name."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", str(value)).strip("._-")
    return cleaned or "event"


def igv_pages(row):
    """(igv_page_a, igv_page_b): the names of the two alignment pages of a
    row, one per breakend. A row has pages when it is in the default view
    or the dictionary names it, whatever its support; the snapshot step
    writes exactly the pages named here. '' for a row without pages and
    for a breakend without a position."""
    if not ((row.get("default_view") or "") == "yes"
            or (row.get("known_pair") or "").strip()):
        return "", ""
    stem = page_stem(row.get("sv_id") or "")
    pages = []
    for side in ("a", "b"):
        has = (row.get(f"chrom_{side}") or "").strip() and (row.get(f"pos_{side}") or "").strip()
        pages.append(f"{stem}.{side.upper()}.html" if has else "")
    return pages[0], pages[1]


def decide(row, rules, reads_as_molecules=False):
    """(evidence, default_view) for one counted row. Describes; the row's
    "reportable" is not read for anything but whether to describe it."""
    return decide_with_reason(row, rules, reads_as_molecules)[:2]


def decide_with_reason(row, rules, reads_as_molecules=False):
    """(evidence, default_view, default_view_reason) for one counted row.
    For a row the annotator found named and at its genes the caller
    condition is waived, and the molecule condition is not; a table
    without that column is described by support alone. Nothing is waived
    for a row whose call type contradicts its name."""
    if row.get("reportable") != "yes":
        return "", "", NOT_APPLICABLE
    seen = [c.strip() for c in (row.get("junction_callers") or "").split(",")
            if c.strip()]
    counted_callers = [c for c in seen
                       if c.lower() in rules["callers_counted"]]
    counted = (row.get("support_molecules") or "").strip()
    unit, tail = "molecule", ""
    if counted == "":
        if not reads_as_molecules:
            raise FloorError(
                f"reportable row {row.get('sv_id', '?')} has no molecule "
                f"count; give a BAM to count_junction_molecules.py or use "
                f"--reads-as-molecules")
        counted = (row.get(STAND_IN) or row.get("support_reads")
                   or "0").strip() or "0"
        unit, tail = "read", " (no alignments)"
    try:
        n = int(counted)
    except ValueError:
        n = 0
    if unit == "molecule":
        tail = both_strands(n, row.get("junction_reads"))
    names = f" ({', '.join(seen)})" if seen else ""
    evidence = (f"{plural(n, unit)}{tail}; {plural(len(seen), 'caller')}"
                f"{names}; {len(counted_callers)} counted for the default "
                f"view")
    enough = n >= rules["min_molecules"]
    called = len(counted_callers) >= rules["min_callers"]
    named = (row.get(NAMED_COLUMN) or "").strip() == "yes"
    contradicted = (row.get(QUALITY_COLUMN) or "").strip() == TYPE_MISMATCH
    waived = enough and named and not called and not contradicted
    if enough and called:
        reason = f"{BY_SUPPORT}; {BY_NAME}" if named else BY_SUPPORT
    elif waived:
        reason = WAIVED
    elif enough and named:
        reason = NOT_WAIVED
    elif named:
        reason = NAMED_BELOW
    else:
        reason = BELOW
    return evidence, "yes" if enough and (called or waived) else "no", reason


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


def leading_notes(fh):
    """The lines beginning with # at the head of a table; the handle is left
    at the line with the column names. A table without such lines is read
    as it always was."""
    notes = []
    while True:
        at = fh.tell()
        line = fh.readline()
        if not line.startswith("#"):
            fh.seek(at)
            return notes
        notes.append(line)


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
            notes = leading_notes(fh)
            reader = csv.DictReader(fh, delimiter="\t")
            columns = list(reader.fieldnames or [])
            rows = list(reader)
        if args.reads_as_molecules:
            for row, n in zip(rows, junction_reads(
                    rows, rules["junction_tolerance_bp"])):
                row[STAND_IN] = str(n)
        n_described = n_default = n_waived = 0
        for row in rows:
            (row["evidence"], row["default_view"],
             row["default_view_reason"]) = decide_with_reason(
                row, rules, args.reads_as_molecules)
            row["igv_page_a"], row["igv_page_b"] = igv_pages(row)
            n_described += row["evidence"] != ""
            n_default += row["default_view"] == "yes"
            n_waived += row["default_view_reason"] == WAIVED
    except (evidence_rules.RulesError, FloorError) as exc:
        sys.stderr.write(f"describe_junction_evidence: {exc}\n")
        return 1

    out_cols = columns + [c for c in ("evidence", "default_view",
                                      "default_view_reason",
                                      "igv_page_a", "igv_page_b")
                          if c not in columns]
    with open(args.output, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=out_cols, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    sys.stderr.write(
        f"describe_junction_evidence: {len(rows)} rows; {n_described} reportable "
        f"and described, {n_default} of them in the default view "
        f"({rules['min_molecules']} molecules and {rules['min_callers']} of "
        f"{', '.join(rules['callers_counted'])}; a named junction at "
        f"its genes needs the molecules only: {n_waived} with the caller "
        f"condition waived); nothing gated -> "
        f"{args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
