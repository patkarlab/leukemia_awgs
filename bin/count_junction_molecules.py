#!/usr/bin/env python3
"""
count_junction_molecules.py

Counts, from the alignments, the distinct molecules behind each reportable
junction of an annotated fusion table, and unites the callers of the rows
that describe one junction. Adds four columns:

  junction_callers    the callers of every row of this sample within
                      junction_tolerance_bp on both breakends, either
                      orientation. One junction is often written as several
                      rows, one per caller, a few bases apart.
  support_molecules   distinct molecules with an alignment ending at each
                      breakend: the reads of junction_reads, the two strands
                      of one molecule counted once (bin/strand_pairs.py).
                      Empty for a row that is not reportable (it is not
                      counted) and when no BAM is given.
  junction_reads      distinct read names with an alignment ending at each
                      breakend. Empty where support_molecules is.
  molecules_from      the same in words: "3 reads, 1 molecule read on both
                      strands". Empty where support_molecules is.

Why count again, when each caller reports a read count
------------------------------------------------------
cuteSV and Severus give a number and no read names, so their counts cannot
be united across callers: two callers that each saw the same two reads look
like stronger evidence than one caller that saw them, and are not. The
count here is made once per junction, from the alignments, independent of
any caller.

The two strands of a molecule
-----------------------------
A pore can read one strand of a molecule and at once the other, as two reads.
They are one molecule and count once. The tags of the sequencer that tell it
(run, channel, start, duration) are looked up by read name in the files of
--reads-from, because an alignment made through a FASTQ file does not carry
them. A read without them is a molecule of its own; a line at the head of the
table says how many there were.

What supports a junction
------------------------
A read name supports the junction a-b when
  * two different alignments of the read (the record and those of its SA
    tag) end within molecule_window_bp of a and of b respectively, or
  * one alignment carries a gap (CIGAR D or N) that starts within the
    window of a and ends within the window of b: a deletion a read spans
    without being split.
Only alignments overlapping breakend a are fetched; secondary alignments
and those below molecule_min_mapq are skipped. A read is counted once,
whatever the number of its alignments.

The window, the mapping quality and the tolerance are rows of
assets/al_evidence_rules.tsv.

With --by-type a junction is its two ends and what the row describes
----------------------------------------------------------------------
Two rows of different type can stand at the same two positions: a deletion
several callers report, and an inversion one caller reports on a few reads.
Counted by position alone, both rows show the callers and the molecules of
the stronger one. With --by-type:

  * rows are united, and share a count, only where they describe the same
    thing (deletion, duplication, inversion, insertion, or a junction
    between two chromosomes), read as bin/type_breakends_by_orientation.py
    reads a row;
  * within one chromosome a read supports a row only in the row's own
    orientation. An alignment that ends at a breakend keeps the piece left
    of it (+); one that starts there keeps the piece right of it (-); a
    short one that does both within the window is read by its nearer end.
    With the lower breakend first, + - is a deletion, - + a duplication,
    + + and - - an inversion. A gap inside one alignment is a deletion.

A row that states no type, an insertion, and a junction between two
chromosomes are counted as without the option.

Usage
-----
  count_junction_molecules.py --table S.tsv --bam S.t2t.bam \\
      --reads-from bam_pass/ \\
      --rules assets/al_evidence_rules.tsv --output S.counted.tsv
  count_junction_molecules.py --table S.tsv --rules ... --output ...
      (no BAM: junction_callers only; support_molecules stays empty)
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import evidence_rules  # noqa: E402
import strand_pairs  # noqa: E402
import type_breakends_by_orientation as breakends  # noqa: E402

__version__ = "0.2.0"

NEW_COLUMNS = ["junction_callers", "support_molecules", "junction_reads",
               "molecules_from"]
_CIGAR = re.compile(r"(\d+)([MIDNSHP=X])")
CALLER_ORDER = ["Sniffles", "CuteSV", "Severus"]


def sa_alignments(read):
    """[(chrom, start, end)] of the record and of each SA entry, 0-based."""
    out = [(read.reference_name, read.reference_start, read.reference_end)]
    if read.has_tag("SA"):
        for part in read.get_tag("SA").rstrip(";").split(";"):
            f = part.split(",")
            if len(f) < 4:
                continue
            length = sum(int(n) for n, op in _CIGAR.findall(f[3])
                         if op in "MDN=X")
            start = int(f[1]) - 1
            out.append((f[0], start, start + length))
    return out


def head_note(rules, n_without, n_reads):
    """The lines at the head of the table that say how the two counts were
    made, and how many reads gave no pore and time."""
    text = ("# support_molecules, junction_reads, molecules_from: junction_reads is the number of reads of the alignment that "
            "carry the junction, support_molecules the number of molecules they are. ")
    if "strand_pair_max_gap_s" in rules:
        text += (f"Two reads of one run and one pore, the second starting within {rules['strand_pair_max_gap_s']} s "
                 f"of the end of the first, aligned in opposite directions and covering each other for "
                 f"{rules['strand_pair_min_cover_pct']} per cent or more of the shorter one, are the two strands of "
                 f"one molecule and count once (strand_pair_max_gap_s and strand_pair_min_cover_pct of the evidence "
                 f"rules). ")
    text += "A caller counts reads (support_reads)."
    if n_without:
        text += (f" {n_without} of the {n_reads} reads that carry a counted junction have no tags for the pore and "
                 f"the time, so each of them is counted as a molecule of its own; a molecule read on both strands "
                 f"may be counted twice there.")
    return text + "\n"


def gap_supports(read, pa, pb, window):
    """True when one gap of this alignment runs from near pa to near pb."""
    lo, hi = min(pa, pb), max(pa, pb)
    pos = read.reference_start
    for op, length in read.cigartuples or ():
        if op in (2, 3):                      # D, N
            if abs(pos - lo) <= window and abs(pos + length - hi) <= window:
                return True
        if op in (0, 2, 3, 7, 8):             # M, D, N, =, X
            pos += length
    return False


def end_signs(start, end, pos, window):
    """The sign an alignment gives a breakend at pos: + where it ends
    there, - where it starts there. An alignment short enough to do both
    within the window gives the sign of its nearer end, and both signs only
    where its two ends are equally near."""
    to_end, to_start = abs(end - pos), abs(start - pos)
    signs = set()
    if to_end <= window and to_end <= to_start:
        signs.add("+")
    if to_start <= window and to_start <= to_end:
        signs.add("-")
    return signs


def oriented(want):
    """True for a class that a read must show in its own orientation."""
    return want in ("DEL", "DUP", "INV")


def molecules(bam, ca, pa, cb, pb, window, min_mapq, want=None, aligned=None):
    """The read names that support the junction ca:pa - cb:pb. With
    `want` (DEL, DUP or INV) and both ends on one chromosome, pa the lower:
    only in that orientation. `aligned`, a dictionary, is given the aligned
    pieces of each of them (strand_pairs.pieces)."""
    check = oriented(want) and ca == cb and pa <= pb
    names = set()

    def found(read):
        names.add(read.query_name)
        if aligned is not None:
            aligned[read.query_name] = strand_pairs.pieces(read)

    for read in bam.fetch(ca, max(0, pa - window), pa + window):
        if read.is_unmapped or read.is_secondary \
                or read.mapping_quality < min_mapq:
            continue
        if read.query_name in names:
            continue
        if ca == cb and gap_supports(read, pa, pb, window):
            if not check or want == "DEL":
                found(read)
                continue
        hits = sa_alignments(read)
        if check:
            at_a = [(i, end_signs(s, e, pa, window)) for i, (c, s, e) in enumerate(hits) if c == ca]
            at_b = [(j, end_signs(s, e, pb, window)) for j, (c, s, e) in enumerate(hits) if c == cb]
            if any(i != j and breakends.ORIENTATION_TYPE[x + y] == want
                   for i, sa in at_a for x in sa for j, sb in at_b for y in sb):
                found(read)
            continue
        at_a = [i for i, (c, s, e) in enumerate(hits) if c == ca
                and (abs(s - pa) <= window or abs(e - pa) <= window)]
        at_b = [i for i, (c, s, e) in enumerate(hits) if c == cb
                and (abs(s - pb) <= window or abs(e - pb) <= window)]
        if any(i != j for i in at_a for j in at_b):
            found(read)
    return names


def ends(row):
    """((chrom, pos), (chrom, pos)) in one fixed order, or None."""
    try:
        a = (row["chrom_a"], int(row["pos_a"]))
        b = (row["chrom_b"], int(row["pos_b"]))
    except (KeyError, TypeError, ValueError):
        return None
    if not a[0] or not b[0]:
        return None
    return (a, b) if a <= b else (b, a)


def row_class(row):
    """What the row describes, or '' where it does not say."""
    return breakends.row_class(row.get("sv_type"), row.get("chrom_a"),
                               row.get("chrom_b"), row.get("strands"))


def unite_callers(rows, tolerance, by_type=False):
    """Per row, the callers of all rows that are the same junction. With
    by_type, only rows that describe the same thing are one junction."""
    by_chroms = {}
    keyed = []
    for i, row in enumerate(rows):
        e = ends(row)
        keyed.append(e)
        if e is not None:
            by_chroms.setdefault((e[0][0], e[1][0], row_class(row) if by_type else ""), []).append(i)
    out = [set() for _ in rows]
    for idx in by_chroms.values():
        idx.sort(key=lambda i: keyed[i][0][1])
        for n, i in enumerate(idx):
            mine = set()
            for j in idx:
                if abs(keyed[j][0][1] - keyed[i][0][1]) <= tolerance and \
                        abs(keyed[j][1][1] - keyed[i][1][1]) <= tolerance:
                    mine |= {c.strip() for c in
                             (rows[j].get("callers") or "").split(",")
                             if c.strip() and c.strip() != "unknown"}
            out[i] = mine
    order = {c.lower(): n for n, c in enumerate(CALLER_ORDER)}
    return [",".join(sorted(s, key=lambda c: (order.get(c.lower(), 99), c)))
            for s in out]


def reads_by_junction(rows, bam, rules, by_type=False):
    """({junction: {read: its aligned pieces}}, [(row, junction)]): the reads that carry each
    junction of the reportable rows, and the junction each of these rows is.

    Rows of one junction share one count: the union of the molecules found at each row's
    own coordinates would differ by a base or two between callers, so the first row of a
    junction decides."""
    cache, counted = {}, []
    tolerance = rules["junction_tolerance_bp"]
    for row in rows:
        e = ends(row)
        if e is None or row.get("reportable") != "yes":
            continue
        want = row_class(row) if by_type else ""
        key = next((k for k in cache
                    if k[0][0] == e[0][0] and k[1][0] == e[1][0] and k[2] == want
                    and abs(k[0][1] - e[0][1]) <= tolerance and abs(k[1][1] - e[1][1]) <= tolerance), None)
        if key is None:
            key = (e[0], e[1], want)
            cache[key] = {}
            molecules(bam, e[0][0], e[0][1], e[1][0], e[1][1], rules["molecule_window_bp"],
                      rules["molecule_min_mapq"], want or None, cache[key])
        counted.append((row, key))
    return cache, counted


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
    ap.add_argument("--bam", type=Path, default=None)
    ap.add_argument("--reads-from", type=Path, nargs="*", default=[],
                    help="Files, or folders of *.bam, that hold the same "
                         "reads with the tags of the sequencer for pore and time, to tell the two "
                         "strands of a molecule from two molecules. Without "
                         "them every read is a molecule, and the head of the "
                         "table says so.")
    ap.add_argument("--threads", type=int, default=1,
                    help="So many files of --reads-from are read side by "
                         "side.")
    ap.add_argument("--rules", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--by-type", action="store_true",
                    help="Unite rows, and count the molecules of a row, by "
                         "what the row describes as well as by its two "
                         "positions. Without it: by position alone, as it "
                         "always was.")
    ap.add_argument("--version", action="version",
                    version=f"%(prog)s {__version__}")
    args = ap.parse_args(argv)

    try:
        rules = evidence_rules.load(args.rules)
        if args.reads_from:
            max_gap = evidence_rules.needed(rules, "strand_pair_max_gap_s", args.rules)
            min_cover = evidence_rules.needed(rules, "strand_pair_min_cover_pct", args.rules)
    except evidence_rules.RulesError as exc:
        sys.stderr.write(f"count_junction_molecules: {exc}\n")
        return 1
    with open(args.table) as fh:
        notes = leading_notes(fh)
        reader = csv.DictReader(fh, delimiter="\t")
        columns = list(reader.fieldnames or [])
        rows = list(reader)
    for need in ("chrom_a", "pos_a", "chrom_b", "pos_b", "callers",
                 "reportable"):
        if rows and need not in columns:
            sys.stderr.write(f"count_junction_molecules: {args.table} has "
                             f"no column '{need}'\n")
            return 1

    united = unite_callers(rows, rules["junction_tolerance_bp"], args.by_type)
    bam = None
    if args.bam is not None:
        import pysam
        bam = pysam.AlignmentFile(str(args.bam))
        if not bam.has_index():
            sys.stderr.write(f"count_junction_molecules: {args.bam} has no "
                             f"index\n")
            return 1
    for row, callers in zip(rows, united):
        row["junction_callers"] = callers
        for c in NEW_COLUMNS[1:]:
            row[c] = ""
    cache, counted = ({}, []) if bam is None else reads_by_junction(rows, bam, rules, args.by_type)
    names = set().union(*cache.values())
    pores = strand_pairs.read_pores(args.reads_from, names, args.threads)
    pairs = {key: strand_pairs.strand_pairs(aligned, pores, max_gap, min_cover) if pores else []
             for key, aligned in cache.items()}
    for row, key in counted:
        row["junction_reads"] = str(len(cache[key]))
        row["support_molecules"] = str(len(cache[key]) - len(pairs[key]))
        row["molecules_from"] = strand_pairs.counted_from(len(cache[key]), len(pairs[key]))
    if bam is not None:
        notes.append(head_note(rules, len(names) - len(pores), len(names)))

    out_cols = columns + [c for c in NEW_COLUMNS if c not in columns]
    with open(args.output, "w", newline="") as fh:
        fh.writelines(notes)
        w = csv.DictWriter(fh, fieldnames=out_cols, delimiter="\t",
                           lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    sys.stderr.write(
        f"count_junction_molecules: {len(rows)} rows, {len(counted)} reportable "
        f"rows counted in {len(cache)} junctions, {sum(1 for p in pairs.values() if p)} of them "
        f"with a molecule read on both strands; {len(names)} reads, {len(names) - len(pores)} without "
        f"pore and time"
        + ("" if bam is not None else " (no BAM: nothing counted)")
        + f" -> {args.output}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
