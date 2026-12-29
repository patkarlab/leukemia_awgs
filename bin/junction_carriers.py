#!/usr/bin/env python3
"""
junction_carriers.py

Says, for every junction of an annotated table of junctions, how many other
samples carry a junction at the same two places: the run-mates of the
sample, and the patients of a stored set. Facts only. No rule of the
pipeline and no view of the report reads these columns, no row is removed,
and "reportable" and "default_view" are what they were. They are for the
reader, who judges what a junction seen in several people means.

Another sample carries a junction when one of its rows lies between the same
two chromosomes with both breakends within the junction distance of a row
of the junction, whichever breakend is written first and whatever the type
of the row. The distance is the row junction_tolerance_bp of the evidence
rules (assets/al_evidence_rules.tsv), the row that the column junction_id
is made with. No other value is used here. The rows of one junction_id are
one junction and carry the same cells.

annotate: columns added to the table
------------------------------------
  run_mates_compared        the number of run-mate tables given
  run_mates_with_junction   how many of them carry the junction
  run_mates_max_molecules   the highest molecule count (support_molecules)
                            among their rows at the junction; "not counted"
                            where none of those rows has a count (molecules
                            are counted for reportable rows only); "not
                            applicable" where no run-mate carries it
  run_mates_max_reads       the highest read count (support_reads) among
                            those rows; "not stated" where none holds a
                            number; "not applicable" as above
  stored_patients_compared  the number of patients in the stored set
  stored_patients_with_junction
                            how many of them carry the junction

Without a run-mate the first column reads 0 and the next three "not
assessed"; without a stored set the fifth reads 0 and the sixth "not
assessed". A row without two positions reads "not assessed" in every
column but the two that count what was compared.

catalogue: the stored set
-------------------------
The stored set is a table of junction positions per patient, made once from
tables of stored analyses by this script and kept where the laboratory
keeps patient data: it holds the junctions of single patients, so it is not
an asset of the repository. Patients are numbered in the order of their
labels and no label is written. Several analyses of one patient are one
patient. A stored analysis holds the junctions on the panel it was run
with, so a junction elsewhere cannot be found in it.

  patient  chrom_a  pos_a  chrom_b  pos_b  reads

Usage
-----
  junction_carriers.py annotate --table S.leukemia_annotated.tsv \\
      --rules assets/al_evidence_rules.tsv --output OUT.tsv \\
      [--run-mate MATE.leukemia_annotated.tsv ...] [--stored CATALOGUE.tsv]
  junction_carriers.py catalogue --table STORED.tsv [STORED.tsv ...] \\
      --patient-column patient --output CATALOGUE.tsv
"""

from __future__ import annotations

import argparse
import bisect
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402

__version__ = "0.1.0"

COLUMNS = ["run_mates_compared", "run_mates_with_junction",
           "run_mates_max_molecules", "run_mates_max_reads",
           "stored_patients_compared", "stored_patients_with_junction"]
NOT_ASSESSED = "not assessed"
NOT_APPLICABLE = "not applicable"
NOT_COUNTED = "not counted"
NOT_STATED = "not stated"
NOTE_MARK = "# run_mates_*, stored_patients_*:"
CATALOGUE_COLUMNS = ["patient", "chrom_a", "pos_a", "chrom_b", "pos_b", "reads"]
POSITION_COLUMNS = ("chrom_a", "pos_a", "chrom_b", "pos_b")
JUNCTION_COLUMN = "junction_id"


class CarrierError(Exception):
    pass


def leading_notes(fh):
    """The lines beginning with # at the head of a table; the handle is
    left at the line with the column names."""
    notes = []
    while True:
        at = fh.tell()
        line = fh.readline()
        if not line.startswith("#"):
            fh.seek(at)
            return notes
        notes.append(line)


def read_table(path):
    """(notes, columns, rows) of a tab-separated table with comment lines
    at its head."""
    with open(path, newline="") as fh:
        notes = leading_notes(fh)
        reader = csv.DictReader(fh, delimiter="\t")
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    return notes, columns, rows


def need_columns(path, columns, rows, needed):
    for name in needed:
        if rows and name not in columns:
            raise CarrierError(f"{path} has no column '{name}'")


def ends(row):
    """((chrom, pos), (chrom, pos)) of a row, the lower breakend first, or
    None for a row without two positions."""
    try:
        a = (row["chrom_a"], int(row["pos_a"]))
        b = (row["chrom_b"], int(row["pos_b"]))
    except (KeyError, TypeError, ValueError):
        return None
    if not a[0] or not b[0]:
        return None
    return (a, b) if a <= b else (b, a)


def number(text):
    """The whole number a cell holds, or None."""
    try:
        return int((text or "").strip())
    except ValueError:
        return None


class Index:
    """The rows of one sample by their two chromosomes, for a search by
    position. Each entry: (first position, second position, payload)."""

    def __init__(self, entries):
        self.by_pair = {}
        for (a, b), payload in entries:
            self.by_pair.setdefault((a[0], b[0]), []).append(
                (a[1], b[1], payload))
        for found in self.by_pair.values():
            found.sort(key=lambda e: (e[0], e[1]))
        self.firsts = {pair: [e[0] for e in found]
                       for pair, found in self.by_pair.items()}

    def near(self, key, tolerance):
        """The payloads of the rows with both breakends within the
        tolerance of this pair of breakends."""
        (ca, first), (cb, second) = key
        found = self.by_pair.get((ca, cb))
        if not found:
            return []
        firsts = self.firsts[(ca, cb)]
        lo = bisect.bisect_left(firsts, first - tolerance)
        hi = bisect.bisect_right(firsts, first + tolerance)
        return [e[2] for e in found[lo:hi] if abs(e[1] - second) <= tolerance]


def sample_index(rows):
    """An Index of a sample's rows; the payload is (molecules, reads)."""
    entries = []
    for row in rows:
        key = ends(row)
        if key is not None:
            entries.append((key, (number(row.get("support_molecules")),
                                  number(row.get("support_reads")))))
    return Index(entries)


def load_catalogue(path):
    """(Index of the stored rows with the patient as payload, number of
    patients)."""
    _notes, columns, rows = read_table(path)
    need_columns(path, columns, rows, CATALOGUE_COLUMNS[:5])
    entries, patients = [], set()
    for row in rows:
        patient = (row.get("patient") or "").strip()
        if not patient:
            raise CarrierError(f"{path}: a row without a patient")
        patients.add(patient)
        key = ends(row)
        if key is None:
            raise CarrierError(f"{path}: a row of {patient} without two "
                               f"positions")
        entries.append((key, patient))
    return Index(entries), len(patients)


def junction_groups(rows):
    """{group key: [row indices]}: the rows of one junction_id together; a
    table without the column, or a cell that is not an id, is one group
    per row."""
    groups = {}
    for i, row in enumerate(rows):
        jid = (row.get(JUNCTION_COLUMN) or "").strip()
        if not jid or jid == NOT_ASSESSED or ends(row) is None:
            groups[("row", i)] = [i]
        else:
            groups.setdefault(("junction", jid), []).append(i)
    return groups


def best(values, none):
    """The highest number, or `none` when no value is a number."""
    values = [v for v in values if v is not None]
    return str(max(values)) if values else none


def carriers(rows, mates, stored, tolerance):
    """One dict of the six cells per row.

    `mates`: a list of Index, one per run-mate. `stored`: (Index,
    number of patients) or None."""
    n_mates = len(mates)
    n_stored = stored[1] if stored else 0
    cells = [None] * len(rows)
    for members in junction_groups(rows).values():
        keys = [k for k in (ends(rows[i]) for i in members) if k is not None]
        cell = {"run_mates_compared": str(n_mates),
                "stored_patients_compared": str(n_stored)}
        if not keys:
            for name in COLUMNS:
                cell.setdefault(name, NOT_ASSESSED)
        else:
            if n_mates:
                found = [[hit for key in keys
                          for hit in mate.near(key, tolerance)]
                         for mate in mates]
                with_it = [hits for hits in found if hits]
                cell["run_mates_with_junction"] = str(len(with_it))
                if with_it:
                    cell["run_mates_max_molecules"] = best(
                        (m for hits in with_it for m, _r in hits), NOT_COUNTED)
                    cell["run_mates_max_reads"] = best(
                        (r for hits in with_it for _m, r in hits), NOT_STATED)
                else:
                    cell["run_mates_max_molecules"] = NOT_APPLICABLE
                    cell["run_mates_max_reads"] = NOT_APPLICABLE
            else:
                for name in COLUMNS[1:4]:
                    cell[name] = NOT_ASSESSED
            if stored:
                patients = {p for key in keys
                            for p in stored[0].near(key, tolerance)}
                cell["stored_patients_with_junction"] = str(len(patients))
            else:
                cell["stored_patients_with_junction"] = NOT_ASSESSED
        for i in members:
            cells[i] = cell
    return cells


def note(tolerance, n_mates, n_stored):
    return (f"{NOTE_MARK} another sample carries a junction when one of its "
            f"rows lies between the same two chromosomes with both breakends "
            f"within {tolerance} bp of a row of the junction, whatever its "
            f"type; {n_mates} run-mate(s) and {n_stored} stored patient(s) "
            f"compared; facts only, read by no rule and no view\n")


def annotate(args) -> int:
    rules = evidence_rules.load(args.rules)
    tolerance = rules["junction_tolerance_bp"]
    notes, columns, rows = read_table(args.table)
    need_columns(args.table, columns, rows, POSITION_COLUMNS)
    mates = []
    for path in args.run_mate or []:
        _n, mate_columns, mate_rows = read_table(path)
        need_columns(path, mate_columns, mate_rows, POSITION_COLUMNS)
        mates.append(sample_index(mate_rows))
    stored = load_catalogue(args.stored) if args.stored else None
    cells = carriers(rows, mates, stored, tolerance)
    for row, cell in zip(rows, cells):
        row.update(cell)
    notes = [n for n in notes if not n.startswith(NOTE_MARK)]
    notes.append(note(tolerance, len(mates), stored[1] if stored else 0))
    out_cols = columns + [c for c in COLUMNS if c not in columns]
    with open(args.output, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=out_cols, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    in_mates = sum(1 for c in cells
                   if (c["run_mates_with_junction"] or "").isdigit()
                   and int(c["run_mates_with_junction"]) > 0)
    in_stored = sum(1 for c in cells
                    if (c["stored_patients_with_junction"] or "").isdigit()
                    and int(c["stored_patients_with_junction"]) > 0)
    sys.stderr.write(
        f"junction_carriers: {len(rows)} rows at {tolerance} bp; "
        f"{len(mates)} run-mate(s) compared, {in_mates} row(s) of a junction "
        f"a run-mate carries; {stored[1] if stored else 0} stored patient(s) "
        f"compared, {in_stored} row(s) of a junction a stored patient "
        f"carries; nothing gated -> {args.output}\n")
    return 0


def catalogue(args) -> int:
    seen = {}
    for path in args.table:
        _notes, columns, rows = read_table(path)
        need_columns(path, columns, rows,
                     POSITION_COLUMNS + (args.patient_column,))
        for row in rows:
            patient = (row.get(args.patient_column) or "").strip()
            if not patient:
                raise CarrierError(f"{path}: a row without a value in "
                                   f"'{args.patient_column}'")
            key = ends(row)
            if key is None:
                seen.setdefault(patient, {})
                continue
            reads = number(row.get("support_reads"))
            held = seen.setdefault(patient, {})
            if key not in held or (reads or 0) > (held[key] or 0):
                held[key] = reads
    if not seen:
        raise CarrierError("no patient in the tables given")
    with open(args.output, "w", newline="") as fh:
        fh.write(f"# stored junctions for junction_carriers.py: "
                 f"{len(seen)} patient(s), numbered in the order of their "
                 f"labels; no label is written. Patient data: not an asset "
                 f"of the repository.\n")
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(CATALOGUE_COLUMNS)
        n = 0
        for number_, patient in enumerate(sorted(seen), start=1):
            for (a, b), reads in sorted(seen[patient].items()):
                w.writerow([f"P{number_}", a[0], a[1], b[0], b[1],
                            NOT_STATED if reads is None else reads])
                n += 1
    sys.stderr.write(f"junction_carriers: {n} junction row(s) of "
                     f"{len(seen)} patient(s) -> {args.output}\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)
    one = sub.add_parser("annotate", help="add the columns to a table")
    one.add_argument("--table", required=True, type=Path)
    one.add_argument("--rules", required=True, type=Path)
    one.add_argument("--output", required=True, type=Path)
    one.add_argument("--run-mate", action="append", type=Path, default=[],
                     help="The annotated table of another sample of the "
                          "run; once per run-mate.")
    one.add_argument("--stored", type=Path, default=None,
                     help="The stored set, made by 'catalogue'.")
    two = sub.add_parser("catalogue", help="make the stored set")
    two.add_argument("--table", required=True, type=Path, nargs="+")
    two.add_argument("--patient-column", required=True,
                     help="The column that says which patient a row is of.")
    two.add_argument("--output", required=True, type=Path)
    args = ap.parse_args(argv)
    try:
        return annotate(args) if args.command == "annotate" else catalogue(args)
    except (CarrierError, evidence_rules.RulesError, OSError) as exc:
        sys.stderr.write(f"junction_carriers: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
