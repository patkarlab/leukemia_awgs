#!/usr/bin/env python3
"""
small_variant_rescue.py

Counts the reads for the alleles of a table of positions that have a copy
elsewhere in the reference, at the position and at its copy, and writes the
clinical small-variant table again with the column Rescue_Note on every row
and one row added for every listed allele that the reads show and the table
does not hold.

Port of bin/u2af1_rescue.py and of the merge of its rows in
bin/variant_filter.py (l.861-933) of patkarlab/nf-core-tspipe at commit
1199a60 (27 Nov 2026), in a long-read form (decision D11 of 26 Dec 2026).
Positions, alleles, names and thresholds are rows of asset tables; this
script names no gene and no position.

Why the form differs. In the targeted pipeline the reads of such a locus
have mapping quality 0 and the callers do not see them. With long reads the
reads are placed, but part of them on the copy, where no caller looks. So
the alleles are counted at both places, and the three thresholds are
applied to the reads of both places together (rules row paralogue_rescue,
thresholds_apply_to; the targeted pipeline: the locus alone).

Counting, as in the targeted pipeline: the bases A, C, G and T at the
position among the reads that are not duplicates, secondary or
supplementary alignments, with a base quality and a mapping quality of at
least the rules' values; a read with a deletion at the position is not
counted.

Before anything is counted the reference is read at both places: the base
of the table must stand at the position and at its copy, and the bases
around the two must agree to the share of the rules. A table that does not
fit the reference stops the step.

A row is written for a listed allele when
  - the reads counted reach the three thresholds (depth, alternate reads,
    fraction), and
  - the clinical table holds no row of that chromosome, position and
    alleles.
A row of the callers is never replaced; when the table holds the allele,
that row carries the counts of both places in Rescue_Note, and no row is
added. (The targeted pipeline replaces a row that has fewer alternate
reads.)

Cells of an added row:
  Chr, Start, End, Ref, Alt and the names the positions table gives (gene,
    consequence, descriptions, transcript, impact, identifier);
  REF_COUNT, ALT_COUNT, VAF_pct from the reads the thresholds were applied
    to;
  the words of the rules for the caller columns and the Filter; the number
    of callers is 0 (the targeted pipeline writes a word in that column);
  Variant_Class by the filter's own rule;
  every other column of the annotation reads "not assessed" with the
    reason: the row was written after the annotation, and no tool was asked
    about it. (The targeted pipeline writes fixed values for ClinVar, SIFT
    and PolyPhen.)
  every remaining column reads the missing word.
The row stands where its position puts it among the rows of the table, by
the order of the contigs in the reference index.

A second table lists every allele of the positions table with its counts,
whether it reached the thresholds, whether the table held it and whether a
row was written.
"""
from __future__ import annotations

import argparse
import sys

from small_variant_assets import AssetError, Columns, Rules, read_table
from small_variant_filter import FilterError, data_lines, new_header, variant_class

__version__ = "0.1.0"
RULE = "paralogue_rescue"
STEP = "rescue"
TABLE = "clinical"
HEAD = "# "
NOTE = "Rescue_Note"
KEY = ("Chr", "Start", "Ref", "Alt")
BASES = "ACGT"
POSITION_COLUMNS = ("gene", "name", "transcript", "coding_change", "protein_change",
                    "consequence", "impact", "canonical", "chrom", "pos", "ref", "alt",
                    "copy_chrom", "copy_pos", "tspipe_copy_pos", "identifier", "note")
# column of the clinical table -> how an added row fills it from a row of
# the positions table
NAMED = {
    "Gene": lambda p: p["gene"],
    "Consequence": lambda p: p["consequence"],
    "HGVSc": lambda p: "%s:%s" % (p["transcript"], p["coding_change"]),
    "HGVSp": lambda p: p["protein_change"],
    "IMPACT": lambda p: p["impact"],
    "MANE_SELECT": lambda p: p["transcript"],
    "Canonical": lambda p: p["canonical"],
    "COSMIC_ID": lambda p: p["identifier"],
    "Existing_variation": lambda p: p["identifier"],
    "HGVSg": lambda p: "%s:g.%s%s>%s" % (p["chrom"], p["pos"], p["ref"], p["alt"]),
}
REPORT = ("gene", "name", "chrom", "pos", "ref", "alt", "copy_chrom", "copy_pos",
          "depth_locus", "alt_reads_locus", "mapq0_reads_locus",
          "depth_copy", "alt_reads_copy", "mapq0_reads_copy",
          "depth_together", "alt_reads_together", "fraction_together",
          "thresholds_applied_to", "reaches_thresholds", "in_clinical_table", "row_written")


class RescueError(Exception):
    pass


def read_positions(path):
    """The rows of the positions table, checked."""
    header, rows = read_table(path)
    absent = [name for name in POSITION_COLUMNS if name not in header]
    if absent:
        raise RescueError("%s has no column %s" % (path, ", ".join(absent)))
    seen = set()
    for number, row in enumerate(rows, start=1):
        for name in POSITION_COLUMNS:
            if not row[name].strip():
                raise RescueError("%s: row %d has an empty cell in %s" % (path, number, name))
        for name in ("pos", "copy_pos"):
            if not row[name].isdigit() or int(row[name]) < 1:
                raise RescueError("%s: row %d: %s is not a position" % (path, number, name))
        for name in ("ref", "alt"):
            if len(row[name]) != 1 or row[name] not in BASES:
                raise RescueError("%s: row %d: %s is not one of the four bases"
                                  % (path, number, name))
        if row["ref"] == row["alt"]:
            raise RescueError("%s: row %d: the two alleles are the same" % (path, number))
        key = (row["chrom"], row["pos"], row["ref"], row["alt"])
        if key in seen:
            raise RescueError("%s: row %d: the allele stands twice" % (path, number))
        seen.add(key)
    return rows


def check_reference(fasta, positions, rules):
    """Stops when the reference does not fit a row of the positions table."""
    flank = rules.integer(RULE, "flank_bases")
    share_min = rules.number(RULE, "flank_identity_min")
    for row in positions:
        places = ((row["chrom"], int(row["pos"]), "the position"),
                  (row["copy_chrom"], int(row["copy_pos"]), "the copy"))
        windows = []
        for chrom, pos, what in places:
            if chrom not in fasta.references:
                raise RescueError("%s %s: the reference has no contig %s"
                                  % (row["gene"], row["name"], chrom))
            if pos > fasta.get_reference_length(chrom):
                raise RescueError("%s %s: %s %s:%d lies beyond the contig"
                                  % (row["gene"], row["name"], what, chrom, pos))
            base = fasta.fetch(chrom, pos - 1, pos).upper()
            if base != row["ref"]:
                raise RescueError(
                    "%s %s: the reference has %s at %s %s:%d, the positions table says %s"
                    % (row["gene"], row["name"], base, what, chrom, pos, row["ref"]))
            start = max(0, pos - 1 - flank)
            left = pos - 1 - start
            windows.append((left, fasta.fetch(chrom, start, pos + flank).upper()))
        (left_a, a), (left_b, b) = windows
        shift = left_a - left_b
        if shift > 0:
            a = a[shift:]
        elif shift < 0:
            b = b[-shift:]
        length = min(len(a), len(b))
        same = sum(1 for x, y in zip(a[:length], b[:length]) if x == y)
        if not length or same / length < share_min:
            raise RescueError(
                "%s %s: around %s:%s and around its copy %s:%s the reference agrees in %d "
                "of %d bases, fewer than the share %s of the rules; the copy position of "
                "the positions table does not fit this reference"
                % (row["gene"], row["name"], row["chrom"], row["pos"], row["copy_chrom"],
                   row["copy_pos"], same, length, share_min))


def count_bases(bam, chrom, pos, base_quality_min, mapping_quality_min):
    """{A, C, G, T: reads, depth, mapq0} at a 1-based position."""
    counts = dict.fromkeys(BASES, 0)
    mapq0 = 0
    if chrom in bam.references:
        for column in bam.pileup(chrom, pos - 1, pos, min_mapping_quality=mapping_quality_min,
                                 min_base_quality=base_quality_min, truncate=True,
                                 stepper="samtools", max_depth=1000000):
            if column.reference_pos != pos - 1:
                continue
            for read in column.pileups:
                if read.is_del or read.is_refskip or read.query_position is None:
                    continue
                alignment = read.alignment
                if alignment.is_duplicate or alignment.is_secondary \
                        or alignment.is_supplementary:
                    continue
                base = alignment.query_sequence[read.query_position].upper()
                if base in counts:
                    counts[base] += 1
                    if alignment.mapping_quality == 0:
                        mapq0 += 1
    counts["depth"] = sum(counts[base] for base in BASES)
    counts["mapq0"] = mapq0
    return counts


def count_alleles(bam, positions, rules):
    """One dict per row of the positions table, with the counts at the
    position, at its copy and together, and whether they reach the
    thresholds. A place is counted once, however many alleles share it."""
    quality = rules.integer(RULE, "base_quality_min")
    mapping = rules.integer(RULE, "mapping_quality_min")
    applied = rules.value(RULE, "thresholds_apply_to")
    if applied not in ("together", "locus"):
        raise RescueError("rules row %s thresholds_apply_to is %r; it is together or locus"
                          % (RULE, applied))
    depth_min = rules.integer(RULE, "depth_min")
    reads_min = rules.integer(RULE, "alt_reads_min")
    fraction_min = rules.number(RULE, "allele_fraction_min")
    counted = {}

    def at(chrom, pos):
        if (chrom, pos) not in counted:
            counted[(chrom, pos)] = count_bases(bam, chrom, pos, quality, mapping)
        return counted[(chrom, pos)]

    out = []
    for row in positions:
        locus = at(row["chrom"], int(row["pos"]))
        copy = at(row["copy_chrom"], int(row["copy_pos"]))
        found = {"depth_locus": locus["depth"], "alt_locus": locus[row["alt"]],
                 "mapq0_locus": locus["mapq0"], "depth_copy": copy["depth"],
                 "alt_copy": copy[row["alt"]], "mapq0_copy": copy["mapq0"]}
        found["depth"] = found["depth_locus"] + found["depth_copy"]
        found["alt"] = found["alt_locus"] + found["alt_copy"]
        suffix = "" if applied == "together" else "_locus"
        found["used_depth"], found["used_alt"] = found["depth" + suffix], found["alt" + suffix]
        fraction = found["used_alt"] / found["used_depth"] if found["used_depth"] else 0.0
        found["used_fraction"] = fraction
        found["fraction"] = found["alt"] / found["depth"] if found["depth"] else 0.0
        found["reaches"] = (found["used_depth"] >= depth_min and found["used_alt"] >= reads_min
                            and fraction >= fraction_min)
        found["applied"] = applied
        out.append(found)
    return out


def note_of(template, row, found):
    return template.format(gene=row["gene"], name=row["name"], copy_chrom=row["copy_chrom"],
                           copy_pos=row["copy_pos"], alt_locus=found["alt_locus"],
                           depth_locus=found["depth_locus"], alt_copy=found["alt_copy"],
                           depth_copy=found["depth_copy"], alt=found["alt"],
                           depth=found["depth"])


def added_row(order, row, found, sample, rules, columns):
    """The cells of a row written for a listed allele, by column name."""
    missing = rules.value("missing", "value")
    reason = "%s: %s" % (rules.values("missing", "prefix")[0],
                         rules.value(RULE, "not_annotated"))
    annotation = set(columns.written_by("annotation", TABLE))
    cells = {name: (reason if name in annotation else missing) for name in order}
    cells.update(Sample=sample, Chr=row["chrom"], Start=row["pos"], End=row["pos"],
                 Ref=row["ref"], Alt=row["alt"])
    for name, fill in NAMED.items():
        cells[name] = fill(row)
    cells["VariantCaller_Count"] = rules.value(RULE, "caller_count")
    cells["Callers"] = rules.value(RULE, "callers_template").format(gene=row["gene"])
    cells["Caller_Verdicts"] = rules.value(RULE, "verdict_word")
    cells["REF_COUNT"] = str(found["used_depth"] - found["used_alt"])
    cells["ALT_COUNT"] = str(found["used_alt"])
    cells["VAF_pct"] = str(round(found["used_fraction"] * 100, 2))
    cells["Variant_Class"] = variant_class(row["consequence"], rules)
    cells["Filter"] = rules.value(RULE, "filter_word")
    cells[NOTE] = note_of(rules.value(RULE, "note_rescued"), row, found)
    absent = [name for name in cells if name not in order]
    if absent:
        raise RescueError("the table has no column %s, which an added row fills"
                          % ", ".join(sorted(absent)))
    return cells


def rescue(header, lines, order, positions, counts, sample, rules, columns, contigs):
    """(the rows of the new table as lists in the new order, the rows of the
    report)."""
    place = {name: number for number, name in enumerate(header)}
    absent = [name for name in KEY if name not in place]
    if absent:
        raise RescueError("the table has no column %s" % ", ".join(absent))
    missing = rules.value("missing", "value")
    held = {}
    for number, cells in enumerate(lines):
        held.setdefault(tuple(cells[place[name]] for name in KEY), []).append(number)
    notes = {}
    added, report = [], []
    for row, found in zip(positions, counts):
        key = (row["chrom"], row["pos"], row["ref"], row["alt"])
        written = False
        if key in held:
            for number in held[key]:
                notes[number] = note_of(rules.value(RULE, "note_called"), row, found)
        elif found["reaches"]:
            added.append(added_row(order, row, found, sample, rules, columns))
            written = True
        report.append({
            "gene": row["gene"], "name": row["name"], "chrom": row["chrom"], "pos": row["pos"],
            "ref": row["ref"], "alt": row["alt"], "copy_chrom": row["copy_chrom"],
            "copy_pos": row["copy_pos"], "depth_locus": found["depth_locus"],
            "alt_reads_locus": found["alt_locus"], "mapq0_reads_locus": found["mapq0_locus"],
            "depth_copy": found["depth_copy"], "alt_reads_copy": found["alt_copy"],
            "mapq0_reads_copy": found["mapq0_copy"], "depth_together": found["depth"],
            "alt_reads_together": found["alt"],
            "fraction_together": round(found["fraction"], 4),
            "thresholds_applied_to": found["applied"],
            "reaches_thresholds": "yes" if found["reaches"] else "no",
            "in_clinical_table": "yes" if key in held else "no",
            "row_written": "yes" if written else "no"})
    rows = []
    for number, cells in enumerate(lines):
        values = {name: cells[place[name]] for name in header}
        values[NOTE] = notes.get(number, missing)
        rows.append([values[name] for name in order])
    rank = {name: number for number, name in enumerate(contigs)}
    chrom_at, start_at = order.index("Chr"), order.index("Start")

    def where(cells):
        start = cells[start_at]
        return (rank.get(cells[chrom_at], len(rank)), int(start) if start.isdigit() else 0)

    for cells in sorted(added, key=lambda c: (rank.get(c["Chr"], len(rank)), int(c["Start"]))):
        new = [cells[name] for name in order]
        index = len(rows)
        for number, old in enumerate(rows):
            if where(old) > where(new):
                index = number
                break
        rows.insert(index, new)
    return rows, report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, help="the clinical table")
    ap.add_argument("--bam", required=True)
    ap.add_argument("--fasta", required=True, help="the reference, with its index")
    ap.add_argument("--positions", required=True,
                    help="the table of positions that have a copy in the reference")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--sample", required=True, help="the cell Sample of an added row")
    ap.add_argument("--out", required=True)
    ap.add_argument("--out-counts", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        columns = Columns(args.columns)
        positions = read_positions(args.positions)
        new = columns.written_by(STEP, TABLE)
        if new != [NOTE]:
            raise RescueError("the column table gives the step %s the columns %s; this "
                              "script writes %s" % (STEP, ", ".join(new), NOTE))
        head, header, handle = data_lines(args.table)
        with handle:
            lines = []
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise RescueError("%s: row %d has %d cells, the header has %d"
                                      % (args.table, number, len(cells), len(header)))
                lines.append(cells)
        order = new_header(header, new, columns.order(TABLE))
        import pysam
        with pysam.FastaFile(args.fasta) as fasta, \
                pysam.AlignmentFile(args.bam, reference_filename=args.fasta) as bam:
            check_reference(fasta, positions, rules)
            counts = count_alleles(bam, positions, rules)
            contigs = list(fasta.references)
        rows, report = rescue(header, lines, order, positions, counts, args.sample, rules,
                              columns, contigs)
    except (AssetError, FilterError, RescueError, OSError, ValueError) as error:
        sys.stderr.write("small_variant_rescue.py: %s\n" % error)
        return 1
    written = sum(1 for row in report if row["row_written"] == "yes")
    said = ("small_variant_rescue.py %s; %d listed alleles counted at the position and at "
            "its copy; %d reach the thresholds (applied to: %s); %d already in the table; "
            "%d rows added"
            % (__version__, len(report),
               sum(1 for row in report if row["reaches_thresholds"] == "yes"),
               rules.value(RULE, "thresholds_apply_to"),
               sum(1 for row in report if row["in_clinical_table"] == "yes"), written))
    with open(args.out, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write(HEAD + said + "\n")
        out.write("\t".join(order) + "\n")
        for cells in rows:
            out.write("\t".join(cells) + "\n")
    with open(args.out_counts, "w") as out:
        out.write("\t".join(REPORT) + "\n")
        for row in report:
            out.write("\t".join(str(row[name]) for name in REPORT) + "\n")
    sys.stderr.write(said + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
