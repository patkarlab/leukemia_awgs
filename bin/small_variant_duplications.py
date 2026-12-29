#!/usr/bin/env python3
"""
small_variant_duplications.py

Writes the calls of the tandem-duplication caller that stand in the starting
view of the duplications table as rows of the clinical small-variant table,
marks the rows of the general callers that describe the same duplication,
and adds the two columns HGVS_ITD and Confirmed_by_duplication_caller to
every row.

Port of bin/flt3_to_variants.py of patkarlab/nf-core-tspipe at commit
1199a60 (27 Nov 2026), for every target of the duplication targets table
that is read as an insertion (decision D10 of 26 Dec 2026). Gene, label,
lengths and thresholds come from asset tables and from the caller's own
table; this script names no gene and no position.

Which calls. A row of a tandem table whose target has the mode "insertion"
in the targets table and whose default_view is "yes": the starting view of
the duplications table, decided by the rules of that table and not here.

Cells of an added row:
  Chr, Start (the base before the inserted sequence, as the caller's table
    gives it), End = Start + length, Ref and Alt the words of the rules;
  the length is the one most reads of the call carry (commonest_length_bp),
    and the consequence the rules' word for in frame or not in frame by that
    length (the targeted pipeline writes "inframe_insertion" for a length
    that is not a multiple of three);
  ALT_COUNT the supporting reads, REF_COUNT the spanning reads minus the
    supporting ones, VAF_pct from the two: a ratio of reads, not a caller's
    allele fraction (the targeted pipeline leaves the three empty);
  Callers, VariantCaller_Count and Caller_Verdicts from the caller's table
    (callers, confidence);
  Filter "PASS_<label>", the label of the targets table;
  HGVS_ITD: see below;
  the ten columns of VariantValidator: its answer for the sequence the
    reads carry, asked by chromosome, position and alleles; HGVSc and HGVSp
    repeat its two descriptions when it gave them, since no other tool
    describes the row;
  every other column of the annotation and of the steps that ran before
    reads "not assessed" with the reason; the rest the missing word.

HGVS_ITD. The reads of the call that carry the commonest length are read
again from the alignment. Each gives the stretch of the reference with its
inserted sequence at its place; two reads that state the same duplication
at different places give the same stretch. When one stretch is carried by
at least the number and more than the share of the rules, the inserted
sequence is moved as far towards the end of the forward strand as it goes,
and written "<chromosome>:g.<first>_<last>dup" when it repeats the bases
before it, "<chromosome>:g.<before>_<after>ins<sequence>" otherwise.
Otherwise the cell reads "not assessed" with the reason: the reads of the
row were not found again in the number the table states, they do not agree
on one sequence, or the sequence holds a base other than A, C, G and T.

Marking the rows of the general callers, as the targeted pipeline: a row of
the same gene whose protein description names the same duplicated residues
as VariantValidator's description of the call, or which lies on the same
chromosome within the rules' distance of the call and is an insertion of
the same length. Its Confirmed_by_duplication_caller reads the callers of
the tandem table and then the label, place and length of the duplication
row it is the same event as (the targeted pipeline writes the callers
alone, so that one event stands twice without the rows saying so). No row
is removed: both rows stay, and the reader chooses.

What leaves the server: the question to VariantValidator, as in
small_variant_validator.py: chromosome, position and alleles.
"""
from __future__ import annotations

import argparse
import collections
import re
import sys

import small_variant_validator as names
from small_variant_assets import AssetError, Columns, Rules, read_table
from small_variant_filter import FilterError, data_lines, new_header

__version__ = "0.1.0"
RULE = "duplication_rows"
STEP = "duplication rows"
TABLE = "clinical"
HEAD = "# "
HGVS, CONFIRMED = "HGVS_ITD", "Confirmed_by_duplication_caller"
TANDEM_COLUMNS = ("gene", "label", "chrom", "ref_pos", "support_reads", "spanning_reads",
                  "confidence", "callers", "commonest_length_bp", "reads_at_commonest_length",
                  "in_frame_commonest_length", "default_view")
TARGET_COLUMNS = ("gene", "reference", "mode", "label")
DUPLICATED = re.compile(r"(\d+)_[A-Za-z]*?(\d+)dup")
BASES = re.compile(r"[ACGT]+")


class DuplicationError(Exception):
    pass


def insertion_targets(path, reference):
    """{gene: label} of the targets read as an insertion on this reference."""
    header, rows = read_table(path)
    absent = [name for name in TARGET_COLUMNS if name not in header]
    if absent:
        raise DuplicationError("%s has no column %s" % (path, ", ".join(absent)))
    return {row["gene"]: row["label"] for row in rows
            if row["mode"] == "insertion" and row["reference"] == reference}


def read_calls(paths, targets):
    """The rows of the tandem tables that become rows of the clinical table,
    and the number of rows read."""
    calls, read = [], 0
    for path in paths:
        with open(path) as handle:
            first = handle.readline().rstrip("\n")
            if not first:
                continue                      # a table without a call has no line
            header = first.split("\t")
            absent = [name for name in TANDEM_COLUMNS if name not in header]
            if absent:
                raise DuplicationError("%s has no column %s" % (path, ", ".join(absent)))
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise DuplicationError("%s: row %d has %d cells, the header has %d"
                                           % (path, number, len(cells), len(header)))
                row = dict(zip(header, cells))
                read += 1
                if row["gene"] not in targets or row["default_view"] != "yes":
                    continue
                for name in ("ref_pos", "support_reads", "spanning_reads",
                             "commonest_length_bp", "reads_at_commonest_length"):
                    if not row[name].isdigit():
                        raise DuplicationError("%s: row %d: %s is not a whole number"
                                               % (path, number, name))
                row["label"] = targets[row["gene"]]
                calls.append(row)
    return calls, read


def stretches(raws, fasta, chrom, first, last):
    """For each insertion the reference from first to last (0-based, end
    excluded) with the inserted sequence at its place."""
    out = []
    for raw in raws:
        if not first <= raw.ref_pos <= last:
            continue
        out.append(fasta.fetch(chrom, first, raw.ref_pos).upper() + raw.seq.upper()
                   + fasta.fetch(chrom, raw.ref_pos, last).upper())
    return out


def describe_insertion(reference, stretch, first, chrom, length):
    """(the description, position of the base before the insertion, that
    base, the inserted sequence) of a stretch that is the reference with
    `length` bases inserted; the insertion at its last place on the forward
    strand. None when the stretch is not that."""
    if len(stretch) != len(reference) + length:
        return None
    shared = 0
    while shared < len(reference) and reference[shared] == stretch[shared]:
        shared += 1
    if shared == len(reference) or shared < max(length, 1):
        return None        # moved to the end of the window, or no base before it
    if stretch[shared + length:] != reference[shared:]:
        return None
    inserted = stretch[shared:shared + length]
    before = first + shared                      # 1-based position of the base before
    if reference[shared - length:shared] == inserted:
        start = before - length + 1
        text = "%s:g.%ddup" % (chrom, before) if length == 1 \
            else "%s:g.%d_%ddup" % (chrom, start, before)
    else:
        text = "%s:g.%d_%dins%s" % (chrom, before, before + 1, inserted)
    return text, before, reference[shared - 1], inserted


def sequence_of(call, bam, fasta, rules, min_mapq):
    """(description, question) for a call, or (the reason it is not
    assessed, None)."""
    import call_tandem_dup as caller
    chrom, place = call["chrom"], int(call["ref_pos"])
    length = int(call["commonest_length_bp"])
    stated = int(call["reads_at_commonest_length"])
    within = rules.integer(RULE, "read_position_within_bp")
    raws, _ = caller.collect_insertions(bam, chrom, max(0, place - within),
                                        place + within + 1, length, min_mapq)
    raws = [raw for raw in raws if raw.length == length and raw.seq]
    if len(raws) != stated:
        return ("the reads of the row were not found again: %d with an inserted sequence of "
                "%d bases within %d bases, the table states %d"
                % (len(raws), length, within, stated)), None
    margin = within + 3 * length + rules.integer(RULE, "window_margin_bp")
    first = max(0, place - margin)
    last = min(fasta.get_reference_length(chrom), place + margin)
    reference = fasta.fetch(chrom, first, last).upper()
    counted = collections.Counter(stretches(raws, fasta, chrom, first, last))
    stretch, carried = counted.most_common(1)[0]
    if carried < rules.integer(RULE, "sequence_reads_min") \
            or carried / len(raws) <= rules.number(RULE, "sequence_share_above"):
        return ("the %d reads at the commonest length carry %d different sequences; the "
                "commonest is in %d" % (len(raws), len(counted), carried)), None
    found = describe_insertion(reference, stretch, first, chrom, length)
    if found is None:
        return ("the sequence of the reads cannot be placed in the stretch of the reference "
                "that was read"), None
    text, before, base, inserted = found
    if not BASES.fullmatch(inserted) or not BASES.fullmatch(base):
        return "the sequence holds a base other than A, C, G and T", None
    bare = chrom[3:] if chrom.startswith("chr") else chrom
    return text, "%s-%d-%s-%s" % (bare, before, base, base + inserted)


def duplicated_residues(text):
    found = DUPLICATED.search(text or "")
    return (int(found.group(1)), int(found.group(2))) if found else None


def same_event(call, cells, place, protein, rules):
    """Whether a row of the general callers describes the duplication of a
    call, as the targeted pipeline decides it."""
    if cells[place["Gene"]].strip() != call["gene"]:
        return False
    theirs = duplicated_residues(cells[place["HGVSp"]])
    if protein and theirs and theirs == protein:
        return True
    start, ref, alt = (cells[place[name]] for name in ("Start", "Ref", "Alt"))
    if cells[place["Chr"]] != call["chrom"] or not start.isdigit():
        return False
    if abs(int(start) - int(call["ref_pos"])) > rules.integer(RULE, "match_position_within_bp"):
        return False
    return len(alt) - len(ref) == int(call["commonest_length_bp"])


def added_row(order, call, sample, described, answer, rules, columns):
    """The cells of the row of a call, by column name."""
    missing = rules.value("missing", "value")
    word = rules.values("missing", "prefix")[0]
    reason = "%s: %s" % (word, rules.value(RULE, "not_annotated"))
    earlier = set()
    for step in ("annotation", "filter", "rescue", "OncoVI"):
        earlier.update(columns.written_by(step, TABLE))
    cells = {name: (reason if name in earlier else missing) for name in order}
    length = int(call["commonest_length_bp"])
    support, spanning = int(call["support_reads"]), int(call["spanning_reads"])
    in_frame = call["in_frame_commonest_length"] == "yes"
    label = re.sub(r"[^A-Za-z0-9]+", "_", call["label"]).strip("_")
    cells.update(
        Sample=sample, Chr=call["chrom"], Start=call["ref_pos"],
        End=str(int(call["ref_pos"]) + length), Ref=rules.value(RULE, "ref_word"),
        Alt=rules.value(RULE, "alt_word"), Gene=call["gene"],
        Consequence=rules.value(RULE, "consequence_in_frame" if in_frame
                                else "consequence_not_in_frame"),
        IMPACT=rules.value(RULE, "impact"),
        VariantCaller_Count=str(len([c for c in call["callers"].split(",") if c.strip()])),
        Callers=call["callers"], Caller_Verdicts=call["confidence"],
        ALT_COUNT=str(support), REF_COUNT=str(max(spanning - support, 0)),
        VAF_pct=str(round(support / spanning * 100, 2)) if spanning else missing,
        Filter=rules.value(RULE, "filter_template").format(label=label))
    cells[HGVS] = described
    cells[CONFIRMED] = call["callers"]
    for name, field in names.WRITTEN.items():
        cells[name] = names.text_of(answer[field], rules)
    if answer["valid"] is True:
        for name, field in (("HGVSc", "coding"), ("HGVSp", "protein")):
            if str(answer[field]).strip():
                cells[name] = str(answer[field])
    absent = [name for name in cells if name not in order]
    if absent:
        raise DuplicationError("the table has no column %s, which an added row fills"
                               % ", ".join(sorted(absent)))
    return cells


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--table", required=True, help="the clinical table")
    ap.add_argument("--tandem", nargs="*", default=[],
                    help="the tables of the tandem-duplication caller for this sample")
    ap.add_argument("--targets", required=True, help="the duplication targets table")
    ap.add_argument("--reference-name", required=True,
                    help="the word of the targets table for this reference")
    ap.add_argument("--bam", required=True)
    ap.add_argument("--fasta", required=True)
    ap.add_argument("--min-mapq", type=int, required=True,
                    help="the least mapping quality of a read, as the tandem-duplication "
                         "caller was run, so that the same reads are read again")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--sample", required=True, help="the cell Sample of an added row")
    ap.add_argument("--cache", required=True, help="folder of the cache of the services")
    ap.add_argument("--endpoint", help="address of VariantValidator, in place of the rules' row")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--out-report", required=True)
    ap.add_argument("--version", action="version", version="%(prog)s " + __version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        columns = Columns(args.columns)
        new = columns.written_by(STEP, TABLE)
        if set(new) != {HGVS, CONFIRMED}:
            raise DuplicationError("the column table gives the step %s the columns %s; this "
                                   "script writes %s and %s"
                                   % (STEP, ", ".join(new), HGVS, CONFIRMED))
        targets = insertion_targets(args.targets, args.reference_name)
        calls, read = read_calls(args.tandem, targets)
        head, header, handle = data_lines(args.table)
        with handle:
            lines = []
            for number, raw in enumerate(handle, start=1):
                cells = raw.rstrip("\n").split("\t")
                if len(cells) != len(header):
                    raise DuplicationError("%s: row %d has %d cells, the header has %d"
                                           % (args.table, number, len(cells), len(header)))
                lines.append(cells)
        place = {name: number for number, name in enumerate(header)}
        absent = [name for name in ("Chr", "Start", "Ref", "Alt", "Gene", "HGVSp")
                  if name not in place]
        if absent:
            raise DuplicationError("%s has no column %s" % (args.table, ", ".join(absent)))
        order = new_header(header, new, columns.order(TABLE))
        missing = rules.value("missing", "value")
        word = rules.values("missing", "prefix")[0]
        confirmed = [[] for _ in lines]
        added, report = [], []
        if calls:
            import pysam
            validator = names.Validator(
                rules, args.endpoint or rules.value(names.RULE, "endpoint"), args.cache,
                offline=args.offline)
            with pysam.FastaFile(args.fasta) as fasta, \
                    pysam.AlignmentFile(args.bam, reference_filename=args.fasta) as bam:
                for call in calls:
                    text, question = sequence_of(call, bam, fasta, rules, args.min_mapq)
                    if question is None:
                        described = "%s: %s" % (word, text)
                        answer = validator._blank()
                        answer["warnings"] = rules.value(names.WARNING, "not_queried").format(
                            reason=rules.value(names.REASON, "no_query_form"))
                    else:
                        described = text
                        answer = validator.ask(question)
                    protein = duplicated_residues(str(answer["protein"])) \
                        if answer["valid"] is True else None
                    mark = rules.value(RULE, "mark_template").format(
                        callers=call["callers"], label=call["label"], chrom=call["chrom"],
                        pos=call["ref_pos"], length=call["commonest_length_bp"])
                    marked = 0
                    for number, cells in enumerate(lines):
                        if same_event(call, cells, place, protein, rules):
                            confirmed[number].append(mark)
                            marked += 1
                    added.append(added_row(order, call, args.sample, described, answer, rules,
                                           columns))
                    report.append((call, described, answer, marked))
    except (AssetError, FilterError, DuplicationError, names.ValidatorError, OSError,
            ValueError) as error:
        sys.stderr.write("small_variant_duplications.py: %s\n" % error)
        return 1
    said = ("small_variant_duplications.py %s; %d rows of %d tandem table(s) read; %d in the "
            "starting view of an insertion target, each written as a row; %d rows of the "
            "general callers marked"
            % (__version__, read, len(args.tandem), len(added),
               sum(1 for found in confirmed if found)))
    with open(args.out, "w") as out:
        for line in head:
            out.write(line + "\n")
        out.write(HEAD + said + "\n")
        out.write("\t".join(order) + "\n")
        for cells, found in zip(lines, confirmed):
            values = {name: cells[place[name]] for name in header}
            values[HGVS] = missing
            values[CONFIRMED] = "; ".join(dict.fromkeys(found)) if found else missing
            out.write("\t".join(values[name] for name in order) + "\n")
        for cells in added:
            out.write("\t".join(cells[name] for name in order) + "\n")
    with open(args.out_report, "w") as out:
        out.write("gene\tlabel\tchrom\tref_pos\tcommonest_length_bp\tsupport_reads\t"
                  "spanning_reads\thgvs_itd\tvariantvalidator\trows_marked\n")
        for call, described, answer, marked in report:
            out.write("\t".join([call["gene"], call["label"], call["chrom"], call["ref_pos"],
                                 call["commonest_length_bp"], call["support_reads"],
                                 call["spanning_reads"], described,
                                 names.text_of(answer["coding"], rules), str(marked)]) + "\n")
    sys.stderr.write(said + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
