#!/usr/bin/env python3
"""
duplication_evidence.py

Describes each row of a table of a duplication caller (call_tandem_dup.py,
call_intragenic_dup.py) for the default view of a report, and says how many
other samples carry the same duplication. It gates nothing: no row is added
or removed and no cell the caller wrote is changed. Evidence is filtered by
the reader of the report. (Laboratory, 25 Dec 2026: the grade of a caller
is not what puts a duplication into the starting view. 26 Dec 2026: a
duplication enters the starting view when it lies inside its named gene,
meets the read condition, and overlaps coding exon sequence of the gene's
reference transcript.)

annotate: columns added to the table
------------------------------------
  default_view          "yes" where the row lies inside the gene it is
                        named for (the caller's column inside_named_gene is
                        "yes"), its reads are min_molecules or more, the
                        read condition of the default view of the evidence
                        rules (assets/al_evidence_rules.tsv), and it
                        overlaps coding exon sequence of the reference
                        transcript of that gene (the caller's column
                        exon_overlap is "yes"). Otherwise "no". The reads
                        are the supporting reads of the tandem caller and
                        the split reads of the intragenic caller. The
                        caller's grade (confidence) is not read.
  default_view_reason   why: "inside the named gene; reads at the default
                        view; coding exon sequence overlapped", or what is
                        missing: "outside the named gene", "inside the
                        named gene: not assessed", "reads below the default
                        view", "reads not stated", "no coding exon sequence
                        overlapped", "coding exon sequence: not assessed",
                        joined by "; "
  run_mates_compared    the number of run-mate tables given: the tables of
                        the same caller for the same gene, of the other
                        samples of the run on the same panel
  run_mates_with_duplication
                        how many of them carry the duplication
  run_mates_max_reads   the highest read count among their rows that are
                        the duplication; "not stated" where none holds a
                        number; "not applicable" where no run-mate carries it
  stored_patients_compared
                        the number of patients of the stored set whose
                        analyses hold a table of the same caller for the
                        same gene
  stored_patients_with_duplication
                        how many of them carry the duplication

The last five are facts only. No rule of the pipeline and no view of the
report reads them. They are for the reader, who judges what a duplication
seen in several people means.

Another sample carries a duplication when one of its rows is named for the
same gene, comes from the same caller (its table states the length in the
same column) and has a length that differs by no more than
duplication_length_tolerance_pct per cent of the longer of the two, a row
of the evidence rules. The position is not compared: the rule of the
laboratory is gene, kind and length.

Which length. A table that states the length most reads of a row carry
(commonest_length_bp, written by the tandem caller when a panel asks for
it) is compared with its run-mates by that length, on both sides: the
length a caller states for a cluster of reads need not be the length of any
of its reads (laboratory, 26 Dec 2026). A run-mate table of such a table
must state it too. A table without the column is compared by the length the
caller states, as before. The stored set holds the stated length only, so a
row is compared with the stored set by its stated length.

Without a run-mate the first count reads 0 and the next two "not assessed";
without a stored set, or with one that holds no table of the caller for the
gene, the fourth reads 0 and the fifth "not assessed". A row whose length
is not a number reads "not assessed" in the columns that count carriers.

catalogue: the stored set
-------------------------
The stored set is a table of duplication lengths per patient, made once
from tables of stored analyses by this script and kept where the
laboratory keeps patient data: it holds the duplications of single
patients, so it is not an asset of the repository. Patients are numbered in
the order of their labels and no label is written. Several analyses of one
patient are one patient. A table without a row still gives a line, with
"none" for the length, so that the patient counts as compared.

  patient  gene  length_column  length  reads

Usage
-----
  duplication_evidence.py annotate --table S.GENE.tandem_dup.tsv \\
      --rules assets/al_evidence_rules.tsv --output OUT.tsv \\
      [--run-mate MATE.GENE.tandem_dup.tsv ...] [--stored CATALOGUE.tsv]
  duplication_evidence.py catalogue --table STORED.tsv [STORED.tsv ...] \\
      --patient-column sample --output CATALOGUE.tsv
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402

__version__ = "0.3.0"

COLUMNS = ["default_view", "default_view_reason", "run_mates_compared",
           "run_mates_with_duplication", "run_mates_max_reads",
           "stored_patients_compared", "stored_patients_with_duplication"]
# The columns the two callers state a length and a read count in; a table
# has one of each.
LENGTH_COLUMNS = ("dup_length_bp", "duplication_span_bp")
# The length most reads of a row carry, where a table states it: the length
# its rows are compared with their run-mates by.
COMMONEST_COLUMN = "commonest_length_bp"
READS_COLUMNS = ("support_reads", "split_read_support")
GENE_COLUMN = "gene"
INSIDE_COLUMN = "inside_named_gene"
EXON_COLUMN = "exon_overlap"
READS_RULE = "min_molecules"
TOLERANCE_RULE = "duplication_length_tolerance_pct"
YES, NO = "yes", "no"
NOT_ASSESSED = "not assessed"
NOT_APPLICABLE = "not applicable"
NOT_STATED = "not stated"
NONE = "none"
IN_VIEW = ("inside the named gene; reads at the default view; "
           "coding exon sequence overlapped")
OUTSIDE = "outside the named gene"
INSIDE_UNKNOWN = "inside the named gene: not assessed"
READS_BELOW = "reads below the default view"
READS_UNKNOWN = "reads not stated"
NO_EXON = "no coding exon sequence overlapped"
EXON_UNKNOWN = "coding exon sequence: not assessed"
CATALOGUE_COLUMNS = ["patient", "gene", "length_column", "length", "reads"]


class DuplicationError(Exception):
    pass


def read_table(path):
    """(columns, rows) of a tab-separated table."""
    with open(path, newline="") as fh:
        reader = csv.DictReader(fh, delimiter="\t")
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    return columns, rows


def number(text):
    """The whole number a cell holds, or None."""
    try:
        return int((text or "").strip())
    except ValueError:
        return None


def one_of(path, columns, names, what):
    """The one column among `names` that a table has."""
    found = [n for n in names if n in columns]
    if len(found) != 1:
        raise DuplicationError(
            f"{path}: a table of a duplication caller states {what} in one of "
            f"{', '.join(names)}; this one has {len(found)} of them")
    return found[0]


def same_length(a, b, tolerance_pct):
    """Whether two lengths differ by no more than the tolerance, a
    percentage of the longer of the two."""
    return abs(a - b) * 100 <= tolerance_pct * max(a, b)


def gene_of(row):
    return (row.get(GENE_COLUMN) or "").strip().upper()


def view_of(row, reads_column, min_reads):
    """(default_view, default_view_reason) of a row."""
    inside = (row.get(INSIDE_COLUMN) or "").strip()
    reads = number(row.get(reads_column))
    missing = []
    if inside == NO:
        missing.append(OUTSIDE)
    elif inside != YES:
        missing.append(INSIDE_UNKNOWN)
    if reads is None:
        missing.append(READS_UNKNOWN)
    elif reads < min_reads:
        missing.append(READS_BELOW)
    exon = (row.get(EXON_COLUMN) or "").strip()
    if exon == NO:
        missing.append(NO_EXON)
    elif exon != YES:
        missing.append(EXON_UNKNOWN)
    if missing:
        return NO, "; ".join(missing)
    return YES, IN_VIEW


def carried(gene, length, others, tolerance_pct):
    """The rows of `others` [(gene, length, reads)] that are the
    duplication."""
    return [o for o in others
            if o[0] == gene and o[1] is not None
            and same_length(length, o[1], tolerance_pct)]


def annotate(args) -> int:
    rules = evidence_rules.load(args.rules)
    min_reads = evidence_rules.needed(rules, READS_RULE, args.rules)
    tolerance = evidence_rules.needed(rules, TOLERANCE_RULE, args.rules)
    columns, rows = read_table(args.table)
    if not columns:
        raise DuplicationError(f"{args.table}: no line of column names")
    for name in COLUMNS:
        if name in columns:
            raise DuplicationError(f"{args.table} already has the column {name}")
    for name in (GENE_COLUMN, INSIDE_COLUMN, EXON_COLUMN):
        if name not in columns:
            raise DuplicationError(f"{args.table} has no column {name}")
    length_column = one_of(args.table, columns, LENGTH_COLUMNS, "the length")
    reads_column = one_of(args.table, columns, READS_COLUMNS, "the reads")
    mate_column = COMMONEST_COLUMN if COMMONEST_COLUMN in columns else length_column

    mates = []
    for path in args.run_mate or []:
        mate_columns, mate_rows = read_table(path)
        if not mate_columns:
            raise DuplicationError(f"{path}: no line of column names")
        if (one_of(path, mate_columns, LENGTH_COLUMNS, "the length") != length_column
                or one_of(path, mate_columns, READS_COLUMNS, "the reads") != reads_column):
            raise DuplicationError(f"{path} is not a table of the caller that "
                                   f"wrote {args.table}")
        if mate_column not in mate_columns:
            raise DuplicationError(f"{path} has no column {mate_column}, the length "
                                   f"{args.table} is compared with its run-mates by")
        mates.append([(gene_of(r), number(r.get(mate_column)),
                       number(r.get(reads_column))) for r in mate_rows])

    stored = None
    if args.stored:
        stored_columns, stored_rows = read_table(args.stored)
        if stored_columns != CATALOGUE_COLUMNS:
            raise DuplicationError(f"{args.stored}: not a stored set of "
                                   f"duplications ({', '.join(CATALOGUE_COLUMNS)})")
        stored = {}
        for r in stored_rows:
            if r["length_column"] != length_column:
                continue
            stored.setdefault((r["gene"].strip().upper(), r["patient"]), []).append(
                (r["gene"].strip().upper(), number(r["length"]), number(r["reads"])))

    in_view = 0
    for row in rows:
        row["default_view"], row["default_view_reason"] = view_of(row, reads_column,
                                                                  min_reads)
        in_view += row["default_view"] == YES
        gene, length = gene_of(row), number(row.get(length_column))
        mate_length = number(row.get(mate_column))
        row["run_mates_compared"] = str(len(mates))
        if not mates or mate_length is None:
            row["run_mates_with_duplication"] = NOT_ASSESSED
            row["run_mates_max_reads"] = NOT_ASSESSED
        else:
            found = [carried(gene, mate_length, mate, tolerance) for mate in mates]
            hits = [x for one in found for x in one]
            row["run_mates_with_duplication"] = str(sum(1 for one in found if one))
            reads = [x[2] for x in hits if x[2] is not None]
            row["run_mates_max_reads"] = (NOT_APPLICABLE if not hits else
                                          str(max(reads)) if reads else NOT_STATED)
        patients = {} if stored is None else \
            {p: held for (g, p), held in stored.items() if g == gene}
        row["stored_patients_compared"] = str(len(patients))
        if not patients or length is None:
            row["stored_patients_with_duplication"] = NOT_ASSESSED
        else:
            row["stored_patients_with_duplication"] = str(sum(
                1 for held in patients.values()
                if carried(gene, length, held, tolerance)))

    with open(args.output, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns + COLUMNS, delimiter="\t",
                                lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    sys.stderr.write(
        f"duplication_evidence: {len(rows)} row(s); {in_view} in the default view "
        f"(inside the named gene, {reads_column} >= {min_reads}, coding exon "
        f"sequence overlapped); "
        f"{len(mates)} run-mate table(s); stored set "
        f"{'given' if stored is not None else 'not given'}; lengths within "
        f"{tolerance} per cent are one duplication; run-mates compared by "
        f"{mate_column}\n")
    return 0


def catalogue(args) -> int:
    seen = []
    for path in args.table:
        columns, rows = read_table(path)
        if not columns:
            raise DuplicationError(f"{path}: no line of column names")
        for name in (args.patient_column, GENE_COLUMN):
            if rows and name not in columns:
                raise DuplicationError(f"{path} has no column {name}")
        length_column = one_of(path, columns, LENGTH_COLUMNS, "the length")
        reads_column = one_of(path, columns, READS_COLUMNS, "the reads")
        if not rows:
            if not args.patient or not args.gene:
                raise DuplicationError(
                    f"{path} has no row: give --patient and --gene so that the "
                    f"patient counts as compared")
            seen.append((args.patient, args.gene.strip().upper(), length_column,
                         NONE, NONE))
        for r in rows:
            length, reads = number(r.get(length_column)), number(r.get(reads_column))
            seen.append((args.patient or r[args.patient_column], gene_of(r), length_column,
                         NONE if length is None else str(length),
                         NONE if reads is None else str(reads)))
    labels = sorted({s[0] for s in seen})
    numbered = {label: f"P{n}" for n, label in enumerate(labels, 1)}
    with open(args.output, "w", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        writer.writerow(CATALOGUE_COLUMNS)
        for patient, gene, column, length, reads in sorted(
                set(seen), key=lambda s: (int(numbered[s[0]][1:]), s[1], s[2], s[3], s[4])):
            writer.writerow([numbered[patient], gene, column, length, reads])
    sys.stderr.write(f"duplication_evidence: {len(labels)} patient(s), "
                     f"{len(set(seen))} line(s)\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[1],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)
    a = sub.add_parser("annotate", help="add the columns to a table of a caller")
    a.add_argument("--table", required=True)
    a.add_argument("--rules", required=True, help="assets/al_evidence_rules.tsv")
    a.add_argument("--output", required=True)
    a.add_argument("--run-mate", action="append",
                   help="the table of the same caller for the same gene of another "
                        "sample of the run; may be given several times")
    a.add_argument("--stored", help="the stored set, made with catalogue")
    c = sub.add_parser("catalogue", help="make the stored set from stored tables")
    c.add_argument("--table", nargs="+", required=True)
    c.add_argument("--patient-column", default="sample")
    c.add_argument("--patient", help="the label of the patient of every table "
                                     "given, in the place of the column")
    c.add_argument("--gene", help="the gene of a table without a row")
    c.add_argument("--output", required=True)
    args = ap.parse_args(argv)
    try:
        return annotate(args) if args.command == "annotate" else catalogue(args)
    except (DuplicationError, evidence_rules.RulesError) as exc:
        sys.stderr.write(f"duplication_evidence: {exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
