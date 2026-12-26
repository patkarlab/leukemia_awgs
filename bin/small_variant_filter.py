#!/usr/bin/env python3
"""
small_variant_filter.py

The filter of the small-variant path: a port of variant_filter.py of the
targeted pipeline (patkarlab/nf-core-tspipe, commit 1199a60). It reads the
annotated table and does, in the targeted pipeline's order:

1. Duplicates. A row in ANNOVAR's own form of an insertion or deletion
   (reference or alternate "-") without a coding change is removed when
   another row of the same position and gene has one. Of several rows of one
   allele and gene the best annotated is kept: a coding change first, then a
   caller count, then the number of filled cells among the targeted
   pipeline's columns; among equals the first of the table.
2. Blacklist. A row whose allele, or whose insertion or deletion inside a
   listed region, is in the blacklist gets the reason, the date and the
   assay of the first blacklist row that matches.
3. Overlap note. Two rows of one gene on one chromosome that start within
   the distance of the rules table, at least one of them an insertion or
   deletion, called by the same callers, with allele fractions and
   alternate-read counts within the margins of the rules table, both get a
   note asking for a look at the reads.
4. Variant_Class, from the term lists of the rules table.
5. Filter. The first rule that applies gives the label:
     BLACKLIST                   the row has a blacklist reason
     MNV_COMPONENT               the row is a component of a joined record
     (a joined record)           takes BLACKLIST from a blacklisted
                                 component, COMMON_POLYMORPHISM when every
                                 component is common
     COMMON_POLYMORPHISM         highest population frequency above the limit
     LOW_IMPACT                  the listed impact, without the listed word
                                 in the consequence
     CLINVAR_BENIGN              ClinVar benign, not at a hotspot residue
     NON_REPORTABLE_CONSEQUENCE  no reportable term; not when ClinVar is
                                 pathogenic, not at a hotspot residue
     LOW_CALLERS                 fewer calling callers than the floor
     LOW_DEPTH                   fewer alternate reads than the floor
     NO_CALLER_INFO              no caller count
     PASS                        none of the above
   LOW_CALLERS and LOW_DEPTH do not apply at a hotspot residue whose
   consequence lacks the listed word, nor on a row of the hotspot table
   that reads Always_Exempt yes; NO_CALLER_INFO does not apply on such a
   row.

Every threshold, word, term list and label is a row of the rules table;
genes and residues are rows of the hotspot table; the blacklist is a table.
Nothing of them is a constant here. The names below are the columns of the
annotated table this step reads and the columns it writes; the column table
says where the written ones stand.

Rows keep the order of the annotated table (the order of the call file).

Outputs
-------
--out-all             every row that is kept, with the columns of this step
--out-clinical        the rows labelled PASS, same columns
--out-counts          rows under each label, in the order of the rules
--out-report          what each stage did, in numbers
--out-blacklist-hits  every row with a blacklist reason, and the label it
                      would have without the blacklist

Usage
-----
    small_variant_filter.py --table T --rules R --hotspots H --blacklist B \\
        --columns C --out-all A --out-clinical P --out-counts N \\
        --out-report S --out-blacklist-hits X
"""

import argparse
import sys

from small_variant_assets import AssetError, Columns, Hotspots, Rules
from small_variant_blacklist import Blacklist

__version__ = "0.1.0"

# Columns of the annotated table that this step reads.
READS = ("Sample", "Chr", "Start", "Ref", "Alt", "Gene", "Consequence", "HGVSc",
         "HGVSp", "IMPACT", "VariantCaller_Count", "Callers", "ALT_COUNT",
         "VAF_pct", "Max_AF", "ClinVar", "MNV_Note")
# Columns this step writes.
WRITES = ("Blacklist_Reason", "Blacklist_Date", "Dedup_Note", "Variant_Class",
          "Filter", "Blacklist_Assay")
STEP = "filter"
TABLE = "all_rows"
HEAD = "# "
# ANNOVAR's word for the allele an insertion or deletion lacks; notation.
ANNOVAR_NO_ALLELE = "-"
TERM_SEPARATOR = "&"
LIST_SEPARATOR = ","
REASON_SEPARATOR = "|"
REASON_SEPARATOR_INHERITED = "/"


class FilterError(Exception):
    pass


class Row:
    """What this step reads of one row of the annotated table, and what it
    decides about it."""

    __slots__ = ("sample", "chrom", "start", "ref", "alt", "gene", "consequence",
                 "hgvsc", "hgvsp", "impact", "count", "callers", "alt_reads",
                 "vaf", "max_af", "clinvar", "note", "filled", "place", "reason",
                 "date", "assay", "dedup_note", "variant_class", "label")

    def __init__(self, cells, filled=0, place=0):
        self.place = place
        (self.sample, self.chrom, self.start, self.ref, self.alt, self.gene,
         self.consequence, self.hgvsc, self.hgvsp, self.impact, self.count,
         self.callers, self.alt_reads, self.vaf, self.max_af, self.clinvar,
         self.note) = [str(cell).strip() for cell in cells]
        self.filled = filled
        self.reason = self.date = self.assay = self.dedup_note = ""
        self.variant_class = self.label = ""

    def key(self):
        return "%s:%s:%s:%s" % (self.chrom, self.start, self.ref, self.alt)


def whole(rules, cell):
    """The whole number in a cell, -1 when it holds none."""
    number = rules.number_of(cell)
    return -1 if number is None else int(number)


def terms_of(consequence):
    return {term.strip() for term in str(consequence).lower().split(TERM_SEPARATOR)}


# ------------------------------------------------------------- duplicates --

def remove_duplicates(rows, rules):
    """(kept rows in the order of the table, orphan rows removed, duplicate
    rows removed)."""
    weight_consequence = rules.integer("duplicates", "weight_consequence")
    weight_callers = rules.integer("duplicates", "weight_callers")
    annotated = [not rules.is_missing(row.hgvsc) for row in rows]
    at = lambda row: (row.chrom, row.start, row.gene)
    with_change = {at(row) for row, has in zip(rows, annotated) if has}
    best = {}
    orphans = 0
    for place, row in enumerate(rows):
        orphan = ANNOVAR_NO_ALLELE in (row.ref, row.alt)
        if orphan and not annotated[place] and at(row) in with_change:
            orphans += 1
            continue
        score = (annotated[place] * weight_consequence
                 + (not rules.is_missing(row.count)) * weight_callers + row.filled)
        allele = (row.chrom, row.start, row.ref, row.alt, row.gene)
        if allele not in best or score > best[allele][0]:
            best[allele] = (score, place)
    places = sorted(place for _, place in best.values())
    kept = [rows[place] for place in places]
    return kept, orphans, len(rows) - orphans - len(kept)


# -------------------------------------------------------------- blacklist --

def mark_blacklist(rows, blacklist, rules):
    """Reason, date and assay of the first blacklist row that matches."""
    characters = rules.integer("blacklist", "evidence_characters")
    hits = 0
    for row in rows:
        hit = blacklist.hit(row.chrom, row.start, row.ref, row.alt)
        if hit is None:
            continue
        hits += 1
        row.reason = REASON_SEPARATOR.join(
            (hit["gene"], hit["reason"], hit["evidence"][:characters]))
        row.date = hit["date_added"]
        row.assay = hit["derived_from_assay"]
    return hits


# ----------------------------------------------------------- overlap note --

def is_indel(row):
    return (len(row.ref) != len(row.alt)
            or ANNOVAR_NO_ALLELE in (row.ref, row.alt))


def note_overlaps(rows, rules):
    """The pairs that get the note, as (place, place) in the order in which
    the note is written; a later pair writes over an earlier one."""
    distance = rules.integer("overlap", "start_distance_max")
    points = rules.number("overlap", "allele_fraction_points_max")
    relative = rules.number("overlap", "alt_reads_relative_max")
    text = rules.value("overlap", "note")

    def callers_of(row):
        return {name.strip() for name in row.callers.split(LIST_SEPARATOR)
                if not rules.is_missing(name)}

    def one_event(first, second):
        if not is_indel(first) and not is_indel(second):
            return False
        callers = callers_of(first)
        if not callers or callers != callers_of(second):
            return False
        fractions = rules.number_of(first.vaf), rules.number_of(second.vaf)
        if None in fractions or abs(fractions[0] - fractions[1]) > points:
            return False
        reads = whole(rules, first.alt_reads), whole(rules, second.alt_reads)
        if reads[0] > 0 and reads[1] > 0:
            if abs(reads[0] - reads[1]) / ((reads[0] + reads[1]) / 2) > relative:
                return False
        return True

    groups = {}
    for place, row in enumerate(rows):
        start = whole(rules, row.start)
        if start < 0 or rules.is_missing(row.gene):
            continue
        groups.setdefault((row.chrom, row.gene), []).append((start, place))
    pairs = []
    for members in groups.values():
        members.sort()
        low = 0
        for high in range(len(members)):
            while members[high][0] - members[low][0] > distance:
                low += 1
            for other in range(low, high):
                first, second = sorted((members[other][1], members[high][1]))
                if one_event(rows[first], rows[second]):
                    pairs.append((first, second))
    pairs.sort()
    for first, second in pairs:
        note = text.format(
            consequence=rows[first].consequence.split(TERM_SEPARATOR)[0].replace("_", " "),
            gene=rows[first].gene)
        rows[first].dedup_note = note
        rows[second].dedup_note = note
    return pairs


# ---------------------------------------------------------- class, Filter --

def variant_class(consequence, rules):
    terms = terms_of(consequence)
    for name in rules.keys("variant_class"):
        if terms & set(rules.values("variant_class", name)):
            return name
    return rules.value("variant_class_otherwise", "class")


def clinvar_says(clinvar, rules, rule):
    """Whether a ClinVar cell holds a word of the rule and none of the words
    that rule it out."""
    if rules.is_missing(clinvar):
        return False
    text = str(clinvar).strip().lower()
    if any(word in text for word in rules.values(rule, "not_contains")):
        return False
    return any(word in text for word in rules.values(rule, "contains"))


def label_rows(rows, rules, hotspots, use_blacklist=True):
    """The label of every row, in the order of the rows, and the reasons the
    joined records take from their components ({place: (reason, assay)}).
    With use_blacklist False the labels are those the rows would have
    without the blacklist."""
    name = dict(rules.labels())
    component = rules.value("mnv", "component_note_prefix") + " "
    joined = rules.value("mnv", "joined_note_prefix") + " "
    common_above = rules.number("common_polymorphism", "max_af_above")
    low_impacts = set(rules.values("low_impact", "impact"))
    low_impact_unless = rules.values("low_impact", "unless_consequence_contains")
    callers_below = rules.integer("low_callers", "callers_below")
    reads_below = rules.integer("low_depth", "alt_reads_below")
    exempt_unless = rules.values("hotspot_exempt", "unless_consequence_contains")
    reportable = set(rules.values("reportable_consequence", "term"))
    inherited_prefix = rules.value("blacklist", "inherited_reason_prefix")

    frequency = [rules.number_of(row.max_af) for row in rows]
    reasons = [row.reason if use_blacklist else "" for row in rows]
    notes = ["" if rules.is_missing(row.note) else row.note for row in rows]
    component_frequencies, component_reasons = {}, {}
    for place, row in enumerate(rows):
        if notes[place].startswith(component):
            parent = notes[place][len(component):]
            component_frequencies.setdefault(parent, []).append(frequency[place])
            if reasons[place]:
                component_reasons.setdefault(parent, []).append((reasons[place], row.assay))
    all_common = {parent for parent, values in component_frequencies.items()
                  if values and all(v is not None and v > common_above for v in values)}

    labels, inherited = [], {}
    for place, row in enumerate(rows):
        if reasons[place]:
            labels.append(name["blacklist"])
            continue
        if notes[place].startswith(component):
            labels.append(name["mnv_component"])
            continue
        if notes[place].startswith(joined):
            if row.key() in component_reasons:
                reason, assay = component_reasons[row.key()][0]
                inherited[place] = (inherited_prefix + reason.replace(
                    REASON_SEPARATOR, REASON_SEPARATOR_INHERITED), assay)
                labels.append(name["blacklist"])
                continue
            if row.key() in all_common:
                labels.append(name["common_polymorphism"])
                continue
        consequence = row.consequence.lower()
        at_hotspot = hotspots.at_hotspot(row.gene, row.hgvsp)
        always = hotspots.always_exempt(row.gene, row.hgvsp)
        exempt = always or (at_hotspot
                            and not any(word in consequence for word in exempt_unless))
        if frequency[place] is not None and frequency[place] > common_above:
            labels.append(name["common_polymorphism"])
            continue
        if row.impact in low_impacts \
                and not any(word in consequence for word in low_impact_unless):
            labels.append(name["low_impact"])
            continue
        if clinvar_says(row.clinvar, rules, "clinvar_benign") and not at_hotspot:
            labels.append(name["clinvar_benign"])
            continue
        if not (terms_of(row.consequence) & reportable) \
                and not (clinvar_says(row.clinvar, rules, "clinvar_pathogenic") or at_hotspot):
            labels.append(name["non_reportable_consequence"])
            continue
        callers = whole(rules, row.count)
        if 0 <= callers < callers_below and not exempt:
            labels.append(name["low_callers"])
            continue
        reads = whole(rules, row.alt_reads)
        if 0 <= reads < reads_below and not exempt:
            labels.append(name["low_depth"])
            continue
        if callers < 0 and not always:
            labels.append(name["no_caller_info"])
            continue
        labels.append(name["pass"])
    return labels, inherited


# ------------------------------------------------------------- the tables --

# Which decision of this step stands in which column it writes.
WRITTEN = {"Blacklist_Reason": "reason", "Blacklist_Date": "date",
           "Dedup_Note": "dedup_note", "Variant_Class": "variant_class",
           "Filter": "label", "Blacklist_Assay": "assay"}


def data_lines(path):
    """(head lines, header, the lines of the rows) of a table whose head
    lines begin with "# "."""
    handle = open(path)
    head = []
    for raw in handle:
        line = raw.rstrip("\n")
        if line.startswith(HEAD):
            head.append(line)
            continue
        header = line.split("\t")
        if len(set(header)) != len(header):
            handle.close()
            raise FilterError("%s: a column name stands twice" % path)
        return head, header, handle
    handle.close()
    raise FilterError("%s has no header line" % path)


def read_rows(path, columns, rules):
    """(head lines, header, rows) of the annotated table. Of a row only what
    this step reads is kept, and the number of filled cells among the
    targeted pipeline's columns."""
    counted = {row["column"] for row in columns.rows if row["origin"] == "tspipe"}
    head, header, handle = data_lines(path)
    with handle:
        absent = [name for name in READS if name not in header]
        if absent:
            raise FilterError("%s has no column %s" % (path, ", ".join(absent)))
        read = [header.index(name) for name in READS]
        count = [n for n, name in enumerate(header) if name in counted]
        rows = []
        for place, raw in enumerate(handle):
            cells = raw.rstrip("\n").split("\t")
            if len(cells) != len(header):
                raise FilterError("%s: row %d has %d cells, the header has %d"
                                  % (path, place + 1, len(cells), len(header)))
            rows.append(Row([cells[n] for n in read],
                            sum(1 for n in count if not rules.is_missing(cells[n])),
                            place))
    return head, header, rows


def new_header(header, new, order):
    """The header with the new columns at their places of the column table.
    A column of the table that the column table does not name stays behind
    the column before it."""
    place = {name: number for number, name in enumerate(order)}
    ranked, last = [], -1
    for index, name in enumerate(header):
        last = place.get(name, last)
        ranked.append((last, 0, index, name))
    for index, name in enumerate(new):
        if name in header:
            raise FilterError("the table already has the column %s" % name)
        ranked.append((place[name], 1, index, name))
    ranked.sort()
    return [entry[3] for entry in ranked]


class Result:
    """The kept rows, labelled, and what each stage did."""


def filter_rows(rows, rules, hotspots, blacklist):
    """The five stages on the rows of the annotated table."""
    result = Result()
    result.read = len(rows)
    kept, result.orphans, result.duplicates = remove_duplicates(rows, rules)
    result.rows = kept
    result.blacklist_hits = mark_blacklist(kept, blacklist, rules)
    result.pairs = note_overlaps(kept, rules)
    for row in kept:
        row.variant_class = variant_class(row.consequence, rules)
    labels, inherited = label_rows(kept, rules, hotspots)
    result.without_blacklist, _ = label_rows(kept, rules, hotspots, use_blacklist=False)
    for place, (reason, assay) in inherited.items():
        kept[place].reason = reason
        kept[place].assay = assay
    for row, label in zip(kept, labels):
        row.label = label
    result.inherited = len(inherited)
    passed = rules.label("pass")
    result.hits_otherwise_pass = sum(
        1 for row, label in zip(kept, result.without_blacklist)
        if row.reason and label == passed)
    # joined records that are common because their components are, not by
    # their own frequency
    common = rules.label("common_polymorphism")
    above = rules.number("common_polymorphism", "max_af_above")
    joined = rules.value("mnv", "joined_note_prefix") + " "
    result.common_by_components = 0
    for row in kept:
        own = rules.number_of(row.max_af)
        if row.label == common and row.note.startswith(joined) \
                and not (own is not None and own > above):
            result.common_by_components += 1
    return result


def write_tables(table, header, head, result, rules, columns, args, said):
    """The table of every kept row and the table of the PASS rows."""
    missing = rules.values("missing", "value")[0]
    passed = rules.label("pass")
    names = new_header(header, columns.written_by(STEP, TABLE), columns.order(TABLE))
    plan = [header.index(name) if name in header else WRITTEN[name] for name in names]
    by_place = {row.place: row for row in result.rows}
    _, _, handle = data_lines(table)
    with handle, open(args.out_all, "w") as every, open(args.out_clinical, "w") as clinical:
        for out in (every, clinical):
            for line in head + said:
                out.write(line + "\n")
            out.write("\t".join(names) + "\n")
        for place, raw in enumerate(handle):
            row = by_place.get(place)
            if row is None:
                continue
            cells = raw.rstrip("\n").split("\t")
            line = "\t".join(
                cells[step] if isinstance(step, int) else (getattr(row, step) or missing)
                for step in plan) + "\n"
            every.write(line)
            if row.label == passed:
                clinical.write(line)


def write_counts(result, rules, args):
    counts = {}
    for row in result.rows:
        counts[row.label] = counts.get(row.label, 0) + 1
    with open(args.out_counts, "w") as out:
        out.write("Filter\trows\n")
        for _, label in rules.labels():
            out.write("%s\t%d\n" % (label, counts.get(label, 0)))
        out.write("all rows\t%d\n" % len(result.rows))
    with_note = sum(1 for row in result.rows if row.dedup_note)
    items = [
        ("rows of the annotated table", result.read),
        ("removed: rows in ANNOVAR's own form beside an annotated row of the same "
         "position and gene", result.orphans),
        ("removed: further rows of one allele and gene", result.duplicates),
        ("rows kept", len(result.rows)),
        ("rows that match a blacklist row", result.blacklist_hits),
        ("joined records that take the blacklist reason of a component", result.inherited),
        ("rows with a blacklist reason that would otherwise be %s" % rules.label("pass"),
         result.hits_otherwise_pass),
        ("joined records that are %s because every component is"
         % rules.label("common_polymorphism"), result.common_by_components),
        ("pairs given the overlap note", len(result.pairs)),
        ("rows with the overlap note", with_note),
    ]
    with open(args.out_report, "w") as out:
        out.write("item\trows\n")
        for item, number in items:
            out.write("%s\t%d\n" % (item, number))
    return counts


def write_blacklist_hits(result, rules, args):
    missing = rules.values("missing", "value")[0]
    with open(args.out_blacklist_hits, "w") as out:
        out.write("\t".join(("Sample", "Chr", "Start", "Ref", "Alt", "Gene", "HGVSp",
                             "Blacklist_Reason", "Blacklist_Date", "Blacklist_Assay",
                             "Filter", "Filter_without_blacklist")) + "\n")
        for row, without in zip(result.rows, result.without_blacklist):
            if not row.reason:
                continue
            out.write("\t".join(
                cell or missing for cell in
                (row.sample, row.chrom, row.start, row.ref, row.alt, row.gene, row.hgvsp,
                 row.reason, row.date, row.assay, row.label, without)) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Duplicates, blacklist, overlap note, variant class and "
                    "Filter label of the annotated table of small variants.")
    ap.add_argument("--table", required=True, help="the annotated table")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--hotspots", required=True)
    ap.add_argument("--blacklist", required=True)
    ap.add_argument("--columns", required=True)
    ap.add_argument("--out-all", required=True)
    ap.add_argument("--out-clinical", required=True)
    ap.add_argument("--out-counts", required=True)
    ap.add_argument("--out-report", required=True)
    ap.add_argument("--out-blacklist-hits", required=True)
    ap.add_argument("--version", action="version", version=__version__)
    args = ap.parse_args(argv)
    try:
        rules = Rules(args.rules)
        hotspots = Hotspots(args.hotspots)
        columns = Columns(args.columns)
        blacklist = Blacklist(args.blacklist,
                              rules.integer("blacklist", "insertion_pad_bases"))
        new = columns.written_by(STEP, TABLE)
        if sorted(new) != sorted(WRITES):
            raise FilterError("the column table gives this step %s; it writes %s"
                              % (", ".join(new) or "no column", ", ".join(WRITES)))
        head, header, rows = read_rows(args.table, columns, rules)
        result = filter_rows(rows, rules, hotspots, blacklist)
        said = ["%ssmall_variant_filter.py %s; %d row(s) removed as duplicates; labels in "
                "the order in which they are tried: %s; fewer than %d calling caller(s) "
                "and fewer than %d alternate read(s) are labelled; blacklist of %d rows; "
                "hotspot table with %d rows read"
                % (HEAD, __version__, result.orphans + result.duplicates,
                   ", ".join(label for _, label in rules.labels()),
                   rules.integer("low_callers", "callers_below"),
                   rules.integer("low_depth", "alt_reads_below"),
                   len(blacklist.entries), len(hotspots.read))]
        write_tables(args.table, header, head, result, rules, columns, args, said)
        counts = write_counts(result, rules, args)
        write_blacklist_hits(result, rules, args)
    except (FilterError, AssetError, OSError) as error:
        print("ERROR: %s" % error, file=sys.stderr)
        return 1
    print("[small_variant_filter] %d rows read, %d kept; %s; blacklist reasons %d, of which "
          "otherwise %s: %d; overlap pairs %d"
          % (result.read, len(result.rows),
             ", ".join("%s %d" % (label, counts.get(label, 0))
                       for _, label in rules.labels()),
             result.blacklist_hits + result.inherited, rules.label("pass"),
             result.hits_otherwise_pass, len(result.pairs)),
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
